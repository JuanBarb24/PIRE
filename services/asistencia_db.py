# =============================================================================
# ANEXO: CONTROL DE ASISTENCIA
# -----------------------------------------------------------------------------
# Reproduce el Anexo 4 institucional: una tabla de asistencia que crece con
# cada sesión (No, Fecha, Hora, Asistió, Objetivo de sesión, Observaciones,
# Firma paciente). A diferencia del Certificado de proceso terapéutico (un
# documento por consulta puntual), esta tabla es acumulativa por PACIENTE —
# no está ligada a una consulta específica — así que vive como su propia
# sección desde la ficha del paciente, no dentro de Consulta / Atención
# médica.
#
# "Firma paciente" es un campo de texto libre (lo que el profesional anota
# a mano al momento de la sesión), no una firma electrónica verificada —
# el paciente no tiene cuenta en PIRE.
#
# Misma convención que consultas_db.py: módulo de funciones (no clase),
# get_db_connection() de auth/db.py, RealDictCursor.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "control_asistencia"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    numero_fila INT NOT NULL,
                    fecha DATE NOT NULL,
                    hora TIME,
                    asistio BOOLEAN NOT NULL,
                    objetivo_sesion TEXT,
                    observaciones TEXT,
                    firma_paciente VARCHAR(200),
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def agregar_fila(fhir_patient_id, numero_documento, datos, creado_por):
    """`datos` trae las claves: fecha, hora, asistio (bool), objetivo_sesion,
    observaciones, firma_paciente. El número de fila se calcula solo
    (siguiente consecutivo del paciente)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT COALESCE(MAX(numero_fila), 0) AS maximo FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            numero_fila = cur.fetchone()['maximo'] + 1

            fila_id = str(uuid.uuid4())
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, numero_fila, fecha, hora,
                    asistio, objetivo_sesion, observaciones, firma_paciente,
                    creado_por, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                fila_id, fhir_patient_id, numero_documento, numero_fila,
                datos.get('fecha'), datos.get('hora'), datos.get('asistio'),
                datos.get('objetivo_sesion'), datos.get('observaciones'), datos.get('firma_paciente'),
                creado_por, datetime.now(),
            ))
            conn.commit()
    return fila_id


def obtener_filas_paciente(fhir_patient_id):
    """Filas de asistencia del paciente, en el orden en que se agregaron."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE fhir_patient_id = %s
                ORDER BY numero_fila ASC
            """, (fhir_patient_id,))
            return cur.fetchall()


def obtener_fila(fila_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (fila_id,))
            return cur.fetchone()


def eliminar_fila(fila_id, fhir_patient_id):
    """Borra una fila puntual (para corregir un error de captura) — se
    exige también el id del paciente para no borrar una fila de otro
    paciente por error."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE id = %s AND fhir_patient_id = %s", (fila_id, fhir_patient_id))
            conn.commit()


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
