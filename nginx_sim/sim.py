"""The simulation driver: arrivals, nginx worker processes, dispatch and completion.

Model
-----
* Poisson arrivals; each request has a class and a base cost (ms of work at
  speed 1.0).
* K nginx worker processes ("dispatchers"). Each arrival goes to a uniformly
  random worker. With `shared=True` (the `zone` directive) all workers see
  one peer state, otherwise each worker has private conns/EWMA state.
* Backends: `c` workers with a FCFS queue ("fcfs") or processor sharing
  ("ps"). Capacity is `speed`, which may change over time.
* Response time measured by nginx = int(t_done) - int(t_dispatch) in ms;
  header_time == response_time (small responses).
"""
import heapq
import random

from .peer_state import PeerState
from .request import Request


class Sim:
    def __init__(self, backends, balancer, workload, rate, n_requests,
                 workers=1, shared=True, weights=None, seed=1,
                 warmup=0.2, events=(), fail_timeout=10):
        self.rng = random.Random(seed)
        self.backends = backends
        self.balancer = balancer
        self.workload = workload
        self.rate = rate
        self.n = n_requests
        self.warmup = warmup
        self.heap = []
        self.seq = 0
        weights = weights or [1] * len(backends)
        nstates = 1 if shared else workers
        self.states = [[PeerState(i, weights[i], fail_timeout)
                        for i in range(len(backends))]
                       for _ in range(nstates)]
        self.workers = workers
        self.shared = shared
        self.done = []
        for t, ev in events:
            self.push(t, "event", ev)

    def push(self, t, kind, payload):
        self.seq += 1
        heapq.heappush(self.heap, (t, self.seq, kind, payload))

    def complete(self, req, now):
        rt = int(now) - int(req.dispatch)
        peers = self.states[0 if self.shared else req.worker]
        self.balancer.on_done(self, peers[req.peer], req, now, rt)
        self.done.append((req.arrival, now - req.arrival, req.peer, req.cls))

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
                x.worker = self.rng.randrange(self.workers)
                peers = self.states[0 if self.shared else x.worker]
                p = self.balancer.select(self, peers, x, now)
                x.peer = p.idx
                x.dispatch = now
                self.balancer.on_dispatch(self, p, x, now)
                self.backends[p.idx].arrive(self, x, now)
            elif kind == "done":
                self.backends[x.peer].fcfs_done(self, x, now)
                self.complete(x, now)
            elif kind == "ps":
                b, gen = x
                b.ps_tick(self, gen, now)
            elif kind == "event":
                x(self, now)
        return self.summary()

    def summary(self, window=None):
        d = sorted(self.done)
        d = d[int(len(d) * self.warmup):]
        if window:
            d = [x for x in d if window[0] <= x[0] < window[1]]
        lat = sorted(x[1] for x in d)
        share = [0] * len(self.backends)
        for x in d:
            share[x[2]] += 1

        def q(p):
            return lat[min(len(lat) - 1, int(p * len(lat)))] if lat else float("nan")

        return {"n": len(lat), "mean": sum(lat) / max(1, len(lat)),
                "p50": q(0.5), "p95": q(0.95), "p99": q(0.99),
                "p999": q(0.999), "share": share}
