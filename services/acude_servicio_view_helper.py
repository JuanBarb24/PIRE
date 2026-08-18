# =============================================================================
# LECTURA DE "ACUDE A SERVICIO" PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para el Encounter creado por
# services/acude_servicio_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_acude_servicio_view(patient_id):
    encuentros = _buscar('Encounter', 'patient', patient_id)
    if not encuentros:
        return {'tipo_paciente': None, 'quien_remite': None, 'tiene_acude_servicio': False}

    encuentro = encuentros[0]
    tipo_texto = (encuentro.get('type') or [{}])[0].get('text')
    quien_remite = (encuentro.get('hospitalization') or {}).get('admitSource', {}).get('text')

    return {
        'tipo_paciente': tipo_texto,
        'quien_remite': quien_remite,
        'tiene_acude_servicio': True,
    }
