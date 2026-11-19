"""Genera un DICOM sintético y opcionalmente lo envia por C-STORE.

El estudio generado no representa un paciente real y sirve para probar el
receptor DICOM y el visor sin disponer de imagenes clinicas.
"""

import argparse
import ssl
from io import BytesIO
from pathlib import Path

from pydicom import dcmread
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.filewriter import dcmwrite
from pydicom.uid import ExplicitVRLittleEndian, generate_uid
from pynetdicom import AE
from pynetdicom.sop_class import Verification


def build_sample() -> FileDataset:
    """Crea una imagen US de 256x256 con un gradiente visual sencillo."""
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.6.1"
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dataset = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.SOPClassUID = meta.MediaStorageSOPClassUID
    dataset.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    dataset.StudyInstanceUID = generate_uid()
    dataset.SeriesInstanceUID = generate_uid()
    dataset.PatientID = "SAMPLE-POCUS"
    dataset.PatientName = "SAMPLE^PATIENT"
    dataset.Modality = "US"
    dataset.StudyDescription = "Prueba tecnica - no clinica"
    dataset.SeriesNumber = "1"
    dataset.InstanceNumber = "1"
    dataset.Rows = 256
    dataset.Columns = 256
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    dataset.BitsAllocated = 8
    dataset.BitsStored = 8
    dataset.HighBit = 7
    dataset.PixelRepresentation = 0
    dataset.PixelData = bytes((row + column) % 256 for row in range(256) for column in range(256))
    return dataset


def to_bytes(dataset: FileDataset) -> bytes:
    """Serializa el DICOM en formato de archivo estandar."""
    output = BytesIO()
    dcmwrite(output, dataset, enforce_file_format=True)
    return output.getvalue()


def send_store(
    dataset: FileDataset, host: str, port: int, calling_ae: str, called_ae: str,
    tls_context: ssl.SSLContext | None = None, tls_server_name: str | None = None,
) -> None:
    """Ejecuta C-ECHO y C-STORE contra el servidor configurado."""
    ae = AE(ae_title=calling_ae)
    ae.add_requested_context(Verification)
    ae.add_requested_context(dataset.SOPClassUID, dataset.file_meta.TransferSyntaxUID)
    tls_args = (tls_context, tls_server_name or host) if tls_context else None
    association = ae.associate(host, port, ae_title=called_ae, tls_args=tls_args)
    if not association.is_established:
        raise RuntimeError("No fue posible establecer la asociacion DICOM")
    try:
        echo_status = association.send_c_echo()
        if not echo_status or echo_status.Status != 0x0000:
            raise RuntimeError(f"C-ECHO fallo: {echo_status}")
        store_status = association.send_c_store(dataset)
        if not store_status or store_status.Status != 0x0000:
            raise RuntimeError(f"C-STORE fallo: {store_status}")
    finally:
        association.release()


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera y envia un DICOM sintetico")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=11112)
    parser.add_argument("--calling-ae", default="BUTTERFLY")
    parser.add_argument("--called-ae", default="POCUS_BACKEND")
    parser.add_argument("--tls-ca-cert", type=Path, help="Certificado del servidor DICOM-TLS que se va a validar")
    parser.add_argument("--tls-server-name", help="Nombre del certificado TLS cuando difiere del host TCP")
    parser.add_argument("--output", type=Path, help="Guarda una copia .dcm para probar el endpoint HTTP")
    args = parser.parse_args()

    dataset = build_sample()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(to_bytes(dataset))
        print(f"DICOM sintetico guardado en {args.output}")
    tls_context = ssl.create_default_context(cafile=str(args.tls_ca_cert)) if args.tls_ca_cert else None
    send_store(dataset, args.host, args.port, args.calling_ae, args.called_ae, tls_context, args.tls_server_name)
    print(f"C-ECHO y C-STORE correctos: {dataset.SOPInstanceUID}")


if __name__ == "__main__":
    main()
