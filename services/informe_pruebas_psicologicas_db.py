# =============================================================================
# ANEXO: INFORME DE APLICACIÓN DE PRUEBAS PSICOLÓGICAS (Anexo 15)
# -----------------------------------------------------------------------------
# Cuarto del lote de 7 anexos nuevos (ver generar_manual.py, Sección 30).
# A diferencia de Consentimiento informado/Contrato conductual (aparte del
# paciente), este SÍ vive dentro de una consulta — mismo patrón de
# reemplazo por consulta que Ampliación psicodinámica: una sola firma
# auto-capturada de quien lo diligencia (_datos_firma_profesional() en
# routes.py), con el mecanismo ya existente de revisión del supervisor si
# lo diligencia un estudiante (revisiones_estudiante_db). "Evaluador" es
# ese mismo nombre, guardado además como campo propio del informe porque
# el documento institucional lo pide como un dato del servicio, no de la
# firma. La identificación del usuario (nombre, documento, edad) no se
# guarda aquí — se lee en vivo del Patient, igual que el resto del
# sistema.
#
# 'archivo_prueba' es opcional: la prueba digitalizada/escaneada que
# menciona el documento institucional, guardada como data URL en base64
# (mismo patrón que pagos_facturacion_db.py para facturas/comprobantes),
# aceptando PDF o imagen (JPEG/PNG) — ver _leer_archivo_prueba_subido en
# routes.py.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_informe_pruebas_psicologicas"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    fecha_aplicacion DATE,
                    hora_sesion VARCHAR(10),
                    evaluador VARCHAR(200),
                    motivo_consulta TEXT,
                    descripcion_prueba TEXT,
                    resultados TEXT,
                    interpretacion_resultados TEXT,
                    conclusiones_recomendaciones TEXT,
                    archivo_prueba TEXT,
                    archivo_prueba_nombre VARCHAR(255),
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


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, archivo_prueba, archivo_prueba_nombre,
            firmado_por_nombre, firmado_por_documento, firma_imagen, actualizado_por):
    """Crea o reemplaza (por consulta_id) el informe de aplicación de
    pruebas psicológicas. `datos` trae fecha_aplicacion/hora_sesion/
    motivo_consulta/descripcion_prueba/resultados/
    interpretacion_resultados/conclusiones_recomendaciones. Si
    `archivo_prueba` viene None, se conserva el archivo ya guardado (si
    lo había) — no se borra un adjunto anterior solo porque la corrección
    no incluyó uno nuevo."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    if archivo_prueba is None and existente:
        archivo_prueba = existente.get('archivo_prueba')
        archivo_prueba_nombre = existente.get('archivo_prueba_nombre')

    campos = (
        datos.get('fecha_aplicacion') or None, datos.get('hora_sesion'), datos.get('evaluador'),
        datos.get('motivo_consulta'), datos.get('descripcion_prueba'), datos.get('resultados'),
        datos.get('interpretacion_resultados'), datos.get('conclusiones_recomendaciones'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        fecha_aplicacion = %s, hora_sesion = %s, evaluador = %s,
                        motivo_consulta = %s, descripcion_prueba = %s, resultados = %s,
                        interpretacion_resultados = %s, conclusiones_recomendaciones = %s,
                        archivo_prueba = %s, archivo_prueba_nombre = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (archivo_prueba, archivo_prueba_nombre, firmado_por_nombre, firmado_por_documento,
                               firma_imagen, ahora, ahora, consulta_id))
                registro_id = existente['id']
            else:
                registro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        fecha_aplicacion, hora_sesion, evaluador,
                        motivo_consulta, descripcion_prueba, resultados,
                        interpretacion_resultados, conclusiones_recomendaciones,
                        archivo_prueba, archivo_prueba_nombre,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (registro_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (archivo_prueba, archivo_prueba_nombre, firmado_por_nombre, firmado_por_documento,
                      firma_imagen, ahora, actualizado_por, ahora))
            conn.commit()

    return obtener_por_id(registro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
