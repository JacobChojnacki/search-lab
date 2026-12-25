"""A drone flight through a city in 3D: the shortest smooth path that touches nothing."""
from __future__ import annotations

import math
import random

from zto.lab.core import Problem, _short

SIZE, CEILING, FLOOR = 100.0, 50.0, 1.5
WAYPOINTS, SAMPLES = 6, 48


class Polyline(list):
    """A path given point by point, as graph and tree searches build it. (A plain list of numbers holds waypoints.)"""


def _spline(controls, samples):
    """Weights of a clamped cubic B-spline: sample m of the curve is sum(w * control[k] for k, w in rows[m])."""
    degree, spans = 3, controls - 3
    knots = [0.0] * degree + [k / spans for k in range(spans + 1)] + [1.0] * degree
    rows = []
    for m in range(samples):
        t = min(m / (samples - 1), 1 - 1e-12)
        weights = [float(knots[k] <= t < knots[k + 1]) for k in range(len(knots) - 1)]
        for d in range(1, degree + 1):  # Cox and de Boor
            weights = [
                ((t - knots[k]) / (knots[k + d] - knots[k]) * weights[k] if knots[k + d] > knots[k] else 0.0)
                + ((knots[k + d + 1] - t) / (knots[k + d + 1] - knots[k + 1]) * weights[k + 1]
                   if knots[k + d + 1] > knots[k + 1] else 0.0)
                for k in range(len(weights) - 1)]
        rows.append([(k, w) for k, w in enumerate(weights) if w > 1e-12])
    return rows


class Flight(Problem):
    """Buildings are boxes `[x, y, width, depth, height]`, with an optional sixth number: how high the box floats.

    A solution is six free waypoints, 18 numbers. They bend a smooth curve from start to goal. Its cost is

        length + climbing + the time spent inside or too close to a building.

    The last part grows with depth, so a path stuck in a wall can feel which way is out. That makes the cost smooth, and
    every method written for surfaces works here unchanged.
    """

    kind = "flight"
    unit = "evaluations"
    cost_label = "flight cost"
    budget = 4000
    best_method = "tree_polish"
    continuous = True
    spread = 0.25
    gradient_effort = 4
    clearance, climbing, harm = 2.0, 0.5, 3.0

    def __init__(self, buildings, start=(4, 50, 8), goal=(96, 50, 8), title="Your city", hint="", best=None):
        self.buildings = [[float(v) for v in (*b, 0)[:6]] for b in buildings]
        if len(self.buildings) > 60:
            raise ValueError("keep the city under 60 buildings")
        if any(len(b) != 6 or min(b[2:5]) <= 0 for b in self.buildings):
            raise ValueError("a building needs x, y, width, depth, height, all sizes positive")
        self.boxes = [(x, x + w, y, y + d, z, z + h) for x, y, w, d, h, z in self.buildings]
        self.a, self.b = [float(v) for v in start], [float(v) for v in goal]
        for name, p in (("start", self.a), ("goal", self.b)):
            if len(p) != 3 or not (0 <= p[0] <= SIZE and 0 <= p[1] <= SIZE and FLOOR <= p[2] <= CEILING):
                raise ValueError(f"the {name} must lie inside the city, between {FLOOR:g} and {CEILING:g} m high")
            if self.gap(p)[0] < 0:
                raise ValueError(f"the {name} is inside a building")
        self.title, self.hint, self.best_vector = title, hint, best
        self.dim, self.span = 3 * WAYPOINTS, SIZE
        self.start = [a + (b - a) * (k + 1) / (WAYPOINTS + 1) for k in range(WAYPOINTS) for a, b in zip(self.a, self.b)]
        self._reference = None
        rng = random.Random(1)
        self.typical_slope = sorted(math.hypot(*self.gradient(self.random(rng))) for _ in range(15))[7]

    _rows = _spline(WAYPOINTS + 2, SAMPLES)
    _fine = _spline(WAYPOINTS + 2, 4 * SAMPLES)

    # ---- geometry ----
    def gap(self, p):
        """Distance from p to the nearest building (negative inside) and the direction that increases it."""
        x, y, z = p
        reach = near = self.clearance + 1.0
        away = (0.0, 0.0, 0.0)
        for x0, x1, y0, y1, z0, z1 in self.boxes:
            if x < x0 - reach or x > x1 + reach or y < y0 - reach or y > y1 + reach or z > z1 + reach or z < z0 - reach:
                continue
            dx, dy, dz = max(x0 - x, x - x1), max(y0 - y, y - y1), max(z0 - z, z - z1)
            sx, sy, sz = (-1.0 if x0 - x > x - x1 else 1.0), (-1.0 if y0 - y > y - y1 else 1.0), (-1.0 if z0 - z > z - z1 else 1.0)
            if dx <= 0 and dy <= 0 and dz <= 0:
                d = max(dx, dy, dz)
                out = (sx, 0.0, 0.0) if d == dx else (0.0, sy, 0.0) if d == dy else (0.0, 0.0, sz)
            else:
                ex, ey, ez = max(dx, 0.0), max(dy, 0.0), max(dz, 0.0)
                d = math.sqrt(ex * ex + ey * ey + ez * ez)
                out = (sx * ex / d, sy * ey / d, sz * ez / d)
            if d < near:
                near, away = d, out
        return near, away

    def curve(self, x, rows=None):
        """Points along the path of a solution."""
        if isinstance(x, Polyline):
            return _resample(x, SAMPLES if rows is None else len(rows))
        c = [self.a, *(x[k : k + 3] for k in range(0, self.dim, 3)), self.b]
        return [[sum(w * c[k][i] for k, w in row) for i in range(3)] for row in rows or self._rows]

    def _hinge(self, d):
        """0 beyond the clearance, a parabola inside it, a straight line inside the building. Value and slope."""
        c = self.clearance
        if d >= c:
            return 0.0, 0.0
        return ((c - d) ** 2 / (2 * c), (d - c) / c) if d > 0 else (c / 2 - d, -1.0)

    def cost(self, x):
        pts, total, before = self.curve(x), 0.0, 0.0
        for i, p in enumerate(pts):
            danger = self._hinge(self.gap(p)[0])[0]
            if i:
                q = pts[i - 1]
                total += math.dist(p, q) * (1 + self.harm * (danger + before) / 2) + self.climbing * max(0.0, p[2] - q[2])
            before = danger
        return total

    def gradient(self, x):
        pts = self.curve(x)
        gaps = [self.gap(p) for p in pts]
        hinges = [self._hinge(d) for d, _ in gaps]
        on_points = [[0.0, 0.0, 0.0] for _ in pts]
        for i in range(1, len(pts)):
            p, q = pts[i], pts[i - 1]
            length = math.dist(p, q) or 1e-9
            weight = 1 + self.harm * (hinges[i][0] + hinges[i - 1][0]) / 2
            for k in range(3):
                pull = weight * (p[k] - q[k]) / length
                on_points[i][k] += pull
                on_points[i - 1][k] -= pull
                for j in (i, i - 1):
                    on_points[j][k] += length * self.harm / 2 * hinges[j][1] * gaps[j][1][k]
            if p[2] > q[2]:
                on_points[i][2] += self.climbing
                on_points[i - 1][2] -= self.climbing
        # points = weights x waypoints, so what the points feel flows back through the transposed weights
        grad = [0.0] * (self.dim + 6)
        for row, force in zip(self._rows, on_points):
            for k, w in row:
                for i in range(3):
                    grad[3 * k + i] += w * force[i]
        return grad[3:-3]  # start and goal do not move

    def collides(self, x) -> bool:
        """Checked four times finer than the cost, so nothing slips between two samples."""
        return any(self.gap(p)[0] < 0 for p in self.curve(x, self._fine))

    # ---- moves ----
    def clip(self, x):
        return [min(CEILING, max(FLOOR, v)) if i % 3 == 2 else min(SIZE, max(0.0, v)) for i, v in enumerate(x)]

    def random(self, rng):
        """The straight line, bowed sideways and upwards by a random amount, plus some jitter."""
        side, up, twist = rng.gauss(0, 30), abs(rng.gauss(0, 18)), rng.gauss(0, 18)
        dx, dy = self.b[0] - self.a[0], self.b[1] - self.a[1]
        flat = math.hypot(dx, dy) or 1.0
        x = []
        for k in range(WAYPOINTS):
            t = (k + 1) / (WAYPOINTS + 1)
            bow = side * math.sin(math.pi * t) + twist * math.sin(2 * math.pi * t)
            base = self.start[3 * k : 3 * k + 3]
            x += [base[0] - dy / flat * bow + rng.gauss(0, 3), base[1] + dx / flat * bow + rng.gauss(0, 3),
                  base[2] + up * math.sin(math.pi * t) + rng.gauss(0, 2)]
        return self.clip(x)

    def neighbour(self, x, rng, size=0.3):
        """Push one waypoint and drag its neighbours along."""
        k, y, reach = rng.randrange(WAYPOINTS), list(x), 45 * size
        push = [rng.gauss(0, reach), rng.gauss(0, reach), rng.gauss(0, reach / 2)]
        for j, share in ((k - 1, 0.5), (k, 1.0), (k + 1, 0.5)):
            if 0 <= j < WAYPOINTS:
                for i in range(3):
                    y[3 * j + i] += share * push[i]
        return self.clip(y)

    def crossover(self, a, b, rng):
        t = rng.uniform(-0.25, 1.25)
        return self.clip(p + t * (q - p) for p, q in zip(a, b))

    # ---- reference ----
    def fit(self, path):
        """Waypoints whose curve roughly follows a given path."""
        return self.clip(v for p in _resample(path, WAYPOINTS + 2)[1:-1] for v in p)

    def reference(self):
        if self._reference is None:
            if self.best_vector:
                self._best = list(self.best_vector)
            else:
                from zto.lab.methods.flight import plan_reference

                self._best = plan_reference(self)
            self._reference, self._best_curve = self.cost(self._best), self.curve(self._best)
        return self._reference

    def target(self):
        return self.reference() * 1.02

    def score(self, cost):
        if cost >= 1e6:
            return "Hits a building"
        extra = 100 * (cost / self.reference() - 1)
        return f"{cost:.0f} m (+{extra:.0f}%)" if extra >= 0.5 else f"{cost:.0f} m (best known)"

    def locate(self, x, cost):
        self.reference()
        return sum(map(math.dist, self.curve(x), self._best_curve)) / SAMPLES, None if cost is None else min(cost, 6 * self._reference)

    def view(self, x):
        return [[round(v, 1) for v in p] for p in self.curve(x)]

    def sketch(self, x):
        return [[round(v, 1) for v in p] for p in self.curve(x)[::5]]

    def spec(self):
        return {"kind": self.kind, "title": self.title, "hint": self.hint, "buildings": self.buildings, "start": self.a, "goal": self.b}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "buildings": self.buildings, "start": self.a,
                "goal": self.b, "size": SIZE, "ceiling": CEILING, "reference": self.reference(), "spec": self.spec()}


def _resample(path, n):
    """n points at equal distances along a polyline."""
    steps = [math.dist(p, q) for p, q in zip(path, path[1:])]
    total, out, k, done = sum(steps) or 1e-9, [], 0, 0.0
    for m in range(n):
        at = total * m / (n - 1)
        while k < len(steps) - 1 and done + steps[k] < at:
            done += steps[k]
            k += 1
        t = min(1.0, (at - done) / (steps[k] or 1e-9)) if steps else 0.0
        out.append([p + t * (q - p) for p, q in zip(path[k], path[min(k + 1, len(path) - 1)])])
    return out


# ---- cities ----


def city(blocks=5, seed=3, title="Downtown", hint="Straight ahead is blocked. Around, between or over?", best=None) -> Flight:
    """A grid of streets with one tower per block, tallest in the middle."""
    rng = random.Random(seed)
    pitch, buildings = 84 / blocks, []
    for i in range(blocks):
        for j in range(blocks):
            w, d = (pitch * rng.uniform(0.5, 0.78) for _ in range(2))
            x, y = 8 + pitch * i + (pitch - w) * rng.random(), 8 + pitch * j + (pitch - d) * rng.random()
            centre = 1 - math.hypot(x + w / 2 - 50, y + d / 2 - 50) / 70
            buildings.append([round(v, 1) for v in (x, y, w, d, 8 + 48 * centre * rng.uniform(0.55, 1.1))])
    return Flight(buildings, (3, 50, 6), (97, 50, 6), title, hint, best)


def window(best=None) -> Flight:
    """A wall across the whole city with one opening, off to the side."""
    wall = [[46, 0, 7, 64, 50], [46, 77, 7, 23, 50], [46, 64, 7, 13, 13], [46, 64, 7, 13, 23, 27]]
    towers = [[16, 24, 9, 11, 24], [10, 70, 12, 12, 34], [28, 50, 9, 9, 16], [27, 4, 10, 12, 30], [30, 84, 9, 10, 12],
              [66, 52, 10, 12, 27], [82, 74, 11, 12, 20], [80, 40, 8, 9, 14], [64, 14, 11, 11, 36], [84, 6, 10, 10, 18]]
    return Flight([*wall, *towers], (4, 30, 8), (96, 30, 8), "The window",
                  "A wall up to the ceiling with one small opening. Pushing harder does not help: somebody has to find the hole.", best)


def slalom(best=None) -> Flight:
    """Two walls with gaps on opposite sides."""
    return Flight([[28, 0, 8, 72, 50], [64, 28, 8, 72, 50], [46, 44, 6, 12, 26]], (4, 40, 8), (96, 60, 8), "Slalom",
                  "Two walls, gaps on opposite sides: the path has to bend twice.", best)
