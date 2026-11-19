# =============================================================================
# PIRE MAIN APPLICATION CONTROLLER
# -----------------------------------------------------------------------------
# This file is the main entry point of the PIRE platform.
# It initializes the Flask application, configures session handling,
# exposes the main HTTP routes, and orchestrates communication between
# the user interface, internal services, and the external HAPI FHIR server.
#
# In architectural terms, this module acts as the central coordination layer:
# - It manages authentication and authorization.
# - It controls patient and observation workflows.
# - It integrates real-time wearable capture from the T800 Ultra 2.
# - It delegates domain logic to the service layer.
# =============================================================================

from flask import Flask, render_template, request, flash, redirect, url_for, session
from flask_session import Session
from flask_wtf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import jsonify

from config.settings import SECRET_KEY, DEBUG, TIPOS_DOCUMENTO_VALIDOS
from services.patient_service import PatientService
from services.observation_service import ObservationService
from services.practitioner_service import PractitionerService
from services.t800_observation_service import T800ObservationService
from services.patient_rda_service import PatientRDAService
from services.patient_form_helper import cargar_todos_los_catalogos, extraer_datos_formulario
from services.patient_view_helper import build_patient_view, build_patient_form_data
from services.antecedentes_view_helper import build_antecedentes_view
from services import pacientes_locales_db

from utils.logger import AppLogger
from utils.validators import PatientValidator

from auth.auth_service import AuthService, ROLE_HOME
from auth.decorators import login_required, require_role, require_permission
from auth.user_manager import UserManager
from auth.audit_manager import AuditManager

from psicologia import psicologia_bp
from smart import smart_bp
from imagenes.routes import imagenes_bp

import os
import shutil
import time
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.datastructures import ImmutableMultiDict


app = Flask(__name__)
# La app corre detrás de un único proxy nginx (ver /etc/nginx/sites-available/pire),
# que agrega X-Forwarded-For/X-Forwarded-Proto. Sin esto, request.remote_addr
# siempre seria 127.0.0.1 para cualquier visitante externo, rompiendo el
# rate limiting por IP y la trazabilidad de auditoria por IP real.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=0, x_port=0, x_prefix=0)
app.secret_key = SECRET_KEY
csrf = CSRFProtect(app)
limiter = Limiter(app=app, key_func=get_remote_address, storage_uri="memory://", default_limits=[])

app.config['DEBUG'] = DEBUG
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_FILE_DIR'] = 'flask_session'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
# El token CSRF vive lo mismo que la sesion. Con el valor por defecto de
# Flask-WTF (3600 s) el monitoreo automatico del T800 en modo "cada hora" o
# "cada 6 horas" fallaba SIEMPRE en su primer guardado: la pagina reusa el
# token generado al cargarse y el primer envio sale una hora despues.
app.config['WTF_CSRF_TIME_LIMIT'] = None

if os.path.exists('flask_session'):
    # gunicorn arranca varios workers en paralelo y cada uno importa este
    # módulo por separado, así que todos llegan aquí casi al mismo tiempo.
    # Si dos workers intentan borrar la misma carpeta a la vez, uno de ellos
    # se encuentra archivos/directorios que el otro ya eliminó y truena con
    # PermissionError/FileNotFoundError. La limpieza es de todas formas
    # "mejor esfuerzo" (solo purga sesiones viejas al arrancar) — basta con
    # que UN worker la complete, así que los demás simplemente ignoran el
    # error de la carrera en lugar de tumbar el proceso completo.
    # Solo se purgan las sesiones sin uso en las ultimas 24 h: borrar la
    # carpeta entera en cada arranque cerraba la sesion de todos los usuarios
    # con cada despliegue y cortaba en silencio los monitoreos en curso.
    import time as _time
    _limite_sesion = _time.time() - 24 * 3600
    for _raiz, _dirs, _archivos in os.walk('flask_session'):
        for _archivo in _archivos:
            _ruta = os.path.join(_raiz, _archivo)
            try:
                if os.path.getmtime(_ruta) < _limite_sesion:
                    os.remove(_ruta)
            except (FileNotFoundError, PermissionError, OSError):
                pass

Session(app)

app.register_blueprint(psicologia_bp)

app.register_blueprint(smart_bp)
app.register_blueprint(imagenes_bp)
# /oauth/token es un endpoint machine-to-machine (SMART Backend Services):
# el cliente se autentica con un client_assertion JWT firmado, no con una
# sesion de navegador, asi que el CSRF token de Flask-WTF (pensado para
# formularios con cookie de sesion) no aplica ahi. El resto de smart_bp
# (las rutas de administracion /admin/oauth-clients, que si son
# formularios de navegador con sesion) mantiene la proteccion CSRF normal.
csrf.exempt(app.view_functions['smart.token_endpoint'])
# Write attempts on the read-only SMART FHIR proxy come from external servers, not
# browser forms: they must reach the handler that refuses and audits them.
csrf.exempt(app.view_functions['smart.fhir_proxy_write_denied'])

CATALOGOS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'catalogos')

logger = AppLogger.setup_logger()

auth_service = AuthService()
user_manager = UserManager()
audit_manager = AuditManager()
practitioner_service = PractitionerService()


def _login_rate_limit_key():
    """Limita por IP + usuario intentado, para no bloquear a otros usuarios
    que compartan la misma IP (ej. una misma oficina o NAT)."""
    username = request.form.get('username', '').strip().lower()
    return f"{get_remote_address()}:{username}"


@app.errorhandler(429)
def ratelimit_handler(e):
    """Respuesta consistente con el resto de la app cuando se exceden los
    intentos de login permitidos."""
    username = request.form.get('username', '').strip()
    audit_manager.log_action(
        user_id='unknown',
        username=username or 'unknown',
        action='login_rate_limited',
        ip_address=request.remote_addr,
        success=False
    )
    flash('Demasiados intentos fallidos. Intente de nuevo en unos minutos.', 'danger')
    return render_template('login.html'), 429


# Rol 'apps_externas': solo puede iniciar sesion para autorizar apps SMART
# (Standalone Launch). Cualquier otra pagina de PIRE lo devuelve a su
# pantalla informativa y queda auditado: si alguien usa esas credenciales
# para intentar entrar a la plataforma, el intento se ve en la auditoria.
APPS_ONLY_ALLOWED_ENDPOINTS = {
    'login', 'logout', 'static', 'solo_apps_inicio',
    'smart.authorize', 'smart.authorize_consent', 'smart.token_endpoint',
    'smart.smart_configuration', 'smart.jwks',
    'smart.fhir_proxy_search', 'smart.fhir_proxy_read', 'smart.fhir_proxy_write_denied',
}


@app.before_request
def _restringir_rol_solo_apps():
    if session.get('role') != 'apps_externas':
        return None
    if (request.endpoint or '') in APPS_ONLY_ALLOWED_ENDPOINTS:
        return None
    auth_service.log_action(
        user_id=session.get('user_id', ''), username=session.get('username', ''),
        action='ACCESO_PLATAFORMA_DENEGADO_SOLO_APPS', resource_type='Page',
        resource_id=(request.endpoint or request.path)[:100],
        details=f"{request.method} {request.path}"[:250], ip_address=request.remote_addr,
        success=False,
    )
    return redirect(url_for('solo_apps_inicio'))


@app.route('/apps-externas')
@login_required
def solo_apps_inicio():
    """Unica pagina de PIRE que ve el rol 'apps_externas'."""
    return render_template('solo_apps_inicio.html')


@app.route('/usuarios/<user_id>/apps-externas', methods=['POST'])
@login_required
@require_role('super_admin')
def cambiar_permiso_apps_externas(user_id):
    """Habilita o retira el permiso de un usuario para autorizar apps SMART."""
    user = user_manager.get_user_by_id(user_id)
    if not user:
        flash('Usuario no encontrado', 'danger')
        return redirect(url_for('listar_usuarios'))
    valor = request.form.get('valor') == '1'
    user_manager.set_puede_autorizar_apps(user_id, valor)
    auth_service.log_action(
        user_id=session['user_id'], username=session['username'],
        action='PERMISO_APPS_EXTERNAS_' + ('OTORGADO' if valor else 'RETIRADO'),
        resource_type='User', resource_id=user_id,
        details=f"usuario={user['user_name']}", ip_address=request.remote_addr,
    )
    flash(('Permiso otorgado: ' if valor else 'Permiso retirado: ') + user['user_name'] +
          (' ya puede' if valor else ' ya no puede') + ' autorizar apps externas.', 'success')
    return redirect(url_for('detalle_usuario', user_id=user_id))


@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per 15 minutes", key_func=_login_rate_limit_key, methods=["POST"])
def login():
    """Página de inicio de sesión."""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            flash('Debe ingresar usuario y contraseña', 'danger')
            return render_template('login.html')

        user = auth_service.login(username, password, request.remote_addr)

        if user:
            session['user_id'] = user['id_user']
            session['username'] = user['user_name']
            session['role'] = user['rol']
            session['full_name'] = username
            session['practitioner_id'] = user.get('practitioner_id', '')
            session.permanent = True

            flash(f'Bienvenido {username}', 'success')
            # Si el usuario llego aqui desde /oauth/authorize (una app
            # SMART pidiendo autorizacion), retomar ese flujo en vez de
            # mandarlo a su pantalla de inicio habitual.
            if session.get('pending_smart_authorize'):
                return redirect(url_for('smart.authorize_consent'))
            return redirect(url_for(ROLE_HOME.get(user['rol'], 'index')))
        else:
            flash('Usuario o contraseña incorrectos', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """Cierra la sesión del usuario."""
    user_id = session.get('user_id')
    username = session.get('username')

    auth_service.logout(user_id, username, request.remote_addr)

    session.clear()
    flash('Sesión cerrada exitosamente', 'info')
    return redirect(url_for('login'))


@app.after_request
def add_header(response):
    """Agrega headers para prevenir caché y forzar revalidación."""
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response


@app.route('/')
@login_required
def index():
    """Renderiza la página principal de la aplicación."""
    # 'admin_psicologia' (Decanatura/Coordinador del Consultorio Psicológico)
    # es un rol exclusivo de ese módulo: aunque ROLE_HOME ya lo manda directo
    # a psicologia.home tras el login, este chequeo evita que llegue aquí
    # tecleando la URL a mano — la política es que nunca vea ni siquiera el
    # panel principal del resto de PIRE, no solo que no pueda usarlo.
    if session.get('role') == 'admin_psicologia':
        return redirect(url_for('psicologia.home'))

    from config.settings import FHIR_BASE_URL
    import requests

    server_status = {
        'connected': False,
        'url': FHIR_BASE_URL,
        'message': 'Verificando...'
    }

    try:
        response = requests.get(f"{FHIR_BASE_URL}/metadata", timeout=3)
        if response.status_code == 200:
            server_status['connected'] = True
            server_status['message'] = 'Conectado'
        else:
            server_status['message'] = f'Error: Status {response.status_code}'
    except requests.Timeout:
        server_status['message'] = 'Servidor no responde (timeout)'
    except requests.ConnectionError:
        server_status['message'] = 'Servidor no disponible'
    except Exception as e:
        server_status['message'] = f'Error: {str(e)[:50]}'

    return render_template('index.html', server_status=server_status)


@app.route('/test-server')
def test_server():
    """Prueba la conexión al servidor FHIR."""
    from config.settings import FHIR_BASE_URL
    import requests

    results = []

    endpoints = [
        ('Base URL', FHIR_BASE_URL),
        ('Metadata', f"{FHIR_BASE_URL}/metadata"),
        ('Patient', f"{FHIR_BASE_URL}/Patient?_count=1"),
    ]

    for name, url in endpoints:
        try:
            response = requests.get(url, timeout=5)
            results.append(
                f"<li><b>{name}</b>: Status {response.status_code} - {url}</li>")
        except Exception as e:
            results.append(f"<li><b>{name}</b>: ERROR - {str(e)[:100]}</li>")

    return f"""<h1>Prueba de Conexión FHIR</h1>
              <p><b>Servidor configurado:</b> {FHIR_BASE_URL}</p>
              <h3>Resultados:</h3>
              <ul>{''.join(results)}</ul>
              <a href='/'>Volver</a>"""


# -----------------------------------------------------------------------------
# PATIENT MANAGEMENT WORKFLOW
# -----------------------------------------------------------------------------
# This block contains the core patient CRUD operations of the platform.
#
# The controller does not construct or manipulate FHIR Patient resources
# directly. Instead, it delegates those operations to PatientService,
# which encapsulates data normalization and FHIR-specific behavior.
#
# This separation preserves a cleaner architecture and supports reuse
# of the service layer across multiple routes.
# -----------------------------------------------------------------------------
@app.route('/listar', methods=['GET', 'POST'])
@login_required
@require_permission('patient', 'read')
def listar_pacientes():
    """Lista todos los pacientes con opción de búsqueda por número de documento."""
    pacientes = []
    busqueda = ""

    try:
        pacientes = PatientService.get_all_patients()

        if request.method == 'POST':
            busqueda = request.form.get('busqueda', '').strip()
            if busqueda:
                pacientes = [p for p in pacientes if busqueda.lower()
                             in p['documento'].lower()]

        AppLogger.log_patient_action(
            'LIST_PATIENTS',
            user_ip=request.remote_addr,
            details=f"Found {len(pacientes)} patients"
        )

    except Exception as e:
        AppLogger.log_error(e, 'listar_pacientes')
        flash("No se pudo cargar la lista de pacientes. Intente de nuevo.", "error")

    return render_template(
    'listar.html',
    pacientes=pacientes,
     busqueda=busqueda)


@app.route('/consultar', methods=['GET', 'POST'])
@login_required
@require_permission('patient', 'read')
def consultar_paciente():
    """Consulta y muestra información detallada de un paciente por documento."""
    if request.method == 'POST':
        numero_documento = request.form['numero_documento']
        try:
            patient = PatientService.search_by_identifier(numero_documento)
            if patient:
                related_persons = PatientService.get_related_persons(patient['id'])
                datos_locales = pacientes_locales_db.obtener_datos_locales(patient['id'])
                catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)

                patient_view = build_patient_view(patient, related_persons, datos_locales, catalogos)
                antecedentes_view = build_antecedentes_view(patient['id'])

                AppLogger.log_patient_action(
                    'SEARCH_PATIENT', patient['id'], request.remote_addr)
                return render_template(
                    'consultar.html', patient=patient_view, antecedentes=antecedentes_view, success=True)
            else:
                flash("Paciente no encontrado", "error")
        except Exception as e:
            AppLogger.log_error(e, 'consultar_paciente')
            flash("No se pudo completar la búsqueda del paciente. Intente de nuevo.", "error")

    return render_template('consultar.html')


# -----------------------------------------------------------------------------
# PATIENT CREATION (PatientRDA profile)
# -----------------------------------------------------------------------------
# Single-page identification form, same fields and same PatientRDA-building
# service used by the Psicología module — one consistent way to create
# patients across all of PIRE. Replaces the old 3-step PacienteCo wizard.
# -----------------------------------------------------------------------------
@app.route('/crear', methods=['GET', 'POST'])
@login_required
@require_permission('patient', 'create')
def crear_paciente():
    """Formulario de identificación del paciente (perfil PatientRDA)."""
    catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)

    if request.method == 'POST':
        data, errores = extraer_datos_formulario(request.form, catalogos)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
            )

        try:
            result, related_person_warning = PatientRDAService.crear_paciente(
                data, creado_por=session.get('username', 'desconocido')
            )

            AppLogger.log_patient_action(
                'CREATE_PATIENT', result['id'], request.remote_addr,
                registrar_auditoria=True)
            flash(f"Paciente creado exitosamente! ID: {result['id']}", "success")
            if related_person_warning:
                flash(related_person_warning, 'warning')

            return redirect(url_for('index'))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
            )

        except Exception as e:
            AppLogger.log_error(e, 'crear_paciente')
            flash("No se pudo guardar el paciente. Verifique los datos e intente de nuevo.", "error")
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos,
                data=request.form,
            )

    return render_template(
        'pacientes/identificacion.html',
        catalogos=catalogos,
        data=ImmutableMultiDict({}),
    )


# -----------------------------------------------------------------------------
# PATIENT UPDATE (PatientRDA profile)
# -----------------------------------------------------------------------------
# Reutiliza la misma plantilla y el mismo servicio de creacion: la unica
# diferencia es que 'data' llega precargado con los valores actuales del
# paciente (build_patient_form_data), en vez de vacio, y que el formulario
# hace PUT en lugar de POST del lado de PatientRDAService.
# -----------------------------------------------------------------------------
@app.route('/editar/<patient_id>', methods=['GET', 'POST'])
@login_required
@require_permission('patient', 'update')
def editar_paciente(patient_id):
    """Formulario de edicion de un paciente ya existente (perfil PatientRDA)."""
    catalogos = cargar_todos_los_catalogos(CATALOGOS_DIR)

    try:
        patient = PatientService.get_patient_by_id(patient_id)
    except Exception as e:
        AppLogger.log_error(e, 'editar_paciente')
        flash("No se encontró el paciente que intenta editar.", "error")
        return redirect(url_for('index'))

    if request.method == 'POST':
        data, errores = extraer_datos_formulario(request.form, catalogos)

        if errores:
            for err in errores:
                flash(err, 'danger')
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos, data=request.form,
                modo_edicion=True, patient_id=patient_id,
            )

        try:
            result, related_person_warning = PatientRDAService.actualizar_paciente(
                patient_id, data, actualizado_por=session.get('username', 'desconocido')
            )

            AppLogger.log_patient_action(
                'UPDATE_PATIENT', result['id'], request.remote_addr,
                registrar_auditoria=True)
            flash(f"Paciente actualizado exitosamente! ID: {result['id']}", "success")
            if related_person_warning:
                flash(related_person_warning, 'warning')

            return redirect(url_for('index'))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos, data=request.form,
                modo_edicion=True, patient_id=patient_id,
            )

        except Exception as e:
            AppLogger.log_error(e, 'editar_paciente')
            flash("No se pudo actualizar el paciente. Verifique los datos e intente de nuevo.", "error")
            return render_template(
                'pacientes/identificacion.html',
                catalogos=catalogos, data=request.form,
                modo_edicion=True, patient_id=patient_id,
            )

    related_persons = PatientService.get_related_persons(patient_id)
    datos_locales = pacientes_locales_db.obtener_datos_locales(patient_id)
    form_data = build_patient_form_data(patient, related_persons, datos_locales, catalogos)

    return render_template(
        'pacientes/identificacion.html',
        catalogos=catalogos,
        data=ImmutableMultiDict(form_data),
        modo_edicion=True, patient_id=patient_id,
    )


@app.route('/borrar', methods=['GET', 'POST'])
@login_required
@require_permission('patient', 'delete')
def borrar_paciente():
    """Elimina un paciente del servidor FHIR por número de documento."""
    if request.method == 'POST':
        numero_documento = request.form['numero_documento']
        try:
            PatientService.delete_patient(numero_documento)
            AppLogger.log_patient_action(
                'DELETE_PATIENT', numero_documento, request.remote_addr,
                registrar_auditoria=True)
            flash("Paciente borrado exitosamente", "success")
        except ValueError as e:
            flash(str(e), "warning")
        except Exception as e:
            AppLogger.log_error(e, 'borrar_paciente')
            flash("No se pudo eliminar el paciente. Intente de nuevo.", "error")

        return redirect(url_for('index'))

    return render_template('borrar.html')


# -----------------------------------------------------------------------------
# T800 MEASUREMENT FILTER RESOLUTION
# -----------------------------------------------------------------------------
# This helper function maps the selected T800 measurement mode to the
# corresponding live signal category used during BLE capture and validation.
#
# It acts as a small translation layer between UI measurement labels
# and backend signal classification.
# -----------------------------------------------------------------------------
def _resolve_t800_measurement_filter(tipo_medicion):
    if tipo_medicion == "combined_vitals":
        return {"vitals"}
    if tipo_medicion == "ecg_session":
        return {"ecg"}
    return None


@app.route('/observacion', methods=['GET', 'POST'])
@login_required
@require_permission('observation', 'create')
def seleccionar_observacion():
    """Paso 1: Selección de paciente, dispositivo y tipo de medición."""
    if request.method == 'GET':
        session.pop('observation_data', None)
        session.modified = True

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'validate_and_continue':
            numero_documento = request.form.get('numero_documento')
            dispositivo = request.form.get('dispositivo')
            tipo_medicion = request.form.get('tipo_medicion')
            frecuencia_monitoreo = request.form.get('frecuencia_monitoreo', 'manual')
            if frecuencia_monitoreo not in ('manual', 'tiempo_real', 'cada_hora', 'cada_6_horas'):
                frecuencia_monitoreo = 'manual'

            try:
                patient = PatientService.search_by_identifier(numero_documento)
                if not patient:
                    flash(
                        "Paciente no encontrado. No se puede crear la observación.", "error")
                    return render_template('seleccionar_observacion.html')

                session['observation_data'] = {
                    'patient_id': patient['id'],
                    'patient_nombre': f"{patient['name'][0]['given'][0]} {patient['name'][0]['family']}",
                    'patient_documento': numero_documento,
                    'dispositivo': dispositivo,
                    'tipo_medicion': tipo_medicion,
                    'frecuencia_monitoreo': frecuencia_monitoreo if tipo_medicion == 'combined_vitals' else 'manual'
                }
                session.modified = True

                return redirect(url_for('diligenciar_observacion'))

            except Exception as e:
                AppLogger.log_error(e, 'seleccionar_observacion')
                flash("No se pudo procesar la selección. Intente de nuevo.", "error")

    return render_template('seleccionar_observacion.html')


@app.route('/observacion/diligenciar', methods=['GET', 'POST'])
@login_required
@require_permission('observation', 'create')
def diligenciar_observacion():
    """Paso 2: Diligenciamiento de observación según dispositivo."""
    if 'observation_data' not in session:
        flash(
    'Primero debe seleccionar paciente, dispositivo y tipo de medición',
     'error')
        return redirect(url_for('seleccionar_observacion'))

    data = session['observation_data']
    dispositivo = data.get('dispositivo')

    if dispositivo == "T800-Ultra2":
        if request.method == "POST":
            action = request.form.get("action")

            if action == "create_observation":
                auto_save = request.form.get("auto_save") == "1"

                def fail(mensaje):
                    if auto_save:
                        return jsonify(status="error", message=mensaje), 400
                    flash(mensaje, "error")
                    return render_template("diligenciar_observacion_t800.html", data=data)

                try:
                    tipo_medicion = data["tipo_medicion"]
                    notas = request.form.get("notas", "").strip()
                    metodo = request.form.get("metodo", "").strip()
                    sitio_medicion = (
                        request.form.get("sitio_medicion", "").strip()
                        or request.form.get("sitiomedicion", "").strip()
                    )

                    if not metodo:
                        return fail("Measurement method is required.")

                    if not sitio_medicion:
                        return fail("Measurement site is required.")

                    if not notas:
                        return fail("Additional notes are required.")

                    # El monitoreo automatico (RF12-15) reusa la misma nota que el
                    # clinico escribio al iniciar la captura para cada guardado
                    # periodico, marcandolo para distinguirlo de un guardado manual.
                    frecuencia_monitoreo = data.get("frecuencia_monitoreo", "manual")
                    if auto_save:
                        etiqueta_frecuencia = {
                            "tiempo_real": "tiempo real",
                            "cada_hora": "cada hora",
                            "cada_6_horas": "cada 6 horas",
                        }.get(frecuencia_monitoreo, frecuencia_monitoreo)
                        notas = f"{notas} (auto-guardado — monitoreo {etiqueta_frecuencia})"

                    created_resources = []

                    if tipo_medicion == "combined_vitals":
                        hr_bpm = request.form.get("hr_bpm", "").strip()
                        spo2_percent = request.form.get("spo2_percent", "").strip()
                        bp_systolic_mmhg = request.form.get("bp_systolic_mmhg", "").strip()
                        bp_diastolic_mmhg = request.form.get("bp_diastolic_mmhg", "").strip()

                        if not all([hr_bpm, spo2_percent, bp_systolic_mmhg, bp_diastolic_mmhg]):
                            return fail("All combined vitals fields are required.")

                        combined_obs = T800ObservationService.build_combined_vitals_observation(
                            patient_id=data["patient_id"],
                            patient_display=data["patient_nombre"],
                            device_display="T800 Ultra2",
                            hr_bpm=hr_bpm,
                            spo2_percent=spo2_percent,
                            systolic=bp_systolic_mmhg,
                            diastolic=bp_diastolic_mmhg,
                            notes=notas,
                            method=metodo,
                            body_site=sitio_medicion
                        )

                        created_resources.append(
                            T800ObservationService.create_observation(
                                observation_data=combined_obs
                            )
                        )

                    elif tipo_medicion == "ecg_session":
                        ecg_hr_bpm = request.form.get("ecg_hr_bpm", "").strip()

                        if not ecg_hr_bpm:
                            return fail("ECG heart rate is required.")

                        ecg_obs = T800ObservationService.build_quantity_observation(
                            patient_id=data["patient_id"],
                            patient_display=data["patient_nombre"],
                            device_display="T800 Ultra2",
                            loinc_code="11524-6",
                            loinc_display="EKG study - Heart rate",
                            value=ecg_hr_bpm,
                            unit="bpm",
                            ucum_code="/min",
                            notes=notas,
                            method=metodo,
                            body_site=sitio_medicion
                        )

                        created_resources.append(
                            T800ObservationService.create_observation(
                                observation_data=ecg_obs
                            )
                        )

                    elif tipo_medicion == "running_manual":
                        payload = {
                            "running_time": request.form.get("runningtime", "").strip() or request.form.get("running_time", "").strip(),
                            "avg_hr_bpm": request.form.get("avghrbpm", "").strip() or request.form.get("avg_hr_bpm", "").strip(),
                            "hr_range": request.form.get("hrrange", "").strip() or request.form.get("hr_range", "").strip(),
                            "calories_kcal": request.form.get("calorieskcal", "").strip() or request.form.get("calories_kcal", "").strip(),
                            "distance_km": request.form.get("distancekm", "").strip() or request.form.get("distance_km", "").strip(),
                            "steps_total": request.form.get("stepstotal", "").strip() or request.form.get("steps_total", "").strip(),
                        }

                        required_fields = [
                            payload["running_time"],
                            payload["avg_hr_bpm"],
                            payload["calories_kcal"],
                            payload["distance_km"],
                            payload["steps_total"],
                        ]

                        if any(not field for field in required_fields):
                            return fail("All required running fields must be completed.")

                        running_obs = T800ObservationService.build_running_manual_observation(
                            patient_id=data["patient_id"],
                            patient_display=data["patient_nombre"],
                            device_display="T800 Ultra2",
                            payload=payload,
                            notes=notas,
                            method=metodo,
                            body_site=sitio_medicion
                        )

                        created_resources.append(
                            T800ObservationService.create_observation(
                                observation_data=running_obs
                            )
                        )

                    else:
                        return fail("Unsupported T800 measurement type.")

                    for resource in created_resources:
                        if resource.get("id"):
                            AppLogger.log_patient_action(
                                "CREATE_OBSERVATION",
                                resource["id"],
                                request.remote_addr,
                                registrar_auditoria=True,
                                resource_type='Observation'
                            )

                    # El monitoreo automatico mantiene la conexion BLE y la sesion
                    # activas para seguir guardando lecturas periodicas — solo el
                    # guardado MANUAL (el clinico hace clic en "Guardar y finalizar")
                    # cierra la sesion de captura y redirige.
                    if auto_save:
                        return jsonify(
                            status="ok",
                            resource_id=created_resources[0].get("id") if created_resources else None,
                            timestamp=T800ObservationService.now_iso()
                        )

                    session.pop("observation_data", None)
                    session.modified = True

                    flash(
                        f"T800 observations created successfully: {len(created_resources)} resources.",
                        "success"
                    )
                    return redirect(url_for("index"))

                except Exception as e:
                    AppLogger.log_error(e, "diligenciar_observacion_t800")
                    return fail("No se pudo guardar la observación. Intente de nuevo.")

        return render_template("diligenciar_observacion_t800.html", data=data)

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_observation':
            if 'csv_file' not in request.files:
                flash('Debe cargar un archivo CSV', 'error')
                return render_template('diligenciar_observacion.html', data=data)

            file = request.files['csv_file']

            if file.filename == '':
                flash('Debe seleccionar un archivo CSV', 'error')
                return render_template('diligenciar_observacion.html', data=data)

            if not file.filename.endswith('.csv'):
                flash('El archivo debe ser un CSV', 'error')
                return render_template('diligenciar_observacion.html', data=data)

            temp_path = None

            try:
                filename = secure_filename(file.filename)
                temp_path = os.path.join('temp', filename)
                os.makedirs('temp', exist_ok=True)
                file.save(temp_path)

                form_data = {
                    'notas': request.form.get('notas', '').strip(),
                    'metodo': request.form.get('metodo', '').strip(),
                    'sitio_medicion': request.form.get('sitio_medicion', '').strip()
                }

                if not form_data['metodo']:
                    flash('Debe seleccionar un método de medición', 'error')
                    return render_template('diligenciar_observacion.html', data=data)

                if not form_data['sitio_medicion']:
                    flash('Debe seleccionar un sitio de medición', 'error')
                    return render_template('diligenciar_observacion.html', data=data)

                if not form_data['notas']:
                    flash('Debe ingresar notas adicionales', 'error')
                    return render_template('diligenciar_observacion.html', data=data)

                observation = ObservationService.procesar_csv(
                    temp_path,
                    data['patient_id'],
                    data['patient_nombre'],
                    data['tipo_medicion']
                )

                if form_data['notas']:
                    observation['note'] = [{"text": form_data['notas']}]

                if form_data['metodo']:
                    observation['method'] = {"text": form_data['metodo']}

                if form_data['sitio_medicion']:
                    observation['bodySite'] = {"text": form_data['sitio_medicion']}

                result = ObservationService.create_observation(observation)

                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

                session.pop('observation_data', None)
                session.modified = True

                AppLogger.log_patient_action(
                    'CREATE_OBSERVATION', result['id'], request.remote_addr,
                    registrar_auditoria=True, resource_type='Observation')
                flash(f'Observación creada exitosamente! ID: {result["id"]}', 'success')
                return redirect(url_for('index'))

            except Exception as e:
                AppLogger.log_error(e, 'diligenciar_observacion')
                flash("No se pudo guardar la observación. Verifique el archivo e intente de nuevo.", "error")

                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

    return render_template('diligenciar_observacion.html', data=data)
# -----------------------------------------------------------------------------
# OBSERVATION QUERY, DETAIL VIEW, AND DELETION
# -----------------------------------------------------------------------------
# These routes support observation retrieval and governance operations.
#
# They allow the user to search observations for a patient, review grouped
# longitudinal data, inspect observation details, and delete records when
# authorized.
#
# This demonstrates that PIRE is not only a data ingestion platform but also
# a review and lifecycle management interface for interoperable observations.
# -----------------------------------------------------------------------------
@app.route('/observacion/consultar', methods=['GET', 'POST'], endpoint='consultar_observaciones')
@login_required
@require_permission('observation', 'read')
def consultar_observaciones():
    try:
        if request.method == 'POST':
            numero_documento = request.form.get('numero_documento', '').strip()
            page = int(request.form.get('page', 1))
        else:
            numero_documento = request.args.get('doc', '').strip()
            page = int(request.args.get('page', 1))

        if not numero_documento:
            return render_template('consultar_observaciones.html')

        patient = PatientService.search_by_identifier(numero_documento)
        if not patient:
            flash('Paciente no encontrado', 'error')
            return render_template('consultar_observaciones.html')

        observations = ObservationService.get_observations_by_patient(
            patient['id'])
        if not observations:
            flash('No se encontraron observaciones para este paciente', 'info')
            return render_template(
                'consultar_observaciones.html',
                patient=patient,
                groups=[],
                page=1,
                total_pages=0,
                total_observations=0,
                trend_series=[]
            )

        grouped_obs = ObservationService.group_observations_by_date(
            observations)

        per_page = 10
        total_groups = len(grouped_obs)
        total_pages = (total_groups + per_page - 1) // per_page
        page = max(1, min(page, total_pages)) if total_pages > 0 else 1

        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_groups = grouped_obs[start_idx:end_idx]

        processed_groups = []
        for date, obs_list in paginated_groups:
            summaries = [ObservationService.extract_observation_summary(
                obs) for obs in obs_list]
            processed_groups.append({
                'date': date,
                'observations': summaries,
                'count': len(summaries)
            })

        trend_series = ObservationService.build_trend_series(observations)

        return render_template(
            'consultar_observaciones.html',
            patient=patient,
            groups=processed_groups,
            page=page,
            total_pages=total_pages,
            total_observations=len(observations),
            trend_series=trend_series
        )

    except Exception as e:
        AppLogger.log_error(e, 'consultar_observaciones')
        flash("No se pudo completar la búsqueda de observaciones. Intente de nuevo.", "error")
        return render_template('consultar_observaciones.html')


@app.route('/observacion/detalle/<observationid>', endpoint='detalle_observacion')
@login_required
@require_permission('observation', 'read')
def detalle_observacion(observationid):
    try:
        observation = ObservationService.get_observation_by_id(observationid)
        patient_ref = observation["subject"]["reference"]
        patient_id = patient_ref.split("/")[-1]
        patient = PatientService.get_patient_by_id(patient_id)
        summary = ObservationService.extract_observation_summary(observation)

        return render_template(
            'detalle_observacion.html',
            observation=observation,
            patient=patient,
            fiabilidad=summary['fiabilidad']
        )
    except Exception as e:
        AppLogger.log_error(e, 'detalle_observacion')
        flash("No se pudo cargar el detalle de la observación.", "error")
        return redirect(url_for('index'))


@app.route('/observacion/eliminar', methods=['GET', 'POST'])
@login_required
@require_permission('observation', 'delete')
def eliminar_observaciones():
    """Elimina observaciones de un paciente con búsqueda y paginación."""
    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'search':
            numero_documento = request.form.get('numero_documento')
            page = int(request.form.get('page', 1))

            try:
                patient = PatientService.search_by_identifier(numero_documento)
                if not patient:
                    flash("Paciente no encontrado", "error")
                    return render_template('eliminar_observaciones.html')

                observations = ObservationService.get_observations_by_patient(
                    patient['id'])

                if not observations:
                    flash("No se encontraron observaciones para este paciente", "info")
                    return render_template('eliminar_observaciones.html', patient=patient, observations=[])

                grouped_obs = ObservationService.group_observations_by_date(
                    observations)

                per_page = 10
                total_groups = len(grouped_obs)
                total_pages = (total_groups + per_page - 1) // per_page
                start_idx = (page - 1) * per_page
                end_idx = start_idx + per_page
                paginated_groups = grouped_obs[start_idx:end_idx]

                processed_groups = []
                for date, obs_list in paginated_groups:
                    summaries = [ObservationService.extract_observation_summary(
                        obs) for obs in obs_list]
                    processed_groups.append({
                        'date': date,
                        'observations': summaries,
                        'count': len(summaries)
                    })

                return render_template(
                    'eliminar_observaciones.html',
                    patient=patient,
                    groups=processed_groups,
                    page=page,
                    total_pages=total_pages,
                    total_observations=len(observations)
                )

            except Exception as e:
                AppLogger.log_error(e, 'eliminar_observaciones')
                flash("No se pudo completar la búsqueda. Intente de nuevo.", "error")

        elif action == 'delete':
            observation_id = request.form.get('observation_id')
            numero_documento = request.form.get('numero_documento')
            page = int(request.form.get('page', 1))

            try:
                ObservationService.delete_observation(observation_id)
                AppLogger.log_patient_action(
                    'DELETE_OBSERVATION', observation_id, request.remote_addr,
                    registrar_auditoria=True, resource_type='Observation')
                flash("Observación eliminada exitosamente", "success")

                return redirect(url_for('eliminar_observaciones') + f'?refresh=1&doc={numero_documento}&page={page}')

            except Exception as e:
                AppLogger.log_error(e, 'eliminar_observaciones')
                flash("No se pudo eliminar la observación. Intente de nuevo.", "error")

    if request.args.get('refresh'):
        numero_documento = request.args.get('doc')
        page = int(request.args.get('page', 1))

        try:
            patient = PatientService.search_by_identifier(numero_documento)
            if patient:
                observations = ObservationService.get_observations_by_patient(
                    patient['id'])
                if observations:
                    grouped_obs = ObservationService.group_observations_by_date(
                        observations)

                    per_page = 10
                    total_groups = len(grouped_obs)
                    total_pages = (total_groups + per_page - 1) // per_page

                    if page > total_pages:
                        page = max(1, total_pages)

                    start_idx = (page - 1) * per_page
                    end_idx = start_idx + per_page
                    paginated_groups = grouped_obs[start_idx:end_idx]

                    processed_groups = []
                    for date, obs_list in paginated_groups:
                        summaries = [ObservationService.extract_observation_summary(
                            obs) for obs in obs_list]
                        processed_groups.append({
                            'date': date,
                            'observations': summaries,
                            'count': len(summaries)
                        })

                    return render_template(
                        'eliminar_observaciones.html',
                        patient=patient,
                        groups=processed_groups,
                        page=page,
                        total_pages=total_pages,
                        total_observations=len(observations)
                    )
                else:
                    return render_template('eliminar_observaciones.html', patient=patient, observations=[])
        except Exception:
            pass

    return render_template('eliminar_observaciones.html')


# -----------------------------------------------------------------------------
# USER, PRACTITIONER, AND ROLE MANAGEMENT
# -----------------------------------------------------------------------------
# These routes provide administrative management of platform users and their
# associated Practitioner resources.
#
# This reflects an important design principle in PIRE: platform actors are not
# treated only as local accounts, but as clinically meaningful identities that
# can be aligned with FHIR Practitioner representations.
#
# This improves traceability and semantic consistency across the platform.
# -----------------------------------------------------------------------------
@app.route('/usuarios')
@login_required
@require_role('super_admin')
def listar_usuarios():
    """Lista todos los usuarios del sistema."""
    try:
        users = user_manager.get_all_users()

        for user in users:
            if user.get('practitioner_id'):
                practitioner = practitioner_service.get_practitioner(
                    user['practitioner_id'])
                if practitioner:
                    summary = practitioner_service.format_practitioner_summary(
                        practitioner)
                    user['practitioner_name'] = summary['full_name']
                    user['practitioner_speciality'] = summary['speciality']
                    user['practitioner_document'] = summary['identifier']

        return render_template('usuarios/listar.html', users=users)
    except Exception as e:
        AppLogger.log_error(e, 'listar_usuarios')
        flash("No se pudo cargar la lista de usuarios.", "error")
        return redirect(url_for('index'))


@app.route('/usuarios/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin')
def crear_usuario():
    """Crea un nuevo usuario y su recurso Practitioner asociado."""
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
                'especialidad': request.form.get('especialidad', '').strip()
            }

            rol = request.form.get('rol', '').strip()

            if not practitioner_data['nombre'] or not practitioner_data['apellido']:
                flash('Nombre y apellido son obligatorios', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            if not practitioner_data['documento']:
                flash('Número de documento es obligatorio', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            if not PatientValidator.validate_document_number(practitioner_data['tipo_documento'], practitioner_data['documento']):
                flash('El número de documento no tiene un formato válido para el tipo de documento seleccionado', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            if not practitioner_data['especialidad']:
                flash('Especialidad/Cargo es obligatorio', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            if not rol or rol not in ['medico', 'enfermero', 'auditor', 'estudiante_sistemas', 'apps_externas']:
                flash('Debe seleccionar un rol FHIR válido', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            existing_pract = practitioner_service.search_by_identifier(
                practitioner_data['documento'])
            if existing_pract:
                flash('Ya existe un profesional con ese número de documento', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            practitioner = practitioner_service.create_practitioner(
                practitioner_data)
            if not practitioner:
                flash('Error al crear el recurso Practitioner en FHIR', 'danger')
                return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

            practitioner_id = practitioner['id']

            username = auth_service.generate_username(
                practitioner_data['nombre'],
                practitioner_data['apellido'],
                practitioner_data['documento']
            )
            password = auth_service.generate_secure_password()

            user = user_manager.create_user(
                username=username,
                password=password,
                rol=rol,
                tipo_asignacion='sistema',
                practitioner_id=practitioner_id
            )

            auth_service.log_action(
                user_id=session['user_id'],
                username=session['username'],
                action='create_user',
                resource_type='User',
                resource_id=user['id_user'],
                details=f"Created user {username} with role {rol}",
                ip_address=request.remote_addr
            )

            flash('Usuario creado exitosamente!', 'success')
            flash(f'Username: {username}', 'info')
            flash(f'Password: {password}', 'warning')
            flash(
                'IMPORTANTE: Guarde estas credenciales, no se mostrarán nuevamente', 'warning')

            return redirect(url_for('listar_usuarios'))

        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)
        except Exception as e:
            AppLogger.log_error(e, 'crear_usuario')
            flash("No se pudo crear el usuario. Intente de nuevo.", "error")
            return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS, data=request.form)

    return render_template('usuarios/crear.html', tipos_documento=TIPOS_DOCUMENTO_VALIDOS)


@app.route('/usuarios/detalle/<user_id>')
@login_required
@require_role('super_admin')
def detalle_usuario(user_id):
    """Muestra el detalle completo de un usuario."""
    try:
        user = user_manager.get_user_by_id(user_id)
        if not user:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('listar_usuarios'))

        practitioner = None
        if user.get('practitioner_id'):
            practitioner = practitioner_service.get_practitioner(
                user['practitioner_id'])

        return render_template(
            'usuarios/detalle.html',
            user=user,
            practitioner=practitioner
        )
    except Exception as e:
        AppLogger.log_error(e, 'detalle_usuario')
        flash("No se pudo cargar el detalle del usuario.", "error")
        return redirect(url_for('listar_usuarios'))


@app.route('/usuarios/eliminar/<user_id>', methods=['POST'])
@login_required
@require_role('super_admin')
def eliminar_usuario(user_id):
    """Elimina un usuario del sistema."""
    try:
        if user_id == session['user_id']:
            flash('No puede eliminar su propio usuario', 'danger')
            return redirect(url_for('listar_usuarios'))

        user = user_manager.get_user_by_id(user_id)
        if not user:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('listar_usuarios'))

        if user.get('practitioner_id'):
            practitioner_service.delete_practitioner(user['practitioner_id'])

        if user_manager.delete_user(user_id):
            auth_service.log_action(
                user_id=session['user_id'],
                username=session['username'],
                action='delete_user',
                resource_type='User',
                resource_id=user_id,
                details=f"Deleted user {user['user_name']}",
                ip_address=request.remote_addr
            )
            flash('Usuario eliminado exitosamente', 'success')
        else:
            flash('Error al eliminar usuario', 'danger')

    except Exception as e:
        AppLogger.log_error(e, 'eliminar_usuario')
        flash("No se pudo eliminar el usuario. Intente de nuevo.", "error")

    return redirect(url_for('listar_usuarios'))


@app.route('/usuarios/reset-password/<user_id>', methods=['POST'])
@login_required
@require_role('super_admin')
def reset_password_usuario(user_id):
    """Resetea la contraseña de un usuario y muestra una nueva temporal."""
    try:
        if user_id == session['user_id']:
            flash('No puede resetear su propia contraseña desde esta opción', 'danger')
            return redirect(url_for('listar_usuarios'))

        user = user_manager.get_user_by_id(user_id)
        if not user:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('listar_usuarios'))

        new_password = auth_service.generate_secure_password()
        updated = user_manager.update_password(user_id, new_password)

        if updated:
            auth_service.log_action(
                user_id=session['user_id'],
                username=session['username'],
                action='reset_password',
                resource_type='User',
                resource_id=user_id,
                details=f"Password reset for user {user['user_name']}",
                ip_address=request.remote_addr
            )

            flash('Contraseña reseteada exitosamente', 'success')
            flash(f"Username: {user['user_name']}", 'info')
            flash(f"New password: {new_password}", 'warning')
            flash(
                'IMPORTANTE: Guarde esta contraseña, no se mostrará nuevamente', 'warning')
        else:
            flash('No se pudo actualizar la contraseña', 'danger')

    except Exception as e:
        AppLogger.log_error(e, 'reset_password_usuario')
        flash("No se pudo resetear la contraseña. Intente de nuevo.", "error")

    return redirect(url_for('listar_usuarios'))


@app.route('/mi-perfil')
@login_required
def mi_perfil():
    """Muestra el perfil del usuario logueado."""
    try:
        user_id = session.get('user_id')
        user = user_manager.get_user_by_id(user_id)

        if not user:
            flash('Usuario no encontrado', 'danger')
            return redirect(url_for('index'))

        practitioner = None
        if user.get('practitioner_id'):
            practitioner = practitioner_service.get_practitioner(
                user['practitioner_id'])

        return render_template(
            'usuarios/mi_perfil.html',
            user=user,
            practitioner=practitioner
        )
    except Exception as e:
        AppLogger.log_error(e, 'mi_perfil')
        flash("No se pudo cargar su perfil.", "error")
        return redirect(url_for('index'))

# -----------------------------------------------------------------------------
# AUDIT AND ADMINISTRATIVE UTILITIES
# -----------------------------------------------------------------------------
# Audit-related routes allow privileged users to review historical system
# activity, which supports accountability, traceability, and governance.
#
# This is especially relevant in healthcare systems where operational actions
# should be reviewable beyond the resource persistence layer itself.
# -----------------------------------------------------------------------------


@app.route('/auditoria')
@login_required
@require_permission('audit', 'read')
def ver_auditoria():
    """Muestra el log de auditoría."""
    try:
        logs = audit_manager.get_all_logs(limit=100)
        return render_template('auditoria/log.html', logs=logs)
    except Exception as e:
        AppLogger.log_error(e, 'ver_auditoria')
        flash("No se pudo cargar el registro de auditoría.", "error")
        return redirect(url_for('index'))


# -----------------------------------------------------------------------------
# APPLICATION STARTUP
# -----------------------------------------------------------------------------
# Session files are removed on shutdown to avoid stale local artifacts between
# development runs.
# -----------------------------------------------------------------------------
if __name__ == '__main__':
    try:
        app.run(host='0.0.0.0', port=8000, debug=False)
    finally:
        if os.path.exists('flask_session'):
            shutil.rmtree('flask_session')
