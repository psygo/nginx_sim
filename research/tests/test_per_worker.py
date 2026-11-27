"""PerWorker keeps a balancer's own state private to each worker."""
import unittest

from nginx_sim import Sim, rate_for
from nginx_sim.balancers import LeastWorkC, PerWorker
from nginx_sim.scenarios import scenario
import research.explore.cost_routing  # noqa: F401  (registers the cr_* scenarios)


class TestPerWorker(unittest.TestCase):
    def sim(self, bal, workers, shared, n=20000):
        sc = scenario("cr_api3_het4")
        bks, wl = sc["backends"](), sc["workload"]()
        return Sim(bks, bal, wl, rate_for(0.7, bks, wl), n, workers=workers,
                   shared=shared, seed=3)

    def test_one_worker_is_the_plain_balancer(self):
        a = self.sim(LeastWorkC(), 1, True)
        a.run()
        b = self.sim(PerWorker(LeastWorkC), 1, True)
        b.run()
        self.assertEqual(a.done, b.done)

    def test_each_worker_learns_alone(self):
        pw = PerWorker(LeastWorkC)
        s = self.sim(pw, 4, False)
        s.run()
        self.assertEqual(sorted(pw.inst), [0, 1, 2, 3])
        for b in pw.inst.values():
            self.assertTrue(b.kappa)                         # every worker learned routes
            for w in b.work.values():
                self.assertAlmostEqual(w, 0.0, places=6)     # its own work only, drained
        # private learning differs from shared learning
        k = [round(b.kappa[0], 6) for b in pw.inst.values()]
        self.assertGreater(len(set(k)), 1)

    def test_upstream_zone_shares_nginx_peer_state_only(self):
        pw = PerWorker(LeastWorkC)
        s = self.sim(pw, 4, True)
        s.run()
        self.assertEqual(len(s.states), 1)                   # conns and weights shared
        self.assertEqual(len(pw.inst), 4)                    # learned state per worker
        self.assertEqual(sum(p.conns for p in s.states[0]), 0)


if __name__ == "__main__":
    unittest.main()
