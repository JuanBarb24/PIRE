import uuid
from datetime import datetime
from typing import List, Dict
from .db import get_db_connection


class AuditManager:
    """Manages audit logging stored in PostgreSQL."""

    def __init__(self):
        self._ensure_table_exists()

    def _ensure_table_exists(self):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS audit_log (
                        id UUID PRIMARY KEY,
                        user_id VARCHAR(150),
                        username VARCHAR(150),
                        action VARCHAR(100) NOT NULL,
                        resource_type VARCHAR(100),
                        resource_id VARCHAR(150),
                        details TEXT,
                        ip_address VARCHAR(100),
                        timestamp TIMESTAMP NOT NULL,
                        success BOOLEAN NOT NULL DEFAULT TRUE
                    )
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_audit_user_id
                    ON audit_log(user_id)
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_audit_action
                    ON audit_log(action)
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_audit_timestamp
                    ON audit_log(timestamp DESC)
                """)
                conn.commit()

    def log_action(
        self,
        user_id: str,
        username: str,
        action: str,
        resource_type: str = '',
        resource_id: str = '',
        details: str = '',
        ip_address: str = '',
        success: bool = True
    ):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO audit_log (
                        id, user_id, username, action, resource_type,
                        resource_id, details, ip_address, timestamp, success
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    str(uuid.uuid4()),
                    user_id or '',
                    username or '',
                    action,
                    resource_type or '',
                    resource_id or '',
                    details or '',
                    ip_address or '',
                    datetime.now(),
                    success
                ))
                conn.commit()

    def get_all_logs(self, limit: int = 100) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, resource_type,
                           resource_id, details, ip_address, timestamp, success
                    FROM audit_log
                    ORDER BY timestamp DESC
                    LIMIT %s
                """, (limit,))
                return cur.fetchall()

    def get_logs_by_user(self, user_id: str, limit: int = 50) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, resource_type,
                           resource_id, details, ip_address, timestamp, success
                    FROM audit_log
                    WHERE user_id = %s
                    ORDER BY timestamp DESC
                    LIMIT %s
                """, (user_id, limit))
                return cur.fetchall()

    def get_logs_by_action(self, action: str, limit: int = 50) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, resource_type,
                           resource_id, details, ip_address, timestamp, success
                    FROM audit_log
                    WHERE action = %s
                    ORDER BY timestamp DESC
                    LIMIT %s
                """, (action, limit))
                return cur.fetchall()

    def get_logs_by_resource(self, resource_type: str, resource_id: str, limit: int = 200) -> List[Dict]:
        """Historial completo de auditoría de un recurso puntual (p.ej. un
        paciente por su id de FHIR) — usado por la interfaz de auditoría
        de Psicología para mostrar todos los cambios hechos a un paciente
        específico."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, resource_type,
                           resource_id, details, ip_address, timestamp, success
                    FROM audit_log
                    WHERE resource_type = %s AND resource_id = %s
                    ORDER BY timestamp DESC
                    LIMIT %s
                """, (resource_type, resource_id, limit))
                return cur.fetchall()