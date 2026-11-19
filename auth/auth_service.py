import secrets
import string
from typing import Optional, Dict
from .user_manager import UserManager
from .audit_manager import AuditManager


# 'admin_psicologia' (Decanatura/Coordinador del Consultorio Psicológico,
# creado desde la propia pantalla de usuarios de Psicología) NO tiene
# entrada aquí a propósito: todas las rutas del resto de PIRE (app.py) usan
# @require_permission contra este diccionario, y un rol ausente aquí
# siempre resulta en acceso denegado (ver has_permission más abajo). Así
# queda con acceso completo DENTRO de Psicología (por sus propios
# @require_role, que sí lo incluyen junto a 'super_admin') pero sin ningún
# acceso al resto de la plataforma — a diferencia de 'super_admin', que es
# el único rol con acceso real a toda PIRE.
ROLE_PERMISSIONS = {
    'super_admin': {
        'patient': ['create', 'read', 'update', 'delete'],
        'observation': ['create', 'read', 'delete'],
        'user': ['create', 'read', 'delete'],
        'audit': ['read'],
        'imaging': ['read', 'link', 'confirm', 'delete']
    },
    'medico': {
        'patient': ['create', 'read', 'update'],
        'observation': ['create', 'read', 'delete'],
        'user': [],
        'audit': [],
        'imaging': ['read', 'link', 'confirm']
    },
    'enfermero': {
        'patient': ['read'],
        'observation': ['create', 'read'],
        'user': [],
        'audit': [],
        'imaging': ['read']
    },
    'auditor': {
        'patient': ['read'],
        'observation': ['read'],
        'user': [],
        'audit': ['read'],
        'imaging': ['read']
    },
    'docente_supervisor': {
        'patient': ['create', 'read', 'update'],
        'observation': [],
        'user': [],
        'audit': ['read']
    },
    'estudiante_pregrado': {
        'patient': ['create', 'read'],
        'observation': [],
        'user': [],
        'audit': []
    },
    'estudiante_posgrado': {
        'patient': ['create', 'read'],
        'observation': [],
        'user': [],
        'audit': []
    },
    # Solo apps externas (SMART on FHIR Standalone Launch). Puede leer
    # pacientes y observaciones UNICAMENTE a traves de una app autorizada:
    # el guard de app.py (_restringir_rol_solo_apps) le bloquea toda la
    # interfaz de PIRE. Pensado para usuarios externos (p. ej. personal de
    # otra institucion) que no deben entrar a la plataforma.
    'apps_externas': {
        'patient': ['read'],
        'observation': ['read'],
        'user': [],
        'audit': []
    }
}

APPS_ONLY_ROLE = 'apps_externas'


# Mapea roles con módulo propio a su página de entrada tras el login.
# Agregar un perfil nuevo con home propio es una línea aquí, no un cambio
# en la lógica de login. 'super_admin' no tiene entrada propia a
# propósito: es un rol de toda la plataforma PIRE, no solo de Psicología
# (ver Catalogo_Servicios_Roles_Psicologia_PIRE.xlsx — reemplaza al
# antiguo rol 'psicologo', eliminado, que sí era exclusivo del módulo).
ROLE_HOME = {
    # admin_psicologia es un rol de coordinación / auditoría (solo lectura):
    # entra directo a la pantalla de Coordinación, no al inicio operativo.
    'admin_psicologia': 'psicologia.coordinacion',
    'docente_supervisor': 'psicologia.home',
    'estudiante_pregrado': 'psicologia.home',
    'estudiante_posgrado': 'psicologia.home',
    'estudiante_sistemas': 'psicologia.estudiantes_listar_pacientes',
    'apps_externas': 'solo_apps_inicio',
}


class AuthService:
    def __init__(self):
        self.user_manager = UserManager()
        self.audit_manager = AuditManager()

    def login(self, username: str, password: str, ip_address: str = '') -> Optional[Dict]:
        if not self.user_manager.verify_password(username, password):
            user = self.user_manager.get_user_by_username(username)
            user_id = user['id_user'] if user else 'unknown'

            self.audit_manager.log_action(
                user_id=user_id,
                username=username,
                action='login_failed',
                ip_address=ip_address,
                success=False
            )
            return None

        user = self.user_manager.get_user_by_username(username)

        self.audit_manager.log_action(
            user_id=user['id_user'],
            username=user['user_name'],
            action='login',
            ip_address=ip_address,
            success=True
        )

        return user

    def logout(self, user_id: str, username: str, ip_address: str = ''):
        self.audit_manager.log_action(
            user_id=user_id,
            username=username,
            action='logout',
            ip_address=ip_address,
            success=True
        )

    def has_permission(self, role: str, resource: str, action: str) -> bool:
        if role not in ROLE_PERMISSIONS:
            return False
        if resource not in ROLE_PERMISSIONS[role]:
            return False
        return action in ROLE_PERMISSIONS[role][resource]

    def generate_secure_password(self, length: int = 12) -> str:
        if length < 10:
            length = 10
        if length > 15:
            length = 15

        lowercase = string.ascii_lowercase
        uppercase = string.ascii_uppercase
        digits = string.digits
        special = '!@#$%&*'

        password = [
            secrets.choice(lowercase),
            secrets.choice(uppercase),
            secrets.choice(digits),
            secrets.choice(special)
        ]

        all_chars = lowercase + uppercase + digits + special
        password += [secrets.choice(all_chars) for _ in range(length - 4)]
        secrets.SystemRandom().shuffle(password)

        return ''.join(password)

    def generate_username(self, first_name: str, last_name: str, document: str) -> str:
        first_name = first_name.strip().lower()
        last_name = last_name.strip().lower()
        document = document.strip()

        first_letter = first_name[0] if first_name else 'x'
        last_digits = document[-4:] if len(document) >= 4 else document
        username = f"{first_letter}.{last_name}.{last_digits}"

        base_username = username
        counter = 1
        while self.user_manager.username_exists(username):
            username = f"{base_username}{counter}"
            counter += 1

        return username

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
        self.audit_manager.log_action(
            user_id=user_id,
            username=username,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            success=success
        )