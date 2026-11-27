"""Named balancers: balancer(name) returns a new instance.

Experiments register their own variants with register_balancer(), or a whole family of
names with register_balancer_resolver(). Register at the top level of the experiment
module: with the "spawn" start method (macOS), worker processes re-run the main
module's top level, which registers again.
"""
from .balancers import (LeastConn, LeastTime, LeastTimePatch, LeastWork, LeastWorkC, Oracle,
                        PeakEWMA, Random, RoundRobin, SEDTrue, ServiceTimeSED)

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
    # candidates
    "least_work_c": ("least outstanding work, costs per route and server speeds learned "
                     "from response times (the C prototype's model)", LeastWorkC),
    # other algorithms, for comparison
    "sed": ("shortest expected delay from measured service time", ServiceTimeSED),
    "peak_ewma": ("peak EWMA (Finagle, Linkerd), 10 s", lambda: PeakEWMA(tau=10000)),
    "least_work": ("least outstanding work, exact costs", LeastWork),
    # references that see what nginx cannot
    "sed_true": ("shortest expected delay with true capacities", SEDTrue),
    "oracle": ("least remaining work with exact knowledge", Oracle),
}

_REGISTERED = {}               # added by experiments; BALANCERS stays the built-in catalog
_RESOLVERS = []


def register_balancer(name, factory, description=""):
    _REGISTERED[name] = (description or name, factory)


def register_balancer_resolver(fn):
    """fn(name) returns a new balancer for the names it knows, else None. Usable as a
    decorator."""
    _RESOLVERS.append(fn)
    return fn


@register_balancer_resolver
def _patched_least_time(name):
    """"pb<bucket ms>_s<smooth ms, 0 = none>[_i]": LeastTimePatch with those parameters
    (_i: inflight), e.g. pb5_s3000 is p123_b5_s3."""
    if not name.startswith("pb"):
        return None
    parts = name[2:].split("_")
    b, s = int(parts[0]), int(parts[1][1:])
    return LeastTimePatch(bucket=b, smooth=s or None, inflight="i" in parts[2:])


def balancer(name):
    if name in BALANCERS:
        return BALANCERS[name][1]()
    if name in _REGISTERED:
        return _REGISTERED[name][1]()
    for fn in _RESOLVERS:
        b = fn(name)
        if b is not None:
            return b
    raise KeyError(name)
