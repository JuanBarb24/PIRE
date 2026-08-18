import requests

from config.settings import FHIR_BASE_URL
from services import fhir_rda_builder
from services import pacientes_locales_db
from services.patient_service import PatientService


class PatientRDAService:
    """Orquesta la creación de un paciente conforme al perfil PatientRDA:
    construye y envía el Patient y el RelatedPerson (si aplica) al servidor
    FHIR, y guarda los datos locales de PIRE en Postgres.

    Es el único punto de creación de pacientes en todo PIRE — lo usan tanto
    el módulo de Psicología como la creación general de pacientes."""

    @staticmethod
    def crear_paciente(data, creado_por):
        numero_documento = data['numero_documento'].strip()
        if PatientService.search_by_identifier(numero_documento):
            raise ValueError(
                f'Ya existe un paciente registrado con el número de documento '
                f'{numero_documento}. Verifique el número o busque al paciente '
                f'existente en vez de crear uno nuevo.'
            )

        patient_resource = fhir_rda_builder.build_patient_resource(data)

        headers = {"Content-Type": "application/fhir+json"}
        response = requests.post(
            f"{FHIR_BASE_URL}/Patient", headers=headers, json=patient_resource, timeout=10
        )

        if response.status_code not in (200, 201):
            raise Exception(
                f"Error creando el paciente en el servidor FHIR: "
                f"{response.status_code} - {response.text[:300]}"
            )

        created_patient = response.json()
        patient_id = created_patient['id']

        related_person_warning = None
        related_person = fhir_rda_builder.build_related_person_resource(data, patient_id)
        if related_person is not None:
            rp_response = requests.post(
                f"{FHIR_BASE_URL}/RelatedPerson", headers=headers, json=related_person, timeout=10
            )
            if rp_response.status_code not in (200, 201):
                # El contacto de emergencia es opcional: si falla, no se
                # revierte el paciente ya creado, solo se avisa.
                related_person_warning = (
                    f"El paciente se creó, pero no se pudo guardar el contacto "
                    f"de emergencia ({rp_response.status_code})."
                )

        pacientes_locales_db.guardar_datos_locales(
            fhir_patient_id=patient_id,
            numero_documento=data['numero_documento'].strip(),
            datos=data,
            creado_por=creado_por,
        )

        return created_patient, related_person_warning

    @staticmethod
    def actualizar_paciente(patient_id, data, actualizado_por):
        """Actualiza un paciente ya existente. Reconstruye el recurso
        Patient completo con build_patient_resource (el mismo builder que
        usa la creación) y lo reemplaza vía PUT — FHIR trata un PUT como
        reemplazo total del recurso, así que hay que pasar todos los
        campos, no solo los que cambiaron."""
        numero_documento = data['numero_documento'].strip()
        existing_with_doc = PatientService.search_by_identifier(numero_documento)
        if existing_with_doc and existing_with_doc.get('id') != patient_id:
            raise ValueError(
                f'Ya existe OTRO paciente registrado con el número de documento '
                f'{numero_documento}. Verifique el número.'
            )

        patient_resource = fhir_rda_builder.build_patient_resource(data)
        patient_resource['id'] = patient_id  # preservar el id existente, no el generado por el builder

        headers = {"Content-Type": "application/fhir+json"}
        response = requests.put(
            f"{FHIR_BASE_URL}/Patient/{patient_id}", headers=headers, json=patient_resource, timeout=10
        )

        if response.status_code not in (200, 201):
            raise Exception(
                f"Error actualizando el paciente en el servidor FHIR: "
                f"{response.status_code} - {response.text[:300]}"
            )

        updated_patient = response.json()

        related_person_warning = None
        new_related_person = fhir_rda_builder.build_related_person_resource(data, patient_id)
        if new_related_person is not None:
            existing_related = PatientService.get_related_persons(patient_id)
            if existing_related:
                # Ya había un contacto de emergencia: se reemplaza (PUT),
                # preservando su id — si se creara uno nuevo en vez de
                # reemplazar, quedaría un RelatedPerson huérfano duplicado
                # en el servidor FHIR cada vez que se edite el paciente.
                new_related_person['id'] = existing_related[0]['id']
                rp_response = requests.put(
                    f"{FHIR_BASE_URL}/RelatedPerson/{existing_related[0]['id']}",
                    headers=headers, json=new_related_person, timeout=10
                )
            else:
                rp_response = requests.post(
                    f"{FHIR_BASE_URL}/RelatedPerson", headers=headers, json=new_related_person, timeout=10
                )
            if rp_response.status_code not in (200, 201):
                related_person_warning = (
                    f"El paciente se actualizó, pero no se pudo guardar el contacto "
                    f"de emergencia ({rp_response.status_code})."
                )

        pacientes_locales_db.guardar_datos_locales(
            fhir_patient_id=patient_id,
            numero_documento=numero_documento,
            datos=data,
            creado_por=actualizado_por,
        )

        return updated_patient, related_person_warning
