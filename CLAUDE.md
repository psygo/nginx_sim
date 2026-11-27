# nginx_sim

A discrete-event simulator of nginx's upstream load balancing that reproduces nginx's own arithmetic, and the experiments run with it. It holds the simulated evidence for the `least_time` pull requests to nginx (nginx/nginx#2048 and #2050) and for the explorations after them. The nginx patches, the real-nginx benchmarks and the decision log of rejected ideas live in psygo/nginx_plus; everything simulator-related lives here, and only here.

## North stars

- **Reproduce nginx, not an idealization.** The nginx balancers are line-by-line ports of the C code, with integer milliseconds, rounding, caps and tie breaking. A change to a port says which C code it mirrors.
- **Stay validated.** `validate.py` checks the simulator against exact queueing-theory results; keep it inside the confidence intervals.
- **Keep published results reproducible.** After any change to `nginx_sim/`, run `python3 -m research.reproduce`: stored jobs must come out exactly the same. A change that is meant to alter results re-runs the affected experiments and says so in the commit.
- **Keep failed experiments.** An idea that doesn't work keeps its script, results and report, with the verdict in `research/Docs.md`.

## Layout

- `nginx_sim/`: the package. The model (`sim.py`, `backend.py`, `request.py`, `peer_state.py`), nginx's arithmetic, workloads, `balancers/`, the named scenarios and balancers (`scenarios.py`, `catalog.py`), the job runner, statistics and charts.
- `compare.py`, `validate.py`: command-line tools.
- `tests/`: tests of the package.
- `research/`: experiments and their results, kept apart from the package. `pr/` holds the evidence for the nginx pull requests, `explore/` the explorations, `results/` every result, report and figure, `tests/` tests that need a study's own workloads or scenarios.

## One class per file

Every class lives in its own module, named after the class in snake_case: `LeastTimePatch` is in `least_time_patch.py`. The one exception is `Random`, which is in `random_balancer.py` so that it doesn't read as the standard library's `random`. This applies everywhere, tests included: one `TestCase` per file (`TestLeastWorkC` in `test_least_work_c.py`), and test helper classes in their own modules (`tests/fake_sim.py`). Functions and constants may share a module (`workloads.py`, `stats.py`). No nested classes.

## No duplicated code

There is one copy of each scenario, balancer, statistic and chart helper. Experiments use the package's (`nginx_sim.scenarios`, `nginx_sim.catalog`, `nginx_sim.runner`, `nginx_sim.stats`, `nginx_sim.charts`) and add only what is theirs: they register variants with `register_balancer()` or `register_balancer_resolver()`, and scenario families with `register_scenario_resolver()`, at module top level.

## Test-driven development

Write the failing test first, then the code that makes it pass, then clean up. A new balancer or model gets a test before it is used in experiments: a known closed-form result, or a tiny hand-computed case. `python3 -m unittest` from the repository root runs every test (`tests/` and `research/tests/`); keep it passing.

## Running

- Run everything from the repository root. Run experiments as modules (`python3 -m research.explore.cost_routing report`), not as files.
- Python 3.9 or later, standard library only. Charts need `rsvg-convert` for PNG.
- Experiments use every CPU. Don't start long runs while psygo/nginx_plus benchmarks are running on the same machine: they need an idle host.

## Markdown

Don't hard-wrap Markdown: write each paragraph or list item on a single line and let the editor wrap it. GitHub renders line breaks in descriptions as visible breaks. Commit messages wrap at 72 columns.

## Conventions

- Docs go in `Docs.md` (the package) and `research/Docs.md` (the studies). `README.md` is only the front page: what the project is, a quick start and links to those two, without repeating them (the user asked for it on 2026-11-27, an exception to their usual no-README rule). Never create `TODO.md`.
- Keep the Claude co-authorship line on commits.
- This is a public repository: no local paths or personal details in any file.
