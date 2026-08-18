class MetricsState:
    def __init__(self):
        self.expected_seq = {}
        self.last_valid_value_ts = {}
        self.disconnect_started_at = None
        self.reconnect_pending = False

    def next_expected(self, signal_type):
        value = self.expected_seq.get(signal_type, 0) + 1
        self.expected_seq[signal_type] = value
        return value

metrics_state = MetricsState()