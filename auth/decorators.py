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
from flask import session, redirect, url_for, flash, abort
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
                flash('No tiene permisos para acceder a esta página', 'danger')
                abort(403)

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
                flash('No tiene permisos para realizar esta acción', 'danger')
                abort(403)

            return f(*args, **kwargs)

        return decorated_function

    return decorator