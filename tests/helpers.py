"""Feeding hand-made completions to a balancer."""
from nginx_sim import Request


def done(bal, p, cls, rt, busy=0, now=0.0):
    """One completed request of route `cls` on peer p that found `busy` others in progress."""
    req = Request(0, now, cls, 1.0)
    req.dispatch = now
    p.conns += busy
    bal.on_dispatch(None, p, req, now)
    p.conns -= busy
    bal.on_done(None, p, req, now + rt, rt)


def feed(bal, p, samples, dt=1.0):
    """samples: list of (n_at_dispatch, rt); one completion every dt ms."""
    t = 0.0
    for n, rt in samples:
        req = Request(0, t, 0, 1.0)
        req.n_at_dispatch = n
        p.conns += 1
        t += dt
        bal.on_done(None, p, req, t, rt)
    return t
