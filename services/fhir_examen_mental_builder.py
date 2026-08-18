# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — EXAMEN MENTAL (Psicología)
# -----------------------------------------------------------------------------
# 13 subsecciones (aspecto físico, actitud, estado de consciencia, lenguaje y
# habla, orientación, memoria, atención, curso y contenido del pensamiento,
# sensopercepción, afectividad, psicomotricidad, introspección, observación
# de comportamiento). Cada una es un Observation (FHIR R4 base, sin perfil
# colombiano equivalente), category=exam — la categoría estándar para
# hallazgos de examen físico/mental. La opción elegida del checklist va en
# valueCodeableConcept; los textos libres (condicionales u observaciones)
# van en note.
# =============================================================================

import uuid

EXAMEN_MENTAL_SECCION_SYSTEM = "https://pire.local/fhir/CodeSystem/ExamenMentalSeccion"
EXAMEN_MENTAL_OPCION_SYSTEM = "https://pire.local/fhir/CodeSystem/ExamenMentalOpcion"


def build_examen_mental_resource(patient_id, seccion_codigo, seccion_display, opcion_codigo=None, opcion_display=None, notas=None):
    resource = {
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
            "coding": [{"system": EXAMEN_MENTAL_SECCION_SYSTEM, "code": seccion_codigo, "display": seccion_display}],
            "text": seccion_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if opcion_codigo:
        resource["valueCodeableConcept"] = {
            "coding": [{"system": EXAMEN_MENTAL_OPCION_SYSTEM, "code": opcion_codigo, "display": opcion_display}],
            "text": opcion_display,
        }
    if notas:
        resource["note"] = [{"text": n} for n in notas if n]
    return resource
