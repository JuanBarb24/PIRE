# =============================================================================
# CONSENTIMIENTO INFORMADO ADULTOS (Anexo 1)
# -----------------------------------------------------------------------------
# A diferencia de los anexos de Consulta / Atención médica (que viven por
# consulta), este NO vive dentro de ninguna consulta ni depende de que el
# paciente tenga alguna registrada: es un requisito independiente, propio
# del paciente, con su propia pantalla y su propio botón en el historial
# de consultas (ver psicologia/routes.py:consentimiento_paciente y
# psicologia/templates/psicologia/consultas/listar.html). Se firma UNA
# SOLA VEZ por paciente — fhir_patient_id es UNIQUE.
#
# La firma es la del PACIENTE (no la del profesional autenticado, a
# diferencia de todos los demás anexos): se dibuja con el mouse en el
# mismo paso, sin verificación de correo/OTP — mismo criterio que la firma
# del profesional en el Certificado de proceso terapéutico (ver
# certificado_proceso_db.py), aplicado aquí a la identidad del paciente en
# vez de la del profesional.
#
# Firmar un Consentimiento informado NUEVO elimina un Retiro voluntario
# anterior (ver retiro_voluntario_db.py) — significa que el paciente
# volvió al proceso. La dirección contraria NO es así desde 2026-10-12:
# firmar un Retiro voluntario ya no elimina el Consentimiento informado
# anterior (se conserva, para mantener el seguimiento del caso).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_consentimiento_informado"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    firmado_por_nombre VARCHAR(200),
                    firmado_por_documento VARCHAR(20),
                    firma_imagen TEXT,
                    firmado_en TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL,
                    actualizado_en TIMESTAMP
                )
            """)
            # consulta_id vivió aquí originalmente (cuando este anexo se
            # diligenciaba desde dentro de una consulta) — se quitó al
            # independizarlo en su propia pantalla. ALTER ... DROP COLUMN
            # IF EXISTS es idempotente, seguro de correr en instalaciones
            # nuevas (donde la columna nunca existió) y existentes.
            cur.execute(f"ALTER TABLE {TABLE_NAME} DROP COLUMN IF EXISTS consulta_id")
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def obtener_por_paciente(fhir_patient_id):
    """Registro del consentimiento del paciente, o None si no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(consentimiento_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (consentimiento_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el consentimiento del
    paciente. `firma_imagen` es el trazo dibujado con el mouse por el
    PACIENTE (data URL PNG en base64)."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    firmado_por_nombre, firmado_por_documento,
                    firma_imagen, ahora, ahora, fhir_patient_id,
                ))
                consentimiento_id = existente['id']
            else:
                consentimiento_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    consentimiento_id, fhir_patient_id, numero_documento,
                    firmado_por_nombre, firmado_por_documento, firma_imagen, ahora,
                    creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(consentimiento_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient), y
    también al firmar un Retiro voluntario nuevo (ver retiro_voluntario_db.py)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
