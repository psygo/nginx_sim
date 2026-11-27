"""least_time with the changes of nginx/nginx#2048 (fixed point) and #2050 (bucket, smooth)."""
from ..arithmetic import EPOCH_S
from .least_time import LeastTime
from .smooth_wrr import smooth_wrr_among


class LeastTimePatch(LeastTime):
    """least_time as patched by nginx/nginx#2048 and #2050, integer arithmetic mirrored.

    - averages are integers in 1/SCALE ms, updated by
      ngx_http_upstream_response_time_avg(avg, v, w) (+0.5 rounding,
      saturating at 2^31-1)
    - eta: decay shift on the scaled value, max with inflight_time, then
      (rt + SCALE/2) / SCALE, then the 5000 cap and the `bucket`
    - `smooth` (ms): w = 1 if elapsed >= smooth else max(0.01, elapsed/smooth),
      elapsed measured from the previous update of the balancing metric;
      without `smooth`, w = 0.05
    """

    SCALE = 64
    MAX = 0x7fffffff

    def __init__(self, inflight=False, bucket=20, smooth=None):
        super().__init__(inflight=inflight, bucket=bucket)
        self.smooth = smooth
        self.name = ("least_time" + (" inflight" if inflight else "")
                     + f" bucket={bucket}ms"
                     + (f" smooth={smooth / 1000:g}s" if smooth else "") + " [patched]")

    def avg(self, avg, v, w):
        a = float(v) * self.SCALE
        if avg:
            a = 0.5 + a * w + float(avg) * (1.0 - w)
        return int(a) if a < self.MAX else self.MAX

    def weight(self, p, now):
        if not self.smooth:
            return 0.05
        cur = int(now)
        elapsed = cur - (p.ew_last or 0)
        p.ew_last = cur
        if elapsed >= self.smooth:
            return 1.0
        return max(elapsed / self.smooth, 0.01)

    def eta(self, sim, p, now, bucket):
        rt = self.base_rt(p)
        now_s = EPOCH_S + int(now / 1000)
        if self.decay and now_s - p.checked > p.fail_timeout:
            shift = (now_s - p.checked) // (p.fail_timeout + 1)
            rt = 0 if shift >= 64 else rt >> shift
        if p.inflight_reqs > 0:
            rt = max(rt, p.inflight_time)
        rt = (rt + self.SCALE // 2) // self.SCALE
        if rt > self.cap:
            rt = self.cap
        else:
            rt += bucket - rt % bucket
        return rt * (1 + p.conns)

    def select(self, sim, peers, req, now):
        cur = int(now)
        for p in peers:
            if p.inflight_reqs > 0:
                ift = (p.inflight_last // p.inflight_reqs
                       + (cur - p.inflight_reqs_changed))
                # C updates it inside the scan; each peer's eta depends only
                # on its own state, so updating first is equivalent
                p.inflight_time = self.avg(p.inflight_time, ift, 0.05)
        bucket = self._bucket(peers)
        best, many, start, best_eta = None, False, 0, 0
        etas = {}
        for i, p in enumerate(peers):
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

    def on_done(self, sim, p, req, now, rt):
        rt = int(rt)
        if self.inflight:
            # header mode + inflight: notify() updates header_time with the
            # smoothing weight, free() updates response_time with 0.05
            p.header_time = self.avg(p.header_time, rt, self.weight(p, now))
            self._inflight_done(p, req, now, rt)
            p.response_time = self.avg(p.response_time, rt, 0.05)
        else:
            w = self.weight(p, now)
            p.response_time = self.avg(p.response_time, rt, w)
            p.header_time = self.avg(p.header_time, rt, w)
        p.conns -= 1
