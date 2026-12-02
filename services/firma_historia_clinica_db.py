# =============================================================================
# FIRMA DE CIERRE DE LA HISTORIA CLÍNICA
# -----------------------------------------------------------------------------
# El documento institucional (idéntico en el formato de adultos y en el
# Formato Historia Clínica Niños) termina, después de la última sección
# (Evaluación y plan), con un pie de firma: "Estudiante en formación que
# realiza la atención (Nombre y firma)" y "Profesional responsable de la
# atención (Nombre, firma, tarjeta profesional y sello)". Como esa pantalla
# no tiene ningún campo que dependa de si el paciente es menor o adulto, es
# la única sección de todo el flujo de historia clínica que NO se duplicó
# en un módulo paralelo — una sola ruta y una sola plantilla sirven a
# ambos formatos (ver psicologia.firma_historia_clinica_paciente).
#
# Mismo patrón que consentimiento_informado_db.py: vive en su propia tabla
# local (no es un recurso FHIR — es un artefacto de firma, no un dato
# clínico), UNA SOLA VEZ por paciente (fhir_patient_id es UNIQUE), y una
# vez firmada queda bloqueada — no se puede volver a diligenciar, igual
# que Consentimiento informado y Certificado de proceso terapéutico.
#
# El estudiante en formación es opcional (no toda atención involucra un
# estudiante); el profesional responsable es obligatorio — salvo en el
# caso nuevo de que quien firma sea un estudiante en práctica formativa
# (rol estudiante_pregrado/posgrado): ahí el bloque de estudiante lo
# diligencia y firma él mismo, y el bloque de profesional responsable
# queda en blanco hasta que un docente_supervisor lo revise y lo
# complete con su propia firma (ver psicologia.firma_historia_clinica_paciente
# y completar_firma_profesional() más abajo) — mismo patrón de "guardado
# real + pendiente de revisión" que el resto del sistema (ver
# services/revisiones_estudiante_db.py), aplicado aquí porque esta
# sección, a diferencia de las otras 8, sí tiene un candado de "una sola
# vez" que había que abrir a propósito para permitir esa segunda edición
# (completar el profesional) sin reabrir el bloque del estudiante.
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "firma_historia_clinica"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL UNIQUE,
                    numero_documento VARCHAR(20) NOT NULL,
                    nombre_estudiante VARCHAR(200),
                    firma_estudiante_imagen TEXT,
                    nombre_profesional VARCHAR(200) NOT NULL,
                    documento_profesional VARCHAR(20),
                    tarjeta_profesional VARCHAR(50),
                    firma_profesional_imagen TEXT NOT NULL,
                    firmado_en TIMESTAMP NOT NULL,
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            # Se relaja el NOT NULL original de estos dos campos: cuando
            # firma un estudiante, la fila se crea con el bloque de
            # profesional todavía vacío, a la espera de que un
            # docente_supervisor lo complete (ver completar_firma_profesional).
            # Ejecutar esto en una tabla que ya lo tiene relajado no da error.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ALTER COLUMN nombre_profesional DROP NOT NULL")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ALTER COLUMN firma_profesional_imagen DROP NOT NULL")
            conn.commit()


def obtener_por_paciente(fhir_patient_id):
    """Registro de la firma de cierre del paciente, o None si aún no se
    ha diligenciado."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            return cur.fetchone()


def guardar(fhir_patient_id, numero_documento, nombre_estudiante, firma_estudiante_imagen,
            nombre_profesional, documento_profesional, tarjeta_profesional,
            firma_profesional_imagen, creado_por):
    """Crea la firma de cierre del paciente. No admite actualización directa
    de este modo: si ya existe una para este paciente, el llamador (ver
    routes.py) no debe invocar esta función — la pantalla se muestra de
    solo lectura, o si está pendiente de revisión, se usa
    completar_firma_profesional() en su lugar.

    nombre_profesional y firma_profesional_imagen pueden venir vacíos
    cuando quien firma es un estudiante en práctica formativa — el
    llamador se encarga de marcar la fila como pendiente justo después
    (ver _marcar_pendiente_si_estudiante en routes.py)."""
    firma_id = str(uuid.uuid4())
    ahora = datetime.now()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento,
                    nombre_estudiante, firma_estudiante_imagen,
                    nombre_profesional, documento_profesional, tarjeta_profesional, firma_profesional_imagen,
                    firmado_en, creado_por, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                firma_id, fhir_patient_id, numero_documento,
                nombre_estudiante or None, firma_estudiante_imagen or None,
                nombre_profesional or None, documento_profesional or None, tarjeta_profesional or None, firma_profesional_imagen or None,
                ahora, creado_por, ahora,
            ))
            conn.commit()

    return obtener_por_paciente(fhir_patient_id)


def completar_firma_profesional(fhir_patient_id, nombre_profesional, documento_profesional,
                                 tarjeta_profesional, firma_profesional_imagen):
    """Completa el bloque de "Profesional responsable de la atención" de
    una firma de cierre que un estudiante dejó pendiente — la llama el
    docente_supervisor (o super_admin) que revisa y aprueba, justo antes
    de revisiones_estudiante_db.aprobar(). El bloque de estudiante no se
    toca aquí. firmado_en se actualiza a este momento: es cuando la
    historia clínica queda oficialmente cerrada, no cuando el estudiante
    diligenció su parte."""
    ahora = datetime.now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET
                    nombre_profesional = %s, documento_profesional = %s,
                    tarjeta_profesional = %s, firma_profesional_imagen = %s,
                    firmado_en = %s
                WHERE fhir_patient_id = %s
            """, (nombre_profesional, documento_profesional or None, tarjeta_profesional or None,
                  firma_profesional_imagen, ahora, fhir_patient_id))
            conn.commit()

    return obtener_por_paciente(fhir_patient_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
