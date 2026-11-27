"""nginx's least_conn (ngx_http_upstream_least_conn_module)."""
from .round_robin import RoundRobin
from .smooth_wrr import smooth_wrr_among


class LeastConn(RoundRobin):
    name = "least_conn"

    def select(self, sim, peers, req, now):
        best, many, start = None, False, 0
        for i, p in enumerate(peers):
            if best is None or p.conns * best.weight < best.conns * p.weight:
                best, many, start = p, False, i
            elif p.conns * best.weight == best.conns * p.weight:
                many = True
        if many:
            b = best
            best = smooth_wrr_among(
                peers, start,
                lambda p: p.conns * b.weight == b.conns * p.weight)
        return best
