# =============================================================================
# ANEXO: REPORTE DE SESIÓN / EVOLUCIÓN CLÍNICA
# -----------------------------------------------------------------------------
# Tercer anexo de Consulta / Atención médica. Mismo patrón que
# certificado_proceso_db.py y remision_db.py: vive en Postgres, un registro
# por consulta (reemplazo).
#
# El número de sesión y la fecha/hora se comparten con el Certificado de
# proceso terapéutico y con la propia consulta — no llevan su propio
# conteo independiente (ver reporte_sesion_datos_automaticos() en
# psicologia/routes.py).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_reporte_sesion"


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
                    numero_sesion INT,
                    fecha_sesion DATE,
                    hora_sesion TIME,
                    objetivos_generales_tratamiento TEXT,
                    estado_proceso VARCHAR(20),
                    estado_proceso_cual TEXT,
                    codigo_cups VARCHAR(50),
                    objetivo_sesion TEXT,
                    procedimiento_realizado TEXT,
                    desarrollo_sesion TEXT,
                    evolucion_caso TEXT,
                    compromisos_tareas TEXT,
                    otras_observaciones TEXT,
                    responsable_atencion TEXT,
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


def obtener_por_id(reporte_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (reporte_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) el reporte. `datos` trae las
    claves: edad_actual, numero_sesion, fecha_sesion, hora_sesion,
    objetivos_generales_tratamiento, estado_proceso, estado_proceso_cual,
    codigo_cups, objetivo_sesion, procedimiento_realizado,
    desarrollo_sesion, evolucion_caso, compromisos_tareas,
    otras_observaciones, responsable_atencion."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('edad_actual'), datos.get('numero_sesion'), datos.get('fecha_sesion'),
        datos.get('hora_sesion'), datos.get('objetivos_generales_tratamiento'),
        datos.get('estado_proceso'), datos.get('estado_proceso_cual'), datos.get('codigo_cups'),
        datos.get('objetivo_sesion'), datos.get('procedimiento_realizado'),
        datos.get('desarrollo_sesion'), datos.get('evolucion_caso'),
        datos.get('compromisos_tareas'), datos.get('otras_observaciones'),
        datos.get('responsable_atencion'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        edad_actual = %s, numero_sesion = %s, fecha_sesion = %s, hora_sesion = %s,
                        objetivos_generales_tratamiento = %s, estado_proceso = %s,
                        estado_proceso_cual = %s, codigo_cups = %s, objetivo_sesion = %s,
                        procedimiento_realizado = %s, desarrollo_sesion = %s, evolucion_caso = %s,
                        compromisos_tareas = %s, otras_observaciones = %s, responsable_atencion = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                reporte_id = existente['id']
            else:
                reporte_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        edad_actual, numero_sesion, fecha_sesion, hora_sesion,
                        objetivos_generales_tratamiento, estado_proceso, estado_proceso_cual,
                        codigo_cups, objetivo_sesion, procedimiento_realizado, desarrollo_sesion,
                        evolucion_caso, compromisos_tareas, otras_observaciones, responsable_atencion,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (reporte_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, creado_por, ahora))
            conn.commit()

    return obtener_por_id(reporte_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
