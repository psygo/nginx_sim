"""run_job's per-class and per-server counts."""
import unittest

from nginx_sim.runner import run_job


class TestRunner(unittest.TestCase):

    def test_run_job_class_counts_add_up(self):
        r = run_job(dict(scenario="bimodal4", util=0.5, balancer="least_conn",
                                    seed=1, n=5000))
        self.assertEqual(r["n"], 5000)                  # requested
        self.assertEqual(r["measured"], 4000)           # after discarding the first 20 %
        self.assertEqual(sum(v["n"] for v in r["by_class"].values()), r["measured"])
        self.assertEqual(set(r["by_class"]), {"0", "1"})
        self.assertEqual(r["rejected"], 0)
        self.assertNotIn("by_class_peer", r)

    def test_run_job_split_by_class_and_server(self):
        r = run_job(dict(scenario="bimodal4_het", util=0.5, balancer="least_conn",
                                    seed=1, n=5000, split=True))
        self.assertEqual(r["speeds"], [2, 1, 1, 0.5])
        sp = r["by_class_peer"]
        self.assertEqual(set(sp), {"0", "1"})
        for c, v in sp.items():
            self.assertEqual(sum(v.values()), r["by_class"][c]["n"])
            self.assertLessEqual(set(v), {"0", "1", "2", "3"})


if __name__ == "__main__":
    unittest.main()
