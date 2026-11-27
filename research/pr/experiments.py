#!/usr/bin/env python3
"""Hypothesis sweeps behind nginx/nginx#2048 and #2050 (H1..H6, the alpha and EWMA
studies, the staged patches, the bucket/smooth sweep and the PR evidence matrix).
Writes research/results/sim_<name>.json.

  python3 -m research.pr.experiments [h1 h2 ...] [--seeds 5] [--n 100000] [--jobs 8]

The PR matrix (`pr`) is reported by research.pr.report_pr.
"""
import argparse
import json
import os
from multiprocessing import Pool

from nginx_sim.balancers import (LeastTime, LeastTimePatch, LeastWork, PeakEWMA,
                                 RandomTwoLeastTime)
from nginx_sim.catalog import register_balancer
from nginx_sim.runner import run_job
from research.common import RESULTS

# variants beyond the named balancers of nginx_sim.catalog; "pb<bucket>_s<smooth>"
# names (the sweep) are resolved by the catalog
VARIANTS = {
    "lt_b10": lambda: LeastTime(bucket=10),
    "lt_b5": lambda: LeastTime(bucket=5),
    "lt_b1": lambda: LeastTime(bucket=1),
    "lt_rel": lambda: LeastTime(bucket=1, relative=0.25),
    "lt_inflight_b1": lambda: LeastTime(inflight=True, bucket=1),
    "lt_nodecay": lambda: LeastTime(decay=False),
    "lt_a01": lambda: LeastTime(alpha=0.01),
    "lt_b1_a01": lambda: LeastTime(bucket=1, alpha=0.01),
    "lt_b5_a02": lambda: LeastTime(bucket=5, alpha=0.02),
    "lt_b1_fp": lambda: LeastTime(bucket=1, precise=True),
    "lt_b1_a02_fp": lambda: LeastTime(bucket=1, alpha=0.02, precise=True),
    "lt_b1_a01_fp": lambda: LeastTime(bucket=1, alpha=0.01, precise=True),
    "lt_b1_a005_fp": lambda: LeastTime(bucket=1, alpha=0.005, precise=True),
    "lt_b1_a01_tau1s": lambda: LeastTime(bucket=1, alpha=0.01, tau=1000, precise=True),
    "lt_b1_a01_tau3s": lambda: LeastTime(bucket=1, alpha=0.01, tau=3000, precise=True),
    "lt_b1_a005_tau1s": lambda: LeastTime(bucket=1, alpha=0.005, tau=1000, precise=True),
    # staged upstream patches: fixed point alone, then bucket, then alpha/tau
    "lt_fp": lambda: LeastTime(precise=True),
    "lt_fp_a01_tau3s": lambda: LeastTime(alpha=0.01, tau=3000, precise=True),
    "lt_b5_fp": lambda: LeastTime(bucket=5, precise=True),
    "lt_b5_a01_tau3s": lambda: LeastTime(bucket=5, alpha=0.01, tau=3000, precise=True),
    "r2_lt": lambda: RandomTwoLeastTime(),
    "r2_lt_b1": lambda: RandomTwoLeastTime(bucket=1),
    "peak_ewma_1s": lambda: PeakEWMA(tau=1000),
    "p2c_peak_ewma": lambda: PeakEWMA(tau=10000, two=True),
    "least_work_ls": lambda: LeastWork(learn_speed=True),
    "p13_s3": lambda: LeastTimePatch(smooth=3000),
    "p123_b5_s3_inflight": lambda: LeastTimePatch(inflight=True, bucket=5, smooth=3000),
}
for _name, _factory in VARIANTS.items():
    register_balancer(_name, _factory)


# --------------------------------------------------------------------------
# Experiment definitions
# --------------------------------------------------------------------------

UTILS = [0.5, 0.7, 0.85, 0.95]


def jobs_for(h, seeds, n):
    J = []

    def add(**kw):
        for s in range(1, seeds + 1):
            J.append(dict(seed=s, n=n, **kw))

    if h == "h1":
        bals = ["least_conn", "lt", "lt_b10", "lt_b5", "lt_b1", "lt_rel",
                "lt_inflight", "lt_inflight_b1", "lt_nodecay"]
        for sc in ["fast3", "slow3", "fast3_homog"]:
            for u in UTILS:
                for b in bals:
                    add(h=h, scenario=sc, util=u, balancer=b)
    elif h == "h2":
        for sc in ["homog8", "hetero8"]:
            for u in [0.7, 0.9]:
                for b in ["least_conn", "lt", "lt_b1", "random_two", "r2_lt_b1"]:
                    for k in [1, 2, 4, 8, 16]:
                        for shared in ([True, False] if k > 1 else [True]):
                            add(h=h, scenario=sc, util=u, balancer=b,
                                workers=k, shared=shared)
    elif h == "h3":
        for sc in ["slowdown", "slowdown_c4", "slowdown_ps"]:
            for u in [0.3, 0.7]:
                for b in ["least_conn", "lt", "lt_b1", "lt_inflight_b1", "sed",
                          "peak_ewma", "peak_ewma_1s"]:
                    add(h=h, scenario=sc, util=u, balancer=b)
    elif h == "h5":
        for sc in ["big4", "big16", "big64"]:
            for u in [0.7, 0.9]:
                for b in ["least_conn", "random_two", "lt", "lt_b1", "r2_lt",
                          "r2_lt_b1", "p2c_peak_ewma"]:
                    for k, shared in [(1, True), (8, False)]:
                        add(h=h, scenario=sc, util=u, balancer=b,
                            workers=k, shared=shared)
    elif h == "h6":
        for sc in ["bimodal4", "bimodal4_het"]:
            for u in UTILS:
                for b in ["least_conn", "lt", "lt_b1", "sed", "peak_ewma",
                          "oracle"]:
                    add(h=h, scenario=sc, util=u, balancer=b)
                for sigma in [0.0, 0.5, 1.0]:
                    b = "least_work" if sc == "bimodal4" else "least_work_ls"
                    add(h=h, scenario=sc, util=u, balancer=b, sigma=sigma)
    elif h == "alpha":
        for sc, u in [("fast3", 0.7), ("hetero8", 0.7), ("slowdown", 0.7),
                      ("bimodal4", 0.5), ("bimodal4", 0.85),
                      ("bimodal4_het", 0.7), ("big16", 0.7)]:
            for b in ["least_conn", "lt", "lt_a01", "lt_b1", "lt_b1_a01",
                      "lt_b5", "lt_b5_a02"]:
                add(h=h, scenario=sc, util=u, balancer=b)
    elif h == "ewma":
        for sc, u in [("fast3", 0.5), ("fast3", 0.85), ("slow3", 0.7),
                      ("hetero8", 0.7), ("hetero8", 0.9), ("slowdown", 0.3),
                      ("slowdown", 0.7), ("slowdown_ps", 0.7),
                      ("bimodal4", 0.5), ("bimodal4", 0.85),
                      ("bimodal4_het", 0.7), ("big16", 0.7),
                      ("fast3_homog", 0.85)]:
            for b in ["least_conn", "lt", "lt_b1", "lt_b1_a01", "lt_b1_fp",
                      "lt_b1_a02_fp", "lt_b1_a01_fp", "lt_b1_a005_fp",
                      "lt_b1_a01_tau1s", "lt_b1_a01_tau3s",
                      "lt_b1_a005_tau1s"]:
                add(h=h, scenario=sc, util=u, balancer=b)
    elif h == "pr":
        # evidence matrix for the nginx PRs: every scenario x utilization,
        # paired seeds (same arrivals and costs for every balancer)
        for sc in ["fast3", "slow3", "hetero8", "big16", "lognorm_het",
                   "bimodal4", "bimodal4_het", "slowdown", "slowdown_ps",
                   "homog8", "fast3_homog", "lognorm4"]:
            for u in UTILS:
                for b in ["rr", "least_conn", "lt", "p1", "p12_b5",
                          "p123_b5_s3", "p13_s3"]:
                    add(h=h, scenario=sc, util=u, balancer=b)
    elif h == "sweep":
        # parameter choice for bucket= and smooth=
        for sc, u in [("fast3", 0.7), ("slow3", 0.7), ("hetero8", 0.85),
                      ("lognorm_het", 0.7), ("bimodal4", 0.7),
                      ("bimodal4_het", 0.7), ("slowdown", 0.7),
                      ("homog8", 0.85)]:
            for b in [1, 2, 5, 10, 20]:
                for s in [0, 1000, 3000, 10000]:
                    add(h=h, scenario=sc, util=u, balancer=f"pb{b}_s{s}")
            add(h=h, scenario=sc, util=u, balancer="least_conn")
            add(h=h, scenario=sc, util=u, balancer="lt")
    elif h == "staged":
        for sc, u in [("fast3", 0.5), ("fast3", 0.85), ("slow3", 0.7),
                      ("hetero8", 0.7), ("hetero8", 0.9), ("slowdown", 0.7),
                      ("slowdown_ps", 0.7), ("bimodal4", 0.5),
                      ("bimodal4", 0.85), ("bimodal4_het", 0.7),
                      ("big16", 0.7), ("fast3_homog", 0.85), ("homog8", 0.85)]:
            for b in ["least_conn", "lt", "lt_fp", "lt_fp_a01_tau3s",
                      "lt_b5_fp", "lt_b5_a01_tau3s", "lt_b1_fp",
                      "lt_b1_a01_tau3s"]:
                add(h=h, scenario=sc, util=u, balancer=b)
    return J


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hyps", nargs="*", default=["h1", "h2", "h3", "h5", "h6"])
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--n", type=int, default=100000)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    o = ap.parse_args()
    os.makedirs(RESULTS, exist_ok=True)
    with Pool(o.jobs) as pool:
        for h in o.hyps:
            J = jobs_for(h, o.seeds, o.n)
            res = pool.map(run_job, J, chunksize=1)
            with open(os.path.join(RESULTS, f"sim_{h}.json"), "w") as f:
                json.dump(res, f)
            print(f"## {h}: {len(res)} runs\n")


if __name__ == "__main__":
    main()
