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
#
# Repaso 2026-09-15 (primera pasada) contra la guía v1.0.1: se agregaron
# address.city (1..1 en el perfil, faltaba) y se separó name.given en hasta
# 2 entradas (1..2: "primer y segundo nombre").
#
# Repaso 2026-09-15 (segunda pasada, mismo día): se logró leer el JSON
# crudo del StructureDefinition-PatientRDA (en vez de solo la página
# renderizada) y se encontraron y corrigieron 2 problemas estructurales
# reales que la primera pasada no pudo ver:
#   - identifier.system faltaba (patrón fijo del NamingSystem RNEC) y
#     identifier.type.coding solo traía el código colombiano — el perfil
#     exige además la slice "InternationalCode" (HL7 v2-0203, código "PN")
#     antes del código colombiano.
#   - ExtensionBiologicalGender estaba mal ubicada: iba en Patient.extension
#     (junto con nacionalidad/etnia/etc.) pero el path real del perfil es
#     "Patient.gender.extension" — anidada dentro del elemento "gender"
#     (representación FHIR JSON: el campo hermano "_gender"), no al nivel
#     del recurso.
# Repaso 2026-09-15 (tercera pasada): cruce contra la guía hermana "FHIR
# Colombia Core" (co.fhir.guide/core) confirmó que el NamingSystem RNEC no
# aplica a todos los tipos de documento (ver TIPOS_DOCUMENTO_RNEC e
# IDENTIFIER_NAMING_SYSTEM más abajo).
#
# Repaso 2026-09-15 (cuarta pasada, el más confiable de todos): el usuario
# consiguió un EJEMPLO REAL Y COMPLETO de un Patient RDA aceptado por la
# plataforma de MinSalud — viene del Postman oficial de la API de
# interoperabilidad ("InteropAPI Minsalud Sandbox - Prestadores"),
# operación $enviar-rda-paciente. A diferencia de leer el
# StructureDefinition (que dice qué es válido, no necesariamente cómo se
# ve en la práctica), esto es un payload real que la plataforma procesa.
# Confirmó exactamente lo ya corregido (identifier con 2 slices,
# _gender anidado) y encontró 2 correcciones más:
#   - ExtensionDivipolaMunicipality va anidada en "_city" (dentro de
#     address.city), no en address.extension.
#   - address.country también lleva su propia extensión anidada
#     ("_country" con ExtensionCountryCode) — no se estaba usando.
# Y confirmó que Composition.confidentiality="N" y
# Composition.event.code (modalidad "01" + grupo "01") — que antes eran
# la mejor suposición disponible — son exactamente los valores reales.
#
# Sigue sin resolver: el ejemplo real manda el NOMBRE del país en
# address.country ("Colombia"), no el código ISO — aquí se sigue usando el
# código ISO porque resolverlo al nombre en español requeriría tocar
# patient_form_helper.py (compartido con el resto de PIRE, fuera del
# alcance de este archivo) — no es un bloqueo, un código ISO es un valor
# de texto libre válido para ese campo, solo no es idéntico al ejemplo.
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

# NamingSystem (no es un CodeSystem, pero mismo namespace) — confirmado
# 2026-09-15 leyendo directo el StructureDefinition-PatientRDA.json:
# Patient.identifier:NationalPersonIdentifier exige este patrón en
# identifier.system, y Patient.identifier.type.coding exige 2 slices (no
# solo el código colombiano que ya se mandaba): el código internacional
# HL7 fijo "PN" + el código colombiano (tipo de documento).
# CONFIRMADO 2026-09-15 (tercera pasada, con el JSON completo de la guía
# hermana CO Core — StructureDefinition-PatientCO.json, que comparte esta
# misma librería de extensiones/identificadores con la Guía RDA): la duda
# de la nota anterior era real. RNEC (Registraduría Nacional del Estado
# Civil) SÍ es específico para el identificador de ciudadanos colombianos
# (slice "NationalPersonIdentifier": CC/TI/RC) — para pasaporte hay un
# NamingSystem totalmente distinto (Pasaportes), y para cédula de
# extranjería (CE, la emite Migración Colombia, no la RNEC) tampoco
# aplicaría RNEC. Esto es de la guía CO Core, no de la RDA misma (son
# guías hermanas, no se confirmó 1 a 1 contra PatientRDA), así que en vez
# de adivinar el NamingSystem exacto para CE/pasaporte, se omite
# identifier.system para esos casos — más seguro que afirmar un valor que
# no se pudo verificar.
IDENTIFIER_NAMING_SYSTEM = "https://fhir.minsalud.gov.co/rda/NamingSystem/RNEC"
# Tipos de documento de ciudadano/civil colombiano — a estos sí se les
# aplica el NamingSystem RNEC. El resto (CE, PA, PPT — documentos que no
# expide la RNEC) se deja sin identifier.system.
TIPOS_DOCUMENTO_RNEC = {'CC', 'TI', 'RC', 'MS'}
IDENTIFIER_TYPE_INTERNATIONAL_SYSTEM = "http://terminology.hl7.org/CodeSystem/v2-0203"
IDENTIFIER_TYPE_INTERNATIONAL_CODE = "PN"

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

    # name.given (1..2 en el perfil: "Primer y segundo nombre" como
    # entradas separadas del arreglo). El formulario de Psicología solo
    # tiene un campo "Nombres" de texto libre, así que se separa en la
    # primera palabra ("primer nombre") y el resto ("segundo nombre" — si
    # el paciente tiene más de dos nombres, quedan juntos ahí en vez de
    # perderse) en lugar de mandar todo como una sola entrada.
    nombres_partes = data['nombres'].strip().upper().split(maxsplit=1)

    nombre = {
        "use": "official",
        "family": data['apellido_paterno'].strip().upper(),
        "given": nombres_partes or [data['nombres'].strip().upper()],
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

    # address:HomeAddress.city (1..1 en el perfil, "Municipio") — el campo
    # base de texto es obligatorio; el formulario manda "Municipio,
    # Departamento" (mismo texto usado para resolver el código DIVIPOLA en
    # patient_form_helper.py), así que se toma solo la primera parte para
    # el nombre del municipio.
    #
    # 2026-09-15 (cuarta pasada — ejemplo real oficial de MinSalud, del
    # Postman de la API de interoperabilidad, operación
    # $enviar-rda-paciente): se confirmó la estructura exacta contra un
    # payload real aceptado por la plataforma, no solo contra la
    # documentación del perfil. Dos correcciones que salieron de ahí:
    #   - ExtensionDivipolaMunicipality va anidada DENTRO de "city" (el
    #     campo hermano "_city"), no en address.extension como se tenía
    #     antes — igual patrón que _family/_gender en otros lugares de
    #     este mismo archivo.
    #   - address.country también lleva su extensión anidada
    #     ("_country" con ExtensionCountryCode) — se agrega ahora que se
    #     confirmó que existe y se usa (antes estaba definida en EXT pero
    #     sin usar). El ejemplo real manda el NOMBRE del país en
    #     "country" (p.ej. "Colombia"), no el código ISO; aquí se sigue
    #     mandando el código ISO en el campo base porque el formulario no
    #     tiene a mano el nombre en español sin tocar patient_form_helper.py
    #     (compartido con el resto de PIRE) — queda como mejora pendiente,
    #     no bloquea nada porque el código ISO es un valor válido para un
    #     campo de texto libre como address.country.
    municipio_nombre = (data.get('municipio_residencia') or '').split(',')[0].strip()
    address = {
        "use": "home",
        "line": [data['direccion_residencia'].strip()],
        "country": data['nacionalidad'],
        "_country": {
            "extension": [{
                "url": EXT['country_code'],
                "valueCoding": {"system": CS['iso3166'], "code": data['nacionalidad']}
            }]
        },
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
    if municipio_nombre:
        address["city"] = municipio_nombre
    # El municipio DIVIPOLA solo aplica a pacientes de nacionalidad
    # colombiana (el formulario lo deshabilita para cualquier otro país,
    # ver static/js/identificacion_paciente.js) — se omite la extensión
    # por completo en vez de mandar un code vacío/inválido.
    if data.get('municipio_codigo_divipola'):
        address["_city"] = {
            "extension": [{
                "url": EXT['divipola_municipality'],
                "valueCoding": {
                    "system": CS['divipola'],
                    "code": data['municipio_codigo_divipola']
                }
            }]
        }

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
    ]

    # ExtensionBiologicalGender NO va en Patient.extension (top-level) —
    # confirmado 2026-09-15 leyendo el StructureDefinition: el path exacto
    # es "Patient.gender.extension", es decir, va anidada DENTRO del
    # elemento primitivo "gender" (representación FHIR JSON con el
    # elemento hermano "_gender"), no junto a nacionalidad/etnia/etc.
    gender_extension = {
        "extension": [{
            "url": EXT['biological_gender'],
            "valueCoding": {"system": CS['gender_group'], "code": data['sexo_biologico']}
        }]
    }

    for codigo in data['discapacidad']:
        extensions.append({
            "url": EXT['disability'],
            "valueCoding": {"system": CS['disability'], "code": codigo}
        })

    identifier = {
        "use": "official",
        "type": {
            "coding": [
                {
                    "system": IDENTIFIER_TYPE_INTERNATIONAL_SYSTEM,
                    "code": IDENTIFIER_TYPE_INTERNATIONAL_CODE,
                },
                {
                    "system": CS['person_identifier'],
                    "code": data['tipo_documento']
                },
            ]
        },
        "value": data['numero_documento'].strip()
    }
    if data['tipo_documento'] in TIPOS_DOCUMENTO_RNEC:
        identifier["system"] = IDENTIFIER_NAMING_SYSTEM

    return {
        "resourceType": "Patient",
        "id": patient_id,
        "meta": {"profile": [PATIENT_RDA_PROFILE]},
        "active": True,
        "identifier": [identifier],
        "name": [nombre],
        "gender": SEXO_ADMINISTRATIVO_FHIR.get(data['sexo_biologico'], 'unknown'),
        "_gender": gender_extension,
        "birthDate": data['fecha_nacimiento'],
        # El ejemplo real de MinSalud manda deceasedBoolean explícito (no
        # lo deja ausente) — se agrega en False porque en PIRE no hay
        # ningún dato de fallecimiento capturado, así que siempre es este
        # el caso al momento de identificar al paciente.
        "deceasedBoolean": False,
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
