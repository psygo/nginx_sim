"""random two least_time: two random peers, the one least_time prefers."""
from ..arithmetic import ewma
from .least_time import LeastTime
from .random_balancer import Random


class RandomTwoLeastTime(LeastTime):
    """Candidate: `random two least_time=header` (NGINX Plus has it)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.name = "random_two_" + self.name

    def select(self, sim, peers, req, now):
        prev = Random._peek(sim, peers)
        peer = Random._peek(sim, peers)
        while peer is prev:
            peer = Random._peek(sim, peers)
        bucket = self._bucket(peers)
        cur = int(now)
        for p in (prev, peer):
            if p.inflight_reqs > 0:
                ift = (p.inflight_last // p.inflight_reqs
                       + (cur - p.inflight_reqs_changed))
                p.inflight_time = ewma(p.inflight_time, ift)
        if (self.eta(sim, peer, now, bucket) * prev.weight
                > self.eta(sim, prev, now, bucket) * peer.weight):
            peer = prev
        return peer
