"""The paired-ratio statistics."""
import math
import unittest

from nginx_sim.stats import paired_ratio, t975


class TestStatistics(unittest.TestCase):
    def test_paired_ratio_is_a_geometric_mean(self):
        g, lo, hi = paired_ratio({1: 2.0, 2: 8.0}, {1: 1.0, 2: 2.0})   # ratios 2 and 4
        self.assertAlmostEqual(g, math.sqrt(8.0))
        self.assertLess(lo, g)
        self.assertGreater(hi, g)

    def test_t_quantiles(self):
        self.assertAlmostEqual(t975(9), 2.262)                 # 10 seeds
        self.assertAlmostEqual(t975(19), 2.093)                # 20 seeds
        self.assertEqual(t975(500), 1.96)


if __name__ == "__main__":
    unittest.main()
