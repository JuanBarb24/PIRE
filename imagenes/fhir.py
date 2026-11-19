"""Publicación idempotente de estudios DICOM como ImagingStudy R4."""

import hashlib
import requests

from config.settings import FHIR_BASE_URL
from imagenes.dicom_backend.container import get_container
from imagenes.links import StudyLinks


def build_imaging_study(study, patient_id, resource_id, publication_status="available"):
    series = {}
    for item in study["instances"]:
        uid = item["series_instance_uid"]
        group = series.setdefault(uid, {
            "uid": uid,
            "modality": {"system": "http://dicom.nema.org/resources/ontology/DCM", "code": item["modality"] or "OT"},
            "instance": [],
        })
        instance = {
            "uid": item["sop_instance_uid"],
            "sopClass": {"system": "urn:ietf:rfc:3986", "code": "urn:oid:" + item["sop_class_uid"]},
        }
        if str(item.get("instance_number") or "").isdigit():
            instance["number"] = int(item["instance_number"])
        group["instance"].append(instance)
    for group in series.values():
        group["numberOfInstances"] = len(group["instance"])
    result = {
        "resourceType": "ImagingStudy", "id": resource_id, "status": publication_status,
        "identifier": [{"system": "urn:dicom:uid", "value": "urn:oid:" + study["study_instance_uid"]}],
        "subject": {"reference": "Patient/" + patient_id},
        "numberOfSeries": len(series), "numberOfInstances": len(study["instances"]),
        "series": list(series.values()),
    }
    if study.get("study_description"):
        result["description"] = study["study_description"]
    study_date = study.get("study_date") or ""
    if len(study_date) == 8 and study_date.isdigit():
        result["started"] = f"{study_date[:4]}-{study_date[4:6]}-{study_date[6:8]}"
    return result


def sync_study(study_uid, links=None, container=None, fhir_base_url=None, session=None):
    links = links or StudyLinks()
    container = container or get_container()
    fhir_base_url = (fhir_base_url or FHIR_BASE_URL).rstrip("/")
    session = session or requests
    link = links.get(study_uid)
    if not link:
        return "unlinked"
    if link.get("deleting"):
        return "deleting"
    status = container.queries.get_study_status(study_uid)
    if not status:
        links.failed(study_uid, "El estudio DICOM ya no existe")
        return "missing"
    ready_for_fhir = status["is_ready"] and status["completion_source"] in {"dicom_expected_count", "manual_confirmation"}
    if not ready_for_fhir and not link["imagingstudy_id"]:
        return "pending_delivery"
    publication_status = "available" if ready_for_fhir else "registered"
    study = container.queries.get_study(study_uid)
    fingerprint_data = "|".join(sorted(i["sop_instance_uid"] + ":" + i["content_sha256"] for i in study["instances"]))
    fingerprint = hashlib.sha256((link["fhir_patient_id"] + "|" + publication_status + "|" + fingerprint_data).encode()).hexdigest()
    if fingerprint == link["synced_fingerprint"]:
        return "current"
    identifier = "urn:dicom:uid|urn:oid:" + study_uid
    response = session.get(f"{fhir_base_url}/ImagingStudy", params={"identifier": identifier}, timeout=10)
    response.raise_for_status()
    matches = [e["resource"] for e in response.json().get("entry", [])]
    if len(matches) > 1:
        raise ValueError("Existen varios ImagingStudy con el mismo StudyInstanceUID")
    if matches and matches[0].get("subject", {}).get("reference") != "Patient/" + link["fhir_patient_id"]:
        raise ValueError("El StudyInstanceUID ya está publicado para otro paciente")
    resource_id = link["imagingstudy_id"] or (matches[0]["id"] if matches else "pire-dicom-" + hashlib.sha256(study_uid.encode()).hexdigest()[:32])
    if matches and matches[0]["id"] != resource_id:
        raise ValueError("El identificador DICOM ya pertenece a otro ImagingStudy")
    payload = build_imaging_study(study, link["fhir_patient_id"], resource_id, publication_status)
    current_link = links.get(study_uid)
    if not current_link or current_link.get("deleting"):
        return "deleting"
    response = session.put(
        f"{fhir_base_url}/ImagingStudy/{resource_id}", json=payload,
        headers={"Content-Type": "application/fhir+json"}, timeout=20,
    )
    response.raise_for_status()
    links.synced(study_uid, resource_id, fingerprint)
    return "synced"


def sync_all(links=None):
    links = links or StudyLinks()
    results = {}
    for link in links.pending():
        uid = link["study_uid"]
        try:
            results[uid] = sync_study(uid, links=links)
        except Exception as exc:
            links.failed(uid, exc)
            results[uid] = "error"
    return results
