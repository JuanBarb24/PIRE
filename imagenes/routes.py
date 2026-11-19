"""Bandeja y visor DICOM dentro de la sesión de PIRE."""

from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, send_file, session, url_for

from auth.audit_manager import AuditManager
from auth.auth_service import ROLE_PERMISSIONS
from auth.decorators import login_required, require_permission
from imagenes.dicom_backend.container import get_container
from imagenes.deletion import delete_study
from imagenes.fhir import sync_study
from imagenes.links import StudyLinks
from imagenes.viewer_html import _LANGUAGE_SCRIPT, _study_body, _study_loading_body
from services.patient_service import PatientService


imagenes_bp = Blueprint("imagenes", __name__, url_prefix="/imagenes", template_folder="templates", static_folder="static")


def _can(action):
    return action in ROLE_PERMISSIONS.get(session.get("role"), {}).get("imaging", [])


def _access_study(study_uid):
    link = StudyLinks().get(study_uid)
    if not link and not _can("link"):
        abort(403)
    if link and not _can("read"):
        abort(403)
    return link


def _audit(action, uid, details=""):
    AuditManager().log_action(
        user_id=session.get("user_id", ""), username=session.get("username", ""),
        action=action, resource_type="ImagingStudy", resource_id=uid,
        details=details, ip_address=request.remote_addr or "",
    )


def _try_sync(uid):
    try:
        return sync_study(uid)
    except Exception as exc:
        StudyLinks().failed(uid, exc)
        return "error"


@imagenes_bp.get("")
@login_required
@require_permission("imaging", "read")
def lista():
    container = get_container()
    links = StudyLinks()
    studies = container.queries.list_study_statuses(limit=100, offset=0)
    rows = []
    for item in studies:
        link = links.get(item["study_instance_uid"])
        if link or _can("link"):
            rows.append({**item, "link": link, "reconciliation_error": links.reconciliation_error(item["study_instance_uid"]),
                         "reconciliation_warning": links.reconciliation_warning(item["study_instance_uid"])})
    return render_template("imagenes/lista.html", studies=rows, can_delete=_can("delete"))


@imagenes_bp.get("/estado")
@login_required
@require_permission("imaging", "read")
def estado():
    links = StudyLinks()
    studies = get_container().queries.list_study_statuses(limit=100, offset=0)
    return jsonify({"items": [item for item in studies if links.get(item["study_instance_uid"]) or _can("link")]})


@imagenes_bp.get("/pacientes/<patient_id>")
@login_required
@require_permission("imaging", "read")
def paciente(patient_id):
    links = StudyLinks().for_patient(patient_id)
    studies = []
    container = get_container()
    for link in links:
        status = container.queries.get_study_status(link["study_uid"])
        instances = container.repository.list_instances(link["study_uid"]) if status else []
        studies.append({"link": link, "status": status, "instances": instances})
    return render_template("imagenes/paciente.html", patient_id=patient_id, studies=studies)


@imagenes_bp.post("/estudios/<study_uid>/vincular")
@login_required
@require_permission("imaging", "link")
def vincular(study_uid):
    if not get_container().queries.get_study_status(study_uid):
        abort(404)
    document = request.form.get("documento", "").strip()
    if not document:
        abort(400)
    try:
        patient = PatientService.search_by_identifier(document)
    except Exception:
        flash("No se pudo consultar el paciente FHIR.", "danger")
        return redirect(url_for("imagenes.lista"))
    if not patient:
        flash("No se encontró un paciente con ese documento en FHIR.", "warning")
        return redirect(url_for("imagenes.lista"))
    if patient["id"] != request.form.get("patient_id"):
        abort(400)
    try:
        StudyLinks().link(study_uid, patient["id"], session.get("username", "desconocido"))
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("imagenes.lista"))
    _audit("LINK_DICOM_STUDY", study_uid, "Patient/" + patient["id"])
    result = _try_sync(study_uid)
    flash("Estudio vinculado. Estado FHIR: " + result, "success" if result != "error" else "warning")
    return redirect(url_for("imagenes.lista"))


@imagenes_bp.get("/estudios/<study_uid>/candidato")
@login_required
@require_permission("imaging", "link")
def candidato(study_uid):
    study = get_container().queries.get_study(study_uid)
    if not study:
        abort(404)
    document = request.args.get("documento", "").strip()
    if not document:
        abort(400)
    try:
        patient = PatientService.search_by_identifier(document)
    except Exception:
        flash("No se pudo consultar el paciente FHIR.", "danger")
        return redirect(url_for("imagenes.lista"))
    if not patient:
        flash("No se encontró un paciente con ese documento en FHIR.", "warning")
        return redirect(url_for("imagenes.lista"))
    return render_template("imagenes/candidato.html", study=study, patient=patient, document=document)


@imagenes_bp.post("/estudios/<study_uid>/eliminar")
@login_required
@require_permission("imaging", "delete")
def eliminar(study_uid):
    if not get_container().queries.get_study_status(study_uid):
        abort(404)
    _audit("REQUEST_DELETE_DICOM_STUDY", study_uid)
    try:
        removed = delete_study(study_uid)
    except Exception:
        current_app.logger.exception("No se pudo eliminar el estudio DICOM %s", study_uid)
        flash("No se pudo eliminar el estudio. Revise los registros y vuelva a intentar.", "danger")
        return redirect(url_for("imagenes.lista"))
    _audit("DELETE_DICOM_STUDY", study_uid, f"{removed} instancias")
    flash(f"Estudio eliminado ({removed} instancias).", "success")
    return redirect(url_for("imagenes.lista"))


@imagenes_bp.get("/estudios/<study_uid>")
@login_required
def ver_estudio(study_uid):
    _access_study(study_uid)
    status = get_container().queries.get_study_status(study_uid)
    if not status:
        abort(404)
    _audit("VIEW_DICOM_STUDY", study_uid)
    waiting = not status["is_ready"]
    body = _study_loading_body(study_uid, status) if waiting else _study_body(study_uid)
    return render_template("imagenes/visor.html", viewer_body=body,
                           language_script=_LANGUAGE_SCRIPT,
                           page_title=status["loading_status"] if waiting else "Visor DICOM")


@imagenes_bp.get("/estudios/<study_uid>/state")
@login_required
def detalle_estudio(study_uid):
    link = _access_study(study_uid)
    study = get_container().queries.get_study(study_uid, include_metadata=True)
    if not study:
        abort(404)
    study["pire_patient_id"] = link["fhir_patient_id"] if link else None
    return jsonify(study)


@imagenes_bp.get("/estudios/<study_uid>/delivery")
@login_required
def entrega_estudio(study_uid):
    _access_study(study_uid)
    status = get_container().queries.get_study_status(study_uid)
    if not status:
        abort(404)
    return jsonify(status)


def _instance(sop_uid):
    instance = get_container().repository.get_instance(sop_uid)
    if not instance:
        abort(404)
    _access_study(instance.study_instance_uid)
    return instance


@imagenes_bp.get("/instancias/<sop_uid>/render")
@login_required
def render(sop_uid):
    _instance(sop_uid)
    repository = get_container().repository
    dataset = repository.get_dataset_header(sop_uid)
    path = repository.get_file_path(sop_uid)
    if dataset is None or path is None or not path.is_file():
        abort(404)
    try:
        content = get_container().renderer.render_png(
            dataset, frame=request.args.get("frame", 0, type=int),
            window_center=request.args.get("window_center", type=float),
            window_width=request.args.get("window_width", type=float),
            invert=request.args.get("invert", "false").lower() == "true",
            rotation=request.args.get("rotation", 0, type=int),
            flip_horizontal=request.args.get("flip_horizontal", "false").lower() == "true",
            flip_vertical=request.args.get("flip_vertical", "false").lower() == "true",
            pixel_source=path,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    return Response(content, mimetype="image/png", headers={"Cache-Control": "private, no-store"})


@imagenes_bp.get("/instancias/<sop_uid>/file")
@login_required
def archivo(sop_uid):
    instance = _instance(sop_uid)
    path = get_container().repository.get_file_path(sop_uid)
    if not path or not path.exists():
        abort(404)
    _audit("DOWNLOAD_DICOM", instance.study_instance_uid, sop_uid)
    response = send_file(path, mimetype="application/dicom", as_attachment=True, download_name=sop_uid + ".dcm")
    response.headers["Cache-Control"] = "private, no-store"
    return response
