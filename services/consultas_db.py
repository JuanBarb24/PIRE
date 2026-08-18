# =============================================================================
# CONSULTAS / ATENCIÓN MÉDICA
# -----------------------------------------------------------------------------
# Un paciente puede tener varias consultas a lo largo del tiempo (a
# diferencia de las 8 secciones clínicas de la historia clínica, que son
# de reemplazo — un solo snapshot vigente por paciente). Cada consulta es
# un evento con su propia fecha, y dentro de ella el profesional elige
# cuáles anexos (ver services/anexos_registro.py) aplican para esa
# atención puntual.
#
# El contenido clínico de cada anexo (una vez que cada uno se construya)
# vive donde tenga sentido para ese anexo — no aquí. Estas dos tablas solo
# sostienen el evento "consulta" y qué anexos se seleccionaron/completaron
# para ella.
#
# Misma convención que solicitudes_firma_db.py y pacientes_locales_db.py:
# módulo de funciones (no clase), get_db_connection() de auth/db.py,
# RealDictCursor.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_CONSULTAS = "psicologia_consultas"
TABLE_ANEXOS = "psicologia_consulta_anexos"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_CONSULTAS} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    fecha_consulta TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_CONSULTAS}_fhir_id
                ON {TABLE_CONSULTAS}(fhir_patient_id)
            """)
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_ANEXOS} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL,
                    anexo_key VARCHAR(60) NOT NULL,
                    estado VARCHAR(20) NOT NULL DEFAULT 'pendiente',
                    actualizado_en TIMESTAMP,
                    UNIQUE(consulta_id, anexo_key)
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_ANEXOS}_consulta_id
                ON {TABLE_ANEXOS}(consulta_id)
            """)
            conn.commit()


def crear_consulta(fhir_patient_id, numero_documento, creado_por):
    ahora = datetime.now()
    consulta_id = str(uuid.uuid4())
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_CONSULTAS} (
                    id, fhir_patient_id, numero_documento, fecha_consulta,
                    creado_por, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s)
            """, (consulta_id, fhir_patient_id, numero_documento, ahora, creado_por, ahora))
            conn.commit()
    return consulta_id


def obtener_consultas_paciente(fhir_patient_id):
    """Historial de consultas del paciente, de la más reciente a la más
    antigua."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_CONSULTAS}
                WHERE fhir_patient_id = %s
                ORDER BY fecha_consulta DESC
            """, (fhir_patient_id,))
            return cur.fetchall()


def obtener_primera_consulta(fhir_patient_id):
    """La consulta más antigua del paciente — usada por anexos que
    necesitan saber desde cuándo lleva el paciente en proceso (p.ej. el
    Certificado de proceso terapéutico)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_CONSULTAS}
                WHERE fhir_patient_id = %s
                ORDER BY fecha_consulta ASC LIMIT 1
            """, (fhir_patient_id,))
            return cur.fetchone()


def obtener_consulta(consulta_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_CONSULTAS} WHERE id = %s", (consulta_id,))
            return cur.fetchone()


def obtener_anexos_consulta(consulta_id):
    """{anexo_key: estado} de los anexos completados para una consulta —
    un anexo sin fila aquí simplemente todavía no se ha diligenciado
    (no hay paso de selección: todo anexo registrado en
    ANEXOS_DISPONIBLES está siempre disponible para diligenciarse en
    cualquier consulta)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT anexo_key, estado FROM {TABLE_ANEXOS} WHERE consulta_id = %s", (consulta_id,))
            return {fila['anexo_key']: fila['estado'] for fila in cur.fetchall()}


def marcar_anexo_completado(consulta_id, anexo_key):
    """Registra que un anexo quedó diligenciado para esta consulta.
    Upsert: crea la fila si es la primera vez que se guarda ese anexo en
    esta consulta, o solo actualiza la fecha si ya existía."""
    ahora = datetime.now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_ANEXOS} (id, consulta_id, anexo_key, estado, actualizado_en)
                VALUES (%s, %s, %s, 'completado', %s)
                ON CONFLICT (consulta_id, anexo_key)
                DO UPDATE SET estado = 'completado', actualizado_en = EXCLUDED.actualizado_en
            """, (str(uuid.uuid4()), consulta_id, anexo_key, ahora))
            conn.commit()


def eliminar_consultas_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient) para
    no dejar consultas ni selecciones de anexos huérfanas."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                DELETE FROM {TABLE_ANEXOS} WHERE consulta_id IN (
                    SELECT id FROM {TABLE_CONSULTAS} WHERE fhir_patient_id = %s
                )
            """, (fhir_patient_id,))
            cur.execute(f"DELETE FROM {TABLE_CONSULTAS} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
