"""Running one simulation job.

A job is a dict: scenario, util, balancer, seed and n (requests), and optionally
workers (nginx worker processes), shared (False = no `zone`, each worker has its own
peer state), weights (server weights), sigma (cost-estimate error), sim (a name in SIMS)
with sim_kw (its arguments), and split (also count requests per class and server).
Every balancer run with the same scenario, util, seed and n sees the same arrival times
and request costs, so results can be compared seed by seed (paired).
"""
from .admission_sim import AdmissionSim
from .catalog import balancer
from .scenarios import scenario
from .sim import Sim
from .workloads import rate_for

SLOW_WINDOW_MS = 20000.0
SIMS = {"default": Sim, "admission": AdmissionSim}


def _quantile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else float("nan")


def run_job(job):
    """Run one job. Returns Sim.summary() plus the job's fields, the arrival rate,
    "measured" (requests after the warm-up), "by_class" (n, p50, p99 per request class)
    and "rejected" (fraction). For slowdown scenarios, backend 0 runs at 1/4 speed for
    20 s starting at 40 % of the run, and "windows" holds summaries before, during and
    after."""
    sc = scenario(job["scenario"], job.get("sigma", 0.0))
    bks, wl = sc["backends"](), sc["workload"]()
    rate = rate_for(job["util"], bks, wl)
    events, windows = [], None
    if sc.get("slowdown"):
        dur = job["n"] / rate * 1000.0
        t1, t2 = dur * 0.4, dur * 0.4 + SLOW_WINDOW_MS
        events = [(t1, lambda sim, now: sim.backends[0].set_speed(sim, 0.25, now)),
                  (t2, lambda sim, now: sim.backends[0].set_speed(sim, 1.0, now))]
        windows = {"before": (dur * 0.2, t1), "during": (t1, t2),
                   "after": (t2, t2 + SLOW_WINDOW_MS)}
    cls = SIMS[job.get("sim", "default")]
    sim = cls(bks, balancer(job["balancer"]), wl, rate, job["n"],
              workers=job.get("workers", 1), shared=job.get("shared", True),
              weights=job.get("weights"), seed=job["seed"], events=events,
              **job.get("sim_kw", {}))
    res = sim.run()
    res["measured"] = res["n"]          # res.update(job) below replaces "n" by the requested count
    d = sorted(sim.done)
    d = d[int(len(d) * sim.warmup):]
    byc = {}
    for x in d:
        byc.setdefault(x[3], []).append(x[1])
    res["by_class"] = {str(c): {"n": len(v), "p50": _quantile(sorted(v), 0.5),
                                "p99": _quantile(sorted(v), 0.99)}
                       for c, v in byc.items()}
    if job.get("split"):
        # requests per class and server (after warm-up), and the server speeds
        sp = {}
        for x in d:
            c = sp.setdefault(str(x[3]), {})
            c[str(x[2])] = c.get(str(x[2]), 0) + 1
        res["by_class_peer"] = sp
        res["speeds"] = [b.speed for b in sim.backends]
    res["rejected"] = getattr(sim, "rejected", 0) / job["n"]
    if windows:
        sim.warmup = 0.0
        res["windows"] = {k: sim.summary(v) for k, v in windows.items()}
    res.update(job)
    res["rate"] = rate
    return res


def p99(res):
    """The p99 a comparison uses: over the slow window for slowdown scenarios."""
    return res["windows"]["during"]["p99"] if "windows" in res else res["p99"]
