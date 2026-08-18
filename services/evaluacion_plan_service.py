import requests

from config.settings import FHIR_BASE_URL
from services import fhir_evaluacion_plan_builder as builder
from services import fhir_replace_helper as replace_helper


class EvaluacionPlanService:
    """Orquesta la creación de los recursos Observation de Evaluación y
    Plan Terapéutico: evaluación psicológica, uno por cada tipo de
    tratamiento seleccionado, y plan de intervención propuesto. Cada
    guardado reemplaza los Observation existentes de esta sección del
    paciente (ver services/fhir_replace_helper.py), así reenviar el
    formulario no duplica los recursos."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def _post(resource):
        response = requests.post(
            f"{FHIR_BASE_URL}/Observation", headers=EvaluacionPlanService.HEADERS,
            json=resource, timeout=10,
        )
        if response.status_code not in (200, 201):
            raise Exception(f"{response.status_code} - {response.text[:300]}")

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation de Evaluación y Plan sin crear nada
        nuevo — usado por guardar (paso de reemplazo) y por la ruta de
        prueba /pruebas/evaluacion-plan para reiniciar el paciente de
        prueba fijo antes de cada intento."""
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.EVALUACION_PLAN_CAMPO_SYSTEM)

    @staticmethod
    def guardar(patient_id, data):
        advertencias = []
        EvaluacionPlanService.limpiar(patient_id)

        if data.get('evaluacion_psicologica'):
            resource = builder.build_evaluacion_plan_observation(
                patient_id, 'evaluacion_psicologica', 'Evaluación psicológica', data['evaluacion_psicologica']
            )
            try:
                EvaluacionPlanService._post(resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar la evaluación psicológica: {e}")

        for tipo in data['tipos_tratamiento']:
            resource = builder.build_tipo_tratamiento_observation(patient_id, tipo['codigo'], tipo['display'])
            try:
                EvaluacionPlanService._post(resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el tipo de tratamiento '{tipo['display']}': {e}")

        if data.get('plan_intervencion'):
            resource = builder.build_evaluacion_plan_observation(
                patient_id, 'plan_intervencion', 'Plan de intervención propuesto', data['plan_intervencion']
            )
            try:
                EvaluacionPlanService._post(resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el plan de intervención: {e}")

        return advertencias
