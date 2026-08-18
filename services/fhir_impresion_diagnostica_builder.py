# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — IMPRESIÓN DIAGNÓSTICA (Psicología)
# -----------------------------------------------------------------------------
# 3 partes:
#   - Descriptiva (CIE-11): Condition base de FHIR R4, category="encounter-
#     diagnosis" (código estándar internacional, no de RDA). No se usa el
#     perfil ConditionStatementRDA aquí a propósito: ese perfil está
#     pensado para antecedentes referidos por el paciente (verificationStatus
#     fijo en "unconfirmed"), mientras que esto es la conclusión diagnóstica
#     del profesional — se modela con verificationStatus="provisional",
#     el valor estándar de FHIR para "diagnóstico de trabajo, todavía en
#     consideración".
#   - Descriptiva (DSM-V) y Estructural psicodinámica (OPD-2): Observation
#     (FHIR R4 base), igual patrón que Anamnesis/Examen Mental.
# =============================================================================

import uuid

CIE10_SYSTEM = "http://hl7.org/fhir/sid/icd-10"
CIE11_SYSTEM = "http://hl7.org/fhir/sid/icd-11"
# DSM-5 no tiene un system URI estándar de FHIR — se usa uno propio de
# PIRE, igual que con otros catálogos sin terminología internacional
# formal (SPA, MipresINN). El código guardado es el numérico DSM-5/CIE-9-MC
# de la "Clasificación del DSM-5" (ej. "296.45"), que en la propia
# clasificación oficial se repite entre varios trastornos distintos según
# el especificador — por eso, a diferencia de CIE-10/CIE-11, este catálogo
# se revalida por la pareja (código, descripción) completa, no solo el
# código (ver _extraer_chips_dsm5 en impresion_diagnostica_form_helper.py).
DSM5_SYSTEM = "https://pire.local/fhir/CodeSystem/DSM5"
CONDITION_CATEGORY_SYSTEM = "http://terminology.hl7.org/CodeSystem/condition-category"
IMPRESION_DIAGNOSTICA_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/ImpresionDiagnosticaCampo"

# Marca a qué lista pertenece un Condition ('cie10' | 'cie11' | 'dsm5') —
# sin esto, un Condition guardado solo con texto libre (sin ningún código)
# sería indistinguible entre las listas al leerlo de vuelta, ya que son
# independientes (no acopladas 1 a 1, mismo criterio que Antecedentes).
# Los Condition guardados ANTES de que existieran CIE-10/DSM-5 en esta
# sección no tienen esta extensión — se asumen CIE-11 al leerlos (ver
# impresion_diagnostica_view_helper.py), que es correcto porque CIE-11 era
# la única lista que existía entonces.
ORIGEN_LISTA_SYSTEM = "https://pire.local/fhir/CodeSystem/ImpresionDiagnosticaOrigenLista"


def build_impresion_diagnostica_condition(patient_id, origen, codigo_cie10=None, cie10_display=None,
                                           codigo_cie11=None, cie11_display=None,
                                           codigo_dsm5=None, dsm5_display=None, texto_libre=None):
    """origen: 'cie10' | 'cie11' | 'dsm5' — de qué lista viene esta entrada."""
    code = {}
    coding = []
    if codigo_cie10:
        coding.append({"system": CIE10_SYSTEM, "code": codigo_cie10, "display": cie10_display})
    if codigo_cie11:
        coding.append({"system": CIE11_SYSTEM, "code": codigo_cie11, "display": cie11_display})
    if codigo_dsm5:
        coding.append({"system": DSM5_SYSTEM, "code": codigo_dsm5, "display": dsm5_display})
    if coding:
        code["coding"] = coding
    if texto_libre:
        code["text"] = texto_libre
    elif cie10_display or cie11_display or dsm5_display:
        code["text"] = cie10_display or cie11_display or dsm5_display

    return {
        "resourceType": "Condition",
        "id": str(uuid.uuid4()),
        "clinicalStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
        },
        "verificationStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status", "code": "provisional"}]
        },
        "category": [{
            "coding": [{"system": CONDITION_CATEGORY_SYSTEM, "code": "encounter-diagnosis", "display": "Encounter Diagnosis"}]
        }],
        "code": code,
        "subject": {"reference": f"Patient/{patient_id}"},
        "extension": [{"url": ORIGEN_LISTA_SYSTEM, "valueString": origen}],
    }


def build_impresion_diagnostica_observation(patient_id, campo_codigo, campo_display, texto):
    """Usado tanto para la descriptiva DSM-V como para cada Eje de la
    estructural psicodinámica OPD-2."""
    return {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "exam",
                "display": "Exam",
            }]
        }],
        "code": {
            "coding": [{"system": IMPRESION_DIAGNOSTICA_CAMPO_SYSTEM, "code": campo_codigo, "display": campo_display}],
            "text": campo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }
