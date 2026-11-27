"""Balancers, one class per module.

The nginx balancers are ported line by line from nginx 1.31.11:

    src/http/ngx_http_upstream_round_robin.{c,h}
    src/http/modules/ngx_http_upstream_least_conn_module.c
    src/http/modules/ngx_http_upstream_random_module.c
    src/http/modules/ngx_http_upstream_least_time_module.c

including integer-millisecond timing, the 0.05-per-sample EWMA with its rounding,
20 ms response-time buckets, the 5000 ms cap, the fail_timeout decay (with the
saturating fix from nginx PR #1679), inflight accounting and smooth-WRR tie breaking.
LeastTimePatch adds the changes proposed in nginx/nginx#2048 and #2050.

The others are candidates and references, for comparison: see Docs.md.
"""
from .augmented import Augmented
from .hinge_delay import HingeDelay
from .learned_cost import LearnedCost
from .least_conn import LeastConn
from .least_time import LeastTime
from .least_time_dispatch_gap import LeastTimeDispatchGap
from .least_time_patch import LeastTimePatch
from .least_time_typical_gap import LeastTimeTypicalGap
from .least_work import LeastWork
from .least_work_c import LeastWorkC
from .linear_delay import LinearDelay
from .oracle import Oracle
from .peak_ewma import PeakEWMA
from .per_worker import PerWorker
from .random_balancer import Random
from .random_two_least_time import RandomTwoLeastTime
from .round_robin import RoundRobin
from .sed_true import SEDTrue
from .service_time_sed import ServiceTimeSED
from .sita import SITA
from .smooth_wrr import smooth_wrr_among

__all__ = ["Augmented", "HingeDelay", "LearnedCost", "LeastConn", "LeastTime",
           "LeastTimeDispatchGap", "LeastTimePatch", "LeastTimeTypicalGap", "LeastWork",
           "LeastWorkC", "LinearDelay", "Oracle", "PeakEWMA", "PerWorker", "Random",
           "RandomTwoLeastTime", "RoundRobin", "SEDTrue", "ServiceTimeSED", "SITA",
           "smooth_wrr_among"]
