# =============================================================================
# ANEXO: FORMATO PLAN DE PREVENCIÓN DE RECAÍDA (Anexo 18)
# -----------------------------------------------------------------------------
# Séptimo y último del lote de 7 anexos nuevos (ver generar_manual.py,
# Sección 30). Mismo patrón que Plan de tratamiento: anexo dentro de una
# consulta, situacional y no obligatorio, una sola firma auto-capturada,
# revisión del supervisor si lo diligencia un estudiante.
#
# Nota sobre el .docx institucional: el título interno del documento dice
# "PLANEACIÓN DE SESIÓN" (aparente error de copiado del Anexo 17 al crear
# este anexo) — el nombre correcto, usado en todo este módulo, es el del
# archivo: "Formato plan de prevención de recaída".
#
# De la "Red de apoyo para la prevención de recaídas" (4 personas), solo
# la primera es obligatoria — no todos los pacientes necesariamente tienen
# 4 contactos de apoyo disponibles.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_plan_prevencion_recaida"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    fecha_realizacion DATE,
                    fecha_explicacion DATE,
                    estrategias_afrontamiento TEXT,
                    persona1 TEXT,
                    persona2 TEXT,
                    persona3 TEXT,
                    persona4 TEXT,
                    consecuencias_recaida_vida TEXT,
                    resultados_mantener_equilibrio TEXT,
                    plan1_situacion_riesgo TEXT,
                    plan1_plan_inmediato TEXT,
                    plan1_plan_radical TEXT,
                    plan2_situacion_riesgo TEXT,
                    plan2_plan_inmediato TEXT,
                    plan2_plan_radical TEXT,
                    recomendaciones_evitar_recaida TEXT,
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
    """Crea o reemplaza (por consulta_id) el plan de prevención de
    recaída. `datos` trae fecha_realizacion/fecha_explicacion/
    estrategias_afrontamiento/persona1-4/consecuencias_recaida_vida/
    resultados_mantener_equilibrio/plan1_*/plan2_*/
    recomendaciones_evitar_recaida."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('fecha_realizacion') or None, datos.get('fecha_explicacion') or None,
        datos.get('estrategias_afrontamiento'),
        datos.get('persona1'), datos.get('persona2'), datos.get('persona3'), datos.get('persona4'),
        datos.get('consecuencias_recaida_vida'), datos.get('resultados_mantener_equilibrio'),
        datos.get('plan1_situacion_riesgo'), datos.get('plan1_plan_inmediato'), datos.get('plan1_plan_radical'),
        datos.get('plan2_situacion_riesgo'), datos.get('plan2_plan_inmediato'), datos.get('plan2_plan_radical'),
        datos.get('recomendaciones_evitar_recaida'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        fecha_realizacion = %s, fecha_explicacion = %s, estrategias_afrontamiento = %s,
                        persona1 = %s, persona2 = %s, persona3 = %s, persona4 = %s,
                        consecuencias_recaida_vida = %s, resultados_mantener_equilibrio = %s,
                        plan1_situacion_riesgo = %s, plan1_plan_inmediato = %s, plan1_plan_radical = %s,
                        plan2_situacion_riesgo = %s, plan2_plan_inmediato = %s, plan2_plan_radical = %s,
                        recomendaciones_evitar_recaida = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                registro_id = existente['id']
            else:
                registro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        fecha_realizacion, fecha_explicacion, estrategias_afrontamiento,
                        persona1, persona2, persona3, persona4,
                        consecuencias_recaida_vida, resultados_mantener_equilibrio,
                        plan1_situacion_riesgo, plan1_plan_inmediato, plan1_plan_radical,
                        plan2_situacion_riesgo, plan2_plan_inmediato, plan2_plan_radical,
                        recomendaciones_evitar_recaida,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (registro_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, actualizado_por, ahora))
            conn.commit()

    return obtener_por_id(registro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
