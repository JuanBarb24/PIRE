# =============================================================================
# ANEXO: DESERCIÓN DE TERAPIA
# -----------------------------------------------------------------------------
# Quinto anexo de Consulta / Atención médica. Mismo patrón que
# cierre_caso_db.py (y los demás anexos): vive en Postgres, un registro por
# consulta (reemplazo).
#
# Igual que en Cierre de caso, el número de sesiones atendidas y las fechas
# de primera y última sesión las diligencia el profesional a mano, no se
# calculan solas (ver _anexo_desercion_terapia.html).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_desercion_terapia"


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
                    numero_sesiones_atendidas INT,
                    fecha_primera_sesion DATE,
                    fecha_ultima_sesion DATE,
                    necesidades_identificadas TEXT,
                    necesidades_abordadas TEXT,
                    procedimientos_evaluacion_intervencion TEXT,
                    motivo_desercion TEXT,
                    intento_reincorporacion VARCHAR(10),
                    actividades_reincorporacion_cuales TEXT,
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


def obtener_por_id(desercion_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (desercion_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) la deserción de terapia. `datos`
    trae las claves: edad_actual, numero_sesiones_atendidas,
    fecha_primera_sesion, fecha_ultima_sesion, necesidades_identificadas,
    necesidades_abordadas, procedimientos_evaluacion_intervencion,
    motivo_desercion, intento_reincorporacion, actividades_reincorporacion_cuales,
    otras_observaciones, responsable_atencion."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('edad_actual'), datos.get('numero_sesiones_atendidas'),
        datos.get('fecha_primera_sesion'), datos.get('fecha_ultima_sesion'),
        datos.get('necesidades_identificadas'), datos.get('necesidades_abordadas'),
        datos.get('procedimientos_evaluacion_intervencion'), datos.get('motivo_desercion'),
        datos.get('intento_reincorporacion'), datos.get('actividades_reincorporacion_cuales'),
        datos.get('otras_observaciones'), datos.get('responsable_atencion'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        edad_actual = %s, numero_sesiones_atendidas = %s,
                        fecha_primera_sesion = %s, fecha_ultima_sesion = %s,
                        necesidades_identificadas = %s, necesidades_abordadas = %s,
                        procedimientos_evaluacion_intervencion = %s, motivo_desercion = %s,
                        intento_reincorporacion = %s, actividades_reincorporacion_cuales = %s,
                        otras_observaciones = %s, responsable_atencion = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                desercion_id = existente['id']
            else:
                desercion_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        edad_actual, numero_sesiones_atendidas, fecha_primera_sesion,
                        fecha_ultima_sesion, necesidades_identificadas, necesidades_abordadas,
                        procedimientos_evaluacion_intervencion, motivo_desercion,
                        intento_reincorporacion, actividades_reincorporacion_cuales,
                        otras_observaciones, responsable_atencion,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (desercion_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, creado_por, ahora))
            conn.commit()

    return obtener_por_id(desercion_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
