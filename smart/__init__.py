"""
SMART on FHIR blueprint: Backend Services (system-to-system) and
Standalone Launch (Authorization Code + PKCE, for third-party apps
acting on behalf of an already-authenticated PIRE staff member).

Adds, on top of the existing session/RBAC security model:
  - GET  /.well-known/smart-configuration  (discovery document)
  - GET  /.well-known/jwks.json            (PIRE's public signing key)
  - POST /oauth/token                      (dispatches on grant_type:
                                             client_credentials or
                                             authorization_code)
  - GET  /oauth/authorize                  (Standalone Launch entry
                                             point — validates the
                                             request, then requires
                                             login + consent)
  - GET/POST /oauth/authorize/consent      (the consent screen itself)
  - GET  /fhir-api/<resource_type>         (scope-protected, read-only
  - GET  /fhir-api/<resource_type>/<id>     proxy in front of Blaze)
  - /admin/oauth-clients                   (Super Admin: Backend
                                             Services clients)
  - /admin/launch-clients                  (Super Admin: Standalone
                                             Launch clients)

This does not replace the existing human-facing login (session cookies,
RBAC decorators) — Standalone Launch explicitly reuses it: the consent
screen only appears to an already-authenticated PIRE user, and the
scopes it can grant are capped by that user's own RBAC permissions.
"""
import requests
from urllib.parse import urlencode
from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash, session, make_response

from auth.decorators import login_required, require_role
from auth.oauth_client_manager import OAuthClientManager, SUPPORTED_SCOPES
from auth.oauth_launch_manager import OAuthLaunchManager, SUPPORTED_LAUNCH_SCOPES
from auth.oauth_keys import get_jwks
from auth.oauth_server import (
    issue_token, issue_authorization_code, issue_token_from_auth_code,
    validate_access_token, OAuthError, filter_search_params, filter_bundle_by_scope,
)
from auth.audit_manager import AuditManager
from auth.user_manager import UserManager
from auth.auth_service import APPS_ONLY_ROLE

# Roles que el super admin puede habilitar para autorizar cada app SMART.
LAUNCH_ROLE_CHOICES = [
    ('medico', 'Medico'),
    ('enfermero', 'Enfermero'),
    ('auditor', 'Auditor'),
    ('super_admin', 'Super admin'),
    (APPS_ONLY_ROLE, 'Solo apps externas'),
]
from config.settings import FHIR_BASE_URL

smart_bp = Blueprint('smart', __name__)

audit_manager = AuditManager()

# Resource types PIRE actually builds/serves today (Computers 2026 15,162
# and the ICWI2026 production verification both confirm these eight).
PROXY_RESOURCE_TYPES = {
    'Patient', 'Observation', 'Practitioner', 'Condition',
    'FamilyMemberHistory', 'MedicationStatement', 'RelatedPerson', 'RiskAssessment',
}

# Human-readable labels for the consent screen — shown instead of the
# raw scope string so a clinician approving access understands what
# they are authorizing without needing to know SMART's scope syntax.
SCOPE_LABELS = {
    'user/Patient.read': 'Ver informacion de pacientes',
    'user/Observation.read': 'Ver observaciones clinicas (signos vitales, mediciones)',
    'user/Practitioner.read': 'Ver informacion de profesionales de salud',
    'user/Condition.read': 'Ver condiciones/diagnosticos',
    'user/FamilyMemberHistory.read': 'Ver antecedentes familiares',
    'user/MedicationStatement.read': 'Ver medicamentos registrados',
    'user/RelatedPerson.read': 'Ver contactos relacionados del paciente',
    'user/RiskAssessment.read': 'Ver evaluaciones de riesgo',
}


# -----------------------------------------------------------------------
# DISCOVERY
# -----------------------------------------------------------------------
@smart_bp.route('/.well-known/smart-configuration', methods=['GET'])
def smart_configuration():
    base = request.url_root.rstrip('/')
    return jsonify({
        'issuer': base,
        'jwks_uri': f'{base}/.well-known/jwks.json',
        'authorization_endpoint': f'{base}/oauth/authorize',
        'token_endpoint': f'{base}/oauth/token',
        'token_endpoint_auth_methods_supported': ['private_key_jwt', 'none'],
        'token_endpoint_auth_signing_alg_values_supported': ['RS384', 'RS256'],
        'grant_types_supported': ['client_credentials', 'authorization_code'],
        'response_types_supported': ['code'],
        'code_challenge_methods_supported': ['S256'],
        'scopes_supported': sorted(set(SUPPORTED_SCOPES) | set(SUPPORTED_LAUNCH_SCOPES)),
        'capabilities': [
            'client-confidential-asymmetric',  # Backend Services
            'client-public',                   # Standalone Launch (PKCE, no secret)
            'launch-standalone',
            'permission-v2',
        ],
        'fhir_resources_supported': sorted(PROXY_RESOURCE_TYPES),
    })


@smart_bp.route('/.well-known/jwks.json', methods=['GET'])
def jwks():
    return jsonify(get_jwks())


def _claimed_client_label():
    """Who the token request SAYS it is, for audit rows of denied requests.
    Not verified (verification is what failed), so it is marked as such."""
    import base64, json as _json
    grant_type = request.form.get('grant_type', '')
    claimed = ''
    if grant_type == 'client_credentials':
        try:
            payload = request.form.get('client_assertion', '').split('.')[1]
            payload += '=' * (-len(payload) % 4)
            data = _json.loads(base64.urlsafe_b64decode(payload))
            claimed = data.get('sub') or data.get('iss') or ''
        except Exception:
            claimed = ''
    elif grant_type == 'authorization_code':
        claimed = request.form.get('client_id', '')
    return f"client:{claimed[:64]} (no verificado)" if claimed else '(cliente desconocido)'


def _audit_denied_fhir(claims, action, resource_type, resource_id, reason):
    """Denied FHIR proxy requests are audited too: for an external
    integration the refused attempts are the ones worth watching."""
    audit_manager.log_action(
        user_id='', username=_proxy_client_label(claims) if claims else '(sin token valido)',
        action=action, resource_type=resource_type, resource_id=resource_id or '',
        details=reason[:250], ip_address=request.remote_addr, success=False,
    )


# -----------------------------------------------------------------------
# TOKEN ENDPOINT (both grant types)
# -----------------------------------------------------------------------
@smart_bp.route('/oauth/token', methods=['POST'])
def token_endpoint():
    base = request.url_root.rstrip('/')
    grant_type = request.form.get('grant_type', '')

    try:
        if grant_type == 'client_credentials':
            result = issue_token(
                issuer_base_url=base,
                token_endpoint_url=f'{base}/oauth/token',
                grant_type=grant_type,
                client_assertion_type=request.form.get('client_assertion_type', ''),
                client_assertion=request.form.get('client_assertion', ''),
                scope=request.form.get('scope', ''),
            )
            audit_action = 'OAUTH_TOKEN_ISSUED'
        elif grant_type == 'authorization_code':
            result = issue_token_from_auth_code(
                issuer_base_url=base,
                code=request.form.get('code', ''),
                redirect_uri=request.form.get('redirect_uri', ''),
                client_id=request.form.get('client_id', ''),
                code_verifier=request.form.get('code_verifier', ''),
            )
            audit_action = 'OAUTH_LAUNCH_TOKEN_ISSUED'
        else:
            raise OAuthError('unsupported_grant_type',
                              'grant_type debe ser client_credentials o authorization_code.')
    except OAuthError as e:
        audit_manager.log_action(
            user_id='', username=_claimed_client_label(), action='OAUTH_TOKEN_DENIED',
            resource_type='OAuthToken', details=f'grant_type={grant_type} {e.error}: {e.description}'[:250],
            ip_address=request.remote_addr, success=False,
        )
        return jsonify({'error': e.error, 'error_description': e.description}), e.status

    # The token was just signed by PIRE, so its claims name the client
    # (and, for Standalone Launch, the user) that actually received it.
    issued = validate_access_token(result['access_token'])
    audit_manager.log_action(
        user_id='', username=_proxy_client_label(issued), action=audit_action,
        resource_type='OAuthToken', resource_id=issued.get('client_id') or issued.get('sub', ''),
        details=f"scope={result['scope']} expires_in={result['expires_in']}",
        ip_address=request.remote_addr, success=True,
    )
    resp = jsonify(result)
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['Pragma'] = 'no-cache'
    return resp


# -----------------------------------------------------------------------
# STANDALONE LAUNCH: /oauth/authorize + consent screen
# -----------------------------------------------------------------------
REQUIRED_AUTHORIZE_PARAMS = ['response_type', 'client_id', 'redirect_uri', 'code_challenge', 'code_challenge_method']


@smart_bp.route('/oauth/authorize', methods=['GET'])
def authorize():
    params = {k: request.args.get(k, '') for k in
              ['response_type', 'client_id', 'redirect_uri', 'scope', 'state',
               'code_challenge', 'code_challenge_method', 'aud']}

    missing = [k for k in REQUIRED_AUTHORIZE_PARAMS if not params[k]]
    if missing:
        return render_template('oauth_authorize_error.html',
                                error=f"Faltan parametros obligatorios: {', '.join(missing)}"), 400
    if params['response_type'] != 'code':
        return render_template('oauth_authorize_error.html',
                                error="response_type debe ser 'code'."), 400

    # redirect_uri is validated against the client's registered allowlist
    # here, BEFORE ever redirecting anywhere — an unvalidated redirect_uri
    # must never be used to send the browser anywhere, or this becomes an
    # open redirector.
    launch_manager = OAuthLaunchManager()
    client = launch_manager.get_client(params['client_id'])
    if not client or not client['active']:
        return render_template('oauth_authorize_error.html', error="Cliente desconocido o inactivo."), 400
    if params['redirect_uri'] not in client['redirect_uris'].split():
        return render_template('oauth_authorize_error.html',
                                error="redirect_uri no registrado para este cliente."), 400
    if params['code_challenge_method'] != 'S256':
        return render_template('oauth_authorize_error.html',
                                error="code_challenge_method debe ser S256 (PKCE)."), 400

    session['pending_smart_authorize'] = params
    if 'user_id' not in session:
        flash('Inicie sesion para autorizar el acceso solicitado.', 'info')
        return redirect(url_for('login'))
    return redirect(url_for('smart.authorize_consent'))


@smart_bp.route('/oauth/authorize/consent', methods=['GET', 'POST'])
@login_required
def authorize_consent():
    params = session.get('pending_smart_authorize')
    if not params:
        return render_template('oauth_authorize_error.html',
                                error="No hay una solicitud de autorizacion pendiente."), 400

    launch_manager = OAuthLaunchManager()
    client = launch_manager.get_client(params['client_id'])
    if not client or not client['active']:
        session.pop('pending_smart_authorize', None)
        return render_template('oauth_authorize_error.html', error="Cliente desconocido o inactivo."), 400

    denial = _launch_denial_reason(client)
    if denial:
        session.pop('pending_smart_authorize', None)
        audit_manager.log_action(
            user_id=session.get('user_id', ''), username=session.get('username', ''),
            action='OAUTH_LAUNCH_DENIED', resource_type='OAuthLaunchClient',
            resource_id=params['client_id'], details=denial[:250],
            ip_address=request.remote_addr, success=False,
        )
        return render_template('oauth_authorize_error.html', error=denial), 403

    requested = set((params['scope'] or '').split()) or set(client['allowed_scopes'].split())
    displayable_scopes = [SCOPE_LABELS.get(s, s) for s in sorted(requested & set(client['allowed_scopes'].split()))]

    if request.method == 'POST':
        session.pop('pending_smart_authorize', None)
        decision = request.form.get('decision')
        if decision != 'allow':
            audit_manager.log_action(
                user_id=session.get('user_id', ''), username=session.get('username', ''),
                action='OAUTH_LAUNCH_DENIED', resource_type='OAuthLaunchClient',
                resource_id=params['client_id'], ip_address=request.remote_addr, success=False,
            )
            return _redirect_to_client(params['redirect_uri'],
                                       {'error': 'access_denied', 'state': params['state']},
                                       client['client_name'], denied=True)

        try:
            code = issue_authorization_code(
                client_id=params['client_id'], redirect_uri=params['redirect_uri'],
                scope=params['scope'], code_challenge=params['code_challenge'],
                code_challenge_method=params['code_challenge_method'],
                user_id=session['user_id'], username=session['username'], role=session['role'],
            )
        except OAuthError as e:
            return render_template('oauth_authorize_error.html', error=e.description), 400

        audit_manager.log_action(
            user_id=session.get('user_id', ''), username=session.get('username', ''),
            action='OAUTH_LAUNCH_AUTHORIZED', resource_type='OAuthLaunchClient',
            resource_id=params['client_id'], ip_address=request.remote_addr, success=True,
        )
        return _redirect_to_client(params['redirect_uri'],
                                   {'code': code, 'state': params['state']},
                                   client['client_name'], denied=False)

    return render_template(
        'oauth_authorize_consent.html',
        client_name=client['client_name'], scopes=displayable_scopes,
    )


def _launch_denial_reason(client):
    """Quien puede autorizar una app SMART, ademas de tener sesion en PIRE:
    - su rol debe estar entre los roles habilitados para ESA app, y
    - debe tener el permiso 'puede autorizar apps externas' (el rol
      'apps_externas' lo trae implicito: es su unica funcion).
    Devuelve el motivo del rechazo, o None si puede autorizar."""
    role = session.get('role', '')
    allowed_roles = (client.get('allowed_roles') or '').split()
    if allowed_roles and role not in allowed_roles:
        return (f"La aplicacion '{client['client_name']}' no esta habilitada para su rol ({role}). "
                f"Solicite el acceso al administrador de PIRE.")
    if role != APPS_ONLY_ROLE and not UserManager().puede_autorizar_apps(session.get('user_id', '')):
        return ("Su usuario no esta habilitado para autorizar aplicaciones externas. "
                "Solicite el permiso al administrador de PIRE.")
    return None


def _redirect_to_client(redirect_uri, query, client_name, denied):
    """Sends the browser back to the client app after the consent form.

    A plain 302 here is blocked by browsers: the consent page is a form,
    and the Content-Security-Policy's form-action 'self' also applies to
    the redirect that follows a form submission, so a redirect to the
    client's (external) redirect_uri never happens. A normal navigation
    is not restricted by form-action, so the consent POST answers with a
    short page that navigates to the redirect_uri instead. redirect_uri
    was already checked against the client's registered allowlist."""
    separator = '&' if '?' in redirect_uri else '?'
    target = f"{redirect_uri}{separator}{urlencode(query)}"
    resp = make_response(render_template('oauth_authorize_redirect.html',
                                         target=target, client_name=client_name, denied=denied))
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['Referrer-Policy'] = 'no-referrer'
    return resp


# -----------------------------------------------------------------------
# READ-ONLY FHIR PROXY (bearer-token protected)
# -----------------------------------------------------------------------
def _require_bearer_scope(resource_type: str):
    """Returns (claims, None) on success, or (None, (json, status)) to
    return immediately if the request is not authorized. Works for
    tokens from EITHER grant type: both carry a space-separated 'scope'
    claim, just with a 'system/' or 'user/' prefix depending on origin."""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        _audit_denied_fhir(None, 'OAUTH_FHIR_DENIED', resource_type, request.view_args.get('resource_id'),
                           'invalid_token: sin encabezado Authorization')
        return None, (jsonify({'error': 'invalid_token', 'error_description': 'Falta encabezado Authorization: Bearer <token>'}), 401)
    token = auth_header[len('Bearer '):].strip()
    try:
        claims = validate_access_token(token)
    except OAuthError as e:
        _audit_denied_fhir(None, 'OAUTH_FHIR_DENIED', resource_type, request.view_args.get('resource_id'),
                           f'{e.error}: {e.description}')
        return None, (jsonify({'error': e.error, 'error_description': e.description}), e.status)

    granted = set(claims.get('scope', '').split())
    if f'system/{resource_type}.read' not in granted and f'user/{resource_type}.read' not in granted:
        _audit_denied_fhir(claims, 'OAUTH_FHIR_DENIED', resource_type, request.view_args.get('resource_id'),
                           f"insufficient_scope: tiene {claims.get('scope', '')}")
        return None, (jsonify({
            'error': 'insufficient_scope',
            'error_description': f'Se requiere el scope system/{resource_type}.read o user/{resource_type}.read',
        }), 403)
    return claims, None


def _proxy_client_label(claims):
    """OAUTH_FHIR_* audit rows are attributed to the client (Backend
    Services) or to 'username via client' (Standalone Launch), so the
    audit trail shows the human on whose behalf the app is acting, not
    just the app itself."""
    if claims.get('username'):
        return f"{claims.get('username')} via client:{claims.get('client_id', claims.get('sub'))}"
    return f"client:{claims.get('sub')}"


@smart_bp.route('/fhir-api/<resource_type>', methods=['POST', 'PUT', 'PATCH', 'DELETE'])
@smart_bp.route('/fhir-api/<resource_type>/<resource_id>', methods=['POST', 'PUT', 'PATCH', 'DELETE'])
def fhir_proxy_write_denied(resource_type, resource_id=None):
    claims = None
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        try:
            claims = validate_access_token(auth_header[len('Bearer '):].strip())
        except OAuthError:
            claims = None
    _audit_denied_fhir(claims, 'OAUTH_FHIR_WRITE_DENIED', resource_type, resource_id,
                       f'{request.method} rechazado: el acceso SMART es solo lectura')
    resp = jsonify({'error': 'method_not_allowed',
                    'error_description': 'El acceso SMART on FHIR de PIRE es solo lectura.'})
    resp.status_code = 405
    resp.headers['Allow'] = 'GET'
    return resp


@smart_bp.route('/fhir-api/<resource_type>', methods=['GET'])
def fhir_proxy_search(resource_type):
    if resource_type not in PROXY_RESOURCE_TYPES:
        _audit_denied_fhir(None, 'OAUTH_FHIR_DENIED', resource_type, request.view_args.get('resource_id'),
                           'recurso no expuesto por el proxy')
        return jsonify({'error': 'not_found', 'error_description': f'Recurso {resource_type} no expuesto.'}), 404

    claims, err = _require_bearer_scope(resource_type)
    if err:
        return err

    params, rejected = filter_search_params(request.args)
    if rejected:
        _audit_denied_fhir(claims, 'OAUTH_FHIR_DENIED', resource_type, None,
                           f"parametros no permitidos: {', '.join(rejected)}"[:250])
        return jsonify({'error': 'invalid_request',
                        'error_description': f"Parametros no permitidos por el proxy SMART: {', '.join(rejected)}"}), 400
    try:
        upstream = requests.get(f'{FHIR_BASE_URL}/{resource_type}', params=params, timeout=15)
    except requests.RequestException:
        return jsonify({'error': 'server_error', 'error_description': 'No se pudo contactar al servidor FHIR.'}), 502

    audit_manager.log_action(
        user_id='', username=_proxy_client_label(claims), action='OAUTH_FHIR_SEARCH',
        resource_type=resource_type, resource_id='', ip_address=request.remote_addr,
        success=upstream.ok,
    )
    body = filter_bundle_by_scope(upstream.content, claims.get('scope', ''))
    return (body, upstream.status_code, {'Content-Type': 'application/fhir+json'})


@smart_bp.route('/fhir-api/<resource_type>/<resource_id>', methods=['GET'])
def fhir_proxy_read(resource_type, resource_id):
    if resource_type not in PROXY_RESOURCE_TYPES:
        _audit_denied_fhir(None, 'OAUTH_FHIR_DENIED', resource_type, request.view_args.get('resource_id'),
                           'recurso no expuesto por el proxy')
        return jsonify({'error': 'not_found', 'error_description': f'Recurso {resource_type} no expuesto.'}), 404

    claims, err = _require_bearer_scope(resource_type)
    if err:
        return err

    try:
        upstream = requests.get(f'{FHIR_BASE_URL}/{resource_type}/{resource_id}', timeout=15)
    except requests.RequestException:
        return jsonify({'error': 'server_error', 'error_description': 'No se pudo contactar al servidor FHIR.'}), 502

    audit_manager.log_action(
        user_id='', username=_proxy_client_label(claims), action='OAUTH_FHIR_READ',
        resource_type=resource_type, resource_id=resource_id, ip_address=request.remote_addr,
        success=upstream.ok,
    )
    return (upstream.content, upstream.status_code, {'Content-Type': 'application/fhir+json'})


# -----------------------------------------------------------------------
# ADMIN: Backend Services clients
# -----------------------------------------------------------------------
@smart_bp.route('/admin/oauth-clients', methods=['GET'])
@login_required
@require_role('super_admin')
def listar_oauth_clients():
    manager = OAuthClientManager()
    clients = manager.list_clients()
    return render_template('oauth_clients/listar.html', clients=clients)


@smart_bp.route('/admin/oauth-clients/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin')
def crear_oauth_client():
    if request.method == 'POST':
        client_name = request.form.get('client_name', '').strip()
        public_key_pem = request.form.get('public_key_pem', '').strip()
        allowed_scopes = request.form.getlist('scopes')

        if not client_name or not public_key_pem or not allowed_scopes:
            flash('Debe indicar nombre, llave publica y al menos un scope.', 'danger')
            return render_template('oauth_clients/crear.html', supported_scopes=SUPPORTED_SCOPES)

        try:
            manager = OAuthClientManager()
            client_id = manager.register_client(
                client_name, public_key_pem, allowed_scopes,
                created_by=session.get('username', 'desconocido'),
            )
            audit_manager.log_action(
                user_id=session.get('user_id', ''), username=session.get('username', ''),
                action='CREATE_OAUTH_CLIENT', resource_type='OAuthClient', resource_id=client_id,
                details=f"scopes={' '.join(allowed_scopes)}", ip_address=request.remote_addr, success=True,
            )
            flash(f'Cliente registrado. client_id: {client_id}', 'success')
            return redirect(url_for('smart.listar_oauth_clients'))
        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('oauth_clients/crear.html', supported_scopes=SUPPORTED_SCOPES)

    return render_template('oauth_clients/crear.html', supported_scopes=SUPPORTED_SCOPES)


@smart_bp.route('/admin/oauth-clients/<client_id>/desactivar', methods=['POST'])
@login_required
@require_role('super_admin')
def desactivar_oauth_client(client_id):
    manager = OAuthClientManager()
    manager.set_active(client_id, False)
    audit_manager.log_action(
        user_id=session.get('user_id', ''), username=session.get('username', ''),
        action='DEACTIVATE_OAUTH_CLIENT', resource_type='OAuthClient', resource_id=client_id,
        ip_address=request.remote_addr, success=True,
    )
    flash('Cliente desactivado.', 'success')
    return redirect(url_for('smart.listar_oauth_clients'))


# -----------------------------------------------------------------------
# ADMIN: Standalone Launch clients
# -----------------------------------------------------------------------
@smart_bp.route('/admin/launch-clients', methods=['GET'])
@login_required
@require_role('super_admin')
def listar_launch_clients():
    manager = OAuthLaunchManager()
    clients = manager.list_clients()
    return render_template('launch_clients/listar.html', clients=clients)


@smart_bp.route('/admin/launch-clients/crear', methods=['GET', 'POST'])
@login_required
@require_role('super_admin')
def crear_launch_client():
    if request.method == 'POST':
        client_name = request.form.get('client_name', '').strip()
        redirect_uris_raw = request.form.get('redirect_uris', '').strip()
        allowed_scopes = request.form.getlist('scopes')
        allowed_roles = [r for r in request.form.getlist('roles') if r in dict(LAUNCH_ROLE_CHOICES)]
        redirect_uris = [u.strip() for u in redirect_uris_raw.splitlines() if u.strip()]

        if not client_name or not redirect_uris or not allowed_scopes or not allowed_roles:
            flash('Debe indicar nombre, al menos un redirect_uri, un scope y un rol que pueda autorizarla.', 'danger')
            return render_template('launch_clients/crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES,
                                   launch_roles=LAUNCH_ROLE_CHOICES)

        try:
            manager = OAuthLaunchManager()
            client_id = manager.register_client(
                client_name, redirect_uris, allowed_scopes,
                created_by=session.get('username', 'desconocido'),
                allowed_roles=allowed_roles,
            )
            audit_manager.log_action(
                user_id=session.get('user_id', ''), username=session.get('username', ''),
                action='CREATE_OAUTH_LAUNCH_CLIENT', resource_type='OAuthLaunchClient', resource_id=client_id,
                details=f"scopes={' '.join(allowed_scopes)} roles={' '.join(allowed_roles)}",
                ip_address=request.remote_addr, success=True,
            )
            flash(f'Cliente registrado. client_id: {client_id}', 'success')
            return redirect(url_for('smart.listar_launch_clients'))
        except ValueError as ve:
            flash(str(ve), 'danger')
            return render_template('launch_clients/crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES,
                                   launch_roles=LAUNCH_ROLE_CHOICES)

    return render_template('launch_clients/crear.html', supported_scopes=SUPPORTED_LAUNCH_SCOPES,
                                   launch_roles=LAUNCH_ROLE_CHOICES)


@smart_bp.route('/admin/launch-clients/<client_id>/desactivar', methods=['POST'])
@login_required
@require_role('super_admin')
def desactivar_launch_client(client_id):
    manager = OAuthLaunchManager()
    manager.set_active(client_id, False)
    audit_manager.log_action(
        user_id=session.get('user_id', ''), username=session.get('username', ''),
        action='DEACTIVATE_OAUTH_LAUNCH_CLIENT', resource_type='OAuthLaunchClient', resource_id=client_id,
        ip_address=request.remote_addr, success=True,
    )
    flash('Cliente desactivado.', 'success')
    return redirect(url_for('smart.listar_launch_clients'))
