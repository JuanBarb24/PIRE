import secrets
import string
from typing import Optional, Dict
from .user_manager import UserManager
from .audit_manager import AuditManager


ROLE_PERMISSIONS = {
    'super_admin': {
        'patient': ['create', 'read', 'update', 'delete'],
        'observation': ['create', 'read', 'delete'],
        'user': ['create', 'read', 'delete'],
        'audit': ['read']
    },
    'medico': {
        'patient': ['create', 'read', 'update'],
        'observation': ['create', 'read', 'delete'],
        'user': [],
        'audit': []
    },
    'enfermero': {
        'patient': ['read'],
        'observation': ['create', 'read'],
        'user': [],
        'audit': []
    },
    'auditor': {
        'patient': ['read'],
        'observation': ['read'],
        'user': [],
        'audit': ['read']
    },
    'psicologo': {
        'patient': ['create', 'read'],
        'observation': [],
        'user': [],
        'audit': []
    }
}


# Mapea roles con módulo propio a su página de entrada tras el login.
# Agregar un perfil nuevo con home propio es una línea aquí, no un cambio
# en la lógica de login.
ROLE_HOME = {
    'psicologo': 'psicologia.home',
    'estudiante_sistemas': 'psicologia.estudiantes_listar_pacientes',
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