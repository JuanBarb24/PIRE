# =============================================================================
# CONSENTIMIENTO INFORMADO PAREJAS (Anexo 13)
# -----------------------------------------------------------------------------
# Cuarta variante del consentimiento informado, junto a las de adultos
# (Anexo 1), menores de edad (Anexo 11) y adolescentes (Anexo 12). Igual
# que la de adolescentes, NO se elige automáticamente por la edad del
# paciente: es una opción aparte que el profesional diligencia
# manualmente cuando la atención es de pareja.
#
# A diferencia de todas las demás, aquí las DOS personas que firman están
# en pie de igualdad — nadie actúa como representante legal de nadie. La
# primera es el paciente TITULAR (de cuya ficha se abre este formulario):
# sus datos de identificación se leen en vivo de su Patient, igual que el
# consentimiento de adultos. La segunda es su PAREJA: una persona externa
# que puede o no ser también paciente de PIRE — a pedido explícito, sus
# datos de identificación (nombre, tipo/número de documento, lugar de
# expedición) NO se buscan entre los pacientes existentes, se diligencian
# a mano en este mismo paso, igual que el acompañante del Anexo 11. Las
# dos firmas (titular y pareja) son obligatorias para guardar.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_consentimiento_informado_parejas"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    nombre_pareja VARCHAR(200) NOT NULL,
                    tipo_documento_pareja VARCHAR(10) NOT NULL,
                    numero_documento_pareja VARCHAR(20) NOT NULL,
                    lugar_expedicion_pareja VARCHAR(150) NOT NULL,
                    firma_titular_imagen TEXT NOT NULL,
                    firma_pareja_imagen TEXT NOT NULL,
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
    """Registro del consentimiento de pareja del paciente titular, o None
    si no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(consentimiento_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (consentimiento_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, nombre_pareja, tipo_documento_pareja,
            numero_documento_pareja, lugar_expedicion_pareja,
            firma_titular_imagen, firma_pareja_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el consentimiento de pareja.
    `firma_titular_imagen` es el trazo del paciente titular; `firma_pareja_
    imagen` es el trazo de su pareja — ambos son data URL PNG en base64 y
    ambos son obligatorios."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        nombre_pareja = %s, tipo_documento_pareja = %s,
                        numero_documento_pareja = %s, lugar_expedicion_pareja = %s,
                        firma_titular_imagen = %s, firma_pareja_imagen = %s,
                        firmado_en = %s, actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    nombre_pareja, tipo_documento_pareja,
                    numero_documento_pareja, lugar_expedicion_pareja,
                    firma_titular_imagen, firma_pareja_imagen,
                    ahora, ahora, fhir_patient_id,
                ))
                consentimiento_id = existente['id']
            else:
                consentimiento_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento,
                        nombre_pareja, tipo_documento_pareja,
                        numero_documento_pareja, lugar_expedicion_pareja,
                        firma_titular_imagen, firma_pareja_imagen,
                        firmado_en, creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    consentimiento_id, fhir_patient_id, numero_documento,
                    nombre_pareja, tipo_documento_pareja,
                    numero_documento_pareja, lugar_expedicion_pareja,
                    firma_titular_imagen, firma_pareja_imagen,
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
