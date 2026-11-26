"""Named scenarios and balancers, and a runner for one simulation job.

A scenario is a group of backends plus a workload. Load is given separately as a
utilization of the group's total capacity, so the same scenario can be run at 50 %,
70 %, 85 % or 95 % load.

A job is a dict: scenario, util, balancer, seed, n (requests), and optionally workers
(nginx worker processes) and shared (False = no `zone`, each worker has its own state).
Every balancer run with the same scenario, util, seed and n sees the same arrival times
and request costs, so results can be compared seed by seed (paired).
"""
import random

from lbsim import (Backend, LeastConn, LeastTime, LeastTimePatch, LeastWork, Oracle,
                   PeakEWMA, Random, RoundRobin, ServiceTimeSED, Sim, classes_workload,
                   exp_workload, lognormal_workload, rate_for)

# --------------------------------------------------------------------------
# Scenarios
# --------------------------------------------------------------------------

SPEEDS8 = [2, 2, 1, 1, 1, 1, 0.5, 0.5]
SPEEDS3 = [1.0, 1 / 3, 2 / 15]          # mean service 2, 6 and 15 ms with 2 ms requests
BIMODAL = [(0.9, 2.0), (0.1, 80.0)]     # 90 % cheap 2 ms requests, 10 % costly 80 ms ones


def _fcfs(speeds, workers=1, discipline="fcfs"):
    return lambda: [Backend(i, workers, s, discipline) for i, s in enumerate(speeds)]


def _big(n):
    def backends():
        r = random.Random(42)
        return [Backend(i, 1, r.uniform(0.5, 2.0)) for i in range(n)]
    return backends


def _mixed4():
    return [Backend(0, 1, 2.0, "fcfs"), Backend(1, 1, 1.0, "ps"),
            Backend(2, 4, 0.25, "fcfs"), Backend(3, 4, 0.125, "ps")]


SCENARIOS = {
    # name: (description, backends, workload, slowdown)
    "fast3": ("3 servers, mean service 2 / 6 / 15 ms (all under the 20 ms bucket)",
              _fcfs(SPEEDS3), lambda: exp_workload(2.0), False),
    "slow3": ("3 servers, mean service 20 / 60 / 150 ms (fast3, 10x slower)",
              _fcfs(SPEEDS3), lambda: exp_workload(20.0), False),
    "fast3_homog": ("3 equal servers, mean service 5 ms",
                    _fcfs([1.0] * 3), lambda: exp_workload(5.0), False),
    "homog8": ("8 equal servers, mean service 10 ms",
               _fcfs([1.0] * 8), lambda: exp_workload(10.0), False),
    "hetero8": ("8 servers of speed 2, 2, 1, 1, 1, 1, 1/2, 1/2, mean service 10 ms",
                _fcfs(SPEEDS8), lambda: exp_workload(10.0), False),
    "big16": ("16 servers of random speed between 1/2 and 2, mean service 10 ms",
              _big(16), lambda: exp_workload(10.0), False),
    "lognorm4": ("4 equal servers, lognormal service (median 5 ms, sigma 1)",
                 _fcfs([1.0] * 4), lambda: lognormal_workload(5.0, 1.0), False),
    "lognorm_het": ("hetero8 servers, lognormal service (median 5 ms, sigma 1)",
                    _fcfs(SPEEDS8), lambda: lognormal_workload(5.0, 1.0), False),
    "bimodal4": ("4 equal servers, 90 % 2 ms / 10 % 80 ms requests",
                 _fcfs([1.0] * 4), lambda: classes_workload(BIMODAL), False),
    "bimodal4_het": ("4 servers of speed 2, 1, 1, 1/2, 90 % 2 ms / 10 % 80 ms requests",
                     _fcfs([2, 1, 1, 0.5]), lambda: classes_workload(BIMODAL), False),
    "slowdown": ("4 equal servers, mean 10 ms; one runs at 1/4 speed for 20 s",
                 _fcfs([1.0] * 4), lambda: exp_workload(10.0), True),
    "slowdown_ps": ("slowdown with processor-sharing servers of 4 cores",
                    _fcfs([1.0] * 4, 4, "ps"), lambda: exp_workload(10.0), True),
    "slowdown_c4": ("slowdown with 4 workers per server",
                    _fcfs([1.0] * 4, 4), lambda: exp_workload(10.0), True),
    # robustness: the same capacities with other kinds of backend
    "hetero8_ps": ("hetero8 with processor-sharing servers",
                   _fcfs(SPEEDS8, 1, "ps"), lambda: exp_workload(10.0), False),
    "hetero8_c4": ("hetero8 with 4 workers per server",
                   _fcfs(SPEEDS8, 4), lambda: exp_workload(10.0), False),
    "fast3_ps": ("fast3 with processor-sharing servers",
                 _fcfs(SPEEDS3, 1, "ps"), lambda: exp_workload(2.0), False),
    "fast3_c4": ("fast3 capacities, 4 workers per server at 1/4 the speed",
                 _fcfs([s / 4 for s in SPEEDS3], 4), lambda: exp_workload(2.0), False),
    "mixed4": ("capacity 2, 1, 1, 1/2: FCFS, processor sharing, FCFS x4, PS x4",
               _mixed4, lambda: exp_workload(10.0), False),
}

SLOW_WINDOW_MS = 20000.0


# --------------------------------------------------------------------------
# Balancers
# --------------------------------------------------------------------------

class SEDTrue(RoundRobin):
    """Shortest expected delay with the true capacities, (conns + 1) / capacity. A
    reference only: nginx cannot know server speeds."""
    name = "sed_true"

    def select(self, sim, peers, req, now):
        def cap(p):
            b = sim.backends[p.idx]
            return b.c * b.speed
        return min(peers, key=lambda p: ((p.conns + 1) / cap(p), sim.rng.random()))


BALANCERS = {
    # nginx as released
    "rr": ("round robin", RoundRobin),
    "least_conn": ("least_conn", LeastConn),
    "random_two": ("random two least_conn", lambda: Random(two=True)),
    "lt": ("least_time header", LeastTime),
    "lt_inflight": ("least_time header inflight", lambda: LeastTime(inflight=True)),
    # nginx/nginx#2048 and #2050, exactly as patched
    "p1": ("least_time with fixed-point averages (#2048)", LeastTimePatch),
    "p12_b5": ("p1 + bucket=5ms", lambda: LeastTimePatch(bucket=5)),
    "p123_b5_s3": ("p1 + bucket=5ms smooth=3s (#2050)",
                   lambda: LeastTimePatch(bucket=5, smooth=3000)),
    "p123_b5_s10": ("p1 + bucket=5ms smooth=10s",
                    lambda: LeastTimePatch(bucket=5, smooth=10000)),
    # other algorithms, for comparison
    "sed": ("shortest expected delay from measured service time", ServiceTimeSED),
    "peak_ewma": ("peak EWMA (Finagle, Linkerd), 10 s", lambda: PeakEWMA(tau=10000)),
    "least_work": ("least outstanding work, exact costs", LeastWork),
    # references that see what nginx cannot
    "sed_true": ("shortest expected delay with true capacities", SEDTrue),
    "oracle": ("least remaining work with exact knowledge", Oracle),
}


def balancer(name):
    return BALANCERS[name][1]()


# --------------------------------------------------------------------------
# Running a job
# --------------------------------------------------------------------------

def run_job(job):
    """Run one job; returns Sim.summary() plus the job's fields and the arrival rate.
    For slowdown scenarios, backend 0 runs at 1/4 speed for 20 s starting at 40 % of the
    run, and "windows" holds summaries before, during and after."""
    _, backends, workload, slowdown = SCENARIOS[job["scenario"]]
    bks, wl = backends(), workload()
    rate = rate_for(job["util"], bks, wl)
    events, windows = [], None
    if slowdown:
        dur = job["n"] / rate * 1000.0
        t1, t2 = dur * 0.4, dur * 0.4 + SLOW_WINDOW_MS
        events = [(t1, lambda sim, now: sim.backends[0].set_speed(sim, 0.25, now)),
                  (t2, lambda sim, now: sim.backends[0].set_speed(sim, 1.0, now))]
        windows = {"before": (dur * 0.2, t1), "during": (t1, t2),
                   "after": (t2, t2 + SLOW_WINDOW_MS)}
    sim = Sim(bks, balancer(job["balancer"]), wl, rate, job["n"],
              workers=job.get("workers", 1), shared=job.get("shared", True),
              seed=job["seed"], events=events)
    res = sim.run()
    if windows:
        sim.warmup = 0.0
        res["windows"] = {k: sim.summary(v) for k, v in windows.items()}
    res.update(job)
    res["rate"] = rate
    return res


def p99(res):
    """The p99 a comparison uses: over the slow window for slowdown scenarios."""
    return res["windows"]["during"]["p99"] if "windows" in res else res["p99"]
