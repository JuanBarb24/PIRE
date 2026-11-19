"""Entidades y objetos de valor del dominio DICOM."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DicomInstance:
    """Representa una instancia DICOM persistida."""

    sop_instance_uid: str
    sop_class_uid: str
    study_instance_uid: str
    series_instance_uid: str
    patient_id: str
    patient_name: str
    modality: str
    study_date: str
    series_number: str
    instance_number: str
    number_of_frames: int
    file_path: Path
    source_ae: str
    source_ip: str
    received_at: datetime
    content_sha256: str


@dataclass(frozen=True, slots=True)
class StudySummary:
    """Resumen usado por la API y el visualizador."""

    study_instance_uid: str
    patient_id: str
    patient_name: str
    study_date: str
    study_description: str
    modality: str
    instance_count: int
    first_received_at: datetime
    last_received_at: datetime
