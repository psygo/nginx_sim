"""Peer state as one nginx worker process sees it (shared by all of them with `zone`)."""


class PeerState:
    __slots__ = ("idx", "weight", "current_weight", "effective_weight",
                 "conns", "header_time", "response_time", "inflight_time",
                 "inflight_last", "inflight_reqs_changed", "inflight_reqs",
                 "checked", "fail_timeout",
                 # candidate-algorithm state
                 "ew_t", "ew_last", "svc", "work", "speed_est")

    def __init__(self, idx, weight=1, fail_timeout=10):
        self.idx = idx
        self.weight = weight
        self.current_weight = 0
        self.effective_weight = weight
        self.conns = 0
        self.header_time = 0
        self.response_time = 0
        self.inflight_time = 0
        self.inflight_last = 0
        self.inflight_reqs_changed = 0
        self.inflight_reqs = 0
        self.checked = 0
        self.fail_timeout = fail_timeout
        self.ew_t = 0.0
        self.ew_last = None
        self.svc = 0.0
        self.work = 0.0
        self.speed_est = 0.0
