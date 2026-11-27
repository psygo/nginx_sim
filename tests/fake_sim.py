"""A stand-in for Sim where a balancer only needs backends and an RNG."""
import random


class FakeSim:
    def __init__(self, backends, seed=1):
        self.backends = backends
        self.rng = random.Random(seed)
