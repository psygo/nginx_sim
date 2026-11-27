"""Size-interval routing: the costliest request class on its own group of servers."""
from .round_robin import RoundRobin


class SITA(RoundRobin):
    """Costliest class on its own server group; groups sized by work share."""
    name = "sita"

    def __init__(self):
        self.assign = None

    def _setup(self, sim):
        classes = sim.workload.classes
        long_c = max(range(len(classes)), key=lambda i: classes[i][1])
        work = [p * m for p, m in classes]
        share_long = work[long_c] / sum(work)
        caps = [b.c * b.speed for b in sim.backends]
        total = sum(caps)
        target = {"long": share_long * total, "short": (1 - share_long) * total}
        got = {"long": 0.0, "short": 0.0}
        assign = {}
        for i in sorted(range(len(caps)), key=lambda i: -caps[i]):
            g = max(got, key=lambda g: target[g] - got[g])
            assign[i] = g
            got[g] += caps[i]
        for g in ("long", "short"):                     # each group needs a server
            if g not in assign.values():
                other = [i for i in assign if assign[i] != g]
                assign[min(other, key=lambda i: caps[i])] = g
        self.long_c, self.assign, self.caps = long_c, assign, caps

    def select(self, sim, peers, req, now):
        if self.assign is None:
            self._setup(sim)
        g = "long" if req.cls == self.long_c else "short"
        cand = [p for p in peers if self.assign[p.idx] == g]
        return min(cand, key=lambda p: ((p.conns + 1) / self.caps[p.idx], sim.rng.random()))
