"""The learning-augmented study's cost predictors."""
import random
import unittest

from research.explore import learning_augmented as la


class TestPredictors(unittest.TestCase):
    def draw(self, pred, n=20000):
        w = la.workload(pred)
        rng = random.Random(5)
        return [w(rng) for _ in range(n)]

    def test_same_requests_for_every_predictor(self):
        base = [x[:2] for x in self.draw("model")]
        for pred in la.PREDICTORS[1:]:
            self.assertEqual(base, [x[:2] for x in self.draw(pred)], msg=pred)

    def test_model_recovers_route_means(self):
        # routes without a size effect (gamma = 0): every bucket estimates the route mean
        table = la.model()
        for r, (_, _, g) in enumerate(la.ROUTES):
            if g == 0.0:
                vals = [v for (rr, _), v in table.items() if rr == r]
                for v in vals:
                    self.assertLess(abs(v / la._route_mean(r) - 1), 0.15, msg=f"route {r}")

    def test_model_beats_route_mean(self):
        xs = self.draw("model", 50000)
        ys = self.draw("route", 50000)
        err = lambda zs: sum((est - c) ** 2 for _, c, est in zs) / len(zs)  # noqa: E731
        self.assertLess(err(xs), err(ys))

    def test_inverted_swaps_cheapest_and_costliest(self):
        means = [la._route_mean(r) for r in range(len(la.ROUTES))]
        lo, hi = min(range(len(means)), key=means.__getitem__), max(range(len(means)), key=means.__getitem__)
        for r, _, est in self.draw("inverted", 5000):
            if r == lo:
                self.assertEqual(est, means[hi])
            if r == hi:
                self.assertEqual(est, means[lo])


if __name__ == "__main__":
    unittest.main()
