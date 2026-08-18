# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — "ACUDE A SERVICIO" (Psicología)
# -----------------------------------------------------------------------------
# Sección corta e independiente de Antecedentes: tipo de paciente (Particular
# / Remisión / Convenio / Otro) y, si aplica, quién remite. Se representa
# como un recurso Encounter (FHIR R4 base) — es exactamente el recurso
# pensado para el contexto de una atención/consulta, sin perfil colombiano
# equivalente para este campo específico.
# =============================================================================

import uuid

TIPO_PACIENTE_SYSTEM = "https://pire.local/fhir/CodeSystem/TipoPaciente"
TIPO_PACIENTE_DISPLAY = {
    'particular': 'Particular',
    'remision': 'Remisión',
    'convenio': 'Convenio',
    'otro': 'Otro',
}


def build_encounter_resource(patient_id, tipo_paciente, quien_remite=None, otro_texto=None):
    """tipo_paciente: 'particular' | 'remision' | 'convenio' | 'otro'.
    `quien_remite` solo aplica si tipo_paciente == 'remision' y va en
    hospitalization.admitSource.text (pensado justo para "de dónde/de quién
    viene referido el paciente"). `otro_texto` solo aplica si
    tipo_paciente == 'otro' y reemplaza el texto por defecto de type.text."""
    resource = {
        "resourceType": "Encounter",
        "id": str(uuid.uuid4()),
        "status": "in-progress",
        "class": {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
            "code": "AMB",
            "display": "ambulatory",
        },
        "type": [{
            "coding": [{
                "system": TIPO_PACIENTE_SYSTEM,
                "code": tipo_paciente,
                "display": TIPO_PACIENTE_DISPLAY.get(tipo_paciente),
            }],
            "text": (otro_texto if tipo_paciente == 'otro' and otro_texto else TIPO_PACIENTE_DISPLAY.get(tipo_paciente)),
        }],
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if quien_remite:
        resource["hospitalization"] = {"admitSource": {"text": quien_remite}}
    return resource
