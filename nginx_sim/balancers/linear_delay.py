"""Learns per server how response time grows with requests in progress (a line)."""
from .round_robin import RoundRobin
from .smooth_wrr import smooth_wrr_among


FT_MS = 10_000                    # fail_timeout default, 10 s


class LinearDelay(RoundRobin):
    def __init__(self, smooth=3000.0, wmin=0.01, lam=1.0, tol=0.0, decay=True,
                 weighting="completion", floor=0.0, regressor="dispatch"):
        """weighting: the sample weight comes from the time since this server's previous
        "completion" (as patches/0003 does; biased toward slow requests on busy servers)
        or since its previous "dispatch" before this request was sent (unbiased).

        floor: lower bound on the slope as a fraction of the intercept, b >= floor * a, so
        connections always count. Without it the slope can collapse to 0 in overload.

        regressor: n is the number of other requests in progress at "dispatch", or their
        time "avg" over the request's life (what a CPU-sharing server's speed depends on)."""
        assert weighting in ("completion", "dispatch")
        assert regressor in ("dispatch", "avg")
        self.smooth, self.wmin, self.lam, self.tol, self.decay = smooth, wmin, lam, tol, decay
        self.weighting, self.floor, self.regressor = weighting, floor, regressor
        self.name = (f"linear_delay s={smooth:g} lam={lam:g} tol={tol:g} w={weighting} "
                     f"floor={floor:g} n={regressor}")
        self.st = {}

    def _s(self, p):
        s = self.st.get(p)
        if s is None:
            # [m_n, m_r, m_nn, m_nr, last_sample, last_dispatch, samples, area, area_t]
            # area: integral of connections over time, up to area_t
            s = self.st[p] = [0.0, 0.0, 0.0, 0.0, None, 0.0, 0, 0.0, 0.0]
        return s

    def _area(self, s, p, now):
        s[7] += p.conns * (now - s[8])
        s[8] = now
        return s[7]

    def coef(self, p):
        s = self._s(p)
        if not s[6]:
            return 0.0, 0.0
        mn, mr, mnn, mnr = s[0], s[1], s[2], s[3]
        var = max(0.0, mnn - mn * mn)
        cov = mnr - mn * mr
        b = (cov + self.lam * mr) / (var + self.lam * (1.0 + mn))
        b = max(0.0, b)
        a = max(0.0, mr - b * mn)
        if b < self.floor * a:
            # keep the fitted mean: a + b * mn = mr with b = floor * a
            a = mr / (1.0 + self.floor * mn)
            b = self.floor * a
        return a, b

    def predict(self, p, now):
        a, b = self.coef(p)
        eta = a + b * p.conns
        if self.decay:
            idle = now - self._s(p)[5]
            if idle > FT_MS:
                eta *= 0.5 ** int(idle // (FT_MS + 1000))
        return eta / p.weight

    def select(self, sim, peers, req, now):
        etas = [self.predict(p, now) for p in peers]
        best = min(etas)
        lim = best * (1.0 + self.tol) + 1e-9
        tied = [p for p, e in zip(peers, etas) if e <= lim]
        if len(tied) == 1:
            return tied[0]
        return smooth_wrr_among(tied, 0, lambda p: True)

    def on_dispatch(self, sim, p, req, now):
        s = self._s(p)
        area = self._area(s, p, now)
        req.n_at_dispatch = p.conns
        p.conns += 1
        gap = now - s[5] if s[6] or s[4] is not None else None   # gap since previous dispatch
        req.lt_state = (gap, area)
        s[5] = now

    def on_done(self, sim, p, req, now, rt):
        n, r, w = self._sample(p, req, now, rt)
        self._update(p, self._s(p), n, r, w)

    def _sample(self, p, req, now, rt):
        """Bookkeeping for a completed request; returns (n, rt, weight) of its sample."""
        s = self._s(p)
        area = self._area(s, p, now)
        p.conns -= 1
        gap, area0 = getattr(req, "lt_state", None) or (None, None)   # unit tests feed on_done only
        n, r = float(req.n_at_dispatch), float(rt)
        if self.regressor == "avg" and area0 is not None and now > req.dispatch:
            n = max(0.0, (area - area0) / (now - req.dispatch) - 1.0)   # others, not this request
        if self.weighting == "dispatch":
            dt = gap
        else:
            dt = None if s[4] is None else now - s[4]
        if s[4] is None or dt is None:
            w = 1.0
        else:
            w = 1.0 if dt >= self.smooth else max(dt / self.smooth, self.wmin)
        s[4] = now
        s[6] += 1
        return n, r, w

    def _update(self, p, s, n, r, w):
        k = 1.0 - w
        s[0] = k * s[0] + w * n
        s[1] = k * s[1] + w * r
        s[2] = k * s[2] + w * n * n
        s[3] = k * s[3] + w * n * r
