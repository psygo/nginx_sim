"""Peak EWMA, as in Finagle and Linkerd."""
import math

from .random_balancer import Random
from .round_robin import RoundRobin
from .smooth_wrr import smooth_wrr_among


class PeakEWMA(RoundRobin):
    """Finagle/Linkerd-style Peak EWMA, time-decayed (tau in ms).

    cost = ewma_rt * (conns + 1); ewma jumps to a sample above it (peak),
    otherwise decays toward samples with weight 1 - exp(-dt/tau).
    `two=True` uses power-of-two choices like Finagle.
    """

    def __init__(self, tau=10000.0, two=False, peak=True):
        self.tau = tau
        self.two = two
        self.peak = peak
        self.name = (f"{'p2c_' if two else ''}"
                     f"{'peak_' if peak else ''}ewma tau={int(tau)}")

    def cost(self, p, now):
        return (p.ew_t or 1.0) * (p.conns + 1) / p.weight

    def select(self, sim, peers, req, now):
        if self.two and len(peers) > 1:
            a = Random._peek(sim, peers)
            b = Random._peek(sim, peers)
            while b is a:
                b = Random._peek(sim, peers)
            return a if self.cost(a, now) <= self.cost(b, now) else b
        best = min(peers, key=lambda p: self.cost(p, now))
        bc = self.cost(best, now)
        tied = [p for p in peers if self.cost(p, now) <= bc * 1.0001]
        if len(tied) > 1:
            return smooth_wrr_among(tied, 0, lambda p: True)
        return best

    def on_done(self, sim, p, req, now, rt):
        v = float(max(rt, 0.5))
        if p.ew_last is None:
            p.ew_t = v
        elif self.peak and v > p.ew_t:
            p.ew_t = v
        else:
            w = math.exp(-(now - p.ew_last) / self.tau)
            p.ew_t = p.ew_t * w + v * (1 - w)
        p.ew_last = now
        p.conns -= 1
