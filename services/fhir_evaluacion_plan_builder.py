# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — EVALUACIÓN Y PLAN TERAPÉUTICO (Psicología)
# -----------------------------------------------------------------------------
# Sin perfil colombiano equivalente:
#   - Evaluación psicológica (10.1) y Plan de intervención propuesto (10.3):
#     Observation (FHIR R4 base), category=exam — mismo patrón que Análisis
#     y Observaciones / Descriptiva DSM-V.
#   - Tipo de tratamiento (10.2): un Observation por cada tipo seleccionado,
#     category=therapy (código estándar de observation-category para este
#     caso, en vez de "survey"/"exam" usados en otras secciones), con el
#     tipo de tratamiento como valueCodeableConcept.
# =============================================================================

import uuid

EVALUACION_PLAN_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/EvaluacionPlanCampo"
TIPO_TRATAMIENTO_SYSTEM = "https://pire.local/fhir/CodeSystem/TipoTratamiento"


def build_evaluacion_plan_observation(patient_id, campo_codigo, campo_display, texto):
    """Usado para Evaluación psicológica (10.1) y Plan de intervención
    propuesto (10.3)."""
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
            "coding": [{"system": EVALUACION_PLAN_CAMPO_SYSTEM, "code": campo_codigo, "display": campo_display}],
            "text": campo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }


def build_tipo_tratamiento_observation(patient_id, tipo_codigo, tipo_display):
    return {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "therapy",
                "display": "Therapy",
            }]
        }],
        "code": {
            "coding": [{"system": EVALUACION_PLAN_CAMPO_SYSTEM, "code": "tipo_tratamiento", "display": "Tipo de tratamiento"}],
            "text": "Tipo de tratamiento",
        },
        "valueCodeableConcept": {
            "coding": [{"system": TIPO_TRATAMIENTO_SYSTEM, "code": tipo_codigo, "display": tipo_display}],
            "text": tipo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
