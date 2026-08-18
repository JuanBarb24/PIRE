"""
SMART on FHIR (Backend Services) blueprint.

Adds, on top of the existing session/RBAC security model:
  - GET  /.well-known/smart-configuration  (discovery document)
  - GET  /.well-known/jwks.json            (PIRE's public signing key)
  - POST /oauth/token                      (client_credentials + JWT
                                             assertion token endpoint)
  - GET  /fhir-api/<resource_type>         (scope-protected, read-only
  - GET  /fhir-api/<resource_type>/<id>     proxy in front of Blaze)
  - /admin/oauth-clients                   (Super Admin only: register/
                                             list/deactivate integration
                                             clients)

This does not replace the existing human-facing login (session cookies,
RBAC decorators) — it adds a second, separate authentication path for
*system-to-system* access, matching how SMART Backend Services is meant
to sit alongside, not instead of, a platform's normal user auth.
"""
import requests
from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash, session

from auth.decorators import login_required, require_role
from auth.oauth_client_manager import OAuthClientManager, SUPPORTED_SCOPES
from auth.oauth_keys import get_jwks
from auth.oauth_server import issue_token, validate_access_token, OAuthError
from auth.audit_manager import AuditManager
from config.settings import FHIR_BASE_URL

smart_bp = Blueprint('smart', __name__)

audit_manager = AuditManager()

# Resource types PIRE actually builds/serves today (Computers 2026 15,162
# and the ICWI2026 production verification both confirm these eight).
PROXY_RESOURCE_TYPES = {
    'Patient', 'Observation', 'Practitioner', 'Condition',
    'FamilyMemberHistory', 'MedicationStatement', 'RelatedPerson', 'RiskAssessment',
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
        'token_endpoint': f'{base}/oauth/token',
        'token_endpoint_auth_methods_supported': ['private_key_jwt'],
        'token_endpoint_auth_signing_alg_values_supported': ['RS384', 'RS256'],
        'grant_types_supported': ['client_credentials'],
        'scopes_supported': SUPPORTED_SCOPES,
        'capabilities': [
            'client-confidential-asymmetric',
            'permission-v2',
        ],
        'fhir_resources_supported': sorted(PROXY_RESOURCE_TYPES),
    })


@smart_bp.route('/.well-known/jwks.json', methods=['GET'])
def jwks():
    return jsonify(get_jwks())


# -----------------------------------------------------------------------
# TOKEN ENDPOINT
# -----------------------------------------------------------------------
@smart_bp.route('/oauth/token', methods=['POST'])
def token_endpoint():
    base = request.url_root.rstrip('/')
    token_endpoint_url = f'{base}/oauth/token'
    try:
        result = issue_token(
            issuer_base_url=base,
            token_endpoint_url=token_endpoint_url,
            grant_type=request.form.get('grant_type', ''),
            client_assertion_type=request.form.get('client_assertion_type', ''),
            client_assertion=request.form.get('client_assertion', ''),
            scope=request.form.get('scope', ''),
        )
    except OAuthError as e:
        audit_manager.log_action(
            user_id='', username='(system client)', action='OAUTH_TOKEN_DENIED',
            resource_type='OAuthToken', details=f'{e.error}: {e.description}',
            ip_address=request.remote_addr, success=False,
        )
        return jsonify({'error': e.error, 'error_description': e.description}), e.status

    audit_manager.log_action(
        user_id='', username='(system client)', action='OAUTH_TOKEN_ISSUED',
        resource_type='OAuthToken', details=f"scope={result['scope']}",
        ip_address=request.remote_addr, success=True,
    )
    resp = jsonify(result)
    resp.headers['Cache-Control'] = 'no-store'
    resp.headers['Pragma'] = 'no-cache'
    return resp


# -----------------------------------------------------------------------
# READ-ONLY FHIR PROXY (bearer-token protected)
# -----------------------------------------------------------------------
def _require_bearer_scope(resource_type: str):
    """Returns (claims, None) on success, or (None, (json, status)) to
    return immediately if the request is not authorized."""
    auth_header = request.headers.get('Authorization', '')
    if not auth_header.startswith('Bearer '):
        return None, (jsonify({'error': 'invalid_token', 'error_description': 'Falta encabezado Authorization: Bearer <token>'}), 401)
    token = auth_header[len('Bearer '):].strip()
    try:
        claims = validate_access_token(token)
    except OAuthError as e:
        return None, (jsonify({'error': e.error, 'error_description': e.description}), e.status)

    required_scope = f'system/{resource_type}.read'
    granted = set(claims.get('scope', '').split())
    if required_scope not in granted:
        return None, (jsonify({
            'error': 'insufficient_scope',
            'error_description': f'Se requiere el scope {required_scope}',
        }), 403)
    return claims, None


@smart_bp.route('/fhir-api/<resource_type>', methods=['GET'])
def fhir_proxy_search(resource_type):
    if resource_type not in PROXY_RESOURCE_TYPES:
        return jsonify({'error': 'not_found', 'error_description': f'Recurso {resource_type} no expuesto.'}), 404

    claims, err = _require_bearer_scope(resource_type)
    if err:
        return err

    params = {k: v for k, v in request.args.items()}
    try:
        upstream = requests.get(f'{FHIR_BASE_URL}/{resource_type}', params=params, timeout=15)
    except requests.RequestException:
        return jsonify({'error': 'server_error', 'error_description': 'No se pudo contactar al servidor FHIR.'}), 502

    audit_manager.log_action(
        user_id='', username=f"client:{claims.get('sub')}", action='OAUTH_FHIR_SEARCH',
        resource_type=resource_type, resource_id='', ip_address=request.remote_addr,
        success=upstream.ok,
    )
    return (upstream.content, upstream.status_code, {'Content-Type': 'application/fhir+json'})


@smart_bp.route('/fhir-api/<resource_type>/<resource_id>', methods=['GET'])
def fhir_proxy_read(resource_type, resource_id):
    if resource_type not in PROXY_RESOURCE_TYPES:
        return jsonify({'error': 'not_found', 'error_description': f'Recurso {resource_type} no expuesto.'}), 404

    claims, err = _require_bearer_scope(resource_type)
    if err:
        return err

    try:
        upstream = requests.get(f'{FHIR_BASE_URL}/{resource_type}/{resource_id}', timeout=15)
    except requests.RequestException:
        return jsonify({'error': 'server_error', 'error_description': 'No se pudo contactar al servidor FHIR.'}), 502

    audit_manager.log_action(
        user_id='', username=f"client:{claims.get('sub')}", action='OAUTH_FHIR_READ',
        resource_type=resource_type, resource_id=resource_id, ip_address=request.remote_addr,
        success=upstream.ok,
    )
    return (upstream.content, upstream.status_code, {'Content-Type': 'application/fhir+json'})


# -----------------------------------------------------------------------
# ADMIN: register / list / deactivate integration clients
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
