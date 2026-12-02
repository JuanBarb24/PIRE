# =============================================================================
# GENERACIÓN DEL EXCEL RIPS (Resolución 948 de 2026, "Documento Técnico 1 —
# Especificaciones técnicas de los campos de datos y las reglas de
# validación del RIPS como soporte de la FEV en salud")
# -----------------------------------------------------------------------------
# Arma, POR CONSULTA, un archivo .xlsx con la estructura oficial del RIPS —
# no se persiste nada en FHIR ni en PostgreSQL, es puramente un documento
# que se genera a pedido y se descarga (mismo espíritu que los documentos
# RDA, pero este es un archivo Excel para el trámite de facturación/RIPS,
# no un recurso FHIR).
#
# *** AVISO DE ALCANCE — leer antes de usar esto para un envío real ***
# Se investigó el Documento Técnico 1 oficial (Anexo Técnico RIPS,
# Resolución 948 de 2026, PDF de 131 páginas de minsalud.gov.co) y se
# mapeó campo por campo la estructura completa de "usuarios",
# "procedimientos" y "consultas" — pero el propio documento NO publica los
# catálogos de valores (códigos válidos) de los campos codificados: cada
# uno remite a "tabla de referencia ... en web.sispro.gov.co", un portal
# interactivo del Ministerio que no se pudo consultar desde aquí (no hay
# mirror ni PDF descargable de esas tablas, se intentó). Por eso, los
# campos codificados que dependen de esas tablas quedan en blanco en el
# Excel generado — para que quien lo diligencia los complete a mano — en
# vez de inventar un código.
#
# Quedó CONFIRMADO (vía búsqueda web, tabla "ModalidadAtencion" completa
# con sus 9 valores) que modalidadGrupoServicioTecSal = "01" es
# "Intramural" — coincide exactamente con lo que ya se usa en RDA
# (fhir_rda_documento_builder.py, MODALIDAD_INTRAMURAL) para el mismo tipo
# de atención (consultorio, presencial) — así que ese campo SÍ se rellena
# con "01".
#
# 2026-09-17 — el usuario consiguió material adicional oficial: las
# "Ejemplificaciones Estructura Resolución 948 de 2026" (payloads JSON
# reales de MinSalud, uno de ellos literalmente de "RIPS Consulta") y un
# paquete de tablas de referencia en formato genericode (.gc) usadas por
# UBL/DIAN para el sector salud. Con eso se pudieron confirmar y rellenar
# 5 campos más que antes quedaban en blanco:
#   - codSexo: confirmado formato de letra ("M"/"F", NO el código numérico
#     01/02/03 que usa RDA) — se mapea desde el sexo biológico del Patient.
#   - codPaisResidencia / codPaisOrigen: confirmado "170" = Colombia (igual
#     en 2 ejemplos oficiales independientes) — se rellena solo cuando la
#     nacionalidad del paciente es "CO"; para cualquier otro país se deja
#     en blanco (no se tiene la tabla completa de códigos de país).
#   - tipoUsuario: la tabla "TipoUsuario" (archivo salud_tipo_usuario.gc,
#     agencia DIAN) SÍ es la tabla oficial de este campo — se mapea a
#     partir de régimen + tipo de afiliado ya capturados en la
#     identificación del paciente (pacientes_locales_db). Sin datos de
#     régimen/afiliado, o si la combinación no tiene un mapeo claro
#     (ej. "particular"/"sin régimen", que PIRE no distingue hoy), queda
#     en blanco — ver TIPO_USUARIO_RIPS.
#   - incapacidad: los 2 ejemplos reales de "Ejemplificaciones" usan el
#     texto plano "NO" (no un código numérico), pero esto contradice el
#     ejemplo embebido en el PDF del Documento Técnico 1 (que mostraba
#     "02") — 2 fuentes oficiales en desacuerdo entre sí. A pedido
#     explícito del usuario (2026-09-17, tercera ronda: "Los que no son
#     seguros prefiero que los dejemos en blanco por ahora"), se dejó de
#     rellenar automáticamente — ver INCAPACIDAD_DEFECTO más abajo, ya no
#     se usa en la fila pero se deja documentada por si se resuelve la
#     discrepancia más adelante.
#   - vrServicio / valorPagoModerador: los 2 ejemplos reales de
#     "Ejemplificaciones" usan 0 (no null) cuando no hay cobro — coincide
#     con lo que dice el propio Documento Técnico 1 ("informar cero (0)"
#     cuando no aplica pago). Se cambia de None a 0 en ambas hojas — no es
#     inventar una tarifa, es seguir la convención oficial de "no aplica".
#
# 2026-09-17 (segunda ronda) — se encontró el portal PÚBLICO real de
# SISPRO (sin login): web.sispro.gov.co/WebPublico/Consultas/
# ConsultarDetalleReferenciaBasica.aspx?Code=<nombre_tabla> — con el
# nombre exacto de tabla que ya cita el Documento Técnico 1 para cada
# campo, se pudieron consultar 5 tablas más (limitación real: el sitio
# pagina con postback de ASP.NET, así que de tablas grandes solo se pudo
# leer la primera página, ~10 filas):
#   - conceptoRecaudo (tabla completa, 5 valores): "05 NO APLICA" — explica
#     por qué los 2 ejemplos reales sin facturación usaban justo ese
#     código. Se rellena "05" (PIRE no tiene sistema de tarifas).
#   - grupoServicios (se vieron 5 valores, alcanza para esto): "01 Consulta
#     externa" — coincide exactamente con el tipo de atención de
#     Psicología. Se rellena "01".
#   - viaIngresoServicioSalud, tabla "ViaIngresoUsuario" (CONFIRMADA
#     COMPLETA, 10 valores, sin más páginas): "01 DEMANDA ESPONTANEA" — el
#     paciente llega por cita propia, no referido de otro servicio. Se
#     rellena "01" (solo aplica a la hoja "procedimientos").
#   - tipoDiagnosticoPrincipal, tabla "RIPSTipoDiagnosticoPrincipalVersion2"
#     (CONFIRMADA COMPLETA, solo 3 valores): "01 Impresión diagnóstica" —
#     coincide literalmente con el nombre de la sección de PIRE
#     ("Impresión Diagnóstica"). Se rellena "01" (solo en "consultas").
#   - finalidadTecnologiaSalud, tabla "RIPSFinalidadConsultaVersion2": solo
#     se vieron 10 de 34 valores (códigos 11-20, no se pudo paginar más).
#     "16 TRATAMIENTO" era la opción elegida por sentido común entre lo
#     visto, pero nunca fue un descarte real de los otros 24 códigos
#     desconocidos — era la confirmación MENOS sólida de las 5 de esta
#     ronda. A pedido explícito del usuario (2026-09-17, tercera ronda),
#     se dejó de rellenar automáticamente — ver FINALIDAD_TRATAMIENTO más
#     abajo, ya no se usa en las filas pero se deja documentada.
#
# También se intentó (sin éxito) "causaMotivoAtencion" — se alcanzaron a
# ver los códigos 21-30 de "RIPSCausaExternaVersion2" y los 10 son de
# causas externas (accidentes, agresión, violencia) — ninguno aplica a una
# consulta de psicología de rutina; el código correcto probablemente está
# más adelante en la tabla (sin paginar) o es "38" (visto en un ejemplo
# real para otro caso clínico, sin poder confirmar su descripción). Sigue
# en blanco. También se probó adivinar el nombre de tabla para
# "codZonaTerritorialResidencia" e "incapacidad" sin éxito (la URL
# devolvió "No Results" — el nombre real de esas 2 tablas sigue sin
# conocerse). Un hallazgo aparte, sin usar: existe una tabla genérica
# llamada "Sexo" en el mismo portal con códigos H/M/I (distintos de "M"/
# "F") — no se adoptó porque contradice los 2 ejemplos reales oficiales
# que sí usan "M"/"F" para el campo codSexo específico del RIPS, y esos
# ejemplos son una fuente más fuerte que un nombre de tabla adivinado.
#
# 2026-09-17 (tercera decisión) — a pedido explícito del usuario
# ("Los que no son seguros prefiero que los dejemos en blanco por ahora"),
# se retiran del auto-llenado los 2 campos de confianza MEDIA de la ronda
# anterior (el único nivel intermedio que existía; todo lo demás ya
# rellenado es de confianza ALTA — tabla oficial completa y coincide con
# el caso real de Psicología, o dato institucional/convención documentada):
#   - incapacidad: ya no se rellena "NO" — ver discrepancia arriba.
#   - finalidadTecnologiaSalud: ya no se rellena "16" — tabla vista solo
#     al 29% (10 de 34 valores).
#
# Sigue en blanco (genuinamente sin confirmar, sin cambios esta ronda):
#   causaMotivoAtencion, codZonaTerritorialResidencia. numFEVPagoModerador
# /numFactura también quedan en blanco — PIRE no tiene un sistema de
# tarifas/facturación estructurado todavía (el anexo "Pagos y facturación"
# solo guarda PDFs escaneados).
#
# *** DOS FORMATOS, LA MISMA CONSULTA — decisión pendiente de Psicología ***
# El Excel que Psicología ya tenía como plantilla solo trae la hoja
# "procedimientos". Pero el propio documento oficial usa como ejemplo el
# CUPS "890201" bajo el objeto "consultas", no "procedimientos" — son 2
# estructuras de campos distintas (ver CAMPOS_CONSULTAS vs
# CAMPOS_PROCEDIMIENTOS). CORREGIDO (2026-10-12): "890201" es "Consulta
# de primera vez por MEDICINA GENERAL", no de psicología — una
# identificación errónea de una sesión anterior. El código CUPS real que
# corresponde a psicología en el catálogo oficial es "890208" ("Consulta
# de primera vez por psicología"); el catálogo completo (catalogos/
# cups.json) además trae otros 14 códigos específicos de psicología
# (interconsulta, psicoterapia individual/pareja/familiar/grupal,
# determinación del estado mental, etc. — ver 09 Cumplimiento con la
# Guía RDA / vault para el detalle). Esto no cambia el comportamiento de
# esta sección: el CUPS que usa cada consulta real siempre es el que
# diligencia el profesional en el Reporte de sesión, nunca este 890201
# de ejemplo — solo se corrige para que el comentario no induzca a
# usar el código equivocado si alguien lo toma como referencia. No se
# pudo confirmar aquí cuál de los 2 formatos ("consultas" o
# "procedimientos") usa Psicología en la práctica real, así que se
# generan AMBOS y se deja elegir cuál descargar — ver services/
# anexos_registro.py-style comentario en la ruta rips_excel_generar de
# psicologia/routes.py.
# =============================================================================

import io
import re
from datetime import datetime

import openpyxl

# NIT de UNICOC dado por el usuario ("860.045.054-1"), sin puntuación —
# formato sin confirmar contra el anexo técnico (esa sección del documento
# no detalla el formato exacto de numDocumentoIdObligado/
# num_DocumentoIdObligado); si el validador RIPS exige otro formato
# (con guion antes del dígito de verificación, etc.), ajustar aquí, un
# solo lugar.
NIT_OBLIGADO = "8600450541"

# Confirmado vía tabla "ModalidadAtencion" (9 valores, código 01 =
# "Intramural: Atención ambulatoria y hospitalaria dentro de la
# institución") — coincide con MODALIDAD_INTRAMURAL de
# fhir_rda_documento_builder.py para el mismo caso real (consultorio,
# presencial).
MODALIDAD_INTRAMURAL = "01"

# Confirmado en 2 ejemplos oficiales independientes ("Ejemplificaciones
# Estructura Resolución 948 de 2026") — SISPRO usa este código numérico
# propio para Colombia, no el ISO ("CO") que usa RDA.
COD_PAIS_COLOMBIA = "170"

# Confirmado en los mismos 2 ejemplos: incapacidad viaja como texto plano
# "NO"/"SI" (ver aviso de alcance arriba sobre la discrepancia con el PDF).
# 2026-09-17: ya NO se usa para rellenar la fila (a pedido del usuario,
# confianza media) — se deja definida solo como referencia documentada.
INCAPACIDAD_DEFECTO = "NO"

# Los siguientes 4 se confirmaron contra el portal público de SISPRO
# (web.sispro.gov.co/WebPublico/.../ConsultarDetalleReferenciaBasica.aspx)
# — ver el aviso de alcance arriba para el nivel de confianza de cada uno.
CONCEPTO_RECAUDO_NO_APLICA = "05"       # tabla "conceptoRecaudo", completa
GRUPO_SERVICIOS_CONSULTA_EXTERNA = "01"  # tabla "GrupoServicios"
VIA_INGRESO_DEMANDA_ESPONTANEA = "01"    # tabla "ViaIngresoUsuario", completa
TIPO_DIAGNOSTICO_IMPRESION = "01"        # tabla "RIPSTipoDiagnosticoPrincipalVersion2", completa
# 2026-09-17: ya NO se usa para rellenar la fila (a pedido del usuario,
# confianza media, solo 10 de 34 valores de la tabla vistos) — se deja
# definida solo como referencia documentada.
FINALIDAD_TRATAMIENTO = "16"             # tabla "RIPSFinalidadConsultaVersion2", solo 10 de 34 valores vistos

# Tabla oficial "TipoUsuario" (salud_tipo_usuario.gc, agencia DIAN) —
# códigos 01-11. Se mapea desde (regimen, tipo_afiliado) tal como se
# capturan en la identificación del paciente. "S" (asegurado plan
# voluntario/prepagada) siempre apunta a "11" sin importar el régimen —
# es una categoría aparte según la propia tabla.
TIPO_USUARIO_RIPS = {
    ('contributivo', 'C'): '01',
    ('contributivo', 'B'): '02',
    ('contributivo', 'F'): '02',  # cabeza de familia — sub-categoría de beneficiario
    ('contributivo', 'O'): '02',  # otro miembro del núcleo familiar — idem
    ('contributivo', 'A'): '03',
    ('subsidiado', 'C'): '04',
    ('subsidiado', 'B'): '04',
    ('subsidiado', 'F'): '04',
    ('subsidiado', 'O'): '04',
    ('subsidiado', 'A'): '04',
    ('especial', 'C'): '06',
    ('especial', 'B'): '07',
    ('especial', 'F'): '07',
    ('especial', 'O'): '07',
    ('exceptuado', 'C'): '06',
    ('exceptuado', 'B'): '07',
    ('exceptuado', 'F'): '07',
    ('exceptuado', 'O'): '07',
}

CAMPOS_TRANSACCION = ['numDocumentoIdObligado', 'numFactura', 'tipoNota', 'numNota']
CAMPOS_USUARIOS = [
    'tipoDocumentoIdentificacion', 'numDocumentoIdentificacion', 'num_DocumentoIdObligado',
    'tipoUsuario', 'fechaNacimiento', 'codSexo', 'codPaisResidencia', 'codMunicipioResidencia',
    'codZonaTerritorialResidencia', 'incapacidad', 'codPaisOrigen', 'consecutivo',
]
# Igual que la plantilla que ya tenía Psicología (services/*_db.py no
# define esto, es la estructura tal cual del archivo original).
CAMPOS_PROCEDIMIENTOS = [
    'num_DocumentoIdObligado', 'consecutivoUsuario', 'codPrestador', 'fechaInicioAtencion',
    'idMIPRES', 'numAutorizacion', 'codProcedimiento', 'viaIngresoServicioSalud',
    'modalidadGrupoServicioTecSal', 'grupoServicios', 'codServicio', 'finalidadTecnologiaSalud',
    'tipoDocumentoIdentificacion', 'numDocumentoIdentificacion', 'codDiagnosticoPrincipal',
    'codDiagnosticoRelacionado', 'codComplicacion', 'vrServicio', 'conceptoRecaudo',
    'valorPagoModerador', 'numFEVPagoModerador', 'consecutivo',
]
# Estructura según el Documento Técnico 1 (campos C01-C30, sección 4.3.1
# DATOS DE LAS CONSULTAS) — con num_DocumentoIdObligado/consecutivoUsuario
# agregados al inicio para "aplanar" la relación con la hoja "usuarios",
# mismo patrón que ya usa la hoja "procedimientos" de la plantilla
# original (el JSON oficial anida "consultas" dentro de cada usuario; en
# una hoja de Excel plana hace falta esa referencia explícita). Esta
# adición NO viene de un ejemplo oficial de hoja "consultas" en Excel —
# es la misma convención de la hoja "procedimientos" aplicada por
# consistencia, sin confirmar contra un archivo real.
CAMPOS_CONSULTAS = [
    'num_DocumentoIdObligado', 'consecutivoUsuario', 'codPrestador', 'fechaInicioAtencion',
    'numAutorizacion', 'codConsulta', 'modalidadGrupoServicioTecSal', 'grupoServicios',
    'codServicio', 'finalidadTecnologiaSalud', 'causaMotivoAtencion', 'codDiagnosticoPrincipal',
    'codDiagnosticoPrincipalCIE11', 'nomCodDiagnosticoPrincipalCIE11',
    'codDiagnosticoRelacionado1', 'codDiagnosticoRelacionado1CIE11', 'nomCodDiagnosticoRelacionado1CIE11',
    'codDiagnosticoRelacionado2', 'codDiagnosticoRelacionado2CIE11', 'nomCodDiagnosticoRelacionado2CIE11',
    'codDiagnosticoRelacionado3', 'codDiagnosticoRelacionado3CIE11', 'nomCodDiagnosticoRelacionado3CIE11',
    'tipoDiagnosticoPrincipal', 'tipoDocumentoIdentificacion', 'numDocumentoIdentificacion',
    'vrServicio', 'conceptoRecaudo', 'valorPagoModerador', 'numFEVPagoModerador',
    'codigoVIDA', 'consecutivo',
]


def _fecha_hora_rips(valor):
    """Formato exigido por el anexo técnico: 'YYYY-MM-DD HH:MM'."""
    if valor is None:
        return None
    if hasattr(valor, 'strftime'):
        return valor.strftime('%Y-%m-%d %H:%M')
    return str(valor)[:16].replace('T', ' ')


def _fecha_rips(valor):
    if valor is None:
        return None
    if hasattr(valor, 'strftime'):
        return valor.strftime('%Y-%m-%d')
    return str(valor)[:10]


def _cie10_sin_punto(codigo):
    """El anexo exige el código CIE-10 de tamaño fijo 4 (p.ej. "F411"),
    sin el punto que sí usa PIRE/CIE-10 en pantalla ("F41.1")."""
    if not codigo:
        return None
    return codigo.replace('.', '').upper()


def _texto_diagnostico(condition_resource):
    """Extrae el código CIE-10 de un recurso Condition (Impresión
    Diagnóstica) — mismo criterio que _diagnostico_principal() en
    fhir_rda_documento_builder.py, pero solo el código CIE-10 (los otros
    campos de diagnóstico del RIPS son CIE-11, que Impresión Diagnóstica
    en PIRE maneja como lista aparte, no ligada 1 a 1 al CIE-10)."""
    if not condition_resource:
        return None
    for coding in (condition_resource.get('code') or {}).get('coding', []):
        if coding.get('system') == 'http://hl7.org/fhir/sid/icd-10':
            return _cie10_sin_punto(coding.get('code'))
    return None


def _datos_profesional(practitioner_resource):
    """(tipoDocumentoIdentificacion, numDocumentoIdentificacion) del
    profesional que atendió — vive en el Practitioner (ver
    services/practitioner_service.py). Devuelve (None, None) si no hay
    Practitioner vinculado a la sesión."""
    if not practitioner_resource:
        return None, None
    identifier = (practitioner_resource.get('identifier') or [{}])[0]
    tipo = None
    for coding in identifier.get('type', {}).get('coding', []):
        tipo = coding.get('code')
    return tipo, identifier.get('value')


def _codigo_sexo_biologico(patient_resource):
    """'M'/'F' (formato RIPS, confirmado en 2 ejemplos oficiales) a partir
    del sexo biológico del Patient (_gender.extension, código colombiano
    01/02/03 — ver services/fhir_rda_builder.py). "03 Indeterminado o
    Intersexual" no tiene un valor RIPS confirmado, así que queda None."""
    for ext in (patient_resource.get('_gender') or {}).get('extension', []):
        codigo = ext.get('valueCoding', {}).get('code')
        if codigo == '01':
            return 'M'
        if codigo == '02':
            return 'F'
    return None


def _codigo_pais_nacionalidad(patient_resource):
    """codPaisResidencia (170 = Colombia, confirmado) desde
    ExtensionPatientNationality (Patient.extension, valueCoding ISO-3166)."""
    for ext in patient_resource.get('extension', []):
        if ext.get('url', '').endswith('ExtensionPatientNationality'):
            iso = ext.get('valueCoding', {}).get('code')
            return COD_PAIS_COLOMBIA if iso == 'CO' else None
    return None


def _codigo_pais_nacimiento(patient_resource):
    """codPaisOrigen (170 = Colombia, confirmado) desde ExtensionBirthPlace
    — a diferencia de nacionalidad, este viene como valueAddress.country
    (texto), no valueCoding (ver services/fhir_rda_builder.py)."""
    for ext in patient_resource.get('extension', []):
        if ext.get('url', '').endswith('ExtensionBirthPlace'):
            iso = (ext.get('valueAddress') or {}).get('country')
            return COD_PAIS_COLOMBIA if iso == 'CO' else None
    return None


def _tipo_usuario(datos_locales):
    """Código RIPS de tipoUsuario a partir de (regimen, tipo_afiliado) ya
    capturados en pacientes_locales_db — ver TIPO_USUARIO_RIPS. Sin datos,
    o con una combinación que esa tabla no distingue con certeza
    (ej. "particular"/"sin régimen", que PIRE no captura hoy), None."""
    if not datos_locales:
        return None
    regimen = (datos_locales.get('regimen') or '').strip().lower()
    tipo_afiliado = (datos_locales.get('tipo_afiliado') or '').strip().upper()
    if tipo_afiliado == 'S':
        return '11'  # Tomador/Amparado Planes voluntarios de salud — mismo sin importar el régimen
    return TIPO_USUARIO_RIPS.get((regimen, tipo_afiliado))


def construir_excel_rips(patient_resource, consulta, codigo_cups, diagnostico_principal_resource,
                          practitioner_resource, datos_locales, formato):
    """Arma el Workbook (openpyxl) del RIPS de esta consulta puntual.

    formato: 'consultas' o 'procedimientos' — ver aviso de alcance arriba,
    los 2 son estructuras oficiales distintas para el mismo servicio; se
    deja elegir porque no se pudo confirmar cuál usa Psicología.
    datos_locales: fila de pacientes_locales_db.obtener_datos_locales(),
    para tipoUsuario (regimen/tipo_afiliado) — puede ser None.
    """
    identifier = (patient_resource.get('identifier') or [{}])[0]
    tipo_doc_paciente = None
    for coding in identifier.get('type', {}).get('coding', []):
        if coding.get('code') != 'PN':
            tipo_doc_paciente = coding.get('code')
    numero_doc_paciente = identifier.get('value')

    tipo_doc_prof, numero_doc_prof = _datos_profesional(practitioner_resource)
    fecha_consulta = consulta['fecha_consulta']
    diagnostico_cie10 = _texto_diagnostico(diagnostico_principal_resource)
    cod_sexo = _codigo_sexo_biologico(patient_resource)
    cod_pais_residencia = _codigo_pais_nacionalidad(patient_resource)
    cod_pais_origen = _codigo_pais_nacimiento(patient_resource)
    tipo_usuario = _tipo_usuario(datos_locales)

    wb = openpyxl.Workbook()

    ws_t = wb.active
    ws_t.title = 'transaccion'
    ws_t.append(CAMPOS_TRANSACCION)
    ws_t.append([NIT_OBLIGADO, None, None, None])

    ws_u = wb.create_sheet('usuarios')
    ws_u.append(CAMPOS_USUARIOS)
    ws_u.append([
        tipo_doc_paciente, numero_doc_paciente, NIT_OBLIGADO,
        tipo_usuario,
        _fecha_rips(patient_resource.get('birthDate')),
        cod_sexo,
        cod_pais_residencia,
        _codigo_divipola(patient_resource),
        None,  # codZonaTerritorialResidencia — sin confirmar si coincide con el "01"/"02" que usa RDA (un ejemplo real mostró "02" para un paciente urbano, posible orden invertido)
        None,  # incapacidad — "NO" era el valor por defecto, pero contradice el ejemplo del PDF ("02"); a pedido del usuario se deja en blanco hasta resolver la discrepancia
        cod_pais_origen,
        1,
    ])

    if formato == 'procedimientos':
        ws_s = wb.create_sheet('procedimientos')
        ws_s.append(CAMPOS_PROCEDIMIENTOS)
        ws_s.append([
            NIT_OBLIGADO, 1,
            None,  # codPrestador — bloqueado (código REPS, UNICOC no habilitada como IPS)
            _fecha_hora_rips(fecha_consulta),
            None,  # idMIPRES — no aplica al alcance de Psicología
            None,  # numAutorizacion — PIRE no captura autorizaciones de EPS todavía
            codigo_cups,
            VIA_INGRESO_DEMANDA_ESPONTANEA,
            MODALIDAD_INTRAMURAL,
            GRUPO_SERVICIOS_CONSULTA_EXTERNA,
            None,  # codServicio — bloqueado (REPS)
            None,  # finalidadTecnologiaSalud — "16" era la mejor opción vista, pero de solo 10 de 34 valores de la tabla; a pedido del usuario se deja en blanco
            tipo_doc_prof, numero_doc_prof,
            diagnostico_cie10,
            None,  # codDiagnosticoRelacionado — Impresión Diagnóstica en PIRE no distingue "relacionado" del principal
            None,  # codComplicacion — no aplica al alcance de Psicología
            0,  # vrServicio — 0 confirmado como "no aplica" en 2 ejemplos oficiales (sin sistema de tarifas en PIRE)
            CONCEPTO_RECAUDO_NO_APLICA,
            0,  # valorPagoModerador — mismo criterio que vrServicio
            None,  # numFEVPagoModerador — sin sistema de facturación en PIRE
            1,
        ])
    else:
        ws_s = wb.create_sheet('consultas')
        ws_s.append(CAMPOS_CONSULTAS)
        ws_s.append([
            NIT_OBLIGADO, 1,
            None,  # codPrestador — bloqueado (REPS)
            _fecha_hora_rips(fecha_consulta),
            None,  # numAutorizacion
            codigo_cups,
            MODALIDAD_INTRAMURAL,
            GRUPO_SERVICIOS_CONSULTA_EXTERNA, None,  # grupoServicios; codServicio bloqueado (REPS)
            None,  # finalidadTecnologiaSalud — "16" era la mejor opción vista, pero de solo 10 de 34 valores de la tabla; a pedido del usuario se deja en blanco
            None,  # causaMotivoAtencion — sin confirmar (ver aviso de alcance)
            diagnostico_cie10,
            None, None,  # codDiagnosticoPrincipalCIE11, nombre — Impresión Diagnóstica CIE-11 es una lista aparte, no ligada 1 a 1
            None, None, None,  # diagnóstico relacionado 1 (código CIE10, CIE11, nombre CIE11)
            None, None, None,  # relacionado 2
            None, None, None,  # relacionado 3
            TIPO_DIAGNOSTICO_IMPRESION,
            tipo_doc_prof, numero_doc_prof,
            0,  # vrServicio — 0 confirmado como "no aplica" en 2 ejemplos oficiales
            CONCEPTO_RECAUDO_NO_APLICA,
            0,  # valorPagoModerador — mismo criterio que vrServicio
            None,  # numFEVPagoModerador
            None,  # codigoVIDA — "será obligatorio una vez entre en operación" (aún no)
            1,
        ])

    return wb


def _codigo_divipola(patient_resource):
    """Código DIVIPOLA del municipio de residencia — vive en la extensión
    ExtensionDivipolaMunicipality de address._city (ver
    services/fhir_rda_builder.py). A diferencia de los catálogos RIPS de
    SISPRO, DIVIPOLA es un estándar estable y ya verificado en esta misma
    aplicación (RDA lo usa igual), así que sí se rellena."""
    address = (patient_resource.get('address') or [{}])[0]
    for ext in (address.get('_city') or {}).get('extension', []):
        if ext.get('url', '').endswith('ExtensionDivipolaMunicipality'):
            return ext.get('valueCoding', {}).get('code')
    return None


def workbook_a_bytes(wb):
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()
