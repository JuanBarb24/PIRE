# =============================================================================
# APPLICATION SETTINGS
# -----------------------------------------------------------------------------
# This module contains the global configuration of the FHIR application.
#
# In the application-layer architecture of PIRE, this file represents the
# shared configuration layer. Its purpose is to centralize technical settings
# that are reused across multiple modules of the platform.
#
# It includes configuration for:
# - the FHIR server base URL
# - application secrets and debug mode
# - future database connectivity
# - logging parameters
# - Colombian validation constants
# - FHIR profile URLs used by interoperable resources
#
# This file allows the rest of the platform to consume shared parameters from
# a single source of truth.
# =============================================================================

"""
Global configuration for the FHIR application.

Contains settings for:
- FHIR server
- security and sessions
- database connectivity (future)
- logging
- Colombia-specific validations
"""

import os
from pathlib import Path


# -------------------------------------------------------------------------
# BASE DIRECTORY
# -------------------------------------------------------------------------
# Resolve the root directory of the project so that relative paths can be
# built consistently across the application.
# -------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent


# -------------------------------------------------------------------------
# FHIR SERVER CONFIGURATION
# -------------------------------------------------------------------------
# Load the HAPI FHIR base URL from an external configuration file.
# This allows the application to connect to a configurable FHIR backend
# without hardcoding the server address directly in the source code.
# -------------------------------------------------------------------------
def load_fhir_config():
    """
    Load the FHIR server base URL from a configuration file.

    Returns:
        str: Base URL of the FHIR server
    """
    config_file = BASE_DIR / 'config' / 'fhir_config.txt'
    try:
        with open(config_file, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return "http://localhost:8080/fhir"  # Default fallback


FHIR_BASE_URL = os.environ.get('FHIR_BASE_URL') or load_fhir_config()


# -------------------------------------------------------------------------
# APPLICATION SETTINGS
# -------------------------------------------------------------------------
# These variables define general application behavior such as secret
# management and debug mode.
#
# SECRET_KEY has no hardcoded fallback on purpose: Flask uses it to sign
# session cookies and CSRF tokens. A known, public default value would let
# anyone forge both. It must always come from the environment (systemd
# EnvironmentFile in production); the app fails fast at startup if missing.
# -------------------------------------------------------------------------
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is not set. Configure it via the environment "
        "(systemd EnvironmentFile=/etc/pire/db.env) — this application "
        "will not start with the bundled default signing key."
    )

DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'


# -------------------------------------------------------------------------
# DATABASE CONFIGURATION
# -------------------------------------------------------------------------
# Reserved for future integration with a relational database backend.
# Currently the prototype uses local files and FHIR resources, but this
# dictionary prepares the platform for future persistence expansion.
#
# DB_PASSWORD has no hardcoded fallback on purpose: it is a real credential
# and must always come from the environment (systemd EnvironmentFile in
# production). The app fails fast at startup if it is missing instead of
# silently falling back to a bundled default.
# -------------------------------------------------------------------------
DB_PASSWORD = os.environ.get('DB_PASSWORD')
if not DB_PASSWORD:
    raise RuntimeError(
        "DB_PASSWORD is not set. Configure it via the environment "
        "(systemd EnvironmentFile=/etc/pire/db.env) — this application "
        "will not start with a hardcoded default password."
    )

DATABASE_CONFIG = {
    'host': os.environ.get('DB_HOST', 'pire-lab-postgres.cuxggauqq74h.us-east-1.rds.amazonaws.com'),
    'port': os.environ.get('DB_PORT', '5432'),
    'name': os.environ.get('DB_NAME', 'postgres'),
    'user': os.environ.get('DB_USER', 'pireadmin'),
    'password': DB_PASSWORD
}


# -------------------------------------------------------------------------
# LOGGING CONFIGURATION
# -------------------------------------------------------------------------
# Defines the logging level and target log file location.
# -------------------------------------------------------------------------
LOGGING_CONFIG = {
    'level': os.environ.get('LOG_LEVEL', 'INFO'),
    'file': BASE_DIR / 'logs' / 'app.log'
}


# -------------------------------------------------------------------------
# COLOMBIA-SPECIFIC VALIDATION CONSTANTS
# -------------------------------------------------------------------------
# These constants support local validation rules, including valid document
# types and country codes relevant to the platform context.
# -------------------------------------------------------------------------
TIPOS_DOCUMENTO_VALIDOS = ["CC", "TI", "CE", "PA", "RC", "MS", "AS"]
PAISES_VALIDOS = [
    "CO", "US", "FR", "ES", "MX", "AR", "BR", "PE", "CL", "EC",
    "VE", "BO", "UY", "PY", "GY", "SR", "GF", "DE", "IT", "GB"
]


# -------------------------------------------------------------------------
# FHIR COLOMBIA PROFILE REFERENCES
# -------------------------------------------------------------------------
# These URLs reference profile and code system definitions used to align
# Patient and related resources with the Colombian interoperability context.
# -------------------------------------------------------------------------
FHIR_PROFILES = {
    'patient': 'https://www.minsalud.gov.co/ihc/fhir/StructureDefinition/PacienteCo',
    'identifier_system': 'https://www.minsalud.gov.co/ihc/fhir/CodeSystem/IdentificadoresPersonaCS',
    'country_system': 'https://www.minsalud.gov.co/ihc/fhir/CodeSystem/PaisesCS'
}
