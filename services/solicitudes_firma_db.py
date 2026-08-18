# =============================================================================
# SOLICITUDES DE FIRMA (token + OTP) — consentimiento de tratamiento de
# datos Y autorización de cambio en historia clínica
# -----------------------------------------------------------------------------
# Estado efímero del flujo de firma: token de un solo uso enviado por
# correo, hash del código OTP, intentos y expiración. El resultado final
# (consentimiento u autorización firmada) NO vive aquí — queda como
# recurso FHIR Consent (ver fhir_consentimiento_builder.py); esta tabla
# solo sostiene el proceso de verificación hasta que eso ocurre.
#
# `tipo` distingue el propósito de la solicitud:
#   - 'tratamiento_datos': consentimiento de tratamiento de datos (una
#     sola vez, referencial).
#   - 'autorizacion_cambio_hc': autoriza al profesional a editar
#     secciones ya guardadas de la historia clínica por una ventana de
#     tiempo (`autorizado_hasta`) — ver services/consentimiento_service.py
#     y la lógica de bloqueo en psicologia/routes.py.
#
# Misma convención que pacientes_locales_db.py: módulo de funciones (no
# clase), get_db_connection() de auth/db.py, RealDictCursor.
# =============================================================================

import uuid
from datetime import datetime, timedelta

from auth.db import get_db_connection

TABLE_NAME = "solicitudes_firma_consentimiento"
MAX_INTENTOS_OTP = 5
VIGENCIA_MINUTOS = 30


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    token VARCHAR(64) NOT NULL UNIQUE,
                    correo_destino VARCHAR(150) NOT NULL,
                    otp_hash VARCHAR(200) NOT NULL,
                    otp_intentos INT NOT NULL DEFAULT 0,
                    estado VARCHAR(20) NOT NULL DEFAULT 'pendiente',
                    creado_at TIMESTAMP NOT NULL,
                    expira_at TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    consent_fhir_id VARCHAR(64)
                )
            """)
            # Columnas agregadas después de la creación inicial de la tabla
            # (ADD COLUMN IF NOT EXISTS es idempotente, mismo patrón que
            # pacientes_locales_db.py) para soportar la autorización de
            # cambio de historia clínica sin romper las filas ya creadas
            # para consentimiento de tratamiento de datos.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS tipo VARCHAR(30) NOT NULL DEFAULT 'tratamiento_datos'")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS autorizado_hasta TIMESTAMP")
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_token
                ON {TABLE_NAME}(token)
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def crear_solicitud(fhir_patient_id, numero_documento, token, correo_destino, otp_hash, creado_por, tipo='tratamiento_datos'):
    ahora = datetime.now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, token, correo_destino,
                    otp_hash, otp_intentos, estado, creado_at, expira_at, creado_por, tipo
                ) VALUES (%s, %s, %s, %s, %s, %s, 0, 'pendiente', %s, %s, %s, %s)
            """, (
                str(uuid.uuid4()), fhir_patient_id, numero_documento, token, correo_destino,
                otp_hash, ahora, ahora + timedelta(minutes=VIGENCIA_MINUTOS), creado_por, tipo
            ))
            conn.commit()


def obtener_por_token(token):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE token = %s", (token,))
            return cur.fetchone()


def incrementar_intento_otp(token):
    """Suma un intento fallido y, si se agotan los intentos permitidos,
    marca la solicitud como 'expirado'. Devuelve el registro actualizado."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET otp_intentos = otp_intentos + 1
                WHERE token = %s
            """, (token,))
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET estado = 'expirado'
                WHERE token = %s AND otp_intentos >= %s AND estado = 'pendiente'
            """, (token, MAX_INTENTOS_OTP))
            conn.commit()
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE token = %s", (token,))
            return cur.fetchone()


def marcar_verificado(token):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET estado = 'verificado'
                WHERE token = %s AND estado = 'pendiente'
            """, (token,))
            conn.commit()


def marcar_firmado(token, consent_fhir_id, autorizado_hasta=None):
    """`autorizado_hasta` solo aplica a solicitudes tipo
    'autorizacion_cambio_hc' — define hasta cuándo queda desbloqueada la
    edición de la historia clínica para ese paciente."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET estado = 'firmado', consent_fhir_id = %s, autorizado_hasta = %s
                WHERE token = %s AND estado = 'verificado'
            """, (consent_fhir_id, autorizado_hasta, token))
            conn.commit()


def marcar_expirado(token):
    """Usado cuando el tiempo de vigencia (no los intentos) es lo que
    venció. No pisa una solicitud ya firmada."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET estado = 'expirado'
                WHERE token = %s AND estado != 'firmado'
            """, (token,))
            conn.commit()
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE token = %s", (token,))
            return cur.fetchone()


def eliminar_solicitudes_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient) para
    no dejar solicitudes de firma huérfanas cuando el Patient de FHIR ya
    no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()


def obtener_autorizacion_vigente(patient_id):
    """La solicitud 'autorizacion_cambio_hc' firmada más reciente cuya
    ventana de autorización todavía no venció, o None si no hay ninguna
    vigente. Usada para decidir si las secciones de historia clínica ya
    guardadas se pueden volver a editar."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE fhir_patient_id = %s AND tipo = 'autorizacion_cambio_hc'
                  AND estado = 'firmado' AND autorizado_hasta > %s
                ORDER BY autorizado_hasta DESC LIMIT 1
            """, (patient_id, datetime.now()))
            return cur.fetchone()
