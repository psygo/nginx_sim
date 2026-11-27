"""Least outstanding work with route costs and server speeds learned from response times."""
import math

from .round_robin import RoundRobin


class LearnedCost(RoundRobin):
    """Least outstanding work, with route costs and server speeds learned from response
    times alone: no cost hint from the application and no configured capacity.

    The key is the request's route (in nginx: a variable such as $uri or a map of it):
    key="class" is the true class; key="hint" is the class a request looks like, which is
    wrong for the misclassified requests of the _m<percent> scenarios.

    Model: a request of route r takes kappa_r / v_p on server p. Only requests that found
    the server idle teach, since their response time is service time alone:
      kappa_r  <- mean of rt * v_p                       (cost at speed 1)
      v_p      =  mean of kappa_r / mean of rt           (ratio of means: stable, unlike a
                                                           mean of kappa_r / rt)
    with exponential averages of weight alpha. This has a consistent fixed point up to a
    common scale, which predictions kappa / v do not depend on. Outstanding work W_p is
    the sum of the predictions of the requests in progress on p; a request goes to the
    server with the least W_p + kappa_r / v_p (ties: fewest connections). Unknown routes
    get the average cost over all requests.

    Robustness (found on processor-sharing and 4-worker backends, where seeds ran away):
    - a server without a speed sample gets the geometric mean of the learned speeds, on
      their common scale (a default of 1.0 made such servers look 5-10x too fast);
    - a server's first sample moves its speed by about alpha, as any later one (setting it
      from one sample made a server look 36x too fast, and a flooded server is never idle
      again to correct it);
    - calibration: per server, the ratio of measured to predicted delay over every
      completion, idle or not, scales its predictions. A server slower than predicted
      gets less traffic even if it never teaches its speed again. It averages slowly
      (cal_alpha 0.002, about 500 responses): at 0.02 the factor was noisy enough to cost
      a third of the gain (results/cost_cal.json).
    Per server this needs 5 numbers; per route 1.
    """

    skip_zero = True             # LeastWorkC: zero-ms responses teach too

    def __init__(self, alpha=0.02, key="class", cal_alpha=None):
        assert key in ("class", "hint")
        self.alpha, self.key_mode = alpha, key
        self.cal_alpha = alpha if cal_alpha is None else cal_alpha
        self.name = (f"learned_cost a={alpha:g}" + (" key=hint" if key == "hint" else "")
                     + (f" cal={self.cal_alpha:g}" if cal_alpha is not None else ""))
        self.kappa = {}          # route -> cost at speed 1, ms
        self.kappa_all = None    # average cost over all idle samples
        self.num, self.den = {}, {}   # per peer: averages of kappa_r and of rt
        self.work = {}           # per peer: predicted work in progress, ms
        self.gnum, self.gden = {}, {}  # per peer: averages of measured and predicted delay

    def key(self, req):
        return round(req.est_cost, 9) if self.key_mode == "hint" else req.cls

    def _default_speed(self):
        vs = [self.num[i] / self.den[i] for i in self.den if self.den[i] > 0]
        return math.exp(sum(math.log(v) for v in vs) / len(vs)) if vs else 1.0

    def speed(self, p):
        d = self.den.get(p.idx)
        return self.num[p.idx] / d if d else self._default_speed()

    def calibration(self, p):
        d = self.gden.get(p.idx)
        return self.gnum[p.idx] / d if d else 1.0

    def predict(self, p, route):
        k = self.kappa.get(route, self.kappa_all)
        return 0.0 if k is None else k / self.speed(p)

    def select(self, sim, peers, req, now):
        r = self.key(req)
        return min(peers, key=lambda p: (self.calibration(p) * (self.work.get(p.idx, 0.0)
                                                                + self.predict(p, r)),
                                         p.conns, p.idx))

    def on_dispatch(self, sim, p, req, now):
        r = self.key(req)
        pred = self.predict(p, r)
        req.lt_state = (r, pred, self.work.get(p.idx, 0.0) + pred)   # route, own, delay
        req.n_at_dispatch = p.conns
        self.work[p.idx] = self.work.get(p.idx, 0.0) + pred
        p.conns += 1

    def on_done(self, sim, p, req, now, rt):
        r, pred, delay = req.lt_state
        self.work[p.idx] -= pred
        p.conns -= 1
        if delay > 0:
            i, a = p.idx, self.cal_alpha
            if i not in self.gden:
                self.gnum[i] = self.gden[i] = delay
            self.gnum[i] += a * (rt - self.gnum[i])
            self.gden[i] += a * (delay - self.gden[i])
        if req.n_at_dispatch or rt < 0 or (rt == 0 and self.skip_zero):
            return
        a, v = self.alpha, self.speed(p)
        k_old = self.kappa.get(r)
        x = rt * v
        self.kappa[r] = x if k_old is None else k_old + a * (x - k_old)
        self.kappa_all = x if self.kappa_all is None else self.kappa_all + a * (x - self.kappa_all)
        if k_old:                                       # a zero cost says nothing of speed
            if p.idx not in self.den:                   # start at the default speed
                self.num[p.idx], self.den[p.idx] = k_old, k_old / v
            self.num[p.idx] += a * (k_old - self.num[p.idx])
            self.den[p.idx] += a * (rt - self.den[p.idx])
