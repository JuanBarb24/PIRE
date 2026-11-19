"""Servidor DICOM DIMSE para C-ECHO y C-STORE."""

import logging
import ssl
import threading
import uuid
from pathlib import Path

from pynetdicom import AE, AllStoragePresentationContexts, VerificationPresentationContexts, evt

from imagenes.dicom_backend.application.services import (
    ConflictingDicomInstanceError,
    DicomIngestionService,
    InvalidDicomError,
)
from imagenes.dicom_backend.core.config import Settings

LOGGER = logging.getLogger(__name__)


class DicomScpServer:
    """Adaptador que traduce eventos DICOM al caso de uso de ingesta."""

    def __init__(self, settings: Settings, ingestion: DicomIngestionService) -> None:
        self._settings = settings
        self._ingestion = ingestion
        self._active_marker_dir = settings.data_dir / ".active-dicom"
        self._active_markers: dict[int, Path] = {}
        self._active_markers_lock = threading.Lock()

    def start(self) -> None:
        """Inicia el SCP y bloquea hasta que el proceso sea detenido."""
        ae = AE(ae_title=self._settings.dicom_ae_title)
        ae.maximum_pdu_size = self._settings.dicom_max_pdu
        for context in AllStoragePresentationContexts:
            ae.add_supported_context(context.abstract_syntax, context.transfer_syntax)
        for context in VerificationPresentationContexts:
            ae.add_supported_context(context.abstract_syntax, context.transfer_syntax)
        handlers = [
            (evt.EVT_ACCEPTED, self._handle_association_started),
            (evt.EVT_RELEASED, self._handle_association_finished),
            (evt.EVT_ABORTED, self._handle_association_finished),
            (evt.EVT_C_ECHO, self._handle_echo),
            (evt.EVT_C_STORE, self._handle_store),
        ]
        ssl_context = self._build_tls_context()
        LOGGER.info(
            "DICOM SCP escuchando en %s:%s como %s",
            self._settings.dicom_listen_host,
            self._settings.dicom_listen_port,
            self._settings.dicom_ae_title,
        )
        ae.start_server(
            (self._settings.dicom_listen_host, self._settings.dicom_listen_port),
            evt_handlers=handlers,
            ssl_context=ssl_context,
            block=True,
        )

    def _handle_association_started(self, event):
        """Publica un marcador mientras una asociación DICOM está abierta."""
        self._active_marker_dir.mkdir(parents=True, exist_ok=True)
        marker = self._active_marker_dir / f"{uuid.uuid4().hex}.active"
        marker.touch()
        with self._active_markers_lock:
            self._active_markers[id(event.assoc)] = marker

    def _handle_association_finished(self, event):
        """Retira el marcador al liberar o abortar una asociación."""
        with self._active_markers_lock:
            marker = self._active_markers.pop(id(event.assoc), None)
        if marker:
            try:
                marker.unlink(missing_ok=True)
            except OSError:
                LOGGER.warning("No fue posible limpiar marcador DICOM %s", marker)

    def _build_tls_context(self) -> ssl.SSLContext | None:
        """Construye TLS DICOM cuando se proporcionan certificado y clave."""
        cert_file = self._settings.dicom_tls_cert_file
        key_file = self._settings.dicom_tls_key_file
        if not cert_file and not key_file:
            return None
        if not cert_file or not key_file:
            raise ValueError("DICOM_TLS_CERT_FILE y DICOM_TLS_KEY_FILE deben configurarse juntos")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certfile=cert_file, keyfile=key_file)
        if self._settings.dicom_tls_ca_file:
            context.load_verify_locations(cafile=self._settings.dicom_tls_ca_file)
        if self._settings.dicom_tls_require_client_cert:
            if not self._settings.dicom_tls_ca_file:
                raise ValueError("DICOM_TLS_CA_FILE es obligatorio cuando se exige certificado de cliente")
            context.verify_mode = ssl.CERT_REQUIRED
        return context

    def _handle_echo(self, event):
        """Responde C-ECHO y controla Calling AEs autorizados."""
        if not self._is_allowed(event.assoc.requestor.ae_title):
            return 0x0124
        return 0x0000

    def _handle_store(self, event):
        """Valida y persiste cada objeto recibido por C-STORE."""
        raw_calling_ae = event.assoc.requestor.ae_title
        calling_ae = raw_calling_ae.decode(errors="ignore").strip() if isinstance(raw_calling_ae, bytes) else raw_calling_ae.strip()
        if not self._is_allowed(calling_ae):
            LOGGER.warning("C-STORE rechazado para Calling AE no autorizado: %s", calling_ae)
            return 0x0124
        try:
            source_ip = event.assoc.requestor.address
            dataset = event.dataset
            dataset.file_meta = event.file_meta
            self._ingestion.ingest_dataset(dataset, source_ae=calling_ae, source_ip=source_ip)
            return 0x0000
        except ConflictingDicomInstanceError:
            LOGGER.error("SOPInstanceUID conflictivo recibido desde %s", calling_ae)
            return 0xC210
        except InvalidDicomError:
            LOGGER.exception("DICOM invalido recibido desde %s", calling_ae)
            return 0xC210
        except Exception:
            LOGGER.exception("Error persistiendo DICOM recibido desde %s", calling_ae)
            return 0xA700

    def _is_allowed(self, calling_ae: bytes | str) -> bool:
        """Valida Calling AE; lista vacia significa permitir en desarrollo."""
        normalized = calling_ae.decode(errors="ignore").strip() if isinstance(calling_ae, bytes) else calling_ae.strip()
        allowed = {item.strip() for item in self._settings.dicom_allowed_calling_aets.split(",") if item.strip()}
        return not allowed or normalized in allowed
