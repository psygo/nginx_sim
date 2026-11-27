"""Short versions of validate.py, which runs 20 seeds x 300,000 requests."""
import unittest

from nginx_sim import (Backend, LeastConn, Random, Sim, classes_workload, exp_workload,
                       rate_for)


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


if __name__ == "__main__":
    unittest.main()
