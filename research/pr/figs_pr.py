#!/usr/bin/env python3
"""Simulation figures for nginx/nginx#2048, from stored results (the real-nginx figures
of #2050 are made in psygo/nginx_plus, bench/linux/figs_pr2.py).

  python3 -m research.pr.figs_pr     # research/results/figs/pr1_*.png (light and dark)

pr1_averages  the dead band: nginx's integer average vs fixed point, same samples
pr1_bucket    bucket=5ms with integer vs fixed-point averages (sim_pr1_bucket.json)
"""
import json
import os
import random

from nginx_sim import LeastTimePatch, charts, ewma
from nginx_sim.stats import paired_ratio
from research.common import FIGS as OUT, RESULTS as RES


def averages_series(n=2000, seed=1):
    """A server answering in about 2 ms (exponential, measured in whole ms as nginx does),
    with one response in a hundred taking 40 ms. Both averages see the same samples."""
    rng = random.Random(seed)
    lt = LeastTimePatch()
    a_int = a_fp = 0
    pts_int, pts_fp, samples = [], [], []
    for i in range(1, n + 1):
        v = 40 if rng.random() < 0.01 else int(rng.expovariate(1 / 2.0))
        samples.append(v)
        a_int = ewma(a_int, v)
        a_fp = lt.avg(a_fp, v, 0.05)
        if i % 10 == 0 or i == 1:
            pts_int.append((i, a_int))
            pts_fp.append((i, a_fp / lt.SCALE))
    return pts_int, pts_fp, sum(samples) / len(samples)


def fig_pr1_averages(t):
    pts_int, pts_fp, actual = averages_series()
    return charts.line_chart(
        t, "least_time's average for a server answering in about 2 ms",
        ["The same responses (one in a hundred takes 40 ms), averaged as nginx does today and with",
         "this change. A response moves the integer average only if it differs by 10 ms or more."],
        [("current: whole milliseconds", pts_int, 1, "stuck at 10 ms"),
         ("this change: 1/64 ms", pts_fp, 0, None)],
        "responses", "average (ms)", ref=(actual, f"actual mean {actual:.1f} ms"))


def pr1_bucket_rows():
    rows = json.load(open(os.path.join(RES, "sim_pr1_bucket.json")))
    by = {}
    for r in rows:
        by.setdefault((r["scenario"], r["util"], r["balancer"]), {})[r["seed"]] = r["p99"]
    cells = [("fast3", 0.5, "3 servers, 2/6/15 ms, 50 % load"),
             ("fast3", 0.7, "3 servers, 2/6/15 ms"),
             ("hetero8", 0.7, "8 servers of unequal speed"),
             ("big16", 0.7, "16 servers of unequal speed"),
             ("lognorm_het", 0.7, "8 unequal servers, lognormal")]
    out = []
    for sc, u, label in cells:
        base = by[(sc, u, "lt")]
        a = (paired_ratio(by[(sc, u, "lt_b5")], base)[0] - 1) * 100
        b = (paired_ratio(by[(sc, u, "p12_b5")], base)[0] - 1) * 100
        out.append((label, a, b))
    return out


def fig_pr1_bucket(t):
    return charts.dumbbell(
        t, "A 5 ms bucket only pays off with this change",
        ["p99 change vs stock least_time with bucket=5ms (the follow-up pull request);",
         "simulation, 70 % load unless noted, 10 paired seeds × 200,000 requests"],
        pr1_bucket_rows(), ("integer averages", "this change"), "p99 change vs stock least_time")


def main():
    for name, fn in (("pr1_averages", fig_pr1_averages), ("pr1_bucket", fig_pr1_bucket)):
        charts.render(fn, name, OUT)
        print(name)
    for label, a, b in pr1_bucket_rows():
        print(f"  pr1_bucket {label}: integer {a:+.0f} %, this change {b:+.0f} %")


if __name__ == "__main__":
    main()
