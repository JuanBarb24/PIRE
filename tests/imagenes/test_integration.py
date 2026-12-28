"""Contratos DICOM/FHIR del módulo integrado, con datos sintéticos."""

import os
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-only")
os.environ.setdefault("DB_PASSWORD", "test-only")

import pytest

from imagenes.dicom_backend.application.services import DicomIngestionService, InvalidDicomError, StudyQueryService
from imagenes.dicom_backend.core.config import Settings
from imagenes.dicom_backend.infrastructure.renderer import DicomImageRenderer
from imagenes.dicom_backend.infrastructure.sqlite_repository import SQLiteDicomRepository
from imagenes.deletion import delete_study
from imagenes.fhir import sync_study
from imagenes.links import StudyLinks
from imagenes.sample_sender import build_sample
from imagenes.viewer_html import _study_body


class Container:
    def __init__(self, repo):
        self.repository = repo
        self.queries = StudyQueryService(repo)
        self.renderer = DicomImageRenderer()


class FHIR:
    def __init__(self):
        self.writes = []

    def get(self, *args, **kwargs):
        return Response({"entry": []})

    def put(self, url, json, **kwargs):
        self.writes.append((url, json))
        return Response(json)


class Response:
    def __init__(self, data):
        self.data = data
        self.status_code = 200

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


def setup(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", database_path=tmp_path / "index.sqlite3")
    repo = SQLiteDicomRepository(settings.database_path, settings.data_dir)
    return Container(repo), StudyLinks(settings.database_path)


def shorten_uids(sample):
    sample.StudyInstanceUID = "1.2.3"
    sample.SeriesInstanceUID = "1.2.3.1"
    sample.SOPInstanceUID = "1.2.3.1.1"
    sample.file_meta.MediaStorageSOPInstanceUID = sample.SOPInstanceUID
    return sample


def test_complete_study_syncs_one_imagingstudy_and_keeps_original(tmp_path):
    container, links = setup(tmp_path)
    sample = shorten_uids(build_sample())
    sample.NumberOfStudyRelatedInstances = 1
    instance = DicomIngestionService(container.repository).ingest_dataset(sample, "LOCALTEST", "127.0.0.1")
    links.link(instance.study_instance_uid, "patient-test", "operador")
    fhir = FHIR()
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "synced"
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "current"
    assert len(fhir.writes) == 1
    resource = fhir.writes[0][1]
    assert resource["subject"]["reference"] == "Patient/patient-test"
    assert resource["identifier"][0]["value"] == "urn:oid:" + instance.study_instance_uid
    assert resource["series"][0]["instance"][0]["uid"] == instance.sop_instance_uid
    assert container.repository.get_file_path(instance.sop_instance_uid).is_file()


def test_study_without_total_requires_explicit_confirmation_for_fhir(tmp_path):
    container, links = setup(tmp_path)
    sample = shorten_uids(build_sample())
    instance = DicomIngestionService(container.repository).ingest_dataset(sample, "LOCALTEST", "127.0.0.1")
    links.link(instance.study_instance_uid, "patient-test", "operador")
    fhir = FHIR()
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "pending_delivery"
    container.queries.confirm_delivery(instance.study_instance_uid, "operador")
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "synced"
    later = shorten_uids(build_sample())
    later.SOPInstanceUID = "1.2.3.1.2"
    later.file_meta.MediaStorageSOPInstanceUID = later.SOPInstanceUID
    later.InstanceNumber = "2"
    DicomIngestionService(container.repository).ingest_dataset(later, "LOCALTEST", "127.0.0.1")
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "synced"
    assert fhir.writes[-1][1]["status"] == "registered"
    container.queries.confirm_delivery(instance.study_instance_uid, "operador")
    assert sync_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == "synced"
    assert len(fhir.writes) == 3
    assert len({write[1]["id"] for write in fhir.writes}) == 1
    assert fhir.writes[-1][1]["numberOfInstances"] == 2
    assert fhir.writes[-1][1]["status"] == "available"


def test_rejects_unsafe_uid_before_constructing_file_path(tmp_path):
    container, _ = setup(tmp_path)
    sample = build_sample()
    sample.StudyInstanceUID = "../escape"
    with pytest.raises(InvalidDicomError):
        DicomIngestionService(container.repository).ingest_dataset(sample, "LOCALTEST", "127.0.0.1")


def test_delete_unlinked_study_removes_index_and_dicom_file(tmp_path):
    container, links = setup(tmp_path)
    instance = DicomIngestionService(container.repository).ingest_dataset(
        shorten_uids(build_sample()), "LOCALTEST", "127.0.0.1",
    )
    path = container.repository.get_file_path(instance.sop_instance_uid)
    assert delete_study(instance.study_instance_uid, links, container, "http://fhir.test", FHIR()) == 1
    assert not path.exists()
    assert container.queries.get_study_status(instance.study_instance_uid) is None


def test_delete_linked_study_deletes_matching_fhir_resource(tmp_path):
    container, links = setup(tmp_path)
    instance = DicomIngestionService(container.repository).ingest_dataset(
        shorten_uids(build_sample()), "LOCALTEST", "127.0.0.1",
    )
    links.link(instance.study_instance_uid, "patient-test", "operador")

    class FhirWithStudy(FHIR):
        def __init__(self):
            super().__init__()
            self.deleted = []

        def get(self, *args, **kwargs):
            return Response({"entry": [{"resource": {
                "id": "imaging-test", "subject": {"reference": "Patient/patient-test"},
                "identifier": [{"system": "urn:dicom:uid", "value": "urn:oid:" + instance.study_instance_uid}],
            }}]})

        def delete(self, url, **kwargs):
            self.deleted.append(url)
            return Response({})

    fhir = FhirWithStudy()
    assert delete_study(instance.study_instance_uid, links, container, "http://fhir.test", fhir) == 1
    assert fhir.deleted == ["http://fhir.test/ImagingStudy/imaging-test"]
    assert links.get(instance.study_instance_uid) is None
    assert container.queries.get_study_status(instance.study_instance_uid) is None


def test_delete_linked_study_keeps_dicom_when_fhir_patient_differs(tmp_path):
    container, links = setup(tmp_path)
    instance = DicomIngestionService(container.repository).ingest_dataset(
        shorten_uids(build_sample()), "LOCALTEST", "127.0.0.1",
    )
    links.link(instance.study_instance_uid, "patient-test", "operador")

    class FhirWithWrongPatient(FHIR):
        def get(self, *args, **kwargs):
            return Response({"entry": [{"resource": {
                "id": "imaging-test", "subject": {"reference": "Patient/other"},
                "identifier": [{"system": "urn:dicom:uid", "value": "urn:oid:" + instance.study_instance_uid}],
            }}]})

    with pytest.raises(ValueError, match="otro paciente"):
        delete_study(instance.study_instance_uid, links, container, "http://fhir.test", FhirWithWrongPatient())
    assert links.get(instance.study_instance_uid)["deleting"] == 0
    assert container.queries.get_study_status(instance.study_instance_uid)
    assert container.repository.get_file_path(instance.sop_instance_uid).is_file()


def test_viewer_uses_pire_routes_without_api_key_prompt():
    html = _study_body("1.2.3")
    assert "/imagenes/instancias/" in html
    assert "/imagenes/estudios/" in html
    assert "X-API-Key" not in html


def test_multiframe_render_reads_requested_frame_from_file(tmp_path):
    container, _ = setup(tmp_path)
    sample = shorten_uids(build_sample())
    sample.NumberOfFrames = 49
    sample.PixelData *= 49
    instance = DicomIngestionService(container.repository).ingest_dataset(sample, "LOCALTEST", "127.0.0.1")
    header = container.repository.get_dataset_header(instance.sop_instance_uid)
    path = container.repository.get_file_path(instance.sop_instance_uid)
    image = container.renderer.render_png(header, frame=48, pixel_source=path)
    assert image.startswith(b"\x89PNG\r\n\x1a\n")


def test_flask_viewer_requires_pire_session_and_image_permission(tmp_path, monkeypatch):
    import importlib
    from flask import Flask
    from jinja2 import ChoiceLoader, DictLoader
    from auth import user_manager, audit_manager

    monkeypatch.setattr(user_manager.UserManager, "_ensure_table_exists", lambda self: None)
    monkeypatch.setattr(audit_manager.AuditManager, "_ensure_table_exists", lambda self: None)
    routes = importlib.import_module("imagenes.routes")
    container, links = setup(tmp_path)
    sample = shorten_uids(build_sample())
    sample.NumberOfStudyRelatedInstances = 1
    instance = DicomIngestionService(container.repository).ingest_dataset(sample, "LOCALTEST", "127.0.0.1")
    monkeypatch.setattr(routes, "get_container", lambda: container)
    monkeypatch.setattr(routes, "StudyLinks", lambda: links)
    monkeypatch.setattr(routes, "_audit", lambda *args, **kwargs: None)
    app = Flask(__name__, template_folder=str(Path(__file__).parents[2] / "templates"))
    app.secret_key = "test-only"
    app.jinja_env.globals["csrf_token"] = lambda: "test"
    app.jinja_loader = ChoiceLoader([DictLoader({"base.html": "{% block content %}{% endblock %}"}), app.jinja_loader])
    app.register_blueprint(routes.imagenes_bp)
    app.add_url_rule("/login", "login", lambda: "login")
    app.add_url_rule("/", "index", lambda: "index")
    client = app.test_client()
    path = "/imagenes/instancias/" + instance.sop_instance_uid + "/render"
    assert client.get(path).status_code == 302
    with client.session_transaction() as sess:
        sess.update(user_id="auditor", username="auditor", role="auditor")
    # En PIRE, require_permission redirige (302) con un flash en vez de
    # abortar con 403; los abort(403) propios de imagenes/ siguen igual.
    assert client.get(path).status_code in (302, 403)
    with client.session_transaction() as sess:
        sess.update(user_id="admin", username="admin", role="super_admin")
    assert b"Eliminar" in client.get("/imagenes").data
    monkeypatch.setattr(routes.PatientService, "search_by_identifier", staticmethod(
        lambda document: {"id": "patient-test", "name": [{"given": ["Prueba"], "family": "Local"}],
                          "identifier": [{"value": document}]}))
    monkeypatch.setattr(routes, "_try_sync", lambda uid: "pending_delivery")
    review = client.get("/imagenes/estudios/" + instance.study_instance_uid + "/candidato?documento=TEST-DICOM-001")
    assert review.status_code == 200
    assert b"Patient/patient-test" in review.data
    linked = client.post("/imagenes/estudios/" + instance.study_instance_uid + "/vincular",
                         data={"documento": "TEST-DICOM-001", "patient_id": "patient-test"})
    assert linked.status_code == 302
    assert links.get(instance.study_instance_uid)["fhir_patient_id"] == "patient-test"
    patient_page = client.get("/imagenes/pacientes/patient-test")
    assert patient_page.status_code == 200
    assert b"Ver relaci" in patient_page.data
    assert instance.study_instance_uid.encode() in patient_page.data
    assert instance.sop_instance_uid.encode() in patient_page.data
    state = client.get("/imagenes/estudios/" + instance.study_instance_uid + "/state")
    assert state.json["pire_patient_id"] == "patient-test"
    with client.session_transaction() as sess:
        sess.update(user_id="auditor", username="auditor", role="auditor")
    assert client.get(path).status_code == 200
    assert client.get("/imagenes/estudios/" + instance.study_instance_uid).status_code == 200
    delete_path = "/imagenes/estudios/" + instance.study_instance_uid + "/eliminar"
    assert client.post(delete_path).status_code in (302, 403)
    assert container.queries.get_study_status(instance.study_instance_uid)  # el auditor no pudo borrarlo
    with client.session_transaction() as sess:
        sess.update(user_id="admin", username="admin", role="super_admin")
    monkeypatch.setattr(routes, "delete_study", lambda uid: 1)
    assert client.post(delete_path).status_code == 302
