"""SITA puts the costliest class on its own group of servers."""
import unittest

from nginx_sim import Sim, rate_for
from nginx_sim.balancers import SITA
from nginx_sim.scenarios import scenario
import research.explore.cost_routing  # noqa: F401  (registers the cr_* scenarios)


def sim_for(name, bal, n=20000, util=0.7, seed=1):
    sc = scenario(name)
    bks, wl = sc["backends"](), sc["workload"]()
    return Sim(bks, bal, wl, rate_for(util, bks, wl), n, seed=seed)


class TestSITA(unittest.TestCase):
    def test_group_sizes_follow_work_share(self):
        # bimodal: long class is 8 of 9.8 work units (82 %) -> 3 of 4 equal servers
        s = sim_for("cr_bimodal_eq4", SITA(), n=10)
        s.balancer._setup(s)
        self.assertEqual(sorted(s.balancer.assign.values()).count("long"), 3)

    def test_each_class_stays_in_its_group(self):
        bal = SITA()
        s = sim_for("cr_api3_het8", bal)
        s.run()
        for _, _, peer, cls in s.done:
            want = "long" if cls == bal.long_c else "short"
            self.assertEqual(bal.assign[peer], want)


if __name__ == "__main__":
    unittest.main()
