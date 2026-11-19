"""Casos de uso de negocio, independientes de FastAPI y pynetdicom."""

import hashlib
import re
from dataclasses import asdict
from datetime import datetime, timezone
from io import BytesIO

from pydicom import dcmread
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian

from imagenes.dicom_backend.application.ports import DicomRepository
from imagenes.dicom_backend.application.metadata import parse_patient_name, serialize_dataset
from imagenes.dicom_backend.core.config import get_settings


class InvalidDicomError(ValueError):
    """Se lanza cuando los bytes o tags recibidos no son DICOM validos."""


class ConflictingDicomInstanceError(InvalidDicomError):
    """Se recibe el mismo SOPInstanceUID con bytes diferentes."""


class DicomIngestionService:
    """Valida y persiste instancias DICOM recibidas por cualquier transporte."""

    def __init__(self, repository: DicomRepository) -> None:
        self._repository = repository

    def ingest_bytes(self, content: bytes, source_ae: str = "HTTP", source_ip: str = "unknown"):
        """Lee un DICOM desde bytes y lo guarda mediante el puerto de persistencia."""
        try:
            dataset = dcmread(BytesIO(content), force=False)
        except Exception as exc:
            raise InvalidDicomError("El archivo recibido no es un DICOM valido") from exc
        self._validate_required_tags(dataset)
        return self._repository.save(dataset, source_ae=source_ae, source_ip=source_ip)

    def ingest_dataset(self, dataset: Dataset, source_ae: str, source_ip: str):
        """Guarda un Dataset ya decodificado por pynetdicom."""
        self._validate_required_tags(dataset)
        return self._repository.save(dataset, source_ae=source_ae, source_ip=source_ip)

    @staticmethod
    def _validate_required_tags(dataset: Dataset) -> None:
        """Valida identificadores esenciales sin exigir todos los tags opcionales."""
        required = ("SOPInstanceUID", "SOPClassUID", "StudyInstanceUID", "SeriesInstanceUID")
        missing = [tag for tag in required if not getattr(dataset, tag, None)]
        if missing:
            raise InvalidDicomError(f"Faltan tags DICOM obligatorios: {', '.join(missing)}")
        for tag in required:
            value = str(getattr(dataset, tag))
            if len(value) > 64 or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
                raise InvalidDicomError(f"{tag} no es un UID DICOM válido")


class StudyQueryService:
    """Consulta estudios e instancias para la API y el visualizador."""

    def __init__(self, repository: DicomRepository) -> None:
        self._repository = repository
        # Cache local por proceso. La firma de cada archivo invalida el cache
        # automáticamente si Butterfly agrega o reemplaza una instancia.
        self._frame_verification_cache: dict[str, tuple[tuple, dict]] = {}

    def list_studies(self, limit: int, offset: int):
        return self._repository.list_studies(limit=limit, offset=offset)

    def list_study_statuses(self, limit: int, offset: int) -> list[dict]:
        """Devuelve estudios con estado de carga para el visualizador.

        Butterfly puede omitir ``NumberOfStudyRelatedInstances``. Cuando está
        disponible se usa como criterio exacto; de lo contrario se aplica una
        ventana de estabilidad después de la última instancia recibida.
        """
        return [self.study_status(summary) for summary in self.list_studies(limit, offset)]

    def get_study_status(self, study_uid: str) -> dict | None:
        """Obtiene el estado de carga de un estudio sin leer PixelData."""
        summary = self._repository.get_study_summary(study_uid)
        return self.study_status(summary) if summary else None

    def study_status(self, summary) -> dict:
        """Calcula si ya es seguro habilitar la apertura del estudio."""
        instances = self._repository.list_instances(summary.study_instance_uid)
        datasets = [
            dataset
            for instance in instances
            if (dataset := self._repository.get_dataset_header(instance.sop_instance_uid)) is not None
        ]
        expected_count = self._expected_study_count(datasets)
        confirmation = self._repository.get_delivery_confirmation(summary.study_instance_uid)
        dicom_reception_active = self._repository.has_active_dicom_associations()
        delivery_state = "RECEIVING"
        completion_source = None
        now = datetime.now(timezone.utc)
        last_received = summary.last_received_at
        if last_received.tzinfo is None:
            last_received = last_received.replace(tzinfo=timezone.utc)
        elapsed = max(0.0, (now - last_received).total_seconds())
        stability = get_settings().study_stability_seconds
        incomplete_after = get_settings().study_incomplete_after_seconds

        if expected_count is not None:
            instances_complete = summary.instance_count >= expected_count
            detail = f"{summary.instance_count}/{expected_count} instancias recibidas"
            if instances_complete:
                completion_source = "dicom_expected_count"
            elif dicom_reception_active:
                detail += "; recepción DICOM en curso"
            elif elapsed >= incomplete_after:
                delivery_state = "REQUIRES_RESEND"
                detail += "; no se recibieron todas las instancias, requiere reenvío"
            elif elapsed >= stability:
                delivery_state = "PARTIAL"
                detail += "; recepción detenida, posible estudio incompleto"
            else:
                remaining = max(0, int(stability - elapsed + 0.999))
                detail += f"; esperando {remaining} s de recepción estable"
        else:
            # Butterfly no siempre anuncia el total de instancias. En ese
            # caso no debemos bloquear indefinidamente un estudio cuyos
            # archivos ya están completos: la ventana de estabilidad es el
            # criterio operativo de cierre. La confirmación manual sigue
            # siendo válida para cerrar el estudio de forma explícita.
            if confirmation:
                instances_complete = True
                completion_source = "manual_confirmation"
                detail = f"{summary.instance_count} instancias recibidas; entrega confirmada manualmente"
            elif dicom_reception_active:
                instances_complete = False
                detail = f"{summary.instance_count} recibidas; recepción DICOM en curso"
            elif elapsed >= stability:
                instances_complete = True
                completion_source = "stable_reception"
                detail = f"{summary.instance_count} instancias recibidas; recepción estable"
            else:
                instances_complete = False
                remaining = max(0, int(stability - elapsed + 0.999))
                detail = f"{summary.instance_count} recibidas; esperando {remaining} s de recepción estable"

        total_frames = sum(max(int(instance.number_of_frames or 1), 1) for instance in instances)
        verified_frames = 0
        frames_ready = False
        # Verificamos también un estudio parcial para mostrar cuántos frames
        # sí están íntegros y evitar ocultar una corrupción local.
        if instances_complete or (elapsed >= stability and not dicom_reception_active):
            verification = self._verify_study_frames(summary.study_instance_uid, instances)
            total_frames = verification["total_frames"]
            verified_frames = verification["verified_frames"]
            frames_ready = verification["ready"]
            if not frames_ready:
                delivery_state = "REQUIRES_RESEND" if elapsed >= stability else "VERIFYING"
                detail = (
                    f"Frames íntegros: {verified_frames}/{total_frames}; hay archivos incompletos o corruptos, requiere reenvío"
                    if delivery_state == "REQUIRES_RESEND"
                    else f"Cargando frames: {verified_frames}/{total_frames} verificados"
                )

        is_ready = instances_complete and frames_ready
        if is_ready:
            delivery_state = "READY"
        elif delivery_state == "RECEIVING" and elapsed >= stability and not dicom_reception_active:
            delivery_state = "PARTIAL"
        return {
            "study_instance_uid": summary.study_instance_uid,
            "patient_id": summary.patient_id,
            "patient_name": parse_patient_name(summary.patient_name)["display_name"],
            "name_prefix": parse_patient_name(summary.patient_name)["name_prefix"] or "-",
            "name_suffix": parse_patient_name(summary.patient_name)["name_suffix"] or "-",
            "study_date": summary.study_date,
            "modality": summary.modality,
            "instance_count": summary.instance_count,
            "expected_instance_count": expected_count,
            "last_received_at": summary.last_received_at.isoformat(),
            "total_frame_count": total_frames,
            "verified_frame_count": verified_frames,
            "frames_ready": frames_ready,
            "is_ready": is_ready,
            "delivery_state": delivery_state,
            "completion_source": completion_source,
            "manual_confirmation": confirmation,
            "needs_resend": delivery_state in {"PARTIAL", "REQUIRES_RESEND"},
            "loading_status": "Listo" if is_ready else {
                "REQUIRES_RESEND": "Requiere reenvío",
                "PARTIAL": "Posiblemente incompleto",
                "VERIFYING": "Verificando archivos...",
                "RECEIVING": "Cargando instancias...",
            }.get(delivery_state, "Cargando instancias..."),
            "status_detail": detail,
        }

    def confirm_delivery(self, study_uid: str, confirmed_by: str, note: str = "") -> dict:
        """Cierra manualmente un estudio sin total DICOM anunciado.

        La confirmación solo se permite cuando todos los archivos actualmente
        almacenados se pueden leer. La persona operadora debe haber verificado
        en Butterfly Cloud que el envío terminó correctamente.
        """
        status = self.get_study_status(study_uid)
        if status is None:
            raise KeyError(study_uid)
        if self._repository.has_active_dicom_associations():
            raise ValueError("No se puede confirmar mientras una asociación DICOM sigue activa")
        if status["expected_instance_count"] is not None and status["instance_count"] < status["expected_instance_count"]:
            raise ValueError("Aún faltan instancias DICOM según el total anunciado")
        instances = self._repository.list_instances(study_uid)
        verification = self._verify_study_frames(study_uid, instances)
        if not verification["ready"]:
            raise ValueError("No se puede confirmar: hay archivos DICOM que aún no se pueden verificar")
        return self._repository.confirm_delivery(study_uid, confirmed_by=confirmed_by, note=note)

    def _verify_study_frames(self, study_uid: str, instances) -> dict:
        """Confirma que cada PixelData multiframe puede decodificarse completo.

        C-STORE solo persiste después de recibir el objeto completo. Esta
        validación adicional evita habilitar el estudio mientras el backend aún
        no puede leer todos los frames que el visor deberá mostrar.
        """
        signature_parts = []
        for instance in instances:
            try:
                file_stat = instance.file_path.stat()
            except OSError:
                return {
                    "total_frames": sum(max(int(item.number_of_frames or 1), 1) for item in instances),
                    "verified_frames": 0,
                    "ready": False,
                }
            signature_parts.append((instance.sop_instance_uid, file_stat.st_size, file_stat.st_mtime_ns, instance.content_sha256))
        signature = tuple(signature_parts)
        cached = self._frame_verification_cache.get(study_uid)
        if cached and cached[0] == signature:
            return cached[1]

        total_frames = sum(max(int(instance.number_of_frames or 1), 1) for instance in instances)
        verified_frames = 0
        for instance in instances:
            declared_frames = max(int(instance.number_of_frames or 1), 1)
            dataset = self._repository.get_dataset(instance.sop_instance_uid)
            if dataset is None:
                break
            try:
                if instance.content_sha256:
                    digest = hashlib.sha256(instance.file_path.read_bytes()).hexdigest()
                    if digest != instance.content_sha256:
                        break
                pixels = dataset.pixel_array
                # En una imagen single-frame RGB la primera dimensión son filas;
                # solo usamos shape[0] como contador cuando es multiframe.
                actual_frames = declared_frames if declared_frames == 1 else int(pixels.shape[0])
                if actual_frames < declared_frames:
                    break
                verified_frames += declared_frames
            except Exception:
                # El renderer fallaría igualmente; el estudio permanece cerrado
                # hasta que la instancia sea reemplazada por una válida.
                break

        result = {
            "total_frames": total_frames,
            "verified_frames": verified_frames,
            "ready": verified_frames == total_frames,
        }
        self._frame_verification_cache[study_uid] = (signature, result)
        return result

    def delete_study(self, study_uid: str) -> int:
        """Elimina un estudio completo mediante el puerto de persistencia."""
        return self._repository.delete_study(study_uid)

    def get_study(self, study_uid: str, include_metadata: bool = False):
        """Devuelve un estudio y sus instancias actuales.

        ``include_metadata`` permite que el visor y los clientes de
        inspeccion consulten todos los tags DICOM recibidos sin incluir
        PixelData dentro de la respuesta JSON.
        """
        instances = self._repository.list_instances(study_uid)
        if not instances:
            return None
        first = instances[0]
        datasets_by_uid = {
            instance.sop_instance_uid: self._repository.get_dataset_header(instance.sop_instance_uid)
            for instance in instances
        }
        datasets = [dataset for dataset in datasets_by_uid.values() if dataset is not None]
        patient_name = self._first_dataset_value(datasets, "PatientName") or first.patient_name
        expected_count = self._expected_study_count(datasets)
        instance_items = []
        for instance in instances:
            dataset = datasets_by_uid.get(instance.sop_instance_uid)
            item = self._instance_to_dict(instance)
            if include_metadata and dataset is not None:
                item["metadata"] = serialize_dataset(dataset)
            instance_items.append(item)
        return {
            "study_instance_uid": study_uid,
            "patient_id": first.patient_id,
            "patient_name": patient_name,
            "patient_name_structured": parse_patient_name(patient_name),
            "patient_birth_date": self._first_dataset_value(datasets, "PatientBirthDate"),
            "patient_sex": self._first_dataset_value(datasets, "PatientSex"),
            "study_date": first.study_date,
            "study_time": self._first_dataset_value(datasets, "StudyTime"),
            "accession_number": self._first_dataset_value(datasets, "AccessionNumber"),
            "study_description": self._study_description(datasets),
            "series_description": self._first_dataset_value(datasets, "SeriesDescription"),
            "content_date": self._first_dataset_value(datasets, "ContentDate"),
            "content_time": self._first_dataset_value(datasets, "ContentTime"),
            "image_comments": self._collect_dataset_values(datasets, "ImageComments"),
            "institution_name": self._first_dataset_value(datasets, "InstitutionName"),
            "institutional_department_name": self._first_dataset_value(
                datasets, "InstitutionalDepartmentName"
            ),
            "station_name": self._first_dataset_value(datasets, "StationName"),
            "manufacturer": self._first_dataset_value(datasets, "Manufacturer"),
            "manufacturer_model_name": self._first_dataset_value(datasets, "ManufacturerModelName"),
            "device_serial_number": self._first_dataset_value(datasets, "DeviceSerialNumber"),
            "software_versions": self._first_dataset_value(datasets, "SoftwareVersions"),
            # Identifica el origen técnico de la asociación DICOM sin exponer IP.
            "source_ae": first.source_ae,
            "modality": first.modality,
            "instance_count": len(instances),
            "series_count": len({instance.series_instance_uid for instance in instances}),
            # Algunos emisores no informan NumberOfStudyRelatedInstances.
            # En ese caso el visor usa el total recibido hasta el momento.
            "expected_instance_count": expected_count,
            "last_received_at": max(instance.received_at for instance in instances).isoformat(),
            "delivery_confirmation": self._repository.get_delivery_confirmation(study_uid),
            "instances": instance_items,
        }

    @staticmethod
    def _instance_to_dict(instance):
        """Convierte la entidad de dominio a un payload JSON estable."""
        payload = asdict(instance)
        # La ruta interna del filesystem no debe salir por la API ni el visor.
        payload.pop("file_path", None)
        payload["received_at"] = instance.received_at.isoformat()
        return payload

    @staticmethod
    def _study_description(datasets) -> str:
        for dataset in datasets:
            description = str(getattr(dataset, "StudyDescription", ""))
            if description:
                return description
        return ""

    @staticmethod
    def _first_dataset_value(datasets, keyword: str) -> str:
        """Obtiene el primer valor no vacío de un tag compartido por las instancias."""
        for dataset in datasets:
            value = getattr(dataset, keyword, None)
            if value not in (None, ""):
                return str(value)
        return ""

    @classmethod
    def _collect_dataset_values(cls, datasets, keyword: str) -> list[str]:
        """Recopila valores únicos, útil para comentarios que cambian por imagen."""
        values = []
        for dataset in datasets:
            value = cls._first_dataset_value([dataset], keyword)
            if value and value not in values:
                values.append(value)
        return values

    @staticmethod
    def _expected_study_count(datasets) -> int | None:
        """Obtiene el total anunciado por el emisor, si existe."""
        values = []
        for dataset in datasets:
            value = getattr(dataset, "NumberOfStudyRelatedInstances", None)
            if value is not None:
                try:
                    values.append(int(value))
                except (TypeError, ValueError):
                    continue
        return max(values) if values else None


def dataset_to_bytes(dataset: Dataset) -> bytes:
    """Serializa un Dataset; agrega File Meta minima si hace falta."""
    if not getattr(dataset, "file_meta", None):
        dataset.file_meta = FileMetaDataset()
    if not getattr(dataset.file_meta, "TransferSyntaxUID", None):
        dataset.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    output = BytesIO()
    dataset.save_as(output, enforce_file_format=True)
    return output.getvalue()
