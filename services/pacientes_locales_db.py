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
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS lugar_expedicion_documento VARCHAR(150)")
            # Propios del formato de Historia Clínica Niños (pacientes menores
            # de edad) — no existen en el formulario de adultos, así que
            # quedan NULL para todo paciente identificado como adulto.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS nombre_madre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS ocupacion_madre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS nombre_padre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS ocupacion_padre VARCHAR(200)")
            # Apellidos y edad de madre/padre — agregados a pedido de
            # Psicología (antes solo había nombre y ocupación).
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS apellidos_madre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS edad_madre SMALLINT")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS apellidos_padre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS edad_padre SMALLINT")
            # Medicina prepagada, además de la EPS — agregado a pedido de
            # Psicología en Afiliación en salud.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS prepagada BOOLEAN DEFAULT FALSE")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS prepagada_cual VARCHAR(200)")
            # Primer recorrido de las 8 secciones de historia clínica (ver
            # psicologia/routes.py: _primer_recorrido_hc_activo). DEFAULT
            # FALSE a propósito: un paciente que YA existía antes de este
            # cambio debe seguir con el candado de autorización de edición
            # de siempre (no se activa retroactivamente el modo sin
            # candado); guardar_datos_locales() lo pone en TRUE
            # explícitamente solo para pacientes nuevos, creados a partir
            # de aquí.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS primer_recorrido_hc_activo BOOLEAN DEFAULT FALSE")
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
            edad_madre = datos.get('edad_madre')
            edad_padre = datos.get('edad_padre')
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, telefono_prefijo,
                    telefono_numero, correo_electronico,
                    escolaridad, estado_civil, ocupacion, empresa_institucion, eps,
                    tipo_afiliado, regimen, lugar_expedicion_documento,
                    nombre_madre, apellidos_madre, edad_madre, ocupacion_madre,
                    nombre_padre, apellidos_padre, edad_padre, ocupacion_padre,
                    prepagada, prepagada_cual, primer_recorrido_hc_activo,
                    created_at, created_by
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                str(uuid.uuid4()), fhir_patient_id, numero_documento,
                datos.get('telefono_prefijo'), datos.get('telefono_numero'),
                datos.get('correo_electronico'),
                datos.get('escolaridad'), datos.get('estado_civil'), datos.get('ocupacion'),
                datos.get('empresa_institucion'), datos.get('eps'),
                datos.get('tipo_afiliado'), datos.get('regimen'),
                datos.get('lugar_expedicion_documento'),
                datos.get('nombre_madre'), datos.get('apellidos_madre'),
                int(edad_madre) if edad_madre else None, datos.get('ocupacion_madre'),
                datos.get('nombre_padre'), datos.get('apellidos_padre'),
                int(edad_padre) if edad_padre else None, datos.get('ocupacion_padre'),
                bool(datos.get('prepagada')), datos.get('prepagada_cual'), True,
                datetime.now(), creado_por
            ))
            conn.commit()


def marcar_primer_recorrido_terminado(fhir_patient_id):
    """Cierra el primer recorrido de las 8 secciones de historia clínica
    para este paciente — a partir de aquí, editar una sección que ya
    tenga datos vuelve a exigir que el paciente autorice la edición con
    su firma (ver psicologia/routes.py: _verificar_autorizacion_edicion).
    Se llama cuando el profesional llega al final (Evaluación y Plan
    guardado por primera vez) o usa "Terminar después" desde cualquiera
    de las 8 secciones."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE {TABLE_NAME} SET primer_recorrido_hc_activo = FALSE WHERE fhir_patient_id = %s",
                (fhir_patient_id,),
            )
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
