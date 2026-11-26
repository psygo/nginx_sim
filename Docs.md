# lbsim: a simulator of nginx load balancing

lbsim is a discrete-event simulator of nginx's upstream load balancers. It reproduces nginx's own arithmetic rather than an idealized version of each algorithm: integer-millisecond timing, the rounding of the `least_time` averages, the 20 ms clustering, the 5000 ms cap, the `fail_timeout` decay, and smooth weighted round robin for ties. It is checked against exact queueing-theory results.

The point is to try a balancing idea in minutes, on many scenarios and with proper statistics, before writing C or setting up servers. When the load balancer is what is being studied, backends can be black boxes that hold each request for some time; what matters is when requests arrive, how much work each one is, and how each backend shares its capacity.

Python 3.9 or later, standard library only.

## Quick start

    python3 compare.py --list
    python3 compare.py hetero8 fast3 --util 0.7 0.85 --balancers lt least_conn p123_b5_s3

The second command runs each balancer on each scenario at 70 % and 85 % load, 10 seeds × 100,000 requests, and prints a table like this one:

| scenario | load | `lt` | `least_conn` | `p123_b5_s3` | `least_conn` vs base | `p123_b5_s3` vs base |
| --- | --- | --- | --- | --- | --- | --- |
| fast3 | 0.7 | 55.4 | 82.2 | 40.9 | +48 % [+31, +68] | -26 % [-32, -20] |

The first columns are p99 latency in ms. The last ones are the change against the first balancer, with a 95 % confidence interval.

**How the comparison works.** Every balancer of a cell sees exactly the same requests: a seed fixes the arrival times and the cost of each request. The change is the geometric mean of the per-seed ratios, with a t-distribution interval over seeds. This paired design is far more sensitive than comparing averages of independent runs.

Options: `--seeds`, `--n` (requests per run), `--workers` and `--no-zone` (several nginx worker processes, with or without shared state), `--baseline`, `--json FILE` (raw results), `--jobs` (processes).

## Model

- **Arrivals** are Poisson (an open-loop load generator). The rate is set from the target utilization of the group's total capacity.
- **Requests** have a cost in ms of work at speed 1: exponential, lognormal, or a mix of classes (for example 90 % 2 ms and 10 % 80 ms requests).
- **Backends** have `c` workers and a speed, and serve requests either first come, first served (a queue in front of `c` workers) or by processor sharing (all requests in progress share the CPU). A backend's speed can change during a run, to model a backend that slows down.
- **nginx worker processes:** each arrival goes to a random worker. With `zone`, all workers share one balancer state; without it, each worker has its own.
- **What nginx measures:** response time is `int(t_done) - int(t_dispatch)` in ms, as nginx computes it. Header time equals response time (small responses).

## Balancers

Ported from nginx 1.31.11 (`src/http/ngx_http_upstream_round_robin.c`, `modules/ngx_http_upstream_least_conn_module.c`, `ngx_http_upstream_random_module.c`, `ngx_http_upstream_least_time_module.c`):

| name | balancer |
| --- | --- |
| `rr` | round robin (smooth weighted) |
| `least_conn` | `least_conn` |
| `random_two` | `random two least_conn` |
| `lt` | `least_time header` |
| `lt_inflight` | `least_time header inflight` |

The `least_time` changes proposed in [nginx/nginx#2048](https://github.com/nginx/nginx/pull/2048) and [nginx/nginx#2050](https://github.com/nginx/nginx/pull/2050), with their exact integer arithmetic:

| name | balancer |
| --- | --- |
| `p1` | fixed-point averages (#2048) |
| `p12_b5` | `p1` plus `bucket=5ms` |
| `p123_b5_s3` | `p1` plus `bucket=5ms smooth=3s` (#2050) |
| `p123_b5_s10` | the same with `smooth=10s` |

For comparison: `sed` (shortest expected delay from measured service times), `peak_ewma` (as in Finagle and Linkerd) and `least_work` (least outstanding work, with exact request costs). Two references see what nginx cannot, so they show how much room is left: `sed_true` knows the true capacities, and `oracle` knows every request's remaining work.

## Scenarios

`python3 compare.py --list` prints them all. They are the scenarios behind the nginx pull requests above:

- **servers of unequal speed:** `fast3` and `slow3` (3 servers), `hetero8`, `big16`, `lognorm_het`;
- **equal servers (controls):** `homog8`, `fast3_homog`, `lognorm4`;
- **mixed cheap and costly requests:** `bimodal4`, `bimodal4_het`;
- **one server slowing to ¼ speed for 20 s:** `slowdown`, `slowdown_ps`, `slowdown_c4`. Their p99 is over the slow window.
- **robustness**, the same capacities with other kinds of backend: `hetero8_ps` and `fast3_ps` (processor sharing), `hetero8_c4` and `fast3_c4` (4 workers per server), and `mixed4` (one of each kind).

## Validation

`validate.py` runs the simulator on configurations whose answer is known in closed form, and compares mean and p99 latency with the formula:

- **M/M/1**, and random routing to identical servers, which splits into independent M/M/1 queues;
- **M/M/c**, using Erlang C;
- **M/G/1**, using the Pollaczek-Khinchine mean, for the bimodal and lognormal workloads;
- **processor sharing**, whose mean does not depend on the service distribution;
- **least_conn** on identical servers, which must lie between M/M/N and random routing.

    python3 validate.py                 # 20 seeds × 300,000 requests; writes results/validation.md

The current results are in [results/validation.md](results/validation.md).

## Tests

    python3 -m unittest discover -s tests

The tests pin down nginx's arithmetic:

- the 10 ms dead band of the integer averages, and its fixed-point fix;
- the bucket rounding, including the extra bucket nginx adds at exact multiples, and the 5000 ms cap.

They also check that runs are paired and deterministic, short versions of the queueing-theory checks, and that every scenario and balancer runs.

## Adding a balancer

Subclass `RoundRobin` (or any balancer in `lbsim.py`) and implement:

- `select(sim, peers, req, now)`, which returns the chosen peer;
- `on_dispatch(sim, p, req, now)`, called when the request is sent;
- `on_done(sim, p, req, now, rt)`, called when its response is measured.

Peer state such as `conns` and the averages lives in `PeerState`. Then add the balancer to `BALANCERS` in `scenarios.py`. Write a test first: a hand-computed case, or a closed-form result if one exists.

## Limitations

- **No network and no proxy overhead.** On a real nginx these add about 0.1 to 0.3 ms per request, so real latencies are slightly higher.
- **No keepalive pinning of client connections to worker processes.** Arrivals are spread over workers at random.
- **No failures:** `max_fails`, timeouts and health checks are not modelled.
- **Open-loop Poisson arrivals only.** There are no closed-loop clients and no bursts beyond Poisson.
- **One nginx instance.**

Results that matter should be confirmed on real nginx. For the pull requests above, a Linux benchmark with real nginx builds and Go backends matched the simulator within a few percent; it is in [psygo/nginx_plus](https://github.com/psygo/nginx_plus/tree/least-time-evidence), together with the full simulation reports.

## License

BSD-2-Clause, the license of nginx. See [LICENSE](LICENSE).
