# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — ANAMNESIS (Psicología)
# -----------------------------------------------------------------------------
# Anamnesis Psicológica, Motivo de Consulta, Área de Ajuste (9 subcampos) y
# Preguntas Complementarias (8 preguntas fijas): cada campo con texto se
# guarda como su propio Observation (FHIR R4 base, sin perfil colombiano
# equivalente), category=survey — pensado justo para resultados de
# entrevistas/cuestionarios clínicos. Un CodeSystem local (PIRE) identifica
# de qué campo específico se trata.
# =============================================================================

import uuid

ANAMNESIS_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/AnamnesisCampo"


def build_anamnesis_observation_resource(patient_id, campo_codigo, campo_display, texto):
    """Un Observation por cada campo de texto diligenciado de Anamnesis."""
    return {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "survey",
                "display": "Survey",
            }]
        }],
        "code": {
            "coding": [{"system": ANAMNESIS_CAMPO_SYSTEM, "code": campo_codigo, "display": campo_display}],
            "text": campo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }
