"""Augmented that asserts its floor on every choice."""
from nginx_sim.balancers import Augmented


class CheckedAugmented(Augmented):
    """Asserts the floor: the choice is within (1 + eps) of least_time's best score."""
    def select(self, sim, peers, req, now):
        etas = {p.idx: self.eta(sim, p, now, self.bucket) / p.weight for p in peers}
        p = super().select(sim, peers, req, now)
        best = min(etas.values())
        assert etas[p.idx] <= best * (1 + self.eps) + 1e-9, (etas, p.idx, self.eps)
        self.checked = getattr(self, "checked", 0) + 1
        return p
