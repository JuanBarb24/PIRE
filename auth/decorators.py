# =============================================================================
# ACCESS CONTROL DECORATORS
# -----------------------------------------------------------------------------
# This module provides decorators for route protection in the PIRE platform.
#
# In the authentication section of the application layer, these decorators
# act as the enforcement mechanism for access control policies. They are
# responsible for:
# - checking whether a user session exists
# - redirecting unauthenticated users to the login page
# - restricting access based on allowed roles
# - restricting access based on fine-grained permissions
#
# These decorators work together with AuthService and Flask session handling
# to secure route-level access throughout the platform.
# =============================================================================

"""
Decorators for access control.

Provides decorators to protect routes with authentication and authorization.
"""

from functools import wraps
from flask import session, redirect, request, url_for, flash
from .auth_service import AuthService


auth_service = AuthService()


def login_required(f):
    """
    Decorator that requires the user to be authenticated.

    Args:
        f: Function to decorate

    Returns:
        function: Decorated function
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Verify that the user session exists
        if 'user_id' not in session:
            flash('Debe iniciar sesión para acceder a esta página', 'warning')
            return redirect(url_for('login'))

        return f(*args, **kwargs)

    return decorated_function


def require_role(*allowed_roles):
    """
    Decorator that requires the user to have one of the allowed roles.

    Args:
        allowed_roles: Roles authorized to access the route

    Returns:
        function: Route decorator
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Verify active session
            if 'user_id' not in session:
                flash('Debe iniciar sesión para acceder a esta página', 'warning')
                return redirect(url_for('login'))

            # Check whether the user's role is in the allowed role list
            user_role = session.get('role')
            if user_role not in allowed_roles:
                # Antes abortaba con un 403 crudo (que nunca mostraba este
                # flash, porque abort() no pasa por una plantilla con
                # bloque de mensajes) y dejaba al usuario sin ninguna
                # salida — hallazgo real: un estudiante que crea un
                # paciente nuevo y es redirigido a Consentimiento
                # informado (reservado a supervisor/admin) quedaba
                # atascado ahí sin poder hacer nada más. Ahora se
                # redirige de vuelta a la página desde la que vino (o a
                # inicio si no hay referer), donde el flash sí se ve.
                flash('No tiene permisos para acceder a esta página', 'danger')
                return redirect(request.referrer or url_for('index'))

            return f(*args, **kwargs)

        return decorated_function

    return decorator


def require_permission(resource, action):
    """
    Decorator that requires a specific permission over a given resource.

    Args:
        resource: Protected resource (patient, observation, user, audit)
        action: Required action (create, read, update, delete)

    Returns:
        function: Route decorator
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Verify active session
            if 'user_id' not in session:
                flash('Debe iniciar sesión para acceder a esta página', 'warning')
                return redirect(url_for('login'))

            # Validate permission through the authorization service
            user_role = session.get('role')
            if not auth_service.has_permission(user_role, resource, action):
                # Mismo fix que en require_role: redirigir en vez de
                # abort(403), para que el flash sí se vea y el usuario
                # no quede sin salida.
                flash('No tiene permisos para realizar esta acción', 'danger')
                return redirect(request.referrer or url_for('index'))

            return f(*args, **kwargs)

        return decorated_function

    return decorator