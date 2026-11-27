#!/usr/bin/env python3
"""Bias in the weighting of `smooth=` (nginx/nginx#2050), and an unbiased alternative.

`smooth=` (nginx/nginx#2050) weights each response by w = min(1, max(0.01, elapsed / smooth)), where
`elapsed` is the time since the server's previous response. On a busy one-at-a-time
server, the gap before a response is roughly that response's own service time, so slow
responses get more weight than fast ones and the average is biased upward (an inspection
paradox). Measured on slow3 at 70 % load: +14 % on the busy 20 ms server and +36-41 % on
the moderately used 60 ms one (research/tests/test_smooth_weighting.py).

LeastTimeDispatchGap takes `elapsed` as the time between the previous request sent to the
server and this one, recorded when the request is sent. It does not depend on how long
the request takes, so the average is unbiased. In C this needs no new shared field: the
per-peer timestamp of patch 3 records the last dispatch instead of the last response,
and the gap travels in the per-request balancer data (ngx_http_upstream_lt_peer_data_t).

  python3 -m research.explore.smooth_weighting run      # 10 seeds x 200k
  python3 -m research.explore.smooth_weighting report   # results/smooth_weighting.md
"""
import math
import os
import sys

from nginx_sim import charts
from nginx_sim.balancers import LeastTimeDispatchGap, LeastTimeTypicalGap
from nginx_sim.catalog import register_balancer_resolver
from nginx_sim.scenarios import ROBUSTNESS, SCENARIOS
from nginx_sim.stats import fmt_ratio, paired_ratio
from research.common import FIGS, RESULTS, index, load, mean, run_jobs


@register_balancer_resolver
def _gap_weighted(name):
    """"pd_b<bucket>_s<smooth ms|0>[_i]": LeastTimeDispatchGap; "pt_...": LeastTimeTypicalGap."""
    if not name.startswith(("pd_", "pt_")):
        return None
    cls = LeastTimeDispatchGap if name.startswith("pd_") else LeastTimeTypicalGap
    parts = name[3:].split("_")
    b, s = int(parts[0][1:]), int(parts[1][1:])
    return cls(bucket=b, smooth=s or None, inflight="i" in parts[2:])



PR_SCEN = ["fast3", "slow3", "hetero8", "big16", "lognorm_het", "bimodal4",
           "bimodal4_het", "slowdown", "slowdown_ps", "homog8", "fast3_homog", "lognorm4"]
UTILS = (0.5, 0.7, 0.85, 0.95)
BALS = ["lt", "least_conn", "p123_b5_s3", "pd_b5_s3000", "pt_b5_s3000",
        "pb5_s10000", "pd_b5_s10000", "pt_b5_s10000"]


def jobs():
    return [dict(scenario=sc, util=u, balancer=b, seed=k, n=200_000)
            for sc in PR_SCEN + ROBUSTNESS for u in UTILS for b in BALS for k in range(1, 11)]


def report():
    by = index(load("smooth_weighting.json"))
    cols = [("pd_b5_s3000", "p123_b5_s3", "dispatch-gap vs patch 3 (smooth=3s)"),
            ("pd_b5_s10000", "pb5_s10000", "dispatch-gap vs patch 3 (smooth=10s)"),
            ("pt_b5_s3000", "p123_b5_s3", "typical-gap vs patch 3 (smooth=3s)"),
            ("pt_b5_s10000", "pb5_s10000", "typical-gap vs patch 3 (smooth=10s)"),
            ("pd_b5_s3000", "lt", "dispatch-gap smooth=3s vs stock"),
            ("p123_b5_s3", "lt", "patch 3 smooth=3s vs stock"),
            ("pt_b5_s3000", "lt", "typical-gap smooth=3s vs stock"),
            ("pd_b5_s3000", "least_conn", "dispatch-gap smooth=3s vs least_conn")]
    md = ["# `smooth` weighting: patch 3 vs two unbiased weightings", "",
          "See the docstring of `research/explore/smooth_weighting.py`. 10 paired seeds × 200,000 "
          "requests; p99 ratios, geometric mean with 95 % CI (slowdown scenarios: p99 over the "
          "slow window). All variants use bucket=5ms.", "",
          "| scenario | load | " + " | ".join(c[2] for c in cols) + " |",
          "| --- | --- |" + " --- |" * len(cols)]
    summ = {c[2]: [] for c in cols}
    for sc in PR_SCEN + ROBUSTNESS:
        for u in UTILS:
            cells = []
            for a, b, label in cols:
                r = paired_ratio(by[(sc, u, a)], by[(sc, u, b)])
                summ[label].append((r[0], f"{sc}@{u}"))
                cells.append(fmt_ratio(r))
            md.append(f"| {sc} | {u} | " + " | ".join(cells) + " |")
    md += ["", "## Summary over all cells", "", "| comparison | geometric mean | best | worst |",
           "| --- | --- | --- | --- |"]
    for label, rs in summ.items():
        g = math.exp(mean(math.log(r) for r, _ in rs))
        lo, hi = min(rs), max(rs)
        md.append(f"| {label} | {(g - 1) * 100:+.1f} % | {(lo[0] - 1) * 100:+.0f} % ({lo[1]}) | "
                  f"{(hi[0] - 1) * 100:+.0f} % ({hi[1]}) |")
    md += ["", "Robustness scenarios:", ""] + [f"- `{k}`: {SCENARIOS[k]['description']}" for k in ROBUSTNESS] + [""]
    out = os.path.join(RESULTS, "smooth_weighting.md")
    with open(out, "w") as f:
        f.write("\n".join(md))
    print(out)


def figs():
    """results/figs/smooth_weighting-{light,dark}.png"""
    by = index(load("smooth_weighting.json"))
    comps = [("pd_b5_s3000", "p123_b5_s3", "dispatch gap, smooth=3s"),
             ("pt_b5_s3000", "p123_b5_s3", "typical gap, smooth=3s"),
             ("pd_b5_s10000", "pb5_s10000", "dispatch gap, smooth=10s"),
             ("pt_b5_s10000", "pb5_s10000", "typical gap, smooth=10s")]
    avg, worst = [], []
    for a, b, _ in comps:
        rs = [paired_ratio(by[(sc, u, a)], by[(sc, u, b)])[0] for sc in PR_SCEN + ROBUSTNESS for u in UTILS]
        avg.append((math.exp(mean(math.log(r) for r in rs)) - 1) * 100)
        worst.append((max(rs) - 1) * 100)

    def fig(t):
        return charts.grouped_bars(
            t, "Removing the bias of smooth= does not help the tail",
            ["Two unbiased weightings vs patch 3's, which over-weights slow responses on busy servers.",
             "p99 change over 18 scenarios × 4 loads, 10 paired seeds each; above 0 is worse."],
            [c[2] for c in comps], [("average", avg, 0), ("worst cell", worst, 1)],
            "p99 change vs patch 3 (same smooth)", label_series=[0, 1], label_w=200)
    charts.render(fig, "smooth_weighting", FIGS)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        run_jobs(jobs(), "smooth_weighting.json")
        report()
    elif cmd == "figs":
        figs()
    else:
        report()
