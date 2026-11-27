"""The cr_* scenarios build the intended backends."""
import unittest

from nginx_sim.scenarios import scenario
from research.explore.cost_routing import WORKLOADS


class TestCostRoutingScenarios(unittest.TestCase):
    def test_zipf50_workload(self):
        classes = WORKLOADS["zipf50"]
        self.assertEqual(len(classes), 50)
        self.assertAlmostEqual(sum(p for p, _ in classes), 1.0, places=9)
        self.assertTrue(all(1.0 <= m <= 200.0 for _, m in classes))
        self.assertGreater(classes[0][0], 10 * classes[-1][0])          # popular vs rare routes

    def test_backend_kinds_keep_the_group_capacity(self):
        for kind in ("", "_ps", "_c4", "_mix"):
            bks = scenario("cr_api3_het4" + kind)["backends"]()
            self.assertAlmostEqual(sum(b.c * b.speed for b in bks), 4.5, msg=kind)
        kinds = [(b.c, b.discipline) for b in scenario("cr_api3_het4_mix")["backends"]()]
        self.assertEqual(kinds, [(1, "fcfs"), (1, "ps"), (4, "fcfs"), (4, "ps")])


if __name__ == "__main__":
    unittest.main()
