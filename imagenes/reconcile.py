"""Vincula automáticamente pacientes DICOM con Patient de PIRE en Blaze."""

import re
import unicodedata
from datetime import datetime

import requests

from config.settings import FHIR_BASE_URL
from imagenes.dicom_backend.application.metadata import parse_patient_name
from imagenes.dicom_backend.container import get_container
from imagenes.links import StudyLinks


def _normalize(value):
    plain = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", plain)


def _birth_date(value):
    try:
        return datetime.strptime(str(value), "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def _gender(value):
    return {"M": "male", "F": "female", "O": "other"}.get(str(value or "").upper(), "unknown")


def _name_matches(patient, name):
    given = _normalize(" ".join(filter(None, [name["given_name"], name["middle_name"]])))
    family = _normalize(name["family_name"])
    if not given or not family:
        return False
    for item in patient.get("name", []):
        mother = next((extension.get("valueString", "")
                       for extension in item.get("_family", {}).get("extension", [])
                       if "mothers-family" in extension.get("url", "").lower()
                       or "mothersfamilyname" in extension.get("url", "").lower()), "")
        families = (item.get("family", ""), f'{item.get("family", "")} {mother}')
        if _normalize(" ".join(item.get("given", []))) == given and any(
            _normalize(value) == family for value in families
        ):
            return True
    return False


def _is_dicom_import(patient):
    return any(tag.get("system") == "https://pire.local/codes/source"
               and tag.get("code") == "dicom-import"
               for tag in patient.get("meta", {}).get("tag", []))


def _search(session, base_url, **params):
    response = session.get(f"{base_url}/Patient", params=params, timeout=10)
    response.raise_for_status()
    bundle = response.json()
    if any(link.get("relation") == "next" for link in bundle.get("link", [])):
        raise ValueError("La búsqueda FHIR tiene más resultados de los que se pueden verificar")
    return [item["resource"] for item in bundle.get("entry", [])]


def _match_demographics(session, base_url, name, birth_date, gender):
    if not name["family_name"] or not name["given_name"] or not birth_date:
        return None
    candidates = _search(session, base_url, birthdate=birth_date, _count=100)
    matches = []
    for patient in candidates:
        if not _name_matches(patient, name):
            continue
        if gender != "unknown" and patient.get("gender") not in (None, "unknown", gender):
            raise ValueError("Existe un paciente con el mismo nombre y nacimiento, pero sexo diferente")
        matches.append(patient)
    if len(matches) > 1:
        pire_matches = [patient for patient in matches if not _is_dicom_import(patient)]
        if len(pire_matches) == 1:
            return pire_matches[0]
        raise ValueError("Hay varios pacientes FHIR con el mismo nombre y nacimiento")
    return matches[0] if matches else None


def _prefer_pire_patient(session, base_url, patient, name, birth_date, gender):
    if not patient or not _is_dicom_import(patient):
        return patient
    matched = _match_demographics(session, base_url, name, birth_date, gender)
    return matched if matched and not _is_dicom_import(matched) else patient


def _assert_compatible(patient, name, birth_date, gender, allow_birth_mismatch=False):
    name_matches = _name_matches(patient, name)
    if name["family_name"] and name["given_name"] and patient.get("name") and not name_matches:
        raise ValueError("El nombre DICOM no coincide con el paciente FHIR")
    if gender != "unknown" and patient.get("gender") not in (None, "unknown", gender):
        raise ValueError("El sexo DICOM no coincide con el paciente FHIR")
    if birth_date and patient.get("birthDate") and patient["birthDate"] != birth_date:
        if not (allow_birth_mismatch and name_matches and gender != "unknown"
                and patient.get("gender") == gender):
            raise ValueError("El nacimiento DICOM no coincide con el paciente FHIR")
        return "La fecha de nacimiento del DICOM difiere de la registrada en PIRE; revisar datos del PACS."
    return None


def reconcile_study(study_uid, links=None, container=None, fhir_base_url=None, session=None):
    links = links or StudyLinks()
    container = container or get_container()
    session = session or requests
    base_url = (fhir_base_url or FHIR_BASE_URL).rstrip("/")
    if links.get(study_uid):
        return "linked"
    study = container.queries.get_study(study_uid)
    if not study:
        raise KeyError(study_uid)
    dicom_id = str(study.get("patient_id") or "").strip()
    if not dicom_id:
        raise ValueError("El DICOM no informa PatientID; no se puede crear un paciente estable")
    source_ae = re.sub(r"[^A-Za-z0-9_-]", "", study.get("source_ae") or "") or "UNKNOWN"
    system = f"https://pire.local/identifier/dicom-patient-id/{source_ae.lower()}"
    name = parse_patient_name(study.get("patient_name"))
    birth_date = _birth_date(study.get("patient_birth_date"))
    gender = _gender(study.get("patient_sex"))
    numeric_document = bool(re.fullmatch(r"[0-9]{5,20}", dicom_id))
    patient_id = links.patient_for_dicom(source_ae, dicom_id)
    if patient_id:
        response = session.get(f"{base_url}/Patient/{patient_id}", timeout=10)
        response.raise_for_status()
        patient = response.json()
        preferred = _prefer_pire_patient(session, base_url, patient, name, birth_date, gender)
        if preferred["id"] != patient_id:
            links.rebind_dicom_patient(source_ae, dicom_id, patient_id, preferred["id"])
            patient = preferred
            patient_id = preferred["id"]
        document_matches = numeric_document and any(identifier.get("value") == dicom_id
            for identifier in patient.get("identifier", []))
        warning = _assert_compatible(patient, name, birth_date, gender, document_matches)
    else:
        matches = _search(session, base_url, identifier=f"{system}|{dicom_id}", _count=2)
        if len(matches) > 1:
            raise ValueError("El PatientID DICOM coincide con varios pacientes FHIR")
        patient = _prefer_pire_patient(session, base_url, matches[0] if matches else None,
                                       name, birth_date, gender)
        matched_document = False
        if not patient and numeric_document:
            matches = _search(session, base_url, identifier=dicom_id, _count=2)
            if len(matches) > 1:
                raise ValueError("El documento DICOM coincide con varios pacientes FHIR")
            patient = matches[0] if matches else None
            matched_document = bool(patient)
        if not patient:
            patient = _match_demographics(session, base_url, name, birth_date, gender)
        if not patient:
            resource = {
                "resourceType": "Patient", "active": True,
                "identifier": [{"system": system, "value": dicom_id,
                                "type": {"coding": [{"system": "https://pire.local/codes/identifier-type", "code": "DICOM"}]}}],
                "meta": {"tag": [{"system": "https://pire.local/codes/source", "code": "dicom-import"}]},
            }
            if name["family_name"] or name["given_name"]:
                resource["name"] = [{"family": name["family_name"],
                                     "given": list(filter(None, [name["given_name"], name["middle_name"]]))}]
            if birth_date:
                resource["birthDate"] = birth_date
            if gender != "unknown":
                resource["gender"] = gender
            response = session.post(
                f"{base_url}/Patient", json=resource,
                headers={"Content-Type": "application/fhir+json",
                         "If-None-Exist": f"identifier={system}|{dicom_id}"}, timeout=20,
            )
            response.raise_for_status()
            patient = response.json()
        warning = _assert_compatible(patient, name, birth_date, gender, matched_document)
        patient_id = patient["id"]
        links.bind_dicom_patient(source_ae, dicom_id, patient_id)
    links.link(study_uid, patient_id, "dicom-auto")
    links.set_reconciliation_warning(study_uid, warning)
    links.clear_reconciliation_error(study_uid)
    return "linked"


def reconcile_all(links=None, container=None, fhir_base_url=None, session=None):
    links = links or StudyLinks()
    container = container or get_container()
    results = {}
    offset = 0
    while True:
        studies = container.queries.list_studies(limit=100, offset=offset)
        for summary in studies:
            uid = summary.study_instance_uid
            if links.get(uid):
                continue
            try:
                results[uid] = reconcile_study(uid, links, container, fhir_base_url, session)
            except Exception as exc:
                links.set_reconciliation_error(uid, exc)
                results[uid] = "error"
        if len(studies) < 100:
            return results
        offset += len(studies)
