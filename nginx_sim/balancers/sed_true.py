"""A reference: shortest expected delay with the true capacities."""
from .round_robin import RoundRobin


class SEDTrue(RoundRobin):
    """Shortest expected delay with the true capacities, (conns + 1) / capacity. A
    reference only: nginx cannot know server speeds."""
    name = "sed_true"

    def select(self, sim, peers, req, now):
        def cap(p):
            b = sim.backends[p.idx]
            return b.c * b.speed
        return min(peers, key=lambda p: ((p.conns + 1) / cap(p), sim.rng.random()))
