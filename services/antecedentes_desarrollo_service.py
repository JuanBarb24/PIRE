import requests

from config.settings import FHIR_BASE_URL
from services import fhir_antecedentes_desarrollo_builder as builder
from services import fhir_replace_helper as replace_helper


class AntecedentesDesarrolloService:
    """Orquesta la creación de los recursos Observation de Antecedentes del
    desarrollo (subsección 3.1 del Formato Historia Clínica Niños). Mismo
    patrón que AnamnesisService: cada guardado reemplaza los Observation
    existentes del paciente (paso de reemplazo), y cada campo se envía por
    separado — si uno falla, se registra como advertencia y se sigue con
    los demás."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation de Antecedentes del desarrollo sin crear
        nada nuevo — usado por guardar() (paso de reemplazo)."""
        replace_helper.eliminar_por_code_system(
            'Observation', 'subject', patient_id, builder.ANTECEDENTES_DESARROLLO_CAMPO_SYSTEM
        )

    @staticmethod
    def guardar(patient_id, campos):
        advertencias = []
        AntecedentesDesarrolloService.limpiar(patient_id)

        for campo in campos:
            resource = builder.build_antecedentes_desarrollo_observation_resource(
                patient_id, campo['codigo'], campo['display'], campo['texto']
            )
            try:
                response = requests.post(
                    f"{FHIR_BASE_URL}/Observation", headers=AntecedentesDesarrolloService.HEADERS,
                    json=resource, timeout=10,
                )
                if response.status_code not in (200, 201):
                    raise Exception(f"{response.status_code} - {response.text[:300]}")
            except Exception as e:
                advertencias.append(f"No se pudo guardar '{campo['display']}': {e}")
        return advertencias
