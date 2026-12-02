import requests

from config.settings import FHIR_BASE_URL
from services import fhir_antecedentes_builder as builder
from services import fhir_replace_helper as replace_helper


class AntecedentesService:
    """Orquesta la creación de los recursos FHIR de la sección Antecedentes
    (Condition, FamilyMemberHistory, MedicationStatement, Observation,
    RiskAssessment) a partir de los datos ya extraídos del formulario.

    Cada guardado reemplaza lo que ya existía de Antecedentes para ese
    paciente (ver services/fhir_replace_helper.py) — así reenviar el
    formulario no duplica los recursos, sea la primera vez o una edición
    autorizada por el paciente.

    Cada recurso se envía por separado: si uno falla, se registra como
    advertencia y se continúa con los demás en vez de abortar todo el
    guardado (los antecedentes son secciones independientes entre sí)."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def _post(resource_type, resource):
        response = requests.post(
            f"{FHIR_BASE_URL}/{resource_type}", headers=AntecedentesService.HEADERS,
            json=resource, timeout=10,
        )
        if response.status_code not in (200, 201):
            raise Exception(f"{response.status_code} - {response.text[:300]}")
        return response.json()

    @staticmethod
    def limpiar(patient_id):
        """Borra todo lo guardado de Antecedentes para este paciente, sin
        crear nada nuevo. Usado por guardar_antecedentes (paso de
        reemplazo) y también por la ruta de prueba /pruebas/antecedentes
        para reiniciar el paciente de prueba fijo antes de cada intento,
        así el botón de prueba siempre arranca en blanco."""
        replace_helper.eliminar_condition_por_categoria(patient_id, builder.SUBSECCION_ANTECEDENTE_SYSTEM)
        replace_helper.eliminar_todos('FamilyMemberHistory', 'patient', patient_id)
        replace_helper.eliminar_todos('MedicationStatement', 'subject', patient_id)
        replace_helper.eliminar_todos('AllergyIntolerance', 'patient', patient_id)
        replace_helper.eliminar_por_code_system(
            'Observation', 'subject', patient_id, {builder.HABITO_SYSTEM, builder.SPA_SUSTANCIA_SYSTEM}
        )
        replace_helper.eliminar_todos('RiskAssessment', 'subject', patient_id)

    @staticmethod
    def guardar_antecedentes(patient_id, data):
        """data: dict ya extraído/validado del formulario (ver
        antecedentes_form_helper.extraer_datos_antecedentes). Devuelve la
        lista de advertencias (strings) de los recursos que fallaron, sin
        interrumpir el guardado de los demás."""
        advertencias = []

        AntecedentesService.limpiar(patient_id)

        for condicion in data['personales']:
            resource = builder.build_condition_resource(patient_id, **condicion)
            try:
                AntecedentesService._post('Condition', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar un antecedente personal ({condicion['subseccion']}/{condicion['area']}): {e}")

        for parentesco, condiciones in data['familiares'].items():
            if not condiciones:
                continue
            resource = builder.build_family_member_history_resource(patient_id, parentesco, condiciones)
            try:
                AntecedentesService._post('FamilyMemberHistory', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el antecedente familiar ({builder.PARENTESCO_DISPLAY.get(parentesco)}): {e}")

        for habito in data['habitos']:
            resource = builder.build_habito_observation_resource(patient_id, **habito)
            try:
                AntecedentesService._post('Observation', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el hábito ({builder.HABITO_DISPLAY.get(habito['tipo'])}): {e}")

        for principio in data['farmacologicos']:
            resource = builder.build_medication_statement_resource(patient_id, **principio)
            try:
                AntecedentesService._post('MedicationStatement', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el tratamiento farmacológico ({principio['principio_activo']}): {e}")

        for alergia in data.get('alergias', []):
            resource = builder.build_allergy_intolerance_resource(
                patient_id, alergia['tipo_codigo'], alergia['tipo_display'], alergia['nombre_alergeno'],
            )
            try:
                AntecedentesService._post('AllergyIntolerance', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar la alergia ({alergia['nombre_alergeno']}): {e}")

        for sustancia in data['spa']:
            resource = builder.build_spa_observation_resource(patient_id, **sustancia)
            try:
                AntecedentesService._post('Observation', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el consumo de SPA ({sustancia['sustancia_display']}): {e}")

        if data.get('riesgo_suicida_tipos') or data.get('riesgo_suicida_texto'):
            resource = builder.build_riesgo_suicida_resource(
                patient_id, tipos=data.get('riesgo_suicida_tipos'), texto_libre=data.get('riesgo_suicida_texto'),
                duracion_tristeza=data.get('riesgo_suicida_tristeza_duracion'),
                acciones_tomadas=data.get('riesgo_suicida_acciones_tomadas'),
                ruta_activada=data.get('riesgo_suicida_ruta_activada'),
            )
            try:
                AntecedentesService._post('RiskAssessment', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el riesgo suicida: {e}")

        return advertencias
