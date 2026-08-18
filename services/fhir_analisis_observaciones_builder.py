# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — ANÁLISIS Y OBSERVACIONES DEL PROFESIONAL
# QUE INTERVIENE (Psicología)
# -----------------------------------------------------------------------------
# Sin perfil colombiano equivalente: cada campo diligenciado (observaciones
# generales, hipótesis diagnóstica, factores predisponentes/precipitantes/
# perpetuantes/protectores/de riesgo) se guarda como su propio Observation
# (FHIR R4 base), category=exam — es análisis clínico del profesional,
# misma categoría usada en Examen Mental.
# =============================================================================

import uuid

ANALISIS_OBSERVACIONES_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/AnalisisObservacionesCampo"


def build_analisis_observaciones_resource(patient_id, campo_codigo, campo_display, texto):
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
            "coding": [{"system": ANALISIS_OBSERVACIONES_CAMPO_SYSTEM, "code": campo_codigo, "display": campo_display}],
            "text": campo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }
