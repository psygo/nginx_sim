"""Smooth weighted round robin among the peers a predicate accepts."""


def smooth_wrr_among(peers, start, pred):
    """The 'many' branch shared by least_conn and least_time."""
    best = peers[start]
    total = 0
    for p in peers[start:]:
        if not pred(p):
            continue
        p.current_weight += p.effective_weight
        total += p.effective_weight
        if p.effective_weight < p.weight:
            p.effective_weight += 1
        if p.current_weight > best.current_weight:
            best = p
    best.current_weight -= total
    return best
