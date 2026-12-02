# =============================================================================
# RETIRO VOLUNTARIO MENORES DE EDAD
# -----------------------------------------------------------------------------
# Equivalente de retiro_voluntario_db.py (Anexo 2, adultos) pero para
# pacientes menores — no existe un anexo institucional numerado para este
# caso (a diferencia de Consentimiento informado, que sí tiene el Anexo 11);
# se adaptó el texto del Anexo 2 siguiendo el mismo criterio que el Anexo 11
# aplicó sobre el Anexo 1: quien decide y firma no es el paciente, sino el
# adulto que lo acompaña en calidad de representante legal.
#
# Mismo patrón que consentimiento_informado_menor_db.py: los datos de
# identificación de quien firma (nombre, tipo/número de documento, lugar de
# expedición) se diligencian a mano porque no existen en ningún recurso
# FHIR; los datos del menor NUNCA se guardan aquí, se leen en vivo de su
# Patient. Vive en la misma pantalla independiente que los demás
# consentimientos (ver psicologia/routes.py: consentimiento_paciente), se
# firma UNA SOLA VEZ por paciente (fhir_patient_id UNIQUE). Firmar este
# retiro YA NO elimina el Consentimiento informado anterior del paciente
# (corregido 2026-10-15 a pedido de Psicología: debe conservarse para
# mantener el seguimiento del caso — ver
# psicologia/routes.py: retiro_voluntario_menor_guardar). La dirección
# contraria sí sigue así: firmar un Consentimiento informado nuevo
# elimina un Retiro voluntario anterior.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_retiro_voluntario_menor"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    motivo TEXT,
                    nombre_acompanante VARCHAR(200) NOT NULL,
                    tipo_documento_acompanante VARCHAR(10) NOT NULL,
                    numero_documento_acompanante VARCHAR(20) NOT NULL,
                    lugar_expedicion_acompanante VARCHAR(150) NOT NULL,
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


def obtener_por_paciente(fhir_patient_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(retiro_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (retiro_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, motivo, nombre_acompanante, tipo_documento_acompanante,
            numero_documento_acompanante, lugar_expedicion_acompanante, firma_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el retiro voluntario del
    menor. `motivo` lo diligencia el profesional, según lo que reporta el
    acompañante — no se autocompleta. `firma_imagen` es el trazo dibujado
    con el mouse por el ACOMPAÑANTE, no por el menor."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        motivo = %s, nombre_acompanante = %s, tipo_documento_acompanante = %s,
                        numero_documento_acompanante = %s, lugar_expedicion_acompanante = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    motivo, nombre_acompanante, tipo_documento_acompanante,
                    numero_documento_acompanante, lugar_expedicion_acompanante,
                    firma_imagen, ahora, ahora, fhir_patient_id,
                ))
                retiro_id = existente['id']
            else:
                retiro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento, motivo,
                        nombre_acompanante, tipo_documento_acompanante,
                        numero_documento_acompanante, lugar_expedicion_acompanante,
                        firma_imagen, firmado_en, creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    retiro_id, fhir_patient_id, numero_documento, motivo,
                    nombre_acompanante, tipo_documento_acompanante,
                    numero_documento_acompanante, lugar_expedicion_acompanante,
                    firma_imagen, ahora, creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(retiro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient), y
    también al firmar un Consentimiento informado nuevo (adultos o
    menores) — mutuamente excluyentes."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
