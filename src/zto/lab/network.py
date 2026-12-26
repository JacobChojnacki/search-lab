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


LOSSES = ("cross-entropy", "focal", "dice", "dice + cross-entropy")
FOCUS = 2.0  # gamma of the focal loss (Lin et al. 2017)


def _focal(z, label):
    """Cross-entropy, scaled down by (1 - p_t)^gamma for points the network already gets right."""
    pt = _sigmoid(z) if label else 1 - _sigmoid(z)
    return (1 - pt) ** FOCUS * _surprise(z, label)


def _soft_dice(zs, labels):
    """1 - soft Dice of the probabilities against the labels, smoothed by 1 (Milletari et al. 2016)."""
    p = [_sigmoid(z) for z in zs]
    meet = sum(a * t for a, t in zip(p, labels))
    return 1 - (2 * meet + 1) / (sum(p) + sum(labels) + 1)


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

    def __init__(self, points, hidden=(8, 8), activation="tanh", scale=None, title="Your points", hint="", test=None, loss="cross-entropy",
                 measures=False):
        self.points = [[float(x), float(y), int(bool(label))] for x, y, label in points]
        if not 4 <= len(self.points) <= 600 or len({p[2] for p in self.points}) < 2:
            raise ValueError("training needs between 4 and 600 points, and some of each kind")
        if not all(math.isfinite(v) for p in self.points for v in p):
            raise ValueError("the coordinates have to be finite numbers")
        self.hidden = [int(n) for n in hidden]
        if not 1 <= len(self.hidden) <= 6 or not all(1 <= n <= 16 for n in self.hidden):
            raise ValueError("use 1 to 6 hidden layers with 1 to 16 neurons each")
        if loss not in LOSSES:
            raise ValueError(f"unknown loss {loss}. Use one of {', '.join(LOSSES)}")
        self.loss, self.measures = loss, bool(measures)  # measures: also report Dice, recall and calibration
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

    def _many(self, layers, inputs):
        """The output for many points at once, layer by layer: one tight loop per weight instead of a call per point and
        neuron. Several times faster in plain Python; the same numbers up to rounding in the last digit."""
        f, cols = ACTIVATIONS[self.activation][0], [list(c) for c in zip(*inputs)][:-1]  # the last input is the 1 for the bias
        for i, table in enumerate(layers):
            out = []
            for row in table:
                acc = [row[0] * c for c in cols[0]]
                for w, col in zip(row[1:-1], cols[1:]):
                    acc = [a + w * c for a, c in zip(acc, col)]
                b = row[-1]
                out.append([a + b for a in acc] if i == len(layers) - 1 else [f(a + b) for a in acc])
            cols = out
        return cols[0]

    def _loss_of(self, layers, inputs, labels):
        try:
            return self._loss_from(self._many(layers, inputs), labels)
        except (OverflowError, ValueError):
            return 1e12

    def _loss_from(self, zs, labels):
        """The loss, given the network's numbers before the sigmoid."""
        try:
            if self.loss == "dice":
                return _soft_dice(zs, labels)
            if self.loss == "dice + cross-entropy":  # as nnU-Net trains
                return _soft_dice(zs, labels) + sum(map(_surprise, zs, labels)) / len(labels)
            each = _focal if self.loss == "focal" else _surprise
            total = sum(each(z, t) for z, t in zip(zs, labels)) / len(labels)
        except (OverflowError, ValueError):
            return 1e12
        return total if math.isfinite(total) else 1e12

    def cost(self, x):
        return self._loss_of(self._layers(x), self.inputs, self.labels)

    def outputs(self, x, held=False):
        """The network's numbers before the sigmoid, for the training points or the held-out ones."""
        return self._many(self._layers(x), self.test_inputs if held else self.inputs)

    def held_out(self, x, calibrate=True):
        """The loss on the held-out points and, for problems that measure, the report: one pass through the network."""
        zs = self.outputs(x, True)
        return self._loss_from(zs, [p[2] for p in self.test]), (self.report(x, zs, calibrate) if self.measures else None)

    def report(self, x, zs=None, calibrate=True):
        """Dice and recall of the decision (output above one half), and how well the stated probabilities hold, on the
        held-out points if there are any: ten bins of [confidence, share right, count], the expected calibration error, the
        temperature that would fix it best and the error after it (Guo et al. 2017)."""
        held = bool(self.test)
        labels = [p[2] for p in self.test] if held else self.labels
        zs = zs if zs is not None else self.outputs(x, held)
        said = [z > 0 for z in zs]
        hits = sum(a and t for a, t in zip(said, labels))
        dice = 2 * hits / max(1, sum(said) + sum(labels))
        recall = hits / max(1, sum(labels))

        def bins(temp):
            rows = [[0.0, 0.0, 0] for _ in range(10)]
            for z, t in zip(zs, labels):
                p = _sigmoid(z / temp)
                conf, right = max(p, 1 - p), (p > 0.5) == bool(t)
                k = min(9, int((conf - 0.5) * 20))
                rows[k][0] += conf
                rows[k][1] += right
                rows[k][2] += 1
            return [[r[0] / r[2], r[1] / r[2], r[2]] if r[2] else [0.5 + 0.05 * (k + 0.5), 0.0, 0] for k, r in enumerate(rows)]

        def error(rows):
            return sum(abs(c - a) * n for c, a, n in rows) / len(zs)

        out = {"dice": round(dice, 3), "recall": round(recall, 3), "found": hits, "of": sum(labels)}
        if calibrate:  # the calibration chart shows the end of a training: the bins and the temperature search only there
            now = bins(1.0)
            best = min((math.exp(-1.5 + 3 * k / 30) for k in range(31)), key=lambda temp: error(bins(temp)))
            out |= {"bins": [[round(c, 3), round(a, 3), n] for c, a, n in now], "ece": round(error(now), 4),
                    "temp": round(best, 3), "eceT": round(error(bins(best)), 4)}
        return out

    def test_cost(self, x):
        """The loss on the held-out points."""
        return self._loss_of(self._layers(x), self.test_inputs, [p[2] for p in self.test])

    def gradient(self, x, batch):
        """Backpropagation, averaged over the points in `batch`. Returns the slope and the loss on those points."""
        slope_of = ACTIVATIONS[self.activation][1]
        layers = self._layers(x)
        columns = [list(zip(*table)) for table in layers]
        sums = [[[0.0] * len(row) for row in table] for table in layers]
        n = len(batch)
        passes = [self._forward(layers, self.inputs[k]) for k in batch]
        labels = [self.labels[k] for k in batch]
        zs = [z for _, z in passes]
        if self.loss.startswith("dice"):  # one loss for the whole batch: each output's share of it
            p = [_sigmoid(z) for z in zs]
            meet, size = sum(a * t for a, t in zip(p, labels)), sum(p) + sum(labels) + 1
            total = _soft_dice(zs, labels) * n
            first = [-(2 * t * size - (2 * meet + 1)) / (size * size) * a * (1 - a) * n for a, t in zip(p, labels)]
            if self.loss != "dice":  # plus cross-entropy, point by point
                total += sum(map(_surprise, zs, labels))
                first = [f + a - t for f, a, t in zip(first, p, labels)]
        elif self.loss == "focal":
            total, first = 0.0, []
            for z, t in zip(zs, labels):
                pt = _sigmoid(z) if t else 1 - _sigmoid(z)
                total += _focal(z, t)
                log = math.log(max(pt, 1e-300))
                first.append((1 if t else -1) * (1 - pt) ** FOCUS * (FOCUS * pt * log - (1 - pt)))
        else:
            total = sum(_surprise(z, t) for z, t in zip(zs, labels))
            first = [_sigmoid(z) - t for z, t in zip(zs, labels)]
        for (seen, z), b0 in zip(passes, first):
            blame = [b0]  # how the loss changes with the input of each neuron of this layer
            for i in range(len(layers) - 1, -1, -1):
                h, table = seen[i], sums[i]
                for j, b in enumerate(blame):
                    if b:
                        table[j] = [s + b * v for s, v in zip(table[j], h)]
                if i:
                    blame = [slope_of(v) * sum(map(mul, column, blame)) for column, v in zip(columns[i], h[:-1])]
        return [v / n for table in sums for row in table for v in row], total / n

    def right(self, x) -> float:
        """Share of the training points on the correct side."""
        return sum((z > 0) == bool(t) for z, t in zip(self.outputs(x), self.labels)) / len(self.labels)

    def cost_and_right(self, x):
        """The loss on all training points and the share on the correct side, from one pass."""
        try:
            zs = self.outputs(x)
        except (OverflowError, ValueError):
            return 1e12, 0.0
        return self._loss_from(zs, self.labels), sum((z > 0) == bool(t) for z, t in zip(zs, self.labels)) / len(self.labels)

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
                "activation": self.activation, "scale": self.scale, **({"test": self.test} if self.test else {}),
                **({"loss": self.loss} if self.loss != "cross-entropy" else {}), **({"measures": True} if self.measures else {})}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "points": self.points, "sizes": self.sizes, "loss": self.loss,
                "measures": self.measures, "test": self.test,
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


# ---- points like medical data: what goes wrong with real labels and real scanners ----


def _lesion_points(n, seed, share):
    rng, points, k, yes = random.Random(seed), [], round(n * share), 0
    centre, radius = (0.35, -0.2), 0.23
    while len(points) < n:
        x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        inside = math.hypot(x - centre[0], y - centre[1]) < radius
        if inside and yes < k or not inside and len(points) - yes < n - k:
            points.append((x, y, int(inside)))
            yes += inside
    return _place(points)


def lesion(n=320, seed=11, share=0.04, test=True, **more) -> Network:
    """A small round lesion in a field of healthy tissue: about one point in 25 is positive, as with lesion voxels. The
    held-out set is larger (1,000 points, 40 positive) so that Dice and recall move in steps of a few per cent, not 6."""
    points = _lesion_points(n, seed, share)
    held = _lesion_points(1000, seed + 100, share) if test else None
    return Network(points, **{"title": "Small lesion", "hint": "Only one point in 25 is positive. A network that says “healthy” everywhere is 96% right and useless: watch Dice and recall, not the loss.",
                                      "measures": True, **more, "test": held})


def noisy_labels(n=160, seed=12, flip=0.15, **more) -> Network:
    """Two moons whose training labels are wrong for 15% of the points, as when annotators disagree. The held-out labels are clean."""
    net = moons(n=n, seed=seed, noise=0.08, **more)
    rng = random.Random(seed + 7)
    wrong = set(rng.sample(range(n), round(flip * n)))
    points = [[x, y, 1 - t if i in wrong else t] for i, (x, y, t) in enumerate(net.points)]
    return Network(points, **{**{k: v for k, v in net.spec().items() if k not in ("kind", "points")}, "title": "Noisy labels",
                              "hint": "15% of the training labels are flipped, as when two annotators disagree. Held-out labels are clean: a network that learns the flips by heart pays for it there.",
                              "measures": True, **more})


def other_scanner(n=140, seed=2, gain=1.35, offset=(0.18, -0.1), **more) -> Network:
    """Train on one scanner, test on another: the held-out points are the same shapes, stretched and shifted."""
    net = moons(n=n, seed=seed, **more)
    held = [[round(gain * x + offset[0], 3), round(gain * y + offset[1], 3), t] for x, y, t in net.test]
    return Network(net.points, **{**{k: v for k, v in net.spec().items() if k not in ("kind", "points", "test")}, "title": "Another scanner",
                                  "hint": "The held-out points come from a different scanner: the same two shapes, 35% larger and shifted. The training loss says nothing about that.",
                                  "measures": True, **more, "test": held})


def breast_cancer(train=400, **more) -> Network:
    """Real data: 569 breast masses, two principal components of 30 measurements. 400 to train, 169 held out."""
    from zto.lab.wdbc import POINTS

    return Network(POINTS[:train], **{"title": "Breast cancer (real data)", "hint": "Real cases (Wolberg et al., UCI, CC BY 4.0): 30 measurements of cell nuclei squeezed into two numbers. Malignant is light. 169 cases are held out.",
                                      "hidden": (8,), "measures": True, **more, "test": POINTS[train:]})
