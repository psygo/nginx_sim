#!/usr/bin/env python3
"""H6 diagnosis: why does least_time lose to least_conn on bimodal service times?
Prints p99 for least_conn and least_time variants (alpha, bucket) on 4 equal servers.

  python3 -m research.pr.diag_h6
"""
from nginx_sim import Backend, LeastConn, LeastTime, Sim, classes_workload, rate_for
from nginx_sim.stats import mean_ci


def bks():
    return [Backend(i, 1, 1.0) for i in range(4)]


def main():
    wl = classes_workload([(0.9, 2.0), (0.1, 80.0)])
    for util in (0.5, 0.85):
        r = rate_for(util, bks(), wl)
        print(f"util={util}")
        for mk in [lambda: LeastConn(), lambda: LeastTime(), lambda: LeastTime(alpha=0.01),
                   lambda: LeastTime(alpha=0.002), lambda: LeastTime(bucket=100),
                   lambda: LeastTime(bucket=1000)]:
            p99 = [Sim(bks(), mk(), wl, r, 100000, seed=s).run()["p99"] for s in range(1, 6)]
            m, ci = mean_ci(p99)
            print(f"  {mk().name:24s} p99={m:7.1f} ±{ci:.1f}")


if __name__ == "__main__":
    main()
