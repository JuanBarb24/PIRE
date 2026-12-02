import os
import json
import base64
from datetime import datetime, timedelta
from io import BytesIO

from flask import render_template, request, flash, redirect, url_for, session, send_file, Response
from werkzeug.datastructures import ImmutableMultiDict

from . import psicologia_bp
from auth.decorators import login_required, require_role
from auth.audit_manager import AuditManager
from auth.auth_service import AuthService
from auth.user_manager import UserManager
from auth.db import migration_lock
from utils.validators import PatientValidator
from config.settings import TIPOS_DOCUMENTO_VALIDOS
from utils.logger import AppLogger
from services import pacientes_locales_db
from services.patient_service import PatientService
from services.patient_rda_service import PatientRDAService
from services.patient_form_helper import cargar_todos_los_catalogos, extraer_datos_formulario, extraer_datos_formulario_menor, cargar_catalogo, resolver_municipio, normalizar_texto
from services.antecedentes_form_helper import (
    cargar_catalogos_clinicos, extraer_datos_antecedentes,
    SUBSECCIONES_FISICA, SUBSECCIONES_MENTAL, AREAS_ANTECEDENTE, PARENTESCO_OPCIONES, SPA_SUSTANCIAS,
    FRECUENCIAS_SPA, RIESGO_SUICIDA_TIPOS, DURACION_TRISTEZA_PROFUNDA, TIPOS_ALERGIA, TIPOS_ALERGIA_DISPLAY,
)
from services.antecedentes_service import AntecedentesService
from services.antecedentes_view_helper import build_antecedentes_view
from services.antecedentes_desarrollo_form_helper import (
    extraer_datos_antecedentes_desarrollo, CAMPOS_PRENATALES, CAMPOS_PERINATALES,
    CAMPOS_POSTNATALES_GENERALES, HITOS_MOTOR, CAMPO_OBSERVACIONES_HITOS_MOTOR,
    HITOS_LENGUAJE, CAMPO_OBSERVACIONES_HITOS_LENGUAJE, CONTROL_ESFINTERES,
    CAMPO_OBSERVACIONES_ESFINTERES, CAMPOS_HABILIDADES,
)
from services.antecedentes_desarrollo_service import AntecedentesDesarrolloService
from services.antecedentes_desarrollo_view_helper import build_antecedentes_desarrollo_view
from services import fhir_rda_documento_builder as rda_doc_builder
from services import rips_excel_builder
from services.acude_servicio_form_helper import extraer_datos_acude_servicio, TIPO_PACIENTE_OPCIONES
from services.acude_servicio_service import AcudeServicioService
from services.acude_servicio_view_helper import build_acude_servicio_view
from services.anamnesis_form_helper import extraer_datos_anamnesis, AREA_AJUSTE_CAMPOS, PREGUNTAS_COMPLEMENTARIAS_CAMPOS
from services.anamnesis_menor_form_helper import extraer_datos_anamnesis_menor, AREA_AJUSTE_CAMPOS_MENOR
from services.anamnesis_service import AnamnesisService
from services.anamnesis_view_helper import build_anamnesis_view
from services.examen_mental_form_helper import extraer_datos_examen_mental, SECCIONES as EXAMEN_MENTAL_SECCIONES, CURSO_PENSAMIENTO, CONTENIDO_PENSAMIENTO
from services.examen_mental_service import ExamenMentalService
from services.examen_mental_view_helper import build_examen_mental_view
from services.indicadores_clinicos_form_helper import extraer_datos_indicadores_clinicos, EJES
from services.indicadores_clinicos_service import IndicadoresClinicosService
from services.indicadores_clinicos_view_helper import build_indicadores_clinicos_view
from services.analisis_observaciones_form_helper import extraer_datos_analisis_observaciones, CAMPOS as ANALISIS_OBSERVACIONES_CAMPOS
from services.analisis_observaciones_service import AnalisisObservacionesService
from services.analisis_observaciones_view_helper import build_analisis_observaciones_view
from services.impresion_diagnostica_form_helper import extraer_datos_impresion_diagnostica, OPD2_EJES
from services.impresion_diagnostica_service import ImpresionDiagnosticaService
from services.impresion_diagnostica_view_helper import build_impresion_diagnostica_view
from services.evaluacion_plan_form_helper import extraer_datos_evaluacion_plan, TIPOS_TRATAMIENTO
from services.evaluacion_plan_service import EvaluacionPlanService
from services.evaluacion_plan_view_helper import build_evaluacion_plan_view
from services.patient_view_helper import build_patient_view
from services import solicitudes_firma_db
from services import consultas_db
from services.anexos_registro import ANEXOS_DISPONIBLES
from services import certificado_proceso_db
from services.certificado_proceso_pdf import generar_pdf as generar_pdf_certificado_proceso
from services.practitioner_service import PractitionerService
from services import asistencia_db
from services import remision_db
from services.remision_pdf import generar_pdf as generar_pdf_remision
from services import reporte_sesion_db
from services.reporte_sesion_pdf import generar_pdf as generar_pdf_reporte_sesion
from services import cierre_caso_db
from services.cierre_caso_pdf import generar_pdf as generar_pdf_cierre_caso
from services import desercion_terapia_db
from services.desercion_terapia_pdf import generar_pdf as generar_pdf_desercion_terapia
from services import ampliacion_psicodinamica_db
from services import pagos_facturacion_db
from services.ampliacion_psicodinamica_pdf import generar_pdf as generar_pdf_ampliacion_psicodinamica
from services import informe_psicologico_db
from services.informe_psicologico_pdf import generar_pdf as generar_pdf_informe_psicologico
from services import consentimiento_informado_db
from services.consentimiento_informado_pdf import (
    generar_pdf as generar_pdf_consentimiento_informado,
    PARRAFOS_CUERPO as CONSENTIMIENTO_INFORMADO_PARRAFOS_CUERPO,
)
from services import retiro_voluntario_db
from services.retiro_voluntario_pdf import (
    generar_pdf as generar_pdf_retiro_voluntario,
    PARRAFOS_CUERPO as RETIRO_VOLUNTARIO_PARRAFOS_CUERPO,
)
from services.pdf_anexos_utils import TIPO_DOCUMENTO_DESCRIPTIVO
from services import firma_historia_clinica_db
from services import consentimiento_informado_menor_db
from services.consentimiento_informado_menor_pdf import (
    generar_pdf as generar_pdf_consentimiento_informado_menor,
    PARRAFOS_CUERPO as CONSENTIMIENTO_INFORMADO_MENOR_PARRAFOS_CUERPO,
)
from services import retiro_voluntario_menor_db
from services.retiro_voluntario_menor_pdf import (
    generar_pdf as generar_pdf_retiro_voluntario_menor,
    PARRAFOS_CUERPO as RETIRO_VOLUNTARIO_MENOR_PARRAFOS_CUERPO,
)
from services import consentimiento_informado_adolescente_db
from services.consentimiento_informado_adolescente_pdf import (
    generar_pdf as generar_pdf_consentimiento_informado_adolescente,
    PARRAFOS_CUERPO as CONSENTIMIENTO_INFORMADO_ADOLESCENTE_PARRAFOS_CUERPO,
)
from services import consentimiento_informado_parejas_db
from services.consentimiento_informado_parejas_pdf import (
    generar_pdf as generar_pdf_consentimiento_informado_parejas,
    PARRAFOS_CUERPO as CONSENTIMIENTO_INFORMADO_PAREJAS_PARRAFOS_CUERPO,
)
from services import contrato_conductual_db
from services.contrato_conductual_pdf import generar_pdf as generar_pdf_contrato_conductual
from services import informe_pruebas_psicologicas_db
from services.informe_pruebas_psicologicas_pdf import generar_pdf as generar_pdf_informe_pruebas_psicologicas
from services import plan_tratamiento_db
from services.plan_tratamiento_pdf import generar_pdf as generar_pdf_plan_tratamiento
from services import planeacion_sesion_db
from services.planeacion_sesion_pdf import generar_pdf as generar_pdf_planeacion_sesion
from services import plan_prevencion_recaida_db
from services.plan_prevencion_recaida_pdf import generar_pdf as generar_pdf_plan_prevencion_recaida
from services import revisiones_estudiante_db
from services import autorizacion_edicion_db
from auth.oauth_client_manager import OAuthClientManager, SUPPORTED_SCOPES
from auth.oauth_launch_manager import OAuthLaunchManager, SUPPORTED_LAUNCH_SCOPES


CATALOGOS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'catalogos')

# Roles de la práctica formativa (Catalogo_Servicios_Roles_Psicologia_PIRE.xlsx):
# lo que guarda un estudiante queda pendiente de revisión del supervisor
# antes de contar como oficial (ver services/revisiones_estudiante_db.py);
# lo que guarda un supervisor o super_admin es oficial de inmediato, igual
# que siempre.
ROLES_ESTUDIANTE_PRACTICA = ('estudiante_pregrado', 'estudiante_posgrado')

# Roles en los que un mismo número de documento puede repetirse entre
# usuarios de roles DISTINTOS (pero no dentro del mismo rol) — ver
# _documento_ya_usado_en_rol y crear_usuario. Los estudiantes (pregrado,
# posgrado, sistemas) quedan fuera: para ellos el documento no se puede
# repetir con ningún otro usuario.
ROLES_DOC_COMPARTIBLE = ('admin_psicologia', 'docente_supervisor')

# Qué rol puede VER (incluye descargar el PDF ya firmado) y cuál puede
# DILIGENCIAR cada anexo dentro de una consulta — debe coincidir exactamente
# con los decoradores @require_role de cada *_guardar / *_pdf_descarga más
# abajo en este archivo (es la fuente que usa consulta_detalle() para
# decidir qué le muestra el menú a cada rol: ocultar del todo un anexo sin
# ningún acceso, u ocultar solo el botón "Diligenciar" cuando el rol es de
# solo lectura para ese anexo en particular).
ROLES_COMPLETOS = ('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
ROLES_SUPERVISOR = ('super_admin', 'admin_psicologia', 'docente_supervisor')
PERMISOS_ANEXO_POR_ROL = {
    'certificado_proceso_terapeutico': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_SUPERVISOR + ('estudiante_posgrado',)},
    'formato_remision': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_SUPERVISOR + ('estudiante_posgrado',)},
    'reporte_sesion_evolucion': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'cierre_caso': {'ver': ROLES_SUPERVISOR, 'diligenciar': ROLES_SUPERVISOR},
    'desercion_terapia': {'ver': ROLES_SUPERVISOR + ('estudiante_posgrado',), 'diligenciar': ROLES_SUPERVISOR + ('estudiante_posgrado',)},
    'ampliacion_psicodinamica': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'informe_pruebas_psicologicas': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'plan_tratamiento': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'planeacion_sesion': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'plan_prevencion_recaida': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'informe_psicologico': {'ver': ROLES_COMPLETOS, 'diligenciar': ROLES_COMPLETOS},
    'pagos_facturacion': {'ver': ROLES_SUPERVISOR, 'diligenciar': ROLES_SUPERVISOR},
}

# ---------------------------------------------------------------------------
# 'admin_psicologia' es un rol de COORDINACIÓN y solo consulta (a pedido de
# UNICOC): ve absolutamente todo el módulo, tiene la auditoría general y ve
# la información de los pacientes en solo lectura — pero NO crea ni edita
# información clínica (pacientes, secciones de historia clínica, anexos,
# consultas, consentimientos, asistencia...). La ÚNICA escritura que sí
# conserva es la gestión de usuarios (crear / resetear contraseña /
# eliminar / reasignar supervisor) y la administración de SMART on FHIR
# (integraciones), además de los formularios de búsqueda que usan POST.
#
# El bloqueo se hace en un before_request del blueprint (más abajo) para no
# depender de acordarse de cada ruta nueva: cualquier POST/PUT/PATCH/DELETE
# de un admin_psicologia se rechaza salvo que su endpoint esté en esta
# lista.
_ADMIN_PSICOLOGIA_ESCRITURA_OK = {
    'psicologia.listar_pacientes',        # búsqueda de paciente por documento
    'psicologia.auditoria_buscar',        # búsqueda para la auditoría por paciente
    'psicologia.coordinacion',            # filtros de la pantalla de coordinación (si los hubiera)
    'psicologia.crear_usuario',
    'psicologia.detalle_usuario',         # POST = reasignar supervisor de un estudiante
    'psicologia.reset_password_usuario',
    'psicologia.eliminar_usuario',
    'psicologia.smart_oauth_cliente_crear',
    'psicologia.smart_oauth_cliente_desactivar',
    'psicologia.smart_launch_cliente_crear',
    'psicologia.smart_launch_cliente_desactivar',
    # RDA/RIPS: a diferencia del resto del módulo, aquí admin_psicologia
    # SÍ puede generar (no solo consultar) — decisión explícita del
    # usuario: estos 3 documentos quedan reservados a super_admin y
    # admin_psicologia únicamente (ni docente_supervisor ni estudiantes
    # los generan), así que el propio decorador @require_role de las 3
    # rutas ya hace ese filtro — esta excepción solo evita que el
    # before_request de solo-lectura bloquee a admin_psicologia en ellas.
    'psicologia.rda_paciente_documento',
    'psicologia.rda_consulta_documento',
    'psicologia.rips_excel_generar',
}


@psicologia_bp.before_request
def _admin_psicologia_solo_consulta():
    if session.get('role') != 'admin_psicologia':
        return
    if request.method in ('GET', 'HEAD', 'OPTIONS'):
        return
    if request.endpoint in _ADMIN_PSICOLOGIA_ESCRITURA_OK:
        return
    flash('El rol Admin Psicología es de coordinación y solo consulta: no puede crear ni modificar información clínica.', 'warning')
    return redirect(request.referrer or url_for('psicologia.home'))

# Usados por crear_usuario() — misma lógica que /usuarios/crear genérico de
# PIRE (app.py), replicada aquí con la lista de roles acotada al módulo.
#
# IMPORTANTE (corrección de un problema de seguridad real): esta pantalla NO
# ofrece 'super_admin' como opción — ese rol es el único con acceso a TODA
# la plataforma PIRE (pacientes de otros módulos, gestión de usuarios y
# auditoría de toda PIRE, SMART on FHIR), y solo debe existir para la cuenta
# administradora real de la plataforma. Antes de esta corrección, esta misma
# pantalla sí creaba usuarios con rol 'super_admin' pensados únicamente como
# "Decanatura/Coordinador del Consultorio Psicológico" — es decir, cualquier
# coordinador de Psicología terminaba con acceso total a todo PIRE, no solo
# a Psicología. La opción para ese perfil ahora crea 'admin_psicologia': un
# rol nuevo, exclusivo de este módulo, con el mismo acceso completo DENTRO
# de Psicología (ver ROLES_COMPLETOS/ROLES_SUPERVISOR y cada
# @require_role de este archivo, que ya lo incluyen junto a 'super_admin'),
# pero que auth_service.ROLE_PERMISSIONS deja fuera a propósito — por lo que
# las rutas del resto de PIRE (app.py), que usan @require_permission contra
# ese diccionario, lo rechazan automáticamente. La administración de SMART
# on FHIR (smart_index y afines, más abajo en este archivo) SÍ se le habilitó
# a 'admin_psicologia' — a pedido explícito, tanto Standalone Launch como
# Backend Services — aunque esa capacidad controla el acceso de apps
# externas a datos FHIR de toda la plataforma, no solo de Psicología; queda
# como una excepción deliberada a la regla general de este rol.
auth_service_psicologia = AuthService()
user_manager_psicologia = UserManager()
ROLES_USUARIOS_PSICOLOGIA = {
    'admin_psicologia': 'Admin Psicología (Decanatura / Coordinador Consultorio Psicológico)',
    'docente_supervisor': 'Docente supervisor de Prácticas',
    'estudiante_pregrado': 'Estudiante en práctica formativa (pregrado)',
    'estudiante_posgrado': 'Estudiante en práctica formativa (posgrado)',
    'estudiante_sistemas': 'Estudiante Sistemas (solo lectura académica, sin identificación de pacientes)',
}

# Traducción legible de las acciones registradas en audit_log para mostrarlas
# en la interfaz de auditoría por paciente (Super Admin). Si una acción no
# está en este diccionario se muestra tal cual (fallback en el template).
ACCIONES_AUDITORIA = {
    'CREATE_PATIENT_PSICOLOGIA': 'Identificación del paciente creada',
    'CREATE_PATIENT_MENOR_PSICOLOGIA': 'Identificación del paciente menor de edad creada',
    'DELETE_PATIENT_PSICOLOGIA': 'Paciente eliminado',
    'CREATE_ANTECEDENTES_PSICOLOGIA': 'Antecedentes guardados',
    'CREATE_ACUDE_SERVICIO_PSICOLOGIA': 'Motivo de consulta guardado',
    'CREATE_ANAMNESIS_PSICOLOGIA': 'Anamnesis guardada',
    'CREATE_EXAMEN_MENTAL_PSICOLOGIA': 'Examen mental guardado',
    'CREATE_INDICADORES_CLINICOS_PSICOLOGIA': 'Indicadores clínicos para formulación psicodinámica guardados',
    'CREATE_ANALISIS_OBSERVACIONES_PSICOLOGIA': 'Análisis y observaciones guardados',
    'CREATE_IMPRESION_DIAGNOSTICA_PSICOLOGIA': 'Impresión diagnóstica guardada',
    'CREATE_EVALUACION_PLAN_PSICOLOGIA': 'Evaluación y plan guardados',
    'SOLICITAR_FIRMA_CONSENTIMIENTO': 'Firma de consentimiento solicitada',
    'SOLICITAR_AUTORIZACION_CAMBIO_HC': 'Autorización de cambio de historia clínica solicitada',
    'FIRMAR_CONSENTIMIENTO': 'Consentimiento firmado',
    'CREATE_CONSULTA_PSICOLOGIA': 'Nueva consulta / atención médica registrada',
    'GUARDAR_CERTIFICADO_PROCESO_PSICOLOGIA': 'Certificado de proceso terapéutico guardado/firmado',
    'CREATE_ASISTENCIA_PSICOLOGIA': 'Fila de control de asistencia agregada',
    'DELETE_ASISTENCIA_PSICOLOGIA': 'Fila de control de asistencia eliminada',
    'GUARDAR_REMISION_PSICOLOGIA': 'Formato de remisión guardado/firmado',
    'GUARDAR_REPORTE_SESION_PSICOLOGIA': 'Reporte de sesión / evolución clínica guardado/firmado',
    'GUARDAR_CIERRE_CASO_PSICOLOGIA': 'Cierre de caso guardado/firmado',
    'GUARDAR_DESERCION_TERAPIA_PSICOLOGIA': 'Deserción de terapia guardada/firmada',
    'GUARDAR_AMPLIACION_PSICODINAMICA_PSICOLOGIA': 'Ampliación desde la teoría psicodinámica guardada',
    'GUARDAR_INFORME_PSICOLOGICO_PSICOLOGIA': 'Informe psicológico guardado/firmado',
    'GUARDAR_CONSENTIMIENTO_INFORMADO_PSICOLOGIA': 'Consentimiento informado guardado/firmado',
    'GUARDAR_RETIRO_VOLUNTARIO_PSICOLOGIA': 'Retiro voluntario del proceso terapéutico guardado/firmado',
    'GUARDAR_FIRMA_HISTORIA_CLINICA_PSICOLOGIA': 'Historia clínica firmada y cerrada',
    'GUARDAR_CONSENTIMIENTO_INFORMADO_MENOR_PSICOLOGIA': 'Consentimiento informado (menor de edad) guardado/firmado por el acompañante',
    'GUARDAR_CONSENTIMIENTO_INFORMADO_ADOLESCENTE_PSICOLOGIA': 'Consentimiento informado (adolescentes) guardado/firmado por el representante legal y el adolescente',
    'GUARDAR_CONSENTIMIENTO_INFORMADO_PAREJAS_PSICOLOGIA': 'Consentimiento informado (parejas) guardado/firmado por el paciente titular y su pareja',
    'GUARDAR_CONTRATO_CONDUCTUAL_PSICOLOGIA': 'Contrato conductual (riesgo suicida) guardado/firmado por el paciente',
    'GUARDAR_INFORME_PRUEBAS_PSICOLOGICAS_PSICOLOGIA': 'Informe de aplicación de pruebas psicológicas guardado/firmado',
    'GUARDAR_PLAN_TRATAMIENTO_PSICOLOGIA': 'Plan de tratamiento guardado/firmado',
    'GUARDAR_PLANEACION_SESION_PSICOLOGIA': 'Planeación de sesión guardada/firmada',
    'GUARDAR_PLAN_PREVENCION_RECAIDA_PSICOLOGIA': 'Formato plan de prevención de recaída guardado/firmado',
    'GUARDAR_RETIRO_VOLUNTARIO_MENOR_PSICOLOGIA': 'Retiro voluntario del proceso terapéutico (menor de edad) guardado/firmado por el acompañante',
    'GUARDAR_PAGOS_FACTURACION_PSICOLOGIA': 'Pagos y facturación de la consulta actualizados (factura y/o comprobante de pago)',
    'GENERAR_RDA_PACIENTE_PSICOLOGIA': 'Documento RDA Paciente generado (Guía RDA de MinSalud)',
    'GENERAR_RDA_CONSULTA_PSICOLOGIA': 'Documento RDA Consulta Externa generado (Guía RDA de MinSalud)',
    'GENERAR_RIPS_EXCEL_PSICOLOGIA': 'Excel RIPS generado (Resolución 948 de 2026)',
}

# La tabla local se asegura una sola vez al cargar el módulo (mismo patrón
# que UserManager._ensure_table_exists() en el resto de PIRE).
#
# Envuelto en migration_lock(): cada worker de gunicorn importa este
# módulo por su cuenta al arrancar, así que sin este lock, 2+ workers
# pueden ejecutar las mismas sentencias CREATE TABLE/ALTER TABLE en
# paralelo sobre la misma tabla — eso fue justo lo que causó un deadlock
# real en producción el 2026-09-23 (2 workers chocando en
# ampliacion_psicodinamica_db.ensure_table_exists()), que mató un worker
# y forzó a systemd a reiniciar todo el servicio. Con el lock, el primer
# worker corre las 26 migraciones mientras los demás esperan su turno; al
# ser CREATE TABLE IF NOT EXISTS / ADD COLUMN IF NOT EXISTS, para los que
# esperan son no-ops instantáneos. Ver auth/db.py:migration_lock() para
# el detalle completo.
with migration_lock():
    pacientes_locales_db.ensure_table_exists()
    solicitudes_firma_db.ensure_table_exists()
    consultas_db.ensure_table_exists()
    asistencia_db.ensure_table_exists()
    certificado_proceso_db.ensure_table_exists()
    remision_db.ensure_table_exists()
    reporte_sesion_db.ensure_table_exists()
    cierre_caso_db.ensure_table_exists()
    desercion_terapia_db.ensure_table_exists()
    ampliacion_psicodinamica_db.ensure_table_exists()
    pagos_facturacion_db.ensure_table_exists()
    informe_psicologico_db.ensure_table_exists()
    consentimiento_informado_db.ensure_table_exists()
    retiro_voluntario_db.ensure_table_exists()
    firma_historia_clinica_db.ensure_table_exists()
    consentimiento_informado_menor_db.ensure_table_exists()
    consentimiento_informado_adolescente_db.ensure_table_exists()
    consentimiento_informado_parejas_db.ensure_table_exists()
    contrato_conductual_db.ensure_table_exists()
    informe_pruebas_psicologicas_db.ensure_table_exists()
    plan_tratamiento_db.ensure_table_exists()
    planeacion_sesion_db.ensure_table_exists()
    plan_prevencion_recaida_db.ensure_table_exists()
    retiro_voluntario_menor_db.ensure_table_exists()
    revisiones_estudiante_db.ensure_table_exists()
    autorizacion_edicion_db.ensure_table_exists()


@psicologia_bp.route('/')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def home():
    """Página de inicio del módulo de Psicología."""
    return render_template('psicologia/home.html')


@psicologia_bp.route('/pacientes', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def listar_pacientes():
    """Lista todos los pacientes en orden alfabético (por nombre completo),
    con opción de búsqueda por número de documento, nombre y/o apellido.

    El parámetro 'modo' (query string en GET, campo oculto en POST) cambia
    a dónde lleva cada fila al hacer clic: 'ficha' (por defecto) va a la
    ficha del paciente; 'consulta' va directo a su historial de consultas —
    usado por el botón "Consulta" de la pantalla principal, para no tener
    que pasar primero por la ficha."""
    pacientes = []
    busqueda = ""
    modo = request.values.get('modo', 'ficha')
    if modo not in ('ficha', 'consulta'):
        modo = 'ficha'

    try:
        pacientes = PatientService.get_all_patients()

        if request.method == 'POST':
            busqueda = request.form.get('busqueda', '').strip()
            if busqueda:
                busqueda_normalizada = normalizar_texto(busqueda)
                pacientes = [
                    p for p in pacientes
                    if busqueda.lower() in p['documento'].lower()
                    or busqueda_normalizada in normalizar_texto(p['nombre'])
                ]

        # Orden alfabético por nombre completo, insensible a tildes/mayúsculas
        # (pedido explícito de Psicología — antes quedaban en el orden que
        # devolviera el servidor FHIR).
        pacientes.sort(key=lambda p: normalizar_texto(p['nombre']))

        AppLogger.log_patient_action(
            'LIST_PATIENTS_PSICOLOGIA', user_ip=request.remote_addr,
            details=f"Found {len(pacientes)} patients"
        )

    except Exception as e:
        AppLogger.log_error(e, 'psicologia.listar_pacientes')
        flash('No se pudo cargar la lista de pacientes. Intente de nuevo.', 'danger')

    return render_template('psicologia/pacientes/listar.html', pacientes=pacientes, busqueda=busqueda, modo=modo)


@psicologia_bp.route('/pacientes/<patient_id>/ficha')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def ficha_paciente(patient_id):
    """Ficha del paciente: datos de identificación y accesos directos a
    cada sección de la historia clínica de Psicología."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        patient_view = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.ficha_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    return render_template(
        'psicologia/pacientes/ficha.html', patient=patient_view,
        edad_actual=_edad_actual(patient_view.get('fecha_nacimiento')),
        consentimiento_informado_existe=_consentimiento_informado_existe(patient_id),
    )


@psicologia_bp.route('/auditoria', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def auditoria_buscar():
    """Búsqueda de un paciente por número de documento para consultar su
    historial de auditoría (creaciones, ediciones y eliminaciones que se
    le han realizado) — acceso exclusivo de Super Admin."""
    numero_documento = ''
    error = None

    if request.method == 'POST':
        numero_documento = request.form.get('numero_documento', '').strip()
        try:
            patient = PatientService.search_by_identifier(numero_documento)
            if patient:
                return redirect(url_for('psicologia.auditoria_paciente', patient_id=patient['id']))
            error = 'No se encontró ningún paciente con ese número de documento.'
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.auditoria_buscar')
            error = 'Ocurrió un error al buscar el paciente. Intente de nuevo.'

    return render_template(
        'psicologia/auditoria/buscar.html', numero_documento=numero_documento, error=error,
    )


@psicologia_bp.route('/auditoria/<patient_id>')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def auditoria_paciente(patient_id):
    """Historial completo de auditoría de un paciente puntual: quién,
    cuándo y qué acción se le realizó (creación, cada sección guardada,
    eliminación, etc.) — acceso exclusivo de Super Admin."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        paciente = _nombre_paciente(patient)
        registros = AuditManager().get_logs_by_resource('Patient', patient_id)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.auditoria_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.auditoria_buscar'))

    return render_template(
        'psicologia/auditoria/historial.html', paciente=paciente,
        patient_id=patient_id, registros=registros, acciones_labels=ACCIONES_AUDITORIA,
    )


# Etiquetas legibles de los eventos de sesión para la pantalla de Coordinación.
ACCIONES_SESION = {
    'login': 'Ingreso a la plataforma',
    'logout': 'Salida de la plataforma',
    'login_failed': 'Intento de ingreso fallido',
}

# Acciones que no aportan a la auditoría de coordinación (ruido): los
# listados de pacientes, el rate-limit de login, y los eventos de sesión
# (que tienen su propia sección "Ingresos y salidas").
_COORD_ACCIONES_RUIDO = (
    'LIST_PATIENTS_PSICOLOGIA', 'login_rate_limited',
    'login', 'logout', 'login_failed',
)


def _user_ids_por_documento(documento):
    """id_user (texto) de las cuentas cuyo Practitioner vinculado tiene ese
    número de documento — para el filtro por documento de la pantalla de
    Coordinación. Coincidencia parcial (permite teclear solo parte del
    número). Devuelve [] si no coincide ninguna cuenta, o None si no se
    pidió filtrar."""
    doc = (documento or '').strip()
    if not doc:
        return None
    ps = PractitionerService()
    ids = []
    for u in user_manager_psicologia.get_all_users():
        if not u.get('practitioner_id'):
            continue
        try:
            pr = ps.get_practitioner(u['practitioner_id'])
            ident = (ps.format_practitioner_summary(pr).get('identifier') or '') if pr else ''
        except Exception:
            ident = ''
        if doc in str(ident):
            ids.append(str(u['id_user']))
    return ids


@psicologia_bp.route('/coordinacion')
@login_required
@require_role('super_admin', 'admin_psicologia')
def coordinacion():
    """Coordinación / Auditoría general — pantalla de inicio del rol
    admin_psicologia. Reúne, de solo lectura y en un solo lugar, todo lo
    que ocurre en el módulo:
      1. Actividad reciente: creaciones y ediciones de usuarios, secciones
         de historia clínica y anexos (todo el audit_log menos el ruido).
      2. Ingresos y salidas de TODOS los usuarios a la plataforma.
      3. Revisiones y correcciones que los docentes supervisores han hecho
         sobre el trabajo de los estudiantes.
    Filtros opcionales por documento del usuario (?doc=) y por acción
    (?accion=)."""
    audit = AuditManager()
    doc = request.args.get('doc', '').strip()
    accion_filtro = request.args.get('accion', '').strip()

    # El filtro es por número de documento: se resuelve primero qué cuentas
    # tienen ese documento (contra el Practitioner vinculado) y luego se
    # filtra el audit_log por sus id_user. [] = no hay cuenta con ese
    # documento; None = no se pidió filtrar.
    user_ids = _user_ids_por_documento(doc)
    doc_sin_coincidencias = user_ids == []

    actividad = audit.get_logs_filtered(
        include_actions=[accion_filtro] if accion_filtro else None,
        exclude_actions=None if accion_filtro else _COORD_ACCIONES_RUIDO,
        user_ids=user_ids,
        limit=400,
    )

    if doc_sin_coincidencias:
        sesiones = []
    else:
        ids_set = set(user_ids) if user_ids else None
        eventos_sesion = audit.get_all_login_events()
        por_usuario = {}
        for ev in eventos_sesion:
            if ids_set is not None and str(ev['user_id']) not in ids_set:
                continue
            por_usuario.setdefault((ev['user_id'], ev['username']), []).append(ev)
        sesiones = []
        for (uid, uname), evs in por_usuario.items():
            pares, _fallidos = _emparejar_sesiones(evs)
            for p in pares:
                p['usuario'] = uname or uid
                sesiones.append(p)
        sesiones.sort(key=lambda s: s['ingreso'], reverse=True)
        sesiones = sesiones[:250]

    revisadas = revisiones_estudiante_db.listar_revisadas(limit=250)
    revisiones = [{
        'fila': r,
        'nombre_paciente': _nombre_paciente_seguro(r['fhir_patient_id']),
        'tipo_label': TIPO_REVISION_LABEL.get(r['tipo'], r['tipo']),
        'url': _url_revision(r),
    } for r in revisadas]

    return render_template(
        'psicologia/coordinacion/index.html',
        actividad=actividad, sesiones=sesiones, revisiones=revisiones,
        acciones_labels=ACCIONES_AUDITORIA, acciones_sesion=ACCIONES_SESION,
        acciones_filtro=sorted(ACCIONES_AUDITORIA.items(), key=lambda kv: kv[1]),
        doc=doc, accion_filtro=accion_filtro,
        doc_sin_coincidencias=doc_sin_coincidencias,
    )


@psicologia_bp.route('/pacientes/<patient_id>/asistencia')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def asistencia_paciente(patient_id):
    """Control de asistencia (Anexo 4): tabla acumulativa por paciente —
    a diferencia de Consulta / Atención médica, no está ligada a una
    consulta puntual, así que se accede directamente desde la ficha del
    paciente."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        paciente = _nombre_paciente(patient)
        filas = asistencia_db.obtener_filas_paciente(patient_id)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.asistencia_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    return render_template(
        'psicologia/asistencia/listar.html', paciente=paciente,
        patient_id=patient_id, filas=filas,
    )


@psicologia_bp.route('/pacientes/<patient_id>/asistencia/nueva', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def agregar_fila_asistencia(patient_id):
    """Agrega una fila nueva a la tabla de asistencia del paciente."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        numero_documento = patient['identifier'][0]['value']
        datos = {
            'fecha': request.form.get('fecha') or None,
            'hora': request.form.get('hora') or None,
            'asistio': request.form.get('asistio') == 'si',
            'objetivo_sesion': request.form.get('objetivo_sesion', '').strip(),
            'observaciones': request.form.get('observaciones', '').strip(),
            'firma_paciente': request.form.get('firma_paciente', '').strip(),
        }
        if not datos['fecha']:
            flash('La fecha es obligatoria.', 'danger')
            return redirect(url_for('psicologia.asistencia_paciente', patient_id=patient_id))

        asistencia_db.agregar_fila(patient_id, numero_documento, datos, session.get('username', 'desconocido'))
        AppLogger.log_patient_action(
            'CREATE_ASISTENCIA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Fecha: {datos['fecha']}", registrar_auditoria=True,
        )
        flash('Fila de asistencia agregada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.agregar_fila_asistencia')
        flash('No se pudo agregar la fila de asistencia. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.asistencia_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/asistencia/<fila_id>/eliminar', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def eliminar_fila_asistencia(patient_id, fila_id):
    """Borra una fila puntual del control de asistencia (para corregir un
    error de captura)."""
    try:
        asistencia_db.eliminar_fila(fila_id, patient_id)
        AppLogger.log_patient_action(
            'DELETE_ASISTENCIA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Fila: {fila_id}", registrar_auditoria=True,
        )
        flash('Fila de asistencia eliminada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.eliminar_fila_asistencia')
        flash('No se pudo eliminar la fila. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.asistencia_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def consultas_paciente(patient_id):
    """Historial de consultas / atención médica de un paciente. Cada
    consulta es un evento independiente con su propia fecha — a
    diferencia de las 8 secciones de la historia clínica, que son de
    reemplazo (un solo snapshot vigente por paciente)."""
    # Solo los anexos 'sesion' cuentan para los contadores — no los
    # 'situacional' (Formato de remisión, Cierre de caso, Deserción de
    # terapia: no se llenan en cada sesión), o darían una impresión
    # equivocada de que siempre falta algo por hacer. Dentro de 'sesion'
    # se separan en dos contadores (a pedido explícito del usuario, para
    # distinguir de un vistazo qué falta de lo que SÍ es obligatorio por
    # sesión de lo que es opcional): obligatorios (Certificado de proceso
    # terapéutico, Reporte de sesión/evolución, Informe psicológico) y
    # opcionales (Ampliación psicodinámica, Planeación de sesión, Pagos y
    # facturación) — ver anexos_registro.py, campo 'opcional'.
    anexos_sesion_obligatorios_keys = {
        a['key'] for a in ANEXOS_DISPONIBLES
        if a.get('grupo', 'sesion') == 'sesion' and not a.get('opcional')
    }
    anexos_sesion_opcionales_keys = {
        a['key'] for a in ANEXOS_DISPONIBLES
        if a.get('grupo', 'sesion') == 'sesion' and a.get('opcional')
    }
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        paciente = _nombre_paciente(patient)
        consultas = consultas_db.obtener_consultas_paciente(patient_id)
        for consulta in consultas:
            anexos = consultas_db.obtener_anexos_consulta(consulta['id'])
            consulta['total_obligatorios'] = len(anexos_sesion_obligatorios_keys)
            consulta['obligatorios_completados'] = sum(
                1 for key, estado in anexos.items()
                if estado == 'completado' and key in anexos_sesion_obligatorios_keys
            )
            consulta['total_opcionales'] = len(anexos_sesion_opcionales_keys)
            consulta['opcionales_completados'] = sum(
                1 for key, estado in anexos.items()
                if estado == 'completado' and key in anexos_sesion_opcionales_keys
            )
        # El consentimiento y el retiro voluntario son por paciente, no por
        # consulta (ver consentimiento_informado_db.py y
        # retiro_voluntario_db.py) — se muestran una sola vez, en su propia
        # sección arriba del listado, no por cada fila de la tabla. Son
        # mutuamente excluyentes: como máximo uno de los dos existe.
        consentimiento_informado = consentimiento_informado_db.obtener_por_paciente(patient_id)
        consentimiento_informado_menor = consentimiento_informado_menor_db.obtener_por_paciente(patient_id)
        consentimiento_informado_adolescente = consentimiento_informado_adolescente_db.obtener_por_paciente(patient_id)
        consentimiento_informado_parejas = consentimiento_informado_parejas_db.obtener_por_paciente(patient_id)
        retiro_voluntario = retiro_voluntario_db.obtener_por_paciente(patient_id)
        retiro_voluntario_menor = retiro_voluntario_menor_db.obtener_por_paciente(patient_id)
        # El contrato conductual (Anexo 14) tampoco es por consulta — se
        # muestra con su propio botón de estado, igual que el consentimiento,
        # pero es completamente independiente de él (un paciente puede
        # tener uno, el otro, los dos o ninguno).
        contrato_conductual = contrato_conductual_db.obtener_por_paciente(patient_id)
        # El botón de Contrato conductual solo se muestra si aplica: el
        # paciente tiene riesgo suicida marcado en Antecedentes, o ya
        # tiene un contrato firmado de antes (registro histórico, sigue
        # visible aunque el riesgo ya no esté marcado).
        tiene_riesgo_suicida = bool(build_antecedentes_view(patient_id).get('riesgo_suicida'))
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consultas_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    return render_template(
        'psicologia/consultas/listar.html', paciente=paciente,
        patient_id=patient_id, consultas=consultas,
        consentimiento_informado=consentimiento_informado,
        consentimiento_informado_menor=consentimiento_informado_menor,
        consentimiento_informado_adolescente=consentimiento_informado_adolescente,
        consentimiento_informado_parejas=consentimiento_informado_parejas,
        retiro_voluntario=retiro_voluntario,
        retiro_voluntario_menor=retiro_voluntario_menor,
        contrato_conductual=contrato_conductual,
        tiene_riesgo_suicida=tiene_riesgo_suicida,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consultas/nueva', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def crear_consulta(patient_id):
    """Registra una nueva consulta / atención médica para el paciente y
    lleva directo a la pantalla donde se diligencian sus anexos."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        numero_documento = patient['identifier'][0]['value']
        consulta_id = consultas_db.crear_consulta(
            patient_id, numero_documento, session.get('username', 'desconocido')
        )
        AppLogger.log_patient_action(
            'CREATE_CONSULTA_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.crear_consulta')
        flash('No se pudo registrar la consulta. Intente de nuevo.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def consulta_detalle(patient_id, consulta_id):
    """Pantalla única de la consulta: un menú con los anexos disponibles
    (ver ANEXOS_DISPONIBLES) y su estado; al hacer clic en "Diligenciar"
    se despliega ahí mismo el formulario de ese anexo — sin navegar a
    otra página. Los anexos futuros se agregan a este mismo menú a
    medida que se construyen."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consulta_detalle')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    certificado = certificado_proceso_db.obtener_por_consulta(consulta_id)
    primera_consulta = consultas_db.obtener_primera_consulta(patient_id)
    numero_sesion_preview = (
        certificado['numero_sesion'] if certificado
        else certificado_proceso_db.contar_certificados_paciente(patient_id) + 1
    )
    remision = remision_db.obtener_por_consulta(consulta_id)
    reporte_sesion = reporte_sesion_db.obtener_por_consulta(consulta_id)
    # Catálogo CUPS (Clasificación Única de Procedimientos en Salud, tabla
    # oficial del Ministerio de Salud, 10.024 códigos) — solo lo usa el
    # buscador de "Código CUPS" del Reporte de sesión (Anexo 6).
    # catalogo_cups_psicologia es el subconjunto específico de psicología
    # (15 códigos: consulta, interconsulta, psicoterapia individual/
    # pareja/familiar/grupo, determinación del estado mental, etc.) — es
    # la lista que se muestra por defecto en el buscador, para que no
    # queden escondidos entre los 10.024 códigos de todas las demás
    # profesiones; "ver todos los códigos" cambia al catálogo completo.
    catalogo_cups = cargar_catalogo(CATALOGOS_DIR, 'cups')
    catalogo_cups_psicologia = [c for c in catalogo_cups if 'PSICOLOG' in (c.get('nombre') or '').upper()]
    cierre_caso = cierre_caso_db.obtener_por_consulta(consulta_id)
    desercion_terapia = desercion_terapia_db.obtener_por_consulta(consulta_id)
    ampliacion_psicodinamica = ampliacion_psicodinamica_db.obtener_por_consulta(consulta_id)
    informe_psicologico = informe_psicologico_db.obtener_por_consulta(consulta_id)
    numero_sesion_preview_informe = (
        informe_psicologico['numero_sesion'] if informe_psicologico
        else informe_psicologico_db.contar_informes_paciente(patient_id) + 1
    )
    pagos_facturacion = pagos_facturacion_db.obtener_por_consulta(consulta_id)
    informe_pruebas = informe_pruebas_psicologicas_db.obtener_por_consulta(consulta_id)
    plan_tratamiento = plan_tratamiento_db.obtener_por_consulta(consulta_id)
    planeacion_sesion = planeacion_sesion_db.obtener_por_consulta(consulta_id)
    plan_prevencion_recaida = plan_prevencion_recaida_db.obtener_por_consulta(consulta_id)
    anexos_estado = consultas_db.obtener_anexos_consulta(consulta_id)

    rol_actual = session.get('role')
    anexos_visibles = [
        a for a in ANEXOS_DISPONIBLES
        if rol_actual in PERMISOS_ANEXO_POR_ROL.get(a['key'], {}).get('ver', ROLES_SUPERVISOR)
    ]
    puede_diligenciar_anexo = {
        a['key']: rol_actual in PERMISOS_ANEXO_POR_ROL.get(a['key'], {}).get('diligenciar', ROLES_SUPERVISOR)
        for a in ANEXOS_DISPONIBLES
    }
    # admin_psicologia es un rol de coordinación / auditoría: ve todos los
    # anexos pero no diligencia ninguno (solo lectura). El before_request ya
    # bloquea el POST; esto es para que la interfaz no ofrezca "Diligenciar".
    if rol_actual == 'admin_psicologia':
        puede_diligenciar_anexo = {k: False for k in puede_diligenciar_anexo}

    return render_template(
        'psicologia/consultas/detalle.html', paciente=paciente, patient_id=patient_id,
        consulta=consulta, anexos_disponibles=anexos_visibles, anexos_estado=anexos_estado,
        puede_diligenciar_anexo=puede_diligenciar_anexo,
        certificado=certificado, numero_sesion_preview=numero_sesion_preview,
        remision=remision, reporte_sesion=reporte_sesion, cierre_caso=cierre_caso,
        catalogo_cups=catalogo_cups, catalogo_cups_psicologia=catalogo_cups_psicologia,
        desercion_terapia=desercion_terapia, ampliacion_psicodinamica=ampliacion_psicodinamica,
        informe_psicologico=informe_psicologico, numero_sesion_preview_informe=numero_sesion_preview_informe,
        pagos_facturacion=pagos_facturacion,
        informe_pruebas=informe_pruebas,
        plan_tratamiento=plan_tratamiento,
        planeacion_sesion=planeacion_sesion,
        plan_prevencion_recaida=plan_prevencion_recaida,
        vista_impresion_diagnostica=build_impresion_diagnostica_view(patient_id),
        fecha_inicio_proceso=primera_consulta['fecha_consulta'] if primera_consulta else None,
        edad_actual=_edad_actual(paciente.get('fecha_nacimiento')),
        abrir_anexo=request.args.get('abrir'), alerta=request.args.get('alerta'),
        revision_certificado=revisiones_estudiante_db.obtener_estado(patient_id, 'certificado_proceso_terapeutico', referencia_id=consulta_id),
        revision_remision=revisiones_estudiante_db.obtener_estado(patient_id, 'formato_remision', referencia_id=consulta_id),
        revision_reporte_sesion=revisiones_estudiante_db.obtener_estado(patient_id, 'reporte_sesion_evolucion', referencia_id=consulta_id),
        revision_desercion_terapia=revisiones_estudiante_db.obtener_estado(patient_id, 'desercion_terapia', referencia_id=consulta_id),
        revision_ampliacion_psicodinamica=revisiones_estudiante_db.obtener_estado(patient_id, 'ampliacion_psicodinamica', referencia_id=consulta_id),
        revision_informe_psicologico=revisiones_estudiante_db.obtener_estado(patient_id, 'informe_psicologico', referencia_id=consulta_id),
        revision_informe_pruebas=revisiones_estudiante_db.obtener_estado(patient_id, 'informe_pruebas_psicologicas', referencia_id=consulta_id),
        revision_plan_tratamiento=revisiones_estudiante_db.obtener_estado(patient_id, 'plan_tratamiento', referencia_id=consulta_id),
        revision_planeacion_sesion=revisiones_estudiante_db.obtener_estado(patient_id, 'planeacion_sesion', referencia_id=consulta_id),
        revision_plan_prevencion_recaida=revisiones_estudiante_db.obtener_estado(patient_id, 'plan_prevencion_recaida', referencia_id=consulta_id),
    )


def _edad_actual(fecha_nacimiento):
    """Edad en años cumplidos a partir de una fecha 'YYYY-MM-DD', o None si
    no se puede calcular."""
    if not fecha_nacimiento:
        return None
    try:
        nacimiento = datetime.strptime(fecha_nacimiento[:10], '%Y-%m-%d').date()
        hoy = datetime.now().date()
        edad = hoy.year - nacimiento.year - ((hoy.month, hoy.day) < (nacimiento.month, nacimiento.day))
        return edad
    except (ValueError, TypeError):
        return None


def _fecha_limite_edad(anios, dias_extra=0):
    """Fecha de nacimiento límite para que, contada desde hoy, alguien
    tenga exactamente `anios` años cumplidos (+ `dias_extra` días,
    para desplazar el límite un día hacia un lado u otro). Usada para
    fijar min/max en el campo fecha_nacimiento de crear_paciente
    (adultos, 18+) y crear_paciente_menor (menores, hasta 17) — ver ahí
    mismo para cómo se usa cada valor."""
    hoy = datetime.now().date()
    try:
        limite = hoy.replace(year=hoy.year - anios)
    except ValueError:
        # 29 de febrero en un año no bisiesto — el día válido más cercano.
        limite = hoy.replace(year=hoy.year - anios, day=28)
    return limite + timedelta(days=dias_extra)


def _datos_firma_profesional():
    """Nombre y documento del profesional que tiene la sesión iniciada,
    tomados de su Practitioner vinculado — la firma de este anexo la pone
    el profesional autenticado, no el paciente, así que no requiere un
    paso adicional de verificación (ver decisión del anexo 'Certificado de
    proceso terapéutico')."""
    practitioner_id = session.get('practitioner_id')
    if practitioner_id:
        practitioner = PractitionerService().get_practitioner(practitioner_id)
        if practitioner:
            resumen = PractitionerService().format_practitioner_summary(practitioner)
            if resumen.get('full_name', '').strip():
                return resumen['full_name'].strip(), resumen.get('identifier', '')
    return session.get('username', 'Desconocido'), ''


def _marcar_pendiente_si_estudiante(fhir_patient_id, tipo, referencia_id=None):
    """Si quien acaba de guardar es un estudiante en práctica formativa,
    registra esta sección/anexo como pendiente de revisión del supervisor
    (ver services/revisiones_estudiante_db.py). Si quien guarda es
    docente_supervisor o super_admin, no hace nada — su trabajo es
    oficial de inmediato, igual que siempre."""
    if session.get('role') in ROLES_ESTUDIANTE_PRACTICA:
        revisiones_estudiante_db.marcar_pendiente(
            fhir_patient_id, tipo,
            creado_por_user_id=session.get('user_id'),
            creado_por_nombre=session.get('username', 'Desconocido'),
            referencia_id=referencia_id,
        )


def _puede_revisar_pendiente(revision):
    """True si el usuario autenticado puede revisar/aprobar este pendiente:
    - la fila existe y está en estado 'pendiente';
    - el usuario es docente_supervisor (a pedido de UNICOC, super_admin y
      admin_psicologia ya NO revisan trabajo de estudiantes — cada
      supervisor maneja solo los estudiantes de su grupo/clase);
    - el estudiante que lo diligenció tiene a este usuario como supervisor
      asignado (users.supervisor_id).
    Esta es la única regla de "es revisión del supervisor" en todo el
    módulo: la usan los *_guardar de cada anexo (bypass del bloqueo) y las
    plantillas (vía el template global puede_revisar_pendiente)."""
    if not revision or revision.get('estado') != 'pendiente':
        return False
    if session.get('role') != 'docente_supervisor':
        return False
    return revisiones_estudiante_db.creado_por_estudiante_de_supervisor(
        revision, session.get('user_id')
    )


@psicologia_bp.app_template_global()
def puede_revisar_pendiente(revision):
    """Versión para plantillas de _puede_revisar_pendiente: recibe la fila
    de revisión ya cargada (los banners y parciales de anexo la tienen en
    contexto) y devuelve el booleano."""
    return _puede_revisar_pendiente(revision)


@psicologia_bp.app_template_global()
def puede_revisar_tipo(patient_id, tipo, referencia_id=None):
    """Igual que puede_revisar_pendiente pero para las plantillas que solo
    tienen patient_id + tipo a la mano (ej. el banner de firma de cierre):
    hace la consulta del estado y aplica la misma regla."""
    return _puede_revisar_pendiente(
        revisiones_estudiante_db.obtener_estado(patient_id, tipo, referencia_id=referencia_id)
    )


def _listar_docentes_supervisores():
    """Docentes supervisores activos, para el desplegable de "grupo" al
    crear o editar un estudiante en práctica formativa. Cada uno con un
    nombre legible: el del Practitioner vinculado si lo tiene, con el
    usuario entre paréntesis para desambiguar."""
    supervisores = [
        dict(u) for u in user_manager_psicologia.get_all_users()
        if u.get('rol') == 'docente_supervisor'
    ]
    practitioner_service = PractitionerService()
    for s in supervisores:
        s['nombre'] = s['user_name']
        if s.get('practitioner_id'):
            practitioner = practitioner_service.get_practitioner(s['practitioner_id'])
            if practitioner:
                resumen = practitioner_service.format_practitioner_summary(practitioner)
                if resumen.get('full_name', '').strip():
                    s['nombre'] = f"{resumen['full_name']} ({s['user_name']})"
    supervisores.sort(key=lambda s: s['nombre'].lower())
    return supervisores


def _documento_ya_usado_en_rol(documento, rol):
    """True si ya existe un usuario ACTIVO de Psicología con ese mismo rol
    y ese número de documento (comparado contra el identifier de su
    Practitioner vinculado). Solo se usa para los roles de
    ROLES_DOC_COMPARTIBLE: un mismo documento puede repetirse entre roles
    distintos, pero no dos veces dentro del mismo rol."""
    doc = (documento or '').strip()
    if not doc:
        return False
    ps = PractitionerService()
    for u in user_manager_psicologia.get_all_users():
        if u.get('rol') != rol or not u.get('practitioner_id'):
            continue
        practitioner = ps.get_practitioner(u['practitioner_id'])
        if not practitioner:
            continue
        if (ps.format_practitioner_summary(practitioner).get('identifier') or '').strip() == doc:
            return True
    return False


def _primer_recorrido_hc_activo(patient_id):
    """True si el paciente todavía está en su primer recorrido de las 8
    secciones de historia clínica — recién creado, sin haber llegado
    todavía al final (Evaluación y Plan) ni haber usado "Terminar
    después" desde ninguna sección. Mientras esté activo, el candado de
    autorización de edición NO aplica: el profesional puede darle
    "Volver" y corregir una sección anterior ya guardada sin pedirle
    firma al paciente (pedido explícito de Psicología, 2026-10-15: el
    candado solo tiene sentido una vez la historia clínica ya se dio
    por completa o se dejó pausada, no mientras se está armando por
    primera vez). Se cierra con
    pacientes_locales_db.marcar_primer_recorrido_terminado() — ver
    evaluacion_plan_paciente()/_menor() y terminar_primer_recorrido().
    Un paciente que ya existía antes de este cambio nunca tiene esta
    bandera en True (ver DEFAULT FALSE en pacientes_locales_db.py), así
    que conserva el candado de siempre sin ningún cambio de
    comportamiento."""
    datos = pacientes_locales_db.obtener_datos_locales(patient_id)
    return bool(datos and datos.get('primer_recorrido_hc_activo'))


def _verificar_autorizacion_edicion(patient_id, ya_tiene_datos):
    """Candado de edición de las 8 secciones de historia clínica (a pedido
    explícito de UNICOC): una vez que una sección ya tiene datos guardados,
    no se puede volver a guardar sin que el PACIENTE autorice la edición
    dibujando su firma (ver autorizar_edicion_paciente y
    services/autorizacion_edicion_db.py). El primer guardado de una
    sección todavía vacía SIEMPRE se permite sin autorización — el candado
    solo protege datos que ya existen, sea cual sea el rol que guarda.
    Excepción agregada 2026-10-15: mientras el paciente esté en su
    primer recorrido de las 8 secciones (ver
    _primer_recorrido_hc_activo), tampoco aplica — el profesional puede
    corregir secciones anteriores libremente hasta terminar o pausar.

    Devuelve (permitido, autorizacion). Si permitido es False, el llamador
    debe rechazar el guardado y mandar al usuario a autorizar la edición.
    Si autorizacion no es None, el llamador debe consumirla (ver
    autorizacion_edicion_db.consumir) justo después de guardar con éxito
    — así las 8 secciones vuelven a quedar bloqueadas de inmediato."""
    if not ya_tiene_datos:
        return True, None
    if _primer_recorrido_hc_activo(patient_id):
        return True, None
    autorizacion = autorizacion_edicion_db.obtener_activa(patient_id)
    return (autorizacion is not None), autorizacion


@psicologia_bp.route('/pacientes/<patient_id>/terminar-primer-recorrido', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def terminar_primer_recorrido(patient_id):
    """Botón "Terminar después" de cualquiera de las 8 secciones de
    historia clínica, durante el primer recorrido (ver
    _primer_recorrido_hc_activo): cierra ese primer recorrido si todavía
    estaba activo (si ya se había cerrado — por ejemplo, llegando al
    final de Evaluación y Plan, o un segundo click — no hace nada,
    marcar_primer_recorrido_terminado() es idempotente) y vuelve al
    inicio. A partir de aquí, editar una sección que ya tenga datos
    vuelve a exigir que el paciente autorice la edición con su firma."""
    pacientes_locales_db.marcar_primer_recorrido_terminado(patient_id)
    return redirect(url_for('psicologia.home'))


@psicologia_bp.route('/pacientes/<patient_id>/autorizar-edicion', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def autorizar_edicion_paciente(patient_id):
    """Pantalla para que el PACIENTE autorice, con su propia firma, que se
    vuelva a editar cualquiera de las 8 secciones de su historia clínica ya
    diligenciadas (ver services/autorizacion_edicion_db.py). Una sola
    autorización desbloquea las 8 secciones juntas, alcanza para UN solo
    guardado (se consume automáticamente apenas se usa) y de todos modos
    deja de servir a los 5 minutos si nadie la usa — lo que ocurra primero.
    Mismo criterio sin OTP/verificación de correo que Consentimiento
    informado / Retiro voluntario: el paciente dibuja su propia firma en
    este mismo paso, sin verificación aparte.

    `volver` es la URL de la sección que mandó al usuario aquí, para
    regresar directo a ella después de autorizar; se valida que apunte a
    este mismo paciente para no volverse una redirección abierta."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.autorizar_edicion_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    prefijo_paciente = f'/psicologia/pacientes/{patient_id}/'
    volver = request.values.get('volver', '')
    if not volver.startswith(prefijo_paciente):
        # Respaldo si no llega un "volver" válido (ej. el botón de la ficha
        # del paciente no lo pasaba — corregido en ficha.html, pero se deja
        # este respaldo por si algún otro enlace tampoco lo pasa en el
        # futuro): a la ficha del paciente, no a Antecedentes — es la
        # pantalla neutral desde la que tiene sentido "volver sin autorizar".
        volver = url_for('psicologia.ficha_paciente', patient_id=patient_id)

    autorizacion_activa = autorizacion_edicion_db.obtener_activa(patient_id)

    if request.method == 'POST':
        firma_imagen = request.form.get('firma_imagen', '').strip()
        if not firma_imagen:
            flash('El paciente debe dibujar su firma en el recuadro para autorizar la edición.', 'danger')
            return render_template(
                'psicologia/pacientes/autorizar_edicion.html', paciente=paciente, patient_id=patient_id,
                volver=volver, autorizacion_activa=autorizacion_activa,
                minutos_vigencia=autorizacion_edicion_db.MINUTOS_VIGENCIA,
            )

        try:
            autorizacion_edicion_db.crear(
                patient_id, paciente.get('numero_documento') or '', firma_imagen,
                session.get('username', 'desconocido'),
            )
            AppLogger.log_patient_action(
                'AUTORIZAR_EDICION_HISTORIA_CLINICA_PSICOLOGIA', patient_id, request.remote_addr,
                registrar_auditoria=True,
            )
            flash(
                f'Edición autorizada por el paciente. Hay {autorizacion_edicion_db.MINUTOS_VIGENCIA} minutos, '
                'o hasta el primer guardado (lo que ocurra primero), para corregir la sección que se necesite.',
                'success',
            )
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.autorizar_edicion_paciente')
            flash('No se pudo registrar la autorización. Intente de nuevo.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=volver))

        return redirect(volver)

    return render_template(
        'psicologia/pacientes/autorizar_edicion.html', paciente=paciente, patient_id=patient_id,
        volver=volver, autorizacion_activa=autorizacion_activa,
        minutos_vigencia=autorizacion_edicion_db.MINUTOS_VIGENCIA,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_paciente(patient_id):
    """Pantalla independiente de Consentimiento informado / Retiro
    voluntario (Anexos 1, 2, 11 y 12, más el retiro voluntario de menores
    sin anexo institucional numerado) — a pedido explícito, NO vive dentro
    de ninguna consulta ni depende de que el paciente tenga alguna
    registrada: es un requisito propio del paciente, con su propio botón
    desde el historial de consultas (ver consultas_paciente/listar.html).

    Cuál de los TRES formularios de consentimiento individual (adulto,
    adolescente o menor) y cuál de retiro (adulto o menor) se muestra se
    decide primero por EXISTENCIA de un registro ya firmado (para que un
    registro histórico siga viéndose correctamente aunque la edad
    calculada del paciente haya cambiado desde que se firmó) y solo si
    ninguno existe todavía, por la edad ACTUAL del paciente (recalculada,
    no una marca fija): menor de 12 años → menor de edad (Anexo 11), de
    12 a 17 → adolescente (Anexo 12), 18 o más → adulto (Anexo 1) — ver
    tipo_consentimiento_individual más abajo. Retiro voluntario se queda
    en dos formularios (adulto/menor), no tres — no se le agregó una
    versión para adolescentes. En los de menores/adolescentes, la o las
    firmas son de personas que NO son el paciente (acompañante,
    representante legal), con los datos del menor/adolescente tomados en
    vivo de su Patient. Consentimiento informado parejas (Anexo 13) es
    aparte de esta selección por edad: siempre se muestra como una cuarta
    sección independiente, para cuando la atención es de pareja."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    consentimiento_informado = consentimiento_informado_db.obtener_por_paciente(patient_id)
    consentimiento_informado_menor = consentimiento_informado_menor_db.obtener_por_paciente(patient_id)
    consentimiento_informado_adolescente = consentimiento_informado_adolescente_db.obtener_por_paciente(patient_id)
    consentimiento_informado_parejas = consentimiento_informado_parejas_db.obtener_por_paciente(patient_id)
    retiro_voluntario = retiro_voluntario_db.obtener_por_paciente(patient_id)
    retiro_voluntario_menor = retiro_voluntario_menor_db.obtener_por_paciente(patient_id)
    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    es_menor = edad_actual is not None and edad_actual < 18

    # Consentimiento individual: por existencia de un registro ya firmado
    # primero (prioridad en ese orden: adolescente, menor, adulto — el
    # orden entre estos tres no importa en la práctica, ya que solo uno
    # de los tres debería existir nunca para un mismo paciente); si
    # ninguno existe todavía, por la edad ACTUAL recalculada.
    if consentimiento_informado_adolescente:
        tipo_consentimiento_individual = 'adolescente'
    elif consentimiento_informado_menor:
        tipo_consentimiento_individual = 'menor'
    elif consentimiento_informado:
        tipo_consentimiento_individual = 'adulto'
    elif edad_actual is not None and edad_actual < 12:
        tipo_consentimiento_individual = 'menor'
    elif edad_actual is not None and edad_actual <= 17:
        tipo_consentimiento_individual = 'adolescente'
    else:
        tipo_consentimiento_individual = 'adulto'

    mostrar_consentimiento_menor = tipo_consentimiento_individual == 'menor'
    mostrar_retiro_menor = bool(retiro_voluntario_menor) or (es_menor and not retiro_voluntario)

    # Individual vs. pareja: a pedido explícito, ya NO se muestran los dos
    # a la vez — el profesional debe elegir uno de los dos primero (ver
    # _anexo_seleccion_tipo_consentimiento en consentimiento.html). Si
    # cualquiera de los dos ya tiene un registro firmado, ese manda
    # (existencia primero, igual que el resto de este sistema) y ya no se
    # puede "cambiar de opción"; si ninguno existe todavía, se respeta lo
    # que el profesional elija con ?tipo=individual o ?tipo=pareja en la
    # URL (los botones de elección simplemente navegan a esa misma
    # pantalla con ese parámetro).
    if consentimiento_informado or consentimiento_informado_menor or consentimiento_informado_adolescente:
        tipo_consentimiento_mostrar = 'individual'
    elif consentimiento_informado_parejas:
        tipo_consentimiento_mostrar = 'pareja'
    elif request.args.get('tipo') in ('individual', 'pareja'):
        tipo_consentimiento_mostrar = request.args.get('tipo')
    else:
        tipo_consentimiento_mostrar = None

    # Prellena el formulario de retiro (menor) con los datos del
    # acompañante que ya firmó el consentimiento, si existe — es editable,
    # por si quien se presenta a firmar el retiro es otra persona.
    data_retiro_menor = None
    if not retiro_voluntario_menor and consentimiento_informado_menor:
        data_retiro_menor = {
            'nombre_acompanante': consentimiento_informado_menor.get('nombre_acompanante', ''),
            'tipo_documento_acompanante': consentimiento_informado_menor.get('tipo_documento_acompanante', ''),
            'numero_documento_acompanante': consentimiento_informado_menor.get('numero_documento_acompanante', ''),
            'lugar_expedicion_acompanante': consentimiento_informado_menor.get('lugar_expedicion_acompanante', ''),
        }

    return render_template(
        'psicologia/consultas/consentimiento.html', paciente=paciente, patient_id=patient_id,
        consentimiento_informado=consentimiento_informado,
        consentimiento_informado_menor=consentimiento_informado_menor,
        consentimiento_informado_adolescente=consentimiento_informado_adolescente,
        consentimiento_informado_parejas=consentimiento_informado_parejas,
        retiro_voluntario=retiro_voluntario,
        retiro_voluntario_menor=retiro_voluntario_menor,
        mostrar_consentimiento_menor=mostrar_consentimiento_menor,
        tipo_consentimiento_individual=tipo_consentimiento_individual,
        tipo_consentimiento_mostrar=tipo_consentimiento_mostrar,
        mostrar_retiro_menor=mostrar_retiro_menor,
        data_retiro_menor=data_retiro_menor,
        catalogos=catalogos,
        tipo_documento_desc=TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación'),
        tipo_documento_acompanante_desc=(
            TIPO_DOCUMENTO_DESCRIPTIVO.get(consentimiento_informado_menor.get('tipo_documento_acompanante'), 'documento de identificación')
            if consentimiento_informado_menor else None
        ),
        tipo_documento_acompanante_desc_retiro=(
            TIPO_DOCUMENTO_DESCRIPTIVO.get(retiro_voluntario_menor.get('tipo_documento_acompanante'), 'documento de identificación')
            if retiro_voluntario_menor else None
        ),
        tipo_documento_representante_desc=(
            TIPO_DOCUMENTO_DESCRIPTIVO.get(consentimiento_informado_adolescente.get('tipo_documento_representante'), 'documento de identificación')
            if consentimiento_informado_adolescente else None
        ),
        tipo_documento_pareja_desc=(
            TIPO_DOCUMENTO_DESCRIPTIVO.get(consentimiento_informado_parejas.get('tipo_documento_pareja'), 'documento de identificación')
            if consentimiento_informado_parejas else None
        ),
        parrafos_cuerpo=CONSENTIMIENTO_INFORMADO_PARRAFOS_CUERPO,
        parrafos_cuerpo_menor=CONSENTIMIENTO_INFORMADO_MENOR_PARRAFOS_CUERPO,
        parrafos_cuerpo_adolescente=CONSENTIMIENTO_INFORMADO_ADOLESCENTE_PARRAFOS_CUERPO,
        parrafos_cuerpo_parejas=CONSENTIMIENTO_INFORMADO_PAREJAS_PARRAFOS_CUERPO,
        parrafos_cuerpo_retiro=RETIRO_VOLUNTARIO_PARRAFOS_CUERPO,
        parrafos_cuerpo_retiro_menor=RETIRO_VOLUNTARIO_MENOR_PARRAFOS_CUERPO,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_guardar(patient_id):
    """Guarda la firma del Consentimiento informado adultos (Anexo 1) —
    pantalla independiente, no ligada a ninguna consulta (ver
    consentimiento_paciente). Se firma UNA SOLA VEZ por paciente y la
    firma es la del PACIENTE, no la del profesional autenticado: el
    nombre y el documento se toman de la identificación del paciente, y
    es el paciente quien dibuja su propia firma con el mouse en el mismo
    paso, sin verificación de correo/OTP aparte (mismo criterio que la
    firma del profesional en el Certificado de proceso terapéutico,
    aplicado aquí a la identidad del paciente). Si el paciente ya tiene
    un consentimiento firmado, se rechaza el guardado — para eso existe
    la vista de solo lectura. Si el paciente tenía un Retiro voluntario
    registrado (Anexo 2, ver retiro_voluntario_guardar), se elimina:
    Consentimiento informado y Retiro voluntario son mutuamente
    excluyentes, y firmar uno nuevo significa que el retiro anterior ya
    no refleja la situación actual del paciente."""
    if consentimiento_informado_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un consentimiento informado firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    if edad_actual is not None and edad_actual < 18:
        flash('Este paciente es menor de edad — use el consentimiento informado que le corresponde según su edad, más arriba.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('El paciente debe dibujar su firma en el recuadro antes de guardar el consentimiento.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    firmado_por_nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    try:
        consentimiento_informado_db.guardar(
            patient_id, paciente.get('numero_documento') or '',
            firmado_por_nombre, paciente.get('numero_documento') or '', firma_imagen,
            session.get('username', 'desconocido'),
        )
        # Mutuamente excluyente con Retiro voluntario (ver docstring arriba).
        retiro_voluntario_db.eliminar_de_paciente(patient_id)
        retiro_voluntario_menor_db.eliminar_de_paciente(patient_id)
        AppLogger.log_patient_action(
            'GUARDAR_CONSENTIMIENTO_INFORMADO_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Consentimiento informado guardado y firmado por el paciente. Continúe con Antecedentes.', 'success')
        return redirect(url_for('psicologia.antecedentes_paciente', patient_id=patient_id))
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_guardar')
        flash('No se pudo guardar el consentimiento. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_pdf_descarga(patient_id):
    """Descarga en PDF del consentimiento informado ya firmado por el
    paciente."""
    consentimiento = consentimiento_informado_db.obtener_por_paciente(patient_id)
    if not consentimiento:
        flash('Aún no se ha firmado un consentimiento informado para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_consentimiento_informado(consentimiento, paciente)
    nombre_archivo = f"consentimiento_informado_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-menor', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_menor_guardar(patient_id):
    """Guarda la firma del Consentimiento informado menores de edad
    (Anexo 11) — pantalla independiente, no ligada a ninguna consulta (ver
    consentimiento_paciente). Se elige automáticamente por la edad ACTUAL
    del paciente: menor de 12 años (de 12 a 17 corresponde al
    Consentimiento informado adolescentes, Anexo 12 — ver
    consentimiento_informado_adolescente_guardar). A diferencia del
    consentimiento de adultos, la firma es la del ACOMPAÑANTE/
    representante legal, no la del menor: sus datos de identificación
    (nombre, tipo/número de documento, lugar de expedición) se
    diligencian a mano en este mismo paso — no existen en ningún recurso
    FHIR —, mientras que los datos del menor se leen en vivo de su
    Patient (nunca se guardan por separado). Se firma UNA SOLA VEZ por
    paciente. Si el paciente tenía un Retiro voluntario registrado, se
    elimina: mutuamente excluyentes, igual que el consentimiento de
    adultos."""
    if consentimiento_informado_menor_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un consentimiento informado (menor de edad) firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_menor_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    if edad_actual is None or edad_actual >= 12:
        flash('Este paciente no está en el rango de edad de este formato (menor de 12 años) — use el consentimiento informado que le corresponde según su edad, más arriba.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    nombre_acompanante = (request.form.get('nombre_acompanante', '') or '').strip()
    tipo_documento_acompanante = request.form.get('tipo_documento_acompanante', '')
    numero_documento_acompanante = (request.form.get('numero_documento_acompanante', '') or '').strip()
    lugar_expedicion_texto = (request.form.get('lugar_expedicion_acompanante', '') or '').strip()
    firma_imagen = (request.form.get('firma_imagen', '') or '').strip()

    errores = []
    if not nombre_acompanante:
        errores.append('Debe diligenciar el nombre del acompañante/representante legal.')
    if tipo_documento_acompanante not in {'CC', 'CE', 'PA', 'TI', 'PPT', 'AS'}:
        errores.append('Seleccione un tipo de documento válido para el acompañante.')
    if not numero_documento_acompanante:
        errores.append('Debe diligenciar el número de documento del acompañante.')
    codigo_lugar = resolver_municipio(catalogos['municipios'], lugar_expedicion_texto) if lugar_expedicion_texto else None
    if not lugar_expedicion_texto or not codigo_lugar:
        errores.append('Seleccione un lugar de expedición válido de la lista (escriba y elija una opción) para el acompañante.')
    if not firma_imagen:
        errores.append('El acompañante debe dibujar su firma en el recuadro antes de guardar el consentimiento.')

    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        consentimiento_informado_menor_db.guardar(
            patient_id, paciente.get('numero_documento') or '',
            nombre_acompanante, tipo_documento_acompanante, numero_documento_acompanante,
            lugar_expedicion_texto, firma_imagen, session.get('username', 'desconocido'),
        )
        # Mutuamente excluyente con Retiro voluntario (ver docstring arriba).
        retiro_voluntario_db.eliminar_de_paciente(patient_id)
        retiro_voluntario_menor_db.eliminar_de_paciente(patient_id)
        AppLogger.log_patient_action(
            'GUARDAR_CONSENTIMIENTO_INFORMADO_MENOR_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Consentimiento informado (menor de edad) guardado y firmado por el acompañante. Continúe con Antecedentes.', 'success')
        return redirect(url_for('psicologia.antecedentes_paciente_menor', patient_id=patient_id))
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_menor_guardar')
        flash('No se pudo guardar el consentimiento. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-menor/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_menor_pdf_descarga(patient_id):
    """Descarga en PDF del consentimiento informado (menor de edad) ya
    firmado por el acompañante."""
    consentimiento = consentimiento_informado_menor_db.obtener_por_paciente(patient_id)
    if not consentimiento:
        flash('Aún no se ha firmado un consentimiento informado (menor de edad) para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_menor_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_consentimiento_informado_menor(consentimiento, paciente)
    nombre_archivo = f"consentimiento_informado_menor_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-adolescente', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_adolescente_guardar(patient_id):
    """Guarda la firma del Consentimiento informado adolescentes (Anexo
    12) — pantalla independiente, no ligada a ninguna consulta (ver
    consentimiento_paciente). Se elige automáticamente por la edad ACTUAL
    del paciente (12 a 17 años, Ley 1098 de 2006) — igual que adulto/
    menor, ya no es una opción manual sin importar la edad. Lleva DOS
    firmas obligatorias — la del representante legal (datos diligenciados
    a mano, igual que el acompañante del Anexo 11) y la del propio
    adolescente (datos leídos en vivo de su Patient, igual que el menor
    del Anexo 11) —; si falta cualquiera de las dos, se rechaza el
    guardado completo. Se firma UNA SOLA VEZ por paciente. Si el paciente
    tenía un Retiro voluntario registrado, se elimina: mutuamente
    excluyente, igual que los otros dos consentimientos."""
    if consentimiento_informado_adolescente_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un consentimiento informado (adolescentes) firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_adolescente_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    if edad_actual is None or edad_actual < 12 or edad_actual > 17:
        flash('Este paciente no está en el rango de edad de adolescente (12 a 17 años) — use el consentimiento informado que le corresponde según su edad, más arriba.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    nombre_representante = (request.form.get('nombre_representante', '') or '').strip()
    tipo_documento_representante = request.form.get('tipo_documento_representante', '')
    numero_documento_representante = (request.form.get('numero_documento_representante', '') or '').strip()
    lugar_expedicion_texto = (request.form.get('lugar_expedicion_representante', '') or '').strip()
    firma_representante_imagen = (request.form.get('firma_representante_imagen', '') or '').strip()
    firma_adolescente_imagen = (request.form.get('firma_adolescente_imagen', '') or '').strip()

    errores = []
    if not nombre_representante:
        errores.append('Debe diligenciar el nombre del representante legal.')
    if tipo_documento_representante not in {'CC', 'CE', 'PA', 'TI', 'PPT', 'AS'}:
        errores.append('Seleccione un tipo de documento válido para el representante legal.')
    if not numero_documento_representante:
        errores.append('Debe diligenciar el número de documento del representante legal.')
    codigo_lugar = resolver_municipio(catalogos['municipios'], lugar_expedicion_texto) if lugar_expedicion_texto else None
    if not lugar_expedicion_texto or not codigo_lugar:
        errores.append('Seleccione un lugar de expedición válido de la lista (escriba y elija una opción) para el representante legal.')
    if not firma_representante_imagen:
        errores.append('El representante legal debe dibujar su firma en el recuadro antes de guardar el consentimiento.')
    if not firma_adolescente_imagen:
        errores.append('El adolescente debe dibujar su propia firma en el recuadro antes de guardar el consentimiento.')

    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        consentimiento_informado_adolescente_db.guardar(
            patient_id, paciente.get('numero_documento') or '',
            nombre_representante, tipo_documento_representante, numero_documento_representante,
            lugar_expedicion_texto, firma_representante_imagen, firma_adolescente_imagen,
            session.get('username', 'desconocido'),
        )
        # Mutuamente excluyente con Retiro voluntario (ver docstring arriba).
        retiro_voluntario_db.eliminar_de_paciente(patient_id)
        retiro_voluntario_menor_db.eliminar_de_paciente(patient_id)
        AppLogger.log_patient_action(
            'GUARDAR_CONSENTIMIENTO_INFORMADO_ADOLESCENTE_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Consentimiento informado (adolescentes) guardado y firmado por el representante legal y el adolescente. Continúe con Antecedentes.', 'success')
        return redirect(url_for('psicologia.antecedentes_paciente_menor', patient_id=patient_id))
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_adolescente_guardar')
        flash('No se pudo guardar el consentimiento. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-adolescente/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_adolescente_pdf_descarga(patient_id):
    """Descarga en PDF del consentimiento informado (adolescentes) ya
    firmado por el representante legal y el adolescente."""
    consentimiento = consentimiento_informado_adolescente_db.obtener_por_paciente(patient_id)
    if not consentimiento:
        flash('Aún no se ha firmado un consentimiento informado (adolescentes) para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_adolescente_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_consentimiento_informado_adolescente(consentimiento, paciente)
    nombre_archivo = f"consentimiento_informado_adolescente_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-parejas', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_parejas_guardar(patient_id):
    """Guarda la firma del Consentimiento informado parejas (Anexo 13) —
    pantalla independiente, no ligada a ninguna consulta (ver
    consentimiento_paciente). Igual que Adolescentes, NO se elige por la
    edad del paciente: es una cuarta opción aparte que el profesional
    diligencia manualmente. Lleva DOS firmas obligatorias, en pie de
    igualdad — la del paciente TITULAR (datos leídos en vivo de su
    Patient, igual que el consentimiento de adultos) y la de su PAREJA
    (datos diligenciados a mano, igual que el acompañante del Anexo 11,
    sea o no también paciente de PIRE) —; si falta cualquiera de las dos,
    se rechaza el guardado completo. Se firma UNA SOLA VEZ por paciente.
    Si el paciente tenía un Retiro voluntario registrado, se elimina:
    mutuamente excluyente, igual que los demás consentimientos."""
    if consentimiento_informado_parejas_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un consentimiento informado (parejas) firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_parejas_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    nombre_pareja = (request.form.get('nombre_pareja', '') or '').strip()
    tipo_documento_pareja = request.form.get('tipo_documento_pareja', '')
    numero_documento_pareja = (request.form.get('numero_documento_pareja', '') or '').strip()
    lugar_expedicion_texto = (request.form.get('lugar_expedicion_pareja', '') or '').strip()
    firma_titular_imagen = (request.form.get('firma_titular_imagen', '') or '').strip()
    firma_pareja_imagen = (request.form.get('firma_pareja_imagen', '') or '').strip()

    errores = []
    if not nombre_pareja:
        errores.append('Debe diligenciar el nombre de la pareja.')
    if tipo_documento_pareja not in {'CC', 'CE', 'PA', 'TI', 'PPT', 'AS'}:
        errores.append('Seleccione un tipo de documento válido para la pareja.')
    if not numero_documento_pareja:
        errores.append('Debe diligenciar el número de documento de la pareja.')
    codigo_lugar = resolver_municipio(catalogos['municipios'], lugar_expedicion_texto) if lugar_expedicion_texto else None
    if not lugar_expedicion_texto or not codigo_lugar:
        errores.append('Seleccione un lugar de expedición válido de la lista (escriba y elija una opción) para la pareja.')
    if not firma_titular_imagen:
        errores.append('El paciente titular debe dibujar su firma en el recuadro antes de guardar el consentimiento.')
    if not firma_pareja_imagen:
        errores.append('La pareja debe dibujar su propia firma en el recuadro antes de guardar el consentimiento.')

    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        consentimiento_informado_parejas_db.guardar(
            patient_id, paciente.get('numero_documento') or '',
            nombre_pareja, tipo_documento_pareja, numero_documento_pareja,
            lugar_expedicion_texto, firma_titular_imagen, firma_pareja_imagen,
            session.get('username', 'desconocido'),
        )
        # Mutuamente excluyente con Retiro voluntario (ver docstring arriba).
        retiro_voluntario_db.eliminar_de_paciente(patient_id)
        retiro_voluntario_menor_db.eliminar_de_paciente(patient_id)
        AppLogger.log_patient_action(
            'GUARDAR_CONSENTIMIENTO_INFORMADO_PAREJAS_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Consentimiento informado (parejas) guardado y firmado por el paciente titular y su pareja.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_parejas_guardar')
        flash('No se pudo guardar el consentimiento. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/consentimiento-informado-parejas/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def consentimiento_informado_parejas_pdf_descarga(patient_id):
    """Descarga en PDF del consentimiento informado (parejas) ya firmado
    por el paciente titular y su pareja."""
    consentimiento = consentimiento_informado_parejas_db.obtener_por_paciente(patient_id)
    if not consentimiento:
        flash('Aún no se ha firmado un consentimiento informado (parejas) para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consentimiento_informado_parejas_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_consentimiento_informado_parejas(consentimiento, paciente)
    nombre_archivo = f"consentimiento_informado_parejas_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


# =============================================================================
# CONTRATO CONDUCTUAL — PACIENTES CON RIESGO SUICIDA (Anexo 14)
# -----------------------------------------------------------------------------
# Pantalla independiente del paciente, igual que Consentimiento informado
# (no depende de ninguna consulta) pero completamente aparte de él: no son
# mutuamente excluyentes entre sí, un paciente puede tener uno, el otro,
# los dos o ninguno. Ver services/contrato_conductual_db.py.
#
# Solo aplica a pacientes con riesgo suicida marcado en Antecedentes (el
# RiskAssessment que arma build_antecedentes_view solo existe si el
# profesional marcó "Sí" en ese gate — ver AntecedentesService.
# guardar_antecedentes, que solo crea el recurso cuando hay tipos u texto
# de riesgo). Si no está marcado, no se puede ni ver ni diligenciar un
# contrato nuevo — un contrato YA firmado sigue siendo visible aunque el
# riesgo deje de estar marcado más adelante (registro histórico).
# =============================================================================
@psicologia_bp.route('/pacientes/<patient_id>/contrato-conductual')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def contrato_conductual_paciente(patient_id):
    """Pantalla del Contrato conductual (Anexo 14) — plan de seguridad
    que firma el paciente junto con su terapeuta a cargo. Se firma UNA
    SOLA VEZ por paciente (fhir_patient_id es UNIQUE); si ya existe, se
    muestra de solo lectura. Solo aplica a pacientes con riesgo suicida
    marcado en Antecedentes — si no está marcado y el paciente tampoco
    tiene ya un contrato firmado, no se puede ni ver esta pantalla."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.contrato_conductual_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    contrato_conductual = contrato_conductual_db.obtener_por_paciente(patient_id)
    tiene_riesgo_suicida = bool(build_antecedentes_view(patient_id).get('riesgo_suicida'))
    if not contrato_conductual and not tiene_riesgo_suicida:
        flash('Este paciente no tiene marcado riesgo suicida en Antecedentes — el contrato conductual no aplica.', 'warning')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    terapeuta_a_cargo, _ = _datos_firma_profesional()

    return render_template(
        'psicologia/pacientes/contrato_conductual.html', paciente=paciente, patient_id=patient_id,
        contrato_conductual=contrato_conductual, terapeuta_a_cargo=terapeuta_a_cargo,
        tipo_documento_desc=TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación'),
    )


@psicologia_bp.route('/pacientes/<patient_id>/contrato-conductual/guardar', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def contrato_conductual_guardar(patient_id):
    """Guarda la firma del Contrato conductual (Anexo 14). La firma es la
    del PACIENTE (nombre/documento tomados de su identificación, igual
    que el consentimiento de adultos); el terapeuta a cargo se toma
    automáticamente de la sesión iniciada (_datos_firma_profesional()),
    nunca se escribe a mano. Se firma UNA SOLA VEZ por paciente — si ya
    tiene uno, se rechaza el guardado. Solo aplica a pacientes con riesgo
    suicida marcado en Antecedentes."""
    if contrato_conductual_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un contrato conductual firmado.', 'warning')
        return redirect(url_for('psicologia.contrato_conductual_paciente', patient_id=patient_id))

    if not build_antecedentes_view(patient_id).get('riesgo_suicida'):
        flash('Este paciente no tiene marcado riesgo suicida en Antecedentes — el contrato conductual no aplica.', 'warning')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.contrato_conductual_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    persona_aviso = (request.form.get('persona_aviso', '') or '').strip()
    contacto1_nombre = (request.form.get('contacto1_nombre', '') or '').strip()
    contacto1_telefono = (request.form.get('contacto1_telefono', '') or '').strip()
    contacto2_nombre = (request.form.get('contacto2_nombre', '') or '').strip()
    contacto2_telefono = (request.form.get('contacto2_telefono', '') or '').strip()
    recurso_adicional = (request.form.get('recurso_adicional', '') or '').strip()
    firma_imagen = (request.form.get('firma_imagen', '') or '').strip()

    errores = []
    if not persona_aviso:
        errores.append('Debe indicar a quién le avisará el paciente si tiene deseos de autolesionarse.')
    if not contacto1_nombre:
        errores.append('Debe diligenciar el nombre del contacto de respaldo 1.')
    elif not PatientValidator.validate_letters_only(contacto1_nombre):
        errores.append('El nombre del contacto de respaldo 1 solo debe contener letras (sin números).')
    if not contacto1_telefono:
        errores.append('Debe diligenciar el teléfono del contacto de respaldo 1.')
    elif not PatientValidator.validate_phone_digits(contacto1_telefono):
        errores.append('El teléfono del contacto de respaldo 1 debe contener solo números (7 a 15 dígitos).')
    if not contacto2_nombre:
        errores.append('Debe diligenciar el nombre del contacto de respaldo 2.')
    elif not PatientValidator.validate_letters_only(contacto2_nombre):
        errores.append('El nombre del contacto de respaldo 2 solo debe contener letras (sin números).')
    if not contacto2_telefono:
        errores.append('Debe diligenciar el teléfono del contacto de respaldo 2.')
    elif not PatientValidator.validate_phone_digits(contacto2_telefono):
        errores.append('El teléfono del contacto de respaldo 2 debe contener solo números (7 a 15 dígitos).')
    if not recurso_adicional:
        errores.append('Debe indicar con quién más se comunicará el paciente si no recibe ayuda pertinente.')
    if not firma_imagen:
        errores.append('El paciente debe dibujar su firma en el recuadro antes de guardar el contrato.')

    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.contrato_conductual_paciente', patient_id=patient_id))

    terapeuta_a_cargo, _ = _datos_firma_profesional()

    try:
        contrato_conductual_db.guardar(
            patient_id, paciente.get('numero_documento') or '', terapeuta_a_cargo, persona_aviso,
            contacto1_nombre, contacto1_telefono, contacto2_nombre, contacto2_telefono,
            recurso_adicional, firma_imagen, session.get('username', 'desconocido'),
        )
        AppLogger.log_patient_action(
            'GUARDAR_CONTRATO_CONDUCTUAL_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Contrato conductual guardado y firmado por el paciente.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.contrato_conductual_guardar')
        flash('No se pudo guardar el contrato. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.contrato_conductual_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/contrato-conductual/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def contrato_conductual_pdf_descarga(patient_id):
    """Descarga en PDF del contrato conductual ya firmado por el
    paciente."""
    contrato = contrato_conductual_db.obtener_por_paciente(patient_id)
    if not contrato:
        flash('Aún no se ha firmado un contrato conductual para este paciente.', 'danger')
        return redirect(url_for('psicologia.contrato_conductual_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.contrato_conductual_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_contrato_conductual(contrato, paciente)
    nombre_archivo = f"contrato_conductual_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/retiro-voluntario', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def retiro_voluntario_guardar(patient_id):
    """Guarda la firma del Retiro voluntario del proceso terapéutico
    (Anexo 2) — mismo patrón que consentimiento_informado_guardar:
    pantalla independiente, se firma UNA SOLA VEZ por paciente, la firma
    es la del PACIENTE, y no requiere verificación de correo/OTP aparte.
    El campo 'motivo' lo diligencia el profesional, según lo que reporta
    el paciente (no se autocompleta). Requiere que el paciente ya tenga
    un Consentimiento informado firmado — no tiene sentido registrar un
    retiro antes de haber consentido. El consentimiento informado
    anterior NO se elimina al registrar el retiro (pedido explícito de
    Psicología, 2026-10-08: debe conservarse para mantener el
    seguimiento del caso) — ambos registros coexisten para el mismo
    paciente."""
    if retiro_voluntario_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un retiro voluntario firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    if not consentimiento_informado_db.obtener_por_paciente(patient_id) and not consentimiento_informado_menor_db.obtener_por_paciente(patient_id):
        flash('Este paciente todavía no tiene un consentimiento informado firmado — no se puede registrar un retiro voluntario sin él.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    if edad_actual is not None and edad_actual < 18:
        flash('Este paciente es menor de edad — use el Retiro voluntario para menores de edad, más abajo.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    motivo = request.form.get('motivo', '').strip()
    if not motivo:
        flash('Debe diligenciar el motivo del retiro, según lo que reporte el paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('El paciente debe dibujar su firma en el recuadro antes de guardar el retiro voluntario.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    firmado_por_nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    try:
        retiro_voluntario_db.guardar(
            patient_id, paciente.get('numero_documento') or '', motivo,
            firmado_por_nombre, paciente.get('numero_documento') or '', firma_imagen,
            session.get('username', 'desconocido'),
        )
        AppLogger.log_patient_action(
            'GUARDAR_RETIRO_VOLUNTARIO_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Retiro voluntario guardado y firmado por el paciente.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_guardar')
        flash('No se pudo guardar el retiro voluntario. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/retiro-voluntario/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def retiro_voluntario_pdf_descarga(patient_id):
    """Descarga en PDF del retiro voluntario ya firmado por el paciente."""
    retiro = retiro_voluntario_db.obtener_por_paciente(patient_id)
    if not retiro:
        flash('Aún no se ha firmado un retiro voluntario para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_retiro_voluntario(retiro, paciente)
    nombre_archivo = f"retiro_voluntario_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/retiro-voluntario-menor', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def retiro_voluntario_menor_guardar(patient_id):
    """Guarda la firma del Retiro voluntario para pacientes menores de
    edad — mismo patrón que retiro_voluntario_guardar (adultos), adaptado
    igual que consentimiento_informado_menor_guardar adapta a
    consentimiento_informado_guardar: quien decide y firma es el
    ACOMPAÑANTE/representante legal, no el menor, y sus datos de
    identificación se diligencian a mano en este mismo paso. Requiere que
    el paciente ya tenga un Consentimiento informado firmado (adultos o
    menores). El consentimiento informado anterior NO se elimina al
    registrar el retiro (pedido explícito de Psicología, 2026-10-08:
    debe conservarse para mantener el seguimiento del caso) — mismo
    criterio que retiro_voluntario_guardar (adultos); este caso de
    menores se corrigió aparte porque tenía su propia llamada de
    eliminación, independiente de la de adultos."""
    if retiro_voluntario_menor_db.obtener_por_paciente(patient_id):
        flash('Este paciente ya tiene un retiro voluntario (menor de edad) firmado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    if not consentimiento_informado_db.obtener_por_paciente(patient_id) and not consentimiento_informado_menor_db.obtener_por_paciente(patient_id):
        flash('Este paciente todavía no tiene un consentimiento informado firmado — no se puede registrar un retiro voluntario sin él.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_menor_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    edad_actual = _edad_actual(paciente.get('fecha_nacimiento'))
    if edad_actual is None or edad_actual >= 18:
        flash('Este paciente no es menor de edad — use el Retiro voluntario de adultos, más arriba.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    motivo = (request.form.get('motivo', '') or '').strip()
    nombre_acompanante = (request.form.get('nombre_acompanante', '') or '').strip()
    tipo_documento_acompanante = request.form.get('tipo_documento_acompanante', '')
    numero_documento_acompanante = (request.form.get('numero_documento_acompanante', '') or '').strip()
    lugar_expedicion_texto = (request.form.get('lugar_expedicion_acompanante', '') or '').strip()
    firma_imagen = (request.form.get('firma_imagen', '') or '').strip()

    errores = []
    if not motivo:
        errores.append('Debe diligenciar el motivo del retiro, según lo que reporte el acompañante.')
    if not nombre_acompanante:
        errores.append('Debe diligenciar el nombre del acompañante/representante legal.')
    if tipo_documento_acompanante not in {'CC', 'CE', 'PA', 'TI', 'PPT', 'AS'}:
        errores.append('Seleccione un tipo de documento válido para el acompañante.')
    if not numero_documento_acompanante:
        errores.append('Debe diligenciar el número de documento del acompañante.')
    codigo_lugar = resolver_municipio(catalogos['municipios'], lugar_expedicion_texto) if lugar_expedicion_texto else None
    if not lugar_expedicion_texto or not codigo_lugar:
        errores.append('Seleccione un lugar de expedición válido de la lista (escriba y elija una opción) para el acompañante.')
    if not firma_imagen:
        errores.append('El acompañante debe dibujar su firma en el recuadro antes de guardar el retiro voluntario.')

    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        retiro_voluntario_menor_db.guardar(
            patient_id, paciente.get('numero_documento') or '', motivo,
            nombre_acompanante, tipo_documento_acompanante, numero_documento_acompanante,
            lugar_expedicion_texto, firma_imagen, session.get('username', 'desconocido'),
        )
        AppLogger.log_patient_action(
            'GUARDAR_RETIRO_VOLUNTARIO_MENOR_PSICOLOGIA', patient_id, request.remote_addr,
            registrar_auditoria=True,
        )
        flash('Retiro voluntario (menor de edad) guardado y firmado por el acompañante.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_menor_guardar')
        flash('No se pudo guardar el retiro voluntario. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/retiro-voluntario-menor/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def retiro_voluntario_menor_pdf_descarga(patient_id):
    """Descarga en PDF del retiro voluntario (menor de edad) ya firmado
    por el acompañante."""
    retiro = retiro_voluntario_menor_db.obtener_por_paciente(patient_id)
    if not retiro:
        flash('Aún no se ha firmado un retiro voluntario (menor de edad) para este paciente.', 'danger')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.retiro_voluntario_menor_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_retiro_voluntario_menor(retiro, paciente)
    nombre_archivo = f"retiro_voluntario_menor_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/certificado-proceso', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_posgrado')
def certificado_proceso_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Certificado de proceso terapéutico de
    esta consulta — el formulario se diligencia directamente en la
    pantalla de la consulta (ver consulta_detalle); esta ruta solo
    procesa el guardado y vuelve a esa misma pantalla. La descripción
    general, la identificación del paciente y el número de sesión se
    calculan automáticamente; solo los hallazgos y los 6 bloques de
    contenido los diligencia el profesional. La firma se captura
    automáticamente al guardar (nombre/documento del profesional
    autenticado + fecha/hora). Solo se puede diligenciar una vez por
    consulta: si ya existe, se rechaza el guardado (ver comentario en
    consulta_detalle) — para corregirlo hay que abrir una nueva consulta,
    no sobrescribir el ya guardado."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'certificado_proceso_terapeutico', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if certificado_proceso_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.certificado_proceso_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el certificado.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    primera_consulta = consultas_db.obtener_primera_consulta(patient_id)
    datos = {
        'fecha_inicio_proceso': primera_consulta['fecha_consulta'].date() if primera_consulta and not isinstance(primera_consulta['fecha_consulta'], str) else None,
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'hallazgos': request.form.get('hallazgos', '').strip(),
        'antecedentes': request.form.get('antecedentes', '').strip(),
        'descripcion_problematica': request.form.get('descripcion_problematica', '').strip(),
        'estado_actual': request.form.get('estado_actual', '').strip(),
        'estrategias_resultados': request.form.get('estrategias_resultados', '').strip(),
        'conclusiones': request.form.get('conclusiones', '').strip(),
        'recomendaciones': request.form.get('recomendaciones', '').strip(),
        'solicitado_por': request.form.get('solicitado_por', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        certificado_proceso_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'certificado_proceso_terapeutico')
        AppLogger.log_patient_action(
            'GUARDAR_CERTIFICADO_PROCESO_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Certificado de proceso terapéutico revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'certificado_proceso_terapeutico', referencia_id=consulta_id)
            flash('Certificado de proceso terapéutico guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.certificado_proceso_guardar')
        flash('No se pudo guardar el certificado. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/certificado-proceso/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def certificado_proceso_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del certificado ya guardado para esta consulta."""
    certificado = certificado_proceso_db.obtener_por_consulta(consulta_id)
    if not certificado or certificado['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un certificado para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.certificado_proceso_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_certificado_proceso(certificado, paciente)
    nombre_archivo = f"certificado_proceso_{paciente.get('numero_documento') or patient_id}_sesion{certificado['numero_sesion']}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/remision', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_posgrado')
def remision_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Formato de remisión de esta consulta —
    mismo patrón que certificado_proceso_guardar: se diligencia en la
    pantalla de la consulta, la identificación del paciente y la edad se
    calculan solas, y la firma se captura automáticamente al guardar. Solo
    se puede diligenciar una vez por consulta: si ya existe, se rechaza el
    guardado — para corregirlo hay que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'formato_remision', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if remision_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.remision_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar la remisión.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    datos = {
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'especialidad_remitida': request.form.get('especialidad_remitida', '').strip(),
        'motivo_remision': request.form.get('motivo_remision', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        remision_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'formato_remision')
        AppLogger.log_patient_action(
            'GUARDAR_REMISION_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Formato de remisión revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'formato_remision', referencia_id=consulta_id)
            flash('Formato de remisión guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.remision_guardar')
        flash('No se pudo guardar la remisión. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/remision/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def remision_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF de la remisión ya guardada para esta consulta."""
    remision = remision_db.obtener_por_consulta(consulta_id)
    if not remision or remision['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado una remisión para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.remision_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_remision(remision, paciente)
    nombre_archivo = f"remision_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/reporte-sesion', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def reporte_sesion_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Reporte de sesión / evolución clínica
    de esta consulta — mismo patrón que certificado_proceso_guardar. El
    número de sesión se calcula igual que en el Certificado de proceso
    terapéutico (comparten el mismo conteo, para que coincidan en una
    misma consulta); la fecha y hora de sesión se toman de la fecha de
    la propia consulta, no del momento de guardar. Solo se puede
    diligenciar una vez por consulta: si ya existe, se rechaza el
    guardado — para corregirlo hay que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'reporte_sesion_evolucion', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if reporte_sesion_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.reporte_sesion_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el reporte de sesión.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    certificado = certificado_proceso_db.obtener_por_consulta(consulta_id)
    numero_sesion = (
        certificado['numero_sesion'] if certificado
        else certificado_proceso_db.contar_certificados_paciente(patient_id, excluir_consulta_id=consulta_id) + 1
    )
    fecha_consulta = consulta['fecha_consulta']

    datos = {
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'numero_sesion': numero_sesion,
        'fecha_sesion': fecha_consulta.date() if not isinstance(fecha_consulta, str) else fecha_consulta[:10],
        'hora_sesion': fecha_consulta.time() if not isinstance(fecha_consulta, str) else None,
        'objetivos_generales_tratamiento': request.form.get('objetivos_generales_tratamiento', '').strip(),
        'estado_proceso': request.form.get('estado_proceso', '').strip(),
        'estado_proceso_cual': request.form.get('estado_proceso_cual', '').strip(),
        'codigo_cups': request.form.get('codigo_cups', '').strip(),
        'objetivo_sesion': request.form.get('objetivo_sesion', '').strip(),
        'procedimiento_realizado': request.form.get('procedimiento_realizado', '').strip(),
        'desarrollo_sesion': request.form.get('desarrollo_sesion', '').strip(),
        'evolucion_caso': request.form.get('evolucion_caso', '').strip(),
        'compromisos_tareas': request.form.get('compromisos_tareas', '').strip(),
        'otras_observaciones': request.form.get('otras_observaciones', '').strip(),
        'responsable_atencion': request.form.get('responsable_atencion', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        reporte_sesion_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'reporte_sesion_evolucion')
        AppLogger.log_patient_action(
            'GUARDAR_REPORTE_SESION_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Reporte de sesión / evolución clínica revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'reporte_sesion_evolucion', referencia_id=consulta_id)
            flash('Reporte de sesión / evolución clínica guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.reporte_sesion_guardar')
        flash('No se pudo guardar el reporte de sesión. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/reporte-sesion/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def reporte_sesion_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del reporte de sesión ya guardado para esta consulta."""
    reporte_sesion = reporte_sesion_db.obtener_por_consulta(consulta_id)
    if not reporte_sesion or reporte_sesion['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un reporte de sesión para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.reporte_sesion_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_reporte_sesion(reporte_sesion, paciente)
    nombre_archivo = f"reporte_sesion_{paciente.get('numero_documento') or patient_id}_sesion{reporte_sesion.get('numero_sesion') or ''}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/cierre-caso', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def cierre_caso_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Cierre de caso de esta consulta —
    mismo patrón que certificado_proceso_guardar y reporte_sesion_guardar.
    A diferencia de los otros anexos, el número de sesiones atendidas y las
    fechas de primera y última sesión las diligencia el profesional a mano,
    en vez de calcularse solas. Solo se puede diligenciar una vez por
    consulta: si ya existe, se rechaza el guardado — para corregirlo hay
    que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    if cierre_caso_db.obtener_por_consulta(consulta_id):
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.cierre_caso_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el cierre de caso.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    numero_sesiones_atendidas = request.form.get('numero_sesiones_atendidas', '').strip()

    datos = {
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'numero_sesiones_atendidas': int(numero_sesiones_atendidas) if numero_sesiones_atendidas.isdigit() else None,
        'fecha_primera_sesion': request.form.get('fecha_primera_sesion', '').strip() or None,
        'fecha_ultima_sesion': request.form.get('fecha_ultima_sesion', '').strip() or None,
        'necesidades_identificadas': request.form.get('necesidades_identificadas', '').strip(),
        'necesidades_abordadas': request.form.get('necesidades_abordadas', '').strip(),
        'procedimientos_intervencion': request.form.get('procedimientos_intervencion', '').strip(),
        'razon_cierre': request.form.get('razon_cierre', '').strip(),
        'consideraciones_recaidas': request.form.get('consideraciones_recaidas', '').strip(),
        'otras_observaciones': request.form.get('otras_observaciones', '').strip(),
        'responsable_atencion': request.form.get('responsable_atencion', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        cierre_caso_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'cierre_caso')
        AppLogger.log_patient_action(
            'GUARDAR_CIERRE_CASO_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        flash('Cierre de caso guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.cierre_caso_guardar')
        flash('No se pudo guardar el cierre de caso. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/cierre-caso/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def cierre_caso_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del cierre de caso ya guardado para esta consulta."""
    cierre_caso = cierre_caso_db.obtener_por_consulta(consulta_id)
    if not cierre_caso or cierre_caso['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un cierre de caso para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.cierre_caso_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_cierre_caso(cierre_caso, paciente)
    nombre_archivo = f"cierre_caso_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/desercion-terapia', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_posgrado')
def desercion_terapia_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) la Deserción de terapia de esta consulta —
    mismo patrón que cierre_caso_guardar. El número de sesiones atendidas y
    las fechas de primera y última sesión las diligencia el profesional a
    mano, igual que en Cierre de caso. Solo se puede diligenciar una vez
    por consulta: si ya existe, se rechaza el guardado — para corregirlo
    hay que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'desercion_terapia', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if desercion_terapia_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.desercion_terapia_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar la deserción de terapia.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    numero_sesiones_atendidas = request.form.get('numero_sesiones_atendidas', '').strip()

    datos = {
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'numero_sesiones_atendidas': int(numero_sesiones_atendidas) if numero_sesiones_atendidas.isdigit() else None,
        'fecha_primera_sesion': request.form.get('fecha_primera_sesion', '').strip() or None,
        'fecha_ultima_sesion': request.form.get('fecha_ultima_sesion', '').strip() or None,
        'necesidades_identificadas': request.form.get('necesidades_identificadas', '').strip(),
        'necesidades_abordadas': request.form.get('necesidades_abordadas', '').strip(),
        'procedimientos_evaluacion_intervencion': request.form.get('procedimientos_evaluacion_intervencion', '').strip(),
        'motivo_desercion': request.form.get('motivo_desercion', '').strip(),
        'intento_reincorporacion': request.form.get('intento_reincorporacion', '').strip(),
        'actividades_reincorporacion_cuales': request.form.get('actividades_reincorporacion_cuales', '').strip(),
        'otras_observaciones': request.form.get('otras_observaciones', '').strip(),
        'responsable_atencion': request.form.get('responsable_atencion', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        desercion_terapia_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'desercion_terapia')
        AppLogger.log_patient_action(
            'GUARDAR_DESERCION_TERAPIA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Deserción de terapia revisada, corregida y aprobada.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'desercion_terapia', referencia_id=consulta_id)
            flash('Deserción de terapia guardada y firmada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.desercion_terapia_guardar')
        flash('No se pudo guardar la deserción de terapia. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/desercion-terapia/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_posgrado')
def desercion_terapia_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF de la deserción de terapia ya guardada para esta consulta."""
    desercion_terapia = desercion_terapia_db.obtener_por_consulta(consulta_id)
    if not desercion_terapia or desercion_terapia['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado una deserción de terapia para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.desercion_terapia_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_desercion_terapia(desercion_terapia, paciente)
    nombre_archivo = f"desercion_terapia_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/ampliacion-psicodinamica', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def ampliacion_psicodinamica_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) la Ampliación desde la teoría psicodinámica
    de esta consulta. A diferencia de todos los demás anexos, este NO
    pertenece al formato oficial de la historia clínica ni requiere firma
    del profesional — es opcional, a criterio del profesional supervisor
    (ver ANEXOS_DISPONIBLES). Solo se puede diligenciar una vez por
    consulta: si ya existe, se rechaza el guardado — para corregirlo hay
    que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'ampliacion_psicodinamica', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if ampliacion_psicodinamica_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.ampliacion_psicodinamica_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar la ampliación psicodinámica.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    datos = {
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'vinculo_apego_calidad': request.form.get('vinculo_apego_calidad', '').strip(),
        'tipo_apego': request.form.get('tipo_apego', '').strip(),
        'tipo_apego_evidencia': request.form.get('tipo_apego_evidencia', '').strip(),
        'separaciones_perdidas_tempranas': request.form.get('separaciones_perdidas_tempranas', '').strip(),
        'escena_familiar_hermanos': request.form.get('escena_familiar_hermanos', '').strip(),
        'escena_familiar_mitos': request.form.get('escena_familiar_mitos', '').strip(),
        'escena_familiar_patrones_transgeneracionales': request.form.get('escena_familiar_patrones_transgeneracionales', '').strip(),
        'duelos_perdidas_significativas': request.form.get('duelos_perdidas_significativas', '').strip(),
        'duelos_elaboracion': request.form.get('duelos_elaboracion', '').strip(),
        'mecanismos_defensa': ','.join(request.form.getlist('mecanismos_defensa')),
        'mecanismos_defensa_observaciones': request.form.get('mecanismos_defensa_observaciones', '').strip(),
        'mentalizacion_reconocer_propios': request.form.get('mentalizacion_reconocer_propios', '').strip(),
        'mentalizacion_atribuir_demas': request.form.get('mentalizacion_atribuir_demas', '').strip(),
        'funcion_reflexiva_nivel': request.form.get('funcion_reflexiva_nivel', '').strip(),
        'funcion_reflexiva_justificacion': request.form.get('funcion_reflexiva_justificacion', '').strip(),
        'organizacion_caracter': request.form.get('organizacion_caracter', '').strip(),
        'organizacion_caracter_otro_texto': request.form.get('organizacion_caracter_otro_texto', '').strip(),
        'organizacion_caracter_evidencia': request.form.get('organizacion_caracter_evidencia', '').strip(),
        'self_estabilidad_autoestima': request.form.get('self_estabilidad_autoestima', '').strip(),
        'self_necesidad_reconocimiento': request.form.get('self_necesidad_reconocimiento', '').strip(),
        'self_autorregulacion_emocional': request.form.get('self_autorregulacion_emocional', '').strip(),
        'resistencia_ello_satisfaccion': request.form.get('resistencia_ello_satisfaccion', '').strip(),
        'resistencia_yo_ganancias': request.form.get('resistencia_yo_ganancias', '').strip(),
        'resistencia_ello_autocastigo': request.form.get('resistencia_ello_autocastigo', '').strip(),
        'encuadre_propuesto': request.form.get('encuadre_propuesto', '').strip(),
        'frecuencia_propuesta': request.form.get('frecuencia_propuesta', '').strip(),
        'duracion_estimada': request.form.get('duracion_estimada', '').strip(),
    }

    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        ampliacion_psicodinamica_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'ampliacion_psicodinamica')
        AppLogger.log_patient_action(
            'GUARDAR_AMPLIACION_PSICODINAMICA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Ampliación desde la teoría psicodinámica revisada, corregida y aprobada.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'ampliacion_psicodinamica', referencia_id=consulta_id)
            flash('Ampliación desde la teoría psicodinámica guardada y firmada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.ampliacion_psicodinamica_guardar')
        flash('No se pudo guardar la ampliación psicodinámica. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/ampliacion-psicodinamica/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def ampliacion_psicodinamica_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF de la ampliación psicodinámica ya guardada para esta consulta."""
    ampliacion_psicodinamica = ampliacion_psicodinamica_db.obtener_por_consulta(consulta_id)
    if not ampliacion_psicodinamica or ampliacion_psicodinamica['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado una ampliación psicodinámica para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.ampliacion_psicodinamica_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_ampliacion_psicodinamica(ampliacion_psicodinamica, paciente)
    nombre_archivo = f"ampliacion_psicodinamica_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


INFORME_PRUEBAS_TAMANO_MAXIMO = 15 * 1024 * 1024  # 15 MB, mismo límite que Pagos y facturación

INFORME_PRUEBAS_FIRMAS_ARCHIVO = {
    b'%PDF-': 'application/pdf',
    b'\xff\xd8\xff': 'image/jpeg',
    b'\x89PNG\r\n\x1a\n': 'image/png',
}


def _leer_archivo_prueba_subido(archivo):
    """Valida la prueba digitalizada/escaneada subida en el <input
    type="file"> del Informe de aplicación de pruebas psicológicas: debe
    ser un PDF o una imagen JPEG/PNG real (verificado por los primeros
    bytes del archivo, no solo por su extensión) y no superar el tamaño
    máximo — mismo criterio que _leer_pdf_subido (Pagos y facturación),
    extendido a imágenes. Devuelve (contenido_base64, nombre_archivo,
    error); contenido_base64 es None si `archivo` viene vacío (no se
    seleccionó nada) o si hay un error."""
    if not archivo or not archivo.filename:
        return None, None, None

    nombre_archivo = archivo.filename
    contenido = archivo.read()

    tipo_mime = None
    for firma, mime in INFORME_PRUEBAS_FIRMAS_ARCHIVO.items():
        if contenido.startswith(firma):
            tipo_mime = mime
            break
    if not tipo_mime:
        return None, None, f'"{nombre_archivo}" debe ser un PDF o una imagen (JPG/PNG) válida.'
    if len(contenido) > INFORME_PRUEBAS_TAMANO_MAXIMO:
        return None, None, f'"{nombre_archivo}" supera el tamaño máximo permitido (15 MB).'

    contenido_base64 = f'data:{tipo_mime};base64,' + base64.b64encode(contenido).decode('ascii')
    return contenido_base64, nombre_archivo, None


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-pruebas-psicologicas', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def informe_pruebas_psicologicas_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Informe de aplicación de pruebas
    psicológicas de esta consulta (Anexo 15) — mismo patrón de firma
    auto-capturada y revisión del supervisor que Ampliación psicodinámica.
    Solo se puede diligenciar una vez por consulta: si ya existe, se
    rechaza el guardado (salvo que un supervisor esté corrigiendo uno
    pendiente de revisión) — para corregirlo de otra forma hay que abrir
    una nueva consulta. El archivo adjunto (prueba digitalizada/escaneada)
    es opcional."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'informe_pruebas_psicologicas', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if informe_pruebas_psicologicas_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_pruebas_psicologicas_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el informe.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='informe_pruebas_psicologicas'))

    archivo_b64, archivo_nombre, error_archivo = _leer_archivo_prueba_subido(request.files.get('archivo_prueba'))
    if error_archivo:
        flash(error_archivo, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='informe_pruebas_psicologicas'))

    evaluador, _ = _datos_firma_profesional()
    datos = {
        'fecha_aplicacion': request.form.get('fecha_aplicacion', '').strip() or None,
        'hora_sesion': request.form.get('hora_sesion', '').strip(),
        'evaluador': evaluador,
        'motivo_consulta': request.form.get('motivo_consulta', '').strip(),
        'descripcion_prueba': request.form.get('descripcion_prueba', '').strip(),
        'resultados': request.form.get('resultados', '').strip(),
        'interpretacion_resultados': request.form.get('interpretacion_resultados', '').strip(),
        'conclusiones_recomendaciones': request.form.get('conclusiones_recomendaciones', '').strip(),
    }
    errores = []
    if not datos['fecha_aplicacion']:
        errores.append('Debe indicar la fecha de aplicación.')
    for campo, etiqueta in [
        ('motivo_consulta', 'Motivo de consulta'), ('descripcion_prueba', 'Descripción de la prueba'),
        ('resultados', 'Resultados'), ('interpretacion_resultados', 'Interpretación de resultados'),
        ('conclusiones_recomendaciones', 'Conclusiones y recomendaciones'),
    ]:
        if not datos[campo]:
            errores.append(f'Debe diligenciar: "{etiqueta}".')
    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='informe_pruebas_psicologicas'))

    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        informe_pruebas_psicologicas_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            archivo_b64, archivo_nombre, firmado_por_nombre, firmado_por_documento, firma_imagen,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'informe_pruebas_psicologicas')
        AppLogger.log_patient_action(
            'GUARDAR_INFORME_PRUEBAS_PSICOLOGICAS_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Informe de aplicación de pruebas psicológicas revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'informe_pruebas_psicologicas', referencia_id=consulta_id)
            flash('Informe de aplicación de pruebas psicológicas guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_pruebas_psicologicas_guardar')
        flash('No se pudo guardar el informe. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-pruebas-psicologicas/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def informe_pruebas_psicologicas_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del informe de aplicación de pruebas psicológicas
    ya guardado para esta consulta (sin el archivo adjunto — ver
    informe_pruebas_psicologicas_archivo_descarga para eso)."""
    informe = informe_pruebas_psicologicas_db.obtener_por_consulta(consulta_id)
    if not informe or informe['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un informe de pruebas psicológicas para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_pruebas_psicologicas_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_informe_pruebas_psicologicas(informe, paciente)
    nombre_archivo = f"informe_pruebas_psicologicas_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-pruebas-psicologicas/archivo')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def informe_pruebas_psicologicas_archivo_descarga(patient_id, consulta_id):
    """Descarga la prueba digitalizada/escaneada adjunta al informe (PDF o
    imagen), decodificada de la data URL en base64 — mismo patrón que
    Pagos y facturación."""
    informe = informe_pruebas_psicologicas_db.obtener_por_consulta(consulta_id)
    if not informe or informe['fhir_patient_id'] != patient_id or not informe.get('archivo_prueba'):
        flash('Aún no se ha adjuntado una prueba digitalizada/escaneada para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    data_url = informe['archivo_prueba']
    encabezado, contenido_base64 = data_url.split(',', 1) if ',' in data_url else ('', data_url)
    mimetype = encabezado.split(';')[0].replace('data:', '') or 'application/octet-stream'
    buffer = BytesIO(base64.b64decode(contenido_base64))
    nombre_archivo = informe.get('archivo_prueba_nombre') or 'prueba_adjunta'
    return send_file(buffer, mimetype=mimetype, as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/plan-tratamiento', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def plan_tratamiento_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Plan de tratamiento de esta consulta
    (Anexo 16) — mismo patrón de firma auto-capturada y revisión del
    supervisor que Ampliación psicodinámica e Informe de aplicación de
    pruebas psicológicas. La Impresión diagnóstica (DSM-V, CIE-11, OPD-2)
    no se diligencia ni se guarda aquí — se lee en vivo de la Impresión
    diagnóstica oficial del paciente al mostrar/descargar este anexo. Solo
    se puede diligenciar una vez por consulta: si ya existe, se rechaza el
    guardado (salvo que un supervisor esté corrigiendo uno pendiente de
    revisión) — para corregirlo de otra forma hay que abrir una nueva
    consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'plan_tratamiento', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if plan_tratamiento_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_tratamiento_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el plan de tratamiento.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='plan_tratamiento'))

    datos = {
        'motivo_consulta': request.form.get('motivo_consulta', '').strip(),
        'descriptores_problema': request.form.get('descriptores_problema', '').strip(),
        'hipotesis_adquisicion': request.form.get('hipotesis_adquisicion', '').strip(),
        'hipotesis_mantenimiento': request.form.get('hipotesis_mantenimiento', '').strip(),
        'objetivo_general': request.form.get('objetivo_general', '').strip(),
        'objetivos_especificos': request.form.get('objetivos_especificos', '').strip(),
        'intervenciones_evidencia': request.form.get('intervenciones_evidencia', '').strip(),
        'indicadores_progreso': request.form.get('indicadores_progreso', '').strip(),
    }
    etiquetas = {
        'motivo_consulta': 'Motivo de consulta', 'descriptores_problema': 'Descriptores del problema',
        'hipotesis_adquisicion': 'Hipótesis de adquisición', 'hipotesis_mantenimiento': 'Hipótesis de mantenimiento',
        'objetivo_general': 'Objetivo general', 'objetivos_especificos': 'Objetivos específicos',
        'intervenciones_evidencia': 'Intervenciones basadas en evidencia a aplicar',
        'indicadores_progreso': 'Indicadores de progreso',
    }
    errores = [f'Debe diligenciar: "{etiqueta}".' for campo, etiqueta in etiquetas.items() if not datos[campo]]
    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='plan_tratamiento'))

    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        plan_tratamiento_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'plan_tratamiento')
        AppLogger.log_patient_action(
            'GUARDAR_PLAN_TRATAMIENTO_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Plan de tratamiento revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'plan_tratamiento', referencia_id=consulta_id)
            flash('Plan de tratamiento guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_tratamiento_guardar')
        flash('No se pudo guardar el plan de tratamiento. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/plan-tratamiento/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def plan_tratamiento_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del plan de tratamiento ya guardado para esta
    consulta, con la Impresión diagnóstica leída en vivo de la historia
    clínica del paciente."""
    plan = plan_tratamiento_db.obtener_por_consulta(consulta_id)
    if not plan or plan['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un plan de tratamiento para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_tratamiento_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    vista_diagnostica = build_impresion_diagnostica_view(patient_id)
    buffer = generar_pdf_plan_tratamiento(plan, paciente, vista_diagnostica)
    nombre_archivo = f"plan_tratamiento_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/planeacion-sesion', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def planeacion_sesion_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) la Planeación de sesión de esta consulta
    (Anexo 17) — mismo patrón que Informe psicológico: el número de
    sesión se calcula una sola vez (contando planeaciones anteriores del
    paciente en otras consultas) y se conserva en ediciones posteriores;
    la fecha de sesión se toma de la propia consulta. Firma
    auto-capturada con revisión del supervisor si lo diligencia un
    estudiante. Solo se puede diligenciar una vez por consulta: si ya
    existe, se rechaza el guardado (salvo que un supervisor esté
    corrigiendo uno pendiente de revisión)."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'planeacion_sesion', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if planeacion_sesion_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.planeacion_sesion_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar la planeación de sesión.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='planeacion_sesion'))

    fecha_consulta = consulta['fecha_consulta']
    datos = {
        'fecha_sesion': fecha_consulta.date() if not isinstance(fecha_consulta, str) else fecha_consulta[:10],
        'objetivo': request.form.get('objetivo', '').strip(),
        'temas_trabajar': request.form.get('temas_trabajar', '').strip(),
        'actividades_terapeuticas': request.form.get('actividades_terapeuticas', '').strip(),
        'tareas_fuera_sesion': request.form.get('tareas_fuera_sesion', '').strip(),
        'observaciones': request.form.get('observaciones', '').strip(),
    }
    etiquetas = {
        'objetivo': 'Objetivo', 'temas_trabajar': 'Temas a trabajar',
        'actividades_terapeuticas': 'Actividades terapéuticas',
        'tareas_fuera_sesion': 'Tareas o actividades fuera de sesión', 'observaciones': 'Observaciones',
    }
    errores = [f'Debe diligenciar: "{etiqueta}".' for campo, etiqueta in etiquetas.items() if not datos[campo]]
    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='planeacion_sesion'))

    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        planeacion_sesion_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'planeacion_sesion')
        AppLogger.log_patient_action(
            'GUARDAR_PLANEACION_SESION_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Planeación de sesión revisada, corregida y aprobada.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'planeacion_sesion', referencia_id=consulta_id)
            flash('Planeación de sesión guardada y firmada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.planeacion_sesion_guardar')
        flash('No se pudo guardar la planeación de sesión. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/planeacion-sesion/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def planeacion_sesion_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF de la planeación de sesión ya guardada para esta
    consulta."""
    planeacion = planeacion_sesion_db.obtener_por_consulta(consulta_id)
    if not planeacion or planeacion['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado una planeación de sesión para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.planeacion_sesion_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_planeacion_sesion(planeacion, paciente)
    nombre_archivo = f"planeacion_sesion_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/plan-prevencion-recaida', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def plan_prevencion_recaida_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Formato plan de prevención de recaída
    de esta consulta (Anexo 18) — mismo patrón que Plan de tratamiento:
    firma auto-capturada con revisión del supervisor si lo diligencia un
    estudiante. De la Red de apoyo (4 personas), solo la primera es
    obligatoria. Solo se puede diligenciar una vez por consulta: si ya
    existe, se rechaza el guardado (salvo que un supervisor esté
    corrigiendo uno pendiente de revisión)."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'plan_prevencion_recaida', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if plan_prevencion_recaida_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_prevencion_recaida_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el plan de prevención de recaída.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='plan_prevencion_recaida'))

    datos = {
        'fecha_realizacion': request.form.get('fecha_realizacion', '').strip() or None,
        'fecha_explicacion': request.form.get('fecha_explicacion', '').strip() or None,
        'estrategias_afrontamiento': request.form.get('estrategias_afrontamiento', '').strip(),
        'persona1': request.form.get('persona1', '').strip(),
        'persona2': request.form.get('persona2', '').strip(),
        'persona3': request.form.get('persona3', '').strip(),
        'persona4': request.form.get('persona4', '').strip(),
        'consecuencias_recaida_vida': request.form.get('consecuencias_recaida_vida', '').strip(),
        'resultados_mantener_equilibrio': request.form.get('resultados_mantener_equilibrio', '').strip(),
        'plan1_situacion_riesgo': request.form.get('plan1_situacion_riesgo', '').strip(),
        'plan1_plan_inmediato': request.form.get('plan1_plan_inmediato', '').strip(),
        'plan1_plan_radical': request.form.get('plan1_plan_radical', '').strip(),
        'plan2_situacion_riesgo': request.form.get('plan2_situacion_riesgo', '').strip(),
        'plan2_plan_inmediato': request.form.get('plan2_plan_inmediato', '').strip(),
        'plan2_plan_radical': request.form.get('plan2_plan_radical', '').strip(),
        'recomendaciones_evitar_recaida': request.form.get('recomendaciones_evitar_recaida', '').strip(),
    }
    etiquetas = {
        'estrategias_afrontamiento': 'Estrategias de afrontamiento', 'persona1': 'Red de apoyo — Persona 1',
        'consecuencias_recaida_vida': 'Consecuencias de una recaída en tu vida',
        'resultados_mantener_equilibrio': 'Resultados de mantener el estado de equilibrio actual',
        'plan1_situacion_riesgo': 'Plan de acción inmediata — Situación de riesgo',
        'plan1_plan_inmediato': 'Plan de acción inmediata — Plan inmediato',
        'plan1_plan_radical': 'Plan de acción inmediata — Plan radical',
        'plan2_situacion_riesgo': 'Segundo plan de acción inmediata — Situación de riesgo',
        'plan2_plan_inmediato': 'Segundo plan de acción inmediata — Plan inmediato',
        'plan2_plan_radical': 'Segundo plan de acción inmediata — Plan radical',
        'recomendaciones_evitar_recaida': 'Recomendaciones para evitar la recaída',
    }
    errores = [f'Debe diligenciar: "{etiqueta}".' for campo, etiqueta in etiquetas.items() if not datos[campo]]
    if not datos['fecha_realizacion']:
        errores.append('Debe indicar la fecha de realización del plan.')
    if not datos['fecha_explicacion']:
        errores.append('Debe indicar la fecha de explicación del plan al paciente.')
    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='plan_prevencion_recaida'))

    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        plan_prevencion_recaida_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'plan_prevencion_recaida')
        AppLogger.log_patient_action(
            'GUARDAR_PLAN_PREVENCION_RECAIDA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Formato plan de prevención de recaída revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'plan_prevencion_recaida', referencia_id=consulta_id)
            flash('Formato plan de prevención de recaída guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_prevencion_recaida_guardar')
        flash('No se pudo guardar el plan de prevención de recaída. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/plan-prevencion-recaida/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def plan_prevencion_recaida_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del plan de prevención de recaída ya guardado para
    esta consulta."""
    plan = plan_prevencion_recaida_db.obtener_por_consulta(consulta_id)
    if not plan or plan['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un plan de prevención de recaída para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.plan_prevencion_recaida_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_plan_prevencion_recaida(plan, paciente)
    nombre_archivo = f"plan_prevencion_recaida_{paciente.get('numero_documento') or patient_id}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


PAGOS_FACTURACION_TAMANO_MAXIMO = 15 * 1024 * 1024  # 15 MB por archivo


def _leer_pdf_subido(archivo):
    """Valida un archivo subido en un <input type="file"> (factura o
    comprobante de pago): debe ser un PDF real (por extensión y por los
    primeros bytes del archivo, %PDF-) y no superar el tamaño máximo.
    Devuelve (contenido_base64, nombre_archivo, error) — contenido_base64
    es None si `archivo` viene vacío (el usuario no seleccionó nada para
    ese campo) o si hay un error."""
    if not archivo or not archivo.filename:
        return None, None, None

    nombre_archivo = archivo.filename
    if not nombre_archivo.lower().endswith('.pdf'):
        return None, None, f'"{nombre_archivo}" no es un archivo PDF.'

    contenido = archivo.read()
    if not contenido.startswith(b'%PDF-'):
        return None, None, f'"{nombre_archivo}" no parece ser un PDF válido.'
    if len(contenido) > PAGOS_FACTURACION_TAMANO_MAXIMO:
        return None, None, f'"{nombre_archivo}" supera el tamaño máximo permitido (15 MB).'

    contenido_base64 = 'data:application/pdf;base64,' + base64.b64encode(contenido).decode('ascii')
    return contenido_base64, nombre_archivo, None


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/pagos-facturacion', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def pagos_facturacion_guardar(patient_id, consulta_id):
    """Sube o reemplaza la factura y/o el comprobante de pago (PDF) de
    esta consulta (ver ANEXOS_DISPONIBLES, 'opcional': True — no
    pertenece al formato oficial de la historia clínica). A diferencia de
    todos los demás anexos, este NO se bloquea después de guardarse una
    vez: cada archivo se puede volver a subir para reemplazar al
    anterior, y se puede diligenciar uno sin el otro (ver
    services/pagos_facturacion_db.py)."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        numero_documento = patient['identifier'][0]['value']
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.pagos_facturacion_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    factura_b64, factura_nombre, error_factura = _leer_pdf_subido(request.files.get('factura_pdf'))
    pago_b64, pago_nombre, error_pago = _leer_pdf_subido(request.files.get('pago_pdf'))

    errores = [e for e in (error_factura, error_pago) if e]
    if errores:
        for err in errores:
            flash(err, 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='pagos_facturacion'))

    if not factura_b64 and not pago_b64:
        flash('Seleccione al menos un archivo (factura o comprobante de pago) antes de guardar.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='pagos_facturacion'))

    try:
        usuario = session.get('username', 'desconocido')
        if factura_b64:
            pagos_facturacion_db.guardar_factura(consulta_id, patient_id, numero_documento, factura_b64, factura_nombre, usuario)
        if pago_b64:
            pagos_facturacion_db.guardar_pago(consulta_id, patient_id, numero_documento, pago_b64, pago_nombre, usuario)
        consultas_db.marcar_anexo_completado(consulta_id, 'pagos_facturacion')
        AppLogger.log_patient_action(
            'GUARDAR_PAGOS_FACTURACION_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        flash('Pagos y facturación actualizados exitosamente.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.pagos_facturacion_guardar')
        flash('No se pudo guardar. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id, abrir='pagos_facturacion'))


def _descargar_pdf_base64(data_url, nombre_archivo):
    """Decodifica un PDF guardado como data URL en base64 (ver
    _leer_pdf_subido) y lo entrega como descarga."""
    contenido_base64 = data_url.split(',', 1)[1] if ',' in data_url else data_url
    buffer = BytesIO(base64.b64decode(contenido_base64))
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/pagos-facturacion/factura')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def pagos_facturacion_factura_descarga(patient_id, consulta_id):
    """Descarga la factura (PDF) subida para esta consulta."""
    registro = pagos_facturacion_db.obtener_por_consulta(consulta_id)
    if not registro or registro['fhir_patient_id'] != patient_id or not registro.get('factura_pdf'):
        flash('Aún no se ha subido una factura para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    return _descargar_pdf_base64(registro['factura_pdf'], registro.get('factura_nombre_archivo') or 'factura.pdf')


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/pagos-facturacion/pago')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor')
def pagos_facturacion_pago_descarga(patient_id, consulta_id):
    """Descarga el comprobante de pago (PDF) subido para esta consulta."""
    registro = pagos_facturacion_db.obtener_por_consulta(consulta_id)
    if not registro or registro['fhir_patient_id'] != patient_id or not registro.get('pago_pdf'):
        flash('Aún no se ha subido un comprobante de pago para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    return _descargar_pdf_base64(registro['pago_pdf'], registro.get('pago_nombre_archivo') or 'pago.pdf')


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-psicologico', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def informe_psicologico_guardar(patient_id, consulta_id):
    """Guarda (crea o actualiza) el Informe psicológico de esta consulta —
    mismo patrón que certificado_proceso_guardar: el número de sesión se
    calcula una sola vez (contando informes anteriores del paciente en
    otras consultas) y se conserva en ediciones posteriores; la fecha y
    hora de sesión se toman de la propia consulta. Termina con la misma
    firma auto-capturada que el certificado, no con un campo libre de
    responsable de la atención. Solo se puede diligenciar una vez por
    consulta: si ya existe, se rechaza el guardado — para corregirlo hay
    que abrir una nueva consulta."""
    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    revision_pendiente = revisiones_estudiante_db.obtener_estado(patient_id, 'informe_psicologico', referencia_id=consulta_id)
    es_revision_supervisor = _puede_revisar_pendiente(revision_pendiente)
    if informe_psicologico_db.obtener_por_consulta(consulta_id) and not es_revision_supervisor:
        flash('Este anexo ya fue diligenciado en esta consulta y no se puede modificar. Si necesita registrarlo de nuevo, abra una nueva consulta desde el historial de consultas del paciente.', 'warning')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_psicologico_guardar')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma_imagen = request.form.get('firma_imagen', '').strip()
    if not firma_imagen:
        flash('Debe dibujar su firma en el recuadro antes de guardar el informe psicológico.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    fecha_consulta = consulta['fecha_consulta']

    datos = {
        'fecha_sesion': fecha_consulta.date() if not isinstance(fecha_consulta, str) else fecha_consulta[:10],
        'hora_sesion': fecha_consulta.time() if not isinstance(fecha_consulta, str) else None,
        'edad_actual': _edad_actual(paciente.get('fecha_nacimiento')),
        'motivo_consulta': request.form.get('motivo_consulta', '').strip(),
        'hipotesis_diagnostica': request.form.get('hipotesis_diagnostica', '').strip(),
        'objetivo_tratamiento': request.form.get('objetivo_tratamiento', '').strip(),
        'estrategias_evaluacion_intervencion': request.form.get('estrategias_evaluacion_intervencion', '').strip(),
        'descripcion_problema_actual': request.form.get('descripcion_problema_actual', '').strip(),
        'observacion_valoracion': request.form.get('observacion_valoracion', '').strip(),
        'resultados_evaluacion': request.form.get('resultados_evaluacion', '').strip(),
        'impresion_diagnostica': request.form.get('impresion_diagnostica', '').strip(),
        'plan_tratamiento': request.form.get('plan_tratamiento', '').strip(),
        'pronostico': request.form.get('pronostico', '').strip(),
        'recomendaciones': request.form.get('recomendaciones', '').strip(),
    }
    firmado_por_nombre, firmado_por_documento = _datos_firma_profesional()

    try:
        informe_psicologico_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'informe_psicologico')
        AppLogger.log_patient_action(
            'GUARDAR_INFORME_PSICOLOGICO_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        if es_revision_supervisor:
            revisiones_estudiante_db.aprobar(
                revision_pendiente['id'], session.get('user_id'), firmado_por_nombre, firmado_por_documento,
                request.form.get('comentario_supervisor', '').strip(), firma_imagen,
            )
            flash('Informe psicológico revisado, corregido y aprobado.', 'success')
        else:
            _marcar_pendiente_si_estudiante(patient_id, 'informe_psicologico', referencia_id=consulta_id)
            flash('Informe psicológico guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_psicologico_guardar')
        flash('No se pudo guardar el informe psicológico. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-psicologico/pdf')
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def informe_psicologico_pdf_descarga(patient_id, consulta_id):
    """Descarga en PDF del informe psicológico ya guardado para esta consulta."""
    informe_psicologico = informe_psicologico_db.obtener_por_consulta(consulta_id)
    if not informe_psicologico or informe_psicologico['fhir_patient_id'] != patient_id:
        flash('Aún no se ha guardado un informe psicológico para esta consulta.', 'danger')
        return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))

    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_psicologico_pdf_descarga')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    buffer = generar_pdf_informe_psicologico(informe_psicologico, paciente)
    nombre_archivo = f"informe_psicologico_{paciente.get('numero_documento') or patient_id}_sesion{informe_psicologico.get('numero_sesion') or ''}.pdf"
    return send_file(buffer, mimetype='application/pdf', as_attachment=True, download_name=nombre_archivo)


@psicologia_bp.route('/pacientes/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def crear_paciente():
    """Formulario de identificación del paciente (perfil PatientRDA) — solo
    para pacientes de 18 años en adelante; para menores existe
    crear_paciente_menor(). fecha_nacimiento_max fija el límite superior
    del campo de fecha en el formulario (no se puede elegir una fecha que
    dé un menor de edad); la validación real, que protege aunque se
    salte ese límite del navegador, es el chequeo de edad más abajo."""
    catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
    fecha_nacimiento_max = _fecha_limite_edad(18).isoformat()

    if request.method == 'POST':
        data, errores = extraer_datos_formulario(request.form, catalogos)

        if not errores:
            edad = _edad_actual(data.get('fecha_nacimiento'))
            if edad is None or edad < 18:
                errores = ['Este formulario es solo para pacientes de 18 años en adelante. Para un paciente menor de edad, use la opción "Menor de edad" desde "Crear nuevo paciente".']

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

        try:
            created_patient, related_person_warning = PatientRDAService.crear_paciente(
                data, creado_por=session.get('username', 'desconocido')
            )

            AppLogger.log_patient_action(
                'CREATE_PATIENT_PSICOLOGIA', created_patient['id'], request.remote_addr,
                registrar_auditoria=True,
            )

            flash(f"Paciente identificado exitosamente. ID: {created_patient['id']}", 'success')
            if related_person_warning:
                flash(related_person_warning, 'warning')

            return _redirigir_a_consentimiento_informado(created_patient['id'])

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.crear_paciente')
            flash('No se pudo guardar la identificación del paciente. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

    return render_template(
        'psicologia/pacientes/identificacion.html',
        catalogos=catalogos,
        data=ImmutableMultiDict({}),
        fecha_nacimiento_max=fecha_nacimiento_max,
    )


@psicologia_bp.route('/pacientes/crear-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def crear_paciente_menor():
    """Formulario de identificación del paciente menor de edad (Formato de
    Historia Clínica Niños del Colegio de Psicología) — mismo perfil
    PatientRDA y los mismos 25 campos base que crear_paciente(), más 4
    campos propios de este formato (nombre y ocupación de la madre y del
    padre, ver extraer_datos_formulario_menor). Reutiliza
    PatientRDAService.crear_paciente tal cual: el recurso Patient/
    RelatedPerson que arma es el mismo para ambos formatos, los 4 campos
    extra son datos locales de PIRE, no parte del perfil RDA.

    Redirige directo al Consentimiento informado (mismo siguiente paso
    que crear_paciente() para adultos) — la historia clínica siempre
    empieza por ahí, antes de cualquier otra sección.

    fecha_nacimiento_min/max fijan el rango del campo de fecha en el
    formulario (0 a 17 años cumplidos hoy); la validación real, que
    protege aunque se salte ese rango del navegador, es el chequeo de
    edad más abajo."""
    catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
    fecha_nacimiento_min = _fecha_limite_edad(18, dias_extra=1).isoformat()
    fecha_nacimiento_max = datetime.now().date().isoformat()

    if request.method == 'POST':
        data, errores = extraer_datos_formulario_menor(request.form, catalogos)

        if not errores:
            edad = _edad_actual(data.get('fecha_nacimiento'))
            if edad is None or edad >= 18:
                errores = ['Este formulario es solo para pacientes menores de edad (hasta 17 años). Para un paciente de 18 años en adelante, use la opción "Mayor de edad" desde "Crear nuevo paciente".']

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/identificacion_menor.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_min=fecha_nacimiento_min,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

        try:
            created_patient, related_person_warning = PatientRDAService.crear_paciente(
                data, creado_por=session.get('username', 'desconocido')
            )

            AppLogger.log_patient_action(
                'CREATE_PATIENT_MENOR_PSICOLOGIA', created_patient['id'], request.remote_addr,
                registrar_auditoria=True,
            )

            flash(f"Paciente menor identificado exitosamente. ID: {created_patient['id']}", 'success')
            if related_person_warning:
                flash(related_person_warning, 'warning')

            return _redirigir_a_consentimiento_informado(created_patient['id'])

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template(
                'psicologia/pacientes/identificacion_menor.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_min=fecha_nacimiento_min,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.crear_paciente_menor')
            flash('No se pudo guardar la identificación del paciente. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/identificacion_menor.html',
                catalogos=catalogos,
                data=request.form,
                fecha_nacimiento_min=fecha_nacimiento_min,
                fecha_nacimiento_max=fecha_nacimiento_max,
            )

    return render_template(
        'psicologia/pacientes/identificacion_menor.html',
        catalogos=catalogos,
        data=ImmutableMultiDict({}),
        fecha_nacimiento_min=fecha_nacimiento_min,
        fecha_nacimiento_max=fecha_nacimiento_max,
    )


@psicologia_bp.route('/pacientes/borrar', methods=['GET', 'POST'])
@login_required
@require_role('super_admin')
def borrar_paciente_psicologia():
    """Elimina un paciente por número de documento — versión propia del
    módulo de Psicología de la ruta genérica /borrar de PIRE, con el
    mismo PatientService.delete_patient (ya arreglado para borrar todos
    los tipos de recursos que Psicología crea, no solo Observation)."""
    if request.method == 'POST':
        numero_documento = request.form.get('numero_documento', '').strip()
        try:
            # Se busca el id de FHIR ANTES de borrar (después de borrado ya
            # no se puede consultar) para que el registro de auditoría use
            # el mismo identificador que el resto de acciones sobre este
            # paciente — si no se encuentra, se usa el número de documento
            # como respaldo para no perder el registro.
            patient_previo = PatientService.search_by_identifier(numero_documento)
            resource_id_auditoria = patient_previo['id'] if patient_previo else numero_documento

            PatientService.delete_patient(numero_documento)
            AppLogger.log_patient_action(
                'DELETE_PATIENT_PSICOLOGIA', resource_id_auditoria, request.remote_addr,
                details=f"Número de documento: {numero_documento}", registrar_auditoria=True,
            )
            flash('Paciente eliminado exitosamente.', 'success')
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.borrar_paciente_psicologia')
            flash('No se pudo eliminar el paciente. Verifique el número de documento e intente de nuevo.', 'danger')

        return redirect(url_for('psicologia.listar_pacientes'))

    return render_template('psicologia/pacientes/borrar.html')


def _nombre_paciente(patient):
    nombre = (patient.get('name') or [{}])[0]
    return {
        'nombres': (nombre.get('given') or [''])[0].title(),
        'apellido_paterno': (nombre.get('family') or '').title(),
    }


def _consentimiento_informado_existe(patient_id):
    """True si el paciente ya tiene firmado algún Consentimiento
    informado individual (adulto, menor o adolescente, según su edad).
    Las 8 secciones de la historia clínica (Antecedentes en adelante)
    no se pueden empezar a diligenciar antes de eso — a pedido explícito
    de Psicología: la apertura de la historia clínica siempre debe
    empezar por el Consentimiento informado, sin excepción, aunque se
    intente entrar directo a una sección por su URL o desde la ficha.
    El Consentimiento informado de parejas (Anexo 13) es aparte — una
    elección del profesional para la atención de pareja, no sustituye
    al individual del paciente dueño de esta historia clínica."""
    return bool(
        consentimiento_informado_db.obtener_por_paciente(patient_id)
        or consentimiento_informado_menor_db.obtener_por_paciente(patient_id)
        or consentimiento_informado_adolescente_db.obtener_por_paciente(patient_id)
    )


def _redirigir_a_consentimiento_informado(patient_id):
    """Punto único de entrada hacia Consentimiento informado antes de poder
    diligenciar la historia clínica. Firmar el consentimiento es exclusivo
    de super_admin/admin_psicologia/docente_supervisor (a propósito —
    obtenerlo debe quedar en manos de un supervisor, no de un estudiante en
    formación). Si quien está logueado NO tiene ese permiso, mandarlo de
    todos modos a esa ruta solo lo hacía rebotar (vía el fix de
    require_role/require_permission que redirige al referer) hasta el
    formulario de creación del paciente, sin ninguna indicación de si el
    paciente sí quedó creado ni de qué hacer — en vez de eso, se le manda a
    la ficha del paciente (donde sí ve que el paciente existe) con un
    mensaje explícito de que debe pedirle a su supervisor que firme."""
    if session.get('role') in ('super_admin', 'admin_psicologia', 'docente_supervisor'):
        flash('Antes de diligenciar la historia clínica, el paciente debe firmar el Consentimiento informado.', 'warning')
        return redirect(url_for('psicologia.consentimiento_paciente', patient_id=patient_id))

    flash(
        'Antes de poder diligenciar la historia clínica, un supervisor o '
        'administrador debe firmar el Consentimiento informado del '
        'paciente — pídaselo desde esta misma ficha.',
        'warning',
    )
    return redirect(url_for('psicologia.ficha_paciente', patient_id=patient_id))


@psicologia_bp.route('/pacientes/<patient_id>/antecedentes', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def antecedentes_paciente(patient_id):
    """Formulario de Antecedentes (Personales, Familiares, SPA, Riesgo
    suicida) — primera sección de la historia clínica propiamente dicha,
    después del Consentimiento informado (ver _consentimiento_informado_existe).
    Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_antecedentes_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'antecedentes')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    catalogos_clinicos = cargar_catalogos_clinicos(CATALOGOS_DIR)
    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_antecedentes'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_antecedentes']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'catalogos_clinicos': catalogos_clinicos,
        'subsecciones_fisica': SUBSECCIONES_FISICA,
        'subsecciones_mental': SUBSECCIONES_MENTAL,
        'areas_antecedente': AREAS_ANTECEDENTE,
        'parentesco_opciones': PARENTESCO_OPCIONES,
        'spa_sustancias': SPA_SUSTANCIAS,
        'frecuencias_spa': FRECUENCIAS_SPA,
        'riesgo_suicida_tipos': RIESGO_SUICIDA_TIPOS,
        'duracion_tristeza_profunda': DURACION_TRISTEZA_PROFUNDA,
        'tipos_alergia': TIPOS_ALERGIA,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_antecedentes'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_antecedentes(request.form, catalogos_clinicos)
        # Se reconstruye desde request.form (no desde `data`, que es None si
        # hubo errores) para que los principios activos ya elegidos no se
        # pierdan si el formulario vuelve a mostrarse por otro error.
        farmacologicos_precargados = [
            {'codigo': cod, 'principio_activo': disp}
            for cod, disp in zip(request.form.getlist('farmacologico_codigo[]'), request.form.getlist('farmacologico_display[]'))
            if cod and disp
        ]
        # Mismo motivo que farmacologicos_precargados: reconstruir lo ya
        # agregado desde request.form si el formulario vuelve a mostrarse.
        alergias_precargadas = [
            {'tipo_codigo': tipo, 'tipo_display': TIPOS_ALERGIA_DISPLAY.get(tipo, tipo), 'nombre_alergeno': nombre}
            for tipo, nombre in zip(request.form.getlist('alergia_tipo[]'), request.form.getlist('alergia_nombre[]'))
            if tipo and nombre
        ]

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/antecedentes.html',
                data=request.form,
                farmacologicos_precargados=farmacologicos_precargados,
                alergias_precargadas=alergias_precargadas,
                **contexto_comun,
            )

        try:
            advertencias = AntecedentesService.guardar_antecedentes(patient_id, data)

            AppLogger.log_patient_action('CREATE_ANTECEDENTES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'antecedentes')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'antecedentes')

            flash('Antecedentes guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            if request.form.get('riesgo_suicida_check'):
                # Riesgo suicida marcado en antecedentes: en vez del
                # siguiente paso normal de la historia clínica, se crea una
                # consulta nueva y se remite directamente al Formato de
                # remisión, con una alerta visible en pantalla.
                numero_documento = patient['identifier'][0]['value']
                consulta_id = consultas_db.crear_consulta(
                    patient_id, numero_documento, session.get('username', 'desconocido')
                )
                AppLogger.log_patient_action(
                    'CREATE_CONSULTA_PSICOLOGIA', patient_id, request.remote_addr,
                    details='Consulta creada automáticamente por riesgo suicida detectado en antecedentes',
                    registrar_auditoria=True,
                )
                return redirect(url_for(
                    'psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id,
                    abrir='formato_remision', alerta='riesgo_suicida',
                ))

            return redirect(url_for('psicologia.acude_servicio_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.antecedentes_paciente')
            flash('No se pudieron guardar los antecedentes. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/antecedentes.html',
                data=request.form,
                farmacologicos_precargados=farmacologicos_precargados,
                alergias_precargadas=alergias_precargadas,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/antecedentes.html',
        data=ImmutableMultiDict({}),
        farmacologicos_precargados=[],
        alergias_precargadas=[],
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/antecedentes-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def antecedentes_paciente_menor(patient_id):
    """Formulario de Antecedentes del Formato Historia Clínica Niños:
    mismas subsecciones que la versión de adultos (Personales, Familiares,
    SPA, Riesgo suicida — reutilizadas tal cual) más la subsección 3.1
    Antecedentes del desarrollo, exclusiva del formato de menores."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_antecedentes_view(patient_id)
    vista_desarrollo = build_antecedentes_desarrollo_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'antecedentes_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    catalogos_clinicos = cargar_catalogos_clinicos(CATALOGOS_DIR)
    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_antecedentes'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_antecedentes']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'catalogos_clinicos': catalogos_clinicos,
        'subsecciones_fisica': SUBSECCIONES_FISICA,
        'subsecciones_mental': SUBSECCIONES_MENTAL,
        'areas_antecedente': AREAS_ANTECEDENTE,
        'parentesco_opciones': PARENTESCO_OPCIONES,
        'spa_sustancias': SPA_SUSTANCIAS,
        'frecuencias_spa': FRECUENCIAS_SPA,
        'riesgo_suicida_tipos': RIESGO_SUICIDA_TIPOS,
        'duracion_tristeza_profunda': DURACION_TRISTEZA_PROFUNDA,
        'tipos_alergia': TIPOS_ALERGIA,
        'campos_prenatales': CAMPOS_PRENATALES,
        'campos_perinatales': CAMPOS_PERINATALES,
        'campos_postnatales_generales': CAMPOS_POSTNATALES_GENERALES,
        'hitos_motor': HITOS_MOTOR,
        'campo_observaciones_hitos_motor': CAMPO_OBSERVACIONES_HITOS_MOTOR,
        'hitos_lenguaje': HITOS_LENGUAJE,
        'campo_observaciones_hitos_lenguaje': CAMPO_OBSERVACIONES_HITOS_LENGUAJE,
        'control_esfinteres': CONTROL_ESFINTERES,
        'campo_observaciones_esfinteres': CAMPO_OBSERVACIONES_ESFINTERES,
        'campos_habilidades': CAMPOS_HABILIDADES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'vista_desarrollo': vista_desarrollo,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_antecedentes'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_antecedentes(request.form, catalogos_clinicos)
        campos_desarrollo = extraer_datos_antecedentes_desarrollo(request.form)
        # Se reconstruye desde request.form (no desde `data`, que es None si
        # hubo errores) para que los principios activos ya elegidos no se
        # pierdan si el formulario vuelve a mostrarse por otro error.
        farmacologicos_precargados = [
            {'codigo': cod, 'principio_activo': disp}
            for cod, disp in zip(request.form.getlist('farmacologico_codigo[]'), request.form.getlist('farmacologico_display[]'))
            if cod and disp
        ]
        # Mismo motivo que farmacologicos_precargados: reconstruir lo ya
        # agregado desde request.form si el formulario vuelve a mostrarse.
        alergias_precargadas = [
            {'tipo_codigo': tipo, 'tipo_display': TIPOS_ALERGIA_DISPLAY.get(tipo, tipo), 'nombre_alergeno': nombre}
            for tipo, nombre in zip(request.form.getlist('alergia_tipo[]'), request.form.getlist('alergia_nombre[]'))
            if tipo and nombre
        ]

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/antecedentes_menor.html',
                data=request.form,
                farmacologicos_precargados=farmacologicos_precargados,
                alergias_precargadas=alergias_precargadas,
                **contexto_comun,
            )

        try:
            advertencias = AntecedentesService.guardar_antecedentes(patient_id, data)
            advertencias += AntecedentesDesarrolloService.guardar(patient_id, campos_desarrollo)

            AppLogger.log_patient_action('CREATE_ANTECEDENTES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'antecedentes_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'antecedentes_menor')

            flash('Antecedentes guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            if request.form.get('riesgo_suicida_check'):
                # Riesgo suicida marcado en antecedentes: en vez del
                # siguiente paso normal de la historia clínica, se crea una
                # consulta nueva y se remite directamente al Formato de
                # remisión, con una alerta visible en pantalla.
                numero_documento = patient['identifier'][0]['value']
                consulta_id = consultas_db.crear_consulta(
                    patient_id, numero_documento, session.get('username', 'desconocido')
                )
                AppLogger.log_patient_action(
                    'CREATE_CONSULTA_PSICOLOGIA', patient_id, request.remote_addr,
                    details='Consulta creada automáticamente por riesgo suicida detectado en antecedentes',
                    registrar_auditoria=True,
                )
                return redirect(url_for(
                    'psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id,
                    abrir='formato_remision', alerta='riesgo_suicida',
                ))

            return redirect(url_for('psicologia.acude_servicio_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.antecedentes_paciente_menor')
            flash('No se pudieron guardar los antecedentes. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/antecedentes_menor.html',
                data=request.form,
                farmacologicos_precargados=farmacologicos_precargados,
                alergias_precargadas=alergias_precargadas,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/antecedentes_menor.html',
        data=ImmutableMultiDict({}),
        farmacologicos_precargados=[],
        alergias_precargadas=[],
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/rda-paciente', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def rda_paciente_documento(patient_id):
    """Genera el documento "RDA Paciente" (perfil CompositionPatientStatementRDA
    de la Guía RDA de MinSalud): un Bundle tipo documento que reúne, bajo
    una Composition, todo lo que ya está guardado de Antecedentes
    (personales, familiares, farmacológicos, alérgicos) para este
    paciente — ver services/fhir_rda_documento_builder.py, incluido el
    aviso de alcance sobre qué falta para un trámite de conformidad real
    (no se validó contra el validador oficial de MinSalud/HL7 Colombia, y
    esto expone la operación a nivel de aplicación, no como operación FHIR
    nativa registrada ante la plataforma de interoperabilidad — eso
    requiere además la certificación como "operador tecnológico").

    GET: pantalla con el estado (hay o no antecedentes para generar el
    documento) y el botón para generarlo. POST: arma el documento, guarda
    la Composition en el servidor FHIR (los demás recursos referenciados
    ya existían) y entrega el Bundle completo como descarga JSON."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    hay_antecedentes = rda_doc_builder.hay_antecedentes_para_documento(patient_id)

    if request.method == 'POST':
        if not hay_antecedentes:
            flash('Este paciente todavía no tiene antecedentes guardados: no hay nada que incluir en el documento RDA.', 'warning')
            return redirect(url_for('psicologia.rda_paciente_documento', patient_id=patient_id))
        try:
            practitioner_id = session.get('practitioner_id')
            autor_nombre, _ = _datos_firma_profesional()
            composition, bundle = rda_doc_builder.construir_documento_rda_paciente(
                patient_id, patient, practitioner_id=practitioner_id, autor_nombre=autor_nombre,
            )
            composition_id = rda_doc_builder.guardar_composition_en_fhir(composition, bundle)
            AppLogger.log_patient_action(
                'GENERAR_RDA_PACIENTE_PSICOLOGIA', patient_id, request.remote_addr,
                details=f"Composition {composition_id}", registrar_auditoria=True,
            )
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.rda_paciente_documento')
            flash('No se pudo generar el documento RDA. Intente de nuevo.', 'danger')
            return redirect(url_for('psicologia.rda_paciente_documento', patient_id=patient_id))

        nombre_archivo = f"RDA_Paciente_{patient_id}.json"
        return Response(
            json.dumps(bundle, ensure_ascii=False, indent=2),
            mimetype='application/fhir+json',
            headers={'Content-Disposition': f'attachment; filename="{nombre_archivo}"'},
        )

    vista_previa = None
    if hay_antecedentes:
        try:
            practitioner_id = session.get('practitioner_id')
            autor_nombre, _ = _datos_firma_profesional()
            composition_preview, bundle_preview = rda_doc_builder.construir_documento_rda_paciente(
                patient_id, patient, practitioner_id=practitioner_id, autor_nombre=autor_nombre,
            )
            vista_previa = {
                'identificacion': rda_doc_builder.resumen_identificacion_patient(patient),
                'encabezado': rda_doc_builder.vista_previa_encabezado(composition_preview, bundle_preview),
                'secciones': rda_doc_builder.vista_previa_secciones(composition_preview, bundle_preview),
            }
        except Exception as e:
            # La vista previa es solo informativa — si algo falla al armarla no debe
            # tumbar la pantalla ni bloquear el botón real de generar/descargar.
            AppLogger.log_error(e, 'psicologia.rda_paciente_documento.vista_previa')

    return render_template(
        'psicologia/pacientes/rda_paciente.html',
        paciente=_nombre_paciente(patient), patient_id=patient_id, hay_antecedentes=hay_antecedentes,
        vista_previa=vista_previa,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/rda-consulta', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def rda_consulta_documento(patient_id, consulta_id):
    """Genera el documento "RDA Consulta Externa" (perfil
    CompositionAmbulatoryRDA + Encounter perfilado como
    EncounterAmbulatoryRDA) para UNA consulta puntual — ver
    services/fhir_rda_documento_builder.py (bloque "DOCUMENTO RDA CONSULTA
    EXTERNA") para el aviso de alcance completo: de las 9 secciones que
    define el perfil, PIRE hoy solo tiene datos listos para 3
    (diagnóstico, alergias, riesgo); las demás quedan con emptyReason y su
    motivo explicado (2 de ellas no aplican al alcance de Psicología —
    incapacidades, prescripción de medicamentos — y 3 requerirían
    convertir datos que hoy solo viven en PostgreSQL).

    GET: pantalla con el estado (si la consulta ya tiene el código CUPS
    del Reporte de sesión, requisito obligatorio del perfil) y el botón.
    POST: arma el documento, guarda el Encounter y la Composition en el
    servidor FHIR, y entrega el Bundle completo como descarga JSON."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    hay_cups = rda_doc_builder.hay_datos_para_documento_consulta(consulta_id)

    if request.method == 'POST':
        if not hay_cups:
            flash('Esta consulta todavía no tiene el Reporte de sesión (con código CUPS) diligenciado: es obligatorio para generar el documento.', 'warning')
            return redirect(url_for('psicologia.rda_consulta_documento', patient_id=patient_id, consulta_id=consulta_id))
        try:
            practitioner_id = session.get('practitioner_id')
            autor_nombre, _ = _datos_firma_profesional()
            encounter, composition, bundle = rda_doc_builder.construir_documento_rda_consulta_externa(
                patient_id, patient, consulta_id, practitioner_id=practitioner_id, autor_nombre=autor_nombre,
            )
            encounter_id, composition_id = rda_doc_builder.guardar_documento_consulta_en_fhir(encounter, composition, bundle)
            AppLogger.log_patient_action(
                'GENERAR_RDA_CONSULTA_PSICOLOGIA', patient_id, request.remote_addr,
                details=f"Consulta {consulta_id} — Encounter {encounter_id}, Composition {composition_id}",
                registrar_auditoria=True,
            )
        except ValueError as ve:
            flash(str(ve), 'warning')
            return redirect(url_for('psicologia.rda_consulta_documento', patient_id=patient_id, consulta_id=consulta_id))
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.rda_consulta_documento')
            flash('No se pudo generar el documento RDA de la consulta. Intente de nuevo.', 'danger')
            return redirect(url_for('psicologia.rda_consulta_documento', patient_id=patient_id, consulta_id=consulta_id))

        nombre_archivo = f"RDA_ConsultaExterna_{consulta_id}.json"
        return Response(
            json.dumps(bundle, ensure_ascii=False, indent=2),
            mimetype='application/fhir+json',
            headers={'Content-Disposition': f'attachment; filename="{nombre_archivo}"'},
        )

    vista_previa = None
    if hay_cups:
        try:
            practitioner_id = session.get('practitioner_id')
            autor_nombre, _ = _datos_firma_profesional()
            encounter_preview, composition_preview, bundle_preview = rda_doc_builder.construir_documento_rda_consulta_externa(
                patient_id, patient, consulta_id, practitioner_id=practitioner_id, autor_nombre=autor_nombre,
            )
            vista_previa = {
                'encabezado': rda_doc_builder.vista_previa_encabezado(composition_preview, bundle_preview),
                'secciones': rda_doc_builder.vista_previa_secciones(composition_preview, bundle_preview),
            }
        except Exception as e:
            # Igual que en RDA Paciente: la vista previa es solo informativa.
            AppLogger.log_error(e, 'psicologia.rda_consulta_documento.vista_previa')

    return render_template(
        'psicologia/consultas/rda_consulta.html',
        paciente=_nombre_paciente(patient), patient_id=patient_id, consulta_id=consulta_id,
        hay_cups=hay_cups, vista_previa=vista_previa,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/rips-excel', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def rips_excel_generar(patient_id, consulta_id):
    """Genera el Excel RIPS (Resolución 948 de 2026) de esta consulta
    puntual — ver services/rips_excel_builder.py para el aviso de alcance
    completo: los campos que dependen de catálogos SISPRO (grupoServicios,
    finalidadTecnologiaSalud, causaMotivoAtencion, tipoDiagnosticoPrincipal,
    conceptoRecaudo, codSexo, tipoUsuario, codZonaTerritorialResidencia,
    incapacidad, codPais*) y los de facturación (vrServicio,
    valorPagoModerador, numFEVPagoModerador, numFactura) quedan en blanco
    a propósito — para diligenciarlos a mano — porque no se pudieron
    confirmar ni PIRE los captura hoy.

    Se ofrecen 2 formatos porque no se pudo confirmar cuál usa Psicología
    en la práctica: "procedimientos" (la estructura de la plantilla que ya
    tenían) o "consultas" (la estructura que usa el propio ejemplo oficial
    del anexo técnico para el mismo CUPS de consulta de psicología).

    GET: pantalla con el estado (requiere el mismo CUPS del Reporte de
    sesión que exige el documento RDA Consulta) y 2 botones, uno por
    formato. POST: genera y descarga el .xlsx del formato elegido."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    consulta = consultas_db.obtener_consulta(consulta_id)
    if not consulta or consulta['fhir_patient_id'] != patient_id:
        flash('No se encontró la consulta indicada.', 'danger')
        return redirect(url_for('psicologia.consultas_paciente', patient_id=patient_id))

    hay_cups = rda_doc_builder.hay_datos_para_documento_consulta(consulta_id)

    if request.method == 'POST':
        formato = request.form.get('formato')
        if formato not in ('consultas', 'procedimientos'):
            flash('Formato no reconocido.', 'danger')
            return redirect(url_for('psicologia.rips_excel_generar', patient_id=patient_id, consulta_id=consulta_id))
        if not hay_cups:
            flash('Esta consulta todavía no tiene el Reporte de sesión (con código CUPS) diligenciado: es obligatorio para generar el Excel RIPS.', 'warning')
            return redirect(url_for('psicologia.rips_excel_generar', patient_id=patient_id, consulta_id=consulta_id))
        try:
            reporte = reporte_sesion_db.obtener_por_consulta(consulta_id)
            diagnosticos = rda_doc_builder._diagnostico_principal(patient_id)
            practitioner_id = session.get('practitioner_id')
            practitioner = None
            if practitioner_id:
                try:
                    practitioner = PractitionerService().get_practitioner(practitioner_id)
                except Exception:
                    practitioner = None
            datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
            wb = rips_excel_builder.construir_excel_rips(
                patient, consulta, reporte['codigo_cups'],
                diagnosticos[0] if diagnosticos else None,
                practitioner, datos_locales, formato=formato,
            )
            AppLogger.log_patient_action(
                'GENERAR_RIPS_EXCEL_PSICOLOGIA', patient_id, request.remote_addr,
                details=f"Consulta {consulta_id} — formato {formato}", registrar_auditoria=True,
            )
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.rips_excel_generar')
            flash('No se pudo generar el Excel RIPS. Intente de nuevo.', 'danger')
            return redirect(url_for('psicologia.rips_excel_generar', patient_id=patient_id, consulta_id=consulta_id))

        nombre_archivo = f"RIPS_{formato}_{consulta_id}.xlsx"
        return Response(
            rips_excel_builder.workbook_a_bytes(wb),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={'Content-Disposition': f'attachment; filename="{nombre_archivo}"'},
        )

    return render_template(
        'psicologia/consultas/rips_excel.html',
        paciente=_nombre_paciente(patient), patient_id=patient_id, consulta_id=consulta_id,
        hay_cups=hay_cups,
    )


@psicologia_bp.route('/pacientes/<patient_id>/acude-servicio', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def acude_servicio_paciente(patient_id):
    """Sección corta "Acude a Servicio" (tipo de paciente + quién remite) —
    siguiente paso después de Antecedentes. Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_acude_servicio_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'acude_servicio')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_acude_servicio'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_acude_servicio']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipo_paciente_opciones': TIPO_PACIENTE_OPCIONES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_acude_servicio'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data = extraer_datos_acude_servicio(request.form)
        if not data:
            flash('Seleccione un tipo de paciente.', 'danger')
            return render_template(
                'psicologia/pacientes/acude_servicio.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            AcudeServicioService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_ACUDE_SERVICIO_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'acude_servicio')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'acude_servicio')
            flash('Información de "Acude a Servicio" guardada exitosamente.', 'success')
            return redirect(url_for('psicologia.anamnesis_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.acude_servicio_paciente')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/acude_servicio.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/acude_servicio.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/acude-servicio-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def acude_servicio_paciente_menor(patient_id):
    """Sección "Acude a Servicio" del Formato Historia Clínica Niños —
    idéntica campo por campo a la de adultos (ver el Word institucional),
    así que reutiliza sin ningún cambio extraer_datos_acude_servicio(),
    TIPO_PACIENTE_OPCIONES, AcudeServicioService y build_acude_servicio_view
    (los mismos que usa acude_servicio_paciente() para adultos). Solo la
    plantilla es una copia propia (acude_servicio_menor.html), coherente
    con el módulo paralelo."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_acude_servicio_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'acude_servicio_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_acude_servicio'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_acude_servicio']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipo_paciente_opciones': TIPO_PACIENTE_OPCIONES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_acude_servicio'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data = extraer_datos_acude_servicio(request.form)
        if not data:
            flash('Seleccione un tipo de paciente.', 'danger')
            return render_template(
                'psicologia/pacientes/acude_servicio_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            AcudeServicioService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_ACUDE_SERVICIO_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'acude_servicio_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'acude_servicio_menor')
            flash('Información de "Acude a Servicio" guardada exitosamente.', 'success')
            return redirect(url_for('psicologia.anamnesis_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.acude_servicio_paciente_menor')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/acude_servicio_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/acude_servicio_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/anamnesis-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def anamnesis_paciente_menor(patient_id):
    """Anamnesis del Formato Historia Clínica Niños — idéntica a la de
    adultos salvo que el Área de ajuste no incluye "de pareja/sexual"
    (no aplica a un menor, ver anamnesis_menor_form_helper.py). Reutiliza
    sin cambios AnamnesisService y build_anamnesis_view (los mismos que
    usa anamnesis_paciente() para adultos, ya genéricos: operan sobre la
    lista de campos que se les pase, no sobre una lista fija)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_anamnesis_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'anamnesis_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_anamnesis'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_anamnesis']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'area_ajuste_campos': AREA_AJUSTE_CAMPOS_MENOR,
        'preguntas_complementarias_campos': PREGUNTAS_COMPLEMENTARIAS_CAMPOS,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_anamnesis'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        campos, errores = extraer_datos_anamnesis_menor(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/anamnesis_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = AnamnesisService.guardar_anamnesis(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANAMNESIS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'anamnesis_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'anamnesis_menor')

            flash('Anamnesis guardada exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.examen_mental_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.anamnesis_paciente_menor')
            flash('No se pudo guardar la anamnesis. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/anamnesis_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/anamnesis_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


# =============================================================================
# EXAMEN MENTAL, INDICADORES CLÍNICOS, ANÁLISIS Y OBSERVACIONES, IMPRESIÓN
# DIAGNÓSTICA Y EVALUACIÓN Y PLAN — VERSIÓN DEL MENOR
# -----------------------------------------------------------------------------
# Las cinco son idénticas palabra por palabra entre el formato de adultos y
# el Formato Historia Clínica Niños (comparación campo por campo contra el
# documento institucional) — así que reutilizan sin ningún cambio todo el
# backend de adultos (form_helper, service y view_helper de cada una, ya
# genéricos). Solo la plantilla es una copia propia de cada sección
# (mismo contenido, encabezado "Formato Niños"), coherente con el módulo
# paralelo.
# =============================================================================

@psicologia_bp.route('/pacientes/<patient_id>/examen-mental-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def examen_mental_paciente_menor(patient_id):
    """Examen mental del Formato Historia Clínica Niños — idéntico al de
    adultos, siguiente paso después de Anamnesis del menor."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_examen_mental_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'examen_mental_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_examen_mental'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_examen_mental']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'secciones': EXAMEN_MENTAL_SECCIONES,
        'curso_pensamiento': CURSO_PENSAMIENTO,
        'contenido_pensamiento': CONTENIDO_PENSAMIENTO,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_examen_mental'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        secciones_diligenciadas, errores = extraer_datos_examen_mental(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/examen_mental_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = ExamenMentalService.guardar_examen_mental(patient_id, secciones_diligenciadas)
            AppLogger.log_patient_action('CREATE_EXAMEN_MENTAL_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'examen_mental_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'examen_mental_menor')

            flash('Examen mental guardado exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.indicadores_clinicos_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.examen_mental_paciente_menor')
            flash('No se pudo guardar el examen mental. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/examen_mental_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/examen_mental_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/indicadores-clinicos-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def indicadores_clinicos_paciente_menor(patient_id):
    """Indicadores clínicos para formulación psicodinámica del Formato
    Historia Clínica Niños — idéntico al de adultos, siguiente paso
    después de Examen Mental del menor."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_indicadores_clinicos_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'indicadores_clinicos_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_indicadores_clinicos'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_indicadores_clinicos']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'ejes': EJES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_indicadores_clinicos'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        preguntas, errores = extraer_datos_indicadores_clinicos(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/indicadores_clinicos_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = IndicadoresClinicosService.guardar(patient_id, preguntas)
            AppLogger.log_patient_action('CREATE_INDICADORES_CLINICOS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'indicadores_clinicos_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'indicadores_clinicos_menor')

            flash('Indicadores clínicos guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.analisis_observaciones_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.indicadores_clinicos_paciente_menor')
            flash('No se pudieron guardar los indicadores clínicos. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/indicadores_clinicos_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/indicadores_clinicos_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/analisis-observaciones-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def analisis_observaciones_paciente_menor(patient_id):
    """Análisis y observaciones del Formato Historia Clínica Niños —
    idéntico al de adultos, siguiente paso después de Indicadores
    Clínicos del menor."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_analisis_observaciones_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'analisis_observaciones_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_analisis_observaciones'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_analisis_observaciones']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'campos': ANALISIS_OBSERVACIONES_CAMPOS,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_analisis_observaciones'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        campos, errores = extraer_datos_analisis_observaciones(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/analisis_observaciones_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = AnalisisObservacionesService.guardar(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANALISIS_OBSERVACIONES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'analisis_observaciones_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'analisis_observaciones_menor')

            flash('Análisis y observaciones guardadas exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.impresion_diagnostica_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.analisis_observaciones_paciente_menor')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/analisis_observaciones_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/analisis_observaciones_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/impresion-diagnostica-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def impresion_diagnostica_paciente_menor(patient_id):
    """Impresión diagnóstica del Formato Historia Clínica Niños —
    idéntica a la de adultos, siguiente paso después de Análisis y
    Observaciones del menor."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_impresion_diagnostica_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'impresion_diagnostica_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    catalogos_clinicos = cargar_catalogos_clinicos(CATALOGOS_DIR)
    catalogo_cie10 = catalogos_clinicos['cie10']
    catalogo_cie11 = catalogos_clinicos['cie11']
    catalogo_dsm5 = cargar_catalogo(CATALOGOS_DIR, 'dsm5')
    catalogo_cie10_mental = catalogos_clinicos['cie10_mental']
    catalogo_cie11_mental = catalogos_clinicos['cie11_mental']
    # "Prioritaria" de la Descriptiva (no del Eje V, que se queda solo con
    # F00-F99/6A00-6E8Z): salud mental + factores que influyen en el
    # estado de salud (Z00-Z99/QA00-QF4Z) — pedido explícito de Psicología
    # para que esas categorías no queden escondidas entre el catálogo
    # CIE-10/CIE-11 completo. "Ver todos los códigos" cambia al catálogo
    # completo (catalogo_cie10/catalogo_cie11), igual patrón que Antecedentes.
    catalogo_cie10_descriptiva_priori = catalogos_clinicos['cie10_mental_ampliado']
    catalogo_cie11_descriptiva_priori = catalogos_clinicos['cie11_mental_ampliado']

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_impresion_diagnostica'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_impresion_diagnostica']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'catalogo_cie10': catalogo_cie10,
        'catalogo_cie11': catalogo_cie11,
        'catalogo_dsm5': catalogo_dsm5,
        'catalogo_cie10_mental': catalogo_cie10_mental,
        'catalogo_cie11_mental': catalogo_cie11_mental,
        'catalogo_cie10_descriptiva_priori': catalogo_cie10_descriptiva_priori,
        'catalogo_cie11_descriptiva_priori': catalogo_cie11_descriptiva_priori,
        'opd2_ejes': OPD2_EJES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_impresion_diagnostica'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_impresion_diagnostica(
            request.form, catalogo_cie10, catalogo_cie11, catalogo_dsm5,
            catalogo_cie10_mental, catalogo_cie11_mental,
        )

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/impresion_diagnostica_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = ImpresionDiagnosticaService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_IMPRESION_DIAGNOSTICA_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'impresion_diagnostica_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'impresion_diagnostica_menor')

            flash('Impresión diagnóstica guardada exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.evaluacion_plan_paciente_menor', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.impresion_diagnostica_paciente_menor')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/impresion_diagnostica_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/impresion_diagnostica_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/evaluacion-plan-menor', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def evaluacion_plan_paciente_menor(patient_id):
    """Evaluación y plan terapéutico del Formato Historia Clínica Niños —
    idéntico al de adultos, última sección de la historia clínica,
    siguiente paso después de Impresión Diagnóstica del menor."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_evaluacion_plan_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'evaluacion_plan_menor')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_evaluacion_plan'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_evaluacion_plan']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipos_tratamiento': TIPOS_TRATAMIENTO,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_evaluacion_plan'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_evaluacion_plan(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/evaluacion_plan_menor.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = EvaluacionPlanService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_EVALUACION_PLAN_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'evaluacion_plan_menor')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'evaluacion_plan_menor')
            if not vista['tiene_evaluacion_plan']:
                # Primera vez que se completa la última sección: cierra el
                # primer recorrido (ver _primer_recorrido_hc_activo) — de
                # aquí en adelante, editar cualquier sección ya guardada
                # vuelve a exigir autorización firmada por el paciente.
                pacientes_locales_db.marcar_primer_recorrido_terminado(patient_id)

            flash('Evaluación y plan terapéutico guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            # La firma de cierre ya admite estudiantes en práctica formativa
            # (queda pendiente de aprobación del supervisor, igual que
            # cualquier anexo de consulta) — todos los roles siguen a la
            # misma pantalla.
            return redirect(url_for('psicologia.firma_historia_clinica_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.evaluacion_plan_paciente_menor')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/evaluacion_plan_menor.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/evaluacion_plan_menor.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/anamnesis', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def anamnesis_paciente(patient_id):
    """Anamnesis psicológica, motivo de consulta, área de ajuste y preguntas
    complementarias — siguiente paso después de Acude a Servicio. Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_anamnesis_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'anamnesis')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_anamnesis'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_anamnesis']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'area_ajuste_campos': AREA_AJUSTE_CAMPOS,
        'preguntas_complementarias_campos': PREGUNTAS_COMPLEMENTARIAS_CAMPOS,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_anamnesis'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        campos, errores = extraer_datos_anamnesis(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/anamnesis.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = AnamnesisService.guardar_anamnesis(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANAMNESIS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'anamnesis')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'anamnesis')

            flash('Anamnesis guardada exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.examen_mental_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.anamnesis_paciente')
            flash('No se pudo guardar la anamnesis. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/anamnesis.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/anamnesis.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/examen-mental', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def examen_mental_paciente(patient_id):
    """13 subsecciones del examen mental — siguiente paso después de
    Anamnesis. Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_examen_mental_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'examen_mental')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_examen_mental'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_examen_mental']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'secciones': EXAMEN_MENTAL_SECCIONES,
        'curso_pensamiento': CURSO_PENSAMIENTO,
        'contenido_pensamiento': CONTENIDO_PENSAMIENTO,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_examen_mental'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        secciones_diligenciadas, errores = extraer_datos_examen_mental(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/examen_mental.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = ExamenMentalService.guardar_examen_mental(patient_id, secciones_diligenciadas)
            AppLogger.log_patient_action('CREATE_EXAMEN_MENTAL_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'examen_mental')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'examen_mental')

            flash('Examen mental guardado exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.indicadores_clinicos_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.examen_mental_paciente')
            flash('No se pudo guardar el examen mental. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/examen_mental.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/examen_mental.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/indicadores-clinicos', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def indicadores_clinicos_paciente(patient_id):
    """Indicadores clínicos para formulación psicodinámica (4 Ejes,
    adaptados del OPD-2) — siguiente paso después de Examen Mental.
    Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_indicadores_clinicos_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'indicadores_clinicos')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_indicadores_clinicos'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_indicadores_clinicos']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'ejes': EJES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_indicadores_clinicos'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        preguntas, errores = extraer_datos_indicadores_clinicos(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/indicadores_clinicos.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = IndicadoresClinicosService.guardar(patient_id, preguntas)
            AppLogger.log_patient_action('CREATE_INDICADORES_CLINICOS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'indicadores_clinicos')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'indicadores_clinicos')

            flash('Indicadores clínicos guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.analisis_observaciones_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.indicadores_clinicos_paciente')
            flash('No se pudieron guardar los indicadores clínicos. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/indicadores_clinicos.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/indicadores_clinicos.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/analisis-observaciones', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def analisis_observaciones_paciente(patient_id):
    """Análisis y observaciones del profesional que interviene — siguiente
    paso después de Indicadores Clínicos. Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_analisis_observaciones_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'analisis_observaciones')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_analisis_observaciones'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_analisis_observaciones']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'campos': ANALISIS_OBSERVACIONES_CAMPOS,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_analisis_observaciones'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        campos, errores = extraer_datos_analisis_observaciones(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/analisis_observaciones.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = AnalisisObservacionesService.guardar(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANALISIS_OBSERVACIONES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'analisis_observaciones')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'analisis_observaciones')

            flash('Análisis y observaciones guardadas exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.impresion_diagnostica_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.analisis_observaciones_paciente')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/analisis_observaciones.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/analisis_observaciones.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/impresion-diagnostica', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def impresion_diagnostica_paciente(patient_id):
    """Impresión diagnóstica (Descriptiva CIE-11, Descriptiva DSM-V,
    Estructural psicodinámica OPD-2) — siguiente paso después de Análisis
    y Observaciones. Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_impresion_diagnostica_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'impresion_diagnostica')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    catalogos_clinicos = cargar_catalogos_clinicos(CATALOGOS_DIR)
    catalogo_cie10 = catalogos_clinicos['cie10']
    catalogo_cie11 = catalogos_clinicos['cie11']
    catalogo_dsm5 = cargar_catalogo(CATALOGOS_DIR, 'dsm5')
    catalogo_cie10_mental = catalogos_clinicos['cie10_mental']
    catalogo_cie11_mental = catalogos_clinicos['cie11_mental']
    # "Prioritaria" de la Descriptiva (no del Eje V, que se queda solo con
    # F00-F99/6A00-6E8Z): salud mental + factores que influyen en el
    # estado de salud (Z00-Z99/QA00-QF4Z) — pedido explícito de Psicología
    # para que esas categorías no queden escondidas entre el catálogo
    # CIE-10/CIE-11 completo. "Ver todos los códigos" cambia al catálogo
    # completo (catalogo_cie10/catalogo_cie11), igual patrón que Antecedentes.
    catalogo_cie10_descriptiva_priori = catalogos_clinicos['cie10_mental_ampliado']
    catalogo_cie11_descriptiva_priori = catalogos_clinicos['cie11_mental_ampliado']

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_impresion_diagnostica'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_impresion_diagnostica']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'catalogo_cie10': catalogo_cie10,
        'catalogo_cie11': catalogo_cie11,
        'catalogo_dsm5': catalogo_dsm5,
        'catalogo_cie10_mental': catalogo_cie10_mental,
        'catalogo_cie11_mental': catalogo_cie11_mental,
        'catalogo_cie10_descriptiva_priori': catalogo_cie10_descriptiva_priori,
        'catalogo_cie11_descriptiva_priori': catalogo_cie11_descriptiva_priori,
        'opd2_ejes': OPD2_EJES,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_impresion_diagnostica'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_impresion_diagnostica(
            request.form, catalogo_cie10, catalogo_cie11, catalogo_dsm5,
            catalogo_cie10_mental, catalogo_cie11_mental,
        )

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/impresion_diagnostica.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = ImpresionDiagnosticaService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_IMPRESION_DIAGNOSTICA_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'impresion_diagnostica')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'impresion_diagnostica')

            flash('Impresión diagnóstica guardada exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.evaluacion_plan_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.impresion_diagnostica_paciente')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/impresion_diagnostica.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/impresion_diagnostica.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/evaluacion-plan', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def evaluacion_plan_paciente(patient_id):
    """Evaluación y plan terapéutico (10.1 Evaluación psicológica, 10.2 Tipo
    de tratamiento, 10.3 Plan de intervención propuesto) — última sección
    de la historia clínica, siguiente paso después de Impresión Diagnóstica.
    Editable sin restricción mientras no tenga datos guardados; una vez guardada, queda bloqueada — para corregirla, el paciente debe autorizar la edición con su firma (ver autorizar_edicion_paciente)."""
    if not _consentimiento_informado_existe(patient_id):
        return _redirigir_a_consentimiento_informado(patient_id)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_evaluacion_plan_view(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'evaluacion_plan')

    revision_firma_cierre = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    firma_cierre_pendiente = bool(revision_firma_cierre and revision_firma_cierre['estado'] == 'pendiente')

    autorizacion_edicion_activa = autorizacion_edicion_db.obtener_activa(patient_id) if vista['tiene_evaluacion_plan'] else None
    # Mientras el paciente esté en su primer recorrido de las 8 secciones
    # (ver _primer_recorrido_hc_activo), no se bloquea la edición aunque la
    # sección ya tenga datos y no haya autorización firmada.
    seccion_bloqueada = bool(vista['tiene_evaluacion_plan']) and not autorizacion_edicion_activa and not _primer_recorrido_hc_activo(patient_id)
    minutos_restantes_autorizacion = None
    if autorizacion_edicion_activa:
        minutos_restantes_autorizacion = max(1, int((autorizacion_edicion_activa['expira_en'] - datetime.now()).total_seconds() // 60) + 1)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipos_tratamiento': TIPOS_TRATAMIENTO,
        'vista': vista,
        'autorizacion_edicion_activa': autorizacion_edicion_activa,
        'seccion_bloqueada': seccion_bloqueada,
        'minutos_restantes_autorizacion': minutos_restantes_autorizacion,
        'revision': revision,
        'firma_cierre_pendiente': firma_cierre_pendiente,
        'solo_lectura': session.get('role') == 'admin_psicologia',
    }

    if request.method == 'POST':
        autorizacion_ok_edicion, autorizacion_activa_edicion = _verificar_autorizacion_edicion(patient_id, vista['tiene_evaluacion_plan'])
        if not autorizacion_ok_edicion:
            flash('Esta sección ya tiene información guardada. Para modificarla, el paciente debe autorizar la edición con su firma.', 'danger')
            return redirect(url_for('psicologia.autorizar_edicion_paciente', patient_id=patient_id, volver=request.path))
        data, errores = extraer_datos_evaluacion_plan(request.form)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/evaluacion_plan.html',
                data=request.form,
                **contexto_comun,
            )

        try:
            advertencias = EvaluacionPlanService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_EVALUACION_PLAN_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
            _marcar_pendiente_si_estudiante(patient_id, 'evaluacion_plan')
            if autorizacion_activa_edicion:
                autorizacion_edicion_db.consumir(autorizacion_activa_edicion['id'], 'evaluacion_plan')
            if not vista['tiene_evaluacion_plan']:
                # Primera vez que se completa la última sección: cierra el
                # primer recorrido (ver _primer_recorrido_hc_activo) — de
                # aquí en adelante, editar cualquier sección ya guardada
                # vuelve a exigir autorización firmada por el paciente.
                pacientes_locales_db.marcar_primer_recorrido_terminado(patient_id)

            flash('Evaluación y plan terapéutico guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            # La firma de cierre ya admite estudiantes en práctica formativa
            # (queda pendiente de aprobación del supervisor, igual que
            # cualquier anexo de consulta) — todos los roles siguen a la
            # misma pantalla.
            return redirect(url_for('psicologia.firma_historia_clinica_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.evaluacion_plan_paciente')
            flash('No se pudo guardar. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/evaluacion_plan.html',
                data=request.form,
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/evaluacion_plan.html',
        data=ImmutableMultiDict({}),
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/firma-historia-clinica', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia', 'docente_supervisor', 'estudiante_pregrado', 'estudiante_posgrado')
def firma_historia_clinica_paciente(patient_id):
    """Firma de cierre de la historia clínica — pie de firma del documento
    institucional ("Estudiante en formación que realiza la atención" y
    "Profesional responsable de la atención"), idéntico entre el formato
    de adultos y el Formato Historia Clínica Niños: es la única sección de
    todo el flujo de historia clínica que no depende de la edad del
    paciente, así que una sola ruta y una sola plantilla sirven a ambos
    formatos (ver firma_historia_clinica_db.py).

    Misma lógica de revisión que Consultas: si firma un docente_supervisor
    o super_admin, queda cerrada de inmediato, sin revisión. Si firma un
    estudiante en práctica formativa, diligencia y firma su propio bloque
    ("Estudiante en formación") — eso sí queda guardado ya mismo, visible
    para cualquiera — pero la historia clínica NO queda cerrada: falta que
    un docente_supervisor complete el bloque de "Profesional responsable"
    con su propia firma para aprobarla (ver es_revision_supervisor, mismo
    nombre que usan certificado_proceso_guardar/remision_guardar/etc.).
    Mientras esté pendiente, las 8 secciones de la historia clínica
    muestran un aviso de que toda la información del paciente sigue sin
    verificación final (ver firma_cierre_pendiente en cada ruta de
    sección, y _banner_firma_cierre_pendiente.html)."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        related_persons = PatientService.get_related_persons(patient_id)
        datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        paciente = build_patient_view(patient, related_persons, datos_locales, catalogos)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.firma_historia_clinica_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    firma = firma_historia_clinica_db.obtener_por_paciente(patient_id)
    revision = revisiones_estudiante_db.obtener_estado(patient_id, 'firma_historia_clinica')
    es_revision_supervisor = _puede_revisar_pendiente(revision)

    # Cerrada de forma definitiva: ya existe la firma y, o nunca quedó
    # pendiente (la hizo directo un supervisor/super_admin), o ya fue
    # aprobada — en ambos casos, solo lectura para todos.
    if firma and not es_revision_supervisor:
        return render_template(
            'psicologia/pacientes/firma_historia_clinica.html',
            paciente=paciente, patient_id=patient_id, firma=firma, data=None,
            revision=revision, puede_completar=False,
        )

    if request.method == 'POST':
        es_estudiante = session.get('role') in ROLES_ESTUDIANTE_PRACTICA

        if es_estudiante:
            # El estudiante firma su propio bloque; el de profesional
            # responsable lo completa el supervisor al aprobar, no aquí.
            firma_estudiante_imagen = (request.form.get('firma_estudiante_imagen', '') or '').strip()
            if not firma_estudiante_imagen:
                flash('Debe dibujar su firma antes de guardar.', 'danger')
                return render_template(
                    'psicologia/pacientes/firma_historia_clinica.html',
                    paciente=paciente, patient_id=patient_id, firma=None, data=request.form,
                    revision=revision, puede_completar=False,
                )

            nombre_estudiante, _ = _datos_firma_profesional()
            try:
                firma_historia_clinica_db.guardar(
                    patient_id, paciente.get('numero_documento') or '',
                    nombre_estudiante, firma_estudiante_imagen,
                    '', '', '', '',
                    session.get('username', 'desconocido'),
                )
                _marcar_pendiente_si_estudiante(patient_id, 'firma_historia_clinica')
                AppLogger.log_patient_action('GUARDAR_FIRMA_HISTORIA_CLINICA_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
                flash('Firma guardada. La historia clínica queda pendiente de revisión y aprobación de un docente supervisor.', 'warning')
                return redirect(url_for('psicologia.ficha_paciente', patient_id=patient_id))
            except Exception as e:
                AppLogger.log_error(e, 'psicologia.firma_historia_clinica_paciente')
                flash('No se pudo guardar la firma. Intente de nuevo.', 'danger')
                return render_template(
                    'psicologia/pacientes/firma_historia_clinica.html',
                    paciente=paciente, patient_id=patient_id, firma=None, data=request.form,
                    revision=revision, puede_completar=False,
                )

        # Docente supervisor o super_admin: firma directa (primera vez) o
        # completando y aprobando la de un estudiante (es_revision_supervisor).
        nombre_profesional = (request.form.get('nombre_profesional', '') or '').strip()
        tarjeta_profesional = (request.form.get('tarjeta_profesional', '') or '').strip()
        firma_profesional_imagen = (request.form.get('firma_profesional_imagen', '') or '').strip()

        errores = []
        if not nombre_profesional:
            errores.append('El nombre del profesional responsable es obligatorio.')
        if not tarjeta_profesional:
            errores.append('La tarjeta profesional es obligatoria.')
        if not firma_profesional_imagen:
            errores.append('Debe dibujar la firma del profesional responsable antes de guardar.')

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/firma_historia_clinica.html',
                paciente=paciente, patient_id=patient_id, firma=firma if es_revision_supervisor else None,
                data=request.form, revision=revision, puede_completar=es_revision_supervisor,
            )

        _, documento_profesional = _datos_firma_profesional()

        try:
            if es_revision_supervisor:
                firma_historia_clinica_db.completar_firma_profesional(
                    patient_id, nombre_profesional, documento_profesional, tarjeta_profesional, firma_profesional_imagen,
                )
                revisiones_estudiante_db.aprobar(
                    revision['id'], session.get('user_id'), nombre_profesional, documento_profesional,
                    request.form.get('comentario_supervisor', '').strip(), None,
                )
                AppLogger.log_patient_action('APROBAR_REVISION_ESTUDIANTE_PSICOLOGIA', patient_id, request.remote_addr, details='Sección: firma_historia_clinica', registrar_auditoria=True)
                flash('Firma de cierre revisada, completada y aprobada. La historia clínica queda cerrada.', 'success')
            else:
                nombre_estudiante = (request.form.get('nombre_estudiante', '') or '').strip()
                firma_estudiante_imagen = (request.form.get('firma_estudiante_imagen', '') or '').strip()
                firma_historia_clinica_db.guardar(
                    patient_id, paciente.get('numero_documento') or '',
                    nombre_estudiante, firma_estudiante_imagen,
                    nombre_profesional, documento_profesional, tarjeta_profesional, firma_profesional_imagen,
                    session.get('username', 'desconocido'),
                )
                AppLogger.log_patient_action('GUARDAR_FIRMA_HISTORIA_CLINICA_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)
                flash('Historia clínica firmada y cerrada exitosamente.', 'success')
            return redirect(url_for('psicologia.ficha_paciente', patient_id=patient_id))

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.firma_historia_clinica_paciente')
            flash('No se pudo guardar la firma. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/firma_historia_clinica.html',
                paciente=paciente, patient_id=patient_id, firma=firma if es_revision_supervisor else None,
                data=request.form, revision=revision, puede_completar=es_revision_supervisor,
            )

    if es_revision_supervisor:
        # El supervisor entra a revisar lo que el estudiante ya firmó: se
        # ve su bloque (de solo lectura) y se completa el de profesional.
        nombre_profesional_prefill, _ = _datos_firma_profesional()
        return render_template(
            'psicologia/pacientes/firma_historia_clinica.html',
            paciente=paciente, patient_id=patient_id, firma=firma,
            data=ImmutableMultiDict({'nombre_profesional': nombre_profesional_prefill}),
            revision=revision, puede_completar=True,
        )

    nombre_profesional_prefill, _ = _datos_firma_profesional()
    return render_template(
        'psicologia/pacientes/firma_historia_clinica.html',
        paciente=paciente, patient_id=patient_id, firma=None,
        data=ImmutableMultiDict({'nombre_profesional': nombre_profesional_prefill}),
        revision=revision, puede_completar=False,
    )


# =============================================================================
# ADMINISTRACIÓN DE USUARIOS DE PSICOLOGÍA
# -----------------------------------------------------------------------------
# Calca /usuarios/crear (app.py, genérico de toda PIRE: crea el Practitioner
# en FHIR, genera usuario/contraseña, crea la fila en la tabla users) pero
# con el desplegable de rol acotado a los 5 que participan en este módulo
# (ver ROLES_USUARIOS_PSICOLOGIA) — sin Médico/Enfermero/Auditor, que son
# de otros módulos de PIRE.
# =============================================================================

@psicologia_bp.route('/usuarios/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def crear_usuario():
    # Docentes supervisores disponibles para asignarle grupo a un
    # estudiante (ver ROLES_ESTUDIANTE_PRACTICA más abajo). Se calcula
    # siempre — la plantilla lo necesita tanto en GET como al re-renderizar
    # tras un error de validación en POST.
    supervisores = _listar_docentes_supervisores()
    if request.method == 'POST':
        try:
            practitioner_data = {
                'nombre': request.form.get('nombre', '').strip(),
                'segundo_nombre': request.form.get('segundo_nombre', '').strip(),
                'apellido': request.form.get('apellido', '').strip(),
                'segundo_apellido': request.form.get('segundo_apellido', '').strip(),
                'tipo_documento': request.form.get('tipo_documento', 'CC'),
                'documento': request.form.get('documento', '').strip(),
                'genero': request.form.get('genero', ''),
                'fecha_nacimiento': request.form.get('fecha_nacimiento', ''),
                'telefono': request.form.get('telefono', '').strip(),
                'email': request.form.get('email', '').strip(),
                'direccion': request.form.get('direccion', '').strip(),
                'ciudad': request.form.get('ciudad', '').strip(),
                'departamento': request.form.get('departamento', '').strip(),
                'especialidad': request.form.get('especialidad', '').strip(),
            }
            rol = request.form.get('rol', '').strip()

            if not practitioner_data['nombre'] or not practitioner_data['apellido']:
                flash('Nombre y apellido son obligatorios.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            # Nombres y apellidos: solo letras y espacios, sin números —
            # mismo criterio que la identificación de paciente. Segundo
            # nombre/apellido son opcionales, solo se validan si se
            # diligenciaron.
            campos_nombre = [
                ('nombre', 'El primer nombre'), ('apellido', 'El primer apellido'),
            ]
            for campo, etiqueta in campos_nombre:
                if not PatientValidator.validate_letters_only(practitioner_data[campo]):
                    flash(f'{etiqueta} solo debe contener letras (sin números).', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)
            for campo, etiqueta in [('segundo_nombre', 'El segundo nombre'), ('segundo_apellido', 'El segundo apellido')]:
                if practitioner_data[campo] and not PatientValidator.validate_letters_only(practitioner_data[campo]):
                    flash(f'{etiqueta} solo debe contener letras (sin números).', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            if not practitioner_data['documento']:
                flash('El número de documento es obligatorio.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            if not PatientValidator.validate_document_number(practitioner_data['tipo_documento'], practitioner_data['documento']):
                flash('El número de documento no tiene un formato válido para el tipo de documento seleccionado.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            # Teléfono es opcional aquí — solo se valida el formato si se
            # diligenció (mismo criterio que el contacto de emergencia en
            # la identificación de paciente).
            if practitioner_data['telefono'] and not PatientValidator.validate_phone_digits(practitioner_data['telefono']):
                flash('El teléfono no tiene un formato válido (solo números, entre 7 y 15 dígitos).', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            if not practitioner_data['especialidad']:
                flash('Especialidad/Cargo es obligatorio.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            if rol not in ROLES_USUARIOS_PSICOLOGIA:
                flash('Debe seleccionar un rol válido.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            # Grupo del estudiante: obligatorio elegir a qué docente
            # supervisor pertenece (a pedido de UNICOC — cada supervisor
            # solo revisa a los estudiantes de su clase). Se puede reasignar
            # después desde el detalle del usuario.
            supervisor_id = None
            if rol in ROLES_ESTUDIANTE_PRACTICA:
                if not supervisores:
                    flash('Primero cree al menos un Docente supervisor: un estudiante en práctica formativa tiene que pertenecer a un supervisor.', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)
                supervisor_id = request.form.get('supervisor_id', '').strip()
                if not supervisor_id:
                    flash('Debe elegir el Docente supervisor al que pertenece el estudiante.', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)
                sup = user_manager_psicologia.get_user_by_id(supervisor_id)
                if not sup or sup.get('rol') != 'docente_supervisor':
                    flash('El supervisor elegido no es válido.', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            practitioner_service = PractitionerService()
            # Documento repetido: a pedido de UNICOC, un mismo número de
            # documento SÍ puede usarse en varios usuarios con roles
            # DISTINTOS (p. ej. la misma persona como Admin Psicología y
            # como Docente supervisor), pero no dos veces dentro del mismo
            # rol (no dos Admin Psicología con el mismo documento, ni dos
            # Docentes supervisores). Para los estudiantes en práctica
            # formativa la regla sigue siendo estricta: el documento no se
            # puede repetir con NINGÚN otro usuario.
            if rol in ROLES_DOC_COMPARTIBLE:
                if _documento_ya_usado_en_rol(practitioner_data['documento'], rol):
                    flash(f'Ya existe un usuario con el rol "{ROLES_USUARIOS_PSICOLOGIA[rol]}" y ese número de documento. El mismo documento puede repetirse entre roles distintos, pero no dentro del mismo rol.', 'danger')
                    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)
            elif practitioner_service.search_by_identifier(practitioner_data['documento']):
                flash('Ya existe un profesional con ese número de documento. Para un estudiante en práctica formativa el documento no se puede repetir.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            practitioner = practitioner_service.create_practitioner(practitioner_data)
            if not practitioner:
                flash('Error al crear el recurso Practitioner en FHIR.', 'danger')
                return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

            username = auth_service_psicologia.generate_username(
                practitioner_data['nombre'], practitioner_data['apellido'], practitioner_data['documento'],
            )
            password = auth_service_psicologia.generate_secure_password()

            user = user_manager_psicologia.create_user(
                username=username, password=password, rol=rol,
                tipo_asignacion='sistema', practitioner_id=practitioner['id'],
                supervisor_id=supervisor_id,
            )

            detalle_grupo = ''
            if supervisor_id:
                sup_nombre = next((s['nombre'] for s in supervisores if str(s['id_user']) == str(supervisor_id)), supervisor_id)
                detalle_grupo = f" | Supervisor: {sup_nombre}"
            auth_service_psicologia.log_action(
                user_id=session['user_id'], username=session['username'], action='create_user',
                resource_type='User', resource_id=user['id_user'],
                details=f"Created user {username} with role {rol} (Psicología){detalle_grupo}",
                ip_address=request.remote_addr,
            )

            flash('Usuario creado exitosamente.', 'success')
            flash(f'Usuario: {username}', 'info')
            flash(f'Contraseña: {password}', 'warning')
            flash('IMPORTANTE: guarde estas credenciales, no se van a volver a mostrar.', 'warning')
            return redirect(url_for('psicologia.listar_usuarios'))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)
        except Exception as e:
            AppLogger.log_error(e, 'psicologia.crear_usuario')
            flash('No se pudo crear el usuario. Intente de nuevo.', 'danger')
            return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores, data=request.form)

    return render_template('psicologia/usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, roles=ROLES_USUARIOS_PSICOLOGIA, supervisores=supervisores)


@psicologia_bp.route('/usuarios')
@login_required
@require_role('super_admin', 'admin_psicologia')
def listar_usuarios():
    """Lista los usuarios de Psicología (los 5 roles de ROLES_USUARIOS_PSICOLOGIA
    — el resto de usuarios de PIRE, Médico/Enfermero/Auditor, se administran
    desde /usuarios, la pantalla genérica). Mismo patrón que listar_usuarios()
    en app.py: adjunta nombre/documento/especialidad del Practitioner
    vinculado a cada usuario."""
    try:
        todos = user_manager_psicologia.get_all_users()
        users = [u for u in todos if u.get('rol') in ROLES_USUARIOS_PSICOLOGIA]
        # Nombre del supervisor asignado a cada estudiante, para mostrarlo
        # en la lista (o "sin asignar" si todavía no tiene).
        nombres_por_id = {}
        for u in todos:
            nombre = u['user_name']
            if u.get('practitioner_id'):
                pr = PractitionerService().get_practitioner(u['practitioner_id'])
                if pr:
                    r = PractitionerService().format_practitioner_summary(pr)
                    if r.get('full_name', '').strip():
                        nombre = r['full_name']
            nombres_por_id[str(u['id_user'])] = nombre
        practitioner_service = PractitionerService()
        for user in users:
            if user.get('practitioner_id'):
                practitioner = practitioner_service.get_practitioner(user['practitioner_id'])
                if practitioner:
                    resumen = practitioner_service.format_practitioner_summary(practitioner)
                    user['practitioner_name'] = resumen['full_name']
                    user['practitioner_speciality'] = resumen['speciality']
                    user['practitioner_document'] = resumen['identifier']
            if user.get('rol') in ROLES_ESTUDIANTE_PRACTICA:
                user['supervisor_nombre'] = nombres_por_id.get(str(user.get('supervisor_id') or ''), None)
        return render_template('psicologia/usuarios/listar.html', users=users, roles=ROLES_USUARIOS_PSICOLOGIA)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.listar_usuarios')
        flash('No se pudo cargar la lista de usuarios.', 'danger')
        return redirect(url_for('psicologia.home'))


@psicologia_bp.route('/usuarios/detalle/<user_id>', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def detalle_usuario(user_id):
    try:
        user = user_manager_psicologia.get_user_by_id(user_id)
        if not user or user.get('rol') not in ROLES_USUARIOS_PSICOLOGIA:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('psicologia.listar_usuarios'))

        es_estudiante = user.get('rol') in ROLES_ESTUDIANTE_PRACTICA

        # Cambiar el grupo (docente supervisor) de un estudiante. Editable
        # cuantas veces haga falta — a partir de aquí, su trabajo pendiente
        # solo lo verá el nuevo supervisor.
        if request.method == 'POST':
            if not es_estudiante:
                flash('Solo los estudiantes en práctica formativa pertenecen a un supervisor.', 'warning')
                return redirect(url_for('psicologia.detalle_usuario', user_id=user_id))
            nuevo_sup = request.form.get('supervisor_id', '').strip()
            sup = user_manager_psicologia.get_user_by_id(nuevo_sup) if nuevo_sup else None
            if not sup or sup.get('rol') != 'docente_supervisor':
                flash('Debe elegir un Docente supervisor válido.', 'danger')
                return redirect(url_for('psicologia.detalle_usuario', user_id=user_id))
            user_manager_psicologia.set_supervisor(user_id, nuevo_sup)
            auth_service_psicologia.log_action(
                user_id=session['user_id'], username=session['username'], action='update_user',
                resource_type='User', resource_id=user_id,
                details=f"Reasignó supervisor de {user['user_name']} -> {sup['user_name']}",
                ip_address=request.remote_addr,
            )
            flash('Supervisor actualizado.', 'success')
            return redirect(url_for('psicologia.detalle_usuario', user_id=user_id))

        practitioner = None
        if user.get('practitioner_id'):
            practitioner = PractitionerService().get_practitioner(user['practitioner_id'])

        supervisores = _listar_docentes_supervisores() if es_estudiante else []
        supervisor_actual = None
        if es_estudiante and user.get('supervisor_id'):
            supervisor_actual = next(
                (s for s in supervisores if str(s['id_user']) == str(user['supervisor_id'])), None
            )

        return render_template(
            'psicologia/usuarios/detalle.html', user=user, practitioner=practitioner,
            roles=ROLES_USUARIOS_PSICOLOGIA, es_estudiante=es_estudiante,
            supervisores=supervisores, supervisor_actual=supervisor_actual,
        )
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.detalle_usuario')
        flash('No se pudo cargar el detalle del usuario.', 'danger')
        return redirect(url_for('psicologia.listar_usuarios'))


@psicologia_bp.route('/usuarios/reset-password/<user_id>', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def reset_password_usuario(user_id):
    try:
        if user_id == session.get('user_id'):
            flash('No puede resetear su propia contraseña desde aquí.', 'danger')
            return redirect(url_for('psicologia.listar_usuarios'))

        user = user_manager_psicologia.get_user_by_id(user_id)
        if not user or user.get('rol') not in ROLES_USUARIOS_PSICOLOGIA:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('psicologia.listar_usuarios'))

        nueva_password = auth_service_psicologia.generate_secure_password()
        if user_manager_psicologia.update_password(user_id, nueva_password):
            auth_service_psicologia.log_action(
                user_id=session['user_id'], username=session['username'], action='reset_password',
                resource_type='User', resource_id=user_id,
                details=f"Password reset for user {user['user_name']} (Psicología)",
                ip_address=request.remote_addr,
            )
            flash('Contraseña reseteada exitosamente.', 'success')
            flash(f"Usuario: {user['user_name']}", 'info')
            flash(f"Nueva contraseña: {nueva_password}", 'warning')
            flash('IMPORTANTE: guarde esta contraseña, no se va a volver a mostrar.', 'warning')
        else:
            flash('No se pudo actualizar la contraseña.', 'danger')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.reset_password_usuario')
        flash('No se pudo resetear la contraseña. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.listar_usuarios'))


@psicologia_bp.route('/usuarios/eliminar/<user_id>', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def eliminar_usuario(user_id):
    try:
        if user_id == session.get('user_id'):
            flash('No puede eliminar su propio usuario.', 'danger')
            return redirect(url_for('psicologia.listar_usuarios'))

        user = user_manager_psicologia.get_user_by_id(user_id)
        if not user or user.get('rol') not in ROLES_USUARIOS_PSICOLOGIA:
            flash('Usuario no encontrado.', 'danger')
            return redirect(url_for('psicologia.listar_usuarios'))

        if user.get('practitioner_id'):
            PractitionerService().delete_practitioner(user['practitioner_id'])

        if user_manager_psicologia.delete_user(user_id):
            auth_service_psicologia.log_action(
                user_id=session['user_id'], username=session['username'], action='delete_user',
                resource_type='User', resource_id=user_id,
                details=f"Deleted user {user['user_name']} (Psicología)",
                ip_address=request.remote_addr,
            )
            flash('Usuario eliminado exitosamente.', 'success')
        else:
            flash('Error al eliminar el usuario.', 'danger')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.eliminar_usuario')
        flash('No se pudo eliminar el usuario. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.listar_usuarios'))


# =============================================================================
# SMART ON FHIR — vista propia de Psicología sobre la administración ya
# existente en el módulo genérico de PIRE (smart_bp, ver smart/__init__.py)
# -----------------------------------------------------------------------------
# La funcionalidad SMART on FHIR (Backend Services + Standalone Launch: los
# endpoints /.well-known/smart-configuration, /oauth/token, /oauth/authorize,
# el proxy /fhir-api/<recurso> y la administración de clientes) YA existe y
# vive por completo en smart_bp — nada de eso se duplica ni se reimplementa
# aquí. Lo único que faltaba es que un super_admin que solo usa Psicología
# (sin pasar por "Volver a PIRE") pudiera ver y administrar esos clientes sin
# salir del look del módulo: estas rutas son una segunda fachada, propia de
# Psicología (require_role('super_admin', 'admin_psicologia') — a pedido
# explícito, 'admin_psicologia' también administra SMART on FHIR aunque no
# tenga acceso a ninguna otra parte de PIRE, ver Sección 39/40 del manual),
# que reutiliza tal cual OAuthClientManager/OAuthLaunchManager — la lógica de negocio y la
# seguridad del protocolo OAuth2/SMART no cambian en absoluto.
# =============================================================================
@psicologia_bp.route('/smart')
@login_required
@require_role('super_admin', 'admin_psicologia')
def smart_index():
    """Panel de SMART on FHIR dentro de Psicología: lista, en una sola
    pantalla, los clientes Backend Services y las apps Standalone Launch
    ya registrados (los mismos que se ven en /admin/oauth-clients y
    /admin/launch-clients del lado genérico de PIRE — es la misma tabla,
    solo con otra fachada)."""
    oauth_clients = OAuthClientManager().list_clients()
    launch_clients = OAuthLaunchManager().list_clients()
    return render_template(
        'psicologia/smart/index.html',
        oauth_clients=oauth_clients, launch_clients=launch_clients,
    )


@psicologia_bp.route('/smart/oauth-clients/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def smart_oauth_cliente_crear():
    """Registra un cliente Backend Services (sistema a sistema, sin
    usuario) — mismo formulario y misma validación que
    smart.crear_oauth_client, con plantilla propia de Psicología."""
    if request.method == 'POST':
        client_name = request.form.get('client_name', '').strip()
        public_key_pem = request.form.get('public_key_pem', '').strip()
        allowed_scopes = request.form.getlist('scopes')

        if not client_name or not public_key_pem or not allowed_scopes:
            flash('Debe indicar nombre, llave pública y al menos un scope.', 'danger')
            return render_template('psicologia/smart/oauth_cliente_crear.html', supported_scopes=SUPPORTED_SCOPES)

        try:
            client_id = OAuthClientManager().register_client(
                client_name, public_key_pem, allowed_scopes,
                created_by=session.get('username', 'desconocido'),
            )
            AuditManager().log_action(
                user_id=session.get('user_id', ''), username=session.get('username', ''),
                action='CREATE_OAUTH_CLIENT', resource_type='OAuthClient', resource_id=client_id,
                details=f"scopes={' '.join(allowed_scopes)} (desde Psicología)", ip_address=request.remote_addr, success=True,
            )
            flash(f'Cliente registrado. client_id: {client_id}', 'success')
            return redirect(url_for('psicologia.smart_index'))
        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('psicologia/smart/oauth_cliente_crear.html', supported_scopes=SUPPORTED_SCOPES)

    return render_template('psicologia/smart/oauth_cliente_crear.html', supported_scopes=SUPPORTED_SCOPES)


@psicologia_bp.route('/smart/oauth-clients/<client_id>/desactivar', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def smart_oauth_cliente_desactivar(client_id):
    OAuthClientManager().set_active(client_id, False)
    AuditManager().log_action(
        user_id=session.get('user_id', ''), username=session.get('username', ''),
        action='DEACTIVATE_OAUTH_CLIENT', resource_type='OAuthClient', resource_id=client_id,
        details='Desde Psicología', ip_address=request.remote_addr, success=True,
    )
    flash('Cliente desactivado.', 'success')
    return redirect(url_for('psicologia.smart_index'))


@psicologia_bp.route('/smart/launch-clients/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def smart_launch_cliente_crear():
    """Registra una app Standalone Launch (actúa en nombre de un usuario de
    PIRE ya autenticado) — mismo formulario y misma validación que
    smart.crear_launch_client, con plantilla propia de Psicología."""
    if request.method == 'POST':
        client_name = request.form.get('client_name', '').strip()
        redirect_uris_raw = request.form.get('redirect_uris', '').strip()
        allowed_scopes = request.form.getlist('scopes')
        redirect_uris = [u.strip() for u in redirect_uris_raw.splitlines() if u.strip()]

        if not client_name or not redirect_uris or not allowed_scopes:
            flash('Debe indicar nombre, al menos un redirect_uri y al menos un scope.', 'danger')
            return render_template('psicologia/smart/launch_cliente_crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES)

        try:
            client_id = OAuthLaunchManager().register_client(
                client_name, redirect_uris, allowed_scopes,
                created_by=session.get('username', 'desconocido'),
            )
            AuditManager().log_action(
                user_id=session.get('user_id', ''), username=session.get('username', ''),
                action='CREATE_OAUTH_LAUNCH_CLIENT', resource_type='OAuthLaunchClient', resource_id=client_id,
                details=f"scopes={' '.join(allowed_scopes)} (desde Psicología)", ip_address=request.remote_addr, success=True,
            )
            flash(f'Cliente registrado. client_id: {client_id}', 'success')
            return redirect(url_for('psicologia.smart_index'))
        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('psicologia/smart/launch_cliente_crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES)

    return render_template('psicologia/smart/launch_cliente_crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES)


@psicologia_bp.route('/smart/launch-clients/<client_id>/desactivar', methods=['POST'])
@login_required
@require_role('super_admin', 'admin_psicologia')
def smart_launch_cliente_desactivar(client_id):
    OAuthLaunchManager().set_active(client_id, False)
    AuditManager().log_action(
        user_id=session.get('user_id', ''), username=session.get('username', ''),
        action='DEACTIVATE_OAUTH_LAUNCH_CLIENT', resource_type='OAuthLaunchClient', resource_id=client_id,
        details='Desde Psicología', ip_address=request.remote_addr, success=True,
    )
    flash('Cliente desactivado.', 'success')
    return redirect(url_for('psicologia.smart_index'))


# =============================================================================
# REVISIÓN DEL SUPERVISOR SOBRE EL TRABAJO DE ESTUDIANTES EN PRÁCTICA
# -----------------------------------------------------------------------------
# Lo que un estudiante (estudiante_pregrado / estudiante_posgrado) guarda en
# una de las 8 secciones de historia clínica o en un anexo de consulta
# queda registrado como "pendiente" (ver _marcar_pendiente_si_estudiante y
# services/revisiones_estudiante_db.py). Para las 8 secciones, que no
# tienen bloqueo ni firma propia, el docente_supervisor simplemente entra a
# la misma pantalla (ya tiene permiso, ver decoradores arriba), corrige si
# hace falta con el mismo formulario y botón de siempre, y aquí aparte deja
# un comentario y aprueba. Para los anexos, que sí quedan bloqueados tras
# guardarse una vez, ver el bypass puntual del bloqueo en cada *_guardar
# cuando quien reenvía es un supervisor revisando algo todavía pendiente
# (buscar "es_revision_supervisor" en cada uno).
# =============================================================================

TIPO_REVISION_LABEL = {
    'antecedentes': 'Antecedentes', 'antecedentes_menor': 'Antecedentes (menor de edad)',
    'acude_servicio': 'Acude a Servicio', 'acude_servicio_menor': 'Acude a Servicio (menor de edad)',
    'anamnesis': 'Anamnesis', 'anamnesis_menor': 'Anamnesis (menor de edad)',
    'examen_mental': 'Examen Mental', 'examen_mental_menor': 'Examen Mental (menor de edad)',
    'indicadores_clinicos': 'Indicadores Clínicos (OPD-2)', 'indicadores_clinicos_menor': 'Indicadores Clínicos (menor de edad)',
    'analisis_observaciones': 'Análisis y Observaciones', 'analisis_observaciones_menor': 'Análisis y Observaciones (menor de edad)',
    'impresion_diagnostica': 'Impresión Diagnóstica', 'impresion_diagnostica_menor': 'Impresión Diagnóstica (menor de edad)',
    'evaluacion_plan': 'Evaluación y Plan', 'evaluacion_plan_menor': 'Evaluación y Plan (menor de edad)',
    'firma_historia_clinica': 'Firma de cierre de la historia clínica',
    'certificado_proceso_terapeutico': 'Anexo — Certificado de proceso terapéutico',
    'formato_remision': 'Anexo — Formato de remisión',
    'reporte_sesion_evolucion': 'Anexo — Reporte de sesión / evolución clínica',
    'desercion_terapia': 'Anexo — Deserción de terapia',
    'ampliacion_psicodinamica': 'Anexo — Ampliación desde la teoría psicodinámica',
    'informe_psicologico': 'Anexo — Informe psicológico',
}

# Las 8 secciones de historia clínica son por paciente (sin referencia_id);
# el resto de tipos en TIPO_REVISION_LABEL son anexos de consulta.
TIPOS_SECCION_PACIENTE = {
    'antecedentes': 'psicologia.antecedentes_paciente',
    'antecedentes_menor': 'psicologia.antecedentes_paciente_menor',
    'acude_servicio': 'psicologia.acude_servicio_paciente',
    'acude_servicio_menor': 'psicologia.acude_servicio_paciente_menor',
    'anamnesis': 'psicologia.anamnesis_paciente',
    'anamnesis_menor': 'psicologia.anamnesis_paciente_menor',
    'examen_mental': 'psicologia.examen_mental_paciente',
    'examen_mental_menor': 'psicologia.examen_mental_paciente_menor',
    'indicadores_clinicos': 'psicologia.indicadores_clinicos_paciente',
    'indicadores_clinicos_menor': 'psicologia.indicadores_clinicos_paciente_menor',
    'analisis_observaciones': 'psicologia.analisis_observaciones_paciente',
    'analisis_observaciones_menor': 'psicologia.analisis_observaciones_paciente_menor',
    'impresion_diagnostica': 'psicologia.impresion_diagnostica_paciente',
    'impresion_diagnostica_menor': 'psicologia.impresion_diagnostica_paciente_menor',
    'evaluacion_plan': 'psicologia.evaluacion_plan_paciente',
    'evaluacion_plan_menor': 'psicologia.evaluacion_plan_paciente_menor',
}


def _url_revision(fila):
    """A dónde manda el botón "Abrir" de la bandeja de supervisión: la
    pantalla de la sección para las 8 de historia clínica, la propia
    pantalla de firma para el cierre, o la consulta (con el anexo
    correspondiente ya abierto) para los anexos."""
    tipo = fila['tipo']
    if tipo in TIPOS_SECCION_PACIENTE:
        return url_for(TIPOS_SECCION_PACIENTE[tipo], patient_id=fila['fhir_patient_id'])
    if tipo == 'firma_historia_clinica':
        return url_for('psicologia.firma_historia_clinica_paciente', patient_id=fila['fhir_patient_id'])
    return url_for(
        'psicologia.consulta_detalle',
        patient_id=fila['fhir_patient_id'], consulta_id=fila['referencia_id'], abrir=tipo,
    )


def _nombre_paciente_seguro(fhir_patient_id):
    """'Nombres Apellido' del paciente, o un texto de respaldo si el
    recurso no se puede leer — el mismo patrón que ya usaban la bandeja
    y Mis envíos, extraído para reutilizarlo."""
    try:
        patient = PatientService.get_patient_by_id(fhir_patient_id)
        n = _nombre_paciente(patient)
        return f"{n['nombres']} {n['apellido_paterno']}".strip() or f"(paciente {fhir_patient_id})"
    except Exception:
        return f"(paciente {fhir_patient_id})"


def _puede_ver_detalle_estudiante(user_id):
    """Quién puede abrir la pantalla de detalle de un estudiante:
    - admin_psicologia: cualquier estudiante (vista global de coordinación,
      solo lectura);
    - docente_supervisor: solo los estudiantes de su propio grupo
      (users.supervisor_id)."""
    est = user_manager_psicologia.get_user_by_id(user_id)
    if not est or est.get('rol') not in ROLES_ESTUDIANTE_PRACTICA:
        return False
    if session.get('role') == 'admin_psicologia':
        return True
    return str(est.get('supervisor_id') or '') == str(session.get('user_id') or '')


def _emparejar_sesiones(eventos):
    """`eventos`: filas de audit_log (login / logout / login_failed) en
    orden ASC por timestamp. Empareja cada 'login' con su 'logout'
    siguiente. Devuelve (sesiones, intentos_fallidos), con sesiones de la
    más reciente a la más antigua. Un 'login' sin 'logout' (el estudiante
    cerró la pestaña) queda con salida = None."""
    sesiones = []
    fallidos = 0
    abierto = None
    for e in eventos:
        if e['action'] == 'login_failed':
            fallidos += 1
            continue
        if e['action'] == 'login':
            if abierto is not None:
                sesiones.append({'ingreso': abierto['timestamp'], 'salida': None,
                                 'ip': abierto['ip_address'], 'duracion_min': None})
            abierto = e
        elif e['action'] == 'logout' and abierto is not None:
            dur = (e['timestamp'] - abierto['timestamp']).total_seconds() / 60
            sesiones.append({'ingreso': abierto['timestamp'], 'salida': e['timestamp'],
                             'ip': abierto['ip_address'], 'duracion_min': int(round(dur))})
            abierto = None
    if abierto is not None:
        sesiones.append({'ingreso': abierto['timestamp'], 'salida': None,
                         'ip': abierto['ip_address'], 'duracion_min': None})
    sesiones.reverse()
    return sesiones, fallidos


@psicologia_bp.route('/supervision/pendientes')
@login_required
@require_role('docente_supervisor', 'admin_psicologia')
def supervision_pendientes():
    """Pantalla de "Revisión de estudiantes":
    - docente_supervisor: SUS estudiantes (users.supervisor_id) y lo
      pendiente de su grupo, con opción de revisar y aprobar.
    - admin_psicologia: TODOS los estudiantes de todos los supervisores y
      todo lo pendiente, en solo lectura (no aprueba ni corrige — ver el
      before_request de este blueprint).
    A pedido de UNICOC, super_admin no accede a esta pantalla."""
    es_admin = session.get('role') == 'admin_psicologia'
    mi_id = session.get('user_id')
    practitioner_service = PractitionerService()

    if es_admin:
        estudiantes_rows = [
            e for e in user_manager_psicologia.get_all_users()
            if e.get('rol') in ROLES_ESTUDIANTE_PRACTICA
        ]
        resumen = revisiones_estudiante_db.resumen_por_estudiante_todos()
        filas = revisiones_estudiante_db.listar_pendientes()
    else:
        estudiantes_rows = [
            e for e in user_manager_psicologia.listar_por_supervisor(mi_id)
            if e.get('rol') in ROLES_ESTUDIANTE_PRACTICA
        ]
        resumen = revisiones_estudiante_db.resumen_por_estudiante(mi_id)
        filas = revisiones_estudiante_db.listar_pendientes(supervisor_id=mi_id)

    estudiantes = []
    for e in estudiantes_rows:
        nombre = e['user_name']
        if e.get('practitioner_id'):
            pr = practitioner_service.get_practitioner(e['practitioner_id'])
            if pr:
                r = practitioner_service.format_practitioner_summary(pr)
                if r.get('full_name', '').strip():
                    nombre = r['full_name']
        agg = resumen.get(str(e['id_user']))
        estudiantes.append({
            'id_user': e['id_user'],
            'user_name': e['user_name'],
            'nombre': nombre,
            'total': agg['total'] if agg else 0,
            'pendientes': agg['pendientes'] if agg else 0,
            'ultimo': agg['ultimo_creado_en'] if agg else None,
        })
    estudiantes.sort(key=lambda x: (-x['pendientes'], x['nombre'].lower()))

    pendientes = [{
        'fila': fila,
        'nombre_paciente': _nombre_paciente_seguro(fila['fhir_patient_id']),
        'tipo_label': TIPO_REVISION_LABEL.get(fila['tipo'], fila['tipo']),
        'url': _url_revision(fila),
    } for fila in filas]

    return render_template('psicologia/supervision/pendientes.html',
                           estudiantes=estudiantes, pendientes=pendientes, es_admin=es_admin)


@psicologia_bp.route('/supervision/estudiante/<user_id>')
@login_required
@require_role('docente_supervisor', 'admin_psicologia')
def supervision_estudiante(user_id):
    """Detalle de un estudiante: todo lo que ha diligenciado (con la hora
    en que lo hizo y su estado) y su historial de ingresos/salidas. El
    docente_supervisor solo entra a los de su grupo; admin_psicologia
    entra a cualquiera (solo lectura)."""
    if not _puede_ver_detalle_estudiante(user_id):
        flash('No tiene acceso al detalle de ese estudiante.', 'danger')
        return redirect(url_for('psicologia.supervision_pendientes'))

    est = user_manager_psicologia.get_user_by_id(user_id)
    nombre = est['user_name']
    documento = ''
    if est.get('practitioner_id'):
        pr = PractitionerService().get_practitioner(est['practitioner_id'])
        if pr:
            r = PractitionerService().format_practitioner_summary(pr)
            nombre = r.get('full_name', '').strip() or est['user_name']
            documento = r.get('identifier', '')

    filas = revisiones_estudiante_db.mis_envios(user_id)
    actividad = [{
        'fila': fila,
        'nombre_paciente': _nombre_paciente_seguro(fila['fhir_patient_id']),
        'tipo_label': TIPO_REVISION_LABEL.get(fila['tipo'], fila['tipo']),
        'url': _url_revision(fila),
    } for fila in filas]

    sesiones, intentos_fallidos = _emparejar_sesiones(
        AuditManager().get_login_history(user_id)
    )

    return render_template(
        'psicologia/supervision/estudiante.html',
        estudiante={'id_user': user_id, 'user_name': est['user_name'], 'nombre': nombre,
                    'documento': documento, 'rol': est['rol'], 'creado_en': est.get('create_datetime')},
        actividad=actividad, sesiones=sesiones, intentos_fallidos=intentos_fallidos,
    )


@psicologia_bp.route('/pacientes/<patient_id>/revision/<tipo>/aprobar', methods=['POST'])
@login_required
@require_role('docente_supervisor')
def aprobar_revision_seccion(patient_id, tipo):
    """Aprueba una de las 8 secciones de historia clínica que un
    estudiante dejó pendiente (para los anexos, la aprobación ocurre al
    reenviar su propio formulario — ver "es_revision_supervisor" en cada
    *_guardar). El supervisor ya pudo corregir el contenido en la misma
    pantalla, con el formulario y botón de guardar de siempre, antes de
    llegar aquí; esto solo dejar constancia de quién revisó, cuándo, y con
    qué comentario. Solo el docente_supervisor del grupo del estudiante
    que lo diligenció puede aprobarlo."""
    revision = revisiones_estudiante_db.obtener_estado(patient_id, tipo)
    if not revision or revision['estado'] != 'pendiente':
        flash('No hay nada pendiente de revisión ahí.', 'warning')
        return redirect(request.referrer or url_for('psicologia.home'))
    if not _puede_revisar_pendiente(revision):
        flash('Ese pendiente es de un estudiante que no pertenece a su grupo.', 'danger')
        return redirect(request.referrer or url_for('psicologia.supervision_pendientes'))

    nombre_sup, documento_sup = _datos_firma_profesional()
    revisiones_estudiante_db.aprobar(
        revision['id'], session.get('user_id'), nombre_sup, documento_sup,
        request.form.get('comentario_supervisor', '').strip(), None,
    )
    AppLogger.log_patient_action(
        'APROBAR_REVISION_ESTUDIANTE_PSICOLOGIA', patient_id, request.remote_addr,
        details=f"Sección: {tipo}", registrar_auditoria=True,
    )
    flash('Revisado y aprobado.', 'success')
    return redirect(request.referrer or url_for(TIPOS_SECCION_PACIENTE.get(tipo, 'psicologia.home'), patient_id=patient_id))


@psicologia_bp.route('/mis-envios')
@login_required
@require_role('estudiante_pregrado', 'estudiante_posgrado')
def mis_envios():
    """Lista todo lo que el estudiante autenticado ha enviado a revisión,
    con su estado y el comentario del supervisor una vez aprobado."""
    filas = revisiones_estudiante_db.mis_envios(session.get('user_id'))
    envios = []
    for fila in filas:
        try:
            patient = PatientService.get_patient_by_id(fila['fhir_patient_id'])
            n = _nombre_paciente(patient)
            nombre_paciente = f"{n['nombres']} {n['apellido_paterno']}".strip()
        except Exception:
            nombre_paciente = f"(paciente {fila['fhir_patient_id']})"
        envios.append({
            'fila': fila,
            'nombre_paciente': nombre_paciente,
            'tipo_label': TIPO_REVISION_LABEL.get(fila['tipo'], fila['tipo']),
        })
    return render_template('psicologia/estudiantes/mis_envios.html', envios=envios)


# =============================================================================
# ROL "ESTUDIANTE SISTEMAS" — vista académica de solo lectura
# -----------------------------------------------------------------------------
# Pensado para estudiantes de Ingeniería de Sistemas que van a estudiar el
# modelo de datos clínico, no la práctica clínica en sí. Deliberadamente
# acotado mientras se termina de definir el alcance completo:
#   - Lista de pacientes ANONIMIZADA (solo el id interno de FHIR, nunca
#     nombre ni número de documento).
#   - Desde ahí, solo pueden ver los Antecedentes ya guardados — ninguna
#     otra sección, y nunca la ficha de identificación.
#   - Es de solo lectura: estas rutas no aceptan POST, ni siquiera para
#     una sección todavía vacía.
# Rutas completamente separadas de las que usa el rol psicólogo, a
# propósito — evita mezclar esta lógica de acceso restringido con las
# rutas ya existentes (que sí permiten editar).
# =============================================================================

@psicologia_bp.route('/estudiantes/pacientes')
@login_required
@require_role('estudiante_sistemas')
def estudiantes_listar_pacientes():
    """Lista anonimizada de pacientes: solo el id interno de FHIR."""
    try:
        pacientes = PatientService.get_all_patients()
        ids = sorted(p['id'] for p in pacientes)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.estudiantes_listar_pacientes')
        flash('No se pudo cargar la lista de pacientes. Intente de nuevo.', 'danger')
        ids = []

    return render_template('psicologia/estudiantes/listar.html', ids=ids)


@psicologia_bp.route('/estudiantes/pacientes/<patient_id>/antecedentes')
@login_required
@require_role('estudiante_sistemas')
def estudiantes_ver_antecedentes(patient_id):
    """Vista de solo lectura de los Antecedentes de un paciente, sin
    ningún dato de identificación — ni siquiera el nombre."""
    try:
        vista = build_antecedentes_view(patient_id)
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.estudiantes_ver_antecedentes')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.estudiantes_listar_pacientes'))

    return render_template(
        'psicologia/estudiantes/antecedentes.html',
        vista=vista, patient_id=patient_id,
    )

