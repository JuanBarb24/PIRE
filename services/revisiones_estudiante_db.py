# =============================================================================
# REVISIÓN DEL SUPERVISOR SOBRE EL TRABAJO DE ESTUDIANTES EN PRÁCTICA
# -----------------------------------------------------------------------------
# Cuando un estudiante (rol estudiante_pregrado / estudiante_posgrado)
# diligencia una de las secciones de historia clínica marcadas "valida el
# supervisor" en Catalogo_Servicios_Roles_Psicologia_PIRE.xlsx, o
# cualquier anexo de consulta que su rol le permita diligenciar, lo que
# guarda queda como información real en el sistema (FHIR / la tabla del
# anexo que corresponda — no se toca esa lógica), pero además se registra
# aquí como "pendiente": no cuenta como validado hasta que un
# docente_supervisor (o super_admin) lo revisa, lo corrige si hace falta,
# y lo firma. Mientras está pendiente, sigue siendo visible para
# cualquiera que abra esa sección — solo se le agrega una advertencia
# (ver _banner_pendiente_revision.html) de que no está verificado.
#
# Una fila por sección/anexo (UNIQUE fhir_patient_id+tipo+referencia_id):
# igual que el resto del sistema, un reenvío reemplaza al anterior, no lo
# acumula. `referencia_id` es el consulta_id para los anexos (viven dentro
# de una consulta) y NULL para las secciones de historia clínica, que son
# por paciente.
#
# Misma convención que consultas_db.py / pacientes_locales_db.py: módulo
# de funciones (no clase), get_db_connection() de auth/db.py,
# RealDictCursor, ensure_table_exists() se llama una vez desde
# psicologia/routes.py al importar el módulo.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "revisiones_estudiante"

# 'tipo' usa el mismo nombre de sección que ya se usa en AppLogger
# (antecedentes, acude_servicio, anamnesis, examen_mental,
# indicadores_clinicos, analisis_observaciones, impresion_diagnostica,
# evaluacion_plan) o el 'key' de ANEXOS_DISPONIBLES para los anexos
# (ver services/anexos_registro.py) — no se define una lista cerrada aquí
# a propósito, para no duplicar ese catálogo.


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    tipo VARCHAR(60) NOT NULL,
                    referencia_id UUID,
                    estado VARCHAR(20) NOT NULL DEFAULT 'pendiente',
                    creado_por_user_id VARCHAR(64),
                    creado_por_nombre VARCHAR(150),
                    creado_en TIMESTAMP NOT NULL,
                    revisado_por_user_id VARCHAR(64),
                    revisado_por_nombre VARCHAR(150),
                    revisado_por_documento VARCHAR(20),
                    revisado_en TIMESTAMP,
                    comentario_supervisor TEXT,
                    firma_supervisor TEXT,
                    UNIQUE (fhir_patient_id, tipo, referencia_id)
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_estado
                ON {TABLE_NAME}(estado)
            """)
            conn.commit()


def marcar_pendiente(fhir_patient_id, tipo, creado_por_user_id, creado_por_nombre, referencia_id=None):
    """Registra (o reemplaza, si el estudiante vuelve a guardar) que esta
    sección/anexo quedó pendiente de revisión. Se llama justo después del
    guardado real, sin alterarlo."""
    ahora = datetime.now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, tipo, referencia_id, estado,
                    creado_por_user_id, creado_por_nombre, creado_en
                ) VALUES (%s, %s, %s, %s, 'pendiente', %s, %s, %s)
                ON CONFLICT (fhir_patient_id, tipo, referencia_id) DO UPDATE SET
                    estado = 'pendiente',
                    creado_por_user_id = EXCLUDED.creado_por_user_id,
                    creado_por_nombre = EXCLUDED.creado_por_nombre,
                    creado_en = EXCLUDED.creado_en,
                    revisado_por_user_id = NULL, revisado_por_nombre = NULL,
                    revisado_por_documento = NULL, revisado_en = NULL,
                    comentario_supervisor = NULL, firma_supervisor = NULL
            """, (str(uuid.uuid4()), fhir_patient_id, tipo, referencia_id, creado_por_user_id, creado_por_nombre, ahora))
            conn.commit()


def obtener_estado(fhir_patient_id, tipo, referencia_id=None):
    """La fila de revisión vigente para esta sección/anexo, o None si
    nunca la diligenció un estudiante (es decir, es información oficial
    de siempre, sin necesidad de pasar por aquí)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE fhir_patient_id = %s AND tipo = %s
                AND referencia_id IS NOT DISTINCT FROM %s
            """, (fhir_patient_id, tipo, referencia_id))
            return cur.fetchone()


def listar_pendientes(supervisor_id=None):
    """Bandeja del supervisor, de lo más antiguo a lo más reciente.

    A pedido de UNICOC, cada docente_supervisor solo maneja los estudiantes
    de su grupo/clase: si se pasa `supervisor_id`, solo devuelve lo
    pendiente de estudiantes cuyo `users.supervisor_id` coincide. Sin
    `supervisor_id` devuelve todo (ya casi no se usa — super_admin y
    admin_psicologia dejaron de tener acceso a esta bandeja)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if supervisor_id is None:
                cur.execute(f"""
                    SELECT * FROM {TABLE_NAME}
                    WHERE estado = 'pendiente'
                    ORDER BY creado_en ASC
                """)
            else:
                cur.execute(f"""
                    SELECT r.* FROM {TABLE_NAME} r
                    JOIN users u ON u.id_user::text = r.creado_por_user_id
                    WHERE r.estado = 'pendiente' AND u.supervisor_id = %s
                    ORDER BY r.creado_en ASC
                """, (supervisor_id,))
            return cur.fetchall()


def resumen_por_estudiante(supervisor_id):
    """Un renglón por cada estudiante del grupo de `supervisor_id` que YA
    ha diligenciado algo, con totales y la fecha de lo más reciente. Para
    la pantalla "Mis estudiantes" del supervisor. Devuelve un dict
    indexado por creado_por_user_id (str)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT r.creado_por_user_id,
                       COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE r.estado = 'pendiente') AS pendientes,
                       MAX(r.creado_en) AS ultimo_creado_en
                FROM {TABLE_NAME} r
                JOIN users u ON u.id_user::text = r.creado_por_user_id
                WHERE u.supervisor_id = %s
                GROUP BY r.creado_por_user_id
            """, (str(supervisor_id),))
            return {str(row['creado_por_user_id']): row for row in cur.fetchall()}


def resumen_por_estudiante_todos():
    """Igual que resumen_por_estudiante pero sin filtrar por supervisor —
    un renglón por cada estudiante con actividad, para la vista global de
    coordinación (admin_psicologia). Indexado por creado_por_user_id."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT r.creado_por_user_id,
                       COUNT(*) AS total,
                       COUNT(*) FILTER (WHERE r.estado = 'pendiente') AS pendientes,
                       MAX(r.creado_en) AS ultimo_creado_en
                FROM {TABLE_NAME} r
                GROUP BY r.creado_por_user_id
            """)
            return {str(row['creado_por_user_id']): row for row in cur.fetchall()}


def listar_revisadas(limit=200):
    """Últimas revisiones aprobadas (correcciones/aprobaciones de docentes)
    — para la pantalla de Coordinación de admin_psicologia."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE estado = 'aprobado' AND revisado_en IS NOT NULL
                ORDER BY revisado_en DESC
                LIMIT %s
            """, (limit,))
            return cur.fetchall()


def creado_por_estudiante_de_supervisor(revision_fila, supervisor_id):
    """True si el estudiante que dejó pendiente esta fila de revisión
    tiene a `supervisor_id` como su docente_supervisor asignado
    (users.supervisor_id). No filtra por is_active a propósito: si el
    estudiante quedó inactivo, su supervisor todavía debe poder cerrar lo
    que dejó pendiente."""
    creado_por = (revision_fila or {}).get('creado_por_user_id')
    if not creado_por or not supervisor_id:
        return False
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM users WHERE id_user::text = %s AND supervisor_id = %s",
                (str(creado_por), str(supervisor_id)),
            )
            return cur.fetchone() is not None


def obtener_por_id(revision_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (revision_id,))
            return cur.fetchone()


def aprobar(revision_id, revisado_por_user_id, revisado_por_nombre, revisado_por_documento, comentario_supervisor, firma_supervisor):
    ahora = datetime.now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET
                    estado = 'aprobado',
                    revisado_por_user_id = %s, revisado_por_nombre = %s,
                    revisado_por_documento = %s, revisado_en = %s,
                    comentario_supervisor = %s, firma_supervisor = %s
                WHERE id = %s
            """, (revisado_por_user_id, revisado_por_nombre, revisado_por_documento, ahora,
                  comentario_supervisor or None, firma_supervisor or None, revision_id))
            conn.commit()


def mis_envios(creado_por_user_id):
    """Todo lo que ha enviado un estudiante puntual, más reciente primero
    — para que vea el estado y la retroalimentación del supervisor."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE creado_por_user_id = %s
                ORDER BY creado_en DESC
            """, (creado_por_user_id,))
            return cur.fetchall()


def eliminar_revisiones_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient) para
    no dejar revisiones huérfanas."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
