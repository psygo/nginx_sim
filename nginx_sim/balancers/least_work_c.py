"""LearnedCost as the C prototype computes it (the least_work module)."""
from .learned_cost import LearnedCost
from .smooth_wrr import smooth_wrr_among


class LeastWorkC(LearnedCost):
    """LearnedCost exactly as the C prototype computes it
    (cmodule/ngx_http_upstream_least_work_module): estimates within `tol` ms of the best
    are ties, broken by smooth weighted round robin as least_conn and least_time do
    (response times are whole milliseconds, so smaller differences are noise, and without
    the tolerance one of two equal servers took every request at light load); a server
    without a speed sample gets the arithmetic mean of the learned speeds (no libm).
    Zero-millisecond responses teach too (a sub-millisecond server reads 0 ms most of the
    time, and the difference of two truncated clocks is unbiased), with the averages of
    time used as at least FLOOR ms so that a speed stays bounded."""

    skip_zero = False
    FLOOR = 0.5                  # ms: the averages of time are used as at least this

    def __init__(self, alpha=0.02, cal_alpha=0.002, key="class", tol=1.0):
        super().__init__(alpha=alpha, key=key, cal_alpha=cal_alpha)
        self.tol = tol
        self.name = f"least_work (C) tol={tol:g}"

    def _default_speed(self):
        vs = [self.num[i] / max(self.den[i], self.FLOOR) for i in self.den]
        return sum(vs) / len(vs) if vs else 1.0

    def speed(self, p):
        if p.idx in self.den:
            return self.num[p.idx] / max(self.den[p.idx], self.FLOOR)
        return self._default_speed()

    def calibration(self, p):
        if p.idx in self.gden:
            return max(self.gnum[p.idx], self.FLOOR) / max(self.gden[p.idx], self.FLOOR)
        return 1.0

    def select(self, sim, peers, req, now):
        r = self.key(req)
        es = {p.idx: self.calibration(p) * (self.work.get(p.idx, 0.0) + self.predict(p, r))
              for p in peers}
        lim = min(es.values()) + self.tol
        cand = [i for i, p in enumerate(peers) if es[p.idx] <= lim]
        if len(cand) == 1:
            return peers[cand[0]]
        return smooth_wrr_among(peers, cand[0], lambda p: es[p.idx] <= lim)
