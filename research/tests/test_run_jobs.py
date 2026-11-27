"""research.common.run_jobs keeps job order and reports progress."""
import contextlib
import io
import os
import unittest

from nginx_sim.runner import run_job
from research import common


class TestRunJobs(unittest.TestCase):

    def test_run_jobs_keeps_job_order_and_reports_progress(self):
        import io
        import contextlib
        jobs = [dict(scenario="homog8", util=u, balancer="least_conn", seed=1, n=2000)
                for u in (0.3, 0.5, 0.7, 0.9)]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rows = common.run_jobs(jobs, "test_run_jobs.json", procs=2, label="t")
        os.remove(os.path.join(common.RESULTS, "test_run_jobs.json"))
        self.assertEqual([r["util"] for r in rows], [0.3, 0.5, 0.7, 0.9])
        want = [run_job(j)["p99"] for j in jobs]
        self.assertEqual([r["p99"] for r in rows], want)
        self.assertIn("t: 4/4", err.getvalue())


if __name__ == "__main__":
    unittest.main()
