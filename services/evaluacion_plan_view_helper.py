# =============================================================================
# LECTURA DE EVALUACIÓN Y PLAN TERAPÉUTICO PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para los Observation creados
# por services/evaluacion_plan_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_evaluacion_plan_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_evaluacion_plan_view(patient_id):
    evaluacion_psicologica = None
    plan_intervencion = None
    tipos_tratamiento = []

    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.EVALUACION_PLAN_CAMPO_SYSTEM:
            continue

        campo_codigo = coding.get('code')
        if campo_codigo == 'evaluacion_psicologica':
            evaluacion_psicologica = o.get('valueString')
        elif campo_codigo == 'plan_intervencion':
            plan_intervencion = o.get('valueString')
        elif campo_codigo == 'tipo_tratamiento':
            texto = o.get('valueCodeableConcept', {}).get('text')
            if texto:
                tipos_tratamiento.append(texto)

    tiene = bool(evaluacion_psicologica or plan_intervencion or tipos_tratamiento)
    return {
        'evaluacion_psicologica': evaluacion_psicologica,
        'plan_intervencion': plan_intervencion,
        'tipos_tratamiento': tipos_tratamiento,
        'tiene_evaluacion_plan': tiene,
    }
