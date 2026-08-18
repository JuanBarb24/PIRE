# =============================================================================
# ANEXO: CIERRE DE CASO
# -----------------------------------------------------------------------------
# Cuarto anexo de Consulta / Atención médica. Mismo patrón que
# certificado_proceso_db.py, remision_db.py y reporte_sesion_db.py: vive en
# Postgres, un registro por consulta (reemplazo).
#
# A diferencia de los otros anexos, el número de sesiones atendidas y las
# fechas de primera y última sesión NO se calculan solos: los diligencia el
# profesional a mano (ver _anexo_cierre_caso.html).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_cierre_caso"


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
                    procedimientos_intervencion TEXT,
                    razon_cierre TEXT,
                    consideraciones_recaidas TEXT,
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


def obtener_por_id(cierre_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (cierre_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) el cierre de caso. `datos` trae las
    claves: edad_actual, numero_sesiones_atendidas, fecha_primera_sesion,
    fecha_ultima_sesion, necesidades_identificadas, necesidades_abordadas,
    procedimientos_intervencion, razon_cierre, consideraciones_recaidas,
    otras_observaciones, responsable_atencion."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('edad_actual'), datos.get('numero_sesiones_atendidas'),
        datos.get('fecha_primera_sesion'), datos.get('fecha_ultima_sesion'),
        datos.get('necesidades_identificadas'), datos.get('necesidades_abordadas'),
        datos.get('procedimientos_intervencion'), datos.get('razon_cierre'),
        datos.get('consideraciones_recaidas'), datos.get('otras_observaciones'),
        datos.get('responsable_atencion'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        edad_actual = %s, numero_sesiones_atendidas = %s,
                        fecha_primera_sesion = %s, fecha_ultima_sesion = %s,
                        necesidades_identificadas = %s, necesidades_abordadas = %s,
                        procedimientos_intervencion = %s, razon_cierre = %s,
                        consideraciones_recaidas = %s, otras_observaciones = %s,
                        responsable_atencion = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                cierre_id = existente['id']
            else:
                cierre_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        edad_actual, numero_sesiones_atendidas, fecha_primera_sesion,
                        fecha_ultima_sesion, necesidades_identificadas, necesidades_abordadas,
                        procedimientos_intervencion, razon_cierre, consideraciones_recaidas,
                        otras_observaciones, responsable_atencion,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (cierre_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, creado_por, ahora))
            conn.commit()

    return obtener_por_id(cierre_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
