# =============================================================================
# VALIDATORS
# -----------------------------------------------------------------------------
# This module provides reusable backend validation logic for patient data and
# generic form inputs.
#
# In the architecture of PIRE, this file acts as a transversal input-validation
# component. Its purpose is to ensure that user-submitted values comply with
# expected formats before they are processed, stored, or transformed into
# interoperable resources.
#
# It includes validation for:
# - names and text-only fields
# - Colombian document types
# - country codes
# - dates
# - email format
# - Colombian phone number formats
# - required and optional form fields
#
# These validators help preserve data consistency and reduce invalid input at
# the application layer.
# =============================================================================

"""
Validators for patient data and forms.

Provides validation for:
- text formats (letters only)
- Colombian document and country codes
- dates
- email and phone
- required and optional fields
"""

import re
from datetime import datetime
from config.settings import TIPOS_DOCUMENTO_VALIDOS, PAISES_VALIDOS


class PatientValidator:
    """Specific validators for patient-related data."""

    @staticmethod
    def validate_letters_only(text):
        """
        Validate that a text contains only letters and spaces.

        Args:
            text: Input text

        Returns:
            bool: True if valid
        """
        return bool(re.match(r'^[^\W\d_]+(?: [^\W\d_]+)*$', text, re.UNICODE))

    @staticmethod
    def validate_document_type(doc_type):
        """
        Validate the document type against the Colombian allowed list.

        Args:
            doc_type: Document type code

        Returns:
            bool: True if valid
        """
        return doc_type.upper() in TIPOS_DOCUMENTO_VALIDOS

    # Formato esperado del número de documento según el tipo — mismo
    # criterio usado por la sección de pacientes (services/patient_form_helper.py
    # y static/js/identificacion_paciente.js): solo dígitos para CC, TI, RC,
    # MS y AS; letras y/o números para CE y PA.
    PATRONES_NUMERO_DOCUMENTO = {
        'CC': r'^[0-9]{6,10}$',
        'TI': r'^[0-9]{8,11}$',
        'CE': r'^[A-Za-z0-9]{1,15}$',
        'PA': r'^[A-Za-z0-9]{1,15}$',
        'RC': r'^[0-9]{1,11}$',
        'MS': r'^[0-9]{1,11}$',
        'AS': r'^[0-9]{1,11}$',
    }

    @staticmethod
    def validate_document_number(doc_type, doc_number):
        """
        Validate that a document number matches the expected character
        format for its document type (e.g. numeric-only for CC/TI/RC/MS/AS,
        alphanumeric for CE/PA). Unknown document types are not restricted
        here — validate_document_type already rejects those separately.

        Args:
            doc_type: Document type code
            doc_number: Document number

        Returns:
            bool: True if valid (or if the type has no specific pattern)
        """
        pattern = PatientValidator.PATRONES_NUMERO_DOCUMENTO.get((doc_type or '').upper())
        if not pattern:
            return True
        return bool(re.match(pattern, doc_number or ''))

    @staticmethod
    def validate_country_code(country):
        """
        Validate a country code against the allowed list.

        Args:
            country: Country code

        Returns:
            bool: True if valid
        """
        return country.upper() in PAISES_VALIDOS

    @staticmethod
    def validate_date_format(date_str):
        """
        Validate a date string in YYYY-MM-DD format.

        Args:
            date_str: Date string

        Returns:
            bool: True if the format is valid
        """
        try:
            datetime.strptime(date_str, '%Y-%m-%d')
            return True
        except ValueError:
            return False

    @staticmethod
    def validate_email(email):
        """
        Validate email format.

        Args:
            email: Email address

        Returns:
            bool: True if valid
        """
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))

    @staticmethod
    def validate_phone(phone):
        """
        Validate Colombian phone number format.

        Accepted formats:
        - Mobile phones: 10 digits starting with 3
        - Landlines: 8 digits starting with 6

        Args:
            phone: Phone number

        Returns:
            bool: True if valid
        """
        pattern = r'^[3][0-9]{9}$|^[6][0-9]{7}$'
        return bool(re.match(pattern, phone.replace(' ', '').replace('-', '')))

    @staticmethod
    def validate_phone_digits(phone, min_length=7, max_length=15):
        """
        Validate that a phone number contains only digits, within a
        reasonable overall length (7 to 15 digits, the E.164 range).
        Unlike validate_phone(), this does not enforce the specific
        Colombian mobile/landline pattern — used for the patient's own
        phone and their emergency contact's phone, which may belong to
        another country (e.g. a patient holding a Cédula de extranjería
        or a Pasaporte).

        Args:
            phone: Phone number, digits only, without the country prefix

        Returns:
            bool: True if valid
        """
        if not phone:
            return False
        return bool(re.fullmatch(r'[0-9]{%d,%d}' % (min_length, max_length), phone))

    @staticmethod
    def validate_phone_prefix(prefix):
        """
        Validate an international phone country code: an optional
        leading '+' followed by 1 to 4 digits (e.g. +57, +1, +34).

        Args:
            prefix: Country calling code

        Returns:
            bool: True if valid
        """
        if not prefix:
            return False
        return bool(re.fullmatch(r'\+?[0-9]{1,4}', prefix))

    @staticmethod
    def validate_address(direccion):
        """
        Validate that a residential address has the shape of a real
        address: it must contain at least one letter and one digit
        (every formal Colombian address combines a way type in letters
        — Calle, Carrera, Avenida, Vereda, Kilómetro — with at least one
        number), and only uses the characters typical of an address.

        Args:
            direccion: Address text

        Returns:
            bool: True if valid
        """
        if not direccion:
            return False
        patron = r'^(?=.*[A-Za-zÁÉÍÓÚÑáéíóúñ])(?=.*[0-9])[A-Za-zÁÉÍÓÚÑáéíóúñ0-9°º#().,/\-\s]{5,200}$'
        return bool(re.match(patron, direccion))


class FormValidator:
    """Generic validators for form inputs."""

    @staticmethod
    def validate_required_field(value, field_name):
        """
        Validate that a required field is not empty.

        Args:
            value: Field value
            field_name: Field label used in the error message

        Returns:
            str: Cleaned field value

        Raises:
            ValueError: If the field is empty
        """
        if not value or not value.strip():
            raise ValueError(f"{field_name} es obligatorio")
        return value.strip()

    @staticmethod
    def validate_optional_field(value, validator_func=None):
        """
        Validate an optional field using an optional custom validator.

        Args:
            value: Field value
            validator_func: Optional validation function

        Returns:
            str or None: Cleaned value or None if empty/invalid
        """
        if not value or not value.strip():
            return None

        if validator_func and not validator_func(value.strip()):
            return None

        return value.strip()