import requests

from config.settings import FHIR_BASE_URL
from services import fhir_acude_servicio_builder as builder
from services import fhir_replace_helper as replace_helper


class AcudeServicioService:
    """Orquesta la creación del recurso Encounter de la sección
    'Acude a Servicio'. Cada guardado reemplaza el Encounter existente
    del paciente (ver services/fhir_replace_helper.py), así reenviar el
    formulario no duplica el recurso."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra el Encounter existente sin crear nada nuevo — usado por
        guardar (paso de reemplazo) y por la ruta de prueba
        /pruebas/acude-servicio para reiniciar el paciente de prueba fijo
        antes de cada intento."""
        replace_helper.eliminar_todos('Encounter', 'patient', patient_id)

    @staticmethod
    def guardar(patient_id, data):
        AcudeServicioService.limpiar(patient_id)

        resource = builder.build_encounter_resource(
            patient_id, data['tipo_paciente'], data.get('quien_remite'), data.get('otro_texto')
        )
        response = requests.post(
            f"{FHIR_BASE_URL}/Encounter", headers=AcudeServicioService.HEADERS,
            json=resource, timeout=10,
        )
        if response.status_code not in (200, 201):
            raise Exception(f"Error guardando Acude a Servicio: {response.status_code} - {response.text[:300]}")
        return response.json()
