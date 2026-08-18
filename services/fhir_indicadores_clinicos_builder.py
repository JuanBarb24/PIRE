# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — INDICADORES CLÍNICOS PARA FORMULACIÓN
# PSICODINÁMICA (Psicología)
# -----------------------------------------------------------------------------
# Sin perfil colombiano equivalente: cada pregunta respondida se guarda como
# su propio Observation (FHIR R4 base), category=survey + una segunda
# categoría propia de PIRE para identificar el Eje (I-IV, adaptados del
# OPD-2).
#
# El propio formato de historia clínica aclara que esta sección "constituye
# un espacio de reflexión privada del profesional... y no es transferible a
# terceros". Por eso, a diferencia del resto de Observation de la historia,
# estos recursos llevan meta.security con el código estándar HL7
# "R" (restricted) del CodeSystem v3-Confidentiality — no es una extensión
# inventada, es el mecanismo previsto en FHIR para marcar información
# sensible con acceso restringido, coherente con lo que pide el formato
# oficial para esta sección específica.
# =============================================================================

import uuid

INDICADORES_EJE_SYSTEM = "https://pire.local/fhir/CodeSystem/IndicadoresClinicosEje"
INDICADORES_CAMPO_SYSTEM = "https://pire.local/fhir/CodeSystem/IndicadoresClinicosCampo"
CONFIDENCIALIDAD_SYSTEM = "http://terminology.hl7.org/CodeSystem/v3-Confidentiality"


def build_indicador_clinico_resource(patient_id, eje_codigo, eje_display, pregunta_codigo, pregunta_display, texto):
    return {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "meta": {
            "security": [{"system": CONFIDENCIALIDAD_SYSTEM, "code": "R", "display": "restricted"}]
        },
        "status": "final",
        "category": [
            {"coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "survey",
                "display": "Survey",
            }]},
            {"coding": [{"system": INDICADORES_EJE_SYSTEM, "code": eje_codigo, "display": eje_display}]},
        ],
        "code": {
            "coding": [{"system": INDICADORES_CAMPO_SYSTEM, "code": pregunta_codigo, "display": pregunta_display}],
            "text": pregunta_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
        "valueString": texto,
    }
