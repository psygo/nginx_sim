"""Tests for lbsim.  python3 -m unittest discover -s tests  (from the repository root)"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import compare                                                     # noqa: E402
import scenarios                                                   # noqa: E402
from lbsim import (EPOCH_S, Backend, LeastConn, LeastTime, LeastTimePatch,  # noqa: E402
                   PeerState, Random, Sim, classes_workload, ewma, exp_workload, rate_for)


def peer(header_time, conns=0):
    p = PeerState(0)
    p.header_time = header_time
    p.conns = conns
    p.checked = EPOCH_S                    # no fail_timeout decay at now = 0
    return p


class TestNginxArithmetic(unittest.TestCase):
    def test_integer_average_has_a_10ms_dead_band(self):
        # nginx: avg = (msec_t) (0.5 + v * 0.05 + avg * 0.95). From 10 ms, 2 ms samples
        # give 10.1, truncated to 10, forever (fixed by nginx/nginx#2048).
        avg = 10
        for _ in range(1000):
            avg = ewma(avg, 2)
        self.assertEqual(avg, 10)
        self.assertLess(ewma(10, 2, precise=True), 10)

    def test_fixed_point_average_converges(self):
        lt, avg = LeastTimePatch(), 10 * LeastTimePatch.SCALE
        for _ in range(1000):
            avg = lt.avg(avg, 2, 0.05)
        self.assertLessEqual(abs(avg - 2 * LeastTimePatch.SCALE), 10)   # within 1/6 ms

    def test_bucket_rounds_up_and_adds_a_bucket_at_multiples(self):
        lt = LeastTime()
        self.assertEqual(lt.eta(None, peer(4), 0.0, 20), 20)
        self.assertEqual(lt.eta(None, peer(4, conns=2), 0.0, 20), 60)    # x (1 + conns)
        self.assertEqual(lt.eta(None, peer(20), 0.0, 20), 40)           # as nginx does
        self.assertEqual(lt.eta(None, peer(9000), 0.0, 20), 5000)        # the 5000 ms cap

    def test_patched_eta_uses_the_configured_bucket(self):
        lt = LeastTimePatch(bucket=5)
        self.assertEqual(lt.eta(None, peer(3 * lt.SCALE), 0.0, 5), 5)
        self.assertEqual(lt.eta(None, peer(round(4.7 * lt.SCALE)), 0.0, 5), 10)   # 4.7 -> 5 -> 10


class TestPairing(unittest.TestCase):
    def test_same_seed_same_requests_for_every_balancer(self):
        def arrivals(bal):
            bks = [Backend(i, 1, s) for i, s in enumerate([2, 1, 0.5])]
            wl = exp_workload(10.0)
            sim = Sim(bks, bal, wl, rate_for(0.7, bks, wl), 5000, seed=9, warmup=0.0)
            sim.run()
            return sorted(x[0] for x in sim.done)
        self.assertEqual(arrivals(LeastTime()), arrivals(LeastConn()))

    def test_runs_are_deterministic(self):
        job = dict(scenario="bimodal4_het", util=0.85, balancer="p123_b5_s3", seed=4, n=5000)
        self.assertEqual(scenarios.run_job(dict(job)), scenarios.run_job(dict(job)))


class TestQueueingTheory(unittest.TestCase):
    """Short versions of validate.py, which runs 20 seeds x 300,000 requests."""

    def mean_latency(self, backends, workload, util, bal, seeds=4, n=40000):
        out = []
        for s in range(1, seeds + 1):
            bks = backends()
            sim = Sim(bks, bal(), workload, rate_for(util, bks, workload), n, seed=s)
            out.append(sim.run()["mean"])
        return sum(out) / len(out)

    def test_mm1_mean(self):
        m = self.mean_latency(lambda: [Backend(0, 1, 1.0)], exp_workload(10.0), 0.5, LeastConn)
        self.assertLess(abs(m - 20.0) / 20.0, 0.05)                   # S / (1 - rho)

    def test_processor_sharing_is_insensitive_to_the_service_distribution(self):
        wl = classes_workload([(0.9, 2.0), (0.1, 80.0)])              # mean 9.8 ms
        m = self.mean_latency(lambda: [Backend(0, 1, 1.0, "ps")], wl, 0.5, LeastConn)
        self.assertLess(abs(m - 19.6) / 19.6, 0.06)                   # E[S] / (1 - rho)

    def test_random_routing_splits_into_independent_mm1(self):
        m = self.mean_latency(lambda: [Backend(i, 1, 1.0) for i in range(4)],
                              exp_workload(10.0), 0.6, lambda: Random())
        self.assertLess(abs(m - 25.0) / 25.0, 0.05)


class TestCatalog(unittest.TestCase):
    def test_every_scenario_runs(self):
        for name in scenarios.SCENARIOS:
            r = scenarios.run_job(dict(scenario=name, util=0.7, balancer="lt", seed=1, n=3000))
            self.assertGreater(scenarios.p99(r), 0.0, name)

    def test_every_balancer_runs(self):
        for name in scenarios.BALANCERS:
            r = scenarios.run_job(dict(scenario="hetero8", util=0.7, balancer=name, seed=1, n=3000))
            self.assertGreater(r["p99"], 0.0, name)


class TestStatistics(unittest.TestCase):
    def test_paired_ratio_is_a_geometric_mean(self):
        g, lo, hi = compare.paired_ratio({1: 2.0, 2: 8.0}, {1: 1.0, 2: 2.0})   # ratios 2 and 4
        self.assertAlmostEqual(g, math.sqrt(8.0))
        self.assertLess(lo, g)
        self.assertGreater(hi, g)

    def test_t_quantiles(self):
        self.assertAlmostEqual(compare.t975(9), 2.262)                 # 10 seeds
        self.assertAlmostEqual(compare.t975(19), 2.093)                # 20 seeds
        self.assertEqual(compare.t975(500), 1.96)


if __name__ == "__main__":
    unittest.main()
