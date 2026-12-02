# =============================================================================
# CONTRATO CONDUCTUAL — PACIENTES CON RIESGO SUICIDA (Anexo 14)
# -----------------------------------------------------------------------------
# A diferencia de los cuatro consentimientos (Anexos 1, 11, 12 y 13), este
# no es un documento de consentimiento sino un plan de seguridad clínico:
# el paciente se compromete por escrito a una serie de acciones concretas
# si llega a tener deseos de autolesionarse (a quién avisar primero, dos
# contactos de respaldo con teléfono, la línea de emergencia 123, y un
# último recurso si no logra ayuda). Vive en su propia pantalla
# independiente del paciente — igual que Consentimiento informado, no
# depende de ninguna consulta — y se firma UNA SOLA VEZ (fhir_patient_id
# es UNIQUE); si hace falta corregirlo, es una excepción manual, no una
# edición libre.
#
# La única firma es la del PACIENTE (sus datos de identificación se leen
# en vivo de su Patient, igual que el consentimiento de adultos — no se
# guardan aquí). El "terapeuta a cargo" que menciona el texto del contrato
# se toma automáticamente del profesional/estudiante que tiene la sesión
# iniciada al momento de guardar (_datos_firma_profesional() en
# routes.py) y se guarda como texto plano — un registro histórico de
# quién era el terapeuta en ese momento, no una firma ni un vínculo vivo.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_contrato_conductual"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    terapeuta_a_cargo VARCHAR(200) NOT NULL,
                    persona_aviso VARCHAR(200) NOT NULL,
                    contacto1_nombre VARCHAR(200) NOT NULL,
                    contacto1_telefono VARCHAR(20) NOT NULL,
                    contacto2_nombre VARCHAR(200) NOT NULL,
                    contacto2_telefono VARCHAR(20) NOT NULL,
                    recurso_adicional VARCHAR(200) NOT NULL,
                    firma_imagen TEXT NOT NULL,
                    firmado_en TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def obtener_por_paciente(fhir_patient_id):
    """Registro del contrato conductual del paciente, o None si no
    existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, terapeuta_a_cargo, persona_aviso,
            contacto1_nombre, contacto1_telefono, contacto2_nombre, contacto2_telefono,
            recurso_adicional, firma_imagen, creado_por):
    """Crea el contrato conductual del paciente. No admite actualización
    directa: si ya existe uno para este paciente, el llamador (ver
    routes.py) no debe invocar esta función — la pantalla se muestra de
    solo lectura."""
    contrato_id = str(uuid.uuid4())
    ahora = datetime.now()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, terapeuta_a_cargo, persona_aviso,
                    contacto1_nombre, contacto1_telefono, contacto2_nombre, contacto2_telefono,
                    recurso_adicional, firma_imagen, firmado_en, creado_por, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                contrato_id, fhir_patient_id, numero_documento, terapeuta_a_cargo, persona_aviso,
                contacto1_nombre, contacto1_telefono, contacto2_nombre, contacto2_telefono,
                recurso_adicional, firma_imagen, ahora, creado_por, ahora,
            ))
            conn.commit()

    return obtener_por_paciente(fhir_patient_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
