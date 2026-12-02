# =============================================================================
# ANEXO: PAGOS Y FACTURACIÓN
# -----------------------------------------------------------------------------
# Anexo de Consulta / Atención médica que permite adjuntar, por consulta,
# el PDF de la factura y/o el PDF del comprobante de pago de esa sesión
# (ver ANEXOS_DISPONIBLES en services/anexos_registro.py, 'opcional': True
# — no pertenece al formato oficial de la historia clínica).
#
# A diferencia de todos los demás anexos, este NO se "firma" ni se
# bloquea después de guardado una vez: factura y pago pueden llegar en
# momentos distintos (la factura primero, el comprobante de pago días
# después), así que cada uno se puede subir o reemplazar por separado en
# cualquier momento, sin afectar al otro. Los PDF se guardan como texto
# en base64 (mismo criterio que las firmas dibujadas con el mouse en el
# resto de la aplicación — services/pdf_anexos_utils.py — para no
# introducir un segundo mecanismo de almacenamiento binario).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_pagos_facturacion"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    factura_pdf TEXT,
                    factura_nombre_archivo VARCHAR(255),
                    factura_subido_en TIMESTAMP,
                    factura_subido_por VARCHAR(150),
                    pago_pdf TEXT,
                    pago_nombre_archivo VARCHAR(255),
                    pago_subido_en TIMESTAMP,
                    pago_subido_por VARCHAR(150),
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


def guardar_factura(consulta_id, fhir_patient_id, numero_documento, factura_pdf, factura_nombre_archivo, subido_por):
    """Sube o reemplaza SOLO la factura — no afecta el comprobante de
    pago que ya estuviera guardado, si existe."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        factura_pdf = %s, factura_nombre_archivo = %s,
                        factura_subido_en = %s, factura_subido_por = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, (factura_pdf, factura_nombre_archivo, ahora, subido_por, ahora, consulta_id))
            else:
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        factura_pdf, factura_nombre_archivo, factura_subido_en, factura_subido_por,
                        created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    str(uuid.uuid4()), consulta_id, fhir_patient_id, numero_documento,
                    factura_pdf, factura_nombre_archivo, ahora, subido_por, ahora,
                ))
            conn.commit()

    return obtener_por_consulta(consulta_id)


def guardar_pago(consulta_id, fhir_patient_id, numero_documento, pago_pdf, pago_nombre_archivo, subido_por):
    """Sube o reemplaza SOLO el comprobante de pago — no afecta la
    factura que ya estuviera guardada, si existe."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        pago_pdf = %s, pago_nombre_archivo = %s,
                        pago_subido_en = %s, pago_subido_por = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, (pago_pdf, pago_nombre_archivo, ahora, subido_por, ahora, consulta_id))
            else:
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        pago_pdf, pago_nombre_archivo, pago_subido_en, pago_subido_por,
                        created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    str(uuid.uuid4()), consulta_id, fhir_patient_id, numero_documento,
                    pago_pdf, pago_nombre_archivo, ahora, subido_por, ahora,
                ))
            conn.commit()

    return obtener_por_consulta(consulta_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
