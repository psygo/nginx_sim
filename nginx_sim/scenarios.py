"""Named scenarios: a group of backends plus a workload.

Load is given separately, as a utilization of the group's total capacity, so the same
scenario can be run at 50 %, 70 %, 85 % or 95 % load.

scenario(name, sigma) returns dict(description, backends, workload, slowdown):
backends() and workload() build fresh objects, and `sigma` is the error of the
per-request cost estimates (lognormal; the bimodal scenarios use it). `big<n>` is n
servers of random speed. Experiments add their own families of scenarios with
register_scenario_resolver().
"""
import random

from .backend import Backend
from .workloads import classes_workload, exp_workload, lognormal_workload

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


def _exp(mean):
    return lambda sigma: exp_workload(mean)


def _lognormal(median, s):
    return lambda sigma: lognormal_workload(median, s)


def _bimodal(sigma):
    return classes_workload(BIMODAL, sigma)


def _s(description, backends, workload, slowdown=False):
    return dict(description=description, backends=backends, workload=workload,
                slowdown=slowdown)


SCENARIOS = {
    "fast3": _s("3 servers, mean service 2 / 6 / 15 ms (all under the 20 ms bucket)",
                _fcfs(SPEEDS3), _exp(2.0)),
    "slow3": _s("3 servers, mean service 20 / 60 / 150 ms (fast3, 10x slower)",
                _fcfs(SPEEDS3), _exp(20.0)),
    "fast3_homog": _s("3 equal servers, mean service 5 ms", _fcfs([1.0] * 3), _exp(5.0)),
    "homog8": _s("8 equal servers, mean service 10 ms", _fcfs([1.0] * 8), _exp(10.0)),
    "hetero8": _s("8 servers of speed 2, 2, 1, 1, 1, 1, 1/2, 1/2, mean service 10 ms",
                  _fcfs(SPEEDS8), _exp(10.0)),
    "big16": _s("16 servers of random speed between 1/2 and 2, mean service 10 ms",
                _big(16), _exp(10.0)),
    "lognorm4": _s("4 equal servers, lognormal service (median 5 ms, sigma 1)",
                   _fcfs([1.0] * 4), _lognormal(5.0, 1.0)),
    "lognorm_het": _s("hetero8 servers, lognormal service (median 5 ms, sigma 1)",
                      _fcfs(SPEEDS8), _lognormal(5.0, 1.0)),
    "bimodal4": _s("4 equal servers, 90 % 2 ms / 10 % 80 ms requests",
                   _fcfs([1.0] * 4), _bimodal),
    "bimodal4_het": _s("4 servers of speed 2, 1, 1, 1/2, 90 % 2 ms / 10 % 80 ms requests",
                       _fcfs([2, 1, 1, 0.5]), _bimodal),
    "slowdown": _s("4 equal servers, mean 10 ms; one runs at 1/4 speed for 20 s",
                   _fcfs([1.0] * 4), _exp(10.0), True),
    "slowdown_ps": _s("slowdown with processor-sharing servers of 4 cores",
                      _fcfs([1.0] * 4, 4, "ps"), _exp(10.0), True),
    "slowdown_c4": _s("slowdown with 4 workers per server",
                      _fcfs([1.0] * 4, 4), _exp(10.0), True),
    # robustness: the same capacities with other kinds of backend
    "hetero8_ps": _s("hetero8 with processor-sharing servers",
                     _fcfs(SPEEDS8, 1, "ps"), _exp(10.0)),
    "hetero8_c4": _s("hetero8 with 4 workers per server", _fcfs(SPEEDS8, 4), _exp(10.0)),
    "fast3_ps": _s("fast3 with processor-sharing servers", _fcfs(SPEEDS3, 1, "ps"), _exp(2.0)),
    "fast3_c4": _s("fast3 capacities, 4 workers per server at 1/4 the speed",
                   _fcfs([s / 4 for s in SPEEDS3], 4), _exp(2.0)),
    "mixed4": _s("capacity 2, 1, 1, 1/2: FCFS, processor sharing, FCFS x4, PS x4",
                 _mixed4, _exp(10.0)),
}

ROBUSTNESS = ["hetero8_ps", "hetero8_c4", "fast3_ps", "fast3_c4", "mixed4", "slowdown_c4"]

_RESOLVERS = []


def register_scenario_resolver(fn):
    """fn(name, sigma) returns dict(backends, workload[, slowdown, description]) for the
    names it knows, else None. Usable as a decorator."""
    _RESOLVERS.append(fn)
    return fn


def scenario(name, sigma=0.0):
    for fn in _RESOLVERS:
        s = fn(name, sigma)
        if s:
            return s
    entry = SCENARIOS.get(name)
    if entry is None and name.startswith("big") and name[3:].isdigit():
        n = int(name[3:])
        entry = _s(f"{n} servers of random speed between 1/2 and 2, mean service 10 ms",
                   _big(n), _exp(10.0))
    if entry is None:
        raise KeyError(name)
    return dict(entry, workload=lambda: entry["workload"](sigma))
