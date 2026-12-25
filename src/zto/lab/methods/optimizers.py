"""How to turn a gradient into a step. These rules train neural networks, and they differ in what they remember.

    SGD        nothing
    Momentum   where it was going                                (Polyak 1964)
    Nesterov   the same, but looks one step ahead                (Nesterov 1983, in the form of Sutskever et al. 2013)
    Adagrad    all slopes so far, for every weight separately    (Duchi et al. 2011)
    RMSprop    the recent slopes, for every weight separately    (Hinton 2012)
    Adam       momentum and RMSprop together                     (Kingma & Ba 2015)
    NAdam      Adam with Nesterov's look ahead                   (Dozat 2016, without its momentum schedule)
    AdamW      Adam that also lets the weights shrink a little   (Loshchilov & Hutter 2019)

A rule is a function that gets the learning rate and returns `step(gradient)`.
"""
from __future__ import annotations

import math

from zto.lab.core import Param, method

TINY = 1e-8


def sgd(lr):
    return lambda g: [-lr * d for d in g]


def momentum(lr, beta=0.9):
    speed = None

    def step(g):
        nonlocal speed
        speed = [beta * v + d for v, d in zip(speed or [0.0] * len(g), g)]
        return [-lr * v for v in speed]

    return step


def nesterov(lr, beta=0.9):
    speed = None

    def step(g):
        nonlocal speed
        speed = [beta * v + d for v, d in zip(speed or [0.0] * len(g), g)]
        return [-lr * (d + beta * v) for v, d in zip(speed, g)]

    return step


def adagrad(lr):
    total = None

    def step(g):
        nonlocal total
        total = [s + d * d for s, d in zip(total or [0.0] * len(g), g)]
        return [-lr * d / (math.sqrt(s) + TINY) for s, d in zip(total, g)]

    return step


def rmsprop(lr, memory=0.9):
    recent = None

    def step(g):
        nonlocal recent
        recent = [memory * s + (1 - memory) * d * d for s, d in zip(recent or [0.0] * len(g), g)]
        return [-lr * d / (math.sqrt(s) + TINY) for s, d in zip(recent, g)]

    return step


def adam(lr, beta=0.9, beta2=0.999, ahead=False):
    m, v, t = None, None, 0

    def step(g):
        nonlocal m, v, t
        t += 1
        m = [beta * a + (1 - beta) * d for a, d in zip(m or [0.0] * len(g), g)]
        v = [beta2 * a + (1 - beta2) * d * d for a, d in zip(v or [0.0] * len(g), g)]
        # both averages start at zero, so they are too small at first: divide by how full they are
        full, full2 = 1 - beta**t, 1 - beta2**t
        if ahead:
            old, new = beta / (1 - beta ** (t + 1)), (1 - beta) / full
            return [-lr * (old * a + new * d) / (math.sqrt(b / full2) + TINY) for a, b, d in zip(m, v, g)]
        return [-lr * a / full / (math.sqrt(b / full2) + TINY) for a, b in zip(m, v)]

    return step


# ---- training ----


def train(problem, run, step, batch, decay=0.0):
    """Walk through the points in random order, a batch at a time. One pass over all of them is an epoch."""
    x = first = problem.begin(run.seed)
    n = len(problem.points)
    batch, order, steps = min(batch, n), [], 0
    measure(problem, run, x, first, None, "the first random weights")
    while True:
        if len(order) < batch:
            order = run.rng.sample(range(n), n)
        chosen, order = order[:batch], order[batch:]
        run.spend(batch)
        g, loss = problem.gradient(x, chosen)
        move = step(g)
        if decay:
            move = [a - decay * b for a, b in zip(move, x)]
        x = [a + b for a, b in zip(x, move)]
        steps += 1
        if not math.isfinite(sum(x)) or max(map(abs, x)) > 1e6:
            return "the weights blew up: the learning rate is too high"
        if run.due:
            measure(problem, run, x, first, move, f"step {steps}, epoch {1 + (run.used - 1) // n}, loss on this batch {loss:.2g}")


def measure(problem, run, x, first, move, note):
    """The loss over all points, for the charts. The method neither sees nor pays for it."""
    cost = problem.cost(x)
    run.offer(x, cost)
    run.frame(x, cost, note, force=True, u=move and problem.per_layer(move), d=float(f"{math.dist(x, first):.4g}"), h=float(f"{cost:.4g}"),
              ok=round(problem.right(x), 3))


NETWORK = ("network",)
BATCH = Param("batch", "Batch size", 16, 1, 128, log=True, integer=True)


def _rate(default):
    """Every default comes from the same sweep: 12 seeds on each of the five problems, rates about three times apart. It
    solves within two points of the best share. Small networks like these take larger rates than big ones."""
    return Param("rate", "Learning rate", default, default / 100, default * 100, log=True)


@method("sgd", "SGD", "one rate for all", NETWORK, "A walker who feels the slope through a shaking hand and trusts every reading.",
        (_rate(1.0), BATCH))
def train_sgd(problem, run, rate=1.0, batch=16):
    return train(problem, run, sgd(rate), batch)


@method("momentum", "SGD with momentum", "one rate for all", NETWORK,
        "A heavy ball: the shaking cancels out, the common direction adds up.",
        (_rate(0.3), Param("beta", "Momentum", 0.9, 0, 0.99), BATCH))
def train_momentum(problem, run, rate=0.3, beta=0.9, batch=16):
    return train(problem, run, momentum(rate, beta), batch)


@method("nesterov", "Nesterov momentum", "one rate for all", NETWORK,
        "The heavy ball with a look around the corner: it brakes before the bend, not after it.",
        (_rate(0.3), Param("beta", "Momentum", 0.9, 0, 0.99), BATCH))
def train_nesterov(problem, run, rate=0.3, beta=0.9, batch=16):
    return train(problem, run, nesterov(rate, beta), batch)


@method("adagrad", "Adagrad", "a rate per weight", NETWORK,
        "Every weight has shoes that wear out: the more it has moved, the shorter its stride. It never gets new ones.",
        (_rate(1.0), BATCH))
def train_adagrad(problem, run, rate=1.0, batch=16):
    return train(problem, run, adagrad(rate), batch)


@method("rmsprop", "RMSprop", "a rate per weight", NETWORK,
        "Every weight has its own gears: quiet ones shift up, loud ones shift down, judged by the last few steps.",
        (_rate(0.1), Param("memory", "Memory", 0.9, 0.5, 0.999), BATCH))
def train_rmsprop(problem, run, rate=0.1, memory=0.9, batch=16):
    return train(problem, run, rmsprop(rate, memory), batch)


@method("adam", "Adam", "a rate per weight", NETWORK, "The heavy ball with its own gears for every weight.",
        (_rate(0.1), Param("beta", "Momentum", 0.9, 0, 0.99), BATCH))
def train_adam(problem, run, rate=0.1, beta=0.9, batch=16):
    return train(problem, run, adam(rate, beta), batch)


@method("nadam", "NAdam", "a rate per weight", NETWORK, "Adam that already leans into the next step.",
        (_rate(0.1), Param("beta", "Momentum", 0.9, 0, 0.99), BATCH))
def train_nadam(problem, run, rate=0.1, beta=0.9, batch=16):
    return train(problem, run, adam(rate, beta, ahead=True), batch)


@method("adamw", "AdamW", "a rate per weight", NETWORK, "Adam on a rubber band: weights that nothing holds up slide back to zero.",
        (_rate(0.1), Param("beta", "Momentum", 0.9, 0, 0.99), Param("decay", "Weight decay", 0.01, 0.0001, 1, log=True), BATCH))
def train_adamw(problem, run, rate=0.1, beta=0.9, decay=0.01, batch=16):
    return train(problem, run, adam(rate, beta), batch, rate * decay)
