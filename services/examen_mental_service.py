import requests

from config.settings import FHIR_BASE_URL
from services import fhir_examen_mental_builder as builder
from services import fhir_replace_helper as replace_helper


class ExamenMentalService:
    """Orquesta la creación de los recursos Observation del Examen Mental.
    Cada guardado reemplaza los Observation existentes del Examen Mental
    del paciente (ver services/fhir_replace_helper.py), así reenviar el
    formulario no duplica los recursos. Igual que AntecedentesService/
    AnamnesisService: cada subsección se envía por separado, si una falla
    se registra como advertencia y se sigue con las demás."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation del Examen Mental sin crear nada nuevo —
        usado por guardar_examen_mental (paso de reemplazo) y por la ruta
        de prueba /pruebas/examen-mental para reiniciar el paciente de
        prueba fijo antes de cada intento."""
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.EXAMEN_MENTAL_SECCION_SYSTEM)

    @staticmethod
    def guardar_examen_mental(patient_id, secciones):
        advertencias = []
        ExamenMentalService.limpiar(patient_id)

        for seccion in secciones:
            resource = builder.build_examen_mental_resource(
                patient_id,
                seccion['seccion_codigo'], seccion['seccion_display'],
                seccion.get('opcion_codigo'), seccion.get('opcion_display'),
                seccion.get('notas'),
            )
            try:
                response = requests.post(
                    f"{FHIR_BASE_URL}/Observation", headers=ExamenMentalService.HEADERS,
                    json=resource, timeout=10,
                )
                if response.status_code not in (200, 201):
                    raise Exception(f"{response.status_code} - {response.text[:300]}")
            except Exception as e:
                advertencias.append(f"No se pudo guardar '{seccion['seccion_display']}': {e}")
        return advertencias
