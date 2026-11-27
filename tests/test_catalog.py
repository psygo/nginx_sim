"""Every named scenario and balancer runs."""
import unittest

from nginx_sim.catalog import BALANCERS
from nginx_sim.runner import p99, run_job
from nginx_sim.scenarios import SCENARIOS


class TestCatalog(unittest.TestCase):
    def test_every_scenario_runs(self):
        for name in SCENARIOS:
            r = run_job(dict(scenario=name, util=0.7, balancer="lt", seed=1, n=3000))
            self.assertGreater(p99(r), 0.0, name)

    def test_every_balancer_runs(self):
        for name in BALANCERS:
            r = run_job(dict(scenario="hetero8", util=0.7, balancer=name, seed=1, n=3000))
            self.assertGreater(r["p99"], 0.0, name)


if __name__ == "__main__":
    unittest.main()
