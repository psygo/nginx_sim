"""Without zone each worker process has its own peer state."""
import unittest

from nginx_sim import Backend, LeastConn, Sim, exp_workload
from nginx_sim.runner import run_job


class TestWorkerState(unittest.TestCase):

    def test_private_state_per_worker_in_sim(self):
        # without zone each worker has its own peer state; with zone there is one
        r1 = run_job(dict(scenario="homog8", util=0.5, balancer="least_conn",
                                             seed=1, n=5000, workers=4, shared=False))
        self.assertEqual(r1["workers"], 4)
        s = Sim([Backend(i) for i in range(2)], LeastConn(),
                exp_workload(10.0), 50.0, 10, workers=4, shared=False)
        self.assertEqual(len(s.states), 4)
        s = Sim([Backend(i) for i in range(2)], LeastConn(),
                exp_workload(10.0), 50.0, 10, workers=4, shared=True)
        self.assertEqual(len(s.states), 1)


if __name__ == "__main__":
    unittest.main()
