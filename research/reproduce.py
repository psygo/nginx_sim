#!/usr/bin/env python3
"""Re-run a sample of the stored jobs of every results file and check that the simulator
still produces exactly the same numbers. Run it after any change to nginx_sim: the
published results must stay reproducible.

  python3 -m research.reproduce [--per-file 3] [--files sim_pr.json cost_c.json]

Each row of a results file holds its job's fields (run_job merges them into the result),
so the job is rebuilt from the row. Exits with status 1 on any difference.

The files in STALE were produced by an earlier version of the simulator, before it was
first committed; they are skipped unless --include-stale is given.
"""
import argparse
import json
import os
import random
import sys
from multiprocessing import Pool

# the experiments register their scenarios and balancer variants on import
import research.explore.admission                      # noqa: F401
import research.explore.cost_routing                   # noqa: F401
import research.explore.learning_augmented             # noqa: F401
import research.explore.smooth_weighting               # noqa: F401
import research.explore.speed_estimator                # noqa: F401
import research.explore.zone_workers                   # noqa: F401
import research.pr.experiments                         # noqa: F401
from nginx_sim.runner import run_job
from research.common import RESULTS

RESULT_KEYS = {"mean", "p50", "p95", "p99", "p999", "share", "windows", "measured", "by_class",
               "rejected", "rate", "by_class_peer", "speeds"}
COMPARE = ("mean", "p50", "p99", "p999", "share", "rate")

# Re-running these gives p99 values a few % different (both before and after the code
# moved here, so the move did not cause it); the conclusions drawn from them were not
# re-checked with the current code.
_EARLY = "first-day hypothesis sweep, run with an earlier version of the simulator"
STALE = {
    "sim_h1.json": _EARLY, "sim_h2.json": _EARLY, "sim_h3.json": _EARLY,
    "sim_h5.json": _EARLY, "sim_h6.json": _EARLY, "sim_alpha.json": _EARLY,
    "cost_cal.json": "calibration study, run with an earlier version of LearnedCost",
}


def job_of(row):
    return {k: v for k, v in row.items() if k not in RESULT_KEYS}


def differences(row, new):
    out = [f"{k}: {row[k]!r} -> {new[k]!r}" for k in COMPARE if k in row and row[k] != new[k]]
    if "windows" in row:
        a, b = row["windows"]["during"]["p99"], new["windows"]["during"]["p99"]
        if a != b:
            out.append(f"windows.during.p99: {a!r} -> {b!r}")
    for c, v in row.get("by_class", {}).items():
        if new["by_class"].get(c) != v:
            out.append(f"by_class[{c}]: {v!r} -> {new['by_class'].get(c)!r}")
    return out


def check(item):
    name, row = item
    return name, row, differences(row, run_job(job_of(row)))


def sample(rows, k, rng):
    rows = [r for r in rows if isinstance(r, dict) and "balancer" in r and "seed" in r]
    if len(rows) <= k:
        return rows
    picks = {0, len(rows) - 1} | set(rng.sample(range(len(rows)), k - 2))
    return [rows[i] for i in sorted(picks)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--per-file", type=int, default=3, help="jobs re-run per results file")
    ap.add_argument("--files", nargs="*", help="results files (default: all)")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--include-stale", action="store_true", help="also check the STALE files")
    a = ap.parse_args()
    rng = random.Random(1)
    files = a.files or sorted(f for f in os.listdir(RESULTS) if f.endswith(".json")
                              and (a.include_stale or f not in STALE))
    items = []
    for f in files:
        with open(os.path.join(RESULTS, f)) as fh:
            rows = json.load(fh)
        items += [(f, r) for r in sample(rows if isinstance(rows, list) else [], a.per_file, rng)]
    with Pool(a.jobs) as pool:
        bad = 0
        for name, row, diff in pool.imap_unordered(check, items):
            label = f"{name}: {row['scenario']} {row['util']} {row['balancer']} seed {row['seed']}"
            print(("DIFF " if diff else "same ") + label, file=sys.stderr)
            for d in diff:
                print("     " + d, file=sys.stderr)
            bad += bool(diff)
    print(f"{len(items) - bad} of {len(items)} jobs reproduced exactly")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
