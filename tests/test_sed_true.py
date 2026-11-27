"""sed_true picks the fewest connections per unit of true capacity."""
import unittest

from nginx_sim import Backend, PeerState
from nginx_sim.balancers import SEDTrue
from tests.fake_sim import FakeSim


class TestSEDTrue(unittest.TestCase):

    def test_sed_true_picks_lowest_conns_per_capacity(self):
        sim = FakeSim([Backend(0, 1, 2.0), Backend(1, 4, 0.25), Backend(2, 1, 1.0)])
        peers = [PeerState(i) for i in range(3)]
        peers[0].conns, peers[1].conns, peers[2].conns = 3, 0, 1
        # (conns+1)/capacity: 4/2 = 2, 1/1 = 1, 2/1 = 2
        self.assertIs(SEDTrue().select(sim, peers, None, 0.0), peers[1])


if __name__ == "__main__":
    unittest.main()
