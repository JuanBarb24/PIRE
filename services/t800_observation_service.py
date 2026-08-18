# =============================================================================
# T800 FHIR OBSERVATION SERVICE
# -----------------------------------------------------------------------------
# This service is responsible for transforming T800 Ultra 2 measurements into
# FHIR Observation resources and sending them to the configured FHIR server.
#
# In architectural terms, this file represents the semantic interoperability
# layer between device-generated measurements and standardized clinical data.
#
# Its responsibilities include:
# - generating timestamps in FHIR-compatible ISO format
# - building reusable base Observation structures
# - mapping T800 measurements to LOINC-coded observations
# - assigning UCUM units for quantitative values
# - enriching resources with clinical context such as notes, method, and body site
# - submitting the final resource to the FHIR server
# - logging latency metrics for end-to-end performance analysis
# =============================================================================

import requests
import time
from datetime import datetime
from config.settings import FHIR_BASE_URL


class T800ObservationService:
    """Service for T800 Ultra2 FHIR Observation creation."""

    # -------------------------------------------------------------------------
    # TIMESTAMP GENERATION
    # -------------------------------------------------------------------------
    # This helper creates UTC timestamps in the ISO 8601 format commonly used
    # by FHIR for temporal elements such as effectiveDateTime and issued.
    # -------------------------------------------------------------------------
    @staticmethod
    def now_iso():
        return datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'

    # -------------------------------------------------------------------------
    # BASE OBSERVATION BUILDER
    # -------------------------------------------------------------------------
    # This method builds the common FHIR Observation skeleton shared by all
    # T800 measurements.
    #
    # It centralizes the core metadata of the resource:
    # - resource type
    # - status
    # - category
    # - observation code
    # - patient reference
    # - effective and issued timestamps
    # - device display metadata
    #
    # This helps keep downstream builders consistent and avoids duplication.
    # -------------------------------------------------------------------------
    @staticmethod
    def _base_observation(
        patient_id,
        patient_display,
        device_display,
        category_code,
        category_display,
        code,
        effective_dt=None,
        issued_dt=None
    ):
        effective_dt = effective_dt or T800ObservationService.now_iso()
        issued_dt = issued_dt or effective_dt

        return {
            "resourceType": "Observation",
            "status": "final",
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                    "code": category_code,
                    "display": category_display
                }]
            }],
            "code": code,
            "subject": {
                "reference": f"Patient/{patient_id}",
                "display": patient_display
            },
            "effectiveDateTime": effective_dt,
            "issued": issued_dt,
            "device": {
                "display": device_display
            }
        }

    # -------------------------------------------------------------------------
    # COMMON CLINICAL CONTEXT ENRICHMENT
    # -------------------------------------------------------------------------
    # This helper adds optional context fields that may accompany the
    # measurement:
    # - notes
    # - measurement method
    # - body site
    #
    # These fields improve clinical interpretability without changing the core
    # quantitative structure of the Observation.
    # -------------------------------------------------------------------------
    @staticmethod
    def _apply_common_fields(observation, notes=None, method=None, body_site=None):
        if notes:
            observation["note"] = [{"text": notes}]

        if method:
            observation["method"] = {"text": method}

        if body_site:
            observation["bodySite"] = {"text": body_site}

        return observation

    # -------------------------------------------------------------------------
    # SINGLE QUANTITY OBSERVATION BUILDER
    # -------------------------------------------------------------------------
    # This builder creates a standard vital-sign Observation with a single
    # quantitative value using:
    # - a LOINC code for semantic identification
    # - a UCUM code for unit normalization
    #
    # This is suitable for measurements such as ECG-derived heart rate.
    # -------------------------------------------------------------------------
    @staticmethod
    def build_quantity_observation(
        patient_id,
        patient_display,
        device_display,
        loinc_code,
        loinc_display,
        value,
        unit,
        ucum_code,
        notes=None,
        method=None,
        body_site=None,
        effective_dt=None,
        issued_dt=None
    ):
        observation = T800ObservationService._base_observation(
            patient_id=patient_id,
            patient_display=patient_display,
            device_display=device_display,
            category_code="vital-signs",
            category_display="Vital Signs",
            code={
                "coding": [{
                    "system": "http://loinc.org",
                    "code": loinc_code,
                    "display": loinc_display
                }]
            },
            effective_dt=effective_dt,
            issued_dt=issued_dt
        )

        observation["valueQuantity"] = {
            "value": float(value),
            "unit": unit,
            "system": "http://unitsofmeasure.org",
            "code": ucum_code
        }

        return T800ObservationService._apply_common_fields(
            observation,
            notes=notes,
            method=method,
            body_site=body_site
        )

    # -------------------------------------------------------------------------
    # COMBINED VITAL SIGNS PANEL BUILDER
    # -------------------------------------------------------------------------
    # This builder creates a panel-style Observation that groups several
    # related measurements under one parent resource using the component
    # structure.
    #
    # In this case, the resource includes:
    # - heart rate
    # - oxygen saturation
    # - systolic blood pressure
    # - diastolic blood pressure
    #
    # This design is aligned with the idea of representing multiple wearable
    # measurements inside a semantically organized FHIR Observation.
    # -------------------------------------------------------------------------
    @staticmethod
    def build_combined_vitals_observation(
        patient_id,
        patient_display,
        device_display,
        hr_bpm,
        spo2_percent,
        systolic,
        diastolic,
        notes=None,
        method=None,
        body_site=None,
        effective_dt=None,
        issued_dt=None
    ):
        observation = T800ObservationService._base_observation(
            patient_id=patient_id,
            patient_display=patient_display,
            device_display=device_display,
            category_code="vital-signs",
            category_display="Vital Signs",
            code={
                "coding": [{
                    "system": "http://loinc.org",
                    "code": "85353-1",
                    "display": "Vital signs panel"
                }],
                "text": "T800 combined vital signs"
            },
            effective_dt=effective_dt,
            issued_dt=issued_dt
        )

        observation["component"] = [
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8867-4",
                        "display": "Heart rate"
                    }]
                },
                "valueQuantity": {
                    "value": float(hr_bpm),
                    "unit": "bpm",
                    "system": "http://unitsofmeasure.org",
                    "code": "/min"
                }
            },
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "59408-5",
                        "display": "Oxygen saturation"
                    }]
                },
                "valueQuantity": {
                    "value": float(spo2_percent),
                    "unit": "%",
                    "system": "http://unitsofmeasure.org",
                    "code": "%"
                }
            },
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8480-6",
                        "display": "Systolic blood pressure"
                    }]
                },
                "valueQuantity": {
                    "value": float(systolic),
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]"
                }
            },
            {
                "code": {
                    "coding": [{
                        "system": "http://loinc.org",
                        "code": "8462-4",
                        "display": "Diastolic blood pressure"
                    }]
                },
                "valueQuantity": {
                    "value": float(diastolic),
                    "unit": "mmHg",
                    "system": "http://unitsofmeasure.org",
                    "code": "mm[Hg]"
                }
            }
        ]

        return T800ObservationService._apply_common_fields(
            observation,
            notes=notes,
            method=method,
            body_site=body_site
        )

    # -------------------------------------------------------------------------
    # RUNNING SESSION SUMMARY BUILDER
    # -------------------------------------------------------------------------
    # This builder generates an Observation for manually entered exercise data.
    #
    # Instead of a single value, it stores multiple activity-related elements
    # as components, including:
    # - running time
    # - average heart rate
    # - heart rate range
    # - calories
    # - distance
    # - step count
    #
    # This supports use cases where the device provides a session summary rather
    # than a single real-time physiological measurement.
    # -------------------------------------------------------------------------
    @staticmethod
    def build_running_manual_observation(
        patient_id,
        patient_display,
        device_display,
        payload,
        notes=None,
        method=None,
        body_site=None,
        effective_dt=None,
        issued_dt=None
    ):
        observation = T800ObservationService._base_observation(
            patient_id=patient_id,
            patient_display=patient_display,
            device_display=device_display,
            category_code="activity",
            category_display="Activity",
            code={
                "text": "Running session summary"
            },
            effective_dt=effective_dt,
            issued_dt=issued_dt
        )

        observation["component"] = []

        component_map = [
            ("Running time", "running_time", "min", "quantity", "min"),
            ("Average heart rate", "avg_hr_bpm", "bpm", "quantity", "/min"),
            ("Heart rate range", "hr_range", None, "string", None),
            ("Calories", "calories_kcal", "kcal", "quantity", "kcal"),
            ("Distance", "distance_km", "km", "quantity", "km"),
            ("Steps", "steps_total", "steps", "quantity", "{steps}")
        ]

        for label, key, unit, value_type, ucum_code in component_map:
            value = payload.get(key)
            if value in [None, ""]:
                continue

            component = {
                "code": {
                    "text": label
                }
            }

            if value_type == "quantity":
                component["valueQuantity"] = {
                    "value": float(value),
                    "unit": unit,
                    "system": "http://unitsofmeasure.org",
                    "code": ucum_code
                }
            else:
                component["valueString"] = str(value)

            observation["component"].append(component)

        return T800ObservationService._apply_common_fields(
            observation,
            notes=notes,
            method=method,
            body_site=body_site
        )

    # -------------------------------------------------------------------------
    # FHIR OBSERVATION SUBMISSION
    # -------------------------------------------------------------------------
    # This method sends the generated Observation resource to the configured
    # FHIR server using an HTTP POST request.
    #
    # In addition to persistence, this method logs detailed performance metrics,
    # including:
    # - FHIR POST start time
    # - FHIR POST end time
    # - server latency
    # - end-to-end latency from BLE reception to persistence
    #
    # This makes the service useful not only for interoperability but also for
    # experimental evaluation and system performance analysis.
    # -------------------------------------------------------------------------
    @staticmethod
    def create_observation(
        observation_data,
        metrics_logger=None,
        sample_id=None,
        signal_type=None,
        ble_received_ts=None,
        ui_ready_ts=None,
        session_id=None,
        scenario=None
    ):
        url = f"{FHIR_BASE_URL}/Observation"
        headers = {"Content-Type": "application/fhir+json"}

        if "issued" not in observation_data:
            observation_data["issued"] = T800ObservationService.now_iso()

        post_start_ts = time.time()

        if metrics_logger:
            metrics_logger.log(
                "fhir_post_start",
                sample_id=sample_id,
                signal_type=signal_type,
                session_id=session_id,
                scenario=scenario,
                ble_received_ts=ble_received_ts,
                ui_ready_ts=ui_ready_ts,
                post_start_ts=post_start_ts,
                url=url
            )

        try:
            response = requests.post(
                url,
                headers=headers,
                json=observation_data,
                timeout=15
            )
            post_end_ts = time.time()

            if response.status_code in [200, 201]:
                body = response.json()

                if metrics_logger:
                    metrics_logger.log(
                        "fhir_post_end",
                        sample_id=sample_id,
                        signal_type=signal_type,
                        session_id=session_id,
                        scenario=scenario,
                        ble_received_ts=ble_received_ts,
                        ui_ready_ts=ui_ready_ts,
                        post_start_ts=post_start_ts,
                        post_end_ts=post_end_ts,
                        fhir_latency_ms=round((post_end_ts - post_start_ts) * 1000, 3),
                        end_to_end_latency_ms=round((post_end_ts - ble_received_ts) * 1000, 3) if ble_received_ts else None,
                        http_status=response.status_code,
                        fhir_resource_id=body.get("id")
                    )

                return body

            if metrics_logger:
                metrics_logger.log(
                    "fhir_post_error",
                    sample_id=sample_id,
                    signal_type=signal_type,
                    session_id=session_id,
                    scenario=scenario,
                    ble_received_ts=ble_received_ts,
                    ui_ready_ts=ui_ready_ts,
                    post_start_ts=post_start_ts,
                    post_end_ts=post_end_ts,
                    fhir_latency_ms=round((post_end_ts - post_start_ts) * 1000, 3),
                    end_to_end_latency_ms=round((post_end_ts - ble_received_ts) * 1000, 3) if ble_received_ts else None,
                    http_status=response.status_code,
                    response_text=response.text
                )

            raise Exception(
                f"Error creating observation: {response.status_code} - {response.text}"
            )

        except Exception as e:
            post_end_ts = time.time()

            if metrics_logger:
                metrics_logger.log(
                    "fhir_post_exception",
                    sample_id=sample_id,
                    signal_type=signal_type,
                    session_id=session_id,
                    scenario=scenario,
                    ble_received_ts=ble_received_ts,
                    ui_ready_ts=ui_ready_ts,
                    post_start_ts=post_start_ts,
                    post_end_ts=post_end_ts,
                    fhir_latency_ms=round((post_end_ts - post_start_ts) * 1000, 3),
                    end_to_end_latency_ms=round((post_end_ts - ble_received_ts) * 1000, 3) if ble_received_ts else None,
                    error=str(e)
                )
            raise