"""LearnedCost: learned route costs, server speeds and calibration."""
import random
import unittest

from nginx_sim import PeerState, Request
from nginx_sim.balancers import LearnedCost
from nginx_sim.runner import run_job
from tests.helpers import done
import research.explore.cost_routing  # noqa: F401  (registers learned_cost and cr_*)


class TestLearnedCost(unittest.TestCase):
    """Least outstanding work with route costs and server speeds learned from response
    times alone: no cost hint from the application, no configured capacity."""

    def test_learns_route_costs_and_server_speeds(self):
        # speeds 2 and 1, routes of 2 ms and 80 ms (at speed 1): idle rt = cost / speed
        bal, peers = LearnedCost(alpha=0.05), [PeerState(0), PeerState(1)]
        rng = random.Random(3)
        for _ in range(4000):
            i, r = rng.randrange(2), rng.randrange(2)
            done(bal, peers[i], r, (2.0, 80.0)[r] / (2.0, 1.0)[i])
        for i, v in enumerate((2.0, 1.0)):
            for r, k in enumerate((2.0, 80.0)):
                self.assertAlmostEqual(bal.predict(peers[i], r), k / v, delta=0.02 * k / v)

    def test_only_idle_requests_teach(self):
        # a request that queued behind others measures their work too: no sample
        bal, p = LearnedCost(alpha=0.05), PeerState(0)
        done(bal, p, 0, 10.0)
        before = bal.predict(p, 0)
        done(bal, p, 0, 500.0, busy=3)
        self.assertEqual(bal.predict(p, 0), before)

    def test_picks_least_outstanding_work(self):
        bal, peers = LearnedCost(alpha=0.05), [PeerState(0), PeerState(1)]
        for p in peers:
            for _ in range(50):
                done(bal, p, 0, 2.0)
                done(bal, p, 1, 80.0)
        req = Request(1, 0.0, 1, 1.0)                   # an 80 ms request is in progress on 0
        req.dispatch = 0.0
        bal.on_dispatch(None, peers[0], req, 0.0)
        new = Request(2, 0.0, 0, 1.0)
        self.assertIs(bal.select(None, peers, new, 0.0), peers[1])
        for _ in range(30):                            # 30 cheap ones in progress on 1: 60 ms
            r = Request(3, 0.0, 0, 1.0)
            r.dispatch = 0.0
            bal.on_dispatch(None, peers[1], r, 0.0)
        self.assertIs(bal.select(None, peers, new, 0.0), peers[1])     # 60 + 2 < 80 + 2
        for _ in range(11):                            # 41 cheap ones: 82 ms
            r = Request(3, 0.0, 0, 1.0)
            r.dispatch = 0.0
            bal.on_dispatch(None, peers[1], r, 0.0)
        self.assertIs(bal.select(None, peers, new, 0.0), peers[0])     # 80 + 2 < 82 + 2

    def test_unknown_route_gets_the_average_cost(self):
        bal, p = LearnedCost(alpha=0.05), PeerState(0)
        for _ in range(200):
            done(bal, p, 0, 2.0)
            done(bal, p, 1, 20.0)
        self.assertAlmostEqual(bal.predict(p, 7), 11.0, delta=1.0)

    def test_unlearned_server_gets_the_average_learned_speed(self):
        # speeds are known up to a common scale; a server with no sample yet must be on
        # that scale, not at an arbitrary 1.0 (it looked 5-10x too fast, and was flooded)
        bal, peers = LearnedCost(alpha=0.05), [PeerState(i) for i in range(3)]
        for _ in range(500):
            done(bal, peers[0], 0, 5.0)
            done(bal, peers[1], 0, 20.0)
        v0, v1 = bal.speed(peers[0]), bal.speed(peers[1])
        self.assertAlmostEqual(v0 / v1, 4.0, delta=0.1)
        self.assertAlmostEqual(bal.speed(peers[2]), (v0 * v1) ** 0.5, places=9)

    def test_first_sample_moves_the_speed_gradually(self):
        # one sample used to set the speed outright: a single short response made a
        # server look 36x faster, and it was never idle again to correct it
        bal, peers = LearnedCost(alpha=0.05), [PeerState(0), PeerState(1)]
        for _ in range(500):
            done(bal, peers[0], 0, 10.0)
        before = bal.speed(peers[1])
        done(bal, peers[1], 0, 0.5)                    # 20x shorter than expected
        self.assertLess(bal.speed(peers[1]) / before, 1.0 + 20 * 0.05 + 1e-9)

    def test_calibration_corrects_a_server_slower_than_predicted(self):
        # a server that is never idle never teaches its speed; the calibration factor,
        # learned from every completion, scales its predictions to what it delivers
        bal, p = LearnedCost(alpha=0.05), PeerState(0)
        for _ in range(100):
            done(bal, p, 0, 10.0)                      # idle: 10 ms
        pred = bal.predict(p, 0)
        for _ in range(300):                           # busy: 10x the predicted delay
            req = Request(0, 0.0, 0, 1.0)
            req.dispatch = 0.0
            p.conns += 1
            bal.on_dispatch(None, p, req, 0.0)
            p.conns -= 1
            bal.on_done(None, p, req, 10 * pred, 10 * pred)
        self.assertAlmostEqual(bal.calibration(p), 10.0, delta=0.5)

    def test_calibration_speed_is_its_own_parameter(self):
        def factor_after(cal_alpha, n=20):
            bal, p = LearnedCost(alpha=0.05, cal_alpha=cal_alpha), PeerState(0)
            for _ in range(100):
                done(bal, p, 0, 10.0)
            pred = bal.predict(p, 0)
            for _ in range(n):
                req = Request(0, 0.0, 0, 1.0)
                req.dispatch = 0.0
                p.conns += 1
                bal.on_dispatch(None, p, req, 0.0)
                p.conns -= 1
                bal.on_done(None, p, req, 10 * pred, 10 * pred)
            return bal.calibration(p)
        for c in (0.05, 0.005):                         # measured 10x predicted, 20 times
            self.assertAlmostEqual(factor_after(c), 1 + 9 * (1 - (1 - c) ** 20), places=6)
        self.assertEqual(LearnedCost(alpha=0.03).cal_alpha, 0.03)       # default: alpha

    def test_no_runaway_on_the_failing_seeds(self):
        # 20,000-request versions of the runaways in results/cost_routing.md (robustness):
        # 35x, 9.5x and 2.8x the p99 of patched least_time before the fixes
        for sc, seed in (("cr_zipf50_het4_ps", 9), ("cr_zipf50_het8_c4", 6), ("cr_zipf50_het8_c4", 3)):
            job = dict(scenario=sc, util=0.7, seed=seed, n=20000)
            a = run_job(dict(job, balancer="learned_cost"))["p99"]
            b = run_job(dict(job, balancer="p123_b5_s3"))["p99"]
            self.assertLess(a / b, 1.1, msg=f"{sc} seed {seed}: {a / b:.2f}")

    def test_key_from_the_hint(self):
        # key="hint": the route a request looks like (est_cost), which can be wrong
        bal = LearnedCost(key="hint")
        req = Request(0, 0.0, 1, 1.0)
        req.est_cost = 2.0
        self.assertEqual(bal.key(req), 2.0)
        self.assertEqual(LearnedCost().key(req), 1)


if __name__ == "__main__":
    unittest.main()
