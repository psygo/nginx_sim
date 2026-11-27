"""Shared helpers for the experiments in research/.

Results are JSON files in research/results, one row per simulation job as
nginx_sim.runner.run_job returns it; reports are Markdown next to them, figures in
research/results/figs. Run experiments from the repository root as modules, for example
`python3 -m research.explore.cost_routing report`.
"""
import json
import os
import sys
import time
from multiprocessing import Pool

from nginx_sim.runner import p99, run_job

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "research", "results")
FIGS = os.path.join(RESULTS, "figs")


def _map_progress(fn, jobs, procs, label):
    """pool.imap keeps job order; prints "label: done/total (elapsed)" to stderr about every 5 %."""
    t0, rows, total = time.time(), [], len(jobs)
    step = max(1, total // 20)
    with Pool(procs) as pool:
        for i, r in enumerate(pool.imap(fn, jobs, chunksize=1), 1):
            rows.append(r)
            if i % step == 0 or i == total:
                el = time.time() - t0
                eta = el / i * (total - i)
                print(f"{label}: {i}/{total} ({el / 60:.1f} min, eta {eta / 60:.1f} min)",
                      file=sys.stderr, flush=True)
    return rows


def run_jobs(jobs, out, procs=None, label=None):
    """Run nginx_sim.runner.run_job over jobs in parallel; write the rows to
    research/results/<out> and return them."""
    rows = _map_progress(run_job, jobs, procs, label or out)
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, out), "w") as f:
        json.dump(rows, f)
    return rows


def load(out):
    with open(os.path.join(RESULTS, out)) as f:
        return json.load(f)


def index(rows, metric=p99):
    """{(scenario, util, balancer): {seed: value}}"""
    by = {}
    for r in rows:
        by.setdefault((r["scenario"], r["util"], r["balancer"]), {})[r["seed"]] = metric(r)
    return by


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)
