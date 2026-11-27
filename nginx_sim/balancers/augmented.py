"""Learning-augmented balancing: a cost predictor's choice within least_time's shortlist."""
from .least_time_patch import LeastTimePatch


class Augmented(LeastTimePatch):
    def __init__(self, eps=0.0, floor=True, alpha=0.05):
        super().__init__(bucket=5, smooth=3000)
        self.eps, self.floor, self.alpha = eps, floor, alpha
        self.name = f"augmented eps={eps}" if floor else "ai_only"

    def select(self, sim, peers, req, now):
        if self.floor:
            etas = [self.eta(sim, p, now, self.bucket) / p.weight for p in peers]
            best = min(etas)
            cand = [p for p, e in zip(peers, etas) if e <= best * (1 + self.eps)]
        else:
            cand = peers
        return min(cand, key=lambda p: ((p.work + req.est_cost) / (p.speed_est or 1.0),
                                        p.conns, sim.rng.random()))

    def on_dispatch(self, sim, p, req, now):
        req.n_at_dispatch = p.work
        p.work += req.est_cost
        super().on_dispatch(sim, p, req, now)

    def on_done(self, sim, p, req, now, rt):
        p.work -= req.est_cost
        sp = (req.n_at_dispatch + req.est_cost) / max(1.0, rt)
        p.speed_est = sp if not p.speed_est else (1 - self.alpha) * p.speed_est + self.alpha * sp
        super().on_done(sim, p, req, now, rt)
