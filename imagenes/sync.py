"""Worker de sincronización FHIR: python -m imagenes.sync [--once]."""

import logging
import sys
import time

from imagenes.fhir import sync_all
from imagenes.reconcile import reconcile_all


def main():
    logging.basicConfig(level=logging.INFO)
    once = "--once" in sys.argv
    while True:
        logging.info("Conciliación DICOM/Patient: %s", reconcile_all())
        logging.info("Sincronización DICOM/FHIR: %s", sync_all())
        if once:
            return
        time.sleep(5)


if __name__ == "__main__":
    main()
