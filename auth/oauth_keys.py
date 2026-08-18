"""
RSA signing key management for PIRE's own OAuth2/SMART on FHIR token
issuance.

PIRE acts as its own Authorization Server (issues access tokens) and
Resource Server (validates them on the FHIR proxy), so it needs one RSA
keypair to sign the access tokens it issues. This is separate from the
public key that each *external client* registers with PIRE to sign its
own client-assertion JWTs (see oauth_client_manager.py) — that keypair
belongs to the client, not to PIRE.

The private key is generated once, on first use, and persisted outside
the git-tracked application directory (alongside /etc/pire/db.env),
never inside /opt/pire/flask/app.
"""
import os
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from authlib.jose import JsonWebKey

SIGNING_KEY_PATH = os.environ.get(
    # /etc/pire es root:root 700 (mismo tratamiento que db.env) — el
    # servicio corre como pire-svc y no puede escribir ahi. Esta llave,
    # a diferencia de SECRET_KEY/DB_PASSWORD, no la provisiona un humano
    # de antemano: la genera la propia app en su primer arranque, asi
    # que necesita vivir en un directorio que pire-svc ya sea dueño
    # (igual que /var/lib/pire-svc/.gunicorn/, el socket de control de
    # gunicorn).
    'OAUTH_SIGNING_KEY_PATH', '/var/lib/pire-svc/oauth_signing_key.pem'
)
SIGNING_KEY_ID = 'pire-oauth-signing-key-1'


def _generate_and_persist_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    os.makedirs(os.path.dirname(SIGNING_KEY_PATH), exist_ok=True)
    fd = os.open(SIGNING_KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(pem)
    except Exception:
        # If we failed mid-write, do not leave a partial/insecure key file.
        if os.path.exists(SIGNING_KEY_PATH):
            os.remove(SIGNING_KEY_PATH)
        raise
    return key


def load_signing_key():
    """Returns the cryptography RSA private key object, generating and
    persisting one on first call if none exists yet."""
    if os.path.exists(SIGNING_KEY_PATH):
        with open(SIGNING_KEY_PATH, 'rb') as f:
            return serialization.load_pem_private_key(f.read(), password=None)
    return _generate_and_persist_key()


def get_signing_key_pem():
    key = load_signing_key()
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def get_jwks():
    """Public JWK Set for PIRE's own signing key, served at
    /.well-known/jwks.json so that relying parties (and PIRE itself,
    when validating the tokens it issued) can verify token signatures."""
    key = load_signing_key()
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    jwk = JsonWebKey.import_key(public_pem, {'kty': 'RSA'})
    jwk_dict = jwk.as_dict()
    jwk_dict['kid'] = SIGNING_KEY_ID
    jwk_dict['use'] = 'sig'
    jwk_dict['alg'] = 'RS256'
    return {'keys': [jwk_dict]}
