# =============================================================================
# ANEXO: PLANEACIÓN DE SESIÓN (Anexo 17)
# -----------------------------------------------------------------------------
# Sexto del lote de 7 anexos nuevos (ver generar_manual.py, Sección 30).
# Mismo patrón que Informe psicológico: el número de sesión se calcula
# una sola vez al crearlo por primera vez (contando cuántas planeaciones
# anteriores tiene el paciente en otras consultas) y se conserva en
# ediciones posteriores; la fecha de sesión se toma de la propia consulta,
# no se escribe a mano. Una sola firma auto-capturada de quien lo
# diligencia, con revisión del supervisor si lo diligencia un estudiante
# (revisiones_estudiante_db).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_planeacion_sesion"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    numero_sesion INT NOT NULL,
                    fecha_sesion DATE,
                    objetivo TEXT,
                    temas_trabajar TEXT,
                    actividades_terapeuticas TEXT,
                    tareas_fuera_sesion TEXT,
                    observaciones TEXT,
                    firmado_por_nombre VARCHAR(200),
                    firmado_por_documento VARCHAR(20),
                    firma_imagen TEXT,
                    firmado_en TIMESTAMP,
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


def contar_planeaciones_paciente(fhir_patient_id, excluir_consulta_id=None):
    """Cuántas planeaciones de sesión tiene ya el paciente en otras
    consultas — usado para calcular el número de sesión de una nueva."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if excluir_consulta_id:
                cur.execute(f"""
                    SELECT COUNT(*) AS total FROM {TABLE_NAME}
                    WHERE fhir_patient_id = %s AND consulta_id != %s
                """, (fhir_patient_id, excluir_consulta_id))
            else:
                cur.execute(f"""
                    SELECT COUNT(*) AS total FROM {TABLE_NAME}
                    WHERE fhir_patient_id = %s
                """, (fhir_patient_id,))
            return cur.fetchone()['total']


def obtener_por_consulta(consulta_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE consulta_id = %s", (consulta_id,))
            return cur.fetchone()


def obtener_por_id(registro_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (registro_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos,
            firmado_por_nombre, firmado_por_documento, firma_imagen, actualizado_por):
    """Crea o reemplaza (por consulta_id) la planeación de sesión. `datos`
    trae fecha_sesion/objetivo/temas_trabajar/actividades_terapeuticas/
    tareas_fuera_sesion/observaciones."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    if existente:
        numero_sesion = existente['numero_sesion']
    else:
        numero_sesion = contar_planeaciones_paciente(fhir_patient_id, excluir_consulta_id=consulta_id) + 1

    campos = (
        datos.get('fecha_sesion'), datos.get('objetivo'), datos.get('temas_trabajar'),
        datos.get('actividades_terapeuticas'), datos.get('tareas_fuera_sesion'), datos.get('observaciones'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        fecha_sesion = %s, objetivo = %s, temas_trabajar = %s,
                        actividades_terapeuticas = %s, tareas_fuera_sesion = %s, observaciones = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                registro_id = existente['id']
            else:
                registro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento, numero_sesion,
                        fecha_sesion, objetivo, temas_trabajar,
                        actividades_terapeuticas, tareas_fuera_sesion, observaciones,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (registro_id, consulta_id, fhir_patient_id, numero_documento, numero_sesion) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, actualizado_por, ahora))
            conn.commit()

    return obtener_por_id(registro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
