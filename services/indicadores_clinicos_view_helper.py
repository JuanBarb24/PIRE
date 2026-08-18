# =============================================================================
# LECTURA DE INDICADORES CLÍNICOS PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para los Observation creados
# por services/indicadores_clinicos_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_indicadores_clinicos_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_indicadores_clinicos_view(patient_id):
    preguntas = []
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.INDICADORES_CAMPO_SYSTEM:
            continue

        eje_display = None
        for cat in o.get('category', []):
            for c in cat.get('coding', []):
                if c.get('system') == builder.INDICADORES_EJE_SYSTEM:
                    eje_display = c.get('display')

        preguntas.append({
            'eje': eje_display,
            'pregunta': o.get('code', {}).get('text') or coding.get('display'),
            'texto': o.get('valueString'),
        })

    return {'preguntas': preguntas, 'tiene_indicadores_clinicos': bool(preguntas)}
