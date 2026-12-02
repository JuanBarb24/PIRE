import uuid
from datetime import datetime
from typing import Optional, List, Dict
from werkzeug.security import generate_password_hash, check_password_hash
from .db import get_db_connection


class UserManager:
    """Manages users stored in PostgreSQL."""

    def __init__(self):
        self._ensure_table_exists()

    def _ensure_table_exists(self):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id_user UUID PRIMARY KEY,
                        user_name VARCHAR(150) UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        rol VARCHAR(50) NOT NULL,
                        create_datetime TIMESTAMP NOT NULL,
                        tipo_asignacion VARCHAR(50) NOT NULL,
                        practitioner_id VARCHAR(150),
                        is_active BOOLEAN NOT NULL DEFAULT TRUE
                    )
                """)
                # supervisor_id: para los estudiantes en práctica formativa
                # de Psicología (estudiante_pregrado / estudiante_posgrado),
                # el id_user del docente_supervisor al que pertenece el
                # estudiante (su grupo/clase). NULL para todos los demás
                # roles y para estudiantes todavía sin asignar. Sin FK
                # formal, igual que el resto de estas tablas.
                cur.execute("""
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS supervisor_id UUID
                """)
                # Permiso explicito para autorizar apps SMART (Standalone
                # Launch). Apagado por defecto: el super admin lo habilita
                # usuario por usuario. El rol 'apps_externas' no lo necesita.
                cur.execute("""
                    ALTER TABLE users ADD COLUMN IF NOT EXISTS
                    puede_autorizar_apps BOOLEAN NOT NULL DEFAULT FALSE
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_users_username
                    ON users(user_name)
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_users_supervisor
                    ON users(supervisor_id)
                """)
                conn.commit()

    def get_user_by_username(self, username: str) -> Optional[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_user, user_name, rol, create_datetime,
                           tipo_asignacion, practitioner_id, is_active
                    FROM users
                    WHERE user_name = %s AND is_active = TRUE
                    LIMIT 1
                """, (username,))
                return cur.fetchone()

    def get_user_auth_by_username(self, username: str) -> Optional[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_user, user_name, password_hash, rol, create_datetime,
                           tipo_asignacion, practitioner_id, is_active
                    FROM users
                    WHERE user_name = %s AND is_active = TRUE
                    LIMIT 1
                """, (username,))
                return cur.fetchone()

    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_user, user_name, rol, create_datetime,
                           tipo_asignacion, practitioner_id, is_active, supervisor_id,
                           puede_autorizar_apps
                    FROM users
                    WHERE id_user = %s AND is_active = TRUE
                    LIMIT 1
                """, (user_id,))
                return cur.fetchone()

    def puede_autorizar_apps(self, user_id: str) -> bool:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT puede_autorizar_apps FROM users WHERE id_user = %s AND is_active = TRUE",
                    (user_id,))
                row = cur.fetchone()
                return bool(row and row['puede_autorizar_apps'])

    def set_puede_autorizar_apps(self, user_id: str, valor: bool):
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE users SET puede_autorizar_apps = %s WHERE id_user = %s",
                            (bool(valor), user_id))
                conn.commit()

    def get_all_users(self) -> List[Dict]:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_user, user_name, rol, create_datetime,
                           tipo_asignacion, practitioner_id, is_active, supervisor_id
                    FROM users
                    WHERE is_active = TRUE
                    ORDER BY create_datetime DESC
                """)
                return cur.fetchall()

    def listar_por_supervisor(self, supervisor_id: str) -> List[Dict]:
        """Usuarios activos que tienen a `supervisor_id` como su docente
        supervisor asignado (users.supervisor_id) — los estudiantes del
        grupo de ese docente."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id_user, user_name, rol, create_datetime,
                           tipo_asignacion, practitioner_id, is_active, supervisor_id
                    FROM users
                    WHERE supervisor_id = %s AND is_active = TRUE
                    ORDER BY create_datetime DESC
                """, (supervisor_id,))
                return cur.fetchall()

    def create_user(
        self,
        username: str,
        password: str,
        rol: str,
        tipo_asignacion: str,
        practitioner_id: str = '',
        supervisor_id: str = None
    ) -> Dict:
        if self.get_user_by_username(username):
            raise ValueError(f"El usuario '{username}' ya existe")

        user = {
            'id_user': str(uuid.uuid4()),
            'user_name': username,
            'rol': rol,
            'create_datetime': datetime.now(),
            'tipo_asignacion': tipo_asignacion,
            'practitioner_id': practitioner_id or None,
            'supervisor_id': supervisor_id or None,
            'password_hash': generate_password_hash(password),
            'is_active': True
        }

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO users (
                        id_user, user_name, password_hash, rol,
                        create_datetime, tipo_asignacion, practitioner_id, is_active,
                        supervisor_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    user['id_user'],
                    user['user_name'],
                    user['password_hash'],
                    user['rol'],
                    user['create_datetime'],
                    user['tipo_asignacion'],
                    user['practitioner_id'],
                    user['is_active'],
                    user['supervisor_id']
                ))
                conn.commit()

        return {
            'id_user': user['id_user'],
            'user_name': user['user_name'],
            'rol': user['rol'],
            'create_datetime': user['create_datetime'].isoformat(),
            'tipo_asignacion': user['tipo_asignacion'],
            'practitioner_id': user['practitioner_id'],
            'supervisor_id': user['supervisor_id'],
            'is_active': user['is_active']
        }

    def set_supervisor(self, user_id: str, supervisor_id: Optional[str]) -> bool:
        """Asigna (o reasigna, o des-asigna con supervisor_id=None) el
        docente_supervisor al que pertenece un estudiante. No valida el rol
        del supervisor — eso lo hace la capa de Psicología antes de llamar
        aquí (ver crear_usuario / detalle_usuario)."""
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users
                    SET supervisor_id = %s
                    WHERE id_user = %s AND is_active = TRUE
                """, (supervisor_id or None, user_id))
                updated = cur.rowcount > 0
                conn.commit()
                return updated

    def delete_user(self, user_id: str) -> bool:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users
                    SET is_active = FALSE
                    WHERE id_user = %s AND is_active = TRUE
                """, (user_id,))
                updated = cur.rowcount
                conn.commit()
                return updated > 0

    def verify_password(self, username: str, password: str) -> bool:
        user = self.get_user_auth_by_username(username)
        if not user:
            return False
        return check_password_hash(user['password_hash'], password)
    
    def update_password(self, user_id: str, new_password: str) -> bool:
        """
        Actualiza la contraseña de un usuario almacenando solo el hash.
        Retorna True si se actualizó correctamente, False si el usuario no existe.
        """
        if not user_id:
            raise ValueError("user_id es obligatorio")

        if not new_password or not new_password.strip():
            raise ValueError("new_password es obligatoria")

        password_hash = generate_password_hash(new_password.strip())

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users
                    SET password_hash = %s
                    WHERE id_user = %s AND is_active = TRUE
                """, (password_hash, user_id))

                updated = cur.rowcount > 0
                conn.commit()
                return updated

    def username_exists(self, username: str) -> bool:
        return self.get_user_by_username(username) is not None