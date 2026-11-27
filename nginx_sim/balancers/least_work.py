"""Least outstanding work from per-request cost estimates."""
from .round_robin import RoundRobin


class LeastWork(RoundRobin):
    """Join-the-shortest-(estimated)-work.

    Each request carries an estimated cost (class mean x lognormal error,
    set by the workload). A peer's outstanding work is the sum of estimates
    of its in-flight requests. If `learn_speed`, capacity is learned as an
    EWMA of est_cost / service-time estimate; otherwise `weight` is the
    configured relative capacity.
    """

    def __init__(self, learn_speed=False, alpha=0.05):
        self.learn_speed = learn_speed
        self.alpha = alpha
        self.name = "least_work" + (" learn_speed" if learn_speed else "")

    def speed(self, p):
        if self.learn_speed:
            return p.speed_est or 1.0
        return p.weight

    def select(self, sim, peers, req, now):
        best, bs = None, None
        for p in peers:
            s = (p.work + req.est_cost) / self.speed(p)
            if bs is None or s < bs - 1e-9:
                best, bs = p, s
        return best

    def on_dispatch(self, sim, p, req, now):
        req.n_at_dispatch = p.work
        p.work += req.est_cost
        p.conns += 1

    def on_done(self, sim, p, req, now, rt):
        p.work -= req.est_cost
        if self.learn_speed:
            # FCFS single worker: rt ~= (work_ahead + own) / speed
            sp = (req.n_at_dispatch + req.est_cost) / max(1.0, rt)
            p.speed_est = (sp if not p.speed_est else
                           (1 - self.alpha) * p.speed_est + self.alpha * sp)
        p.conns -= 1
