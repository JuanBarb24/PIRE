"""Serializacion segura de metadatos DICOM para API y visor.

El pixel data no se incluye en esta representacion. Las imagenes se sirven
por separado como PNG y el DICOM original continua disponible mediante su
ruta de descarga. Esto evita devolver payloads enormes en cada consulta del
visor, especialmente para estudios con cine o multiples frames.
"""

from datetime import date, datetime, time
from typing import Any

from pydicom.dataset import Dataset
from pydicom.multival import MultiValue
from pydicom.sequence import Sequence


# PixelData y otros blobs pueden ocupar varios megabytes y no son metadatos.
_BULK_DATA_KEYWORDS = {
    "PixelData",
    "FloatPixelData",
    "DoubleFloatPixelData",
    "EncapsulatedDocument",
    "OverlayData",
    "WaveformData",
}


def serialize_dataset(dataset: Dataset) -> list[dict[str, Any]]:
    """Convierte todos los elementos DICOM no binarios a objetos JSON."""
    return [_serialize_element(element) for element in dataset]


def parse_patient_name(value: Any) -> dict[str, str]:
    """Separa PatientName usando los cinco componentes definidos por DICOM.

    El formato es: apellido^nombre^segundo nombre^prefijo^sufijo. Se conserva
    ``raw`` para auditoria y se genera ``display_name`` sin prefijo ni sufijo.
    """
    raw = "" if value is None else str(value)
    # DICOM PN puede tener representaciones alfabetica, ideografica y fonetica
    # separadas por '='; para mostrar el paciente usamos la alfabetica.
    alphabetic = raw.split("=", 1)[0]
    components = alphabetic.split("^")[:5]
    components.extend([""] * (5 - len(components)))
    family_name, given_name, middle_name, name_prefix, name_suffix = components
    display_name = " ".join(part for part in (given_name, middle_name, family_name) if part).strip()
    return {
        "raw": raw,
        "family_name": family_name,
        "given_name": given_name,
        "middle_name": middle_name,
        "name_prefix": name_prefix,
        "name_suffix": name_suffix,
        "display_name": display_name or raw or "Paciente sin nombre",
    }


def _serialize_element(element) -> dict[str, Any]:
    """Serializa un elemento conservando tag, keyword, nombre, VR y valor."""
    value: Any
    if element.keyword in _BULK_DATA_KEYWORDS:
        value = f"<datos binarios omitidos: {len(element.value)} bytes>"
    else:
        value = _serialize_value(element.value)
    return {
        "tag": f"({element.tag.group:04X},{element.tag.element:04X})",
        "keyword": element.keyword or "",
        "name": element.name,
        "vr": element.VR,
        "value": value,
    }


def _serialize_value(value: Any) -> Any:
    """Normaliza valores simples, listas y secuencias para JSON."""
    if isinstance(value, Sequence):
        return [{"elements": serialize_dataset(item)} for item in value]
    if isinstance(value, Dataset):
        return {"elements": serialize_dataset(value)}
    if isinstance(value, (MultiValue, list, tuple)):
        return [_serialize_value(item) for item in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<datos binarios omitidos: {len(value)} bytes>"
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if value is None:
        return None
    return str(value)
