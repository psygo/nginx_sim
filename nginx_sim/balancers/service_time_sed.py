"""Shortest expected delay from a measured service time."""
from .round_robin import RoundRobin
from .smooth_wrr import smooth_wrr_among


class ServiceTimeSED(RoundRobin):
    """Shortest expected delay with a *service time* estimate.

    On completion, estimate the request's service time as
    rt / (1 + n_at_dispatch) -- the conditional mean for FCFS single-server
    backends -- and keep a per-sample EWMA of it (same alpha as nginx).
    Score = S_hat * (1 + conns) / weight, no bucketing (float compare with a
    small tolerance, ties broken by smooth WRR).
    """

    def __init__(self, alpha=0.05, tol=0.05):
        self.alpha = alpha
        self.tol = tol
        self.name = "sed_service_time"

    def select(self, sim, peers, req, now):
        best, bs = None, None
        scores = {}
        for p in peers:
            s = (p.svc or 1.0) * (1 + p.conns) / p.weight
            scores[p.idx] = s
            if bs is None or s < bs:
                best, bs = p, s
        tied = [p for p in peers if scores[p.idx] <= bs * (1 + self.tol)]
        if len(tied) > 1:
            return smooth_wrr_among(tied, 0, lambda p: True)
        return best

    def on_dispatch(self, sim, p, req, now):
        req.n_at_dispatch = p.conns
        p.conns += 1

    def on_done(self, sim, p, req, now, rt):
        s = max(1.0, rt) / (1 + req.n_at_dispatch)
        p.svc = s if not p.svc else (1 - self.alpha) * p.svc + self.alpha * s
        p.conns -= 1
