"""Workloads: functions of an RNG returning (class, true cost ms, estimated cost ms)."""
import math


def exp_workload(mean):
    def w(rng):
        c = rng.expovariate(1.0 / mean)
        return 0, c, mean
    w.mean = mean
    return w


def classes_workload(classes, sigma=0.0):
    """classes: list of (prob, mean_ms); per-class cost is exponential.
    The estimate is the class mean x exp(N(0, sigma))."""
    probs = [c[0] for c in classes]
    mean = sum(p * m for p, m in classes)

    def w(rng):
        i = rng.choices(range(len(classes)), probs)[0]
        m = classes[i][1]
        c = rng.expovariate(1.0 / m)
        est = m * math.exp(rng.gauss(0, sigma)) if sigma else m
        return i, c, est
    w.mean = mean
    return w


def lognormal_workload(median, sigma):
    mu = math.log(median)
    mean = math.exp(mu + sigma * sigma / 2)

    def w(rng):
        c = rng.lognormvariate(mu, sigma)
        return 0, c, mean
    w.mean = mean
    return w


def rate_for(util, backends, workload):
    cap = sum(b.c * b.speed for b in backends)        # work-ms per ms
    return util * cap / workload.mean * 1000.0         # requests per second
