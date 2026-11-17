"""
OAuth2 token issuance and validation for the SMART on FHIR Backend
Services flow (grant_type=client_credentials with a JWT client
assertion, per the HL7 SMART App Launch IG).

This module is deliberately independent of Authlib's higher-level
Flask OAuth2 provider scaffolding (which is built around
authorization_code / resource-owner flows with a user session) because
Backend Services has no end user and no browser redirect: a system
authenticates itself with a signed JWT and gets a token back in one
POST. Using authlib.jose directly keeps that flow explicit and easy to
audit line by line, which matters for a clinical data authorization
path.
"""
import base64
import hashlib
import time
import uuid
from authlib.jose import JsonWebToken, JoseError
from .oauth_keys import load_signing_key, SIGNING_KEY_ID
from .oauth_client_manager import OAuthClientManager
from .oauth_launch_manager import OAuthLaunchManager, SCOPE_RESOURCE_TO_RBAC
from .auth_service import AuthService

ACCESS_TOKEN_TTL_SECONDS = 300  # 5 minutes — short-lived by design; the
# client is expected to request a fresh token (a cheap, local operation
# for it) rather than PIRE issuing long-lived bearer tokens for a
# system-to-system integration.

LAUNCH_ACCESS_TOKEN_TTL_SECONDS = 900  # 15 minutes — a human is behind
# this one (Standalone Launch), so it is longer-lived than the machine
# tokens above, but still short: there is no refresh token in this
# first iteration (see module docstring below), so the user re-consents
# through the browser when it expires rather than a background renewal.

CLIENT_ASSERTION_TYPE = 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer'

# Hallazgos de la matriz de pruebas de seguridad SMART (nov 2026):
# - Solo se aceptan algoritmos asimetricos. Con el objeto jwt generico de
#   authlib un JWT con alg=HS256 firmado con la llave PUBLICA del cliente
#   provocaba un error 500 (se rechazaba, pero sin manejo); ahora se
#   rechaza limpiamente como invalid_client.
# - 'exp' es obligatorio en el client_assertion y no puede estar a mas de
#   5 min (limite de SMART Backend Services). Antes se aceptaban
#   assertions sin exp o con exp a 60 min, y como los jti se purgan a los
#   10 min, esas assertions se podian reutilizar indefinidamente.
# - /oauth/token tiene limite de peticiones por IP (ver _enforce_token_rate_limit).
ASSERTION_ALGORITHMS = ['RS384', 'ES384', 'RS256']
ASSERTION_MAX_LIFETIME_SECONDS = 300
CLOCK_LEEWAY_SECONDS = 30
TOKEN_RATE_LIMIT_PER_MINUTE = 30
jwt = JsonWebToken(['RS256'])               # tokens que PIRE emite y valida
_assertion_jwt = JsonWebToken(ASSERTION_ALGORITHMS)


def _enforce_token_rate_limit():
    """Ventana fija de 1 minuto por IP, guardada en PostgreSQL para que el
    limite sea comun a los 3 workers de gunicorn (un limitador en memoria
    seria por proceso). Si la BD falla, no bloquea la emision de tokens."""
    from flask import request
    from .db import get_db_connection
    ip = request.remote_addr or 'unknown'   # ProxyFix(x_for=1) ya entrega la IP real del cliente
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS oauth_token_rate (
                        ip VARCHAR(64) NOT NULL,
                        window_start TIMESTAMP NOT NULL,
                        hits INTEGER NOT NULL,
                        PRIMARY KEY (ip, window_start)
                    )""")
                cur.execute("DELETE FROM oauth_token_rate WHERE window_start < NOW() - INTERVAL '5 minutes'")
                cur.execute("""
                    INSERT INTO oauth_token_rate (ip, window_start, hits)
                    VALUES (%s, date_trunc('minute', NOW()), 1)
                    ON CONFLICT (ip, window_start) DO UPDATE SET hits = oauth_token_rate.hits + 1
                    RETURNING hits""", (ip,))
                row = cur.fetchone()
                conn.commit()
        hits = row['hits'] if isinstance(row, dict) else row[0]
    except Exception:
        return
    if hits > TOKEN_RATE_LIMIT_PER_MINUTE:
        raise OAuthError('slow_down', 'Demasiadas solicitudes al token endpoint; intente de nuevo en un minuto.', status=429)


class OAuthError(Exception):
    """Carries a standard OAuth2 error code + human-readable description,
    so the token endpoint can return the exact wire format the spec
    expects (RFC 6749 §5.2) without each caller re-deriving it."""

    def __init__(self, error, description, status=400):
        self.error = error
        self.description = description
        self.status = status
        super().__init__(description)


def _decode_client_assertion(assertion: str, client_public_key_pem: str):
    try:
        claims = _assertion_jwt.decode(assertion, client_public_key_pem,
                                       claims_options={'exp': {'essential': True}})
        claims.validate(leeway=CLOCK_LEEWAY_SECONDS)
    except JoseError as e:
        raise OAuthError('invalid_client', f'Firma o reclamos del client_assertion invalidos: {e}')
    except Exception:
        raise OAuthError('invalid_client', 'client_assertion invalido (algoritmo o llave no aceptados).')
    if int(claims['exp']) - int(time.time()) > ASSERTION_MAX_LIFETIME_SECONDS + CLOCK_LEEWAY_SECONDS:
        raise OAuthError('invalid_client', 'El exp del client_assertion no puede estar a mas de 5 minutos.')
    return claims


def issue_token(issuer_base_url: str, token_endpoint_url: str, grant_type: str,
                 client_assertion_type: str, client_assertion: str, scope: str) -> dict:
    """Implements the client_credentials + jwt-bearer grant. Returns the
    RFC 6749 §5.1 access token response dict on success, or raises
    OAuthError on any validation failure.

    issuer_base_url: PIRE's own base URL (e.g. https://host), used as
    the 'iss'/'aud' of the access token PIRE issues.
    token_endpoint_url: this token endpoint's own full URL, used only to
    check the client assertion's 'aud' claim against RFC 7523 §3.
    """
    _enforce_token_rate_limit()
    if grant_type != 'client_credentials':
        raise OAuthError('unsupported_grant_type',
                          'Solo se soporta grant_type=client_credentials (SMART Backend Services).')
    if client_assertion_type != CLIENT_ASSERTION_TYPE:
        raise OAuthError('invalid_request',
                          f'client_assertion_type debe ser {CLIENT_ASSERTION_TYPE}')
    if not client_assertion:
        raise OAuthError('invalid_request', 'Falta client_assertion.')

    # authlib's jwt.decode() requires a key even to peek at claims before
    # we know which client (and therefore which public key) sent this
    # assertion, so the unverified header/payload is read by hand here,
    # purely to look up the client_id — signature verification of the
    # actual claims happens right after, via _decode_client_assertion().
    import json
    import base64

    def _b64url_decode(seg):
        padding = '=' * (-len(seg) % 4)
        return base64.urlsafe_b64decode(seg + padding)

    try:
        _, payload_b64, _ = client_assertion.split('.')
        unverified_payload = json.loads(_b64url_decode(payload_b64))
    except Exception:
        raise OAuthError('invalid_request', 'client_assertion no es un JWT valido.')

    client_id = unverified_payload.get('sub') or unverified_payload.get('iss')
    if not client_id:
        raise OAuthError('invalid_client', 'client_assertion no trae sub/iss.')

    manager = OAuthClientManager()
    client = manager.get_client(client_id)
    if not client or not client['active']:
        raise OAuthError('invalid_client', 'Cliente desconocido o inactivo.')

    claims = _decode_client_assertion(client_assertion, client['public_key_pem'])

    if claims.get('iss') != client_id or claims.get('sub') != client_id:
        raise OAuthError('invalid_client', 'iss/sub del client_assertion no coinciden con el client_id.')
    aud = claims.get('aud')
    aud_list = aud if isinstance(aud, list) else [aud]
    if token_endpoint_url not in aud_list:
        raise OAuthError('invalid_client', 'aud del client_assertion no apunta a este token endpoint.')
    jti = claims.get('jti')
    if not jti:
        raise OAuthError('invalid_client', 'client_assertion sin jti (requerido para evitar reuso).')
    if not manager.check_and_record_jti(jti, client_id):
        raise OAuthError('invalid_client', 'client_assertion ya fue usado (jti repetido).')

    allowed = set(client['allowed_scopes'].split())
    requested = set((scope or '').split()) or allowed
    granted = requested & allowed
    if not granted:
        raise OAuthError('invalid_scope',
                          f'Ninguno de los scopes solicitados esta autorizado para este cliente. '
                          f'Autorizados: {", ".join(sorted(allowed))}')
    denied = requested - allowed
    granted_scope_str = ' '.join(sorted(granted))

    access_token = _mint_access_token(issuer_base_url, client_id, granted_scope_str, ttl_seconds=ACCESS_TOKEN_TTL_SECONDS)

    response = {
        'access_token': access_token,
        'token_type': 'bearer',
        'expires_in': ACCESS_TOKEN_TTL_SECONDS,
        'scope': granted_scope_str,
    }
    if denied:
        # Not a spec-mandated field, but useful feedback for integrators
        # instead of silently narrowing their request.
        response['scope_denied'] = ' '.join(sorted(denied))
    return response


def _mint_access_token(issuer_base_url: str, sub: str, scope: str, ttl_seconds: int,
                        extra_claims: dict = None) -> str:
    """Builds and signs the access token JWT PIRE issues for either
    grant type. Kept in one place so both paths mint tokens the exact
    same way — the FHIR proxy that later validates them doesn't need to
    know or care which grant produced a given token."""
    now = int(time.time())
    claims = {
        'iss': issuer_base_url,
        'sub': sub,
        'aud': issuer_base_url + '/fhir-api',
        'scope': scope,
        'iat': now,
        'exp': now + ttl_seconds,
        'jti': str(uuid.uuid4()),
    }
    if extra_claims:
        claims.update(extra_claims)
    signing_key = load_signing_key()
    header = {'alg': 'RS256', 'kid': SIGNING_KEY_ID}
    return jwt.encode(header, claims, signing_key).decode('ascii')


# =========================================================================
# STANDALONE LAUNCH: Authorization Code + PKCE (RFC 6749 §4.1, RFC 7636)
# -----------------------------------------------------------------------
# For third-party apps acting on behalf of an already-authenticated PIRE
# staff member (medico/enfermero/auditor/psicologo/super_admin), not for
# patients — PIRE has no patient accounts yet (see Roadmap Fase 3,
# accesibilidad multicanal). No refresh_token is issued in this first
# iteration: when the 15-minute access token expires, the app repeats
# the browser redirect and the user re-consents. Adding silent renewal
# via a refresh token is a reasonable next step, not included here to
# keep this iteration's surface area (and its security review) bounded.
# =========================================================================

def verify_pkce(code_verifier: str, code_challenge: str) -> bool:
    """S256 only (per SMART v2 — 'plain' is intentionally not accepted:
    a JS-injectable app could leak an unhashed verifier far more easily
    than the derived challenge)."""
    if not code_verifier:
        return False
    digest = hashlib.sha256(code_verifier.encode('ascii')).digest()
    computed = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')
    return computed == code_challenge


def resolve_granted_launch_scope(role: str, requested_scope: str, client_allowed_scopes: str) -> str:
    """Intersects what the app asked for with what the client is
    registered to receive, then filters further by what the logged-in
    user's OWN role is actually allowed to do — a launch client cannot
    grant an app more than the consenting user already has. Resource
    types outside the existing RBAC matrix (Practitioner, Condition,
    etc. — see SCOPE_RESOURCE_TO_RBAC) are allowed for any authenticated
    staff role, matching how they are already visible in the normal UI
    to anyone who can read Patient records."""
    from .oauth_launch_manager import SUPPORTED_LAUNCH_SCOPES
    auth_service = AuthService()

    requested = set((requested_scope or '').split())
    allowed_by_client = set(client_allowed_scopes.split())
    candidate = (requested & allowed_by_client) if requested else allowed_by_client

    granted = []
    for scope in candidate:
        if scope not in SUPPORTED_LAUNCH_SCOPES:
            continue
        resource_type = scope.split('/', 1)[1].split('.', 1)[0]
        rbac_resource = SCOPE_RESOURCE_TO_RBAC.get(resource_type)
        if rbac_resource is None:
            granted.append(scope)  # not individually gated in RBAC today
        elif auth_service.has_permission(role, rbac_resource, 'read'):
            granted.append(scope)
    return ' '.join(sorted(granted))


def issue_authorization_code(client_id: str, redirect_uri: str, scope: str,
                              code_challenge: str, code_challenge_method: str,
                              user_id: str, username: str, role: str) -> str:
    if code_challenge_method != 'S256':
        raise OAuthError('invalid_request', 'code_challenge_method debe ser S256.')
    if not code_challenge:
        raise OAuthError('invalid_request', 'Falta code_challenge (PKCE es obligatorio).')

    launch_manager = OAuthLaunchManager()
    client = launch_manager.get_client(client_id)
    if not client or not client['active']:
        raise OAuthError('invalid_client', 'Cliente desconocido o inactivo.')
    if redirect_uri not in client['redirect_uris'].split():
        raise OAuthError('invalid_request', 'redirect_uri no registrado para este cliente.')

    granted_scope = resolve_granted_launch_scope(role, scope, client['allowed_scopes'])
    if not granted_scope:
        raise OAuthError('invalid_scope', 'Ningun scope solicitado esta autorizado para este cliente y este usuario.')

    return launch_manager.create_code(
        client_id=client_id, user_id=user_id, username=username, role=role,
        redirect_uri=redirect_uri, scope=granted_scope, code_challenge=code_challenge,
    )


def issue_token_from_auth_code(issuer_base_url: str, code: str, redirect_uri: str,
                                client_id: str, code_verifier: str) -> dict:
    _enforce_token_rate_limit()
    launch_manager = OAuthLaunchManager()
    row = launch_manager.consume_code(code)
    if not row:
        raise OAuthError('invalid_grant', 'Codigo invalido, expirado, o ya usado.')

    if row['client_id'] != client_id:
        raise OAuthError('invalid_grant', 'El codigo no fue emitido para este client_id.')
    if row['redirect_uri'] != redirect_uri:
        raise OAuthError('invalid_grant', 'redirect_uri no coincide con el usado al autorizar.')
    if not verify_pkce(code_verifier, row['code_challenge']):
        raise OAuthError('invalid_grant', 'code_verifier no corresponde al code_challenge original.')

    access_token = _mint_access_token(
        issuer_base_url, row['user_id'], row['scope'], ttl_seconds=LAUNCH_ACCESS_TOKEN_TTL_SECONDS,
        extra_claims={'username': row['username'], 'role': row['role'], 'client_id': client_id},
    )
    return {
        'access_token': access_token,
        'token_type': 'bearer',
        'expires_in': LAUNCH_ACCESS_TOKEN_TTL_SECONDS,
        'scope': row['scope'],
    }


def validate_access_token(bearer_token: str) -> dict:
    """Verifies a token PIRE itself issued (signature + expiry) and
    returns its claims. Raises OAuthError if invalid/expired, or if the
    client it was issued to has since been deactivated (revocation takes
    effect immediately instead of when the token expires)."""
    from .oauth_keys import get_jwks
    from authlib.jose import JsonWebKey

    jwks = get_jwks()
    jwk = JsonWebKey.import_key(jwks['keys'][0])
    try:
        claims = jwt.decode(bearer_token, jwk)
        claims.validate(leeway=CLOCK_LEEWAY_SECONDS)
    except JoseError as e:
        raise OAuthError('invalid_token', f'Token invalido o expirado: {e}', status=401)
    except Exception:
        raise OAuthError('invalid_token', 'Token invalido.', status=401)

    if claims.get('client_id'):   # Standalone Launch
        client = OAuthLaunchManager().get_client(claims['client_id'])
    else:                         # Backend Services: sub es el client_id
        client = OAuthClientManager().get_client(claims.get('sub', ''))
    if not client or not client['active']:
        raise OAuthError('invalid_token', 'El cliente de este token fue desactivado.', status=401)
    return claims


# ---------------------------------------------------------------------
# Proxy FHIR de solo lectura: limites sobre lo que se reenvia a Blaze
# ---------------------------------------------------------------------
# Hallazgo de la matriz de pruebas: el proxy reenviaba TODOS los
# parametros de busqueda a Blaze, asi que un token con scope solo de
# Observation obtenia nombre, documento, fecha de nacimiento y sexo de
# los pacientes con ?_include=Observation:subject. Se bloquean los
# parametros que traen o filtran por OTROS tipos de recurso, y ademas
# se filtra el Bundle de respuesta por los scopes concedidos.
_BLOCKED_SEARCH_PREFIXES = ('_include', '_revinclude', '_has', '_contained', '_type', '_query', '_filter')


def filter_search_params(args):
    """Returns (params_to_forward, rejected_param_names)."""
    params, rejected = {}, []
    for key, value in args.items():
        base, _, modifier = key.partition(':')
        if (key.startswith(_BLOCKED_SEARCH_PREFIXES) or '.' in key
                or (modifier[:1].isupper())):
            rejected.append(key)
        else:
            params[key] = value
    return params, rejected


def filter_bundle_by_scope(content: bytes, scope: str) -> bytes:
    import json
    allowed = {s.split('/', 1)[1].split('.', 1)[0] for s in (scope or '').split() if '/' in s}
    allowed.add('OperationOutcome')
    try:
        bundle = json.loads(content)
    except Exception:
        return content
    if not isinstance(bundle, dict) or bundle.get('resourceType') != 'Bundle':
        return content
    entries = bundle.get('entry') or []
    kept = [e for e in entries if (e.get('resource') or {}).get('resourceType') in allowed]
    if len(kept) == len(entries):
        return content
    bundle['entry'] = kept
    return json.dumps(bundle).encode('utf-8')
