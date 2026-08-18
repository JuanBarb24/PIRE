import os
import json
import math
import statistics as stats
from collections import defaultdict
from datetime import datetime
import csv

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")

def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    return rows

def pearson(x, y):
    if len(x) < 2 or len(y) < 2:
        return None
    mx = sum(x) / len(x)
    my = sum(y) / len(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    denx = math.sqrt(sum((a - mx) ** 2 for a in x))
    deny = math.sqrt(sum((b - my) ** 2 for b in y))
    if denx == 0 or deny == 0:
        return None
    return num / (denx * deny)

def mae(x, y):
    return sum(abs(a - b) for a, b in zip(x, y)) / len(x) if x else None

def rmse(x, y):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(x, y)) / len(x)) if x else None

def parse_official_csv(path):
    data = defaultdict(list)
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            data[row["signal_type"]].append({
                "timestamp_iso": row["timestamp_iso"],
                "value": float(row["value"])
            })
    return data

def nearest_match(interface_series, official_series):
    pairs = []
    for a in interface_series:
        if not official_series:
            continue
        closest = min(
            official_series,
            key=lambda b: abs(
                datetime.fromisoformat(a["timestamp_iso"].replace("Z", "+00:00")).timestamp()
                - datetime.fromisoformat(b["timestamp_iso"].replace("Z", "+00:00")).timestamp()
            )
        )
        pairs.append((a["value"], closest["value"]))
    return pairs

def analyze_session(jsonl_path, expected_hz=None, official_csv=None):
    rows = load_jsonl(jsonl_path)

    ble_rx = {}
    latencies = []
    signal_times = defaultdict(list)
    errors = 0
    disconnects = 0
    recoveries = []

    interface_values = defaultdict(list)

    for r in rows:
        et = r["event_type"]

        if et == "ble_packet_rx":
            ble_rx[r["sample_id"]] = r["ts"]
            signal_times[r.get("signal_type", "unknown")].append(r["ts"])

        elif et == "decode_ok":
            decoded = r.get("decoded", {})
            signal_type = r.get("signal_type", "unknown")
            value = decoded.get("value")
            if value is not None:
                interface_values[signal_type].append({
                    "timestamp_iso": r["ts_iso"],
                    "value": float(value)
                })

        elif et == "fhir_post_end" and r.get("ok") and r["sample_id"] in ble_rx:
            latencies.append(r["t_post_end"] - ble_rx[r["sample_id"]])

        elif et in ("sample_error", "fhir_post_error"):
            errors += 1

        elif et == "ble_disconnect":
            disconnects += 1

        elif et == "ble_recovered_first_valid_sample":
            recoveries.append(r["recovery_seconds"])

    print(f"\n=== {os.path.basename(jsonl_path)} ===")

    if latencies:
        print("Latencia E2E")
        print(f"  n={len(latencies)}")
        print(f"  mean={stats.mean(latencies):.4f}s")
        print(f"  median={stats.median(latencies):.4f}s")
        if len(latencies) >= 20:
            print(f"  p95={sorted(latencies)[int(len(latencies)*0.95)-1]:.4f}s")

    print("\nFrecuencia efectiva")
    for signal_type, ts_list in signal_times.items():
        if len(ts_list) >= 2:
            duration = max(ts_list) - min(ts_list)
            eff_hz = len(ts_list) / duration if duration > 0 else 0
            print(f"  {signal_type}: {eff_hz:.4f} Hz")
            if expected_hz and signal_type in expected_hz:
                exp_hz = expected_hz[signal_type]
                err = abs(eff_hz - exp_hz) / exp_hz * 100 if exp_hz else None
                print(f"    esperada={exp_hz:.4f} Hz | error={err:.2f}%")

    total_packets = sum(len(v) for v in signal_times.values())
    loss_pct = (errors / total_packets * 100) if total_packets else 0
    print(f"\nErrores/Pérdida observable: {loss_pct:.2f}%")

    if recoveries:
        print("\nRecuperación BLE")
        print(f"  reconexiones={len(recoveries)}")
        print(f"  mean={stats.mean(recoveries):.4f}s")
        print(f"  median={stats.median(recoveries):.4f}s")

    if official_csv:
        official = parse_official_csv(official_csv)
        print("\nCorrelación con app oficial")
        for signal_type, series in interface_values.items():
            if signal_type not in official:
                continue
            pairs = nearest_match(series, official[signal_type])
            x = [a for a, b in pairs]
            y = [b for a, b in pairs]
            if x and y:
                print(f"  {signal_type}:")
                print(f"    n={len(x)}")
                print(f"    pearson={pearson(x, y)}")
                print(f"    MAE={mae(x, y)}")
                print(f"    RMSE={rmse(x, y)}")

if __name__ == "__main__":
    expected = {
        "heart_rate": 0.2,
        "steps": 0.2,
        "vitals": 0.2,
        "activity_stream": 0.2,
        "ecg": 1.0
    }

    path = os.path.join(LOG_DIR, "stable_connection_001.jsonl")
    official_csv = os.path.join(os.path.dirname(__file__), "official_app_template.csv")
    analyze_session(path, expected_hz=expected, official_csv=official_csv)