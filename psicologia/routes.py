import os
from datetime import datetime

from flask import render_template, request, flash, redirect, url_for, session, send_file
from werkzeug.datastructures import ImmutableMultiDict

from . import psicologia_bp
from auth.decorators import login_required, require_role
from auth.audit_manager import AuditManager
from utils.logger import AppLogger
from services import pacientes_locales_db
from services.patient_service import PatientService
from services.patient_rda_service import PatientRDAService
from services.patient_form_helper import cargar_todos_los_catalogos, extraer_datos_formulario, cargar_catalogo
from services.antecedentes_form_helper import (
    cargar_catalogos_clinicos, extraer_datos_antecedentes,
    SUBSECCIONES_FISICA, SUBSECCIONES_MENTAL, AREAS_ANTECEDENTE, PARENTESCO_OPCIONES, SPA_SUSTANCIAS,
    FRECUENCIAS_SPA, RIESGO_SUICIDA_TIPOS, DURACION_TRISTEZA_PROFUNDA,
)
from services.antecedentes_service import AntecedentesService
from services.antecedentes_view_helper import build_antecedentes_view
from services.acude_servicio_form_helper import extraer_datos_acude_servicio, TIPO_PACIENTE_OPCIONES
from services.acude_servicio_service import AcudeServicioService
from services.acude_servicio_view_helper import build_acude_servicio_view
from services.anamnesis_form_helper import extraer_datos_anamnesis, AREA_AJUSTE_CAMPOS, PREGUNTAS_COMPLEMENTARIAS_CAMPOS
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
from services.ampliacion_psicodinamica_pdf import generar_pdf as generar_pdf_ampliacion_psicodinamica
from services import informe_psicologico_db
from services.informe_psicologico_pdf import generar_pdf as generar_pdf_informe_psicologico


CATALOGOS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'catalogos')

# Traducción legible de las acciones registradas en audit_log para mostrarlas
# en la interfaz de auditoría por paciente (Super Admin). Si una acción no
# está en este diccionario se muestra tal cual (fallback en el template).
ACCIONES_AUDITORIA = {
    'CREATE_PATIENT_PSICOLOGIA': 'Identificación del paciente creada',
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
}

# La tabla local se asegura una sola vez al cargar el módulo (mismo patrón
# que UserManager._ensure_table_exists() en el resto de PIRE).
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
informe_psicologico_db.ensure_table_exists()


@psicologia_bp.route('/')
@login_required
@require_role('psicologo', 'super_admin')
def home():
    """Página de inicio del módulo de Psicología."""
    return render_template('psicologia/home.html')


@psicologia_bp.route('/pacientes', methods=['GET', 'POST'])
@login_required
@require_role('psicologo', 'super_admin')
def listar_pacientes():
    """Lista todos los pacientes con opción de búsqueda por número de
    documento (mismo patrón que /listar en el resto de PIRE).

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
                pacientes = [p for p in pacientes if busqueda.lower() in p['documento'].lower()]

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
@require_role('psicologo', 'super_admin')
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

    return render_template('psicologia/pacientes/ficha.html', patient=patient_view)


@psicologia_bp.route('/auditoria', methods=['GET', 'POST'])
@login_required
@require_role('super_admin')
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
@require_role('super_admin')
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


@psicologia_bp.route('/pacientes/<patient_id>/asistencia')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
def consultas_paciente(patient_id):
    """Historial de consultas / atención médica de un paciente. Cada
    consulta es un evento independiente con su propia fecha — a
    diferencia de las 8 secciones de la historia clínica, que son de
    reemplazo (un solo snapshot vigente por paciente)."""
    anexos_sesion_keys = {a['key'] for a in ANEXOS_DISPONIBLES if a.get('grupo', 'sesion') != 'situacional'}
    try:
        patient = PatientService.get_patient_by_id(patient_id)
        paciente = _nombre_paciente(patient)
        consultas = consultas_db.obtener_consultas_paciente(patient_id)
        for consulta in consultas:
            anexos = consultas_db.obtener_anexos_consulta(consulta['id'])
            # El contador "X/Y completados" solo tiene en cuenta los anexos
            # que se esperan diligenciar en toda consulta ('sesion'); los
            # 'situacional' (Formato de remisión, Cierre de caso, Deserción
            # de terapia) no cuentan porque no se llenan en cada sesión —
            # de lo contrario el listado daría la impresión de que siempre
            # falta algo por hacer.
            consulta['total_anexos'] = len(anexos_sesion_keys)
            consulta['anexos_completados'] = sum(
                1 for key, estado in anexos.items()
                if estado == 'completado' and key in anexos_sesion_keys
            )
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.consultas_paciente')
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.listar_pacientes'))

    return render_template(
        'psicologia/consultas/listar.html', paciente=paciente,
        patient_id=patient_id, consultas=consultas,
    )


@psicologia_bp.route('/pacientes/<patient_id>/consultas/nueva', methods=['POST'])
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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
    cierre_caso = cierre_caso_db.obtener_por_consulta(consulta_id)
    desercion_terapia = desercion_terapia_db.obtener_por_consulta(consulta_id)
    ampliacion_psicodinamica = ampliacion_psicodinamica_db.obtener_por_consulta(consulta_id)
    informe_psicologico = informe_psicologico_db.obtener_por_consulta(consulta_id)
    numero_sesion_preview_informe = (
        informe_psicologico['numero_sesion'] if informe_psicologico
        else informe_psicologico_db.contar_informes_paciente(patient_id) + 1
    )
    anexos_estado = consultas_db.obtener_anexos_consulta(consulta_id)

    return render_template(
        'psicologia/consultas/detalle.html', paciente=paciente, patient_id=patient_id,
        consulta=consulta, anexos_disponibles=ANEXOS_DISPONIBLES, anexos_estado=anexos_estado,
        certificado=certificado, numero_sesion_preview=numero_sesion_preview,
        remision=remision, reporte_sesion=reporte_sesion, cierre_caso=cierre_caso,
        desercion_terapia=desercion_terapia, ampliacion_psicodinamica=ampliacion_psicodinamica,
        informe_psicologico=informe_psicologico, numero_sesion_preview_informe=numero_sesion_preview_informe,
        fecha_inicio_proceso=primera_consulta['fecha_consulta'] if primera_consulta else None,
        edad_actual=_edad_actual(paciente.get('fecha_nacimiento')),
        abrir_anexo=request.args.get('abrir'), alerta=request.args.get('alerta'),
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


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/certificado-proceso', methods=['POST'])
@login_required
@require_role('psicologo', 'super_admin')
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

    if certificado_proceso_db.obtener_por_consulta(consulta_id):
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
        flash('Certificado de proceso terapéutico guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.certificado_proceso_guardar')
        flash('No se pudo guardar el certificado. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/certificado-proceso/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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

    if remision_db.obtener_por_consulta(consulta_id):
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
        flash('Formato de remisión guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.remision_guardar')
        flash('No se pudo guardar la remisión. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/remision/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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

    if reporte_sesion_db.obtener_por_consulta(consulta_id):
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
        flash('Reporte de sesión / evolución clínica guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.reporte_sesion_guardar')
        flash('No se pudo guardar el reporte de sesión. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/reporte-sesion/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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

    if desercion_terapia_db.obtener_por_consulta(consulta_id):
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
        flash('Deserción de terapia guardada y firmada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.desercion_terapia_guardar')
        flash('No se pudo guardar la deserción de terapia. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/desercion-terapia/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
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

    if ampliacion_psicodinamica_db.obtener_por_consulta(consulta_id):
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

    try:
        ampliacion_psicodinamica_db.guardar(
            consulta_id, patient_id, paciente.get('numero_documento') or '', datos,
            session.get('username', 'desconocido'),
        )
        consultas_db.marcar_anexo_completado(consulta_id, 'ampliacion_psicodinamica')
        AppLogger.log_patient_action(
            'GUARDAR_AMPLIACION_PSICODINAMICA_PSICOLOGIA', patient_id, request.remote_addr,
            details=f"Consulta: {consulta_id}", registrar_auditoria=True,
        )
        flash('Ampliación desde la teoría psicodinámica guardada.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.ampliacion_psicodinamica_guardar')
        flash('No se pudo guardar la ampliación psicodinámica. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/ampliacion-psicodinamica/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-psicologico', methods=['POST'])
@login_required
@require_role('psicologo', 'super_admin')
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

    if informe_psicologico_db.obtener_por_consulta(consulta_id):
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
        flash('Informe psicológico guardado y firmado.', 'success')
    except Exception as e:
        AppLogger.log_error(e, 'psicologia.informe_psicologico_guardar')
        flash('No se pudo guardar el informe psicológico. Intente de nuevo.', 'danger')

    return redirect(url_for('psicologia.consulta_detalle', patient_id=patient_id, consulta_id=consulta_id))


@psicologia_bp.route('/pacientes/<patient_id>/consultas/<consulta_id>/informe-psicologico/pdf')
@login_required
@require_role('psicologo', 'super_admin')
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
@require_role('psicologo', 'super_admin')
def crear_paciente():
    """Formulario de identificación del paciente (perfil PatientRDA)."""
    catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)

    if request.method == 'POST':
        data, errores = extraer_datos_formulario(request.form, catalogos)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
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

            return redirect(url_for('psicologia.antecedentes_paciente', patient_id=created_patient['id']))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
            )

        except Exception as e:
            AppLogger.log_error(e, 'psicologia.crear_paciente')
            flash('No se pudo guardar la identificación del paciente. Intente de nuevo.', 'danger')
            return render_template(
                'psicologia/pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
            )

    return render_template(
        'psicologia/pacientes/identificacion.html',
        catalogos=catalogos,
        data=ImmutableMultiDict({}),
    )


@psicologia_bp.route('/pacientes/borrar', methods=['GET', 'POST'])
@login_required
@require_role('psicologo', 'super_admin')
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


# Documento del paciente de prueba fijo usado por las rutas /pruebas/... de
# más abajo (atajo interno para no tener que llenar Identificación cada vez
# que se prueba un cambio).
TEST_DOCUMENTO_PRUEBA = '0000000001'


@psicologia_bp.route('/pacientes/<patient_id>/antecedentes', methods=['GET', 'POST'])
@login_required
@require_role('psicologo', 'super_admin')
def antecedentes_paciente(patient_id):
    """Formulario de Antecedentes (Personales, Familiares, SPA, Riesgo
    suicida) — segundo paso de la historia clínica, después de la
    identificación del paciente. Siempre editable, sin importar si ya
    tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_antecedentes_view(patient_id)

    catalogos_clinicos = cargar_catalogos_clinicos(CATALOGOS_DIR)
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
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        data = extraer_datos_antecedentes(request.form, catalogos_clinicos)
        farmacologicos_precargados = [
            {'codigo': f['codigo_mipresinn'], 'principio_activo': f['principio_activo']}
            for f in data['farmacologicos']
        ]

        try:
            advertencias = AntecedentesService.guardar_antecedentes(patient_id, data)

            AppLogger.log_patient_action('CREATE_ANTECEDENTES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
                **contexto_comun,
            )

    return render_template(
        'psicologia/pacientes/antecedentes.html',
        data=ImmutableMultiDict({}),
        farmacologicos_precargados=[],
        **contexto_comun,
    )


@psicologia_bp.route('/pacientes/<patient_id>/acude-servicio', methods=['GET', 'POST'])
@login_required
@require_role('psicologo', 'super_admin')
def acude_servicio_paciente(patient_id):
    """Sección corta "Acude a Servicio" (tipo de paciente + quién remite) —
    siguiente paso después de Antecedentes. Siempre editable, sin importar
    si ya tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_acude_servicio_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipo_paciente_opciones': TIPO_PACIENTE_OPCIONES,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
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


@psicologia_bp.route('/pacientes/<patient_id>/anamnesis', methods=['GET', 'POST'])
@login_required
@require_role('psicologo', 'super_admin')
def anamnesis_paciente(patient_id):
    """Anamnesis psicológica, motivo de consulta, área de ajuste y preguntas
    complementarias — siguiente paso después de Acude a Servicio. Siempre
    editable, sin importar si ya tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_anamnesis_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'area_ajuste_campos': AREA_AJUSTE_CAMPOS,
        'preguntas_complementarias_campos': PREGUNTAS_COMPLEMENTARIAS_CAMPOS,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        campos = extraer_datos_anamnesis(request.form)

        try:
            advertencias = AnamnesisService.guardar_anamnesis(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANAMNESIS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
@require_role('psicologo', 'super_admin')
def examen_mental_paciente(patient_id):
    """13 subsecciones del examen mental — siguiente paso después de
    Anamnesis. Siempre editable, sin importar si ya tiene datos
    guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_examen_mental_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'secciones': EXAMEN_MENTAL_SECCIONES,
        'curso_pensamiento': CURSO_PENSAMIENTO,
        'contenido_pensamiento': CONTENIDO_PENSAMIENTO,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        secciones_diligenciadas = extraer_datos_examen_mental(request.form)

        try:
            advertencias = ExamenMentalService.guardar_examen_mental(patient_id, secciones_diligenciadas)
            AppLogger.log_patient_action('CREATE_EXAMEN_MENTAL_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
@require_role('psicologo', 'super_admin')
def indicadores_clinicos_paciente(patient_id):
    """Indicadores clínicos para formulación psicodinámica (4 Ejes,
    adaptados del OPD-2) — siguiente paso después de Examen Mental.
    Siempre editable, sin importar si ya tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_indicadores_clinicos_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'ejes': EJES,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        preguntas = extraer_datos_indicadores_clinicos(request.form)

        try:
            advertencias = IndicadoresClinicosService.guardar(patient_id, preguntas)
            AppLogger.log_patient_action('CREATE_INDICADORES_CLINICOS_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
@require_role('psicologo', 'super_admin')
def analisis_observaciones_paciente(patient_id):
    """Análisis y observaciones del profesional que interviene — siguiente
    paso después de Indicadores Clínicos. Siempre editable, sin importar
    si ya tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_analisis_observaciones_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'campos': ANALISIS_OBSERVACIONES_CAMPOS,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        campos = extraer_datos_analisis_observaciones(request.form)

        try:
            advertencias = AnalisisObservacionesService.guardar(patient_id, campos)
            AppLogger.log_patient_action('CREATE_ANALISIS_OBSERVACIONES_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
@require_role('psicologo', 'super_admin')
def impresion_diagnostica_paciente(patient_id):
    """Impresión diagnóstica (Descriptiva CIE-11, Descriptiva DSM-V,
    Estructural psicodinámica OPD-2) — siguiente paso después de Análisis
    y Observaciones. Siempre editable, sin importar si ya tiene datos
    guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_impresion_diagnostica_view(patient_id)

    catalogo_cie10 = cargar_catalogo(CATALOGOS_DIR, 'cie10')
    catalogo_cie11 = cargar_catalogo(CATALOGOS_DIR, 'cie11')
    catalogo_dsm5 = cargar_catalogo(CATALOGOS_DIR, 'dsm5')

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'catalogo_cie10': catalogo_cie10,
        'catalogo_cie11': catalogo_cie11,
        'catalogo_dsm5': catalogo_dsm5,
        'opd2_ejes': OPD2_EJES,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        data = extraer_datos_impresion_diagnostica(request.form, catalogo_cie10, catalogo_cie11, catalogo_dsm5)

        try:
            advertencias = ImpresionDiagnosticaService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_IMPRESION_DIAGNOSTICA_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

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
@require_role('psicologo', 'super_admin')
def evaluacion_plan_paciente(patient_id):
    """Evaluación y plan terapéutico (10.1 Evaluación psicológica, 10.2 Tipo
    de tratamiento, 10.3 Plan de intervención propuesto) — última sección
    de la historia clínica, siguiente paso después de Impresión Diagnóstica.
    Siempre editable, sin importar si ya tiene datos guardados."""
    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception:
        flash('No se encontró el paciente indicado.', 'danger')
        return redirect(url_for('psicologia.home'))

    vista = build_evaluacion_plan_view(patient_id)

    contexto_comun = {
        'paciente': _nombre_paciente(patient),
        'patient_id': patient_id,
        'tipos_tratamiento': TIPOS_TRATAMIENTO,
        'vista': vista,
        'solo_lectura': False,
    }

    if request.method == 'POST':
        data = extraer_datos_evaluacion_plan(request.form)

        try:
            advertencias = EvaluacionPlanService.guardar(patient_id, data)
            AppLogger.log_patient_action('CREATE_EVALUACION_PLAN_PSICOLOGIA', patient_id, request.remote_addr, registrar_auditoria=True)

            flash('Evaluación y plan terapéutico guardados exitosamente.', 'success')
            for adv in advertencias:
                flash(adv, 'warning')

            return redirect(url_for('psicologia.home'))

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


# =============================================================================
# RUTA TEMPORAL — SOLO PARA PRUEBAS
# -----------------------------------------------------------------------------
# Reutiliza (o crea la primera vez) un paciente de prueba fijo y salta
# directo al formulario de la sección correspondiente, para no tener que
# llenar Identificación cada vez que se prueba un cambio. Antes de
# redirigir, borra lo que esa sección ya tuviera guardada para ese
# paciente (usando el mismo <Servicio>.limpiar() que el propio guardado
# usa como paso de reemplazo) — así el botón de prueba siempre entrega un
# formulario en blanco, sin importar cuántas veces se haya usado antes.
# Quitar esta ruta y el botón correspondiente en home.html cuando ya no se
# necesite.
# =============================================================================
TEST_FORM_PACIENTE_PRUEBA = ImmutableMultiDict([
    ('nombres', 'PACIENTE'), ('apellido_paterno', 'DE'), ('apellido_materno', 'PRUEBA'),
    ('tipo_documento', 'CC'), ('numero_documento', TEST_DOCUMENTO_PRUEBA),
    ('fecha_nacimiento', '1990-01-01'), ('lugar_nacimiento', 'CO'), ('nacionalidad', 'CO'),
    ('identidad_genero', 'otro'), ('sexo_biologico', '03'),
    ('grupo_etnico', '99'), ('discapacidad', '08'),
    ('escolaridad', 'Universitaria'), ('estado_civil', 'soltero'),
    ('ocupacion', ''), ('empresa_institucion', ''),
    ('municipio_residencia', 'MEDELLÍN, ANTIOQUIA'), ('zona_residencia', '01'),
    ('direccion_residencia', 'CALLE DE PRUEBA 123'),
    ('telefono_prefijo', '+57'), ('telefono_numero', '3000000000'),
    ('correo_electronico', 'prueba@pire.local'),
    ('eps', 'ESS024 / EPS042'), ('tipo_afiliado', 'C'), ('regimen', 'contributivo'),
])


@psicologia_bp.route('/pruebas/antecedentes')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_antecedentes():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    AntecedentesService.limpiar(patient['id'])
    return redirect(url_for('psicologia.antecedentes_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/acude-servicio')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_acude_servicio():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    AcudeServicioService.limpiar(patient['id'])
    return redirect(url_for('psicologia.acude_servicio_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/anamnesis')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_anamnesis():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    AnamnesisService.limpiar(patient['id'])
    return redirect(url_for('psicologia.anamnesis_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/examen-mental')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_examen_mental():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    ExamenMentalService.limpiar(patient['id'])
    return redirect(url_for('psicologia.examen_mental_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/indicadores-clinicos')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_indicadores_clinicos():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    IndicadoresClinicosService.limpiar(patient['id'])
    return redirect(url_for('psicologia.indicadores_clinicos_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/analisis-observaciones')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_analisis_observaciones():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    AnalisisObservacionesService.limpiar(patient['id'])
    return redirect(url_for('psicologia.analisis_observaciones_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/impresion-diagnostica')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_impresion_diagnostica():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    ImpresionDiagnosticaService.limpiar(patient['id'])
    return redirect(url_for('psicologia.impresion_diagnostica_paciente', patient_id=patient['id']))


@psicologia_bp.route('/pruebas/evaluacion-plan')
@login_required
@require_role('psicologo', 'super_admin')
def prueba_evaluacion_plan():
    """SOLO PARA PRUEBAS. Ver comentario arriba."""
    patient = PatientService.search_by_identifier(TEST_DOCUMENTO_PRUEBA)
    if not patient:
        catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)
        data, errores = extraer_datos_formulario(TEST_FORM_PACIENTE_PRUEBA, catalogos)
        if errores:
            flash('No se pudo crear el paciente de prueba: ' + '; '.join(errores), 'danger')
            return redirect(url_for('psicologia.home'))
        patient, _ = PatientRDAService.crear_paciente(data, creado_por=session.get('username', 'prueba'))

    EvaluacionPlanService.limpiar(patient['id'])
    return redirect(url_for('psicologia.evaluacion_plan_paciente', patient_id=patient['id']))
