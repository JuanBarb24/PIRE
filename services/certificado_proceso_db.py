# =============================================================================
# ANEXO: CERTIFICADO DE PROCESO TERAPÉUTICO
# -----------------------------------------------------------------------------
# Primer anexo de Consulta / Atención médica (ver services/anexos_registro.py
# y services/consultas_db.py). Vive en Postgres, no en el servidor FHIR —
# como el resto de la infraestructura de Consulta, porque es un documento de
# workflow ligado a una consulta puntual, no un recurso clínico compartido.
#
# Un certificado por consulta (patrón de reemplazo: volver a guardar
# actualiza el mismo registro, identificado por consulta_id). El número de
# sesión se calcula una sola vez al crearlo por primera vez — contando
# cuántos certificados anteriores tiene el paciente en OTRAS consultas — y
# se conserva en las ediciones posteriores del mismo certificado, para que
# corregir texto no altere el conteo de sesiones.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_certificado_proceso"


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
                    fecha_inicio_proceso DATE,
                    edad_actual INT,
                    hallazgos TEXT,
                    antecedentes TEXT,
                    descripcion_problematica TEXT,
                    estado_actual TEXT,
                    estrategias_resultados TEXT,
                    conclusiones TEXT,
                    recomendaciones TEXT,
                    solicitado_por TEXT,
                    firmado_por_nombre VARCHAR(200),
                    firmado_por_documento VARCHAR(20),
                    firmado_en TIMESTAMP NOT NULL,
                    firma_imagen TEXT,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL,
                    actualizado_en TIMESTAMP
                )
            """)
            # Columna agregada después de la creación inicial de la tabla
            # (ADD COLUMN IF NOT EXISTS es idempotente, mismo patrón que
            # pacientes_locales_db.py y solicitudes_firma_db.py) — guarda el
            # trazo de la firma dibujada con el mouse, en base64 (data URL
            # PNG), además de los datos de firma que ya se capturaban solos.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS firma_imagen TEXT")
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def contar_certificados_paciente(fhir_patient_id, excluir_consulta_id=None):
    """Cuántos certificados tiene ya el paciente en otras consultas — usado
    para calcular el número de sesión de uno nuevo."""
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


def obtener_por_id(certificado_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (certificado_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) el certificado. `datos` trae las
    claves: fecha_inicio_proceso, edad_actual, hallazgos, antecedentes,
    descripcion_problematica, estado_actual, estrategias_resultados,
    conclusiones, recomendaciones, solicitado_por. `firma_imagen` es el
    trazo dibujado con el mouse (data URL PNG en base64)."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    if existente:
        numero_sesion = existente['numero_sesion']
    else:
        numero_sesion = contar_certificados_paciente(fhir_patient_id, excluir_consulta_id=consulta_id) + 1

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        fecha_inicio_proceso = %s, edad_actual = %s, hallazgos = %s,
                        antecedentes = %s, descripcion_problematica = %s, estado_actual = %s,
                        estrategias_resultados = %s, conclusiones = %s, recomendaciones = %s,
                        solicitado_por = %s, firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, (
                    datos.get('fecha_inicio_proceso'), datos.get('edad_actual'), datos.get('hallazgos'),
                    datos.get('antecedentes'), datos.get('descripcion_problematica'), datos.get('estado_actual'),
                    datos.get('estrategias_resultados'), datos.get('conclusiones'), datos.get('recomendaciones'),
                    datos.get('solicitado_por'), firmado_por_nombre, firmado_por_documento,
                    firma_imagen, ahora, ahora, consulta_id,
                ))
                certificado_id = existente['id']
            else:
                certificado_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento, numero_sesion,
                        fecha_inicio_proceso, edad_actual, hallazgos, antecedentes,
                        descripcion_problematica, estado_actual, estrategias_resultados,
                        conclusiones, recomendaciones, solicitado_por,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    certificado_id, consulta_id, fhir_patient_id, numero_documento, numero_sesion,
                    datos.get('fecha_inicio_proceso'), datos.get('edad_actual'), datos.get('hallazgos'),
                    datos.get('antecedentes'), datos.get('descripcion_problematica'), datos.get('estado_actual'),
                    datos.get('estrategias_resultados'), datos.get('conclusiones'), datos.get('recomendaciones'),
                    datos.get('solicitado_por'), firmado_por_nombre, firmado_por_documento, firma_imagen, ahora,
                    creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(certificado_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
