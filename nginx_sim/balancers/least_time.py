"""nginx's least_time as released (ngx_http_upstream_least_time_module)."""
import math

from ..arithmetic import EPOCH_S, ewma
from .smooth_wrr import smooth_wrr_among


class LeastTime:
    """ngx_http_upstream_least_time_module, header|last_byte [inflight].

    `bucket` and `cap` expose the hard-coded 20 / 5000 for experiments.
    `relative` replaces the fixed bucket with max(bucket, frac * median rt).
    """

    def __init__(self, inflight=False, bucket=20, cap=5000, relative=None,
                 decay=True, alpha=0.05, tau=None, precise=False):
        self.precise = precise
        self.alpha = alpha
        self.tau = tau
        self.inflight = inflight
        self.bucket = bucket
        self.cap = cap
        self.relative = relative
        self.decay = decay
        self.name = "least_time" + (" inflight" if inflight else "")
        if bucket != 20:
            self.name += f" b={bucket}"
        if relative:
            self.name += f" rel={relative}"
        if alpha != 0.05:
            self.name += f" a={alpha}"
        if tau:
            self.name += f" tau={int(tau)}"
        if precise:
            self.name += " fp"

    def base_rt(self, p):
        return p.header_time

    def _bucket(self, peers):
        if not self.relative:
            return self.bucket
        rts = sorted(self.base_rt(p) for p in peers)
        med = rts[len(rts) // 2]
        return max(self.bucket, int(self.relative * med))

    def eta(self, sim, p, now, bucket):
        rt = int(self.base_rt(p))
        now_s = EPOCH_S + int(now / 1000)
        if self.decay and now_s - p.checked > p.fail_timeout:
            shift = (now_s - p.checked) // (p.fail_timeout + 1)
            rt = 0 if shift >= 64 else rt >> shift      # PR #1679 semantics
        if p.inflight_reqs > 0:
            rt = max(rt, p.inflight_time)
        if rt > self.cap:
            rt = self.cap
        else:
            rt += bucket - rt % bucket
        return rt * (1 + p.conns)

    def select(self, sim, peers, req, now):
        cur = int(now)
        bucket = self._bucket(peers)
        best, many, start, best_eta = None, False, 0, 0
        etas = {}
        for i, p in enumerate(peers):
            if p.inflight_reqs > 0:
                ift = (p.inflight_last // p.inflight_reqs
                       + (cur - p.inflight_reqs_changed))
                p.inflight_time = ewma(p.inflight_time, ift)
            e = self.eta(sim, p, now, bucket)
            etas[p.idx] = e
            if best is None or e * best.weight < best_eta * p.weight:
                best, best_eta, many, start = p, e, False, i
            elif e * best.weight == best_eta * p.weight:
                many = True
        if many:
            b, be = best, best_eta
            best = smooth_wrr_among(
                peers, start,
                lambda p: etas[p.idx] * b.weight == be * p.weight)
        return best

    def on_dispatch(self, sim, p, req, now):
        now_s = EPOCH_S + int(now / 1000)
        cur = int(now)
        if self.inflight:
            if p.inflight_reqs > 0:
                p.inflight_last += (cur - p.inflight_reqs_changed) * p.inflight_reqs
            p.inflight_reqs_changed = cur
            p.inflight_reqs += 1
            req.inflight = True
        if now_s - p.checked > p.fail_timeout:
            p.checked = now_s
        p.conns += 1

    def _inflight_done(self, p, req, now, last):
        cur = int(now)
        if p.inflight_reqs == 1:
            p.inflight_last = 0
        else:
            p.inflight_last += ((cur - p.inflight_reqs_changed) * p.inflight_reqs
                                - last)
            p.inflight_reqs_changed = cur
        p.inflight_reqs -= 1
        req.inflight = False

    def _alpha(self, p, now):
        """Per-sample weight. With `tau` (ms) the weight follows wall-clock
        time since the peer's previous sample, floored at `alpha`, so a
        rarely used peer adapts in ~tau ms regardless of its request rate."""
        if not self.tau:
            return self.alpha
        a = self.alpha
        if p.ew_last is not None:
            a = max(a, 1.0 - math.exp(-(now - p.ew_last) / self.tau))
        p.ew_last = now
        return a

    def on_done(self, sim, p, req, now, rt):
        a = self._alpha(p, now)
        # notify(HEADER) fires first when inflight + header mode
        if self.inflight:
            p.header_time = ewma(p.header_time, rt, a, self.precise)
            self._inflight_done(p, req, now, rt)
        if req.inflight:
            self._inflight_done(p, req, now, rt)
        p.response_time = ewma(p.response_time, rt, a, self.precise)
        if not self.inflight:
            p.header_time = ewma(p.header_time, rt, a, self.precise)
        p.conns -= 1
