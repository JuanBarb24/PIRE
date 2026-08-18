# =============================================================================
# CONSTRUCTOR DE RECURSOS FHIR — PERFIL PatientRDA
# -----------------------------------------------------------------------------
# Construye (sin hacer I/O) los recursos Patient y RelatedPerson a partir de
# los datos ya validados del formulario de identificación de paciente.
# Lo usan tanto el módulo de Psicología como la creación general de
# pacientes del resto de PIRE — es el único constructor de este recurso en
# todo el sistema.
#
# Las URLs canónicas de "EXT" y "CS" se verificaron directamente contra la
# guía RDA de MinSalud (https://vulcano.ihcecol.gov.co). Las marcadas
# "inferida" siguen el mismo patrón de nomenclatura que las ya confirmadas
# una por una, pero no se verificaron individualmente contra su
# StructureDefinition — si en algún momento tienen acceso directo a la guía
# completa, vale la pena confirmarlas.
# =============================================================================

import uuid

PATIENT_RDA_PROFILE = "https://fhir.minsalud.gov.co/rda/StructureDefinition/PatientRDA"

EXT = {
    # -- confirmadas --
    'nationality': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionPatientNationality",
    'birth_place': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionBirthPlace",
    'ethnicity': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionPatientEthnicity",
    'disability': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionPatientDisability",
    'gender_identity': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionPatientGenderIdentity",
    'fathers_family_name': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionFathersFamilyName",
    'mothers_family_name': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionMothersFamilyName",
    'residence_zone': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionResidenceZone",
    # -- inferidas por patrón (mismo namespace, no verificadas una a una) --
    'biological_gender': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionBiologicalGender",
    'divipola_municipality': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionDivipolaMunicipality",
    'country_code': "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionCountryCode",
}

CS = {
    'person_identifier': "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianPersonIdentifier",
    'ethnic_group': "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianEthnicGroup",
    'disability': "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianDisabilityClassification",
    'residence_zone': "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianResidenceZone",
    'gender_group': "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianGenderGroup",
    'divipola': "https://fhir.minsalud.gov.co/rda/CodeSystem/DIVIPOLA",
    'iso3166': "urn:iso:std:iso:3166",
    # Namespace IHC (más antiguo, no del guía RDA) — es el único que
    # encontramos publicado para identidad de género.
    'gender_identity': "https://www.minsalud.gov.co/ihc/fhir/CodeSystem/IdentidadGeneroCS",
}

GENERO_IDENTIDAD_CODIGO = {
    'masculino': '01',
    'femenino': '02',
    'no_binario': '03',
    'otro': '04',
}

SEXO_ADMINISTRATIVO_FHIR = {
    # ColombianGenderGroup (01 Hombre, 02 Mujer, 03 Indeterminado) -> gender
    # administrativo estandar de FHIR (male/female/other/unknown)
    '01': 'male',
    '02': 'female',
    '03': 'other',
}


def build_patient_resource(data):
    """Construye un recurso Patient conforme al perfil PatientRDA.

    `data` es un dict plano ya validado por la ruta (no el request.form
    crudo), con 'discapacidad' como lista de códigos.
    """
    patient_id = str(uuid.uuid4())

    nombre = {
        "use": "official",
        "family": data['apellido_paterno'].strip().upper(),
        "given": [data['nombres'].strip().upper()],
        "_family": {
            "extension": [
                {
                    "url": EXT['fathers_family_name'],
                    "valueString": data['apellido_paterno'].strip().upper()
                },
                {
                    "url": EXT['mothers_family_name'],
                    "valueString": data['apellido_materno'].strip().upper()
                }
            ]
        }
    }

    address = {
        "use": "home",
        "line": [data['direccion_residencia'].strip()],
        "country": data['nacionalidad'],
        "extension": [
            {
                "url": EXT['residence_zone'],
                "valueCoding": {
                    "system": CS['residence_zone'],
                    "code": data['zona_residencia']
                }
            }
        ]
    }
    # El municipio DIVIPOLA solo aplica a pacientes de nacionalidad
    # colombiana (el formulario lo deshabilita para cualquier otro país,
    # ver static/js/identificacion_paciente.js) — se omite la extensión
    # por completo en vez de mandar un code vacío/inválido.
    if data.get('municipio_codigo_divipola'):
        address["extension"].append({
            "url": EXT['divipola_municipality'],
            "valueCoding": {
                "system": CS['divipola'],
                "code": data['municipio_codigo_divipola']
            }
        })

    extensions = [
        {
            "url": EXT['nationality'],
            "valueCoding": {"system": CS['iso3166'], "code": data['nacionalidad']}
        },
        {
            "url": EXT['birth_place'],
            "valueAddress": {"country": data['lugar_nacimiento']}
        },
        {
            "url": EXT['ethnicity'],
            "valueCoding": {"system": CS['ethnic_group'], "code": data['grupo_etnico']}
        },
        {
            "url": EXT['gender_identity'],
            "valueCoding": {
                "system": CS['gender_identity'],
                "code": GENERO_IDENTIDAD_CODIGO.get(data['identidad_genero'], '04')
            }
        },
        {
            "url": EXT['biological_gender'],
            "valueCoding": {"system": CS['gender_group'], "code": data['sexo_biologico']}
        },
    ]

    for codigo in data['discapacidad']:
        extensions.append({
            "url": EXT['disability'],
            "valueCoding": {"system": CS['disability'], "code": codigo}
        })

    return {
        "resourceType": "Patient",
        "id": patient_id,
        "meta": {"profile": [PATIENT_RDA_PROFILE]},
        "active": True,
        "identifier": [{
            "use": "official",
            "type": {
                "coding": [{
                    "system": CS['person_identifier'],
                    "code": data['tipo_documento']
                }]
            },
            "value": data['numero_documento'].strip()
        }],
        "name": [nombre],
        "gender": SEXO_ADMINISTRATIVO_FHIR.get(data['sexo_biologico'], 'unknown'),
        "birthDate": data['fecha_nacimiento'],
        "address": [address],
        "extension": extensions,
    }


def build_related_person_resource(data, patient_id):
    """Construye el RelatedPerson del contacto de emergencia. Como la
    sección es opcional, devuelve None si no se diligenció nada."""
    nombre = (data.get('contacto_emergencia_nombre') or '').strip()
    telefono = (data.get('contacto_emergencia_telefono') or '').strip()

    if not nombre and not telefono:
        return None

    related_person = {
        "resourceType": "RelatedPerson",
        "id": str(uuid.uuid4()),
        "patient": {"reference": f"Patient/{patient_id}"},
        "active": True,
    }

    if nombre:
        related_person["name"] = [{"text": nombre}]

    if telefono:
        prefijo = (data.get('contacto_emergencia_prefijo') or '').strip()
        related_person["telecom"] = [{
            "system": "phone",
            "value": f"{prefijo}{telefono}"
        }]

    relacion = (data.get('contacto_emergencia_relacion') or '').strip()
    if relacion:
        related_person["relationship"] = [{"text": relacion}]

    return related_person
