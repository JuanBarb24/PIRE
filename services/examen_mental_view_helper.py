# =============================================================================
# LECTURA DE EXAMEN MENTAL PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para los Observation creados
# por services/examen_mental_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_examen_mental_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_examen_mental_view(patient_id):
    secciones = []
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.EXAMEN_MENTAL_SECCION_SYSTEM:
            continue
        secciones.append({
            'seccion': o.get('code', {}).get('text') or coding.get('display'),
            'opcion': o.get('valueCodeableConcept', {}).get('text'),
            'notas': [n.get('text') for n in o.get('note', []) if n.get('text')],
        })

    return {'secciones': secciones, 'tiene_examen_mental': bool(secciones)}
