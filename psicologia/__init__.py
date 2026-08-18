from flask import Blueprint

psicologia_bp = Blueprint(
    'psicologia',
    __name__,
    template_folder='templates',
    static_folder='static',
    url_prefix='/psicologia'
)

from . import routes  # noqa: E402,F401
