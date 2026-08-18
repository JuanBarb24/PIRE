"""
Registry of OAuth2/SMART on FHIR Backend Services clients (external
systems authorized to pull FHIR data from PIRE), and replay protection
for their signed client-assertion JWTs.

Follows the SMART App Launch "Backend Services" profile: each client is
"confidential asymmetric" — it registers a public key (no shared secret
ever travels over the network) and authenticates each token request by
signing a short-lived JWT assertion with its private key.
"""
import uuid
from datetime import datetime
from typing import List, Dict, Optional
from .db import get_db_connection

# Scopes PIRE is able to grant today. Kept as an explicit allowlist —
# Super Admin can only grant scopes for FHIR resource types PIRE actually
# exposes (see smart/fhir_proxy read-only routes), and only .read, since
# Backend Services integrations start read-only by design (RF30-32).
SUPPORTED_SCOPES = [
    'system/Patient.read',
    'system/Observation.read',
    'system/Practitioner.read',
    'system/Condition.read',
    'system/FamilyMemberHistory.read',
    'system/MedicationStatement.read',
    'system/RelatedPerson.read',
    'system/RiskAssessment.read',
]


class OAuthClientManager:
    """Manages OAuth2 Backend Services clients, stored in PostgreSQL."""

    def __init__(self):
        self._ensure_tables_exist()

    def _ensure_tables_exist(self):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS oauth_clients (
                        client_id UUID PRIMARY KEY,
                        client_name VARCHAR(200) NOT NULL,
                        public_key_pem TEXT NOT NULL,
                        allowed_scopes TEXT NOT NULL,
                        active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMP NOT NULL,
                        created_by VARCHAR(150)
                    )
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS oauth_jti_seen (
                        jti VARCHAR(255) PRIMARY KEY,
                        client_id UUID NOT NULL,
                        seen_at TIMESTAMP NOT NULL
                    )
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_oauth_jti_seen_at
                    ON oauth_jti_seen(seen_at)
                """)
                conn.commit()

    def register_client(self, client_name: str, public_key_pem: str,
                         allowed_scopes: List[str], created_by: str) -> str:
        invalid = set(allowed_scopes) - set(SUPPORTED_SCOPES)
        if invalid:
            raise ValueError(f"Scopes no soportados: {', '.join(sorted(invalid))}")

        client_id = str(uuid.uuid4())
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO oauth_clients (
                        client_id, client_name, public_key_pem,
                        allowed_scopes, active, created_at, created_by
                    ) VALUES (%s, %s, %s, %s, TRUE, %s, %s)
                """, (
                    client_id, client_name.strip(), public_key_pem.strip(),
                    ' '.join(allowed_scopes), datetime.now(), created_by
                ))
                conn.commit()
        return client_id

    def get_client(self, client_id: str) -> Optional[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT client_id, client_name, public_key_pem,
                           allowed_scopes, active, created_at, created_by
                    FROM oauth_clients WHERE client_id = %s
                """, (client_id,))
                return cur.fetchone()

    def list_clients(self) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT client_id, client_name, allowed_scopes, active,
                           created_at, created_by
                    FROM oauth_clients ORDER BY created_at DESC
                """)
                return cur.fetchall()

    def set_active(self, client_id: str, active: bool):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE oauth_clients SET active = %s WHERE client_id = %s",
                    (active, client_id)
                )
                conn.commit()

    def check_and_record_jti(self, jti: str, client_id: str) -> bool:
        """Returns True the first time a given assertion jti is seen for
        a client (and records it), False if it has already been used —
        preventing a captured/replayed client assertion from being
        reused to mint another access token. Also opportunistically
        prunes old entries so this table never grows unbounded (client
        assertions are only valid for a few minutes, per SMART Backend
        Services, so nothing older than that needs to be kept)."""
        # Uses Postgres's own NOW() for both the prune comparison and the
        # inserted timestamp, instead of Python's datetime.now(). Mixing
        # a Python-side naive local timestamp with a SQL-side NOW() (on
        # RDS, UTC) compares two clocks that disagree by the server's UTC
        # offset — on this deployment (UTC-5) that made every freshly
        # inserted row look already-expired to the very next DELETE,
        # silently defeating replay protection. Letting the database be
        # the single clock removes that class of bug entirely.
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM oauth_jti_seen WHERE seen_at < NOW() - INTERVAL '10 minutes'"
                )
                cur.execute(
                    "SELECT 1 FROM oauth_jti_seen WHERE jti = %s", (jti,)
                )
                if cur.fetchone():
                    conn.commit()
                    return False
                cur.execute(
                    "INSERT INTO oauth_jti_seen (jti, client_id, seen_at) VALUES (%s, %s, NOW())",
                    (jti, client_id)
                )
                conn.commit()
                return True
