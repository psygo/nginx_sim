"""A reference that knows every request's remaining work."""
from .round_robin import RoundRobin


class Oracle(RoundRobin):
    """Join the backend with least true unfinished work / true speed."""
    name = "oracle_jsw"

    def select(self, sim, peers, req, now):
        return min(peers, key=lambda p: (sim.backends[p.idx].remaining_total
                                         + req.cost)
                   / sim.backends[p.idx].speed)
