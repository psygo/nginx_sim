#!/usr/bin/env python3
"""Compare balancers on scenarios, paired by seed.

Each seed fixes the arrival times and request costs, so every balancer of a cell sees
the same requests. The change in p99 against a baseline is the geometric mean of the
per-seed ratios, with a 95 % confidence interval (t distribution over seeds).

  python3 compare.py hetero8 fast3 --util 0.7 0.85 --balancers lt least_conn p123_b5_s3
  python3 compare.py --list
"""
import argparse
import json
import math
import os
from multiprocessing import Pool

from scenarios import BALANCERS, SCENARIOS, p99, run_job

T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
        2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
        2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def t975(df):
    """97.5 % quantile of Student's t with df degrees of freedom."""
    return T975[df - 1] if df <= len(T975) else 1.96


def paired_ratio(a, b):
    """Geometric-mean ratio a/b over the seeds both have, with a 95 % CI: (g, lo, hi)."""
    seeds = sorted(set(a) & set(b))
    logs = [math.log(a[s] / b[s]) for s in seeds]
    n = len(logs)
    m = sum(logs) / n
    if n < 2:
        return math.exp(m), float("nan"), float("nan")
    sd = math.sqrt(sum((x - m) ** 2 for x in logs) / (n - 1))
    h = t975(n - 1) * sd / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt_ratio(r):
    g, lo, hi = r
    if math.isnan(lo):
        return f"{(g - 1) * 100:+.0f} %"
    return f"{(g - 1) * 100:+.0f} % [{(lo - 1) * 100:+.0f}, {(hi - 1) * 100:+.0f}]"


def table(rows, baseline):
    """Markdown: mean p99 per balancer, and the paired change vs the baseline."""
    by = {}
    for r in rows:
        by.setdefault((r["scenario"], r["util"]), {}).setdefault(r["balancer"], {})[r["seed"]] = p99(r)
    bals = list(dict.fromkeys(r["balancer"] for r in rows))
    others = [b for b in bals if b != baseline]
    out = [f"p99 in ms (mean over seeds); change vs `{baseline}`, geometric mean of paired "
           "ratios with 95 % CI. Slowdown scenarios: p99 over the slow window.", "",
           "| scenario | load | " + " | ".join(f"`{b}`" for b in bals) + " | "
           + " | ".join(f"`{b}` vs base" for b in others) + " |",
           "| --- | --- |" + " --- |" * (len(bals) + len(others))]
    for (sc, u), d in by.items():
        cells = [f"{sum(d[b].values()) / len(d[b]):.1f}" for b in bals]
        cells += [fmt_ratio(paired_ratio(d[b], d[baseline])) for b in others]
        out.append(f"| {sc} | {u:g} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("scenarios", nargs="*", default=["hetero8"])
    ap.add_argument("--util", type=float, nargs="+", default=[0.7])
    ap.add_argument("--balancers", nargs="+", default=["lt", "least_conn", "p123_b5_s3"])
    ap.add_argument("--baseline", help="default: the first balancer")
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--n", type=int, default=100_000, help="requests per run")
    ap.add_argument("--workers", type=int, default=1, help="nginx worker processes")
    ap.add_argument("--no-zone", action="store_true", help="workers do not share state")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--json", help="also write the raw results to this file")
    ap.add_argument("--list", action="store_true", help="list scenarios and balancers")
    a = ap.parse_args()
    if a.list:
        print("Scenarios:")
        for k, v in SCENARIOS.items():
            print(f"  {k:14s} {v[0]}")
        print("Balancers:")
        for k, v in BALANCERS.items():
            print(f"  {k:14s} {v[0]}")
        return
    for name in a.scenarios:
        if name not in SCENARIOS:
            ap.error(f"unknown scenario {name!r}; see --list")
    for name in a.balancers:
        if name not in BALANCERS:
            ap.error(f"unknown balancer {name!r}; see --list")
    jobs = [dict(scenario=sc, util=u, balancer=b, seed=s, n=a.n, workers=a.workers,
                 shared=not a.no_zone)
            for sc in a.scenarios for u in a.util for b in a.balancers
            for s in range(1, a.seeds + 1)]
    with Pool(a.jobs) as pool:
        rows = pool.map(run_job, jobs)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(rows, f)
    print(table(rows, a.baseline or a.balancers[0]))


if __name__ == "__main__":
    main()
