import requests

from config.settings import FHIR_BASE_URL
from services import fhir_impresion_diagnostica_builder as builder
from services import fhir_replace_helper as replace_helper


class ImpresionDiagnosticaService:
    """Orquesta la creación de los recursos de Impresión Diagnóstica:
    Condition (uno por código CIE-10, uno por código CIE-11, uno por
    código DSM-5 — listas independientes, no acopladas entre sí — o uno
    con solo texto libre si no se agregó ningún código de CIE-10/CIE-11,
    para la Descriptiva; y uno por cada código CIE-10/CIE-11/DSM-5
    agregado al Eje V de la Estructural psicodinámica OPD-2, reutilizando
    el mismo build_impresion_diagnostica_condition con un `origen`
    distinto para no mezclarse con los de la Descriptiva al leerlos de
    vuelta) + Observation (solo para la descriptiva DSM-V en texto
    libre). Cada guardado reemplaza los recursos existentes de esta
    sección del paciente (ver services/fhir_replace_helper.py), así
    reenviar el formulario no duplica los recursos."""

    HEADERS = {"Content-Type": "application/fhir+json"}

    @staticmethod
    def _post(resource_type, resource):
        response = requests.post(
            f"{FHIR_BASE_URL}/{resource_type}", headers=ImpresionDiagnosticaService.HEADERS,
            json=resource, timeout=10,
        )
        if response.status_code not in (200, 201):
            raise Exception(f"{response.status_code} - {response.text[:300]}")
        return response.json()

    @staticmethod
    def limpiar(patient_id):
        """Borra los Condition y Observation de Impresión Diagnóstica sin
        crear nada nuevo — usado por guardar (paso de reemplazo) y por la
        ruta de prueba /pruebas/impresion-diagnostica para reiniciar el
        paciente de prueba fijo antes de cada intento."""
        replace_helper.eliminar_condition_por_categoria(patient_id, builder.CONDITION_CATEGORY_SYSTEM, 'encounter-diagnosis')
        replace_helper.eliminar_por_code_system('Observation', 'subject', patient_id, builder.IMPRESION_DIAGNOSTICA_CAMPO_SYSTEM)

    @staticmethod
    def guardar(patient_id, data):
        advertencias = []

        ImpresionDiagnosticaService.limpiar(patient_id)

        diagnosticos_cie10 = data['diagnosticos_cie10']
        if not diagnosticos_cie10 and data.get('cie10_texto_libre'):
            diagnosticos_cie10 = [{'codigo': None, 'display': None}]

        for dx in diagnosticos_cie10:
            resource = builder.build_impresion_diagnostica_condition(
                patient_id, origen='cie10', codigo_cie10=dx.get('codigo'), cie10_display=dx.get('display'),
                texto_libre=data.get('cie10_texto_libre'),
            )
            try:
                ImpresionDiagnosticaService._post('Condition', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el diagnóstico CIE-10 ({dx.get('display') or 'texto libre'}): {e}")

        diagnosticos_cie11 = data['diagnosticos_cie11']
        if not diagnosticos_cie11 and data.get('texto_libre'):
            diagnosticos_cie11 = [{'codigo': None, 'display': None}]

        for dx in diagnosticos_cie11:
            resource = builder.build_impresion_diagnostica_condition(
                patient_id, origen='cie11', codigo_cie11=dx.get('codigo'), cie11_display=dx.get('display'),
                texto_libre=data.get('texto_libre'),
            )
            try:
                ImpresionDiagnosticaService._post('Condition', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el diagnóstico CIE-11 ({dx.get('display') or 'texto libre'}): {e}")

        for dx in data['diagnosticos_dsm5']:
            resource = builder.build_impresion_diagnostica_condition(
                patient_id, origen='dsm5', codigo_dsm5=dx.get('codigo'), dsm5_display=dx.get('display'),
            )
            try:
                ImpresionDiagnosticaService._post('Condition', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar el diagnóstico DSM-5 ({dx.get('display')}): {e}")

        if data.get('dsm5_descriptiva'):
            resource = builder.build_impresion_diagnostica_observation(
                patient_id, 'dsm5_descriptiva', 'Descriptiva (DSM-V)', data['dsm5_descriptiva']
            )
            try:
                ImpresionDiagnosticaService._post('Observation', resource)
            except Exception as e:
                advertencias.append(f"No se pudo guardar la descriptiva DSM-V: {e}")

        for eje in data['opd2']:
            for dx in eje['diagnosticos_cie10']:
                resource = builder.build_impresion_diagnostica_condition(
                    patient_id, origen=f"{eje['codigo']}_cie10",
                    codigo_cie10=dx.get('codigo'), cie10_display=dx.get('display'),
                )
                try:
                    ImpresionDiagnosticaService._post('Condition', resource)
                except Exception as e:
                    advertencias.append(f"No se pudo guardar '{eje['display']}' (CIE-10 {dx.get('display')}): {e}")
            for dx in eje['diagnosticos_cie11']:
                resource = builder.build_impresion_diagnostica_condition(
                    patient_id, origen=f"{eje['codigo']}_cie11",
                    codigo_cie11=dx.get('codigo'), cie11_display=dx.get('display'),
                )
                try:
                    ImpresionDiagnosticaService._post('Condition', resource)
                except Exception as e:
                    advertencias.append(f"No se pudo guardar '{eje['display']}' (CIE-11 {dx.get('display')}): {e}")
            for dx in eje['diagnosticos_dsm5']:
                resource = builder.build_impresion_diagnostica_condition(
                    patient_id, origen=f"{eje['codigo']}_dsm5",
                    codigo_dsm5=dx.get('codigo'), dsm5_display=dx.get('display'),
                )
                try:
                    ImpresionDiagnosticaService._post('Condition', resource)
                except Exception as e:
                    advertencias.append(f"No se pudo guardar '{eje['display']}' (DSM-V {dx.get('display')}): {e}")

        return advertencias
