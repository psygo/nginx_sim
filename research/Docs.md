# Research

The experiments run with the simulator, kept apart from the package: their scripts, every result, report and figure. Run them from the repository root, as modules:

    python3 -m research.pr.report_pr
    python3 -m research.explore.cost_routing report

Results are in [results/](results/): one JSON row per simulation job, as `nginx_sim.runner.run_job` returns it (the job's fields plus its latencies), Markdown reports next to them, and figures in [results/figs/](results/figs/) (light and dark, SVG and PNG). The real-nginx confirmations, the nginx patches and the decision log of rejected ideas are in [psygo/nginx_plus](https://github.com/psygo/nginx_plus).

## The least_time pull requests (`pr/`)

The simulated evidence for [nginx/nginx#2048](https://github.com/nginx/nginx/pull/2048) (fixed-point averages) and [nginx/nginx#2050](https://github.com/nginx/nginx/pull/2050) (`bucket=` and `smooth=`).

| script | what | results |
| --- | --- | --- |
| `experiments.py <name>...` | hypothesis sweeps H1 to H6, the alpha and EWMA studies, the staged patches, the bucket/smooth sweep, and the PR matrix (`pr`: 12 scenarios × 4 loads × 7 balancers, 20 paired seeds × 300,000 requests) | `sim_<name>.json` |
| `report_pr.py` | the PR report | [sim_pr.md](results/sim_pr.md), `fig_sim_*.svg` |
| `figs_pr.py` | the figures of #2048 | `figs/pr1_*` |
| `headroom.py` | patched `least_time` against references that know server speeds (`sed_true`) or also request costs (`oracle`) | `sim_headroom.json` |
| `diag_h6.py` | why `least_time` lost to `least_conn` on mixed request costs | printed |

The simulator's validation against queueing theory is [validation.md](results/validation.md) (`python3 validate.py`).

## Explorations (`explore/`)

Each was a pull request inside psygo/nginx_plus, which keeps the real-nginx parts. Every study uses 10 paired seeds × 200,000 requests unless its report says otherwise, and the robustness scenarios (`nginx_sim.scenarios.ROBUSTNESS`) where they apply.

| study | script | report | verdict |
| --- | --- | --- | --- |
| Worker processes with and without `zone` ([#1](https://github.com/psygo/nginx_plus/pull/1)) | `zone_workers.py` | [zone_workers_sim.md](results/zone_workers_sim.md) | Without `zone`, 4 workers make p99 worse: +16 to +36 % for `least_conn` and +11 to +20 % for patched `least_time` on real nginx; the simulator agrees. Material for a documentation note. |
| Learning how response time grows with load ([#2](https://github.com/psygo/nginx_plus/pull/2)) | `speed_estimator.py` | [speed_estimator.md](results/speed_estimator.md) | A hinge model with a configured worker count gives −9.5 % p99 against PR 2 over 72 cells, worst +15 % (`slowdown_ps` at 70 %). A candidate; open: losses on CPU-sharing backends at moderate load, and a real-nginx check. |
| Routing by request cost, learned from response times ([#3](https://github.com/psygo/nginx_plus/pull/3)) | `cost_routing.py` | [cost_routing.md](results/cost_routing.md) | Least outstanding work with route costs and server speeds learned from response times (`least_work_c`): −15 to −50 % p99 against PR 2 by kind of backend, worst cell −8 %. Confirmed on real nginx with a C module (HTTP and stream, one worker or several with `zone`): about −40 %. The strongest candidate. |
| Admission control and queueing at nginx ([#4](https://github.com/psygo/nginx_plus/pull/4)) | `admission.py` | [admission.md](results/admission.md) | `max_conns` and `queue` cut the tail a lot, but they already exist (`queue` in NGINX Plus): a documentation note at most. |
| Learning-augmented balancing with a floor ([#5](https://github.com/psygo/nginx_plus/pull/5)) | `learning_augmented.py` | [learning_augmented.md](results/learning_augmented.md) | Choosing within `least_time`'s shortlist bounds the damage of a bad predictor (+43 % worst, against +1625 % without the floor). Research only. |
| Unbiased `smooth=` weighting ([#6](https://github.com/psygo/nginx_plus/pull/6)) | `smooth_weighting.py` | [smooth_weighting.md](results/smooth_weighting.md) | The unbiased weightings give no better p99 (+0.4 to +1.9 %), so PR 2 stays as it is. Rejected. |

Each script's docstring lists its commands (`run`, `report`, `figs` and study-specific ones).

## Reproducibility

    python3 -m research.reproduce               # re-runs 3 stored jobs per results file
    python3 -m research.reproduce --per-file 10 --files sim_pr.json

It rebuilds jobs from stored rows, re-runs them and checks that every number comes out exactly the same; run it after any change to the simulator. When the code moved here, 207 of 232 sampled jobs reproduced exactly. The other 25 are all in seven files, which the tool skips unless given `--include-stale`:

- `sim_h1.json`, `sim_h2.json`, `sim_h3.json`, `sim_h5.json`, `sim_h6.json` and `sim_alpha.json`: the first day's hypothesis sweeps, run with an earlier version of the simulator;
- `cost_cal.json`: the calibration study of `cost_routing.py`, run with an earlier version of `LearnedCost`.

Re-running them gives p99 values a few percent different, with the code before the move as well as after it. The conclusions drawn from them were not re-checked with the current code. The evidence of the pull requests (`sim_pr.json`, `sim_sweep.json`, `sim_staged.json`, `sim_pr1_bucket.json`) and every exploration's results reproduce.

## Tests

`research/tests/` holds the tests that need a study's own workloads or scenarios; `python3 -m unittest` from the repository root runs them with the package's tests.
