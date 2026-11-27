#!/usr/bin/env python3
"""Headroom: how far patched least_time (#2050) is from balancers that know more than
nginx can: sed_true knows the server speeds, oracle also each request's cost.
Writes research/results/sim_headroom.json and prints the comparison.

  python3 -m research.pr.headroom
"""
import json
import math
import os
from multiprocessing import Pool

from nginx_sim.runner import run_job
from research.common import RESULTS

OUT = os.path.join(RESULTS, "sim_headroom.json")
SC = ["fast3", "slow3", "hetero8", "big16", "lognorm_het", "bimodal4", "bimodal4_het", "homog8"]
UTILS = (0.7, 0.85)
BALS = ["least_conn", "lt", "p123_b5_s3", "oracle", "sed_true"]
SEEDS = range(1, 11)
JOBS = [dict(scenario=s, util=u, balancer=b, seed=k, n=200000)
        for b in BALS for s in SC for u in UTILS for k in SEEDS]


def main():
    with Pool() as p:
        rows = p.map(run_job, JOBS, chunksize=1)
    with open(OUT, "w") as f:
        json.dump(rows, f)
    by = {}
    for r in rows:
        by.setdefault((r["scenario"], r["util"], r["balancer"]), {})[r["seed"]] = r["p99"]

    def m(s, u, b):
        return sum(by[(s, u, b)].values()) / len(SEEDS)

    def gm(a, b, s, u):
        return math.exp(sum(math.log(by[(s, u, a)][k] / by[(s, u, b)][k]) for k in SEEDS)
                        / len(SEEDS))

    print("scenario util | p99: least_conn stock patched sed_true oracle"
          " | patched/sed_true  sed_true/oracle")
    for s in SC:
        for u in UTILS:
            print(f"{s:13s} {u:.2f} | {m(s, u, 'least_conn'):7.1f} {m(s, u, 'lt'):7.1f} "
                  f"{m(s, u, 'p123_b5_s3'):7.1f} {m(s, u, 'sed_true'):8.1f} {m(s, u, 'oracle'):7.1f}"
                  f" | {gm('p123_b5_s3', 'sed_true', s, u):.2f}x  {gm('sed_true', 'oracle', s, u):.2f}x")


if __name__ == "__main__":
    main()
