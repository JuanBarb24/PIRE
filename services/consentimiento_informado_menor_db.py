# =============================================================================
# CONSENTIMIENTO INFORMADO MENORES DE EDAD (Anexo 11)
# -----------------------------------------------------------------------------
# Equivalente de consentimiento_informado_db.py (Anexo 1, adultos) pero para
# pacientes menores: el consentimiento no lo firma el menor, sino el adulto
# que lo acompaña en calidad de representante legal — así que, a diferencia
# de todos los demás anexos "firmados por el paciente", aquí se capturan
# los datos de identificación de OTRA persona (nombre, tipo/número de
# documento, lugar de expedición), que el usuario del sistema (el
# profesional) diligencia a mano porque no existe ningún recurso FHIR para
# ese acompañante. Los datos del menor (nombre, tipo/número de documento)
# NO se guardan aquí — se leen en vivo del Patient del menor cada vez que
# se muestra o se descarga el PDF (ver routes.py y
# consentimiento_informado_menor_pdf.py), igual que en el resto del
# sistema.
#
# Vive en la misma pantalla independiente que Consentimiento informado
# adultos y Retiro voluntario (ver psicologia/routes.py:
# consentimiento_paciente) — cuál de los dos formularios de consentimiento
# se muestra depende de la edad ACTUAL del paciente (recalculada, no fija),
# mismo criterio que el resto del módulo de menores. Se firma UNA SOLA VEZ
# por paciente (fhir_patient_id es UNIQUE) y es mutuamente excluyente con
# Retiro voluntario, igual que el consentimiento de adultos.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_consentimiento_informado_menor"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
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
    """Registro del consentimiento del menor, o None si no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def obtener_por_id(consentimiento_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (consentimiento_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, nombre_acompanante, tipo_documento_acompanante,
            numero_documento_acompanante, lugar_expedicion_acompanante, firma_imagen, creado_por):
    """Crea o reemplaza (por fhir_patient_id) el consentimiento del menor.
    `firma_imagen` es el trazo dibujado con el mouse por el ACOMPAÑANTE
    (data URL PNG en base64), no por el menor."""
    ahora = datetime.now()
    existente = obtener_por_paciente(fhir_patient_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        nombre_acompanante = %s, tipo_documento_acompanante = %s,
                        numero_documento_acompanante = %s, lugar_expedicion_acompanante = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE fhir_patient_id = %s
                """, (
                    nombre_acompanante, tipo_documento_acompanante,
                    numero_documento_acompanante, lugar_expedicion_acompanante,
                    firma_imagen, ahora, ahora, fhir_patient_id,
                ))
                consentimiento_id = existente['id']
            else:
                consentimiento_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, fhir_patient_id, numero_documento,
                        nombre_acompanante, tipo_documento_acompanante,
                        numero_documento_acompanante, lugar_expedicion_acompanante,
                        firma_imagen, firmado_en, creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    consentimiento_id, fhir_patient_id, numero_documento,
                    nombre_acompanante, tipo_documento_acompanante,
                    numero_documento_acompanante, lugar_expedicion_acompanante,
                    firma_imagen, ahora, creado_por, ahora,
                ))
            conn.commit()

    return obtener_por_id(consentimiento_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient), y
    también al firmar un Retiro voluntario nuevo (mutuamente excluyentes,
    igual que Consentimiento informado adultos)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
