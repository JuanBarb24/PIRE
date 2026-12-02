# =============================================================================
# ANEXO: PLAN DE TRATAMIENTO (Anexo 16)
# -----------------------------------------------------------------------------
# Quinto del lote de 7 anexos nuevos (ver generar_manual.py, Sección 30).
# Mismo patrón que Informe de aplicación de pruebas psicológicas y
# Ampliación psicodinámica: anexo dentro de una consulta, reemplazo por
# consulta_id, una sola firma auto-capturada de quien lo diligencia, con
# revisión del supervisor si lo diligencia un estudiante
# (revisiones_estudiante_db).
#
# La sección "Impresión diagnóstica" que pide el documento institucional
# (códigos DSM-V, CIE-11 y diagnóstico OPD-2) NO se guarda aquí — se trae
# de solo lectura desde la Impresión diagnóstica ya registrada en la
# historia clínica del paciente (build_impresion_diagnostica_view en
# routes.py), para no duplicar ni desalinear el diagnóstico oficial.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_plan_tratamiento"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    motivo_consulta TEXT,
                    descriptores_problema TEXT,
                    hipotesis_adquisicion TEXT,
                    hipotesis_mantenimiento TEXT,
                    objetivo_general TEXT,
                    objetivos_especificos TEXT,
                    intervenciones_evidencia TEXT,
                    indicadores_progreso TEXT,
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
    """Crea o reemplaza (por consulta_id) el plan de tratamiento. `datos`
    trae motivo_consulta/descriptores_problema/hipotesis_adquisicion/
    hipotesis_mantenimiento/objetivo_general/objetivos_especificos/
    intervenciones_evidencia/indicadores_progreso."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('motivo_consulta'), datos.get('descriptores_problema'),
        datos.get('hipotesis_adquisicion'), datos.get('hipotesis_mantenimiento'),
        datos.get('objetivo_general'), datos.get('objetivos_especificos'),
        datos.get('intervenciones_evidencia'), datos.get('indicadores_progreso'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        motivo_consulta = %s, descriptores_problema = %s,
                        hipotesis_adquisicion = %s, hipotesis_mantenimiento = %s,
                        objetivo_general = %s, objetivos_especificos = %s,
                        intervenciones_evidencia = %s, indicadores_progreso = %s,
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
                        motivo_consulta, descriptores_problema,
                        hipotesis_adquisicion, hipotesis_mantenimiento,
                        objetivo_general, objetivos_especificos,
                        intervenciones_evidencia, indicadores_progreso,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
