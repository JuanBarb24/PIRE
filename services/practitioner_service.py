# =============================================================================
# PRACTITIONER SERVICE
# -----------------------------------------------------------------------------
# This service manages Practitioner resources in the FHIR server.
#
# In the PIRE architecture, this module represents the professional-user
# management layer for healthcare personnel. It is responsible for:
# - creating Practitioner resources
# - retrieving Practitioner resources by ID
# - searching professionals by official identifier
# - deleting Practitioner resources
# - formatting Practitioner summaries for the frontend
#
# This service supports the administrative and interoperability needs related
# to healthcare professionals who interact with the platform.
# =============================================================================

"""
Service for managing Practitioner resources in FHIR.

Handles CRUD operations on Practitioner resources in the HAPI FHIR server.
"""

import requests
from typing import Optional, Dict
from config.settings import FHIR_BASE_URL
from utils.logger import AppLogger


logger = AppLogger()


class PractitionerService:
    """Service for managing FHIR Practitioner resources."""

    def __init__(self):
        """Initialize the Practitioner service."""
        self.base_url = FHIR_BASE_URL
        self.logger = logger

    def create_practitioner(self, practitioner_data: Dict) -> Optional[Dict]:
        """
        Create a Practitioner resource in the FHIR server.

        Args:
            practitioner_data: Professional data submitted from the form

        Returns:
            dict: Created Practitioner resource, or None if the operation fails
        """
        try:
            resource = self._build_practitioner_resource(practitioner_data)

            response = requests.post(
                f"{self.base_url}/Practitioner",
                json=resource,
                headers={"Content-Type": "application/fhir+json"}
            )

            if response.status_code in [200, 201]:
                practitioner = response.json()
                self.logger.log_patient_action(
                    action="CREATE_PRACTITIONER",
                    patient_id=practitioner.get("id"),
                    user_ip="system"
                )
                return practitioner

            self.logger.log_error(
                error=f"Error creating practitioner: {response.status_code}",
                context="create_practitioner"
            )
            return None

        except Exception as e:
            self.logger.log_error(error=str(e), context="create_practitioner")
            return None

    def get_practitioner(self, practitioner_id: str) -> Optional[Dict]:
        """
        Retrieve a Practitioner resource by its FHIR identifier.

        Args:
            practitioner_id: Practitioner resource ID

        Returns:
            dict: Practitioner resource if found, otherwise None
        """
        try:
            response = requests.get(
                f"{self.base_url}/Practitioner/{practitioner_id}",
                headers={"Accept": "application/fhir+json"}
            )

            if response.status_code == 200:
                return response.json()

            return None

        except Exception as e:
            self.logger.log_error(error=str(e), context="get_practitioner")
            return None

    def search_by_identifier(self, identifier: str) -> Optional[Dict]:
        """
        Search for a Practitioner by official identifier.

        Args:
            identifier: Professional document number

        Returns:
            dict: Practitioner resource if found, otherwise None
        """
        try:
            response = requests.get(
                f"{self.base_url}/Practitioner",
                params={"identifier": identifier},
                headers={"Accept": "application/fhir+json"}
            )

            if response.status_code == 200:
                bundle = response.json()
                if bundle.get("total", 0) > 0:
                    return bundle["entry"][0]["resource"]

            return None

        except Exception as e:
            self.logger.log_error(
                error=str(e),
                context="search_practitioner_by_identifier"
            )
            return None

    def delete_practitioner(self, practitioner_id: str) -> bool:
        """
        Delete a Practitioner resource.

        Args:
            practitioner_id: Practitioner resource ID

        Returns:
            bool: True if deleted successfully, otherwise False
        """
        try:
            response = requests.delete(
                f"{self.base_url}/Practitioner/{practitioner_id}"
            )

            if response.status_code in [200, 204]:
                self.logger.log_patient_action(
                    action="DELETE_PRACTITIONER",
                    patient_id=practitioner_id,
                    user_ip="system"
                )
                return True

            return False

        except Exception as e:
            self.logger.log_error(error=str(e), context="delete_practitioner")
            return False

    def _build_practitioner_resource(self, data: Dict) -> Dict:
        """
        Build a FHIR Practitioner resource from form data.

        Args:
            data: Dictionary containing form input values

        Returns:
            dict: Practitioner resource in FHIR format
        """
        resource = {
            "resourceType": "Practitioner",
            "identifier": [
                {
                    "use": "official",
                    "type": {
                        "coding": [{
                            "system": "http://terminology.hl7.org/CodeSystem/v2-0203",
                            "code": data.get("tipo_documento", "CC")
                        }]
                    },
                    "value": data["documento"]
                }
            ],
            "active": True,
            "name": [
                {
                    "use": "official",
                    "family": data["apellido"],
                    "given": [data["nombre"]]
                }
            ]
        }

        # Add second given name if available
        if data.get("segundo_nombre"):
            resource["name"][0]["given"].append(data["segundo_nombre"])

        # Add second surname using a FHIR extension if available
        if data.get("segundo_apellido"):
            resource["name"][0]["_family"] = {
                "extension": [{
                    "url": "http://hl7.org/fhir/StructureDefinition/humanname-mothers-family",
                    "valueString": data["segundo_apellido"]
                }]
            }

        # Add gender
        if data.get("genero"):
            resource["gender"] = data["genero"].lower()

        # Add birth date
        if data.get("fecha_nacimiento"):
            resource["birthDate"] = data["fecha_nacimiento"]

        # Add telecom data
        telecom = []
        if data.get("telefono"):
            telecom.append({
                "system": "phone",
                "value": data["telefono"],
                "use": "work"
            })
        if data.get("email"):
            telecom.append({
                "system": "email",
                "value": data["email"],
                "use": "work"
            })
        if telecom:
            resource["telecom"] = telecom

        # Add work address
        if data.get("direccion"):
            resource["address"] = [{
                "use": "work",
                "text": data["direccion"],
                "city": data.get("ciudad", ""),
                "state": data.get("departamento", ""),
                "country": "CO"
            }]

        # Add qualification or specialty
        if data.get("especialidad"):
            resource["qualification"] = [{
                "code": {
                    "text": data["especialidad"]
                }
            }]

        return resource

    def format_practitioner_summary(self, practitioner: Dict) -> Dict:
        """
        Format a Practitioner resource for summary display.

        Args:
            practitioner: FHIR Practitioner resource

        Returns:
            dict: Summary data for frontend use
        """
        name = practitioner.get("name", [{}])[0]
        given = name.get("given", [])
        family = name.get("family", "")

        full_name = f"{' '.join(given)} {family}".strip()

        identifier = ""
        if practitioner.get("identifier"):
            identifier = practitioner["identifier"][0].get("value", "")

        speciality = ""
        if practitioner.get("qualification"):
            speciality = practitioner["qualification"][0].get("code", {}).get("text", "")

        return {
            "id": practitioner.get("id"),
            "full_name": full_name,
            "identifier": identifier,
            "speciality": speciality
        }