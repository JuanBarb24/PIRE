# =============================================================================
# CONSENTIMIENTO INFORMADO ADOLESCENTES (Anexo 12)
# -----------------------------------------------------------------------------
# Tercera variante del consentimiento informado, independiente de las otras
# dos (Anexo 1 adultos y Anexo 11 menores de edad) — a diferencia de esas,
# NO se elige automáticamente según la edad del paciente: el profesional
# decide manualmente cuándo usarla, sea cual sea la edad calculada del
# paciente (ver psicologia.consentimiento_paciente en routes.py).
#
# El documento institucional lo firman DOS personas, no una: el
# representante legal (cuyos datos de identificación no existen en ningún
# recurso FHIR y se diligencian a mano, igual que el acompañante del Anexo
# 11) Y el propio adolescente (cuyos datos SÍ existen — es el propio
# Patient — y se leen en vivo, nunca se guardan aquí; solo su firma). Las
# dos firmas son obligatorias para guardar — el texto del documento las
# presenta como una sola aceptación conjunta ("manifestamos otorgar
# nuestra aceptación..."), así que no tiene sentido guardar con solo una.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_consentimiento_informado_adolescente"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    nombre_representante VARCHAR(200) NOT NULL,
                    tipo_documento_representante VARCHAR(10) NOT NULL,
                    numero_documento_representante VARCHAR(20) NOT NULL,
                    lugar_expedicion_representante VARCHAR(150) NOT NULL,
                    firma_representante_imagen TEXT NOT NULL,
                    firma_adolescente_imagen TEXT NOT NULL,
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


def obtener_por_paciente(fhir_patient_id):
    """Registro del consentimiento del adolescente, o None si no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(consentimiento_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (consentimiento_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, nombre_representante, tipo_documento_representante,
            numero_documento_representante, lugar_expedicion_representante,
            firma_representante_imagen, firma_adolescente_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el consentimiento del
    adolescente. `firma_representante_imagen` es el trazo del representante
    legal; `firma_adolescente_imagen` es el trazo del propio adolescente —
    ambos son data URL PNG en base64 y ambos son obligatorios."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        nombre_representante = %s, tipo_documento_representante = %s,
                        numero_documento_representante = %s, lugar_expedicion_representante = %s,
                        firma_representante_imagen = %s, firma_adolescente_imagen = %s,
                        firmado_en = %s, actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    nombre_representante, tipo_documento_representante,
                    numero_documento_representante, lugar_expedicion_representante,
                    firma_representante_imagen, firma_adolescente_imagen,
                    ahora, ahora, fhir_patient_id,
                ))
                consentimiento_id = existente['id']
            else:
                consentimiento_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento,
                        nombre_representante, tipo_documento_representante,
                        numero_documento_representante, lugar_expedicion_representante,
                        firma_representante_imagen, firma_adolescente_imagen,
                        firmado_en, creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    consentimiento_id, fhir_patient_id, numero_documento,
                    nombre_representante, tipo_documento_representante,
                    numero_documento_representante, lugar_expedicion_representante,
                    firma_representante_imagen, firma_adolescente_imagen,
                    ahora, creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(consentimiento_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
