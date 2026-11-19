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


def test_viewer_uses_pire_routes_without_api_key_prompt():
    html = _study_body("1.2.3")
    assert "/imagenes/instancias/" in html
    assert "/imagenes/estudios/" in html
    assert "X-API-Key" not in html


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
    client = app.test_client()
    path = "/imagenes/instancias/" + instance.sop_instance_uid + "/render"
    assert client.get(path).status_code == 302
    with client.session_transaction() as sess:
        sess.update(user_id="auditor", username="auditor", role="auditor")
    assert client.get(path).status_code == 403
    with client.session_transaction() as sess:
        sess.update(user_id="admin", username="admin", role="super_admin")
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
    with client.session_transaction() as sess:
        sess.update(user_id="auditor", username="auditor", role="auditor")
    assert client.get(path).status_code == 200
    assert client.get("/imagenes/estudios/" + instance.study_instance_uid).status_code == 200
