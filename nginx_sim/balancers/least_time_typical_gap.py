"""least_time whose smooth= weight uses the server's typical gap between responses."""
from .least_time_patch import LeastTimePatch


class LeastTimeTypicalGap(LeastTimePatch):
    """Weight from the server's typical gap between responses (a fixed-weight average of
    earlier gaps, 1/16 per response), not from the gap just before this response, so the
    weight is independent of the sample it weights. A gap of at least `smooth` still
    replaces the average (idle server). In C: one more per-peer field than patch 3."""
    GAP_W = 1 / 16

    def __init__(self, inflight=False, bucket=20, smooth=None):
        super().__init__(inflight=inflight, bucket=bucket, smooth=smooth)
        self.name = self.name.replace("[patched]", "[typical-gap weight]")

    def weight_for(self, p, gap):
        if gap is None or gap >= self.smooth:
            return 1.0
        typical = p.svc if p.svc else gap
        return max(min(typical / self.smooth, 1.0), 0.01)

    def weight(self, p, now):
        if not self.smooth:
            return 0.05
        cur = int(now)
        gap = None if p.ew_last is None else cur - p.ew_last
        w = self.weight_for(p, gap)
        if gap is not None:
            p.svc = float(gap) if not p.svc else p.svc + (gap - p.svc) * self.GAP_W
        p.ew_last = cur
        return w
