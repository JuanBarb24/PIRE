# =============================================================================
# ANEXO: INFORME PSICOLÓGICO
# -----------------------------------------------------------------------------
# Séptimo anexo de Consulta / Atención médica. Un registro por consulta
# (patrón de reemplazo, igual que el resto). El número de sesión se calcula
# una sola vez al crearlo por primera vez, igual que en Certificado de
# proceso terapéutico (contando cuántos informes anteriores tiene el
# paciente en otras consultas) y se conserva en ediciones posteriores; la
# fecha y hora de sesión se toman de la propia consulta.
#
# A diferencia de Reporte de sesión / Cierre de caso / Deserción de terapia
# (que terminan con un campo libre "Responsable de la atención"), este
# anexo termina igual que Certificado de proceso terapéutico: solo la
# identidad auto-capturada del profesional que firma (nombre y documento
# vía Practitioner) + el trazo de firma dibujado — ver
# _anexo_informe_psicologico.html.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_informe_psicologico"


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
                    hora_sesion TIME,
                    edad_actual INT,
                    motivo_consulta TEXT,
                    hipotesis_diagnostica TEXT,
                    objetivo_tratamiento TEXT,
                    estrategias_evaluacion_intervencion TEXT,
                    descripcion_problema_actual TEXT,
                    observacion_valoracion TEXT,
                    resultados_evaluacion TEXT,
                    impresion_diagnostica TEXT,
                    plan_tratamiento TEXT,
                    pronostico TEXT,
                    recomendaciones TEXT,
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


def contar_informes_paciente(fhir_patient_id, excluir_consulta_id=None):
    """Cuántos informes psicológicos tiene ya el paciente en otras
    consultas — usado para calcular el número de sesión de uno nuevo."""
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


def obtener_por_id(informe_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (informe_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, creado_por):
    """Crea o reemplaza (por consulta_id) el informe psicológico. `datos`
    trae las claves: fecha_sesion, hora_sesion, edad_actual, motivo_consulta,
    hipotesis_diagnostica, objetivo_tratamiento,
    estrategias_evaluacion_intervencion, descripcion_problema_actual,
    observacion_valoracion, resultados_evaluacion, impresion_diagnostica,
    plan_tratamiento, pronostico, recomendaciones."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    if existente:
        numero_sesion = existente['numero_sesion']
    else:
        numero_sesion = contar_informes_paciente(fhir_patient_id, excluir_consulta_id=consulta_id) + 1

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        fecha_sesion = %s, hora_sesion = %s, edad_actual = %s,
                        motivo_consulta = %s, hipotesis_diagnostica = %s, objetivo_tratamiento = %s,
                        estrategias_evaluacion_intervencion = %s, descripcion_problema_actual = %s,
                        observacion_valoracion = %s, resultados_evaluacion = %s,
                        impresion_diagnostica = %s, plan_tratamiento = %s, pronostico = %s,
                        recomendaciones = %s, firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, (
                    datos.get('fecha_sesion'), datos.get('hora_sesion'), datos.get('edad_actual'),
                    datos.get('motivo_consulta'), datos.get('hipotesis_diagnostica'), datos.get('objetivo_tratamiento'),
                    datos.get('estrategias_evaluacion_intervencion'), datos.get('descripcion_problema_actual'),
                    datos.get('observacion_valoracion'), datos.get('resultados_evaluacion'),
                    datos.get('impresion_diagnostica'), datos.get('plan_tratamiento'), datos.get('pronostico'),
                    datos.get('recomendaciones'), firmado_por_nombre, firmado_por_documento,
                    firma_imagen, ahora, ahora, consulta_id,
                ))
                informe_id = existente['id']
            else:
                informe_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento, numero_sesion,
                        fecha_sesion, hora_sesion, edad_actual, motivo_consulta,
                        hipotesis_diagnostica, objetivo_tratamiento, estrategias_evaluacion_intervencion,
                        descripcion_problema_actual, observacion_valoracion, resultados_evaluacion,
                        impresion_diagnostica, plan_tratamiento, pronostico, recomendaciones,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    informe_id, consulta_id, fhir_patient_id, numero_documento, numero_sesion,
                    datos.get('fecha_sesion'), datos.get('hora_sesion'), datos.get('edad_actual'), datos.get('motivo_consulta'),
                    datos.get('hipotesis_diagnostica'), datos.get('objetivo_tratamiento'), datos.get('estrategias_evaluacion_intervencion'),
                    datos.get('descripcion_problema_actual'), datos.get('observacion_valoracion'), datos.get('resultados_evaluacion'),
                    datos.get('impresion_diagnostica'), datos.get('plan_tratamiento'), datos.get('pronostico'), datos.get('recomendaciones'),
                    firmado_por_nombre, firmado_por_documento, firma_imagen, ahora,
                    creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(informe_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
