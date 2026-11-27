"""Runs are paired (same requests for every balancer) and deterministic."""
import unittest

from nginx_sim import Backend, LeastConn, LeastTime, Sim, exp_workload, rate_for
from nginx_sim.runner import run_job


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
        self.assertEqual(run_job(dict(job)), run_job(dict(job)))


if __name__ == "__main__":
    unittest.main()
