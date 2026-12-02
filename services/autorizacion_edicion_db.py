# =============================================================================
# AUTORIZACIÓN DE EDICIÓN DE LA HISTORIA CLÍNICA DEL PACIENTE
# -----------------------------------------------------------------------------
# Después de guardar por primera vez cualquiera de las 8 secciones de
# historia clínica de un paciente (Antecedentes, Acude al servicio,
# Anamnesis, Examen mental, Indicadores clínicos, Análisis y observaciones,
# Impresión diagnóstica, Evaluación y plan), esas 8 secciones quedan
# bloqueadas: ya no se pueden volver a guardar sin que el PACIENTE autorice
# la edición dibujando su propia firma (a pedido explícito de UNICOC — ver
# generar_manual.py, "Candado de edición de la historia clínica").
#
# Una sola autorización desbloquea las 8 secciones juntas (no hay una
# autorización por sección) y solo alcanza para UN guardado: en cuanto
# cualquiera de las 8 secciones se guarda con éxito, la autorización se
# marca "usada" y las 8 quedan bloqueadas otra vez de inmediato. Si nadie
# la usa, también deja de servir por sí sola a los 5 minutos de creada
# (columna expira_en) — lo que ocurra primero.
#
# La firma la pone el paciente igual que en Consentimiento informado /
# Retiro voluntario: sin verificación de correo ni OTP aparte, dibujada en
# el mismo paso en que se autoriza (ver psicologia.autorizar_edicion_paciente
# y consentimiento_informado_guardar, que sigue el mismo criterio).
#
# A diferencia de Consentimiento informado / Certificado de proceso /
# Firma de cierre (una sola fila por paciente, para siempre), aquí SÍ puede
# haber muchas filas por paciente a lo largo del tiempo — una por cada vez
# que se autorizó una edición — así que no hay UNIQUE en fhir_patient_id;
# se filtra por "la más reciente todavía vigente" en obtener_activa().
# =============================================================================

import uuid
from datetime import datetime, timedelta

from auth.db import get_db_connection

TABLE_NAME = "autorizacion_edicion"

MINUTOS_VIGENCIA = 5


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    firma_paciente_imagen TEXT NOT NULL,
                    autorizado_por VARCHAR(150),
                    creado_en TIMESTAMP NOT NULL,
                    expira_en TIMESTAMP NOT NULL,
                    usado BOOLEAN NOT NULL DEFAULT FALSE,
                    usado_en TIMESTAMP,
                    usado_en_seccion VARCHAR(50)
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            conn.commit()


def crear(fhir_patient_id, numero_documento, firma_imagen, autorizado_por):
    """Registra una nueva autorización del paciente — vigente por
    MINUTOS_VIGENCIA minutos o hasta el primer guardado, lo que ocurra
    primero. Antes de crearla, invalida cualquier autorización anterior de
    este paciente que siguiera sin usarse: solo puede haber UNA
    autorización vigente a la vez (si no se hiciera esto, autorizar dos
    veces seguidas sin usar la primera dejaría dos guardados disponibles
    en vez de uno solo, rompiendo la garantía de "un solo guardado")."""
    autorizacion_id = str(uuid.uuid4())
    ahora = datetime.now()
    expira_en = ahora + timedelta(minutes=MINUTOS_VIGENCIA)

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET usado = TRUE, usado_en = %s, usado_en_seccion = 'reemplazada_por_nueva_autorizacion'
                WHERE fhir_patient_id = %s AND usado = FALSE AND expira_en > %s
            """, (ahora, fhir_patient_id, ahora))
            cur.execute(f"""
                INSERT INTO {TABLE_NAME} (
                    id, fhir_patient_id, numero_documento, firma_paciente_imagen,
                    autorizado_por, creado_en, expira_en, usado
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE)
            """, (
                autorizacion_id, fhir_patient_id, numero_documento, firma_imagen,
                autorizado_por, ahora, expira_en,
            ))
            conn.commit()

    return obtener_activa(fhir_patient_id)


def obtener_activa(fhir_patient_id):
    """La autorización vigente del paciente en este momento (sin usar y sin
    expirar), o None si no hay ninguna — esto es lo que decide si las 8
    secciones se pueden guardar ahora mismo."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT * FROM {TABLE_NAME}
                WHERE fhir_patient_id = %s AND usado = FALSE AND expira_en > %s
                ORDER BY creado_en DESC
                LIMIT 1
            """, (fhir_patient_id, datetime.now()))
            return cur.fetchone()


def consumir(autorizacion_id, seccion):
    """Se llama justo después de que una de las 8 secciones se guarda con
    éxito usando esta autorización — la marca usada, con lo que las 8
    secciones vuelven a quedar bloqueadas de inmediato (ver
    _verificar_autorizacion_edicion en routes.py)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {TABLE_NAME} SET usado = TRUE, usado_en = %s, usado_en_seccion = %s
                WHERE id = %s
            """, (datetime.now(), seccion, autorizacion_id))
            conn.commit()


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
