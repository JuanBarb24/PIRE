# =============================================================================
# LECTURA DE ANTECEDENTES PARA LA PANTALLA DE CONSULTA DE PACIENTE
# -----------------------------------------------------------------------------
# Recupera y da forma "de vistazo" a los recursos FHIR de Antecedentes
# (Condition, FamilyMemberHistory, MedicationStatement, AllergyIntolerance,
# Observation, RiskAssessment) creados por services/antecedentes_service.py. Espejo de
# patient_view_helper.py pero para la sección de Antecedentes.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL
from services import fhir_antecedentes_builder as builder


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def _texto_y_codigos(code):
    coding = (code or {}).get('coding', [])
    cie10 = next((c for c in coding if c.get('system') == builder.CIE10_SYSTEM), None)
    cie11 = next((c for c in coding if c.get('system') == builder.CIE11_SYSTEM), None)
    return {
        'texto': (code or {}).get('text'),
        'cie10': f"{cie10['code']} - {cie10.get('display', '')}" if cie10 else None,
        'cie11': f"{cie11['code']} - {cie11.get('display', '')}" if cie11 else None,
    }


def _categoria(resource, system):
    for cat in resource.get('category', []):
        for coding in cat.get('coding', []):
            if coding.get('system') == system:
                return coding.get('code')
    return None


def build_antecedentes_view(patient_id):
    # El recurso Condition también lo usa Impresión Diagnóstica (categoría
    # FHIR estándar "encounter-diagnosis", ver fhir_impresion_diagnostica_
    # builder.py) — sin este filtro, esos diagnósticos CIE-11 se colaban
    # aquí como si fueran antecedentes personales, con subsección/área en
    # None porque nunca tuvieron esa categoría.
    personales = []
    for c in _buscar('Condition', 'subject', patient_id):
        subseccion = _categoria(c, builder.SUBSECCION_ANTECEDENTE_SYSTEM)
        if subseccion is None:
            continue
        area = _categoria(c, builder.AREA_ANTECEDENTE_SYSTEM)
        personales.append({
            'subseccion': builder.SUBSECCION_ANTECEDENTE_DISPLAY.get(subseccion, subseccion),
            'area': builder.AREA_ANTECEDENTE_DISPLAY.get(area, area),
            **_texto_y_codigos(c.get('code')),
        })

    familiares = []
    for fam in _buscar('FamilyMemberHistory', 'patient', patient_id):
        parentesco_code = (fam.get('relationship', {}).get('coding') or [{}])[0].get('code')
        parentesco = builder.PARENTESCO_DISPLAY.get(parentesco_code, parentesco_code)
        for cond in fam.get('condition', []):
            ext = {e['url']: e.get('valueString') for e in cond.get('extension', [])}
            familiares.append({
                'parentesco': parentesco,
                'subseccion': builder.SUBSECCION_ANTECEDENTE_DISPLAY.get(ext.get(builder.SUBSECCION_ANTECEDENTE_SYSTEM)),
                'area': builder.AREA_ANTECEDENTE_DISPLAY.get(ext.get(builder.AREA_ANTECEDENTE_SYSTEM)),
                'linea': builder.LINEA_FAMILIAR_DISPLAY.get(ext.get(builder.LINEA_FAMILIAR_SYSTEM)),
                **_texto_y_codigos(cond.get('code')),
            })

    farmacologicos = []
    for m in _buscar('MedicationStatement', 'subject', patient_id):
        farmacologicos.append({
            'principio_activo': m.get('medicationCodeableConcept', {}).get('text'),
            'detalle': (m.get('dosage') or [{}])[0].get('text'),
        })

    alergias = []
    for a in _buscar('AllergyIntolerance', 'patient', patient_id):
        coding = (a.get('code', {}).get('coding') or [{}])[0]
        alergias.append({
            'tipo': coding.get('display'),
            'nombre': a.get('code', {}).get('text'),
        })

    habitos = []
    spa = []
    for o in _buscar('Observation', 'subject', patient_id):
        coding = (o.get('code', {}).get('coding') or [{}])[0]
        display = o.get('code', {}).get('text') or coding.get('display')
        detalle = o.get('valueString')
        if coding.get('system') == builder.HABITO_SYSTEM:
            estado_coding = ((o.get('interpretation') or [{}])[0].get('coding') or [{}])[0]
            estado = builder.HABITO_ESTADO_DISPLAY.get(estado_coding.get('code'), estado_coding.get('display'))
            habitos.append({'tipo': display, 'estado': estado, 'texto': detalle})
        elif coding.get('system') == builder.SPA_SUSTANCIA_SYSTEM:
            frecuencias = [
                builder.SPA_FRECUENCIA_DISPLAY.get(c['coding'][0]['code'], c['coding'][0]['code'])
                for c in (o.get('interpretation') or []) if c.get('coding')
            ]
            spa.append({'sustancia': display, 'frecuencias': frecuencias, 'detalle': detalle})

    riesgo_suicida = None
    riesgos = _buscar('RiskAssessment', 'subject', patient_id)
    if riesgos:
        r = riesgos[0]
        notas = r.get('note', [])
        tipos = [
            (p.get('outcome', {}).get('text') or (p.get('outcome', {}).get('coding') or [{}])[0].get('display'))
            for p in r.get('prediction', [])
        ]
        duracion_tristeza = None
        for p in r.get('prediction', []):
            ext = {e['url']: e.get('valueString') for e in p.get('extension', [])}
            if builder.DURACION_TRISTEZA_SYSTEM in ext:
                duracion_tristeza = builder.DURACION_TRISTEZA_DISPLAY.get(ext[builder.DURACION_TRISTEZA_SYSTEM])
        riesgo_suicida = {
            'tipos': [t for t in tipos if t],
            'textos': [n['text'] for n in notas if n.get('text')],
            'duracion_tristeza': duracion_tristeza,
        }

    tiene_antecedentes = any([personales, familiares, farmacologicos, alergias, habitos, spa, riesgo_suicida])

    return {
        'personales': personales,
        'familiares': familiares,
        'farmacologicos': farmacologicos,
        'alergias': alergias,
        'habitos': habitos,
        'spa': spa,
        'riesgo_suicida': riesgo_suicida,
        'tiene_antecedentes': tiene_antecedentes,
    }
