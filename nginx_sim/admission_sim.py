"""Sim with admission control: `max_conns` with rejection, or a queue in nginx."""
import heapq
from collections import deque

from .request import Request
from .sim import Sim


class AdmissionSim(Sim):
    def __init__(self, *a, policy="none", max_conns=0, timeout=0.0, **kw):
        super().__init__(*a, **kw)
        self.policy, self.max_conns, self.timeout = policy, max_conns, timeout
        self.rejected = 0
        self.q = deque()

    def _eligible(self, peers):
        if not self.max_conns:
            return peers
        return [p for p in peers if p.conns < self.max_conns]

    def _dispatch(self, x, peers, cand, now):
        p = self.balancer.select(self, cand, x, now)
        x.peer = p.idx
        x.dispatch = now
        self.balancer.on_dispatch(self, p, x, now)
        self.backends[p.idx].arrive(self, x, now)

    def complete(self, req, now):
        super().complete(req, now)
        peers = self.states[0]
        while self.q:
            cand = self._eligible(peers)
            if not cand:
                break
            x = self.q.popleft()
            if now - x.arrival > self.timeout:
                self.rejected += 1
                continue
            self._dispatch(x, peers, cand, now)

    def run(self):
        t = 0.0
        for rid in range(self.n):
            t += self.rng.expovariate(self.rate / 1000.0)
            cls, cost, est = self.workload(self.rng)
            r = Request(rid, t, cls, cost)
            r.est_cost = est
            self.push(t, "arrive", r)
        while self.heap:
            now, _, kind, x = heapq.heappop(self.heap)
            if kind == "arrive":
                x.worker = 0
                peers = self.states[0]
                cand = self._eligible(peers)
                if not cand:
                    if self.policy == "queue":
                        self.q.append(x)
                    else:
                        self.rejected += 1
                    continue
                self._dispatch(x, peers, cand, now)
            elif kind == "done":
                self.backends[x.peer].fcfs_done(self, x, now)
                self.complete(x, now)
            elif kind == "ps":
                b, gen = x
                b.ps_tick(self, gen, now)
            elif kind == "event":
                x(self, now)
        self.rejected += len(self.q)
        return self.summary()
