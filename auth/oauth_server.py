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
import time
import uuid
from authlib.jose import jwt, JoseError
from .oauth_keys import load_signing_key, SIGNING_KEY_ID
from .oauth_client_manager import OAuthClientManager

ACCESS_TOKEN_TTL_SECONDS = 300  # 5 minutes — short-lived by design; the
# client is expected to request a fresh token (a cheap, local operation
# for it) rather than PIRE issuing long-lived bearer tokens for a
# system-to-system integration.

CLIENT_ASSERTION_TYPE = 'urn:ietf:params:oauth:client-assertion-type:jwt-bearer'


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
        claims = jwt.decode(assertion, client_public_key_pem)
        claims.validate(leeway=30)
        return claims
    except JoseError as e:
        raise OAuthError('invalid_client', f'Firma o reclamos del client_assertion invalidos: {e}')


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

    now = int(time.time())
    access_token_claims = {
        'iss': issuer_base_url,
        'sub': client_id,
        'aud': issuer_base_url + '/fhir-api',
        'scope': granted_scope_str,
        'iat': now,
        'exp': now + ACCESS_TOKEN_TTL_SECONDS,
        'jti': str(uuid.uuid4()),
    }
    signing_key = load_signing_key()
    header = {'alg': 'RS256', 'kid': SIGNING_KEY_ID}
    access_token = jwt.encode(header, access_token_claims, signing_key).decode('ascii')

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


def validate_access_token(bearer_token: str) -> dict:
    """Verifies a token PIRE itself issued (signature + expiry) and
    returns its claims. Raises OAuthError if invalid/expired."""
    from .oauth_keys import get_jwks
    from authlib.jose import JsonWebKey

    jwks = get_jwks()
    jwk = JsonWebKey.import_key(jwks['keys'][0])
    try:
        claims = jwt.decode(bearer_token, jwk)
        claims.validate(leeway=30)
    except JoseError as e:
        raise OAuthError('invalid_token', f'Token invalido o expirado: {e}', status=401)
    return claims
