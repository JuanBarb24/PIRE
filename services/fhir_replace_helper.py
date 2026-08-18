# =============================================================================
# BORRADO DE RECURSOS FHIR ANTES DE RECREAR UNA SECCIÓN (patrón "reemplazar")
# -----------------------------------------------------------------------------
# Las secciones de historia clínica no editan recursos existentes: cada
# guardado crea recursos nuevos. Para que reenviar un formulario no
# duplique lo que ya había, cada *_service.py borra primero lo que le
# pertenece a su propia sección (y solo a su sección) antes de crear lo
# nuevo — así el guardado queda idempotente sin tener que rastrear en cada
# ruta si es la primera vez o una edición.
#
# Varios tipos de recurso (sobre todo Observation) los comparten varias
# secciones (ej. category=exam la usan Examen Mental, Análisis y
# Observaciones, Impresión Diagnóstica y Evaluación y Plan) — category no
# alcanza para distinguir de quién es cada uno. Lo que sí es único por
# sección es el CodeSystem usado en code.coding[].system (cada
# fhir_*_builder.py define el suyo propio bajo el namespace
# https://pire.local/fhir/CodeSystem/...), así que el filtro real se hace
# por ahí, no por category.
# =============================================================================

import requests

from config.settings import FHIR_BASE_URL


def _buscar(resource_type, search_param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{search_param}=Patient/{patient_id}&_count=200"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        return [e['resource'] for e in response.json().get('entry', [])]
    except Exception:
        return []


def _eliminar(resource_type, resource_id):
    try:
        requests.delete(f"{FHIR_BASE_URL}/{resource_type}/{resource_id}", timeout=10)
    except Exception:
        pass


def eliminar_todos(resource_type, search_param, patient_id):
    """Borra todos los recursos de ese tipo para el paciente. Usar solo
    cuando el tipo de recurso pertenece exclusivamente a una sección
    (ningún otro constructor de otra sección lo usa) — ej. Encounter para
    Acude a Servicio, o FamilyMemberHistory/MedicationStatement/
    RiskAssessment para Antecedentes."""
    for r in _buscar(resource_type, search_param, patient_id):
        _eliminar(resource_type, r['id'])


def eliminar_por_code_system(resource_type, search_param, patient_id, code_systems):
    """Borra los recursos cuyo code.coding[].system esté en code_systems
    (str o colección de str) — para Observation/Condition que comparten
    tipo de recurso entre varias secciones pero tienen su propio
    CodeSystem en `code`."""
    if isinstance(code_systems, str):
        code_systems = {code_systems}
    else:
        code_systems = set(code_systems)

    for r in _buscar(resource_type, search_param, patient_id):
        systems = {c.get('system') for c in (r.get('code', {}).get('coding') or [])}
        if systems & code_systems:
            _eliminar(resource_type, r['id'])


def eliminar_condition_por_categoria(patient_id, category_system, category_code=None):
    """Borra los Condition del paciente cuya category incluya una coding
    con ese system (y ese code, si se especifica) — para distinguir
    Antecedentes personales (varios codes posibles bajo
    SubseccionAntecedente) de Impresión Diagnóstica (code fijo
    'encounter-diagnosis'), que ambos usan Condition."""
    for r in _buscar('Condition', 'subject', patient_id):
        encontrado = False
        for cat in r.get('category', []):
            for coding in cat.get('coding', []):
                if coding.get('system') == category_system and (category_code is None or coding.get('code') == category_code):
                    encontrado = True
        if encontrado:
            _eliminar('Condition', r['id'])
