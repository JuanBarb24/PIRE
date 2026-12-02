# =============================================================================
# ANEXO: AMPLIACIÓN DESDE LA TEORÍA PSICODINÁMICA
# -----------------------------------------------------------------------------
# Sexto anexo de Consulta / Atención médica. Mismo patrón de reemplazo por
# consulta que el resto (ver cierre_caso_db.py, desercion_terapia_db.py).
#
# Es un cuerpo adicional opcional, a criterio del profesional supervisor,
# para profundizar la lectura psicodinámica contemporánea del caso (ver
# ANEXOS_DISPONIBLES en services/anexos_registro.py, entrada con
# 'opcional': True) — pero, igual que el resto de los anexos, sí lleva
# firma de quien lo diligencia (firmado_por_nombre/documento/firma_imagen,
# agregados después: al principio este anexo no la pedía, y quedaba como
# el único sin ninguna firma ni de estudiante ni de supervisor).
# =============================================================================

import uuid
from datetime import datetime

from auth.db import get_db_connection

TABLE_NAME = "anexo_ampliacion_psicodinamica"


def ensure_table_exists():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id UUID PRIMARY KEY,
                    consulta_id UUID NOT NULL UNIQUE,
                    fhir_patient_id VARCHAR(64) NOT NULL,
                    numero_documento VARCHAR(20) NOT NULL,
                    edad_actual INT,
                    vinculo_apego_calidad TEXT,
                    tipo_apego VARCHAR(30),
                    tipo_apego_evidencia TEXT,
                    separaciones_perdidas_tempranas TEXT,
                    escena_familiar_hermanos TEXT,
                    escena_familiar_mitos TEXT,
                    escena_familiar_patrones_transgeneracionales TEXT,
                    duelos_perdidas_significativas TEXT,
                    duelos_elaboracion TEXT,
                    mecanismos_defensa TEXT,
                    mecanismos_defensa_observaciones TEXT,
                    mentalizacion_reconocer_propios TEXT,
                    mentalizacion_atribuir_demas TEXT,
                    funcion_reflexiva_nivel VARCHAR(20),
                    funcion_reflexiva_justificacion TEXT,
                    organizacion_caracter VARCHAR(30),
                    organizacion_caracter_otro_texto TEXT,
                    organizacion_caracter_evidencia TEXT,
                    self_estabilidad_autoestima TEXT,
                    self_necesidad_reconocimiento TEXT,
                    self_autorregulacion_emocional TEXT,
                    resistencia_ello_satisfaccion TEXT,
                    resistencia_yo_ganancias TEXT,
                    resistencia_ello_autocastigo TEXT,
                    encuadre_propuesto VARCHAR(30),
                    frecuencia_propuesta VARCHAR(200),
                    duracion_estimada VARCHAR(200),
                    creado_por VARCHAR(150),
                    created_at TIMESTAMP NOT NULL,
                    actualizado_en TIMESTAMP
                )
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_fhir_id
                ON {TABLE_NAME}(fhir_patient_id)
            """)
            # Firma de quien diligencia el anexo — no existía en la versión
            # original de esta tabla (ver comentario arriba); se agrega con
            # ADD COLUMN IF NOT EXISTS para no perder los registros que ya
            # existan sin firma.
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS firmado_por_nombre VARCHAR(200)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS firmado_por_documento VARCHAR(20)")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS firma_imagen TEXT")
            cur.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN IF NOT EXISTS firmado_en TIMESTAMP")
            conn.commit()


def obtener_por_consulta(consulta_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE consulta_id = %s", (consulta_id,))
            return cur.fetchone()


def obtener_por_id(registro_id):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE_NAME} WHERE id = %s", (registro_id,))
            return cur.fetchone()


def guardar(consulta_id, fhir_patient_id, numero_documento, datos, firmado_por_nombre,
            firmado_por_documento, firma_imagen, actualizado_por):
    """Crea o reemplaza (por consulta_id) la ampliación psicodinámica.
    `datos` trae las claves de todos los campos declarados en la tabla,
    salvo id/consulta_id/fhir_patient_id/numero_documento/creado_por/
    created_at/actualizado_en/las 4 columnas de firma, que maneja esta
    función. `firma_imagen` es el trazo dibujado con el mouse (data URL
    PNG en base64) de quien diligencia el anexo — mismo patrón que
    remision_db.guardar()."""
    ahora = datetime.now()
    existente = obtener_por_consulta(consulta_id)

    campos = (
        datos.get('edad_actual'), datos.get('vinculo_apego_calidad'), datos.get('tipo_apego'),
        datos.get('tipo_apego_evidencia'), datos.get('separaciones_perdidas_tempranas'),
        datos.get('escena_familiar_hermanos'), datos.get('escena_familiar_mitos'),
        datos.get('escena_familiar_patrones_transgeneracionales'),
        datos.get('duelos_perdidas_significativas'), datos.get('duelos_elaboracion'),
        datos.get('mecanismos_defensa'), datos.get('mecanismos_defensa_observaciones'),
        datos.get('mentalizacion_reconocer_propios'), datos.get('mentalizacion_atribuir_demas'),
        datos.get('funcion_reflexiva_nivel'), datos.get('funcion_reflexiva_justificacion'),
        datos.get('organizacion_caracter'), datos.get('organizacion_caracter_otro_texto'),
        datos.get('organizacion_caracter_evidencia'), datos.get('self_estabilidad_autoestima'),
        datos.get('self_necesidad_reconocimiento'), datos.get('self_autorregulacion_emocional'),
        datos.get('resistencia_ello_satisfaccion'), datos.get('resistencia_yo_ganancias'),
        datos.get('resistencia_ello_autocastigo'), datos.get('encuadre_propuesto'),
        datos.get('frecuencia_propuesta'), datos.get('duracion_estimada'),
    )

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            if existente:
                cur.execute(f"""
                    UPDATE {TABLE_NAME} SET
                        edad_actual = %s, vinculo_apego_calidad = %s, tipo_apego = %s,
                        tipo_apego_evidencia = %s, separaciones_perdidas_tempranas = %s,
                        escena_familiar_hermanos = %s, escena_familiar_mitos = %s,
                        escena_familiar_patrones_transgeneracionales = %s,
                        duelos_perdidas_significativas = %s, duelos_elaboracion = %s,
                        mecanismos_defensa = %s, mecanismos_defensa_observaciones = %s,
                        mentalizacion_reconocer_propios = %s, mentalizacion_atribuir_demas = %s,
                        funcion_reflexiva_nivel = %s, funcion_reflexiva_justificacion = %s,
                        organizacion_caracter = %s, organizacion_caracter_otro_texto = %s,
                        organizacion_caracter_evidencia = %s, self_estabilidad_autoestima = %s,
                        self_necesidad_reconocimiento = %s, self_autorregulacion_emocional = %s,
                        resistencia_ello_satisfaccion = %s, resistencia_yo_ganancias = %s,
                        resistencia_ello_autocastigo = %s, encuadre_propuesto = %s,
                        frecuencia_propuesta = %s, duracion_estimada = %s,
                        firmado_por_nombre = %s, firmado_por_documento = %s,
                        firma_imagen = %s, firmado_en = %s, actualizado_en = %s
                    WHERE consulta_id = %s
                """, campos + (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, ahora, consulta_id))
                registro_id = existente['id']
            else:
                registro_id = str(uuid.uuid4())
                cur.execute(f"""
                    INSERT INTO {TABLE_NAME} (
                        id, consulta_id, fhir_patient_id, numero_documento,
                        edad_actual, vinculo_apego_calidad, tipo_apego,
                        tipo_apego_evidencia, separaciones_perdidas_tempranas,
                        escena_familiar_hermanos, escena_familiar_mitos,
                        escena_familiar_patrones_transgeneracionales,
                        duelos_perdidas_significativas, duelos_elaboracion,
                        mecanismos_defensa, mecanismos_defensa_observaciones,
                        mentalizacion_reconocer_propios, mentalizacion_atribuir_demas,
                        funcion_reflexiva_nivel, funcion_reflexiva_justificacion,
                        organizacion_caracter, organizacion_caracter_otro_texto,
                        organizacion_caracter_evidencia, self_estabilidad_autoestima,
                        self_necesidad_reconocimiento, self_autorregulacion_emocional,
                        resistencia_ello_satisfaccion, resistencia_yo_ganancias,
                        resistencia_ello_autocastigo, encuadre_propuesto,
                        frecuencia_propuesta, duracion_estimada,
                        firmado_por_nombre, firmado_por_documento, firma_imagen, firmado_en,
                        creado_por, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (registro_id, consulta_id, fhir_patient_id, numero_documento) + campos +
                     (firmado_por_nombre, firmado_por_documento, firma_imagen, ahora, actualizado_por, ahora))
            conn.commit()

    return obtener_por_id(registro_id)


def eliminar_de_paciente(fhir_patient_id):
    """Usado al borrar un paciente (ver PatientService.delete_patient)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE_NAME} WHERE fhir_patient_id = %s", (fhir_patient_id,))
            conn.commit()
