"""A request: arrival time, class, true cost and the cost estimate a balancer may see."""


class Request:
    __slots__ = ("id", "arrival", "cls", "cost", "est_cost", "worker",
                 "peer", "dispatch", "start", "n_at_dispatch", "inflight",
                 "lt_state")

    def __init__(self, rid, arrival, cls, cost):
        self.id = rid
        self.arrival = arrival
        self.cls = cls
        self.cost = cost
        self.est_cost = cost
        self.inflight = False
