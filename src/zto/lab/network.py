"""A small neural network, trained from scratch in plain Python: two coordinates in, one probability out.

The problem is the training itself. A solution is the list of all weights, its cost is the average cross-entropy over the
training points. A gradient can be taken on a handful of points only (a mini-batch), which is cheap and noisy: that is
what makes training different from rolling down a surface.
"""
from __future__ import annotations

import math
import random

from operator import mul

from zto.lab.core import Problem

# value from the weighted sum, derivative from the value, and how wide the first random weights are spread
ACTIVATIONS = {
    "tanh": (math.tanh, lambda h: 1 - h * h, lambda inputs, outputs: math.sqrt(2 / (inputs + outputs))),
    "relu": (lambda z: z if z > 0 else 0.0, lambda h: 1.0 if h > 0 else 0.0, lambda inputs, outputs: math.sqrt(2 / inputs)),
    "sigmoid": (lambda z: _sigmoid(z), lambda h: h * (1 - h), lambda inputs, outputs: math.sqrt(2 / (inputs + outputs))),
}


def _sigmoid(z):
    return 1 / (1 + math.exp(-z)) if z > -700 else 0.0


def _surprise(z, label):
    """Cross-entropy of the output z (before the sigmoid) for a point of this label, without overflow."""
    z = z if label else -z
    return math.log1p(math.exp(-z)) if z > -30 else -z


class Network(Problem):
    kind = "network"
    unit = "examples seen"
    cost_label = "loss"
    budget = 30_000
    best_method = "adam"
    draws_best = False  # a frame holds all weights already

    def __init__(self, points, hidden=(8, 8), activation="tanh", scale=None, title="Your points", hint="", test=None):
        self.points = [[float(x), float(y), int(bool(label))] for x, y, label in points]
        if not 4 <= len(self.points) <= 600 or len({p[2] for p in self.points}) < 2:
            raise ValueError("training needs between 4 and 600 points, and some of each kind")
        if not all(math.isfinite(v) for p in self.points for v in p):
            raise ValueError("the coordinates have to be finite numbers")
        self.hidden = [int(n) for n in hidden]
        if not 1 <= len(self.hidden) <= 6 or not all(1 <= n <= 16 for n in self.hidden):
            raise ValueError("use 1 to 6 hidden layers with 1 to 16 neurons each")
        if activation not in ACTIVATIONS:
            raise ValueError(f"unknown activation {activation}. Use one of {', '.join(ACTIVATIONS)}")
        reach = max(1.0, *(abs(v) for p in self.points for v in p[:2]))
        self.bounds = [round(-1.08 * reach, 4), round(1.08 * reach, 4)]
        self.activation, self.scale = activation, [float(v) for v in scale or (2 / reach, 2 / reach)]
        self.title, self.hint = title, hint
        self.sizes = [2, *self.hidden, 1]
        self.inputs = [[x * self.scale[0], y * self.scale[1], 1.0] for x, y, _ in self.points]
        self.labels = [p[2] for p in self.points]
        # points the training never sees, drawn the same way: the loss on them says how well the network generalises
        self.test = [[float(x), float(y), int(bool(label))] for x, y, label in test] if test else None
        self.test_inputs = [[x * self.scale[0], y * self.scale[1], 1.0] for x, y, _ in self.test or []]
        self.slices, at = [], 0  # where the weights of each layer sit in the long list
        for n, m in zip(self.sizes, self.sizes[1:]):
            self.slices.append((at, at + (n + 1) * m, n + 1))
            at += (n + 1) * m
        self.dim = at

    # ---- the network ----
    def _layers(self, x):
        """The long list as one table per layer: a row per neuron, its last number is the bias."""
        return [[x[k : k + width] for k in range(start, end, width)] for start, end, width in self.slices]

    def _forward(self, layers, point):
        """What every layer passes on, each with a 1 at the end for the bias, and the output."""
        f, seen, h = ACTIVATIONS[self.activation][0], [point], point
        for table in layers[:-1]:
            h = [f(sum(map(mul, row, h))) for row in table]
            h.append(1.0)
            seen.append(h)
        return seen, sum(map(mul, layers[-1][0], h))

    def cost(self, x):
        layers = self._layers(x)
        try:
            total = sum(_surprise(self._forward(layers, p)[1], t) for p, t in zip(self.inputs, self.labels))
        except (OverflowError, ValueError):
            return 1e12
        return total / len(self.labels) if math.isfinite(total) else 1e12

    def test_cost(self, x):
        """The average loss on the held-out points."""
        layers = self._layers(x)
        try:
            total = sum(_surprise(self._forward(layers, p)[1], t) for p, (_, _, t) in zip(self.test_inputs, self.test))
        except (OverflowError, ValueError):
            return 1e12
        return total / len(self.test) if math.isfinite(total) else 1e12

    def gradient(self, x, batch):
        """Backpropagation, averaged over the points in `batch`. Returns the slope and the loss on those points."""
        slope_of = ACTIVATIONS[self.activation][1]
        layers = self._layers(x)
        columns = [list(zip(*table)) for table in layers]
        sums = [[[0.0] * len(row) for row in table] for table in layers]
        total = 0.0
        for k in batch:
            seen, z = self._forward(layers, self.inputs[k])
            label = self.labels[k]
            total += _surprise(z, label)
            blame = [_sigmoid(z) - label]  # how the loss changes with the input of each neuron of this layer
            for i in range(len(layers) - 1, -1, -1):
                h, table = seen[i], sums[i]
                for j, b in enumerate(blame):
                    if b:
                        table[j] = [s + b * v for s, v in zip(table[j], h)]
                if i:
                    blame = [slope_of(v) * sum(map(mul, column, blame)) for column, v in zip(columns[i], h[:-1])]
        n = len(batch)
        return [v / n for table in sums for row in table for v in row], total / n

    def right(self, x) -> float:
        """Share of the training points on the correct side."""
        layers = self._layers(x)
        return sum((self._forward(layers, p)[1] > 0) == bool(t) for p, t in zip(self.inputs, self.labels)) / len(self.labels)

    def per_layer(self, vector):
        """Typical size of the numbers in `vector`, layer by layer."""
        return [float(f"{math.sqrt(sum(v * v for v in vector[a:b]) / (b - a)):.3g}") for a, b, _ in self.slices]

    # ---- moves, for methods that do not use the slope ----
    def begin(self, seed):
        """The first random weights: every method with the same seed starts from the same ones."""
        return self.random(random.Random(f"weights {seed}"))

    def random(self, rng):
        spread, x = ACTIVATIONS[self.activation][2], []
        for n, m in zip(self.sizes, self.sizes[1:]):
            s = spread(n, m)
            for _ in range(m):
                x += [rng.gauss(0, s) for _ in range(n)] + [0.0]
        return x

    def neighbour(self, x, rng, size=0.3):
        return [v + rng.gauss(0, size) for v in x]

    def crossover(self, a, b, rng):
        """Whole neurons from one parent or the other."""
        child = []
        for start, end, width in self.slices:
            for k in range(start, end, width):
                child += (a if rng.random() < 0.5 else b)[k : k + width]
        return child

    def effort(self, x):
        """Only forward, for every point: about a third of the work of a gradient on all of them."""
        return max(1, len(self.points) // 3)

    # ---- reporting ----
    def reference(self):
        return 0.0

    def target(self):
        return 0.1

    def score(self, cost):
        return "Blew up" if cost >= 100 else f"Loss {cost:.2g}" if cost >= 1e-4 else "Loss below 0.0001"

    def view(self, x):
        return [float(f"{v:.4g}") for v in x]

    def spec(self):
        return {"kind": self.kind, "title": self.title, "hint": self.hint, "points": self.points, "hidden": self.hidden,
                "activation": self.activation, "scale": self.scale, **({"test": self.test} if self.test else {})}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "points": self.points, "sizes": self.sizes,
                "activation": self.activation, "scale": self.scale, "bounds": self.bounds, "weights": self.dim, "spec": self.spec()}


# ---- points to learn ----


def _place(points):
    return [[round(x, 3), round(y, 3), label] for x, y, label in points]


def spiral(n=160, seed=1, turns=1.15, noise=0.025, test=True, **more) -> Network:
    rng, points = random.Random(seed), []
    for k in range(n):
        label, r = k % 2, 0.12 + 0.83 * (k // 2) / (n // 2 - 1)
        a = 2 * math.pi * turns * r + math.pi * label
        points.append((r * math.cos(a) + rng.gauss(0, noise), r * math.sin(a) + rng.gauss(0, noise), label))
    held = spiral(n=max(n, 200), seed=seed + 100, turns=turns, noise=noise, test=False, **more).points if test else None
    return Network(_place(points), **{"title": "Spiral", "hint": "Two arms wound around each other: the sheet has to twist.", **more, "test": held})


def moons(n=140, seed=2, noise=0.07, test=True, **more) -> Network:
    rng, points = random.Random(seed), []
    for k in range(n):
        label, a = k % 2, math.pi * (k // 2) / (n // 2 - 1)
        x, y = (math.cos(a) - 0.5, math.sin(a) - 0.25) if label else (0.5 - math.cos(a), 0.25 - math.sin(a))
        points.append((0.62 * x + rng.gauss(0, noise), 0.9 * y + rng.gauss(0, noise), label))
    held = moons(n=max(n, 200), seed=seed + 100, noise=noise, test=False, **more).points if test else None
    return Network(_place(points), **{"title": "Two moons", "hint": "Two arcs that reach into each other.", **more, "test": held})


def island(n=140, seed=3, noise=0.06, test=True, **more) -> Network:
    rng, points = random.Random(seed), []
    for k in range(n):
        label, a = k % 2, rng.uniform(0, 2 * math.pi)
        r = 0.32 * math.sqrt(rng.random()) if label else 0.78
        points.append((r * math.cos(a) + rng.gauss(0, noise), r * math.sin(a) + rng.gauss(0, noise), label))
    held = island(n=max(n, 200), seed=seed + 100, noise=noise, test=False, **more).points if test else None
    return Network(_place(points), **{"title": "Island", "hint": "One group inside the other: a hill in the middle.", **more, "test": held})
