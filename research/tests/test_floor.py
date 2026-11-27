"""Augmented never leaves least_time's shortlist, whatever the predictor."""
import unittest

from nginx_sim import Sim, rate_for
from nginx_sim.scenarios import scenario
from research.tests.checked_augmented import CheckedAugmented
import research.explore.learning_augmented  # noqa: F401  (registers the ai_* scenarios)


class TestFloor(unittest.TestCase):
    def test_choice_stays_in_least_time_shortlist(self):
        for eps in (0.0, 0.25, 1.0):
            for pred in ("model", "inverted"):
                bal = CheckedAugmented(eps=eps)
                sc = scenario(f"ai_het4_{pred}")
                bks, wl = sc["backends"](), sc["workload"]()
                Sim(bks, bal, wl, rate_for(0.85, bks, wl), 10000, seed=2).run()
                self.assertEqual(bal.checked, 10000)


if __name__ == "__main__":
    unittest.main()
