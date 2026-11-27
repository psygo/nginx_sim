"""A backend server: c workers, a speed, FCFS queue or processor sharing."""
from collections import deque


class Backend:
    def __init__(self, idx, workers=1, speed=1.0, discipline="fcfs"):
        self.idx = idx
        self.c = workers
        self.speed = speed
        self.discipline = discipline
        self.queue = deque()
        self.busy = 0
        self.jobs = []               # PS: list of [remaining_work, req]
        self.ps_last = 0.0
        self.ps_gen = 0
        self.remaining_total = 0.0   # oracle: unfinished work

    # FCFS ------------------------------------------------------------------
    def fcfs_arrive(self, sim, req, now):
        self.remaining_total += req.cost
        if self.busy < self.c:
            self._start(sim, req, now)
        else:
            self.queue.append(req)

    def _start(self, sim, req, now):
        self.busy += 1
        req.start = now
        sim.push(now + req.cost / self.speed, "done", req)

    def fcfs_done(self, sim, req, now):
        self.busy -= 1
        self.remaining_total -= req.cost
        if self.queue:
            self._start(sim, self.queue.popleft(), now)

    # PS -------------------------------------------------------------------
    def _ps_advance(self, now):
        if self.jobs:
            n = len(self.jobs)
            rate = self.speed * min(1.0, self.c / n)
            dt = now - self.ps_last
            for j in self.jobs:
                j[0] -= dt * rate
        self.ps_last = now

    def _ps_schedule(self, sim, now):
        self.ps_gen += 1
        if not self.jobs:
            return
        n = len(self.jobs)
        rate = self.speed * min(1.0, self.c / n)
        j = min(self.jobs, key=lambda x: x[0])
        sim.push(now + max(0.0, j[0]) / rate, "ps", (self, self.ps_gen))

    def ps_arrive(self, sim, req, now):
        self._ps_advance(now)
        self.remaining_total += req.cost
        req.start = now
        self.jobs.append([req.cost, req])
        self._ps_schedule(sim, now)

    def ps_tick(self, sim, gen, now):
        if gen != self.ps_gen:
            return
        self._ps_advance(now)
        self.jobs.sort(key=lambda x: x[0])
        while self.jobs and self.jobs[0][0] <= 1e-9:
            _, req = self.jobs.pop(0)
            self.remaining_total -= req.cost
            sim.complete(req, now)
        self._ps_schedule(sim, now)

    def arrive(self, sim, req, now):
        if self.discipline == "ps":
            self.ps_arrive(sim, req, now)
        else:
            self.fcfs_arrive(sim, req, now)

    def set_speed(self, sim, speed, now):
        if self.discipline == "ps":
            self._ps_advance(now)
            self.speed = speed
            self._ps_schedule(sim, now)
        else:
            # in-service jobs keep their scheduled completion (approximation)
            self.speed = speed
