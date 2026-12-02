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

    def get_login_history(self, user_id: str, limit: int = 200) -> List[Dict]:
        """Solo los eventos de sesión de un usuario (login / logout /
        login_failed), del más antiguo al más reciente — para poder
        emparejar cada ingreso con su salida en la vista del supervisor."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, ip_address, timestamp, success
                    FROM audit_log
                    WHERE user_id = %s AND action IN ('login', 'logout', 'login_failed')
                    ORDER BY timestamp ASC
                    LIMIT %s
                """, (user_id, limit))
                return cur.fetchall()

    def get_logs_filtered(self, include_actions=None, exclude_actions=None,
                          user_ids=None, limit: int = 300) -> List[Dict]:
        """Feed de auditoría para la pantalla de Coordinación (admin_psicologia):
        - `include_actions`: si se pasa, solo esas acciones;
        - `exclude_actions`: acciones a descartar (ruido: listados, rate-limit,
          y los eventos de sesión que tienen su propia sección);
        - `user_ids`: si se pasa, solo la actividad de esas cuentas
          (lista de id_user en texto). Una lista vacía -> sin resultados.
        Del más reciente al más antiguo."""
        if user_ids is not None and len(user_ids) == 0:
            return []
        clausulas = []
        params = []
        if include_actions:
            clausulas.append("action = ANY(%s)")
            params.append(list(include_actions))
        if exclude_actions:
            clausulas.append("NOT (action = ANY(%s))")
            params.append(list(exclude_actions))
        if user_ids:
            clausulas.append("user_id = ANY(%s)")
            params.append([str(u) for u in user_ids])
        where = ("WHERE " + " AND ".join(clausulas)) if clausulas else ""
        params.append(limit)
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT id, user_id, username, action, resource_type,
                           resource_id, details, ip_address, timestamp, success
                    FROM audit_log
                    {where}
                    ORDER BY timestamp DESC
                    LIMIT %s
                """, tuple(params))
                return cur.fetchall()

    def get_all_login_events(self, limit: int = 2000) -> List[Dict]:
        """Todos los eventos de sesión (login / logout / login_failed) de
        todos los usuarios, ordenados por usuario y luego por hora, para
        emparejar ingreso/salida por usuario en la pantalla de Coordinación."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, user_id, username, action, ip_address, timestamp, success
                    FROM audit_log
                    WHERE action IN ('login', 'logout', 'login_failed')
                    ORDER BY user_id ASC, timestamp ASC
                    LIMIT %s
                """, (limit,))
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