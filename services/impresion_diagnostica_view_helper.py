# =============================================================================
# LECTURA DE IMPRESIÓN DIAGNÓSTICA PARA LA PANTALLA DE SOLO LECTURA
# -----------------------------------------------------------------------------
# Espejo de antecedentes_view_helper.py pero para los Condition/Observation
# creados por services/impresion_diagnostica_service.py.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_impresion_diagnostica_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def build_impresion_diagnostica_view(patient_id):
    diagnosticos_cie10 = []
    diagnosticos_cie11 = []
    diagnosticos_dsm5 = []
    eje5_cie10 = []
    eje5_cie11 = []
    eje5_dsm5 = []
    for c in _buscar('Condition', 'subject', patient_id):
        es_diagnostico = any(
            coding.get('system') == builder.CONDITION_CATEGORY_SYSTEM and coding.get('code') == 'encounter-diagnosis'
            for cat in c.get('category', []) for coding in cat.get('coding', [])
        )
        if not es_diagnostico:
            continue
        code = c.get('code', {})
        cie10_coding = next((co for co in code.get('coding', []) if co.get('system') == builder.CIE10_SYSTEM), None)
        cie11_coding = next((co for co in code.get('coding', []) if co.get('system') == builder.CIE11_SYSTEM), None)
        dsm5_coding = next((co for co in code.get('coding', []) if co.get('system') == builder.DSM5_SYSTEM), None)

        ext = {e['url']: e.get('valueString') for e in c.get('extension', [])}
        # Los Condition guardados antes de que existieran CIE-10/DSM-5 aquí
        # no tienen esta extensión — se asumen 'cie11' (única lista que
        # existía en ese momento), para no perder de vista datos ya
        # guardados de pacientes reales. Los del Eje V de OPD-2 (agregado
        # después) siempre la tienen, con el prefijo "opd2_eje5_".
        origen = ext.get(builder.ORIGEN_LISTA_SYSTEM, 'cie11')

        coding_por_origen = {'cie10': cie10_coding, 'cie11': cie11_coding, 'dsm5': dsm5_coding}
        sufijo = origen.rsplit('_', 1)[-1] if origen.startswith('opd2_eje5_') else origen
        coding_activo = coding_por_origen.get(sufijo)
        entrada = {
            'codigo': f"{coding_activo['code']} - {coding_activo.get('display', '')}" if coding_activo else None,
            'texto': code.get('text'),
        }
        if origen == 'opd2_eje5_cie10':
            eje5_cie10.append(entrada)
        elif origen == 'opd2_eje5_cie11':
            eje5_cie11.append(entrada)
        elif origen == 'opd2_eje5_dsm5':
            eje5_dsm5.append(entrada)
        elif origen == 'cie10':
            diagnosticos_cie10.append(entrada)
        elif origen == 'dsm5':
            diagnosticos_dsm5.append(entrada)
        else:
            diagnosticos_cie11.append(entrada)

    dsm5_descriptiva = None
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        if coding.get('system') != builder.IMPRESION_DIAGNOSTICA_CAMPO_SYSTEM:
            continue
        if coding.get('code') == 'dsm5_descriptiva':
            dsm5_descriptiva = o.get('valueString')

    opd2 = []
    if eje5_cie10 or eje5_cie11 or eje5_dsm5:
        opd2.append({
            'display': 'EJE V (Trastornos psíquicos y psicosomáticos)',
            'diagnosticos_cie10': eje5_cie10, 'diagnosticos_cie11': eje5_cie11, 'diagnosticos_dsm5': eje5_dsm5,
        })

    tiene = bool(diagnosticos_cie10 or diagnosticos_cie11 or diagnosticos_dsm5 or dsm5_descriptiva or opd2)
    return {
        'diagnosticos_cie10': diagnosticos_cie10,
        'diagnosticos_cie11': diagnosticos_cie11,
        'diagnosticos_dsm5': diagnosticos_dsm5,
        'dsm5_descriptiva': dsm5_descriptiva,
        'opd2': opd2,
        'tiene_impresion_diagnostica': tiene,
    }
