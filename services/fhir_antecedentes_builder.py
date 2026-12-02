# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — ANTECEDENTES (Psicología)
# -----------------------------------------------------------------------------
# Construye (sin hacer I/O) los recursos de la sección "Antecedentes":
#   - Condition            (perfil ConditionStatementRDA) -> antecedentes personales
#   - FamilyMemberHistory  (perfil FamilyMemberHistoryRDA) -> antecedentes familiares
#   - MedicationStatement  (perfil MedicationStatementRDA) -> farmacológicos
#   - AllergyIntolerance   (perfil AllergyIntoleranceStatementRDA) -> alergias
#   - Observation           (FHIR R4 base, sin perfil CO)   -> consumo de SPA
#   - RiskAssessment         (FHIR R4 base, sin perfil CO)   -> riesgo suicida
#
# Los tres primeros perfiles se verificaron contra la guía RDA de MinSalud
# (https://vulcano.ihcecol.gov.co). Observation y RiskAssessment no tienen
# perfil colombiano equivalente (investigado y confirmado), así que se usan
# en su forma base FHIR R4 para mantener interoperabilidad sin inventar
# extensiones no oficiales.
# =============================================================================

import uuid

CIE10_SYSTEM = "http://hl7.org/fhir/sid/icd-10"
CIE11_SYSTEM = "http://hl7.org/fhir/sid/icd-11"
MIPRESINN_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/MipresINN"
PARENTESCO_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/ParentescoAntecedenteCodigos"

# Categorización local de los antecedentes, siguiendo las subsecciones
# oficiales del "Formato Historia Clínica Adultos - Colegio de Psicología".
# ConditionStatementRDA deja Condition.category libre (extensible, 0..*), así
# que usamos dos codings propios -subsección y área- en vez de forzar un
# ValueSet nacional que no existe para este nivel de detalle.
SUBSECCION_ANTECEDENTE_SYSTEM = "https://pire.local/fhir/CodeSystem/SubseccionAntecedente"
AREA_ANTECEDENTE_SYSTEM = "https://pire.local/fhir/CodeSystem/AreaAntecedente"
SPA_SUSTANCIA_SYSTEM = "https://pire.local/fhir/CodeSystem/SPASustancia"

# Línea familiar (materna/paterna) de un antecedente familiar — opcional,
# solo aplica a Antecedentes familiares, junto al parentesco.
LINEA_FAMILIAR_SYSTEM = "https://pire.local/fhir/CodeSystem/LineaFamiliar"
LINEA_FAMILIAR_DISPLAY = {
    'materna': 'Línea materna',
    'paterna': 'Línea paterna',
}

SUBSECCION_ANTECEDENTE_DISPLAY = {
    # Salud física
    'neurologicos': 'Neurológicos',
    'cardiovasculares': 'Cardiovasculares',
    'sensoriales': 'Sensoriales',
    'cancer_tumores': 'Cáncer/Tumores',
    'desarrollo': 'Del desarrollo',
    'diabetes': 'Diabetes',
    'toxico_alergicos': 'Tóxico/Alérgicos',
    # Salud mental
    'psicologicos': 'Psicológicos',
    'psiquiatricos': 'Psiquiátricos',
    'adicciones': 'Adicciones',
    'riesgo_suicida': 'Riesgo Suicida',
    'discapacidad_intelectual': 'Discapacidad Intelectual',
    # Compartido por ambas áreas
    'otros': 'Otros',
}
AREA_ANTECEDENTE_DISPLAY = {
    'fisica': 'Física',
    'mental': 'Mental',
}

PARENTESCO_DISPLAY = {
    '01': 'Padres',
    '02': 'Hermanos',
    '03': 'Tíos',
    '04': 'Abuelos',
}


def _codeable_concept_cie(texto_libre, codigo_cie10, codigo_cie11, cie10_display=None, cie11_display=None):
    """Condition.code / FamilyMemberHistory.condition.code: CIE-10/CIE-11
    como slices opcionales + texto libre siempre disponible como respaldo."""
    concept = {}
    coding = []
    if codigo_cie10:
        coding.append({
            "system": CIE10_SYSTEM,
            "code": codigo_cie10,
            "display": cie10_display,
        })
    if codigo_cie11:
        coding.append({
            "system": CIE11_SYSTEM,
            "code": codigo_cie11,
            "display": cie11_display,
        })
    if coding:
        concept["coding"] = coding
    if texto_libre:
        concept["text"] = texto_libre
    return concept


def build_condition_resource(patient_id, subseccion, area, texto_libre, codigo_cie10=None, codigo_cie11=None,
                              cie10_display=None, cie11_display=None):
    """Antecedente personal (perfil ConditionStatementRDA). Un recurso por
    cada código CIE-10 u CIE-11 seleccionado dentro de una subsección (varias
    subsecciones pueden generar varias condiciones); `texto_libre` es la
    observación compartida de toda la subsección.

    subseccion: una de SUBSECCION_ANTECEDENTE_DISPLAY (p.ej. 'diabetes')
    area: 'fisica' | 'mental'
    """
    return {
        "resourceType": "Condition",
        "id": str(uuid.uuid4()),
        "meta": {
            "profile": ["https://fhir.minsalud.gov.co/rda/StructureDefinition/ConditionStatementRDA"]
        },
        "clinicalStatus": {
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                "code": "active",
            }]
        },
        "verificationStatus": {
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                "code": "unconfirmed",
            }]
        },
        "category": [
            {"coding": [{"system": SUBSECCION_ANTECEDENTE_SYSTEM, "code": subseccion, "display": SUBSECCION_ANTECEDENTE_DISPLAY.get(subseccion)}]},
            {"coding": [{"system": AREA_ANTECEDENTE_SYSTEM, "code": area, "display": AREA_ANTECEDENTE_DISPLAY.get(area)}]},
        ],
        "code": _codeable_concept_cie(texto_libre, codigo_cie10, codigo_cie11, cie10_display, cie11_display),
        "subject": {"reference": f"Patient/{patient_id}"},
    }


def build_family_member_history_resource(patient_id, parentesco, condiciones):
    """Antecedentes familiares (perfil FamilyMemberHistoryRDA).

    Un recurso por grupo de parentesco (Padres/Hermanos/Tíos/Abuelos). Cada
    código CIE-10/CIE-11 se marca con el/los familiares que lo padecen
    (checkboxes independientes por código), así que un mismo diagnóstico
    puede terminar repartido en varios recursos FamilyMemberHistory (uno por
    grupo de parentesco marcado). `condition.note` está prohibido en el
    perfil (0..0), así que el texto libre vive en `condition.code.text`.

    condiciones: lista de dicts {subseccion, area, texto_libre, codigo_cie10,
    codigo_cie11, cie10_display, cie11_display}
    """
    return {
        "resourceType": "FamilyMemberHistory",
        "id": str(uuid.uuid4()),
        "meta": {
            "profile": ["https://fhir.minsalud.gov.co/rda/StructureDefinition/FamilyMemberHistoryRDA"]
        },
        "status": "completed",
        "patient": {"reference": f"Patient/{patient_id}"},
        "relationship": {
            "coding": [{"system": PARENTESCO_SYSTEM, "code": parentesco, "display": PARENTESCO_DISPLAY.get(parentesco)}]
        },
        "condition": [
            {
                "code": _codeable_concept_cie(
                    c["texto_libre"], c.get("codigo_cie10"), c.get("codigo_cie11"),
                    c.get("cie10_display"), c.get("cie11_display"),
                ),
                "extension": [{
                    "url": SUBSECCION_ANTECEDENTE_SYSTEM,
                    "valueString": c["subseccion"],
                }, {
                    "url": AREA_ANTECEDENTE_SYSTEM,
                    "valueString": c["area"],
                }] + ([{
                    "url": LINEA_FAMILIAR_SYSTEM,
                    "valueString": c["linea"],
                }] if c.get("linea") else []),
            }
            for c in condiciones
        ],
    }


def build_medication_statement_resource(patient_id, codigo_mipresinn, principio_activo, detalle=None):
    """Tratamiento farmacológico (perfil MedicationStatementRDA), un recurso
    por principio activo seleccionado. El detalle (dosis/frecuencia referida
    por el paciente) va en dosage.text, tal como especifica el perfil."""
    resource = {
        "resourceType": "MedicationStatement",
        "id": str(uuid.uuid4()),
        "meta": {
            "profile": ["https://fhir.minsalud.gov.co/rda/StructureDefinition/MedicationStatementRDA"]
        },
        "status": "unknown",
        "medicationCodeableConcept": {
            "coding": [{
                "system": MIPRESINN_SYSTEM,
                "code": codigo_mipresinn,
                "display": principio_activo,
            }],
            "text": principio_activo,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if detalle:
        resource["dosage"] = [{"text": detalle}]
    return resource


ALERGIA_TIPO_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/TipoAlergia"
ALLERGY_RDA_PROFILE = "https://fhir.minsalud.gov.co/rda/StructureDefinition/AllergyIntoleranceStatementRDA"


def build_allergy_intolerance_resource(patient_id, tipo_codigo, tipo_display, nombre_alergeno):
    """Antecedente alérgico o de intolerancia (perfil
    AllergyIntoleranceStatementRDA), un recurso por alérgeno agregado.

    El perfil exige code.coding con el catálogo oficial TipoAlergia
    (categoría del alérgeno) + code.text con el nombre concreto referido por
    el paciente, y fija verificationStatus en "unconfirmed" — es lo que el
    paciente refiere, igual que el resto de antecedentes de esta sección, no
    algo verificado clínicamente. clinicalStatus se deja en "active" (se
    asume vigente salvo que se indique lo contrario). El perfil PROHÍBE
    explícitamente (cardinalidad 0..0) category, criticality, encounter,
    recordedDate, recorder, asserter, lastOccurrence, note y reaction — por
    eso este recurso es deliberadamente mínimo, a diferencia del resto de la
    guía FHIR base donde esos campos sí se usarían."""
    return {
        "resourceType": "AllergyIntolerance",
        "id": str(uuid.uuid4()),
        "meta": {"profile": [ALLERGY_RDA_PROFILE]},
        "clinicalStatus": {
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-clinical",
                "code": "active",
            }]
        },
        "verificationStatus": {
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
                "code": "unconfirmed",
                "display": "Unconfirmed",
            }]
        },
        "code": {
            "coding": [{"system": ALERGIA_TIPO_SYSTEM, "code": tipo_codigo, "display": tipo_display}],
            "text": nombre_alergeno,
        },
        "patient": {"reference": f"Patient/{patient_id}"},
    }


SPA_FRECUENCIA_SYSTEM = "https://pire.local/fhir/CodeSystem/SPAFrecuencia"
SPA_FRECUENCIA_DISPLAY = {
    'diario': 'Diario',
    'semanal': 'Semanal',
    'quincenal': 'Quincenal',
    'mensual': 'Mensual',
    'ocasional': 'Ocasional',
}


def build_spa_observation_resource(patient_id, sustancia_codigo, sustancia_display, detalle=None, frecuencias=None):
    """Consumo de sustancia psicoactiva. Sin perfil colombiano equivalente;
    se usa Observation base de FHIR R4 (category=social-history). El código
    de sustancia es un CodeSystem local (PIRE) hasta que se defina/verifique
    un esquema nacional (SNOMED CT u otro) para este catálogo específico.
    `frecuencias` (lista de 'diario'|'semanal'|'quincenal'|'mensual'|
    'ocasional', puede marcarse más de una) va en Observation.interpretation,
    igual que el estado de los hábitos; `detalle` queda como texto libre
    adicional (cantidad u otra nota) en valueString."""
    resource = {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "social-history",
                "display": "Social History",
            }]
        }],
        "code": {
            "coding": [{"system": SPA_SUSTANCIA_SYSTEM, "code": sustancia_codigo, "display": sustancia_display}],
            "text": sustancia_display,
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if frecuencias:
        resource["interpretation"] = [
            {"coding": [{"system": SPA_FRECUENCIA_SYSTEM, "code": f, "display": SPA_FRECUENCIA_DISPLAY.get(f)}]}
            for f in frecuencias
        ]
    if detalle:
        resource["valueString"] = detalle
    return resource


HABITO_DISPLAY = {
    'sueno': 'Hábitos de sueño',
    'alimentacion': 'Hábitos de alimentación',
    'actividad_fisica': 'Hábitos de actividad física',
}
HABITO_SYSTEM = "https://pire.local/fhir/CodeSystem/HabitoPersonal"
HABITO_ESTADO_SYSTEM = "https://pire.local/fhir/CodeSystem/HabitoEstado"
HABITO_ESTADO_DISPLAY = {
    'con_dificultades': 'Con dificultades',
    'sin_dificultades': 'Sin dificultades',
}


def build_habito_observation_resource(patient_id, tipo, estado, texto_libre=None):
    """Hábitos de sueño/alimentación/actividad física (antecedentes
    personales). Igual que SPA: Observation base de FHIR R4, sin perfil
    colombiano equivalente. `estado` ('con_dificultades' |
    'sin_dificultades') va en Observation.interpretation, pensado justo
    para este tipo de bandera cualitativa; el texto libre queda en
    valueString cuando lo hay. Hábitos de actividad física no tiene esa
    bandera (solo frecuencia en texto libre), así que `estado` llega en
    None y se omite interpretation."""
    resource = {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "category": [{
            "coding": [{
                "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                "code": "social-history",
                "display": "Social History",
            }]
        }],
        "code": {
            "coding": [{"system": HABITO_SYSTEM, "code": tipo, "display": HABITO_DISPLAY.get(tipo)}],
            "text": HABITO_DISPLAY.get(tipo),
        },
        "subject": {"reference": f"Patient/{patient_id}"},
    }
    if estado:
        resource["interpretation"] = [{
            "coding": [{"system": HABITO_ESTADO_SYSTEM, "code": estado, "display": HABITO_ESTADO_DISPLAY.get(estado)}]
        }]
    if texto_libre:
        resource["valueString"] = texto_libre
    return resource


RIESGO_SUICIDA_SYSTEM = "https://pire.local/fhir/CodeSystem/RiesgoSuicidaTipo"
RIESGO_SUICIDA_DISPLAY = {
    'ideacion_suicida': 'Ideación suicida',
    'autolesion': 'Autolesión',
    'tentativa_intento': 'Tentativa/intento de suicidio',
    'tristeza_profunda': 'Periodos de tristeza profunda',
}

# Duración de "Periodos de tristeza profunda" — va como extensión sobre la
# entrada de prediction de ese indicador puntual, no sobre todo el recurso,
# porque solo aplica a ese indicador.
DURACION_TRISTEZA_SYSTEM = "https://pire.local/fhir/CodeSystem/DuracionTristezaProfunda"
DURACION_TRISTEZA_DISPLAY = {
    'menos_2_semanas': 'Menos de 2 semanas',
    '2_a_4_semanas': '2 a 4 semanas',
    '1_a_3_meses': '1 a 3 meses',
    '3_a_6_meses': '3 a 6 meses',
    'mas_6_meses': 'Más de 6 meses',
}


def build_riesgo_suicida_resource(
    patient_id, tipos=None, texto_libre=None, duracion_tristeza=None,
    acciones_tomadas=None, ruta_activada=None,
):
    """Riesgo suicida. Sin perfil colombiano equivalente (investigado:
    RiskFactorRDA no aplica, solo cubre riesgo ocupacional y prohíbe texto
    libre); se usa RiskAssessment base de FHIR R4. Cada indicador marcado en
    el checklist (`tipos`) se representa como una entrada independiente de
    RiskAssessment.prediction.outcome, que es justo el elemento pensado para
    enumerar los posibles resultados/hallazgos de una evaluación de riesgo;
    el texto libre queda en note. Si se marcó 'tristeza_profunda' y se
    indicó una duración, esa entrada de prediction lleva además su propia
    extensión con la duración. `acciones_tomadas` (acciones que se tomaron
    en el centro de atención psicológica) y `ruta_activada` (ruta de
    atención que se activó) son texto libre opcional, cada uno como su
    propia entrada de note para no mezclarlos con la descripción general."""
    resource = {
        "resourceType": "RiskAssessment",
        "id": str(uuid.uuid4()),
        "status": "final",
        "subject": {"reference": f"Patient/{patient_id}"},
        "code": {"text": "Riesgo suicida"},
    }
    if tipos:
        predicciones = []
        for t in tipos:
            prediccion = {
                "outcome": {
                    "coding": [{"system": RIESGO_SUICIDA_SYSTEM, "code": t, "display": RIESGO_SUICIDA_DISPLAY.get(t)}],
                    "text": RIESGO_SUICIDA_DISPLAY.get(t),
                }
            }
            if t == 'tristeza_profunda' and duracion_tristeza:
                prediccion["extension"] = [{
                    "url": DURACION_TRISTEZA_SYSTEM,
                    "valueString": duracion_tristeza,
                }]
            predicciones.append(prediccion)
        resource["prediction"] = predicciones
    notas = []
    if texto_libre:
        notas.append({"text": texto_libre})
    if acciones_tomadas:
        notas.append({"text": f"Acciones tomadas en el centro de atención psicológica: {acciones_tomadas}"})
    if ruta_activada:
        notas.append({"text": f"Ruta activada desde el centro de atención psicológica: {ruta_activada}"})
    if notas:
        resource["note"] = notas
    return resource
