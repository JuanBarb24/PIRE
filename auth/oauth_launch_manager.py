"""
Registry of SMART on FHIR Standalone Launch clients (third-party apps
that act on behalf of an already-authenticated PIRE staff member), and
storage/validation of the short-lived authorization codes issued
during that flow (Authorization Code + PKCE, RFC 7636).

Unlike Backend Services clients (auth/oauth_client_manager.py), these
are "public" clients — mobile apps or single-page apps that cannot
safely hold a secret. PKCE (a code_verifier/code_challenge pair, unique
per authorization attempt) proves possession instead of a client
secret. What DOES need to be pre-registered and strictly checked is the
redirect_uri: without an exact-match allowlist, an attacker could
register a client and redirect a stolen authorization code to a URL
they control.
"""
import secrets
import uuid
from datetime import datetime
from typing import List, Dict, Optional
from .db import get_db_connection

# user/*.read only: this launch flow is for PIRE staff (medico,
# enfermero, auditor, psicologo, super_admin) authorizing a third-party
# app to act with THEIR existing permissions — not a patient-facing
# flow (PIRE has no patient accounts yet; see Roadmap Fase 3,
# accesibilidad multicanal, RF50-51). Write scopes are out of scope for
# this first iteration, matching the same "starts read-only" decision
# already made for Backend Services.
SUPPORTED_LAUNCH_SCOPES = [
    'user/Patient.read',
    'user/Observation.read',
    'user/Practitioner.read',
    'user/Condition.read',
    'user/FamilyMemberHistory.read',
    'user/MedicationStatement.read',
    'user/RelatedPerson.read',
    'user/RiskAssessment.read',
]

# Which of those map to a resource/action pair in the existing RBAC
# matrix (auth/auth_service.py ROLE_PERMISSIONS) — only Patient and
# Observation are individually gated there today. The remaining
# resource types are not permission-gated on their own in the existing
# system (a role that can read Patient can already see Practitioner,
# Condition, etc. as part of a patient's record in the normal UI), so
# they are granted to any authenticated staff role rather than denied
# by a permission check that doesn't exist for them.
SCOPE_RESOURCE_TO_RBAC = {
    'Patient': 'patient',
    'Observation': 'observation',
}

AUTH_CODE_TTL_SECONDS = 60  # single-use, meant to be exchanged immediately


class OAuthLaunchManager:
    """Manages Standalone Launch clients and authorization codes, in PostgreSQL."""

    def __init__(self):
        self._ensure_tables_exist()

    def _ensure_tables_exist(self):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS oauth_launch_clients (
                        client_id UUID PRIMARY KEY,
                        client_name VARCHAR(200) NOT NULL,
                        redirect_uris TEXT NOT NULL,
                        allowed_scopes TEXT NOT NULL,
                        active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                        created_by VARCHAR(150)
                    )
                """)
                # Roles que pueden autorizar esta app (separados por espacio).
                # NULL = cualquier rol habilitado (apps registradas antes).
                cur.execute("""
                    ALTER TABLE oauth_launch_clients ADD COLUMN IF NOT EXISTS allowed_roles TEXT
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS oauth_auth_codes (
                        code VARCHAR(128) PRIMARY KEY,
                        client_id UUID NOT NULL,
                        user_id VARCHAR(150) NOT NULL,
                        username VARCHAR(150) NOT NULL,
                        role VARCHAR(100) NOT NULL,
                        redirect_uri TEXT NOT NULL,
                        scope TEXT NOT NULL,
                        code_challenge VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                        used BOOLEAN NOT NULL DEFAULT FALSE
                    )
                """)
                conn.commit()

    # ---- clients ----
    def register_client(self, client_name: str, redirect_uris: List[str],
                         allowed_scopes: List[str], created_by: str,
                         allowed_roles: List[str] = None) -> str:
        invalid = set(allowed_scopes) - set(SUPPORTED_LAUNCH_SCOPES)
        if invalid:
            raise ValueError(f"Scopes no soportados: {', '.join(sorted(invalid))}")
        cleaned_uris = [u.strip() for u in redirect_uris if u.strip()]
        if not cleaned_uris:
            raise ValueError("Debe registrar al menos un redirect_uri.")
        for u in cleaned_uris:
            if not (u.startswith('https://') or u.startswith('http://localhost')):
                raise ValueError(
                    f"redirect_uri invalido ({u}): debe ser https://, "
                    f"salvo http://localhost para pruebas locales."
                )

        client_id = str(uuid.uuid4())
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO oauth_launch_clients (
                        client_id, client_name, redirect_uris, allowed_scopes,
                        active, created_at, created_by, allowed_roles
                    ) VALUES (%s, %s, %s, %s, TRUE, NOW(), %s, %s)
                """, (
                    client_id, client_name.strip(), ' '.join(cleaned_uris),
                    ' '.join(allowed_scopes), created_by,
                    ' '.join(allowed_roles) if allowed_roles else None
                ))
                conn.commit()
        return client_id

    def get_client(self, client_id: str) -> Optional[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT client_id, client_name, redirect_uris, allowed_scopes,
                           active, created_at, created_by, allowed_roles
                    FROM oauth_launch_clients WHERE client_id = %s
                """, (client_id,))
                return cur.fetchone()

    def list_clients(self) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT client_id, client_name, redirect_uris, allowed_scopes,
                           active, created_at, created_by, allowed_roles
                    FROM oauth_launch_clients ORDER BY created_at DESC
                """)
                return cur.fetchall()

    def set_active(self, client_id: str, active: bool):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE oauth_launch_clients SET active = %s WHERE client_id = %s",
                    (active, client_id)
                )
                conn.commit()

    # ---- authorization codes ----
    def create_code(self, client_id: str, user_id: str, username: str, role: str,
                     redirect_uri: str, scope: str, code_challenge: str) -> str:
        code = secrets.token_urlsafe(32)
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM oauth_auth_codes
                    WHERE created_at < NOW() - INTERVAL '10 minutes'
                """)
                cur.execute("""
                    INSERT INTO oauth_auth_codes (
                        code, client_id, user_id, username, role,
                        redirect_uri, scope, code_challenge, created_at, used
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), FALSE)
                """, (code, client_id, user_id, username, role, redirect_uri, scope, code_challenge))
                conn.commit()
        return code

    def consume_code(self, code: str) -> Optional[Dict]:
        """Atomically marks a code as used and returns its row — or None
        if it does not exist, is expired, or was already used. Using
        UPDATE ... RETURNING with the 'used = FALSE' guard in the WHERE
        clause makes this safe even if the same code were somehow
        submitted twice at the same instant: only one request can ever
        flip it from unused to used."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE oauth_auth_codes SET used = TRUE
                    WHERE code = %s
                      AND used = FALSE
                      AND created_at > NOW() - INTERVAL '%s seconds'
                    RETURNING client_id, user_id, username, role, redirect_uri,
                              scope, code_challenge
                """, (code, AUTH_CODE_TTL_SECONDS))
                row = cur.fetchone()
                conn.commit()
                return row
