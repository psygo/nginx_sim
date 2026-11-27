"""LinearDelay with a hinge at the server's worker count."""
from .linear_delay import FT_MS, LinearDelay


class HingeDelay(LinearDelay):
    """rt ~ a + b * max(0, n + 1 - k): flat while one of the server's k workers is free,
    then b per extra request in progress. k = 1 is LinearDelay exactly.

    k: an int for every server; "oracle", the backend's true worker count, standing for a
    per-server setting the operator configures; or "learn", the candidate in KS whose line
    leaves the smallest weighted residual variance (ties go to the smaller k).

    The ridge prior assumes a k-worker server, rt = b * (k + x), and the floor is relative
    to that: b >= floor * a / k."""
    KS = (1, 2, 4, 8, 16)

    def __init__(self, k="learn", **kw):
        super().__init__(**kw)
        assert k in ("learn", "oracle") or (isinstance(k, int) and k >= 1)
        self.k = k
        self.name = self.name.replace("linear_delay", f"hinge_delay k={k}")
        self.h = {}          # per peer: {k: [m_x, m_xx, m_xr], "rr": m_rr}
        self.cfg = {}        # "oracle": worker count per peer

    def _ks(self, p):
        if self.k == "learn":
            return self.KS
        if self.k == "oracle":
            return (self.cfg.get(p, 1),)
        return (self.k,)

    def _h(self, p):
        h = self.h.get(p)
        if h is None:
            h = self.h[p] = {"rr": 0.0}
        return h

    def on_dispatch(self, sim, p, req, now):
        if self.k == "oracle" and sim is not None and p not in self.cfg:
            self.cfg[p] = sim.backends[p.idx].c
        super().on_dispatch(sim, p, req, now)

    def _update(self, p, s, n, r, w):
        super()._update(p, s, n, r, w)
        h, c = self._h(p), 1.0 - w
        h["rr"] = c * h["rr"] + w * r * r
        for k in self._ks(p):
            x = max(0.0, n + 1.0 - k)
            m = h.setdefault(k, [0.0, 0.0, 0.0])
            m[0] = c * m[0] + w * x
            m[1] = c * m[1] + w * x * x
            m[2] = c * m[2] + w * x * r

    def knee(self, p):
        ks = self._ks(p)
        if len(ks) == 1:
            return ks[0]
        h, mr = self._h(p), self._s(p)[1]
        var_r = max(0.0, h["rr"] - mr * mr)
        best, best_rv = ks[0], None
        for k in ks:
            m = h.get(k)
            if m is None:
                continue
            var_x = m[1] - m[0] * m[0]
            cov = m[2] - m[0] * mr
            rv = var_r - cov * cov / var_x if var_x > 1e-12 else var_r
            if best_rv is None or rv < best_rv - 1e-9 * (var_r + 1e-12):
                best, best_rv = k, rv
        return best

    def coef(self, p):
        s = self._s(p)
        k = self.knee(p)
        m = self._h(p).get(k)
        if not s[6] or m is None:
            return 0.0, 0.0
        mx, mr = m[0], s[1]
        var = max(0.0, m[1] - mx * mx)
        cov = m[2] - mx * mr
        b = max(0.0, (cov + self.lam * mr) / (var + self.lam * (k + mx)))
        a = max(0.0, mr - b * mx)
        if b < self.floor * a / k:
            a = mr / (1.0 + self.floor * mx / k)
            b = self.floor * a / k
        return a, b

    def predict(self, p, now):
        a, b = self.coef(p)
        eta = a + b * max(0, p.conns + 1 - self.knee(p))
        if self.decay:
            idle = now - self._s(p)[5]
            if idle > FT_MS:
                eta *= 0.5 ** int(idle // (FT_MS + 1000))
        return eta / p.weight
