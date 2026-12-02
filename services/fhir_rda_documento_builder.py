# =============================================================================
# GENERACIÓN DEL DOCUMENTO "RDA PACIENTE" (Composition + Bundle tipo documento)
# -----------------------------------------------------------------------------
# Arma el documento RDA de antecedentes manifestados por el paciente, según
# el perfil CompositionPatientStatementRDA de la Guía RDA de MinSalud
# (https://vulcano.ihcecol.gov.co/StructureDefinition-CompositionPatientStatementRDA,
# verificado 2026-09-15). No crea ningún recurso clínico nuevo: reúne bajo
# un Bundle tipo "document" los recursos que YA existen en el servidor FHIR
# para ese paciente (Condition, FamilyMemberHistory, MedicationStatement,
# AllergyIntolerance — construidos por fhir_antecedentes_builder.py) más el
# propio Patient y el Practitioner que firma como autor. El único recurso
# nuevo que se crea es la Composition misma, que sí se guarda en el
# servidor FHIR para que quede como un documento real y consultable, no
# solo una vista de pantalla.
#
# *** AVISO DE ALCANCE — leer antes de usar esto para un trámite real ***
# Esta implementación sigue la estructura y los campos documentados
# públicamente en la guía técnica (secciones, LOINC, cardinalidad), pero NO
# se validó contra el validador FHIR oficial de MinSalud/HL7 Colombia — no
# hubo acceso a esa herramienta en esta sesión. Antes de usar el documento
# generado aquí para un trámite de conformidad o certificación real, hay
# que correrlo por ese validador.
#
# 2026-09-15 (segunda pasada): se logró leer directamente el JSON del
# StructureDefinition (differential.element) en vez de solo la página
# renderizada — con eso se confirmaron el "section" (4..4, LOINC
# correctos), "event.code" (2 slices obligatorias) y "type", y se agregó
# "confidentiality" (valor fijo "N").
#
# 2026-09-15 (tercera pasada — LA MÁS CONFIABLE): el usuario consiguió un
# EJEMPLO REAL Y COMPLETO de un documento RDA Paciente, del Postman
# oficial de la API de interoperabilidad de MinSalud ("InteropAPI Minsalud
# Sandbox - Prestadores"), operación POST Composition/$enviar-rda-paciente
# — un payload que la plataforma de verdad procesa, no solo lo que dice
# ser válido el StructureDefinition. Confirmó exactamente lo que ya se
# tenía (las 4 secciones con sus LOINC, event.code con modalidad "01" +
# grupo "01", confidentiality="N") y corrigió/agregó:
#   - Las referencias entre recursos del Bundle (Composition.subject,
#     Composition.author, section.entry) son por FRAGMENTO LOCAL ("#id",
#     igual que un id "contained") en vez de "ResourceType/id" — así es
#     como la operación real espera el Bundle. Ya corregido en _seccion()
#     y aquí.
#   - Se agregaron los "display" LOINC oficiales de cada sección (en
#     inglés, tal como vienen en LOINC).
#   - El Practitioner del "author" tiene que venir INCLUIDO como recurso
#     del Bundle (no solo referenciado) — antes solo se armaba la
#     referencia; se agregó traerlo con PractitionerService.
#   - Composition.attester y Composition.custodian SÍ aparecen en el
#     ejemplo real (ambos apuntando a un mismo Organization perfilado
#     como CareDeliveryOrganizationRDA, con identifier de NIT + código de
#     habilitación REPS) — confirma que existen y se usan en la práctica,
#     pero se mantienen SIN incluir: haría falta el código REPS real de
#     UNICOC como IPS, que todavía no existe (no está habilitada). El día
#     que exista, agregar ese Organization es directo (misma estructura
#     que el ejemplo).
# Sigue sin resolver: Composition.identifier.value se sigue generando como
# UUID propio (el ejemplo no deja ver el formato exacto que exige el
# NamingSystem oficial para ese campo en particular).
# Además: esta ruta arma la operación "$rda-paciente" a nivel de
# aplicación (Flask), no como una operación FHIR nativa sobre el servidor
# Blaze — ver el aviso de alcance de la Sección 3 del panorama de
# cumplimiento (routes.py, ruta rda_paciente_documento) para la diferencia
# entre esto y la certificación como "operador tecnológico" ante MinSalud.
# =============================================================================

import json
import os
import uuid
from datetime import datetime

import requests
from flask import url_for

from config.settings import FHIR_BASE_URL
from services import fhir_antecedentes_builder as ant_builder
from services.patient_form_helper import normalizar_texto
from services.practitioner_service import PractitionerService

COMPOSITION_RDA_PACIENTE_PROFILE = "https://fhir.minsalud.gov.co/rda/StructureDefinition/CompositionPatientStatementRDA"
COMPOSITION_IDENTIFIER_SYSTEM = "https://fhir.minsalud.gov.co/rda/NamingSystem/identifier-RDA"

LOINC_SYSTEM = "http://loinc.org"
COMPOSITION_TYPE_CODE = "102089-0"
COMPOSITION_TYPE_DISPLAY = "FHIR resource patient medical record"
COMPOSITION_TITLE = "Resumen Digital de Atención en Salud - RDA de antecedentes manifestados por el paciente"

MODALIDAD_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianTechModality"
MODALIDAD_INTRAMURAL = ("01", "Intramural")
GRUPO_SERVICIOS_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/GrupoServicios"
GRUPO_SERVICIOS_CONSULTA_EXTERNA = ("01", "Consulta externa")

EMPTY_REASON_SYSTEM = "http://terminology.hl7.org/CodeSystem/list-empty-reason"

# (código LOINC, display LOINC oficial, título en español, resourceType,
# parámetro de búsqueda FHIR). El display LOINC se confirmó contra un
# ejemplo real de MinSalud (ver aviso de alcance arriba) — queda en
# inglés porque así viene en el propio LOINC, no se traduce.
SECCIONES_RDA_PACIENTE = [
    ('10160-0', 'History of Medication use Narrative', 'Historial de medicamentos', 'MedicationStatement', 'subject'),
    ('48765-2', 'Allergies and adverse reactions Document', 'Historial de alergias, intolerancias y reacciones adversas', 'AllergyIntolerance', 'patient'),
    ('11450-4', 'Problem list - Reported', 'Historial de diagnósticos de problemas de salud', 'Condition', 'subject'),
    ('10157-6', 'History of family member diseases Narrative', 'Historial de antecedentes familiares', 'FamilyMemberHistory', 'patient'),
]


def _buscar(resource_type, param, patient_id):
    url = f"{FHIR_BASE_URL}/{resource_type}?{param}=Patient/{patient_id}&_count=1000"
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return [e['resource'] for e in response.json().get('entry', [])]


def _condiciones_antecedentes_personales(patient_id):
    """Solo los Condition de Antecedentes personales (con la categoría
    propia SubseccionAntecedente) — el mismo recurso Condition también lo
    usa Impresión Diagnóstica (categoría FHIR estándar
    "encounter-diagnosis"), y esos NO deben colarse en la sección
    "sectionProblems" del documento RDA Paciente (que es específicamente
    de antecedentes referidos por el paciente, no de diagnósticos de la
    consulta). Mismo filtro que services/antecedentes_view_helper.py."""
    resultado = []
    for c in _buscar('Condition', 'subject', patient_id):
        tiene_categoria = any(
            coding.get('system') == ant_builder.SUBSECCION_ANTECEDENTE_SYSTEM
            for cat in c.get('category', []) for coding in cat.get('coding', [])
        )
        if tiene_categoria:
            resultado.append(c)
    return resultado


_BUSCADORES = {
    'MedicationStatement': lambda pid: _buscar('MedicationStatement', 'subject', pid),
    'AllergyIntolerance': lambda pid: _buscar('AllergyIntolerance', 'patient', pid),
    'Condition': _condiciones_antecedentes_personales,
    'FamilyMemberHistory': lambda pid: _buscar('FamilyMemberHistory', 'patient', pid),
}


def _seccion(codigo_loinc, display_loinc, titulo, recursos):
    entrada = {
        "title": titulo,
        "code": {"coding": [{"system": LOINC_SYSTEM, "code": codigo_loinc, "display": display_loinc}]},
    }
    if recursos:
        # Referencia local por fragmento ("#id"), NO "ResourceType/id" —
        # confirmado contra el ejemplo real de MinSalud (ver aviso de
        # alcance arriba): así es como la operación $enviar-rda-paciente
        # espera las referencias entre los recursos de un mismo Bundle.
        entrada["entry"] = [{"reference": f"#{r['id']}"} for r in recursos]
    else:
        entrada["emptyReason"] = {"coding": [{"system": EMPTY_REASON_SYSTEM, "code": "nilknown"}]}
    return entrada


def hay_antecedentes_para_documento(patient_id):
    """True si el paciente tiene algo guardado en alguna de las 4
    secciones — evita ofrecer "Generar documento RDA" para un paciente sin
    ningún antecedente todavía."""
    return any(_BUSCADORES[rt](patient_id) for _, _, _, rt, _ in SECCIONES_RDA_PACIENTE)


def construir_documento_rda_paciente(patient_id, patient_resource, practitioner_id=None, autor_nombre=None):
    """Arma (Composition, Bundle) del documento "RDA Paciente" para un
    paciente. `patient_resource` es el recurso Patient crudo (ya obtenido
    por el llamador vía PatientService, para no repetir esa consulta).
    Devuelve (composition_dict, bundle_dict) — ninguno de los dos se
    guarda aquí, eso lo decide el llamador (ver
    guardar_composition_en_fhir)."""
    secciones_datos = {rt: _BUSCADORES[rt](patient_id) for _, _, _, rt, _ in SECCIONES_RDA_PACIENTE}

    ahora = datetime.now()
    hoy = ahora.date().isoformat()
    composition_id = str(uuid.uuid4())

    # Referencias locales por fragmento ("#id"), confirmadas contra el
    # ejemplo real de MinSalud — ver nota en _seccion(). Si hay
    # practitioner_id, el propio recurso Practitioner tiene que ir incluido
    # en el Bundle (no solo referenciado) para que "#id" resuelva a algo.
    practitioner_resource = None
    if practitioner_id:
        try:
            practitioner_resource = PractitionerService().get_practitioner(practitioner_id)
        except Exception:
            practitioner_resource = None
    if practitioner_resource:
        autor = [{"reference": f"#{practitioner_id}"}]
    else:
        # El perfil pide 1..1 en author; sin Practitioner vinculado a la
        # sesión (caso raro: debería tenerlo todo el que diligencia
        # pacientes) o si no se pudo obtener el recurso, se deja como
        # referencia de texto libre en vez de fallar la generación del
        # documento.
        autor = [{"display": autor_nombre or "Desconocido"}]

    composition = {
        "resourceType": "Composition",
        "id": composition_id,
        "meta": {"profile": [COMPOSITION_RDA_PACIENTE_PROFILE]},
        "identifier": {"system": COMPOSITION_IDENTIFIER_SYSTEM, "value": str(uuid.uuid4())},
        "status": "final",
        "type": {
            "coding": [{"system": LOINC_SYSTEM, "code": COMPOSITION_TYPE_CODE, "display": COMPOSITION_TYPE_DISPLAY}],
        },
        "subject": {"reference": f"#{patient_id}"},
        "date": ahora.isoformat(),
        "author": autor,
        "title": COMPOSITION_TITLE,
        # Confirmado 2026-09-15 leyendo el StructureDefinition-CompositionPatientStatementRDA.json:
        # confidentiality trae un valor fijo ("N", normal/no restringido) —
        # no se confirmó con certeza si el elemento en sí es obligatorio u
        # opcional (lecturas contradictorias), pero incluirlo con el valor
        # correcto no hace daño en ningún caso.
        "confidentiality": "N",
        "event": [{
            "period": {"start": hoy, "end": hoy},
            "code": [
                {"coding": [{"system": MODALIDAD_SYSTEM, "code": MODALIDAD_INTRAMURAL[0], "display": MODALIDAD_INTRAMURAL[1]}]},
                {"coding": [{"system": GRUPO_SERVICIOS_SYSTEM, "code": GRUPO_SERVICIOS_CONSULTA_EXTERNA[0], "display": GRUPO_SERVICIOS_CONSULTA_EXTERNA[1]}]},
            ],
        }],
        "section": [
            _seccion(codigo, display, titulo, secciones_datos[rt])
            for codigo, display, titulo, rt, _ in SECCIONES_RDA_PACIENTE
        ],
    }

    recursos_incluidos = [composition, patient_resource]
    if practitioner_resource:
        recursos_incluidos.append(practitioner_resource)
    for _, _, _, rt, _ in SECCIONES_RDA_PACIENTE:
        recursos_incluidos.extend(secciones_datos[rt])

    bundle = {
        "resourceType": "Bundle",
        "id": str(uuid.uuid4()),
        "type": "document",
        "timestamp": ahora.isoformat(),
        "entry": [{"fullUrl": f"urn:uuid:{r['id']}", "resource": r} for r in recursos_incluidos],
    }
    return composition, bundle


def guardar_composition_en_fhir(composition, bundle):
    """Persiste la Composition en el servidor FHIR (los demás recursos del
    Bundle ya existían de antes — solo la Composition es nueva). Deja el
    documento como un recurso real y consultable (`GET Composition/{id}`),
    no solo una vista de pantalla.

    IMPORTANTE: Blaze no respeta el "id" que el cliente propone en un POST
    (a diferencia de un PUT con id conocido) — asigna el suyo propio y
    descarta el nuestro, igual que con cualquier otro recurso de este
    sistema (por eso en el resto de PIRE nunca se vuelve a buscar nada por
    el id que uno mismo generó, siempre por búsqueda). Por eso esta función
    reemplaza el id "provisional" de la Composition, tanto en el propio
    dict `composition` como en su entrada dentro del `bundle`, por el id
    real que devolvió el servidor — así el documento que se descarga
    coincide con lo que de verdad quedó guardado y es consultable."""
    response = requests.post(
        f"{FHIR_BASE_URL}/Composition", headers={"Content-Type": "application/fhir+json"},
        json=composition, timeout=15,
    )
    if response.status_code not in (200, 201):
        raise Exception(f"{response.status_code} - {response.text[:300]}")
    guardada = response.json()
    id_real = guardada.get('id') or composition['id']

    composition['id'] = id_real
    for entrada in bundle['entry']:
        if entrada['resource'].get('resourceType') == 'Composition':
            entrada['resource']['id'] = id_real
            entrada['fullUrl'] = f"urn:uuid:{id_real}"

    return id_real


# =============================================================================
# DOCUMENTO "RDA CONSULTA EXTERNA" (perfil real: CompositionAmbulatoryRDA,
# no "CompositionConsultaExternaRDA" como se pensaba antes de tener el
# ejemplo — LOINC 51845-6 "Outpatient Consult note")
# -----------------------------------------------------------------------------
# 2026-09-15: verificado contra el mismo ejemplo real de MinSalud que
# confirmó "RDA Paciente" (operación $enviar-rda-consulta-externa del
# Postman "InteropAPI Minsalud Sandbox - Prestadores"). Representa UNA
# consulta puntual (a diferencia de "RDA Paciente", que es de antecedentes
# generales) — requiere un Encounter (perfil EncounterAmbulatoryRDA) del
# que el Composition cuelga.
#
# *** AVISO DE ALCANCE — este documento es más grande que RDA Paciente ***
# El ejemplo real trae 9 secciones con datos reales de un caso médico
# (EPS, incapacidad laboral, receta de medicamentos, remisión). De esas,
# 2 NO APLICAN al alcance de Psicología (no expide incapacidades ni
# prescribe medicamentos) y quedan siempre vacías — ver RAZON_SECCION_VACIA.
# Las otras 7 sí se construyen cuando el paciente/la consulta tiene el
# dato correspondiente:
#   - Diagnóstico          -> Condition ya construido por Impresión
#                              Diagnóstica (categoría FHIR estándar
#                              "encounter-diagnosis"). Nota: en PIRE esa
#                              sección es POR PACIENTE, no por consulta
#                              puntual — se reutiliza el diagnóstico
#                              vigente del paciente como si fuera "el
#                              diagnóstico de esta consulta", que es una
#                              aproximación razonable pero no 100% literal
#                              al modelo de la guía.
#   - Alergias              -> mismo AllergyIntolerance de Antecedentes
#                              (RDA Paciente, sección 46.1).
#   - Factores de riesgo    -> mismo RiskAssessment (riesgo suicida) de
#                              Antecedentes.
#   - EPS/entidad responsable -> Organization construida a partir de
#                              pacientes_locales_db (código de EPS elegido
#                              en la identificación) cruzado contra
#                              catalogos/eps.json (nombre, NIT). Si el
#                              paciente no tiene EPS registrada, la
#                              sección queda vacía con su motivo puntual.
#                              *** SIN VERIFICAR contra un ejemplo real ***
#                              — el ejemplo oficial de MinSalud no dejó
#                              ver el contenido de esta sección en
#                              particular, así que la estructura del
#                              Organization sigue el patrón genérico HL7
#                              (identifier + type "pay"/Payer), no un
#                              perfil RDA confirmado campo por campo.
#   - Demografía/ocupación -> Observation (LOINC 11295-3 "Occupation",
#                              con LOINC 58348-8 "Employer" como
#                              component si hay empresa/institución) a
#                              partir de pacientes_locales_db. Se intenta
#                              resolver el texto libre de "ocupación" al
#                              código CIUO-08 del catálogo
#                              catalogos/ocupaciones_rips.json (mismo
#                              patrón que resolver_municipio); si no
#                              coincide con ninguna entrada, se manda solo
#                              como texto libre. *** SIN VERIFICAR contra
#                              un ejemplo real ***, mismo motivo que EPS.
#   - Remisiones            -> ServiceRequest, solo si esta consulta
#                              puntual tiene un Formato de remisión
#                              diligenciado (remision_db.py) — es un
#                              anexo situacional (no todas las consultas
#                              remiten al paciente), así que es normal y
#                              esperado que la mayoría de las consultas no
#                              tengan nada que mostrar aquí.
#   - Documentos de soporte -> un DocumentReference por cada anexo de
#                              ESTA consulta que ya tenga su PDF
#                              disponible (certificado de proceso,
#                              reporte de sesión, informe psicológico,
#                              etc. — ver ANEXOS_DOCUMENTO_SOPORTE),
#                              apuntando a la misma URL de descarga que
#                              ya existe en la aplicación
#                              (attachment.url), sin duplicar el PDF como
#                              archivo dentro de FHIR.
# En los 3 últimos casos ("podría construirse pero depende del caso") la
# sección queda vacía con emptyReason + el motivo puntual (RAZON_SECCION_VACIA)
# cuando ESE paciente/consulta en particular no tiene el dato — no porque
# la función no exista.
#
# El Encounter.serviceType (código CUPS) es 1..1 OBLIGATORIO en el perfil
# — por eso este documento solo puede generarse si la consulta ya tiene el
# Reporte de sesión (Anexo 6) diligenciado con su código CUPS (ver
# hay_datos_para_documento_consulta). Encounter.location y
# Encounter.serviceProvider (además del "encounterService"/REPS dentro de
# type, y la extensión de remisión ExtensionDischargeDisposition) se
# omiten deliberadamente — igual que Composition.custodian en RDA
# Paciente, exigirían el código de habilitación REPS real de UNICOC como
# IPS, que no existe todavía.
# =============================================================================

ENCOUNTER_AMBULATORY_PROFILE = "https://fhir.minsalud.gov.co/rda/StructureDefinition/EncounterAmbulatoryRDA"
COMPOSITION_CONSULTA_PROFILE = "https://fhir.minsalud.gov.co/rda/StructureDefinition/CompositionAmbulatoryRDA"
COMPOSITION_CONSULTA_TYPE_CODE = "51845-6"
COMPOSITION_CONSULTA_TYPE_DISPLAY = "Outpatient Consult note"
COMPOSITION_CONSULTA_TITLE = "RDA Consulta"

ENCOUNTER_CLASS_SYSTEM = "http://terminology.hl7.org/CodeSystem/v3-ActCode"
ENTORNO_ATENCION_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/EntornoAtencion"
# "05 Institucional" — PIRE/Psicología atiende siempre en el consultorio
# institucional, nunca a domicilio ni en otro entorno, así que este valor
# fijo es razonable (no hay variabilidad real que capturar en el
# formulario todavía).
ENTORNO_INSTITUCIONAL = ("05", "Institucional")
CUPS_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/CUPS"
PARTICIPANT_TYPE_SYSTEM = "http://terminology.hl7.org/CodeSystem/v3-ParticipationType"
DIAGNOSIS_ROLE_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/ColombianDiagnosisRole"
DIAGNOSIS_ROLE_PRIMARIO = ("8319008", "diagnóstico primario")
DIAGNOSIS_TYPE_EXT = "https://fhir.minsalud.gov.co/rda/StructureDefinition/ExtensionDiagnosisType"
DIAGNOSIS_TYPE_SYSTEM = "https://fhir.minsalud.gov.co/rda/CodeSystem/RIPSTipoDiagnosticoPrincipalVersion2"
# "02 Confirmado Nuevo" por defecto: PIRE no distingue hoy en Impresión
# Diagnóstica si un diagnóstico es nuevo/repetido/presuntivo/confirmado
# para efectos RIPS — se asume el caso más común (diagnóstico confirmado
# por el profesional). Sin verificar contra un ejemplo con otro valor.
DIAGNOSIS_TYPE_DEFAULT = ("02", "Confirmado Nuevo")

# (código LOINC, display LOINC oficial, título en español)
SECCIONES_RDA_CONSULTA = [
    ('48768-6', 'Payment sources Document', 'Entidad(es) responsable(s) por el plan de beneficios en salud (consulta)'),
    ('74208-0', 'Demographic information + History of occupation Document', 'Otros datos demográficos'),
    ('105583-9', 'Worker Sick leave form', 'Datos incapacidad (SIPE – Sistema de Incapacidades y Prestaciones Economicas)'),
    ('11450-4', 'Problem list - Reported', 'Historial de diagnósticos de problemas de salud'),
    ('48765-2', 'Allergies and adverse reactions Document', 'Historial de alergias, intolerancias y reacciones adversas'),
    ('75492-9', 'Risk assessment and screening note', 'Factores de riesgo'),
    ('10160-0', 'History of Medication use Narrative', 'Historial de medicamentos'),
    ('61146-1', 'Orders for services Document', 'Órdenes, prescripciones o solicitudes de servicio'),
    ('55107-7', 'Addendum Document', 'Documentos de soporte'),
]

# Motivos de sección vacía CUANDO ESE PACIENTE/CONSULTA en particular no
# tiene el dato correspondiente. 105583-9 y 10160-0 son fijos (no aplican
# nunca al alcance de Psicología); los otros 4 solo se usan si de verdad
# no hay nada que mostrar para ese caso puntual.
RAZON_SECCION_VACIA = {
    '48768-6': "Este paciente no tiene EPS/entidad responsable registrada en su identificación.",
    '74208-0': "Este paciente no tiene ocupación registrada en su identificación.",
    '105583-9': "No aplica al alcance de Psicología: no se expiden incapacidades/certificados de incapacidad laboral (SIPE es un trámite médico-laboral).",
    '10160-0': "No aplica al alcance de Psicología: no se prescriben medicamentos. MedicationRequest es una orden de prescripción — distinto de MedicationStatement (lo que el paciente refiere que toma), que sí se usa en Antecedentes / RDA Paciente.",
    '61146-1': "Esta consulta no tiene un Formato de remisión diligenciado — es un anexo situacional (solo aplica cuando se remite al paciente a otro servicio), así que lo normal es que la mayoría de las consultas no tengan nada aquí.",
    '55107-7': "Esta consulta todavía no tiene ningún anexo diligenciado con PDF disponible para adjuntar como documento de soporte.",
}

# -----------------------------------------------------------------------
# Catálogos propios de esta sección (EPS, ocupaciones CIUO-08) — se cargan
# una sola vez al importar el módulo, igual que un diccionario de
# constantes: son datos de referencia estáticos, no hace falta releer el
# archivo en cada documento generado.
_CATALOGOS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'catalogos')


def _cargar_json_catalogo(nombre_archivo):
    ruta = os.path.join(_CATALOGOS_DIR, nombre_archivo)
    try:
        with open(ruta, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []


_EPS_POR_CODIGO = {e['codigo']: e for e in _cargar_json_catalogo('eps.json') if e.get('codigo')}
_OCUPACION_POR_TEXTO = {
    normalizar_texto(o['ocupacion']): o for o in _cargar_json_catalogo('ocupaciones_rips.json') if o.get('ocupacion')
}

ORGANIZATION_TYPE_SYSTEM = "http://terminology.hl7.org/CodeSystem/organization-type"
ORGANIZATION_TYPE_PAYER = ("pay", "Payer")
CIUO_SYSTEM = "urn:oid:2.16.840.1.113883.13.72"  # CIUO-08 A.C. (clasificación de ocupaciones DANE) — mismo OID que usa el resto de catálogos RIPS colombianos
OCUPACION_LOINC = ("11295-3", "Occupation")
EMPLEADOR_LOINC = ("58348-8", "Employer")

# anexo_key (de services/anexos_registro.py) -> (endpoint de descarga del
# PDF, nombre para mostrar). Solo los anexos con una única descarga en PDF
# — "pagos_facturacion" queda fuera porque tiene 2 descargas separadas
# (factura/comprobante), no un solo documento. Mantener sincronizado a
# mano con ANEXOS_DISPONIBLES si se agrega/renombra un anexo — es una
# lista pequeña y deliberadamente independiente para no crear un import
# cruzado entre services/ y psicologia/.
ANEXOS_DOCUMENTO_SOPORTE = {
    'certificado_proceso_terapeutico': ('psicologia.certificado_proceso_pdf_descarga', 'Certificado de proceso terapéutico'),
    'reporte_sesion_evolucion': ('psicologia.reporte_sesion_pdf_descarga', 'Reporte de sesión / evolución clínica'),
    'ampliacion_psicodinamica': ('psicologia.ampliacion_psicodinamica_pdf_descarga', 'Ampliación desde la teoría psicodinámica'),
    'informe_psicologico': ('psicologia.informe_psicologico_pdf_descarga', 'Informe psicológico'),
    'planeacion_sesion': ('psicologia.planeacion_sesion_pdf_descarga', 'Planeación de sesión'),
    'informe_pruebas_psicologicas': ('psicologia.informe_pruebas_psicologicas_pdf_descarga', 'Informe de aplicación de pruebas psicológicas'),
    'plan_tratamiento': ('psicologia.plan_tratamiento_pdf_descarga', 'Plan de tratamiento'),
    'formato_remision': ('psicologia.remision_pdf_descarga', 'Formato de remisión'),
    'plan_prevencion_recaida': ('psicologia.plan_prevencion_recaida_pdf_descarga', 'Formato plan de prevención de recaída'),
    'cierre_caso': ('psicologia.cierre_caso_pdf_descarga', 'Cierre de caso'),
    'desercion_terapia': ('psicologia.desercion_terapia_pdf_descarga', 'Deserción de terapia'),
}


def _organizacion_eps(datos_locales):
    """Organization de la EPS/entidad responsable, a partir del código
    elegido en la identificación del paciente (pacientes_locales_db) más
    catalogos/eps.json (nombre, NIT). Devuelve None si el paciente no
    tiene EPS registrada. No se usa un NamingSystem específico para el
    NIT (identifier sin "system", solo type.text "NIT") — el mismo
    criterio que el resto del archivo cuando no hay una fuente confiable
    para confirmar la URI exacta, en vez de inventarla."""
    codigo_eps = (datos_locales or {}).get('eps')
    if not codigo_eps:
        return None
    entrada = _EPS_POR_CODIGO.get(codigo_eps)
    nombre = entrada['nombre'] if entrada else codigo_eps
    identificadores = [{"type": {"text": "Código EPS"}, "value": codigo_eps}]
    if entrada and entrada.get('nit'):
        identificadores.append({"type": {"text": "NIT"}, "value": entrada['nit']})
    return {
        "resourceType": "Organization",
        "id": str(uuid.uuid4()),
        "active": True,
        "identifier": identificadores,
        "type": [{"coding": [{"system": ORGANIZATION_TYPE_SYSTEM, "code": ORGANIZATION_TYPE_PAYER[0], "display": ORGANIZATION_TYPE_PAYER[1]}]}],
        "name": nombre,
    }


def _observation_ocupacion(patient_id, datos_locales):
    """Observation de ocupación (+ empleador como component, si hay), a
    partir de pacientes_locales_db. Intenta resolver el texto libre de
    "ocupación" al código CIUO-08 (mismo patrón que resolver_municipio en
    patient_form_helper.py); si no hay coincidencia exacta, manda el
    texto libre solo. Devuelve None si el paciente no tiene ocupación
    registrada."""
    ocupacion_texto = (datos_locales or {}).get('ocupacion')
    if not ocupacion_texto:
        return None
    entrada = _OCUPACION_POR_TEXTO.get(normalizar_texto(ocupacion_texto))
    if entrada:
        value_concept = {
            "coding": [{"system": CIUO_SYSTEM, "code": entrada['codigo_ciuo'], "display": entrada['ocupacion']}],
            "text": ocupacion_texto,
        }
    else:
        value_concept = {"text": ocupacion_texto}

    observation = {
        "resourceType": "Observation",
        "id": str(uuid.uuid4()),
        "status": "final",
        "code": {"coding": [{"system": LOINC_SYSTEM, "code": OCUPACION_LOINC[0], "display": OCUPACION_LOINC[1]}]},
        "subject": {"reference": f"#{patient_id}"},
        "valueCodeableConcept": value_concept,
    }
    empresa = (datos_locales or {}).get('empresa_institucion')
    if empresa:
        observation["component"] = [{
            "code": {"coding": [{"system": LOINC_SYSTEM, "code": EMPLEADOR_LOINC[0], "display": EMPLEADOR_LOINC[1]}]},
            "valueString": empresa,
        }]
    return observation


def _service_request_remision(patient_id, encounter_id, practitioner_id, remision):
    """ServiceRequest de la remisión de ESTA consulta, si el Formato de
    remisión (anexo situacional, remision_db.py) se diligenció aquí.
    Devuelve None si no aplica — lo normal en la mayoría de las
    consultas, no un vacío por falta de implementación."""
    if not remision:
        return None
    service_request = {
        "resourceType": "ServiceRequest",
        "id": str(uuid.uuid4()),
        "status": "active",
        "intent": "order",
        "category": [{"text": "Remisión / interconsulta"}],
        "code": {"text": remision.get('especialidad_remitida') or "Remisión"},
        "subject": {"reference": f"#{patient_id}"},
        "encounter": {"reference": f"#{encounter_id}"},
        "authoredOn": remision['firmado_en'].isoformat() if hasattr(remision.get('firmado_en'), 'isoformat') else str(remision.get('firmado_en')),
    }
    if remision.get('motivo_remision'):
        service_request["reasonCode"] = [{"text": remision['motivo_remision']}]
    if practitioner_id:
        service_request["requester"] = {"reference": f"#{practitioner_id}"}
    elif remision.get('firmado_por_nombre'):
        service_request["requester"] = {"display": remision['firmado_por_nombre']}
    return service_request


def _document_references_anexos(patient_id, consulta_id, encounter_id):
    """Un DocumentReference por cada anexo de ESTA consulta que ya tenga
    su PDF disponible — apunta a la misma URL de descarga que ya existe
    en la aplicación (attachment.url), no duplica el PDF dentro de FHIR.
    Requiere contexto de aplicación Flask activo (url_for), igual que
    cualquier ruta normal — se llama siempre desde dentro de una request."""
    from services import consultas_db

    anexos_completados = consultas_db.obtener_anexos_consulta(consulta_id)
    resultado = []
    for anexo_key, estado in anexos_completados.items():
        if estado != 'completado' or anexo_key not in ANEXOS_DOCUMENTO_SOPORTE:
            continue
        endpoint, nombre = ANEXOS_DOCUMENTO_SOPORTE[anexo_key]
        try:
            url_pdf = url_for(endpoint, patient_id=patient_id, consulta_id=consulta_id, _external=True)
        except Exception:
            continue
        resultado.append({
            "resourceType": "DocumentReference",
            "id": str(uuid.uuid4()),
            "status": "current",
            "type": {"text": nombre},
            "subject": {"reference": f"#{patient_id}"},
            "context": {"encounter": [{"reference": f"#{encounter_id}"}]},
            "content": [{"attachment": {"contentType": "application/pdf", "url": url_pdf, "title": nombre}}],
        })
    return resultado


def _seccion_consulta(codigo_loinc, display_loinc, titulo, recursos):
    entrada = {
        "title": titulo,
        "code": {"coding": [{"system": LOINC_SYSTEM, "code": codigo_loinc, "display": display_loinc}]},
    }
    if recursos:
        entrada["entry"] = [{"reference": f"#{r['id']}"} for r in recursos]
    else:
        entrada["emptyReason"] = {"coding": [{"system": EMPTY_REASON_SYSTEM, "code": "nilknown"}]}
        razon = RAZON_SECCION_VACIA.get(codigo_loinc)
        if razon:
            entrada["text"] = {
                "status": "generated",
                "div": f'<div xmlns="http://www.w3.org/1999/xhtml">{razon}</div>',
            }
    return entrada


def hay_datos_para_documento_consulta(consulta_id):
    """True si esta consulta tiene lo mínimo indispensable para el
    documento: el código CUPS del Reporte de sesión (Anexo 6) —
    Encounter.serviceType es 1..1 obligatorio en el perfil, sin CUPS no
    hay Encounter válido que construir."""
    from services import reporte_sesion_db
    reporte = reporte_sesion_db.obtener_por_consulta(consulta_id)
    return bool(reporte and reporte.get('codigo_cups'))


def _diagnostico_principal(patient_id):
    """El/los Condition de Impresión Diagnóstica (categoría FHIR estándar
    "encounter-diagnosis") — lo opuesto exacto del filtro de
    _condiciones_antecedentes_personales(), que busca la categoría propia
    SubseccionAntecedente y descarta justamente estos."""
    resultado = []
    for c in _buscar('Condition', 'subject', patient_id):
        es_diagnostico_encuentro = any(
            coding.get('code') == 'encounter-diagnosis'
            for cat in c.get('category', []) for coding in cat.get('coding', [])
        )
        if es_diagnostico_encuentro:
            resultado.append(c)
    return resultado


def construir_documento_rda_consulta_externa(patient_id, patient_resource, consulta_id,
                                              practitioner_id=None, autor_nombre=None):
    """Arma (encounter_dict, composition_dict, bundle_dict) del documento
    "RDA Consulta Externa" para UNA consulta puntual. Llamar solo si
    hay_datos_para_documento_consulta(consulta_id) es True — si no,
    levanta ValueError con un mensaje para mostrar al usuario."""
    from services import reporte_sesion_db, consultas_db, pacientes_locales_db, remision_db

    consulta = consultas_db.obtener_consulta(consulta_id)
    reporte = reporte_sesion_db.obtener_por_consulta(consulta_id)
    if not consulta or not reporte or not reporte.get('codigo_cups'):
        raise ValueError(
            'Esta consulta no tiene el Reporte de sesión (con código CUPS) diligenciado '
            'todavía — es obligatorio para poder generar el documento RDA Consulta Externa.'
        )

    diagnosticos = _diagnostico_principal(patient_id)
    alergias = _BUSCADORES['AllergyIntolerance'](patient_id)
    riesgos = _buscar('RiskAssessment', 'subject', patient_id)
    datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
    organizacion_eps = _organizacion_eps(datos_locales)
    observation_ocupacion = _observation_ocupacion(patient_id, datos_locales)
    remision = remision_db.obtener_por_consulta(consulta_id)

    ahora = datetime.now()
    fecha_consulta = consulta['fecha_consulta']
    fecha_iso = fecha_consulta.isoformat() if hasattr(fecha_consulta, 'isoformat') else str(fecha_consulta)
    encounter_id = str(uuid.uuid4())

    # Estos 2 dependen del encounter_id (encounter=#id de referencia) —
    # por eso se arman aquí y no junto a organizacion_eps/observation_ocupacion.
    service_request_remision = _service_request_remision(patient_id, encounter_id, practitioner_id, remision)
    documentos_soporte = _document_references_anexos(patient_id, consulta_id, encounter_id)

    practitioner_resource = None
    if practitioner_id:
        try:
            practitioner_resource = PractitionerService().get_practitioner(practitioner_id)
        except Exception:
            practitioner_resource = None

    encounter = {
        "resourceType": "Encounter",
        "id": encounter_id,
        "meta": {"profile": [ENCOUNTER_AMBULATORY_PROFILE]},
        "status": "finished",
        "class": {"system": ENCOUNTER_CLASS_SYSTEM, "code": "AMB", "display": "ambulatory"},
        "type": [
            {"coding": [{"system": MODALIDAD_SYSTEM, "code": MODALIDAD_INTRAMURAL[0], "display": MODALIDAD_INTRAMURAL[1]}]},
            {"coding": [{"system": GRUPO_SERVICIOS_SYSTEM, "code": GRUPO_SERVICIOS_CONSULTA_EXTERNA[0], "display": GRUPO_SERVICIOS_CONSULTA_EXTERNA[1]}]},
            {"coding": [{"system": ENTORNO_ATENCION_SYSTEM, "code": ENTORNO_INSTITUCIONAL[0], "display": ENTORNO_INSTITUCIONAL[1]}]},
        ],
        "serviceType": {"coding": [{"system": CUPS_SYSTEM, "code": reporte['codigo_cups']}]},
        "subject": {"reference": f"#{patient_id}"},
        "period": {"start": fecha_iso, "end": fecha_iso},
    }
    if practitioner_resource:
        encounter["participant"] = [{
            "type": [{"coding": [{"system": PARTICIPANT_TYPE_SYSTEM, "code": "ATND", "display": "attender"}]}],
            "individual": {"reference": f"#{practitioner_id}"},
        }]
    if diagnosticos:
        encounter["diagnosis"] = [{
            "extension": [{
                "url": DIAGNOSIS_TYPE_EXT,
                "valueCoding": {"system": DIAGNOSIS_TYPE_SYSTEM, "code": DIAGNOSIS_TYPE_DEFAULT[0], "display": DIAGNOSIS_TYPE_DEFAULT[1]},
            }],
            "condition": {"reference": f"#{diagnosticos[0]['id']}"},
            "use": {"coding": [{"system": DIAGNOSIS_ROLE_SYSTEM, "code": DIAGNOSIS_ROLE_PRIMARIO[0], "display": DIAGNOSIS_ROLE_PRIMARIO[1]}]},
            "rank": 1,
        }]

    if practitioner_id:
        autor = [{"reference": f"#{practitioner_id}"}]
    else:
        autor = [{"display": autor_nombre or "Desconocido"}]

    secciones_datos = {
        '11450-4': diagnosticos,
        '48765-2': alergias,
        '75492-9': riesgos,
        '48768-6': [organizacion_eps] if organizacion_eps else [],
        '74208-0': [observation_ocupacion] if observation_ocupacion else [],
        '61146-1': [service_request_remision] if service_request_remision else [],
        '55107-7': documentos_soporte,
    }
    composition = {
        "resourceType": "Composition",
        "id": str(uuid.uuid4()),
        "meta": {"profile": [COMPOSITION_CONSULTA_PROFILE]},
        "identifier": {"system": COMPOSITION_IDENTIFIER_SYSTEM, "value": str(uuid.uuid4())},
        "status": "final",
        "type": {
            "coding": [{"system": LOINC_SYSTEM, "code": COMPOSITION_CONSULTA_TYPE_CODE, "display": COMPOSITION_CONSULTA_TYPE_DISPLAY}],
        },
        "subject": {"reference": f"#{patient_id}"},
        "encounter": {"reference": f"#{encounter_id}"},
        "date": ahora.isoformat(),
        "author": autor,
        "title": COMPOSITION_CONSULTA_TITLE,
        "confidentiality": "N",
        # A diferencia de RDA Paciente, aquí "event" es un objeto único
        # (sin "code") — confirmado contra el ejemplo real, no es un
        # descuido de simetría con el otro documento.
        "event": {"period": {"start": fecha_iso, "end": fecha_iso}},
        "section": [
            _seccion_consulta(codigo, display, titulo, secciones_datos.get(codigo, []))
            for codigo, display, titulo in SECCIONES_RDA_CONSULTA
        ],
    }

    recursos_incluidos = [composition, encounter, patient_resource]
    if practitioner_resource:
        recursos_incluidos.append(practitioner_resource)
    recursos_incluidos.extend(diagnosticos)
    recursos_incluidos.extend(alergias)
    recursos_incluidos.extend(riesgos)
    if organizacion_eps:
        recursos_incluidos.append(organizacion_eps)
    if observation_ocupacion:
        recursos_incluidos.append(observation_ocupacion)
    if service_request_remision:
        recursos_incluidos.append(service_request_remision)
    recursos_incluidos.extend(documentos_soporte)

    bundle = {
        "resourceType": "Bundle",
        "id": str(uuid.uuid4()),
        "type": "document",
        "timestamp": ahora.isoformat(),
        "entry": [{"fullUrl": f"urn:uuid:{r['id']}", "resource": r} for r in recursos_incluidos],
    }
    return encounter, composition, bundle


def guardar_documento_consulta_en_fhir(encounter, composition, bundle):
    """Persiste el Encounter y la Composition en el servidor FHIR (los
    demás recursos del Bundle — Patient, Practitioner, Condition,
    AllergyIntolerance, RiskAssessment — ya existían de antes). Mismo
    ajuste de ids que guardar_composition_en_fhir(): Blaze asigna su
    propio id en el POST y descarta el que se propone, así que se
    corrigen los ids "provisionales" del Encounter y de la Composition
    (y la referencia Composition.encounter) por los reales, tanto en los
    dicts como en sus entradas dentro del bundle."""
    resp_enc = requests.post(
        f"{FHIR_BASE_URL}/Encounter", headers={"Content-Type": "application/fhir+json"},
        json=encounter, timeout=15,
    )
    if resp_enc.status_code not in (200, 201):
        raise Exception(f"Encounter: {resp_enc.status_code} - {resp_enc.text[:300]}")
    encounter_id_real = resp_enc.json().get('id') or encounter['id']
    encounter['id'] = encounter_id_real
    composition['encounter']['reference'] = f"#{encounter_id_real}"

    resp_comp = requests.post(
        f"{FHIR_BASE_URL}/Composition", headers={"Content-Type": "application/fhir+json"},
        json=composition, timeout=15,
    )
    if resp_comp.status_code not in (200, 201):
        raise Exception(f"Composition: {resp_comp.status_code} - {resp_comp.text[:300]}")
    composition_id_real = resp_comp.json().get('id') or composition['id']
    composition['id'] = composition_id_real

    for entrada in bundle['entry']:
        rt = entrada['resource'].get('resourceType')
        if rt == 'Encounter':
            entrada['resource']['id'] = encounter_id_real
            entrada['fullUrl'] = f"urn:uuid:{encounter_id_real}"
        elif rt == 'Composition':
            entrada['resource']['id'] = composition_id_real
            entrada['resource']['encounter']['reference'] = f"#{encounter_id_real}"
            entrada['fullUrl'] = f"urn:uuid:{composition_id_real}"

    return encounter_id_real, composition_id_real


# =============================================================================
# VISTA PREVIA LEGIBLE (guía visual de cómo queda el JSON, ANTES de generar)
# -----------------------------------------------------------------------------
# Compartida por los 2 documentos: arma la MISMA Composition/Bundle que se
# generaría de verdad (con construir_documento_rda_paciente /
# construir_documento_rda_consulta_externa — nada de esto hace I/O propio
# ni persiste nada en el servidor FHIR), y la traduce a texto legible para
# que quien va a generar el documento vea, sección por sección, exactamente
# qué recurso quedaría incluido — en vez de tener que abrir el .json crudo
# después de descargarlo para saber si el documento salió como esperaba.
# Es deliberadamente de solo lectura: la vista previa y la generación real
# comparten el mismo builder, así que lo que se ve aquí es exactamente lo
# que se firma/descarga al darle "Generar".
# =============================================================================

def _texto_codeable_concept(concept):
    """El patrón más común en FHIR para "dame el texto humano de esto":
    concept.text si existe, si no el primer coding con display."""
    if not concept:
        return None
    if concept.get('text'):
        return concept['text']
    for coding in concept.get('coding', []):
        if coding.get('display'):
            return coding['display']
    return None


def resumen_legible_recurso(resource):
    """Traduce un recurso FHIR de los que usan estos 2 documentos a
    {titulo, detalle} en español, para la vista previa. Cubre los 9 tipos
    de recurso que puede tener una sección (RDA Paciente + RDA Consulta
    Externa): MedicationStatement, AllergyIntolerance, Condition,
    FamilyMemberHistory, RiskAssessment, Organization, Observation,
    ServiceRequest, DocumentReference."""
    rt = resource.get('resourceType')

    if rt == 'MedicationStatement':
        titulo = _texto_codeable_concept(resource.get('medicationCodeableConcept')) or 'Medicamento'
        dosage = resource.get('dosage') or []
        detalle = dosage[0].get('text') if dosage else None
        return {"titulo": titulo, "detalle": detalle}

    if rt == 'AllergyIntolerance':
        codings = (resource.get('code') or {}).get('coding') or []
        tipo = codings[0].get('display') if codings else None
        alergeno = (resource.get('code') or {}).get('text') or 'Alérgeno'
        return {"titulo": alergeno, "detalle": tipo}

    if rt == 'Condition':
        titulo = _texto_codeable_concept(resource.get('code')) or 'Sin código (texto libre no diligenciado)'
        etiquetas = [
            coding.get('display') for cat in resource.get('category', []) for coding in cat.get('coding', [])
            if coding.get('display') and coding.get('display') != 'Encounter Diagnosis'
        ]
        return {"titulo": titulo, "detalle": ' · '.join(etiquetas) or None}

    if rt == 'FamilyMemberHistory':
        parentesco = _texto_codeable_concept(resource.get('relationship')) or 'Familiar'
        condiciones = [_texto_codeable_concept(c.get('code')) for c in resource.get('condition', [])]
        condiciones = [c for c in condiciones if c]
        return {"titulo": parentesco, "detalle": ', '.join(condiciones) or 'Sin condiciones con código'}

    if rt == 'RiskAssessment':
        items = []
        for p in resource.get('prediction', []):
            texto = _texto_codeable_concept(p.get('outcome'))
            if texto:
                items.append(texto)
        nota = resource.get('note') or []
        detalle = nota[0].get('text') if nota else None
        return {"titulo": ', '.join(items) or 'Riesgo evaluado', "detalle": detalle}

    if rt == 'Organization':
        return {"titulo": resource.get('name') or 'Entidad', "detalle": None}

    if rt == 'Observation':
        valor = None
        if 'valueCodeableConcept' in resource:
            valor = _texto_codeable_concept(resource['valueCodeableConcept'])
        elif 'valueString' in resource:
            valor = resource['valueString']
        campo = _texto_codeable_concept(resource.get('code')) or 'Dato'
        titulo = f"{campo}: {valor}" if valor else campo
        componentes = resource.get('component') or []
        detalle = ' · '.join(
            f"{_texto_codeable_concept(c.get('code'))}: {c.get('valueString', '')}" for c in componentes
        ) or None
        return {"titulo": titulo, "detalle": detalle}

    if rt == 'ServiceRequest':
        titulo = _texto_codeable_concept(resource.get('code')) or 'Remisión'
        razones = resource.get('reasonCode') or []
        detalle = razones[0].get('text') if razones else None
        return {"titulo": titulo, "detalle": detalle}

    if rt == 'DocumentReference':
        titulo = (resource.get('type') or {}).get('text') or 'Documento'
        contenido = (resource.get('content') or [{}])[0].get('attachment', {})
        return {"titulo": titulo, "detalle": None, "url": contenido.get('url')}

    return {"titulo": resource.get('id', rt), "detalle": None}


def vista_previa_secciones(composition, bundle):
    """A partir de la Composition + Bundle YA ARMADOS (sin persistir — ver
    aviso arriba), devuelve una lista de secciones lista para la plantilla:
    [{titulo, codigo_loinc, datos: [{titulo, detalle, url}] | None,
    motivo: str | None}, ...] — mismo orden en que aparecen en el documento
    real.

    OJO: la clave se llama "datos", NO "items" — un dict en Jinja2 con una
    clave literal "items" se rompe (seccion.items en la plantilla resuelve
    al MÉTODO dict.items() de Python, no al valor guardado bajo esa clave;
    "keys"/"values"/"update" tienen el mismo problema). Ya pasó una vez
    (TypeError: object of type 'builtin_function_or_method' has no len())
    — dejar esta nota para no repetirlo."""
    recursos_por_id = {e['resource']['id']: e['resource'] for e in bundle['entry']}
    secciones = []
    for s in composition['section']:
        seccion = {
            "titulo": s['title'],
            "codigo_loinc": s['code']['coding'][0]['code'],
        }
        if 'entry' in s:
            seccion['datos'] = [
                resumen_legible_recurso(recursos_por_id[e['reference'].lstrip('#')])
                for e in s['entry'] if e['reference'].lstrip('#') in recursos_por_id
            ]
            seccion['motivo'] = None
        else:
            seccion['datos'] = None
            if 'text' in s:
                # texto plano sacado del div (RAZON_SECCION_VACIA ya viene sin HTML propio)
                div = s['text']['div']
                seccion['motivo'] = div.split('>', 1)[1].rsplit('<', 1)[0] if '>' in div else div
            else:
                seccion['motivo'] = 'Sin información disponible para esta sección.'
        secciones.append(seccion)
    return secciones


def vista_previa_encabezado(composition, bundle):
    """Resumen breve del encabezado de la Composition (tipo LOINC, título,
    autor, fecha) para mostrar arriba de la vista previa de secciones.
    El autor puede venir como texto (sin Practitioner vinculado) o como
    referencia "#id" a un Practitioner incluido en el bundle — en ese
    segundo caso hay que resolver su nombre ahí."""
    autor = (composition.get('author') or [{}])[0]
    if 'display' in autor:
        autor_texto = autor['display']
    elif 'reference' in autor:
        practitioner = next(
            (e['resource'] for e in bundle['entry']
             if e['resource'].get('resourceType') == 'Practitioner'
             and e['resource']['id'] == autor['reference'].lstrip('#')),
            None,
        )
        nombres = (practitioner or {}).get('name') or [{}]
        autor_texto = nombres[0].get('text') or ' '.join(
            [nombres[0].get('given', [''])[0] if nombres[0].get('given') else '', nombres[0].get('family', '')]
        ).strip() or 'Profesional que genera el documento'
    else:
        autor_texto = 'Profesional que genera el documento'

    return {
        "titulo": composition.get('title'),
        "loinc_codigo": composition['type']['coding'][0]['code'],
        "loinc_display": composition['type']['coding'][0].get('display'),
        "autor": autor_texto,
        "fecha": composition.get('date', '')[:10],
    }


# -----------------------------------------------------------------------
# Vista previa de la IDENTIFICACIÓN del paciente (recurso Patient, perfil
# PatientRDA) — el documento RDA Paciente no son solo las 4 secciones de
# antecedentes: Composition.subject es este mismo Patient, así que también
# viaja completo en el Bundle. Reutiliza los catálogos ya cargados en el
# bloque de RDA Consulta Externa (_cargar_json_catalogo) para traducir
# discapacidad/grupo étnico/país de código a nombre.
TIPOS_DOCUMENTO_DISPLAY = {
    'CC': 'Cédula de ciudadanía', 'TI': 'Tarjeta de identidad', 'CE': 'Cédula de extranjería',
    'PA': 'Pasaporte', 'RC': 'Registro civil', 'MS': 'Menor sin identificación',
    'AS': 'Adulto sin identificación', 'PPT': 'Permiso de Protección Temporal',
}
SEXO_ADMINISTRATIVO_DISPLAY = {'male': 'Masculino', 'female': 'Femenino', 'other': 'Otro', 'unknown': 'Sin dato'}
SEXO_BIOLOGICO_DISPLAY = {'01': 'Hombre', '02': 'Mujer', '03': 'Indeterminado o Intersexual'}
IDENTIDAD_GENERO_DISPLAY = {'01': 'Masculino', '02': 'Femenino', '03': 'No binario', '04': 'Otro'}

_DISCAPACIDAD_POR_CODIGO = {d['codigo']: d['discapacidad'] for d in _cargar_json_catalogo('discapacidad.json')}
_GRUPO_ETNICO_POR_CODIGO = {g['codigo']: g['grupo_etnico'] for g in _cargar_json_catalogo('grupo_etnico.json')}
_PAISES_POR_CODIGO = {p['codigo_iso']: p['pais'] for p in _cargar_json_catalogo('paises.json') if p.get('codigo_iso')}


def resumen_identificacion_patient(patient_resource):
    """Traduce el recurso Patient (perfil PatientRDA, ver
    services/fhir_rda_builder.py) a una lista de {label, valor} para la
    vista previa de RDA Paciente — son los datos de identificación que
    también viajan en el documento (Composition.subject apunta a este
    mismo Patient), no solo las 4 secciones de antecedentes. Se omite
    cualquier campo sin valor en vez de mostrarlo vacío."""
    p = patient_resource or {}
    campos = []

    identifier = (p.get('identifier') or [{}])[0]
    codings_tipo = identifier.get('type', {}).get('coding', [])
    # La primera slice es siempre el código internacional fijo "PN" — el
    # tipo de documento colombiano real es la otra.
    tipo_doc_codigo = next((c['code'] for c in codings_tipo if c.get('code') != 'PN'), None)
    if identifier.get('value'):
        tipo_doc_texto = TIPOS_DOCUMENTO_DISPLAY.get(tipo_doc_codigo, tipo_doc_codigo or '')
        campos.append({"label": "Documento", "valor": f"{tipo_doc_texto} {identifier['value']}".strip()})

    name = (p.get('name') or [{}])[0]
    # name.family solo trae el apellido PATERNO (así lo exige el perfil) — el
    # materno vive aparte, en la extensión anidada _family.extension
    # (ExtensionMothersFamilyName). Para mostrar el nombre completo real, hay
    # que sumar los 2 apellidos, no solo el que queda en el campo base.
    apellido_materno = None
    for ext in (name.get('_family') or {}).get('extension', []):
        if ext.get('url', '').endswith('ExtensionMothersFamilyName'):
            apellido_materno = ext.get('valueString')
    apellidos = ' '.join(v for v in [name.get('family', ''), apellido_materno] if v)
    nombre_completo = ' '.join([*name.get('given', []), apellidos]).strip()
    if nombre_completo:
        campos.append({"label": "Nombre completo", "valor": nombre_completo.title()})

    if p.get('birthDate'):
        campos.append({"label": "Fecha de nacimiento", "valor": p['birthDate']})

    sexo_admin = SEXO_ADMINISTRATIVO_DISPLAY.get(p.get('gender'), p.get('gender'))
    sexo_bio_codigo = None
    for ext in (p.get('_gender') or {}).get('extension', []):
        sexo_bio_codigo = ext.get('valueCoding', {}).get('code')
    sexo_bio = SEXO_BIOLOGICO_DISPLAY.get(sexo_bio_codigo, sexo_bio_codigo)
    if sexo_admin or sexo_bio:
        valor = sexo_admin or ''
        if sexo_bio:
            valor += f" (sexo biológico: {sexo_bio})"
        campos.append({"label": "Sexo", "valor": valor.strip()})

    address = (p.get('address') or [{}])[0]
    direccion = (address.get('line') or [''])[0]
    ciudad = address.get('city', '')
    if direccion or ciudad:
        campos.append({"label": "Dirección", "valor": ', '.join(v for v in [direccion, ciudad] if v)})

    nacionalidad = lugar_nacimiento = etnia = identidad_genero = None
    discapacidades = []
    for ext in p.get('extension', []):
        url = ext.get('url', '')
        if url.endswith('ExtensionPatientNationality'):
            nacionalidad = ext.get('valueCoding', {}).get('code')
        elif url.endswith('ExtensionBirthPlace'):
            lugar_nacimiento = ext.get('valueAddress', {}).get('country')
        elif url.endswith('ExtensionPatientEthnicity'):
            etnia = ext.get('valueCoding', {}).get('code')
        elif url.endswith('ExtensionPatientGenderIdentity'):
            identidad_genero = ext.get('valueCoding', {}).get('code')
        elif url.endswith('ExtensionPatientDisability'):
            codigo = ext.get('valueCoding', {}).get('code')
            if codigo:
                discapacidades.append(codigo)

    if nacionalidad:
        campos.append({"label": "Nacionalidad", "valor": _PAISES_POR_CODIGO.get(nacionalidad, nacionalidad)})
    if lugar_nacimiento:
        campos.append({"label": "Lugar de nacimiento", "valor": _PAISES_POR_CODIGO.get(lugar_nacimiento, lugar_nacimiento)})
    if etnia:
        campos.append({"label": "Grupo étnico", "valor": _GRUPO_ETNICO_POR_CODIGO.get(etnia, etnia)})
    if identidad_genero:
        campos.append({"label": "Identidad de género", "valor": IDENTIDAD_GENERO_DISPLAY.get(identidad_genero, identidad_genero)})
    if discapacidades:
        campos.append({
            "label": "Discapacidad",
            "valor": ', '.join(_DISCAPACIDAD_POR_CODIGO.get(d, d) for d in discapacidades),
        })

    return campos
