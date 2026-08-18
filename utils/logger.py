# =============================================================================
# APPLICATION LOGGER
# -----------------------------------------------------------------------------
# This module provides centralized logging utilities for the FHIR application.
#
# In the architecture of PIRE, this file represents a transversal support
# component used across different sections of the system. Its purpose is to
# standardize how the application records operational events, errors, and
# security-related activity.
#
# It supports:
# - patient-related actions
# - application errors
# - security events
#
# Logs are written simultaneously to a file and to the console so they can be
# inspected during development and persisted for later review.
# =============================================================================

"""
Centralized logging system for the FHIR application.

Provides structured logging for:
- patient actions
- errors
- security events

Logs are written to both file and console.
"""

import logging
import os
from config.settings import LOGGING_CONFIG


class AppLogger:
    """Utility class for application logging."""

    @staticmethod
    def setup_logger():
        """
        Configure the application logger.

        This method creates the log directory if necessary and configures
        logging handlers for both file and console output.

        Returns:
            logging.Logger: Configured application logger
        """
        # Create the logs directory if it does not exist
        log_dir = os.path.dirname(LOGGING_CONFIG['file'])
        os.makedirs(log_dir, exist_ok=True)

        # Configure logging output, level, format, and handlers
        logging.basicConfig(
            level=getattr(logging, LOGGING_CONFIG['level']),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(LOGGING_CONFIG['file']),
                logging.StreamHandler()
            ]
        )

        return logging.getLogger('fhir_app')

    @staticmethod
    def log_patient_action(action, patient_id=None, user_ip=None, details=None,
                            registrar_auditoria=False, resource_type='Patient'):
        """
        Register a patient-related action.

        Args:
            action: Action type (CREATE_PATIENT, DELETE_PATIENT, etc.)
            patient_id: Patient identifier
            user_ip: Client IP address
            details: Additional contextual details
            registrar_auditoria: si es True, además de escribir al archivo
                de log (como siempre), guarda el registro en la tabla
                audit_log de PostgreSQL — para que quede disponible en la
                interfaz de auditoría (quién, cuándo, qué acción, sobre
                qué paciente). Por defecto es False para no cambiar el
                comportamiento de las llamadas existentes; se activa
                explícitamente solo en las acciones que representan un
                cambio real (crear/editar/eliminar), no en las de solo
                consulta.
            resource_type: tipo de recurso FHIR sobre el que se actúa
                ('Patient' u 'Observation'). El nombre del método sigue
                siendo genérico por compatibilidad con las llamadas ya
                existentes, que no lo pasan y por eso siguen auditando
                como 'Patient' por defecto.
        """
        logger = logging.getLogger('fhir_app')

        log_message = f"PATIENT_ACTION: {action}"
        if patient_id:
            log_message += f" | Patient ID: {patient_id}"
        if user_ip:
            log_message += f" | IP: {user_ip}"
        if details:
            log_message += f" | Details: {details}"

        logger.info(log_message)

        if registrar_auditoria:
            try:
                from flask import session
                from auth.audit_manager import AuditManager
                AuditManager().log_action(
                    user_id=session.get('user_id', ''),
                    username=session.get('username', 'desconocido'),
                    action=action,
                    resource_type=resource_type,
                    resource_id=patient_id or '',
                    details=details or '',
                    ip_address=user_ip or '',
                    success=True,
                )
            except Exception as e:
                # El registro de auditoría nunca debe tumbar la acción
                # real que se está auditando — si falla, solo queda
                # constancia en el log de errores.
                logger.error(f"No se pudo registrar en audit_log: {e}")

    @staticmethod
    def log_error(error, context=None):
        """
        Register an application error.

        Args:
            error: Exception instance or error message
            context: Context where the error occurred
        """
        logger = logging.getLogger('fhir_app')

        error_message = f"ERROR: {str(error)}"
        if context:
            error_message += f" | Context: {context}"

        logger.error(error_message)

    @staticmethod
    def log_security_event(event_type, details=None, user_ip=None):
        """
        Register a security-related event.

        Args:
            event_type: Type of security event
            details: Additional context
            user_ip: Client IP address
        """
        logger = logging.getLogger('fhir_app')

        security_message = f"SECURITY: {event_type}"
        if user_ip:
            security_message += f" | IP: {user_ip}"
        if details:
            security_message += f" | Details: {details}"

        logger.warning(security_message)