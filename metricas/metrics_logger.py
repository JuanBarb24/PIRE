import os
import json
import time
import uuid
from datetime import datetime, timezone


def now_ts():
    return time.time()


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def new_session_id(prefix="stable"):
    return f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"


class MetricsLogger:
    def __init__(self, session_id, scenario="stable_connection", base_dir="metrics_logs"):
        self.session_id = session_id
        self.scenario = scenario
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.path = os.path.join(self.base_dir, f"{self.session_id}.jsonl")

    def log(self, event_type, **data):
        row = {
            "ts": now_ts(),
            "ts_iso": now_iso(),
            "session_id": self.session_id,
            "scenario": self.scenario,
            "event_type": event_type,
            **data
        }
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")