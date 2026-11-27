"""The class x server share table of the cost-routing report."""
import unittest

from research.explore.cost_routing import split_shares, split_table


class TestSplit(unittest.TestCase):
    def test_shares_group_servers_by_speed_and_sum_seeds(self):
        rows = [dict(scenario="cr_x_het4", util=0.7, balancer="b", speeds=[2, 1, 1, 0.5],
                     by_class_peer={"0": {"0": 1, "1": 2, "2": 3, "3": 4}, "1": {"0": 3}}),
                dict(scenario="cr_x_het4", util=0.7, balancer="b", speeds=[2, 1, 1, 0.5],
                     by_class_peer={"0": {"3": 10}, "1": {"0": 1}})]
        sh = split_shares(rows)[("cr_x_het4", 0.7, "b")]
        self.assertAlmostEqual(sh["0"][2], 1 / 20)
        self.assertAlmostEqual(sh["0"][1], 5 / 20)
        self.assertAlmostEqual(sh["0"][0.5], 14 / 20)
        self.assertEqual(sh["1"], {2: 1.0})
        # the slowest speed is found even though class 1 never reached it
        self.assertEqual(split_table(rows)[2], "| x_het4 | 0.7 | b | 5 % / 70 % | 100 % / 0 % |")


if __name__ == "__main__":
    unittest.main()
