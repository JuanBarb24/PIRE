"""Composicion de dependencias de la aplicacion."""

from functools import lru_cache

from imagenes.dicom_backend.application.services import DicomIngestionService, StudyQueryService
from imagenes.dicom_backend.core.config import Settings, get_settings
from imagenes.dicom_backend.infrastructure.renderer import DicomImageRenderer
from imagenes.dicom_backend.infrastructure.sqlite_repository import SQLiteDicomRepository


class Container:
    """Crea una instancia de cada adaptador por proceso."""

    def __init__(self, settings: Settings) -> None:
        repository = SQLiteDicomRepository(settings.database_path, settings.data_dir)
        self.ingestion = DicomIngestionService(repository)
        self.queries = StudyQueryService(repository)
        self.renderer = DicomImageRenderer()
        self.repository = repository


@lru_cache
def get_container() -> Container:
    return Container(get_settings())
