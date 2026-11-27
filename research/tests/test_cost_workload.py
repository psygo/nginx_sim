"""The cost-routing workloads: class mix, estimates, misclassification."""
import random
import unittest

from research.explore.cost_routing import WORKLOADS, classes_workload


class TestCostWorkload(unittest.TestCase):
    def draw(self, sigma, mis, n=20000):
        w = classes_workload(WORKLOADS["api3"], sigma, mis)
        rng = random.Random(7)
        return [w(rng) for _ in range(n)]

    def test_costs_paired_across_hint_quality(self):
        base = self.draw(0.0, 0.0)
        for sigma, mis in ((0.5, 0.0), (1.0, 0.0), (0.0, 0.1)):
            other = self.draw(sigma, mis)
            self.assertEqual([x[:2] for x in base], [x[:2] for x in other])

    def test_exact_hint_is_class_mean(self):
        means = [m for _, m in WORKLOADS["api3"]]
        self.assertTrue(all(est == means[c] for c, _, est in self.draw(0.0, 0.0)))

    def test_misclassification_rate(self):
        means = [m for _, m in WORKLOADS["api3"]]
        xs = self.draw(0.0, 0.1, n=50000)
        rate = sum(est != means[c] for c, _, est in xs) / len(xs)
        self.assertAlmostEqual(rate, 0.1, delta=0.01)


if __name__ == "__main__":
    unittest.main()
