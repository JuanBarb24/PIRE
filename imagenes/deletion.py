"""Eliminación coordinada de un estudio DICOM y su ImagingStudy FHIR."""

import requests

from config.settings import FHIR_BASE_URL
from imagenes.dicom_backend.container import get_container
from imagenes.links import StudyLinks


def delete_study(study_uid, links=None, container=None, fhir_base_url=None, session=None):
    links = links or StudyLinks()
    container = container or get_container()
    session = session or requests
    fhir_base_url = (fhir_base_url or FHIR_BASE_URL).rstrip("/")
    if not container.queries.get_study_status(study_uid):
        raise KeyError(study_uid)

    link = links.get(study_uid)
    if link and not links.mark_deleting(study_uid):
        raise ValueError("El estudio ya está en proceso de eliminación")
    try:
        if link:
            identifier = "urn:dicom:uid|urn:oid:" + study_uid
            response = session.get(
                f"{fhir_base_url}/ImagingStudy", params={"identifier": identifier}, timeout=10,
            )
            response.raise_for_status()
            matches = [entry["resource"] for entry in response.json().get("entry", [])]
            if len(matches) > 1:
                raise ValueError("Hay varios ImagingStudy para este UID; no se eliminó ninguno")
            if not matches and link["imagingstudy_id"]:
                response = session.get(
                    f"{fhir_base_url}/ImagingStudy/{link['imagingstudy_id']}", timeout=10,
                )
                if response.status_code != 404:
                    response.raise_for_status()
                    matches = [response.json()]
            if matches:
                resource = matches[0]
                if resource.get("subject", {}).get("reference") != "Patient/" + link["fhir_patient_id"]:
                    raise ValueError("El ImagingStudy pertenece a otro paciente")
                if not any(
                    item.get("system") == "urn:dicom:uid" and item.get("value") == "urn:oid:" + study_uid
                    for item in resource.get("identifier", [])
                ):
                    raise ValueError("El ImagingStudy no corresponde al UID DICOM")
                if link["imagingstudy_id"] and resource.get("id") != link["imagingstudy_id"]:
                    raise ValueError("El ImagingStudy no coincide con el vínculo local")
                response = session.delete(
                    f"{fhir_base_url}/ImagingStudy/{resource['id']}", timeout=20,
                )
                if response.status_code != 404:
                    response.raise_for_status()

        removed = container.queries.delete_study(study_uid)
        if not removed:
            raise ValueError("El estudio ya no contiene archivos DICOM")
        if link:
            links.remove(study_uid)
        return removed
    except Exception:
        if link:
            links.unmark_deleting(study_uid)
        raise
