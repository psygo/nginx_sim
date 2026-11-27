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
import os
from multiprocessing import Pool

from nginx_sim.catalog import BALANCERS
from nginx_sim.runner import p99, run_job
from nginx_sim.scenarios import SCENARIOS
from nginx_sim.stats import fmt_ratio, paired_ratio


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
            print(f"  {k:14s} {v['description']}")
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
