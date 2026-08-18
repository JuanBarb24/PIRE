import time
import uuid
import requests
from metrics_logger import MetricsLogger

def post_observation_with_metrics(
    fhir_base_url,
    observation_payload,
    logger: MetricsLogger,
    sample_id: str,
    signal_type: str,
    ble_received_ts: float,
    timeout=15
):
    url = f"{fhir_base_url.rstrip('/')}/Observation"
    t_post_start = time.time()

    logger.log(
        "fhir_post_start",
        sample_id=sample_id,
        signal_type=signal_type,
        ble_received_ts=ble_received_ts,
        http_url=url
    )

    try:
        response = requests.post(
            url,
            json=observation_payload,
            headers={"Content-Type": "application/fhir+json"},
            timeout=timeout
        )
        t_post_end = time.time()

        resource_id = None
        try:
            body = response.json()
            resource_id = body.get("id")
        except Exception:
            body = None

        logger.log(
            "fhir_post_end",
            sample_id=sample_id,
            signal_type=signal_type,
            ble_received_ts=ble_received_ts,
            t_post_start=t_post_start,
            t_post_end=t_post_end,
            http_status=response.status_code,
            ok=response.ok,
            fhir_resource_id=resource_id,
            response_body=body
        )

        response.raise_for_status()
        return response.json()

    except Exception as e:
        t_post_end = time.time()
        logger.log(
            "fhir_post_error",
            sample_id=sample_id,
            signal_type=signal_type,
            ble_received_ts=ble_received_ts,
            t_post_start=t_post_start,
            t_post_end=t_post_end,
            error=str(e)
        )
        raise