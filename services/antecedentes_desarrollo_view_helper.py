# =============================================================================
# LECTURA DE ANTECEDENTES DEL DESARROLLO PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de anamnesis_view_helper.py pero para los Observation creados por
# services/antecedentes_desarrollo_service.py (Formato Historia Clínica
# Niños, subsección 3.1).
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_antecedentes_desarrollo_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_antecedentes_desarrollo_view(patient_id):
    campos = []
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.ANTECEDENTES_DESARROLLO_CAMPO_SYSTEM:
            continue
        campos.append({
            'display': o.get('code', {}).get('text') or coding.get('display'),
            'texto': o.get('valueString'),
        })

    return {'campos': campos, 'tiene_antecedentes_desarrollo': bool(campos)}
