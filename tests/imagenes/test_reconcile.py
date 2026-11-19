"""Conciliación automática de pacientes con DICOM sintético."""

import os

os.environ.setdefault("SECRET_KEY", "test-only")
os.environ.setdefault("DB_PASSWORD", "test-only")

import pytest

from imagenes.dicom_backend.application.services import DicomIngestionService, StudyQueryService
from imagenes.dicom_backend.infrastructure.sqlite_repository import SQLiteDicomRepository
from imagenes.links import StudyLinks
from imagenes.reconcile import reconcile_study
from imagenes.sample_sender import build_sample


class Response:
    def __init__(self, data, status=200):
        self.data = data
        self.status_code = status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class Fhir:
    def __init__(self, patients=()):
        self.patients = list(patients)
        self.created = 0

    def get(self, url, params=None, **kwargs):
        if "/Patient/" in url:
            patient_id = url.rsplit("/", 1)[-1]
            patient = next((p for p in self.patients if p["id"] == patient_id), None)
            return Response(patient, 200) if patient else Response({}, 404)
        matches = self.patients
        if params and params.get("identifier"):
            token = params["identifier"]
            matches = [p for p in matches if any(
                (f"{i.get('system')}|{i.get('value')}" == token if "|" in token else i.get("value") == token)
                for i in p.get("identifier", [])
            )]
        if params and params.get("birthdate"):
            matches = [p for p in matches if p.get("birthDate") == params["birthdate"]]
        if params and params.get("family"):
            matches = [p for p in matches if any(
                n.get("family", "").lower() == params["family"].lower() for n in p.get("name", [])
            )]
        return Response({"entry": [{"resource": p} for p in matches]})

    def post(self, url, json, **kwargs):
        self.created += 1
        patient = {**json, "id": f"created-{self.created}"}
        self.patients.append(patient)
        return Response(patient, 201)


def setup(tmp_path, *, patient_id="BUTTERFLY-123", patient_name="Prueba^Ana", patient_sex="F"):
    repository = SQLiteDicomRepository(tmp_path / "index.sqlite3", tmp_path / "dicom")
    container = type("Container", (), {"repository": repository, "queries": StudyQueryService(repository)})()
    links = StudyLinks(tmp_path / "index.sqlite3")
    sample = build_sample()
    sample.StudyInstanceUID = "1.2.3"
    sample.SeriesInstanceUID = "1.2.3.1"
    sample.SOPInstanceUID = "1.2.3.1.1"
    sample.file_meta.MediaStorageSOPInstanceUID = sample.SOPInstanceUID
    sample.PatientID = patient_id
    sample.PatientName = patient_name
    sample.PatientBirthDate = "19920423"
    sample.PatientSex = patient_sex
    instance = DicomIngestionService(repository).ingest_dataset(sample, "BUTTERFLY", "127.0.0.1")
    return container, links, instance.study_instance_uid


def test_creates_basic_fhir_patient_and_links_received_study(tmp_path):
    container, links, uid = setup(tmp_path)
    fhir = Fhir()
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert fhir.created == 1
    assert links.get(uid)["fhir_patient_id"] == "created-1"
    assert fhir.patients[0]["birthDate"] == "1992-04-23"
    assert fhir.patients[0]["identifier"][0]["value"] == "BUTTERFLY-123"
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert fhir.created == 1


def test_uses_existing_patient_with_same_name_birth_and_sex(tmp_path):
    container, links, uid = setup(tmp_path)
    existing = {
        "id": "existing", "identifier": [{"system": "urn:official", "value": "123456789"}],
        "name": [{"family": "Prueba", "given": ["Ana"]}],
        "birthDate": "1992-04-23", "gender": "female",
    }
    fhir = Fhir([existing])
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert links.get(uid)["fhir_patient_id"] == "existing"
    assert fhir.created == 0


def test_uses_existing_patient_with_dicom_identifier(tmp_path):
    container, links, uid = setup(tmp_path)
    existing = {
        "id": "existing", "identifier": [{
            "system": "https://pire.local/identifier/dicom-patient-id/butterfly",
            "value": "BUTTERFLY-123",
        }],
        "name": [{"family": "Prueba", "given": ["Ana"]}],
        "birthDate": "1992-04-23", "gender": "female",
    }
    fhir = Fhir([existing])
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert links.get(uid)["fhir_patient_id"] == "existing"
    assert fhir.created == 0


def test_demographics_match_pire_second_surname_extension(tmp_path):
    container, links, uid = setup(tmp_path, patient_name="Gonzalez Caro^Fredy Alejandro", patient_sex="M")
    existing = {
        "id": "existing", "name": [{"family": "GONZALEZ", "given": ["FREDY", "ALEJANDRO"],
                                   "_family": {"extension": [{
                                       "url": "http://hl7.org/fhir/StructureDefinition/humanname-mothers-family",
                                       "valueString": "CARO"}]}}],
        "birthDate": "1992-04-23", "gender": "male",
    }
    fhir = Fhir([existing])
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert links.get(uid)["fhir_patient_id"] == "existing"
    assert fhir.created == 0


def test_existing_dicom_crosswalk_prefers_original_pire_patient(tmp_path):
    dicom_id = "0ab194f5-c1d8-4dac-a731-5bb16717763d"
    container, links, uid = setup(tmp_path, patient_id=dicom_id,
                                  patient_name="Gonzalez Caro^Fredy^Alejandro", patient_sex="M")
    original = {
        "id": "original", "identifier": [{"value": "1014456789"}],
        "name": [{"family": "GONZALEZ", "given": ["FREDY ALEJANDRO"],
                  "_family": {"extension": [{
                      "url": "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionMothersFamilyName",
                      "valueString": "CARO"}]}}],
        "birthDate": "1992-04-23", "gender": "male",
    }
    imported = {
        "id": "imported", "identifier": [{
            "system": "https://pire.local/identifier/dicom-patient-id/butterfly",
            "value": dicom_id}],
        "name": [{"family": "Gonzalez Caro", "given": ["Fredy", "Alejandro"]}],
        "birthDate": "1992-04-23", "gender": "male",
        "meta": {"tag": [{"system": "https://pire.local/codes/source", "code": "dicom-import"}]},
    }
    links.bind_dicom_patient("BUTTERFLY", dicom_id, "imported")
    fhir = Fhir([original, imported])
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert links.get(uid)["fhir_patient_id"] == "original"
    assert links.patient_for_dicom("BUTTERFLY", dicom_id) == "original"
    assert fhir.created == 0


def test_crosswalk_with_existing_study_requires_explicit_reassignment(tmp_path):
    _, links, uid = setup(tmp_path)
    links.bind_dicom_patient("BUTTERFLY", "BUTTERFLY-123", "imported")
    links.link(uid, "imported", "dicom-auto")
    with pytest.raises(ValueError, match="requieren traslado"):
        links.rebind_dicom_patient("BUTTERFLY", "BUTTERFLY-123", "imported", "original")
    assert links.patient_for_dicom("BUTTERFLY", "BUTTERFLY-123") == "imported"


def test_patient_crosswalk_cleanup_preserves_linked_studies(tmp_path):
    _, links, uid = setup(tmp_path)
    links.bind_dicom_patient("BUTTERFLY", "BUTTERFLY-123", "imported")
    links.link(uid, "imported", "dicom-auto")
    with pytest.raises(ValueError, match="todavía tiene estudios"):
        links.remove_patient_crosswalks("imported")
    assert links.patient_for_dicom("BUTTERFLY", "BUTTERFLY-123") == "imported"
    links.remove(uid)
    links.remove_patient_crosswalks("imported")
    assert links.patient_for_dicom("BUTTERFLY", "BUTTERFLY-123") is None


def test_ambiguous_demographics_do_not_create_or_link(tmp_path):
    container, links, uid = setup(tmp_path)
    patients = [
        {"id": value, "name": [{"family": "Prueba", "given": ["Ana"]}],
         "birthDate": "1992-04-23", "gender": "female"}
        for value in ("first", "second")
    ]
    fhir = Fhir(patients)
    with pytest.raises(ValueError, match="varios pacientes"):
        reconcile_study(uid, links, container, "http://fhir.test", fhir)
    assert links.get(uid) is None
    assert fhir.created == 0


def test_conflicting_sex_does_not_create_duplicate(tmp_path):
    container, links, uid = setup(tmp_path)
    existing = {
        "id": "existing", "name": [{"family": "Prueba", "given": ["Ana"]}],
        "birthDate": "1992-04-23", "gender": "male",
    }
    fhir = Fhir([existing])
    with pytest.raises(ValueError, match="sexo diferente"):
        reconcile_study(uid, links, container, "http://fhir.test", fhir)
    assert links.get(uid) is None
    assert fhir.created == 0


def test_document_and_full_name_link_with_birth_warning(tmp_path):
    container, links, uid = setup(tmp_path, patient_id="1014456789",
                                  patient_name="Gonzalez Caro^Fredy Alejandro", patient_sex="M")
    # El segundo apellido de PIRE está en una extensión FHIR de HumanName.
    existing = {
        "id": "existing", "identifier": [{"system": "urn:official", "value": "1014456789"}],
        "name": [{"family": "GONZALEZ", "given": ["FREDY", "ALEJANDRO"],
                  "_family": {"extension": [{"url": "http://hl7.org/fhir/StructureDefinition/humanname-mothers-family",
                                               "valueString": "CARO"}]}}],
        "birthDate": "1991-04-23", "gender": "male",
    }
    fhir = Fhir([existing])
    assert reconcile_study(uid, links, container, "http://fhir.test", fhir) == "linked"
    assert links.get(uid)["fhir_patient_id"] == "existing"
    assert "nacimiento" in links.reconciliation_warning(uid)
    assert fhir.created == 0


def test_document_with_different_name_cannot_link(tmp_path):
    container, links, uid = setup(tmp_path, patient_id="1014456789")
    existing = {
        "id": "existing", "identifier": [{"system": "urn:official", "value": "1014456789"}],
        "name": [{"family": "Otra", "given": ["Persona"]}],
        "birthDate": "1991-04-23", "gender": "female",
    }
    fhir = Fhir([existing])
    with pytest.raises(ValueError, match="nombre"):
        reconcile_study(uid, links, container, "http://fhir.test", fhir)
    assert links.get(uid) is None
    assert fhir.created == 0
