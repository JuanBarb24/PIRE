import requests

from config.settings import FHIR_BASE_URL
from services import fhir_anamnesis_builder as builder
from services import fhir_replace_helper as replace_helper


class AnamnesisService:
    """Orquesta la creación de los recursos Observation de Anamnesis. Cada
    guardado reemplaza los Observation existentes de Anamnesis del
    paciente (ver services/fhir_replace_helper.py), así reenviar el
    formulario no duplica los recursos. Igual que AntecedentesService:
    cada campo se envía por separado, si uno falla se registra como
    advertencia y se sigue con los demás."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation de Anamnesis sin crear nada nuevo — usado
        por guardar_anamnesis (paso de reemplazo) y por la ruta de prueba
        /pruebas/anamnesis para reiniciar el paciente de prueba fijo antes
        de cada intento."""
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.ANAMNESIS_CAMPO_SYSTEM)

    @staticmethod
    def guardar_anamnesis(patient_id, campos):
        advertencias = []
        AnamnesisService.limpiar(patient_id)

        for campo in campos:
            resource = builder.build_anamnesis_observation_resource(
                patient_id, campo['codigo'], campo['display'], campo['texto']
            )
            try:
                response = requests.post(
                    f"{FHIR_BASE_URL}/Observation", headers=AnamnesisService.HEADERS,
                    json=resource, timeout=10,
                )
                if response.status_code not in (200, 201):
                    raise Exception(f"{response.status_code} - {response.text[:300]}")
            except Exception as e:
                advertencias.append(f"No se pudo guardar '{campo['display']}': {e}")
        return advertencias
