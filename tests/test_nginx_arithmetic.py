"""nginx's arithmetic: the integer average's dead band, its fixed-point fix, the bucket."""
import unittest

from nginx_sim import EPOCH_S, LeastTime, LeastTimePatch, PeerState, ewma


def peer(header_time, conns=0):
    p = PeerState(0)
    p.header_time = header_time
    p.conns = conns
    p.checked = EPOCH_S                    # no fail_timeout decay at now = 0
    return p


class TestNginxArithmetic(unittest.TestCase):
    def test_integer_average_has_a_10ms_dead_band(self):
        # nginx: avg = (msec_t) (0.5 + v * 0.05 + avg * 0.95). From 10 ms, 2 ms samples
        # give 10.1, truncated to 10, forever (fixed by nginx/nginx#2048).
        avg = 10
        for _ in range(1000):
            avg = ewma(avg, 2)
        self.assertEqual(avg, 10)
        self.assertLess(ewma(10, 2, precise=True), 10)

    def test_fixed_point_average_converges(self):
        lt, avg = LeastTimePatch(), 10 * LeastTimePatch.SCALE
        for _ in range(1000):
            avg = lt.avg(avg, 2, 0.05)
        self.assertLessEqual(abs(avg - 2 * LeastTimePatch.SCALE), 10)   # within 1/6 ms

    def test_bucket_rounds_up_and_adds_a_bucket_at_multiples(self):
        lt = LeastTime()
        self.assertEqual(lt.eta(None, peer(4), 0.0, 20), 20)
        self.assertEqual(lt.eta(None, peer(4, conns=2), 0.0, 20), 60)    # x (1 + conns)
        self.assertEqual(lt.eta(None, peer(20), 0.0, 20), 40)           # as nginx does
        self.assertEqual(lt.eta(None, peer(9000), 0.0, 20), 5000)        # the 5000 ms cap

    def test_patched_eta_uses_the_configured_bucket(self):
        lt = LeastTimePatch(bucket=5)
        self.assertEqual(lt.eta(None, peer(3 * lt.SCALE), 0.0, 5), 5)
        self.assertEqual(lt.eta(None, peer(round(4.7 * lt.SCALE)), 0.0, 5), 10)   # 4.7 -> 5 -> 10


if __name__ == "__main__":
    unittest.main()
