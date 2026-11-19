"""Configuracion centralizada de la aplicacion."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Opciones de ejecucion leidas desde variables de entorno."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "POCUS DICOM Backend"
    environment: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    # La longitud real la debe definir el secret manager; se rechazan solo valores vacios.
    api_key: str = Field(default="change-me", min_length=1)
    data_dir: Path = Path("./data/dicom")
    database_path: Path = Path("./data/dicom/index.sqlite3")
    max_upload_size_mb: int = Field(default=512, gt=0)
    # Tiempo sin nuevas instancias necesario para considerar estable un estudio
    # antes de evaluar si quedó incompleto.
    study_stability_seconds: int = Field(default=5, ge=1, le=300)
    # Umbral de diagnóstico para estudios con total DICOM anunciado que aún
    # no han recibido todas sus instancias.
    study_incomplete_after_seconds: int = Field(default=60, ge=5, le=86400)
    dicom_ae_title: str = Field(default="POCUS_BACKEND", max_length=16)
    dicom_listen_host: str = "0.0.0.0"
    dicom_listen_port: int = Field(default=11112, gt=0, le=65535)
    # Se mantiene como texto CSV porque las variables de entorno son strings.
    dicom_allowed_calling_aets: str = ""
    dicom_max_pdu: int = Field(default=65536, gt=0)
    dicom_tls_cert_file: Path | None = None
    dicom_tls_key_file: Path | None = None
    dicom_tls_ca_file: Path | None = None
    dicom_tls_require_client_cert: bool = False

    @field_validator("dicom_tls_cert_file", "dicom_tls_key_file", "dicom_tls_ca_file", mode="before")
    @classmethod
    def empty_path_to_none(cls, value: object) -> object:
        """Convierte variables de entorno vacias en None."""
        return None if value in (None, "") else value

    def ensure_directories(self) -> None:
        """Crea directorios de datos antes de iniciar los servicios."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Devuelve una instancia cacheada para inyeccion consistente."""
    settings = Settings()
    settings.ensure_directories()
    return settings
