"""The robustness scenarios have the intended capacities and kinds."""
import unittest

from nginx_sim.scenarios import scenario


class TestRobustnessScenarios(unittest.TestCase):

    def test_robustness_scenarios_capacities(self):
        caps = [b.c * b.speed for b in scenario("mixed4")["backends"]()]
        self.assertEqual(caps, [2.0, 1.0, 1.0, 0.5])
        discs = [b.discipline for b in scenario("hetero8_ps")["backends"]()]
        self.assertEqual(set(discs), {"ps"})
        self.assertEqual({b.c for b in scenario("hetero8_c4")["backends"]()}, {4})


if __name__ == "__main__":
    unittest.main()
