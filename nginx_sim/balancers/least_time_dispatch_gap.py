"""least_time whose smooth= weight uses the gap between dispatches (unbiased)."""
from .least_time_patch import LeastTimePatch


class LeastTimeDispatchGap(LeastTimePatch):
    def __init__(self, inflight=False, bucket=20, smooth=None):
        super().__init__(inflight=inflight, bucket=bucket, smooth=smooth)
        self.name = self.name.replace("[patched]", "[dispatch-gap weight]")

    def gap_weight(self, gap):
        if gap is None or gap >= self.smooth:
            return 1.0
        return max(gap / self.smooth, 0.01)

    def on_dispatch(self, sim, p, req, now):
        cur = int(now)
        req.lt_state = None if p.ew_last is None else cur - p.ew_last
        p.ew_last = cur
        super().on_dispatch(sim, p, req, now)

    def on_done(self, sim, p, req, now, rt):
        if not self.smooth:
            return super().on_done(sim, p, req, now, rt)
        rt = int(rt)
        w = self.gap_weight(req.lt_state)
        if self.inflight:
            p.header_time = self.avg(p.header_time, rt, w)
            self._inflight_done(p, req, now, rt)
            p.response_time = self.avg(p.response_time, rt, 0.05)
        else:
            p.response_time = self.avg(p.response_time, rt, w)
            p.header_time = self.avg(p.header_time, rt, w)
        p.conns -= 1
