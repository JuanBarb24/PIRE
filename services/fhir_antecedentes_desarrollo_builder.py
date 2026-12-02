# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — ANTECEDENTES DEL DESARROLLO (Formato Niños)
# -----------------------------------------------------------------------------
# Subsección 3.1 del Formato Historia Clínica Niños — Colegio de Psicología:
# antecedentes prenatales, perinatales y postnatales, exclusivos del
# formato de menores (no existe en el formato de adultos). Mismo patrón
# que fhir_anamnesis_builder.py: un Observation por cada campo diligenciado
# (FHIR R4 base, sin perfil colombiano equivalente — no existe uno para
# desarrollo infantil), category=survey, identificado por un CodeSystem
# propio de PIRE.
# =============================================================================

import uuid

ANTECEDENTES_DESARROLLO_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/AntecedentesDesarrolloCampo"


def build_antecedentes_desarrollo_observation_resource(patient_id, campo_codigo, campo_display, texto):
    """Un Observation por cada campo de texto diligenciado de Antecedentes
    del desarrollo."""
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
            "coding": [{"system": ANTECEDENTES_DESARROLLO_CAMPO_SYSTEM, "code": campo_codigo, "display": campo_display}],
            "text": campo_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }
