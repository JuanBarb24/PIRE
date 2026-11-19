"""Persistencia local en SQLite y filesystem.

SQLite mantiene el indice consultable y los DICOM quedan como archivos,
facilitando backups y una futura migracion a PostgreSQL/object storage.
"""

import sqlite3
import hashlib
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pydicom.dataset import Dataset

from imagenes.dicom_backend.application.services import ConflictingDicomInstanceError, dataset_to_bytes
from imagenes.dicom_backend.domain.entities import DicomInstance, StudySummary


class SQLiteDicomRepository:
    """Implementacion concreta del puerto DicomRepository."""

    def __init__(self, database_path: Path, data_dir: Path) -> None:
        self._database_path = database_path
        self._data_dir = data_dir
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._database_path, timeout=30)
        connection.row_factory = sqlite3.Row
        # Evita que cada request intente cambiar el modo de journaling. Esto
        # previene una carrera cuando API y DICOM inicializan simultaneamente.
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            try:
                # WAL se configura una vez por proceso/base de datos. Si otro
                # contenedor lo esta configurando al mismo tiempo, SQLite
                # puede rechazar el cambio; no debe impedir el arranque.
                connection.execute("PRAGMA journal_mode=WAL")
            except sqlite3.OperationalError:
                pass
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dicom_instances (
                    sop_instance_uid TEXT PRIMARY KEY,
                    sop_class_uid TEXT NOT NULL,
                    study_instance_uid TEXT NOT NULL,
                    series_instance_uid TEXT NOT NULL,
                    patient_id TEXT NOT NULL DEFAULT '',
                    patient_name TEXT NOT NULL DEFAULT '',
                    modality TEXT NOT NULL DEFAULT '',
                    study_date TEXT NOT NULL DEFAULT '',
                    study_description TEXT NOT NULL DEFAULT '',
                    series_number TEXT NOT NULL DEFAULT '',
                    instance_number TEXT NOT NULL DEFAULT '',
                    number_of_frames INTEGER NOT NULL DEFAULT 1,
                    file_path TEXT NOT NULL,
                    source_ae TEXT NOT NULL DEFAULT '',
                    source_ip TEXT NOT NULL DEFAULT '',
                    received_at TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL DEFAULT ''
                )
                """
            )
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(dicom_instances)")}
            if "content_sha256" not in columns:
                connection.execute("ALTER TABLE dicom_instances ADD COLUMN content_sha256 TEXT NOT NULL DEFAULT ''")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS study_delivery_confirmations (
                    study_instance_uid TEXT PRIMARY KEY,
                    confirmed_at TEXT NOT NULL,
                    confirmed_by TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT ''
                )
                """
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_study ON dicom_instances(study_instance_uid)")

    def save(self, dataset: Dataset, source_ae: str, source_ip: str) -> DicomInstance:
        """Guarda el DICOM de forma durable e idempotente por SOP Instance UID.

        El C-STORE solo recibe éxito después de escribir el archivo completo,
        sincronizarlo a disco y confirmar el índice SQLite. Un reintento del
        emisor con los mismos bytes devuelve la instancia existente; el mismo
        UID con bytes diferentes se rechaza para evitar corrupción silenciosa.
        """
        sop_uid = str(dataset.SOPInstanceUID)
        study_uid = str(dataset.StudyInstanceUID)
        series_uid = str(dataset.SeriesInstanceUID)
        relative_path = Path(study_uid) / series_uid / f"{sop_uid}.dcm"
        absolute_path = self._data_dir / relative_path
        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        content = dataset_to_bytes(dataset)
        content_sha256 = hashlib.sha256(content).hexdigest()

        received_at = datetime.now(timezone.utc)
        values = {
            "sop_instance_uid": sop_uid,
            "sop_class_uid": str(dataset.SOPClassUID),
            "study_instance_uid": study_uid,
            "series_instance_uid": series_uid,
            "patient_id": str(getattr(dataset, "PatientID", "")),
            "patient_name": str(getattr(dataset, "PatientName", "")),
            "modality": str(getattr(dataset, "Modality", "")),
            "study_date": str(getattr(dataset, "StudyDate", "")),
            "study_description": str(getattr(dataset, "StudyDescription", "")),
            "series_number": str(getattr(dataset, "SeriesNumber", "")),
            "instance_number": str(getattr(dataset, "InstanceNumber", "")),
            "number_of_frames": int(getattr(dataset, "NumberOfFrames", 1)),
            "file_path": str(relative_path),
            "source_ae": source_ae,
            "source_ip": source_ip,
            "received_at": received_at.isoformat(),
            "content_sha256": content_sha256,
        }
        with self._connect() as connection:
            # Serializa la comprobación UID + escritura + índice para que el
            # proceso API y el SCP no puedan aceptar dos contenidos distintos.
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM dicom_instances WHERE sop_instance_uid = ?",
                (sop_uid,),
            ).fetchone()
            if existing:
                existing_values = dict(existing)
                existing_hash = existing_values.get("content_sha256", "")
                existing_path = self._data_dir / existing_values["file_path"]
                if not existing_hash and existing_path.is_file():
                    existing_hash = self._sha256_file(existing_path)
                if existing_hash and existing_hash != content_sha256:
                    raise ConflictingDicomInstanceError(
                        f"SOPInstanceUID {sop_uid} ya existe con contenido diferente"
                    )
                repaired_missing_file = not existing_path.is_file()
                if repaired_missing_file:
                    self._write_durable_file(absolute_path, content)
                if (
                    existing_values.get("content_sha256", "") != content_sha256
                    or repaired_missing_file
                ):
                    connection.execute(
                        "UPDATE dicom_instances SET file_path = ?, content_sha256 = ? WHERE sop_instance_uid = ?",
                        (
                            str(relative_path) if repaired_missing_file else existing_values["file_path"],
                            content_sha256,
                            sop_uid,
                        ),
                    )
                    if repaired_missing_file:
                        existing_values["file_path"] = str(relative_path)
                    existing_values["content_sha256"] = content_sha256
                return self._row_to_instance(existing_values)

            self._write_durable_file(absolute_path, content)
            connection.execute(
                """
                INSERT INTO dicom_instances (
                    sop_instance_uid, sop_class_uid, study_instance_uid,
                    series_instance_uid, patient_id, patient_name, modality,
                    study_date, study_description, series_number, instance_number,
                    number_of_frames, file_path, source_ae, source_ip, received_at, content_sha256
                ) VALUES (
                    :sop_instance_uid, :sop_class_uid, :study_instance_uid,
                    :series_instance_uid, :patient_id, :patient_name, :modality,
                    :study_date, :study_description, :series_number, :instance_number,
                    :number_of_frames, :file_path, :source_ae, :source_ip, :received_at, :content_sha256
                )
                """,
                values,
            )
            # Una instancia nueva significa que el estudio cambió después de
            # una confirmación manual: debe volver a verificarse.
            connection.execute(
                "DELETE FROM study_delivery_confirmations WHERE study_instance_uid = ?",
                (study_uid,),
            )
        return self._to_instance(values)

    def get_instance(self, sop_instance_uid: str) -> DicomInstance | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM dicom_instances WHERE sop_instance_uid = ?", (sop_instance_uid,)).fetchone()
        return self._row_to_instance(row) if row else None

    def get_dataset(self, sop_instance_uid: str) -> Dataset | None:
        instance = self.get_instance(sop_instance_uid)
        if not instance or not instance.file_path.exists():
            return None
        from pydicom import dcmread

        return dcmread(instance.file_path)

    def get_dataset_header(self, sop_instance_uid: str) -> Dataset | None:
        """Lee solo los metadatos para polling y evita cargar PixelData."""
        instance = self.get_instance(sop_instance_uid)
        if not instance or not instance.file_path.exists():
            return None
        from pydicom import dcmread

        return dcmread(instance.file_path, stop_before_pixels=True)

    def get_file_path(self, sop_instance_uid: str) -> Path | None:
        instance = self.get_instance(sop_instance_uid)
        return instance.file_path if instance else None

    def get_delivery_confirmation(self, study_instance_uid: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM study_delivery_confirmations WHERE study_instance_uid = ?",
                (study_instance_uid,),
            ).fetchone()
        return dict(row) if row else None

    def has_active_dicom_associations(self, max_age_seconds: int = 600) -> bool:
        """Indica si el SCP tiene una asociación DICOM todavía abierta.

        El API y el SCP son procesos separados, por eso comparten marcadores
        efímeros en ``data/.active-dicom``. Los marcadores antiguos se ignoran
        para no bloquear el visor si el proceso del SCP termina abruptamente.
        """
        marker_dir = self._data_dir / ".active-dicom"
        if not marker_dir.is_dir():
            return False
        now = time.time()
        active = False
        for marker in marker_dir.glob("*.active"):
            try:
                if now - marker.stat().st_mtime <= max_age_seconds:
                    active = True
                else:
                    marker.unlink(missing_ok=True)
            except OSError:
                continue
        return active

    def confirm_delivery(self, study_instance_uid: str, confirmed_by: str, note: str = "") -> dict:
        confirmed_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO study_delivery_confirmations (
                    study_instance_uid, confirmed_at, confirmed_by, note
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(study_instance_uid) DO UPDATE SET
                    confirmed_at=excluded.confirmed_at,
                    confirmed_by=excluded.confirmed_by,
                    note=excluded.note
                """,
                (study_instance_uid, confirmed_at, confirmed_by, note),
            )
        return {
            "study_instance_uid": study_instance_uid,
            "confirmed_at": confirmed_at,
            "confirmed_by": confirmed_by,
            "note": note,
        }

    def list_studies(self, limit: int = 100, offset: int = 0) -> list[StudySummary]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT study_instance_uid, patient_id, patient_name, study_date,
                       study_description, modality, COUNT(*) AS instance_count,
                       MIN(received_at) AS first_received_at,
                       MAX(received_at) AS last_received_at
                FROM dicom_instances
                GROUP BY study_instance_uid
                ORDER BY first_received_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()
        return [
            StudySummary(
                study_instance_uid=row["study_instance_uid"],
                patient_id=row["patient_id"],
                patient_name=row["patient_name"],
                study_date=row["study_date"],
                study_description=row["study_description"],
                modality=row["modality"],
                instance_count=row["instance_count"],
                first_received_at=datetime.fromisoformat(row["first_received_at"]),
                last_received_at=datetime.fromisoformat(row["last_received_at"]),
            )
            for row in rows
        ]

    def list_instances(self, study_instance_uid: str) -> list[DicomInstance]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM dicom_instances WHERE study_instance_uid = ? ORDER BY series_number, instance_number",
                (study_instance_uid,),
            ).fetchall()
        return [self._row_to_instance(row) for row in rows]

    def get_study_summary(self, study_instance_uid: str) -> StudySummary | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT study_instance_uid, patient_id, patient_name, study_date,
                       study_description, modality, COUNT(*) AS instance_count,
                       MIN(received_at) AS first_received_at,
                       MAX(received_at) AS last_received_at
                FROM dicom_instances WHERE study_instance_uid = ?
                GROUP BY study_instance_uid
                """,
                (study_instance_uid,),
            ).fetchone()
        if row is None:
            return None
        return StudySummary(
            study_instance_uid=row["study_instance_uid"], patient_id=row["patient_id"],
            patient_name=row["patient_name"], study_date=row["study_date"],
            study_description=row["study_description"], modality=row["modality"],
            instance_count=row["instance_count"],
            first_received_at=datetime.fromisoformat(row["first_received_at"]),
            last_received_at=datetime.fromisoformat(row["last_received_at"]),
        )

    def delete_study(self, study_instance_uid: str) -> int:
        """Elimina un estudio del indice y sus archivos DICOM asociados."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT file_path FROM dicom_instances WHERE study_instance_uid = ?",
                (study_instance_uid,),
            ).fetchall()
            if not rows:
                return 0
            connection.execute(
                "DELETE FROM dicom_instances WHERE study_instance_uid = ?",
                (study_instance_uid,),
            )
            connection.execute(
                "DELETE FROM study_delivery_confirmations WHERE study_instance_uid = ?",
                (study_instance_uid,),
            )

        # SQLite no puede incluir el filesystem en su transaccion. Se borran
        # solo rutas creadas por este repositorio y dentro de data_dir.
        data_root = self._data_dir.resolve()
        for row in rows:
            file_path = (self._data_dir / row["file_path"]).resolve()
            if data_root in file_path.parents and file_path.is_file():
                file_path.unlink()
                self._remove_empty_parents(file_path.parent, data_root)
        return len(rows)

    @staticmethod
    def _remove_empty_parents(directory: Path, data_root: Path) -> None:
        """Limpia carpetas vacias sin salir del directorio de datos."""
        current = directory
        while current != data_root and data_root in current.parents:
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent

    def _row_to_instance(self, row: sqlite3.Row) -> DicomInstance:
        return self._to_instance(dict(row))

    def _to_instance(self, values: dict) -> DicomInstance:
        return DicomInstance(
            sop_instance_uid=values["sop_instance_uid"],
            sop_class_uid=values["sop_class_uid"],
            study_instance_uid=values["study_instance_uid"],
            series_instance_uid=values["series_instance_uid"],
            patient_id=values["patient_id"],
            patient_name=values["patient_name"],
            modality=values["modality"],
            study_date=values["study_date"],
            series_number=values["series_number"],
            instance_number=values["instance_number"],
            number_of_frames=values["number_of_frames"],
            file_path=self._data_dir / values["file_path"],
            source_ae=values["source_ae"],
            source_ip=values["source_ip"],
            received_at=datetime.fromisoformat(values["received_at"]),
            content_sha256=values.get("content_sha256", ""),
        )

    @staticmethod
    def _sha256_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _write_durable_file(path: Path, content: bytes) -> None:
        """Escribe un DICOM completo y lo publica mediante rename atómico."""
        # El nombre temporal debe ser corto: los UIDs DICOM ya consumen buena
        # parte del límite de longitud de rutas en Windows.
        temporary_path = path.parent / f".{uuid.uuid4().hex}.part"
        try:
            with temporary_path.open("wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, path)
            SQLiteDicomRepository._fsync_directory(path.parent)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        """Sincroniza la entrada de directorio cuando el SO lo permite."""
        try:
            descriptor = os.open(directory, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
