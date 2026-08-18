# =============================================================================
# ANEXO: FORMATO DE REMISIÓN
# -----------------------------------------------------------------------------
# Segundo anexo de Consulta / Atención médica (ver services/anexos_registro.py
# y services/consultas_db.py). Mismo patrón que certificado_proceso_db.py:
# vive en Postgres (no en el servidor FHIR), un registro por consulta
# (reemplazo — volver a guardar actualiza el mismo registro).
#
# A diferencia del certificado, no lleva conteo de sesiones — una remisión
# es un documento puntual, no algo que se repita cada sesión.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_remision"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    edad_actual INT,
                    especialidad_remitida TEXT,
                    motivo_remision TEXT,
                    firmado_por_nombre VARCHAR(200),
                    firmado_por_documento VARCHAR(20),
                    firma_imagen TEXT,
                    firmado_en TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL,
                    actualizado_en TIMESTAMP
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def obtener_por_consulta(consulta_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE consulta_id = %s", (consulta_id,))
            return cur.fetchone()


def obtener_por_id(remision_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (remision_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) la remisión. `datos` trae las
    claves: edad_actual, especialidad_remitida, motivo_remision. `firma_imagen`
    es el trazo dibujado con el mouse (data URL PNG en base64)."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        edad_actual = %s, especialidad_remitida = %s, motivo_remision = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, (
                    datos.get('edad_actual'), datos.get('especialidad_remitida'), datos.get('motivo_remision'),
                    firmado_por_nombre, firmado_por_documento, firma_imagen,
                    ahora, ahora, consulta_id,
                ))
                remision_id = existente['id']
            else:
                remision_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento, edad_actual,
                        especialidad_remitida, motivo_remision,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    remision_id, consulta_id, fhir_patient_id, numero_documento, datos.get('edad_actual'),
                    datos.get('especialidad_remitida'), datos.get('motivo_remision'),
                    firmado_por_nombre, firmado_por_documento, firma_imagen, ahora,
                    creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(remision_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
