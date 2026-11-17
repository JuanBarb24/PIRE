# =============================================================================
# OBSERVATION SERVICE
# -----------------------------------------------------------------------------
# This service manages FHIR Observation resources for file-based biometric
# ingestion workflows, especially those originating from the BioHarness-3.
#
# In the PIRE architecture, this module represents the batch ingestion and
# observation management layer. It is responsible for:
# - validating incoming CSV files
# - detecting the type of physiological signal
# - transforming time-series data into FHIR Observation resources
# - adding basic interpretation metadata
# - sending observations to the FHIR server
# - retrieving, summarizing, grouping, and deleting observations
#
# While the T800 services focus on real-time BLE acquisition, this service
# handles historical or uploaded data processed from CSV files.
# =============================================================================

"""
Servicio para gestionar recursos Observation en servidor FHIR.

Procesa archivos CSV de dispositivos biométricos (BioHarness-3) y crea
observaciones FHIR con detección automática de tipo de medición.

Tipos soportados:
- Frecuencia Cardíaca (LOINC: 8867-4)
- Frecuencia Respiratoria (LOINC: 9279-1)
- Actividad Física (LOINC: 41950-7)
- Postura (LOINC: 8361-8)
"""

import pandas as pd
import numpy as np
import json
import uuid
import os
from datetime import datetime
from config.settings import FHIR_BASE_URL
import requests


class ObservationService:
    """Servicio para operaciones CRUD de observaciones FHIR."""

    # -------------------------------------------------------------------------
    # CLINICAL INTERPRETATION CONFIGURATION FILE
    # -------------------------------------------------------------------------
    # This JSON file stores interpretation ranges used to classify the average
    # value of a measurement into categories such as normal or abnormal.
    # -------------------------------------------------------------------------
    RANGOS_FILE = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "rangos_interpretacion.json"
    )

    @staticmethod
    def load_rangos():
        # ---------------------------------------------------------------------
        # LOAD INTERPRETATION RANGES
        # ---------------------------------------------------------------------
        # Reads interpretation thresholds from a JSON file so they can be
        # reused during observation post-processing.
        # ---------------------------------------------------------------------
        with open(ObservationService.RANGOS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    @staticmethod
    def detectar_tipo_medida(valores):
        # ---------------------------------------------------------------------
        # SIGNAL TYPE DETECTION BY STATISTICAL PROFILE
        # ---------------------------------------------------------------------
        # This method attempts to infer the physiological signal type based on
        # the numeric behavior of the values contained in the CSV.
        #
        # It uses basic descriptive heuristics such as:
        # - range
        # - mean
        # - whether values are integer or decimal
        #
        # This allows the platform to validate that the uploaded file matches
        # the measurement type selected by the user.
        # ---------------------------------------------------------------------
        v = np.array(valores)
        v = v[~np.isnan(v)]
        v2 = v[(v != 0) & (np.abs(v) < 300)]

        if len(v2) == 0:
            return None

        mean = np.mean(v2)
        min_v = np.min(v2)
        max_v = np.max(v2)

        if (30 < mean < 200) and np.all(v2.astype(int) == v2):
            return {
                "fhir_code": "8867-4",
                "display": "Frecuencia Cardíaca",
                "unidad": "beats/min",
                "profile": "http://hl7.org/fhir/StructureDefinition/vitalsigns"
            }

        if (2 < mean < 40) and (np.any(v2 % 1 != 0)):
            return {
                "fhir_code": "9279-1",
                "display": "Frecuencia Respiratoria",
                "unidad": "breaths/min",
                "profile": "http://hl7.org/fhir/StructureDefinition/vitalsigns"
            }

        if (0 <= min_v) and (max_v < 10) and (np.any(v2 % 1 != 0)):
            return {
                "fhir_code": "41950-7",
                "display": "Actividad Física",
                "unidad": "MET",
                "profile": "https://loinc.org/41950-7/"
            }

        if (np.all(v2.astype(int) == v2)) and (min_v >= -90) and (max_v <= 90):
            return {
                "fhir_code": "8361-8",
                "display": "Postura",
                "unidad": "position_code",
                "profile": "http://hl7.org/fhir/StructureDefinition/vitalsigns"
            }

        return None

    @staticmethod
    def calcular_interpretacion(codigo_loinc, mean_val):
        # ---------------------------------------------------------------------
        # CLINICAL INTERPRETATION GENERATION
        # ---------------------------------------------------------------------
        # Computes a basic interpretation label from the average value of the
        # signal using the configured clinical range rules.
        #
        # The output is later included in the FHIR Observation under the
        # interpretation field.
        # ---------------------------------------------------------------------
        rangos = ObservationService.load_rangos()

        if codigo_loinc not in rangos:
            return {
                "code": "N",
                "display": "Normal",
                "text": f"Recorded Measurement (promedio: {mean_val:.2f})"
            }

        config = rangos[codigo_loinc]
        for rango in config["rangos"]:
            if rango["min"] <= mean_val <= rango["max"]:
                return {
                    "code": rango["code"],
                    "display": rango["display"],
                    "text": f"{rango['descripcion']} (average: {mean_val:.2f} {config['unidad']})"
                }

        # El valor no cae dentro de ningun rango: o esta en un hueco entre
        # dos rangos con limites enteros (p. ej. 59.5 lpm entre 0-59 y 60-100)
        # o fuera de todos (p. ej. postura > 90 grados). Antes se devolvia
        # "Normal" por defecto, lo que ocultaba valores anormales y hacia que
        # el indicador de fiabilidad (RF09) no los marcara. Ahora se usa el
        # rango mas cercano; en caso de empate se prefiere el no Normal.
        def _distancia(r):
            # redondeo para que los empates no dependan del error de punto flotante
            return round(min(abs(mean_val - r["min"]), abs(mean_val - r["max"])), 9)
        rango = min(config["rangos"], key=lambda r: (_distancia(r), r["code"] == "N"))
        return {
            "code": rango["code"],
            "display": rango["display"],
            "text": f"{rango['descripcion']} (average: {mean_val:.2f} {config['unidad']})"
        }

    @staticmethod
    def calcular_fiabilidad(codigo_loinc, valores, interpretacion_promedio_code):
        # ---------------------------------------------------------------------
        # INDICADOR DE FIABILIDAD (RF09)
        # ---------------------------------------------------------------------
        # Dr.2 (entrevistas ICWI2026) señaló el riesgo de resultados
        # "falsamente normales": el promedio de una sesión completa puede
        # caer en rango Normal aunque contenga muestras individuales que no
        # lo son (ej. un pico breve de taquicardia durante una sesión de 3
        # minutos del Bioharness-3). Esta función re-clasifica cada muestra
        # individual contra el mismo rango clínico usado para el promedio y
        # señala la discrepancia. Solo aplica cuando el promedio YA dice
        # "Normal": si el promedio mismo es anormal, el clínico ya está
        # alertado por el badge existente y no hace falta una señal extra.
        # ---------------------------------------------------------------------
        if interpretacion_promedio_code != "N" or len(valores) < 2:
            return None

        rangos = ObservationService.load_rangos()
        if codigo_loinc not in rangos:
            return None

        fuera_de_rango = [
            v for v in valores
            if ObservationService.calcular_interpretacion(codigo_loinc, v)["code"] != "N"
        ]
        if not fuera_de_rango:
            return None

        return {
            "alerta": True,
            "detalle": (
                f"{len(fuera_de_rango)} de {len(valores)} muestras individuales de esta "
                f"sesión están fuera del rango normal, aunque el promedio clasifica como Normal."
            ),
        }

    @staticmethod
    def get_mediciones_disponibles():
        # ---------------------------------------------------------------------
        # SUPPORTED BIOHARNESS MEASUREMENTS
        # ---------------------------------------------------------------------
        # Returns the list of measurement types currently supported by the
        # CSV ingestion workflow, including their labels and LOINC codes.
        # ---------------------------------------------------------------------
        return [
            {"value": "actividad", "label": "Physical Activity", "code": "41950-7"},
            {"value": "heart_rate", "label": "Heart Rate","code": "8867-4"},
            {"value": "breath_rate", "label": "Breath Rate", "code": "9279-1"},
            {"value": "postura", "label": "Posture", "code": "8361-8"}
        ]

    @staticmethod
    def validar_csv_estructura(csv_file):
        # ---------------------------------------------------------------------
        # CSV STRUCTURE VALIDATION
        # ---------------------------------------------------------------------
        # Before processing the file in detail, this method checks whether the
        # CSV can be read using one of several possible encodings and separators.
        #
        # This is useful because real device exports often vary in formatting.
        # ---------------------------------------------------------------------
        encoding_options = [
            {"encoding": "utf-16", "sep": "\t"},
            {"encoding": "utf-16-le", "sep": "\t"},
            {"encoding": "latin-1", "sep": "\t"},
            {"encoding": "cp1252", "sep": "\t"},
            {"encoding": "utf-8", "sep": "\t"}
        ]

        for config in encoding_options:
            try:
                df = pd.read_csv(csv_file, skiprows=1, **config)
                if len(df.columns) >= 2:
                    df.columns = ["X", "Y"] + list(df.columns[2:])
                    df["Y"] = pd.to_numeric(df["Y"], errors="coerce")
                    valid_count = df["Y"].notna().sum()
                    if valid_count > 0:
                        return True, f"CSV válido: {valid_count} registros encontrados"
            except Exception:
                continue

        return False, "El archivo no tiene el formato correcto. Debe tener columnas X (timestamp) e Y (valor)"

    @staticmethod
    def procesar_csv(csv_file, patient_id, patient_display, tipo_medicion_seleccionado):
        # ---------------------------------------------------------------------
        # CSV TO FHIR OBSERVATION TRANSFORMATION
        # ---------------------------------------------------------------------
        # This is the core ingestion method for BioHarness CSV files.
        #
        # The workflow is:
        # 1. validate the selected measurement type
        # 2. read the CSV using multiple possible encodings
        # 3. clean numeric values
        # 4. detect the signal type heuristically
        # 5. validate that the detected signal matches the selected one
        # 6. parse timestamps
        # 7. compute sampling interval and average value
        # 8. build a FHIR Observation using valueSampledData
        #
        # The use of Observation with time bounds and sampled data is aligned
        # with FHIR's role as a container for measurements and results. [web:168][web:169]
        # ---------------------------------------------------------------------
        tipo_map = {
            "actividad": "41950-7",
            "heart_rate": "8867-4",
            "breath_rate": "9279-1",
            "postura": "8361-8"
        }

        codigo_esperado = tipo_map.get(tipo_medicion_seleccionado)
        if not codigo_esperado:
            raise Exception("Tipo de medición no válido")

        encoding_options = [
            {"encoding": "utf-16", "sep": "\t"},
            {"encoding": "utf-16-le", "sep": "\t"},
            {"encoding": "latin-1", "sep": "\t"},
            {"encoding": "cp1252", "sep": "\t"},
            {"encoding": "utf-8", "sep": "\t"},
            {"encoding": "utf-16", "sep": ","},
            {"encoding": "latin-1", "sep": ","},
            {"encoding": "utf-8", "sep": ","}
        ]

        df = None
        for config in encoding_options:
            try:
                df = pd.read_csv(csv_file, skiprows=1, **config)
                break
            except Exception:
                continue

        if df is None or len(df.columns) < 2:
            raise Exception("No se pudo leer el archivo CSV correctamente")

        df.columns = ["timestamp", "Y"] + list(df.columns[2:])
        df["Y"] = pd.to_numeric(df["Y"], errors="coerce")
        df = df[df["Y"].notna()]

        if len(df) == 0:
            raise Exception("No se encontraron datos válidos en el CSV")

        valores_deteccion = df["Y"].values[:30]
        info_tipo = ObservationService.detectar_tipo_medida(valores_deteccion)
        if info_tipo is None:
            raise Exception("No se reconoce el tipo de señal en este archivo")

        if info_tipo["fhir_code"] != codigo_esperado:
            raise Exception(
                f"El CSV contiene datos de '{info_tipo['display']}' pero seleccionó "
                f"'{tipo_medicion_seleccionado}'. Por favor verifique el archivo."
            )

        # ---------------------------------------------------------------------
        # TIMESTAMP NORMALIZATION
        # ---------------------------------------------------------------------
        # Device-exported timestamps may come in different string formats.
        # This block attempts multiple formats before falling back to automatic
        # parsing or, in the worst case, a synthetic time sequence.
        # ---------------------------------------------------------------------
        timestamp_formats = [
            "%d/%b/%Y %I:%M:%S.%f %p",
            "%d/%b/%Y %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S.%f",
            "%d/%m/%Y %H:%M:%S",
            "%Y-%m-%d %H:%M:%S"
        ]

        timestamp_converted = False
        for fmt in timestamp_formats:
            try:
                df["timestamp"] = pd.to_datetime(df["timestamp"], format=fmt)
                timestamp_converted = True
                break
            except Exception:
                continue

        if not timestamp_converted:
            try:
                df["timestamp"] = pd.to_datetime(df["timestamp"])
            except Exception:
                df["timestamp"] = pd.date_range(
                    start="2025-09-22 16:57:27",
                    periods=len(df),
                    freq="2.5S"
                )

        df = df.sort_values("timestamp").reset_index(drop=True)

        if len(df) > 1:
            time_diffs = df["timestamp"].diff().dropna()
            avg_interval = time_diffs.mean().total_seconds() * 1000
        else:
            avg_interval = 2500

        # ---------------------------------------------------------------------
        # SIGNAL SUMMARIZATION AND INTERPRETATION
        # ---------------------------------------------------------------------
        # The raw sampled series is serialized into a space-separated string
        # for FHIR valueSampledData, and an average is computed to generate a
        # basic interpretation label.
        # ---------------------------------------------------------------------
        fhir_data = " ".join(df["Y"].astype(str))
        mean_val = df["Y"].mean()
        interpretacion = ObservationService.calcular_interpretacion(codigo_esperado, mean_val)

        # ---------------------------------------------------------------------
        # FHIR OBSERVATION CONSTRUCTION
        # ---------------------------------------------------------------------
        # This Observation uses:
        # - LOINC coding to identify the signal
        # - subject to link the resource to the patient
        # - effectivePeriod to represent the measurement interval
        # - valueSampledData to preserve the time-series payload
        # - interpretation for a simple clinical assessment
        #
        # Observation is the standard FHIR resource for measurements, including
        # vital signs and device outputs. [web:168][web:169][web:170]
        # ---------------------------------------------------------------------
        observation = {
            "resourceType": "Observation",
            "id": str(uuid.uuid4()),
            "meta": {"profile": [info_tipo["profile"]]},
            "status": "final",
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                    "code": "vital-signs",
                    "display": "Vital Signs"
                }]
            }],
            "code": {
                "coding": [{
                    "system": "http://loinc.org",
                    "code": info_tipo["fhir_code"],
                    "display": info_tipo["display"]
                }]
            },
            "subject": {
                "reference": f"Patient/{patient_id}",
                "display": patient_display
            },
            "effectivePeriod": {
                "start": df["timestamp"].min().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                "end": df["timestamp"].max().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            },
            "issued": datetime.now().strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "device": {"display": "Zephyr Bioharness-3"},
            "valueSampledData": {
                "origin": {
                    "value": 0,
                    "unit": info_tipo["unidad"],
                    "system": "http://unitsofmeasure.org",
                    "code": "/" + info_tipo["unidad"].split("/")[1] if "/" in info_tipo["unidad"] else info_tipo["unidad"]
                },
                "period": float(avg_interval),
                "factor": 1.0,
                "lowerLimit": float(df["Y"].min()),
                "upperLimit": float(df["Y"].max()),
                "dimensions": 1,
                "data": fhir_data
            },
            "interpretation": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation",
                    "code": interpretacion["code"],
                    "display": interpretacion["display"]
                }],
                "text": interpretacion["text"]
            }]
        }

        return observation

    @staticmethod
    def create_observation(observation_data):
        # ---------------------------------------------------------------------
        # FHIR OBSERVATION PERSISTENCE
        # ---------------------------------------------------------------------
        # Sends the generated Observation resource to the configured FHIR server
        # using an HTTP POST request.
        # ---------------------------------------------------------------------
        url = f"{FHIR_BASE_URL}/Observation"
        headers = {"Content-Type": "application/fhir+json"}
        response = requests.post(url, headers=headers, json=observation_data)

        if response.status_code in [200, 201]:
            return response.json()

        raise Exception(f"Error creating observations: {response.status_code} - {response.text}")

    @staticmethod
    def get_observations_by_patient(patient_id):
        url = f"{FHIR_BASE_URL}/Observation?subject=Patient/{patient_id}&_count=1000"
        response = requests.get(url)

        if response.status_code == 200:
            bundle = response.json()
            observations = [entry["resource"] for entry in bundle.get("entry", [])]

            def sort_key(obs):
                return (
                    obs.get("issued")
                    or obs.get("effectiveDateTime")
                    or obs.get("effectivePeriod", {}).get("start", "")
                )

            observations.sort(key=sort_key, reverse=True)
            return observations

        raise Exception(f"Error obtaining observations: {response.status_code} - {response.text}")

    @staticmethod
    def get_observation_by_id(observation_id):
        # ---------------------------------------------------------------------
        # SINGLE OBSERVATION RETRIEVAL
        # ---------------------------------------------------------------------
        # Retrieves a specific Observation resource by its FHIR identifier.
        # ---------------------------------------------------------------------
        url = f"{FHIR_BASE_URL}/Observation/{observation_id}"
        response = requests.get(url)

        if response.status_code == 200:
            return response.json()

        raise Exception(f"Error obtaining observations: {response.status_code}")

    @staticmethod
    def group_observations_by_date(observations):
        # ---------------------------------------------------------------------
        # GROUPING FOR UI PRESENTATION
        # ---------------------------------------------------------------------
        # Groups observations by issue date so the frontend can display them
        # as time-based batches in a more readable way.
        # ---------------------------------------------------------------------
        from collections import defaultdict

        groups = defaultdict(list)

        for obs in observations:
            issued = obs.get("issued", "")
            if issued:
                date_only = issued.split("T")[0]
                groups[date_only].append(obs)

        sorted_groups = sorted(groups.items(), key=lambda x: x[0], reverse=True)
        return sorted_groups

    @staticmethod
    def _get_code_info(observation):
        # ---------------------------------------------------------------------
        # CODE EXTRACTION HELPER
        # ---------------------------------------------------------------------
        # Extracts the first coding entry, if present, to simplify summary
        # generation and display formatting.
        # ---------------------------------------------------------------------
        code = observation.get("code", {})
        coding = code.get("coding", [])

        if coding:
            return {
                "code": coding[0].get("code", ""),
                "display": coding[0].get("display", code.get("text", "Sin descripción"))
            }

        return {
            "code": "",
            "display": code.get("text", "Sin descripción")
        }

    @staticmethod
    def _format_component_summary(observation):
        # ---------------------------------------------------------------------
        # COMPONENT-BASED SUMMARY FORMATTER
        # ---------------------------------------------------------------------
        # Generates a compact human-readable summary for observations that use
        # components instead of a single value.
        #
        # It includes special handling for the vital signs panel, extracting
        # heart rate, SpO2, and blood pressure into a concise string.
        # ---------------------------------------------------------------------
        components = observation.get("component", [])
        if not components:
            return "", ""

        code_info = ObservationService._get_code_info(observation)
        code_value = code_info["code"]

        if code_value == "85353-1":
            hr = spo2 = sys = dia = None

            for comp in components:
                comp_coding = comp.get("code", {}).get("coding", [])
                comp_code = comp_coding[0].get("code", "") if comp_coding else ""

                value_quantity = comp.get("valueQuantity", {})
                value = value_quantity.get("value")

                if comp_code == "8867-4":
                    hr = value
                elif comp_code == "59408-5":
                    spo2 = value
                elif comp_code == "8480-6":
                    sys = value
                elif comp_code == "8462-4":
                    dia = value

            parts = []
            if hr is not None:
                parts.append(f"HR: {hr} bpm")
            if spo2 is not None:
                parts.append(f"SpO2: {spo2}%")
            if sys is not None and dia is not None:
                parts.append(f"BP: {sys}/{dia} mmHg")

            return " | ".join(parts), ""

        parts = []
        for comp in components:
            label = (
                comp.get("code", {}).get("text")
                or (
                    comp.get("code", {}).get("coding", [{}])[0].get("display", "Componente")
                    if comp.get("code", {}).get("coding")
                    else "Componente"
                )
            )

            if "valueQuantity" in comp:
                q = comp["valueQuantity"]
                value = q.get("value", "")
                unit = q.get("unit", "")
                parts.append(f"{label}: {value} {unit}".strip())
            elif "valueString" in comp:
                parts.append(f"{label}: {comp['valueString']}")

        return " | ".join(parts), ""

    @staticmethod
    def extract_observation_summary(observation):
        # ---------------------------------------------------------------------
        # OBSERVATION SUMMARY EXTRACTION
        # ---------------------------------------------------------------------
        # Converts a full Observation resource into a smaller summary object for
        # UI tables and listing views.
        #
        # The method supports:
        # - valueSampledData observations
        # - single quantity observations
        # - component-based observations
        # ---------------------------------------------------------------------
        code_info = ObservationService._get_code_info(observation)
        code_display = code_info["display"]
        code_value = code_info["code"]

        avg_value = ""
        unit = ""
        values = None

        if "valueSampledData" in observation:
            data_str = observation["valueSampledData"].get("data", "").strip()
            if data_str:
                values = [float(v) for v in data_str.split()]
                if values:
                    avg_value = round(sum(values) / len(values), 2)
                    unit = observation["valueSampledData"].get("origin", {}).get("unit", "")

        elif "valueQuantity" in observation:
            value_quantity = observation["valueQuantity"]
            value = value_quantity.get("value", "")
            avg_value = round(float(value), 2) if value != "" else ""
            unit = value_quantity.get("unit", "")

        elif "component" in observation:
            avg_value, unit = ObservationService._format_component_summary(observation)

        interpretation_code = "N"
        interpretation_display = "Normal"
        if "interpretation" in observation and observation["interpretation"]:
            coding = observation["interpretation"][0].get("coding", [])
            if coding:
                interpretation_code = coding[0].get("code", "N")
                interpretation_display = coding[0].get("display", "Normal")

        fiabilidad = None
        if values:
            fiabilidad = ObservationService.calcular_fiabilidad(
                code_value, values, interpretation_code)

        start_time = observation.get("effectivePeriod", {}).get("start", "")
        end_time = observation.get("effectivePeriod", {}).get("end", "")

        if not start_time and observation.get("effectiveDateTime"):
            start_time = observation.get("effectiveDateTime", "")

        if not end_time and observation.get("effectiveDateTime"):
            end_time = observation.get("effectiveDateTime", "")

        return {
            "id": observation.get("id", ""),
            "type": code_display,
            "code": code_value,
            "value": avg_value,
            "unit": unit,
            "interpretation_code": interpretation_code,
            "interpretation_display": interpretation_display,
            "fiabilidad": fiabilidad,
            "start_time": start_time,
            "end_time": end_time,
            "issued": observation.get("issued", "")
        }

    @staticmethod
    def build_trend_series(observations):
        # ---------------------------------------------------------------------
        # TREND DATA FOR THE OBSERVATIONS-OVER-TIME CHART
        # ---------------------------------------------------------------------
        # Groups a patient's observations by LOINC code (signal type) so the
        # UI can plot how each one evolved over time. Requested directly by
        # PC3 in the interviews ("gráficas de tendencia"), alongside the
        # color-coded interpretation badges and the alphanumeric record list
        # that already existed.
        #
        # Solo se grafican observaciones con valueSampledData (una serie de
        # tiempo real con multiples muestras, como las que produce el
        # Bioharness-3). El T800 Ultra 2 sube una lectura suelta por
        # Observation (valueQuantity) — a veces varias por segundo durante
        # una captura en vivo — y encadenar esas lecturas casi instantaneas
        # como si fueran una tendencia no representa nada clinico, solo
        # ruido. El criterio es por CAPACIDAD del dato (¿esta Observation
        # trae una serie de muestras?), no por nombre de dispositivo — así
        # cualquier dispositivo futuro que tambien produzca
        # valueSampledData entra automaticamente, sin tocar este codigo.
        #
        # Cada Observation-SampledData representa UNA sesion de monitoreo
        # completa (ej. 78 muestras del Bioharness-3 a lo largo de 3
        # minutos), no un solo punto — asi que se expande cada muestra de
        # 'data' a su propio punto de la grafica, con su instante
        # interpolado entre effectivePeriod.start y .end (FHIR no guarda un
        # timestamp individual por muestra, solo el intervalo promedio en
        # 'period', asi que interpolar linealmente sobre el rango real es
        # mas fiel que asumirlo constante). Reducir la sesion a un solo
        # promedio (como hacia la primera version de esta funcion) perdia
        # toda la variacion real capturada durante la sesion — el usuario
        # lo detecto al crear una observacion real y ver un solo punto en
        # vez de la curva completa.
        # ---------------------------------------------------------------------
        from collections import defaultdict
        from datetime import datetime as _dt

        def _parse_iso(value):
            if not value:
                return None
            try:
                return _dt.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                return None

        by_code = defaultdict(list)
        for obs in observations:
            sampled = obs.get("valueSampledData")
            if not sampled:
                continue  # lectura suelta (ej. T800), no una serie de muestras

            data_str = (sampled.get("data") or "").strip()
            if not data_str:
                continue
            try:
                values = [float(v) for v in data_str.split()]
            except ValueError:
                continue
            if not values:
                continue

            start_dt = _parse_iso(obs.get("effectivePeriod", {}).get("start", ""))
            if start_dt is None:
                continue  # sin instante de inicio, no se puede ubicar en el tiempo
            end_dt = _parse_iso(obs.get("effectivePeriod", {}).get("end", ""))
            if end_dt is None or end_dt <= start_dt:
                end_dt = start_dt  # sesion sin duracion util conocida: todas las muestras al mismo instante

            code_info = ObservationService._get_code_info(obs)
            unit = sampled.get("origin", {}).get("unit", "")

            # Cada muestra se clasifica CONTRA SU PROPIO VALOR, no con la
            # etiqueta del promedio de toda la sesion — de lo contrario un
            # pico real (ej. taquicardia breve) queda pintado en verde solo
            # porque el promedio de la sesion cae en rango normal (el mismo
            # problema de "falsamente normal" que motiva el indicador de
            # fiabilidad, ver calcular_fiabilidad()).
            n = len(values)
            span = (end_dt - start_dt) if n > 1 else None
            for i, value in enumerate(values):
                sample_dt = start_dt if not span else start_dt + span * (i / (n - 1))
                punto_interpretacion = ObservationService.calcular_interpretacion(
                    code_info["code"], value)
                by_code[code_info["code"]].append({
                    "date": sample_dt.isoformat().replace("+00:00", "Z"),
                    "value": value,
                    "interpretation_code": punto_interpretacion["code"],
                    "interpretation_display": punto_interpretacion["display"],
                    "type": code_info["display"],
                    "unit": unit,
                })

        series = []
        for code, points in by_code.items():
            points_sorted = sorted(points, key=lambda p: p["date"])
            series.append({
                "code": code,
                "type": points_sorted[0]["type"],
                "unit": points_sorted[0]["unit"],
                "points": [
                    {
                        "date": p["date"],
                        "value": p["value"],
                        "interpretation_code": p["interpretation_code"],
                        "interpretation_display": p["interpretation_display"],
                    }
                    for p in points_sorted
                ],
            })

        series.sort(key=lambda s: s["type"])
        return series

    @staticmethod
    def delete_observation(observation_id):
        # ---------------------------------------------------------------------
        # OBSERVATION DELETION
        # ---------------------------------------------------------------------
        # Deletes an Observation resource from the FHIR server.
        # ---------------------------------------------------------------------
        url = f"{FHIR_BASE_URL}/Observation/{observation_id}"
        response = requests.delete(url)

        if response.status_code in [200, 204]:
            return True

        raise Exception(f"Error al eliminar observación: {response.status_code}")
