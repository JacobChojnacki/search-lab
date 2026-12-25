"""Methods that ask for the slope. Each gradient costs `problem.gradient_effort` evaluations."""
from __future__ import annotations

import math

from zto.lab.core import Param, method
from zto.lab.methods import optimizers

CONTINUOUS = ("landscape", "flight")
RATE = Param("rate", "Learning rate", 1.0, 0.05, 30, log=True)


def _slope(problem, run, x):
    run.spend(problem.gradient_effort)
    return problem.gradient(x)


def _descend(problem, run, update, label):
    """The loop shared by all first-order methods; `update(gradient)` returns the step to take."""
    x = problem.start
    cost = run.evaluate(x)
    run.frame(x, cost, "start", force=True)
    tiny, still = 1e-7 * problem.span, 0
    while True:
        g = _slope(problem, run, x)
        step = update(g)
        y = problem.clip(v + s for v, s in zip(x, step))
        cost = run.evaluate(y)
        moved, size = math.dist(x, y), math.hypot(*g)
        run.frame(y, cost, f"slope {size:.3g}, {label}", g=[round(-v / (size or 1), 3) for v in g[:2]])
        x = y
        still = still + 1 if moved < tiny else 0
        if still >= 5:
            return "the slope here is zero: nothing left to follow" if size < 1e-3 * problem.typical_slope else "step size vanished"


def _unit(problem, share):
    """A rate of 1 moves `share` of the map's width per step on a typical slope, whatever the units of the problem."""
    return share * problem.span / problem.typical_slope


@method("gradient", "Gradient descent", "gradient", CONTINUOUS,
        "A ball in honey: it always rolls down the slope under it and stops in the first dip.", (RATE,))
def gradient_descent(problem, run, rate=1.0):
    lr = rate * _unit(problem, 0.02)
    return _descend(problem, run, lambda g: [-lr * v for v in g], "one step straight down")


@method("momentum", "Momentum", "gradient", CONTINUOUS,
        "A heavy ball: it gathers speed, coasts through small dips and overshoots.",
        (RATE, Param("beta", "Momentum", 0.9, 0, 0.99)))
def momentum(problem, run, rate=1.0, beta=0.9):
    lr, velocity = rate * _unit(problem, 0.01), [0.0] * problem.dim

    def update(g):
        velocity[:] = [beta * v - lr * d for v, d in zip(velocity, g)]
        return velocity

    return _descend(problem, run, update, "speed carried over from earlier steps")


@method("adam", "Adam", "gradient", CONTINUOUS,
        "A walker who sets the stride separately for each direction, long where the ground is even.",
        (RATE, Param("beta", "Momentum", 0.9, 0, 0.99)))
def adam(problem, run, rate=1.0, beta=0.9, beta2=0.999):
    lr, m, v, t = rate * 0.01 * problem.span, [0.0] * problem.dim, [0.0] * problem.dim, 0

    def update(g):
        nonlocal t
        t += 1
        m[:] = [beta * a + (1 - beta) * d for a, d in zip(m, g)]
        v[:] = [beta2 * a + (1 - beta2) * d * d for a, d in zip(v, g)]
        scale = math.sqrt(1 - beta2**t) / (1 - beta**t)
        return [-lr * scale * a / (math.sqrt(b) + 1e-12) for a, b in zip(m, v)]

    return _descend(problem, run, update, "stride set per axis")


@method("nesterov", "Nesterov momentum", "gradient", CONTINUOUS,
        "The heavy ball with a look around the corner: it brakes before the bend, not after it.",
        (RATE, Param("beta", "Momentum", 0.9, 0, 0.99)))
def nesterov(problem, run, rate=1.0, beta=0.9):
    return _descend(problem, run, optimizers.nesterov(rate * _unit(problem, 0.01), beta), "speed, corrected by a look ahead")


@method("rmsprop", "RMSprop", "gradient", CONTINUOUS,
        "Every direction has its own gears: quiet ones shift up, loud ones shift down.",
        (RATE, Param("memory", "Memory", 0.9, 0.5, 0.999)))
def rmsprop(problem, run, rate=1.0, memory=0.9):
    return _descend(problem, run, optimizers.rmsprop(rate * 0.01 * problem.span, memory), "stride set per axis")


@method("nadam", "NAdam", "gradient", CONTINUOUS, "Adam that already leans into the next step.",
        (RATE, Param("beta", "Momentum", 0.9, 0, 0.99)))
def nadam(problem, run, rate=1.0, beta=0.9):
    return _descend(problem, run, optimizers.adam(rate * 0.01 * problem.span, beta, ahead=True), "stride set per axis, one step ahead")


@method("bfgs", "BFGS", "gradient", CONTINUOUS,
        "A surveyor: learns the curvature from past slopes and jumps to where the valley floor should be.")
def bfgs(problem, run):
    return quasi_newton(problem, run, problem.start)


@method("multistart", "Many gradient starts", "gradient", CONTINUOUS,
        "Not one surveyor but a bus full of them, dropped off all over the map: one is bound to land in the right valley.")
def multistart(problem, run):
    """BFGS again and again from random places. The cheapest cure for local minima, and a hard one to beat."""
    drops = 0
    x = problem.start
    while True:
        drops += 1
        quasi_newton(problem, run, x, f"start {drops}, ", patience=1e-4)
        x = problem.random(run.rng)


def quasi_newton(problem, run, x, note="", patience=0.0):
    """BFGS with backtracking. `patience`: stop once a step gains less than this share of the cost."""
    n = problem.dim
    cost, g = run.evaluate(x), _slope(problem, run, x)
    unit = _unit(problem, 0.03)
    inverse = [[unit * (i == j) for j in range(n)] for i in range(n)]  # estimate of the inverse Hessian
    run.frame(x, cost, f"{note}start", force=True)
    while True:
        direction = [-sum(row[j] * g[j] for j in range(n)) for row in inverse]
        fall = sum(a * b for a, b in zip(direction, g))
        if fall >= 0:  # the estimate went bad: fall back to steepest descent
            inverse = [[unit * (i == j) for j in range(n)] for i in range(n)]
            direction = [-unit * v for v in g]
            fall = -unit * sum(v * v for v in g)
        stride = 1.0
        while True:  # backtrack until the step pays off (Armijo rule)
            y = problem.clip(v + stride * s for v, s in zip(x, direction))
            c = run.evaluate(y)
            if c <= cost + 1e-4 * stride * fall and c < cost:
                break
            stride /= 2
            if stride < 1e-10:
                return "no downhill step left: bottom of this valley"
        h = _slope(problem, run, y)
        s, d = [b - a for a, b in zip(x, y)], [b - a for a, b in zip(g, h)]
        run.frame(y, c, f"{note}step length {stride:.3g} of the predicted jump", g=[_norm(direction, k) for k in range(2)])
        curve = sum(a * b for a, b in zip(s, d))
        if curve > 1e-12:
            hd = [sum(row[j] * d[j] for j in range(n)) for row in inverse]
            bend = (1 + sum(a * b for a, b in zip(d, hd)) / curve) / curve
            inverse = [[inverse[i][j] + bend * s[i] * s[j] - (hd[i] * s[j] + s[i] * hd[j]) / curve for j in range(n)]
                       for i in range(n)]
        gain = cost - c
        x, cost, g = y, c, h
        if gain < patience * abs(cost) + 1e-12 * patience:
            return "the last step gained next to nothing"


def _norm(vector, k):
    return round(vector[k] / (math.hypot(*vector) or 1), 3)
