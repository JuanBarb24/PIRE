# =============================================================================
# RETIRO VOLUNTARIO DEL PROCESO TERAPÉUTICO (Anexo 2)
# -----------------------------------------------------------------------------
# Vive en la misma pantalla independiente que Consentimiento informado
# (ver consentimiento_informado_db.py, psicologia/routes.py:
# consentimiento_paciente) — no dentro de ninguna consulta ni depende de
# que el paciente tenga alguna registrada. Al igual que él, se firma UNA
# SOLA VEZ por paciente (fhir_patient_id es UNIQUE).
#
# Firmar un Retiro voluntario YA NO elimina el Consentimiento informado
# anterior del paciente (corregido 2026-10-12 a pedido de Psicología:
# ambos deben coexistir para mantener el seguimiento del caso — ver
# psicologia/routes.py: retiro_voluntario_guardar/retiro_voluntario_menor_
# guardar). La dirección contraria sí sigue así: firmar un Consentimiento
# informado NUEVO elimina un Retiro voluntario anterior (ver
# consentimiento_informado_db.py y consentimiento_informado_*_guardar en
# routes.py) — significa que el paciente volvió al proceso.
#
# La firma es la del PACIENTE, igual que en Consentimiento informado —
# mismo criterio, sin verificación de correo/OTP aparte.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_retiro_voluntario"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    motivo TEXT,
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
            # independizarlo en su propia pantalla. Ver la nota equivalente
            # en consentimiento_informado_db.py.
            cur.execute(f"ALTER TABLE {TABLE_NAME} DROP COLUMN IF EXISTS consulta_id")
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def obtener_por_paciente(fhir_patient_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(retiro_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (retiro_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, motivo, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el retiro voluntario del
    paciente. `motivo` lo diligencia el profesional, según lo que reporta
    el paciente — no se autocompleta. `firma_imagen` es el trazo dibujado
    con el mouse por el PACIENTE (data URL PNG en base64)."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        motivo = %s, firmado_por_nombre = %s,
                        firmado_por_documento = %s, firma_imagen = %s, firmado_en = %s,
                        actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    motivo, firmado_por_nombre,
                    firmado_por_documento, firma_imagen, ahora,
                    ahora, fhir_patient_id,
                ))
                retiro_id = existente['id']
            else:
                retiro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento, motivo,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    retiro_id, fhir_patient_id, numero_documento, motivo,
                    firmado_por_nombre, firmado_por_documento, firma_imagen, ahora,
                    creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(retiro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient), y
    también al firmar un Consentimiento informado nuevo — si el paciente
    tenía un retiro voluntario registrado, queda sin efecto (ver
    psicologia/routes.py: consentimiento_informado_guardar)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
