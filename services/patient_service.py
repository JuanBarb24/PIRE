# =============================================================================
# PATIENT SERVICE
# -----------------------------------------------------------------------------
# This service manages Patient resources in the FHIR server.
#
# In the PIRE architecture, this module represents the patient administration
# and demographic interoperability layer. It is responsible for:
# - searching patients by official identifier
# - retrieving patient lists from the FHIR server
# - validating demographic consistency rules
# - creating FHIR Patient resources aligned with Colombian requirements
# - deleting patients and their linked observations
# - formatting patient summaries for frontend presentation
#
# This service follows FHIR R4 principles and incorporates profile-oriented
# elements adapted to the Colombian interoperability context.
# =============================================================================

"""
Service for managing Patient resources in the FHIR server.

Implements CRUD operations and patient-specific validations according to
the FHIR R4 standard and Colombian profile-oriented requirements.
"""

import requests
import uuid
from datetime import datetime
from config.settings import FHIR_BASE_URL, FHIR_PROFILES


class PatientService:
    """Service for CRUD operations on Patient resources in the FHIR server."""

    @staticmethod
    def search_by_identifier(identifier, max_retries=3):
        """
        Search for a patient by official document number with retry logic.

        Args:
            identifier: Patient document number
            max_retries: Maximum number of retry attempts

        Returns:
            dict: FHIR Patient resource if found, otherwise None

        Raises:
            Exception: If the operation fails after all retries
        """
        import time

        # Normalize identifier by removing extra spaces
        identifier = str(identifier).strip()

        for attempt in range(max_retries):
            try:
                # Query the FHIR server for a batch of patient resources
                all_patients_url = f"{FHIR_BASE_URL}/Patient?_count=1000"
                response = requests.get(all_patients_url, timeout=10)

                if response.status_code == 200:
                    data = response.json()

                    for entry in data.get("entry", []):
                        patient = entry["resource"]

                        if patient.get("identifier"):
                            for ident in patient["identifier"]:
                                # Compare values after trimming spaces and
                                # normalizing case
                                patient_id = str(ident.get("value", "")).strip()
                                if patient_id == identifier or patient_id.lower() == identifier.lower():
                                    return patient

                # Retry if not found and attempts remain
                if attempt < max_retries - 1:
                    time.sleep(1)

            except Exception as e:
                if attempt == max_retries - 1:
                    raise Exception(f"Error searching patient: {str(e)}")
                time.sleep(1)

        return None

    @staticmethod
    def get_all_patients(count=100):
        """
        Retrieve a list of patients from the FHIR server.

        Args:
            count: Maximum number of patients to retrieve

        Returns:
            list: List of summarized patient dictionaries

        Raises:
            Exception: If communication with the FHIR server fails
        """
        try:
            url = f"{FHIR_BASE_URL}/Patient?_count={count}"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                patients = []

                for entry in data.get("entry", []):
                    patient = entry["resource"]
                    patients.append(PatientService._format_patient_summary(patient))

                return patients

            return []

        except requests.Timeout:
            raise Exception("FHIR server timeout")
        except requests.ConnectionError:
            raise Exception("Cannot connect to the FHIR server")
        except Exception as e:
            raise Exception(f"Error retrieving patients: {str(e)}")

    @staticmethod
    def create_patient(patient_data):
        """
        Create a new patient resource in the FHIR server.

        Validations include:
        - unique document number
        - age versus document type consistency
        - FHIR patient resource structure

        Args:
            patient_data: Dictionary containing form input values

        Returns:
            dict: Created FHIR Patient resource

        Raises:
            Exception: If validation fails or the patient already exists
        """
        try:
            # Validate unique official identifier
            existing = PatientService.search_by_identifier(patient_data['numero_documento'])
            if existing:
                raise Exception(f"A patient with document {patient_data['numero_documento']} already exists")

            # Validate age and document-type consistency
            PatientService._validate_age_document(patient_data)

            # Build the FHIR Patient resource
            patient_resource = PatientService._build_patient_resource(patient_data)

            headers = {"Content-Type": "application/fhir+json"}
            response = requests.post(
                f"{FHIR_BASE_URL}/Patient",
                headers=headers,
                json=patient_resource
            )

            if response.status_code in [200, 201]:
                return response.json()

            raise Exception(f"Server error: {response.status_code}")

        except Exception as e:
            raise Exception(f"Error creating patient: {str(e)}")

    @staticmethod
    def delete_patient(identifier):
        """
        Delete a patient and every resource that references it.

        FHIR servers reject deleting a Patient while other resources still
        point at it (409 Conflict). This used to only clean up
        Observation, which was enough back when Observation was the only
        resource type linked to a patient — but the Psicología module now
        also creates Condition, FamilyMemberHistory, MedicationStatement,
        RiskAssessment, Encounter and Consent, and Identificación creates
        RelatedPerson (emergency contact). All of those have to go first,
        or the final Patient delete comes back 409 and nothing gets
        removed. Also clears the local Postgres rows tied to the patient
        (pacientes_datos_locales, solicitudes_firma_consentimiento,
        psicologia_consultas, anexo_certificado_proceso, control_asistencia)
        so no orphaned data is left behind.

        Args:
            identifier: Patient document number

        Returns:
            bool: True if deletion succeeds

        Raises:
            Exception: If the patient does not exist or deletion fails
        """
        try:
            from services import fhir_replace_helper as replace_helper
            from services import pacientes_locales_db
            from services import solicitudes_firma_db
            from services import consultas_db
            from services import certificado_proceso_db
            from services import asistencia_db
            from services import remision_db
            from services import reporte_sesion_db
            from services import cierre_caso_db
            from services import desercion_terapia_db
            from services import ampliacion_psicodinamica_db
            from services import informe_psicologico_db
            from services import consentimiento_informado_db
            from services import consentimiento_informado_adolescente_db
            from services import consentimiento_informado_parejas_db
            from services import contrato_conductual_db
            from services import informe_pruebas_psicologicas_db
            from services import plan_tratamiento_db
            from services import planeacion_sesion_db
            from services import plan_prevencion_recaida_db
            from services import autorizacion_edicion_db
            from services import consentimiento_informado_menor_db
            from services import firma_historia_clinica_db
            from services import pagos_facturacion_db
            from services import retiro_voluntario_db
            from services import retiro_voluntario_menor_db
            from services import revisiones_estudiante_db

            patient = PatientService.search_by_identifier(identifier)
            if not patient:
                raise Exception("Patient not found")

            patient_id = patient['id']
            from imagenes.links import StudyLinks
            if StudyLinks().for_patient(patient_id):
                raise ValueError('El paciente tiene estudios DICOM vinculados; revise su archivo antes de eliminarlo')

            # Borra primero todo lo que referencia al paciente, en
            # cualquier tipo de recurso que el sistema haya llegado a
            # crear para él.
            replace_helper.eliminar_todos('Observation', 'subject', patient_id)
            replace_helper.eliminar_todos('Condition', 'subject', patient_id)
            replace_helper.eliminar_todos('AllergyIntolerance', 'patient', patient_id)
            replace_helper.eliminar_todos('FamilyMemberHistory', 'patient', patient_id)
            replace_helper.eliminar_todos('MedicationStatement', 'subject', patient_id)
            replace_helper.eliminar_todos('RiskAssessment', 'subject', patient_id)
            replace_helper.eliminar_todos('Encounter', 'patient', patient_id)
            replace_helper.eliminar_todos('Consent', 'patient', patient_id)
            replace_helper.eliminar_todos('RelatedPerson', 'patient', patient_id)

            pacientes_locales_db.eliminar_datos_locales(patient_id)
            solicitudes_firma_db.eliminar_solicitudes_de_paciente(patient_id)
            certificado_proceso_db.eliminar_de_paciente(patient_id)
            asistencia_db.eliminar_de_paciente(patient_id)
            remision_db.eliminar_de_paciente(patient_id)
            reporte_sesion_db.eliminar_de_paciente(patient_id)
            cierre_caso_db.eliminar_de_paciente(patient_id)
            desercion_terapia_db.eliminar_de_paciente(patient_id)
            ampliacion_psicodinamica_db.eliminar_de_paciente(patient_id)
            informe_psicologico_db.eliminar_de_paciente(patient_id)
            consentimiento_informado_db.eliminar_de_paciente(patient_id)
            consentimiento_informado_menor_db.eliminar_de_paciente(patient_id)
            consentimiento_informado_adolescente_db.eliminar_de_paciente(patient_id)
            consentimiento_informado_parejas_db.eliminar_de_paciente(patient_id)
            retiro_voluntario_db.eliminar_de_paciente(patient_id)
            retiro_voluntario_menor_db.eliminar_de_paciente(patient_id)
            contrato_conductual_db.eliminar_de_paciente(patient_id)
            informe_pruebas_psicologicas_db.eliminar_de_paciente(patient_id)
            plan_tratamiento_db.eliminar_de_paciente(patient_id)
            planeacion_sesion_db.eliminar_de_paciente(patient_id)
            plan_prevencion_recaida_db.eliminar_de_paciente(patient_id)
            pagos_facturacion_db.eliminar_de_paciente(patient_id)
            firma_historia_clinica_db.eliminar_de_paciente(patient_id)
            autorizacion_edicion_db.eliminar_de_paciente(patient_id)
            revisiones_estudiante_db.eliminar_revisiones_de_paciente(patient_id)
            consultas_db.eliminar_consultas_de_paciente(patient_id)

            response = requests.delete(f"{FHIR_BASE_URL}/Patient/{patient_id}", timeout=20)

            if response.status_code in [200, 204]:
                StudyLinks().remove_patient_crosswalks(patient_id)
                return True

            raise Exception(f"Error deleting patient: {response.status_code}")

        except ValueError:
            raise
        except Exception as e:
            raise Exception(f"Error deleting patient: {str(e)}")

    @staticmethod
    def _validate_age_document(data):
        """
        Validate consistency between age and document type.

        Rule:
        Patients under 18 years old cannot use a citizenship ID card (CC).

        Args:
            data: Dictionary with birth date and document type

        Raises:
            Exception: If validation fails
        """
        fecha_nac = datetime.strptime(data['fecha_nacimiento'], '%Y-%m-%d')
        edad = (datetime.now() - fecha_nac).days // 365

        if edad < 18 and data['tipo_documento'] == 'CC':
            raise Exception(
                "Patients under 18 years old cannot use a citizenship ID card. "
                "Use RC (Civil Registry) instead."
            )

    @staticmethod
    def _build_patient_resource(data):
        """
        Build a complete FHIR Patient resource from form data.

        Includes:
        - official identifiers
        - patient names
        - optional second surname as an extension
        - telecom information
        - address
        - marital status
        - occupation as an extension
        - emergency contact

        Args:
            data: Dictionary containing patient form data

        Returns:
            dict: Complete FHIR Patient resource
        """
        patient_resource = {
            "resourceType": "Patient",
            "id": str(uuid.uuid4()),
            "meta": {"profile": [FHIR_PROFILES['patient']]},
            "identifier": [{
                "use": "official",
                "type": {
                    "coding": [{
                        "system": FHIR_PROFILES['identifier_system'],
                        "code": data['tipo_documento']
                    }]
                },
                "value": data['numero_documento']
            }],
            "active": True,
            "name": [{
                "use": "official",
                "family": data['primer_apellido'].upper(),
                "given": [data['primer_nombre'].upper()]
            }],
            "gender": data['gender'],
            "birthDate": data['fecha_nacimiento']
        }

        # Optional second given name
        if data.get('segundo_nombre'):
            patient_resource["name"][0]["given"].append(data['segundo_nombre'].upper())

        # Optional second surname stored as a FHIR extension
        if data.get('segundo_apellido'):
            patient_resource["name"][0]["_family"] = {
                "extension": [{
                    "url": "http://hl7.org/fhir/StructureDefinition/humanname-mothers-family",
                    "valueString": data['segundo_apellido'].upper()
                }]
            }

        # Telecom information
        telecom = []
        if data.get('telefono') and data['telefono'].strip():
            telecom.append({
                "system": "phone",
                "value": data['telefono'],
                "use": "mobile"
            })
        if data.get('email') and data['email'].strip():
            telecom.append({
                "system": "email",
                "value": data['email']
            })
        if telecom:
            patient_resource["telecom"] = telecom

        # Address information
        if (data.get('direccion') and data['direccion'].strip()) or (data.get('ciudad') and data['ciudad'].strip()):
            address = {"country": "CO"}

            if data.get('direccion') and data['direccion'].strip():
                address["line"] = [data['direccion']]
            if data.get('ciudad') and data['ciudad'].strip():
                address["city"] = data['ciudad']
            if data.get('departamento') and data['departamento'].strip():
                address["state"] = data['departamento']

            patient_resource["address"] = [address]

        # Marital status
        if data.get('estado_civil'):
            patient_resource["maritalStatus"] = {
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/v3-MaritalStatus",
                    "code": data['estado_civil']
                }]
            }

        # Occupation as an extension
        if data.get('ocupacion') and data['ocupacion'].strip():
            if "extension" not in patient_resource:
                patient_resource["extension"] = []

            patient_resource["extension"].append({
                "url": "http://hl7.org/fhir/StructureDefinition/patient-occupation",
                "valueString": data['ocupacion'].strip()
            })

        # Emergency contact
        if data.get('contacto_emergencia') or data.get('telefono_emergencia'):
            contact = {
                "relationship": [{
                    "coding": [{
                        "system": "http://terminology.hl7.org/CodeSystem/v2-0131",
                        "code": "C"
                    }]
                }]
            }

            if data.get('contacto_emergencia'):
                contact["name"] = {"text": data['contacto_emergencia'].upper()}

            if data.get('telefono_emergencia'):
                contact["telecom"] = [{
                    "system": "phone",
                    "value": data['telefono_emergencia']
                }]

            patient_resource["contact"] = [contact]

        return patient_resource

    @staticmethod
    def get_patient_by_id(patient_id):
        """
        Retrieve a patient by FHIR resource ID.

        Args:
            patient_id: Patient resource identifier

        Returns:
            dict: Complete FHIR Patient resource

        Raises:
            Exception: If the patient does not exist
        """
        try:
            url = f"{FHIR_BASE_URL}/Patient/{patient_id}"
            response = requests.get(url)

            if response.status_code == 200:
                return response.json()

            raise Exception(f"Patient not found: {response.status_code}")

        except Exception as e:
            raise Exception(f"Error retrieving patient: {str(e)}")

    @staticmethod
    def get_related_persons(patient_id):
        """
        Retrieve the RelatedPerson resources linked to a patient (e.g. the
        emergency contact created alongside a PatientRDA identification).

        Args:
            patient_id: Patient resource identifier

        Returns:
            list: RelatedPerson resources (empty if none, e.g. for patients
            created before the emergency-contact section existed)
        """
        try:
            url = f"{FHIR_BASE_URL}/RelatedPerson?patient={patient_id}"
            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                bundle = response.json()
                return [entry["resource"] for entry in bundle.get("entry", [])]

            return []

        except Exception:
            return []

    @staticmethod
    def _format_patient_summary(patient):
        """
        Format a patient summary for list views.

        Extracts full name, including optional second surname, and the
        official document number.

        Args:
            patient: FHIR Patient resource

        Returns:
            dict: Summary with id, full name, and document number
        """
        nombres = ' '.join(patient['name'][0]['given'])
        primer_apellido = patient['name'][0]['family']
        segundo_apellido = ""

        # Look for second surname stored in the family-name extension
        if '_family' in patient['name'][0] and 'extension' in patient['name'][0]['_family']:
            for ext in patient['name'][0]['_family']['extension']:
                if 'humanname-mothers-family' in ext.get('url', ''):
                    segundo_apellido = ext.get('valueString', '')
                    break

        nombre_completo = f"{nombres} {primer_apellido}"
        if segundo_apellido:
            nombre_completo += f" {segundo_apellido}"

        return {
            'id': patient['id'],
            'nombre': nombre_completo,
            'documento': patient['identifier'][0]['value']
        }