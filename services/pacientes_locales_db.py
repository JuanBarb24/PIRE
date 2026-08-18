# =============================================================================
# DATOS LOCALES DE PACIENTES (no forman parte del recurso FHIR compartido)
# -----------------------------------------------------------------------------
# Campos que el perfil PatientRDA excluye deliberadamente de Patient
# (teléfono, correos) o que simplemente no contempla (escolaridad, ocupación,
# empresa, EPS, tipo de afiliado). Viven en esta tabla propia de PIRE,
# ligados al paciente por su número de documento y por el id del recurso
# Patient en el servidor FHIR.
#
# Tabla compartida por todo PIRE (antes vivía solo en el módulo de
# Psicología como "psicologia_pacientes_datos_locales").
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "pacientes_datos_locales"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    telefono_prefijo VARCHAR(6),
                    telefono_numero VARCHAR(20),
                    correo_electronico VARCHAR(150),
                    correo_institucional VARCHAR(150),
                    escolaridad VARCHAR(100),
                    estado_civil VARCHAR(30),
                    ocupacion VARCHAR(200),
                    empresa_institucion VARCHAR(200),
                    eps VARCHAR(20),
                    tipo_afiliado VARCHAR(20),
                    regimen VARCHAR(30),
                    created_at TIMESTAMP NOT NULL,
                    created_by VARCHAR(150)
                )
            """)
            # Columnas agregadas después de la creación inicial de la tabla —
            # ADD COLUMN IF NOT EXISTS es idempotente, seguro de correr en
            # cada arranque de la app tanto en instalaciones nuevas como
            # existentes.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS estado_civil VARCHAR(30)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS regimen VARCHAR(30)")
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_pacientes_datos_locales_documento
                ON {TABLE_NAME}(numero_documento)
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_pacientes_datos_locales_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def guardar_datos_locales(fhir_patient_id, numero_documento, datos, creado_por):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, telefono_prefijo,
                    telefono_numero, correo_electronico,
                    escolaridad, estado_civil, ocupacion, empresa_institucion, eps,
                    tipo_afiliado, regimen, created_at, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                str(uuid.uuid4()), fhir_patient_id, numero_documento,
                datos.get('telefono_prefijo'), datos.get('telefono_numero'),
                datos.get('correo_electronico'),
                datos.get('escolaridad'), datos.get('estado_civil'), datos.get('ocupacion'),
                datos.get('empresa_institucion'), datos.get('eps'),
                datos.get('tipo_afiliado'), datos.get('regimen'), datetime.now(), creado_por
            ))
            conn.commit()


def obtener_datos_locales(fhir_patient_id):
    """Devuelve los datos locales de un paciente (o None si no existen —
    por ejemplo, un paciente creado con el formulario viejo)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE fhir_patient_id = %s
                ORDER BY created_at DESC
                LIMIT 1
            """, (fhir_patient_id,))
            return cur.fetchone()


def eliminar_datos_locales(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient) para
    no dejar filas huérfanas cuando el Patient de FHIR ya no existe."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
