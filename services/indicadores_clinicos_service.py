import requests

from config.settings import FHIR_BASE_URL
from services import fhir_indicadores_clinicos_builder as builder
from services import fhir_replace_helper as replace_helper


class IndicadoresClinicosService:
    """Orquesta la creación de los recursos Observation de Indicadores
    Clínicos para Formulación Psicodinámica. Cada guardado reemplaza los
    Observation existentes de esta sección del paciente (ver
    services/fhir_replace_helper.py), así reenviar el formulario no
    duplica los recursos."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation de Indicadores Clínicos sin crear nada
        nuevo — usado por guardar (paso de reemplazo) y por la ruta de
        prueba /pruebas/indicadores-clinicos para reiniciar el paciente de
        prueba fijo antes de cada intento."""
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.INDICADORES_CAMPO_SYSTEM)

    @staticmethod
    def guardar(patient_id, preguntas):
        advertencias = []
        IndicadoresClinicosService.limpiar(patient_id)

        for p in preguntas:
            resource = builder.build_indicador_clinico_resource(
                patient_id, p['eje_codigo'], p['eje_display'], p['pregunta_codigo'], p['pregunta_display'], p['texto']
            )
            try:
                response = requests.post(
                    f"{FHIR_BASE_URL}/Observation", headers=IndicadoresClinicosService.HEADERS,
                    json=resource, timeout=10,
                )
                if response.status_code not in (200, 201):
                    raise Exception(f"{response.status_code} - {response.text[:300]}")
            except Exception as e:
                advertencias.append(f"No se pudo guardar '{p['pregunta_display']}': {e}")
        return advertencias
