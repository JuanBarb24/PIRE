import requests

from config.settings import FHIR_BASE_URL
from services import fhir_analisis_observaciones_builder as builder
from services import fhir_replace_helper as replace_helper


class AnalisisObservacionesService:
    """Orquesta la creación de los recursos Observation de Análisis y
    Observaciones del Profesional que Interviene. Cada guardado reemplaza
    los Observation existentes de esta sección del paciente (ver
    services/fhir_replace_helper.py), así reenviar el formulario no
    duplica los recursos."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def limpiar(patient_id):
        """Borra los Observation de Análisis y Observaciones sin crear
        nada nuevo — usado por guardar (paso de reemplazo) y por la ruta
        de prueba /pruebas/analisis-observaciones para reiniciar el
        paciente de prueba fijo antes de cada intento."""
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.ANALISIS_OBSERVACIONES_CAMPO_SYSTEM)

    @staticmethod
    def guardar(patient_id, campos):
        advertencias = []
        AnalisisObservacionesService.limpiar(patient_id)

        for campo in campos:
            resource = builder.build_analisis_observaciones_resource(
                patient_id, campo['codigo'], campo['display'], campo['texto']
            )
            try:
                response = requests.post(
                    f"{FHIR_BASE_URL}/Observation", headers=AnalisisObservacionesService.HEADERS,
                    json=resource, timeout=10,
                )
                if response.status_code not in (200, 201):
                    raise Exception(f"{response.status_code} - {response.text[:300]}")
            except Exception as e:
                advertencias.append(f"No se pudo guardar '{campo['display']}': {e}")
        return advertencias
