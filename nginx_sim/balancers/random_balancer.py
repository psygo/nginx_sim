"""nginx's random and random two least_conn (ngx_http_upstream_random_module)."""
from .round_robin import RoundRobin


class Random:
    """random / random two [least_conn] (ngx_http_upstream_random_module)."""

    def __init__(self, two=False):
        self.two = two
        self.name = "random_two_least_conn" if two else "random"

    @staticmethod
    def _peek(sim, peers):
        total = sum(p.weight for p in peers)
        x = sim.rng.randrange(total)
        for p in peers:
            x -= p.weight
            if x < 0:
                return p
        return peers[-1]

    def select(self, sim, peers, req, now):
        if not self.two or len(peers) < 2:
            return self._peek(sim, peers)
        prev = self._peek(sim, peers)
        peer = self._peek(sim, peers)
        while peer is prev:                 # nginx retries until distinct
            peer = self._peek(sim, peers)
        if peer.conns * prev.weight > prev.conns * peer.weight:
            peer = prev
        return peer

    on_dispatch = RoundRobin.on_dispatch
    on_done = RoundRobin.on_done
