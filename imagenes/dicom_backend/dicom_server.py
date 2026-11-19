"""Punto de entrada del proceso DICOM SCP."""

import logging

from imagenes.dicom_backend.container import get_container
from imagenes.dicom_backend.core.config import get_settings
from imagenes.dicom_backend.infrastructure.dicom_scp import DicomScpServer


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    container = get_container()
    DicomScpServer(settings, container.ingestion).start()


if __name__ == "__main__":
    main()
