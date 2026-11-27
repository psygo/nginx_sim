"""nginx's smooth weighted round robin."""


class RoundRobin:
    """ngx_http_upstream_get_peer (smooth weighted round robin)."""
    name = "round_robin"

    def select(self, sim, peers, req, now):
        best, total = None, 0
        for p in peers:
            p.current_weight += p.effective_weight
            total += p.effective_weight
            if p.effective_weight < p.weight:
                p.effective_weight += 1
            if best is None or p.current_weight > best.current_weight:
                best = p
        best.current_weight -= total
        return best

    def on_dispatch(self, sim, p, req, now):
        p.conns += 1

    def on_done(self, sim, p, req, now, rt):
        p.conns -= 1
