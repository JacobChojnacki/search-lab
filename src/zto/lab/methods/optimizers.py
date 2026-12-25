"""How to turn a gradient into a step. These rules train neural networks, and they differ in what they remember.

    SGD        nothing
    Momentum   where it was going                                (Polyak 1964)
    Nesterov   the same, but looks one step ahead                (Nesterov 1983, in the form of Sutskever et al. 2013)
    Adagrad    all slopes so far, for every weight separately    (Duchi et al. 2011)
    RMSprop    the recent slopes, for every weight separately    (Hinton 2012)
    Adam       momentum and RMSprop together                     (Kingma & Ba 2015)
    NAdam      Adam with Nesterov's look ahead                   (Dozat 2016, without its momentum schedule)
    AdamW      Adam that also lets the weights shrink a little   (Loshchilov & Hutter 2019)
    Muon       a whole matrix at once: every direction of its    (Jordan et al. 2024; step scaled as in Liu et al. 2025)
               momentum gets the same length
    Noise-gated Muon   Muon whose directions buried in the measured gradient noise shrink to an SGD step. Our own
               experiment, not a published method. In the lab it did not beat Muon: on points that can be separated, the
               noise fades together with the gradient. Where classes overlap and the rate is too high it ends lower.

A rule is a function that gets the learning rate and returns `step(gradient)`. Muon's rules see the layers, and the gated
one also `step(gradient, noise)`: a sample of the noise in the gradient, from the two halves of the batch.
"""
from __future__ import annotations

import math

from operator import mul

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


# ---- whole matrices ----
# Matrices are lists of rows. In a layer's weight matrix a row is one neuron of the layer, a column one input of it.


def _t(a):
    return [list(col) for col in zip(*a)]


def _mul(a, b):
    cols = list(zip(*b))
    return [[sum(map(mul, row, col)) for col in cols] for row in a]


NS = (3.4445, -4.7750, 2.0315)  # Jordan et al. 2024: five steps push every singular value into about 0.7 to 1.2


def newton_schulz(m, steps=5):
    """Approximately U V^T for m = U S V^T, with nothing but matrix products: X <- aX + b(XX^T)X + c(XX^T)^2 X."""
    flip = len(m) > len(m[0])  # work on the short side, so that XX^T is the small matrix
    x = _t(m) if flip else [row[:] for row in m]
    size = math.sqrt(sum(v * v for row in x for v in row)) + 1e-7  # now every singular value is at most 1
    x = [[v / size for v in row] for row in x]
    a, b, c = NS
    for _ in range(steps):
        g = _mul(x, _t(x))
        poly = [[b * p + c * q for p, q in zip(r, s)] for r, s in zip(g, _mul(g, g))]
        x = [[a * p + q for p, q in zip(r, s)] for r, s in zip(x, _mul(poly, x))]
    return _t(x) if flip else x


def eigh(s, q=None):
    """Eigenvalues and eigenvectors (the columns of q) of a small symmetric matrix, by Jacobi rotations.

    Starting from last step's eigenvectors, one or two sweeps suffice, because momentum turns slowly."""
    k = len(s)
    q = [row[:] for row in q] if q else [[float(i == j) for j in range(k)] for i in range(k)]
    a = _mul(_t(q), _mul(s, q))
    for _ in range(30):
        off = sum(a[i][j] ** 2 for i in range(k) for j in range(i + 1, k))
        if off <= 1e-24 * sum(a[i][i] ** 2 for i in range(k)) + 1e-300:
            break
        for p in range(k - 1):
            for r in range(p + 1, k):
                if a[p][r] == 0:
                    continue
                theta = (a[r][r] - a[p][p]) / (2 * a[p][r])
                t = (1 if theta >= 0 else -1) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                sn = t * c
                for row in a:  # columns p and r
                    row[p], row[r] = c * row[p] - sn * row[r], sn * row[p] + c * row[r]
                a[p], a[r] = [c * x - sn * y for x, y in zip(a[p], a[r])], [sn * x + c * y for x, y in zip(a[p], a[r])]
                for row in q:
                    row[p], row[r] = c * row[p] - sn * row[r], sn * row[p] + c * row[r]
    return [a[i][i] for i in range(k)], q


def damped_polar(m, tau, basis=None):
    """U diag(s / sqrt(s^2 + tau^2)) V^T: a full step for singular values far above tau, s / tau below it.

    Written as (M M^T + tau^2 I)^(-1/2) M on the short side. Returns the matrix and the eigenvectors, to start from next
    time."""
    flip = len(m) > len(m[0])
    x = _t(m) if flip else m
    lam, q = eigh(_mul(x, _t(x)), basis)
    top = max(lam)
    scale = [1 / math.sqrt(v + tau * tau) if v + tau * tau > 1e-12 * top + 1e-300 else 0.0 for v in lam]
    f = [[sum(qi[k] * scale[k] * qj[k] for k in range(len(lam))) for qj in q] for qi in q]
    out = _mul(f, x)
    return (_t(out) if flip else out), q


def muon(problem, lr, beta=0.95, gate=None):
    """Muon for the weights of the hidden layers, AdamW for the biases and the output layer, with one rate for both.

    Each matrix's step is scaled by 0.2 sqrt(max(rows, columns)), so that it is about as large as an AdamW step (Liu et
    al. 2025). With `gate` (kappa), the polar step is replaced by `damped_polar` at the noise edge
    tau = kappa * nu * s * (sqrt(rows) + sqrt(columns)): s is the measured noise per entry of the gradient, nu what
    momentum makes of it, and the sum of square roots the largest singular value of a matrix of pure noise."""
    blocks, side = [], []
    for i, (start, end, width) in enumerate(problem.slices):
        rows = (end - start) // width
        if i < len(problem.slices) - 1:
            blocks.append([rows, width - 1, [start + r * width + c for r in range(rows) for c in range(width - 1)]])
            side += [start + r * width + width - 1 for r in range(rows)]
        else:
            side += list(range(start, end))
    others = adam(lr)
    state = [{"b": None, "s": 0.0, "q": None} for _ in blocks]
    t, heard = 0, 0

    def step(g, z=None):
        nonlocal t, heard
        t += 1
        move = [0.0] * len(g)
        for k, v in zip(side, others([g[k] for k in side])):
            move[k] = v
        heard += z is not None
        for (rows, cols, idx), st in zip(blocks, state):
            grad = [[g[idx[r * cols + c]] for c in range(cols)] for r in range(rows)]
            st["b"] = grad if st["b"] is None else [[beta * u + v for u, v in zip(p, w)] for p, w in zip(st["b"], grad)]
            ahead = [[v + beta * u for u, v in zip(p, w)] for p, w in zip(st["b"], grad)]  # Nesterov: g + beta * buffer
            if gate is None:
                o = newton_schulz(ahead)
            else:
                if z is not None:
                    st["s"] = 0.95 * st["s"] + 0.05 * sum(z[k] ** 2 for k in idx) / len(idx)
                s = math.sqrt(st["s"] / (1 - 0.95**heard)) if heard else 0.0
                # the noise of g_t + beta * sum(beta^k g_(t-k)): (1 + beta)^2 + beta^4 + ... + beta^(2t), times s^2
                nu = math.sqrt((1 + beta) ** 2 + beta**4 * (1 - beta ** (2 * (t - 1))) / (1 - beta * beta))
                o, st["q"] = damped_polar(ahead, gate * nu * s * (math.sqrt(rows) + math.sqrt(cols)), st["q"])
            size = lr * 0.2 * math.sqrt(max(rows, cols))
            for r in range(rows):
                for c in range(cols):
                    move[idx[r * cols + c]] = -size * o[r][c]
        return move

    step.halves = gate is not None
    return step


# ---- training ----


def train(problem, run, step, batch, decay=0.0):
    """Walk through the points in random order, a batch at a time. One pass over all of them is an epoch."""
    x = first = problem.begin(run.seed)
    n = len(problem.points)
    batch, order, steps, last = min(batch, n), [], 0, None
    measure(problem, run, x, first, None, "the first random weights")
    while True:
        if len(order) < batch:
            order = run.rng.sample(range(n), n)
        chosen, order = order[:batch], order[batch:]
        run.spend(batch)
        if getattr(step, "halves", False):  # two halves cost what the whole batch costs, and their difference is noise
            g, loss, z, last = _halves(problem, x, chosen, last if steps else None)
            move = step(g, z)
        else:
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


def _halves(problem, x, chosen, last):
    """The batch's gradient and a sample with the same noise per entry: (g1 - g2) sqrt(n1 n2) / (n1 + n2).

    With a batch of one there are no halves; then the difference from the last example stands in: (g_t - g_(t-1)) / sqrt 2."""
    if len(chosen) < 2:
        g, loss = problem.gradient(x, chosen)
        return g, loss, last and [(a - b) / math.sqrt(2) for a, b in zip(g, last)], g
    cut = len(chosen) // 2
    (g1, l1), (g2, l2) = problem.gradient(x, chosen[:cut]), problem.gradient(x, chosen[cut:])
    n1, n2 = cut, len(chosen) - cut
    w = math.sqrt(n1 * n2) / (n1 + n2)
    g = [(n1 * a + n2 * b) / (n1 + n2) for a, b in zip(g1, g2)]
    return g, (n1 * l1 + n2 * l2) / (n1 + n2), [w * (a - b) for a, b in zip(g1, g2)], g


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


@method("muon", "Muon", "whole matrices", NETWORK,
        "Each layer steps equally far in every direction its gradient points to: the quiet ones are turned up as loud as the strong.",
        (_rate(0.1), Param("beta", "Momentum", 0.95, 0, 0.99), BATCH))
def train_muon(problem, run, rate=0.1, beta=0.95, batch=16):
    return train(problem, run, muon(problem, rate, beta), batch)


@method("noise_muon", "Noise-gated Muon", "whole matrices", NETWORK,
        "Muon with a noise gate: directions louder than the measured noise take a full step, those buried in it only what they deserve.",
        (_rate(0.3), Param("beta", "Momentum", 0.95, 0, 0.99), Param("gate", "Noise gate", 1.0, 0.1, 10, log=True), BATCH))
def train_noise_muon(problem, run, rate=0.3, beta=0.95, gate=1.0, batch=16):
    return train(problem, run, muon(problem, rate, beta, gate), batch)
