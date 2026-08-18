# =============================================================================
# LECTURA DE ANÁLISIS Y OBSERVACIONES PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para los Observation creados
# por services/analisis_observaciones_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_analisis_observaciones_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_analisis_observaciones_view(patient_id):
    campos = []
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.ANALISIS_OBSERVACIONES_CAMPO_SYSTEM:
            continue
        campos.append({
            'display': o.get('code', {}).get('text') or coding.get('display'),
            'texto': o.get('valueString'),
        })

    return {'campos': campos, 'tiene_analisis_observaciones': bool(campos)}
