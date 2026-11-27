# nginx_sim

A discrete-event simulator of nginx's upstream load balancers that reproduces nginx's own arithmetic rather than an idealized version of each algorithm: integer-millisecond timing, the rounding of `least_time`'s averages, its 20 ms buckets and 5000 ms cap, the `fail_timeout` decay, and smooth weighted round robin for ties. It is checked against exact queueing-theory results.

It exists to try a balancing idea in minutes, on many scenarios and with paired statistics, before writing C or setting up servers. It produced the simulated evidence for two pull requests to nginx: [nginx/nginx#2048](https://github.com/nginx/nginx/pull/2048) (fixed-point averages in `least_time`) and [nginx/nginx#2050](https://github.com/nginx/nginx/pull/2050) (its `bucket=` and `smooth=` parameters). A Linux benchmark on real nginx matched it within a few percent.

Python 3.9 or later, standard library only.

## Quick start

    python3 compare.py --list
    python3 compare.py hetero8 fast3 --util 0.7 0.85 --balancers lt least_conn p123_b5_s3
    python3 -m unittest

The second command compares stock `least_time`, `least_conn` and the patched `least_time` on two scenarios at 70 % and 85 % load, and prints p99 latencies with the paired change against the first balancer and its 95 % confidence interval.

## What's here

- `nginx_sim/`: the simulator. The model, nginx's balancers ported line by line from the C code, candidate and reference balancers, and the named scenarios, one class per module.
- `compare.py`: compares balancers on scenarios, paired by seed. `validate.py` checks the simulator against queueing theory.
- `research/`: the experiments run with the simulator, with every result, report and figure.

## Documentation

- [Docs.md](Docs.md): the model, the balancers, the scenarios, the validation, how to add a balancer, and the limitations.
- [research/Docs.md](research/Docs.md): the studies and their verdicts.
- [psygo/nginx_plus](https://github.com/psygo/nginx_plus): the nginx patches and the real-nginx benchmarks.

## License

BSD-2-Clause, the license of nginx. See [LICENSE](LICENSE).
