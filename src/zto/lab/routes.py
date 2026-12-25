"""Problems whose solution is an order of places: the travelling salesman and resource collection."""
from __future__ import annotations

import math
import random

from zto.lab.core import Problem


class Order(Problem):
    """Shared moves on permutations."""

    size = 0

    def random(self, rng):
        return rng.sample(range(self.size), self.size)

    def neighbour(self, x, rng, size=0.3):
        i, j = sorted(rng.sample(range(len(x)), 2))
        kind = rng.random()
        if kind < 0.5:  # 2-opt: cut two roads, reverse what lies between
            return x[:i] + x[i : j + 1][::-1] + x[j + 1 :]
        if kind < 0.8:  # or-opt: lift a short stretch and drop it elsewhere
            stretch = x[i : i + rng.randint(1, 3)]
            rest = x[:i] + x[i + len(stretch) :]
            at = rng.randint(0, len(rest))
            return rest[:at] + stretch + rest[at:]
        y = x[:]
        y[i], y[j] = y[j], y[i]
        return y

    def crossover(self, a, b, rng):
        """Order crossover: keep a slice of one parent, fill the rest in the order of the other."""
        i, j = sorted(rng.sample(range(len(a)), 2))
        kept = a[i : j + 1]
        inside = set(kept)
        rest = [c for c in b if c not in inside]
        return rest[:i] + kept + rest[i:]

    # ---- step-by-step construction, used by ants and by the policy gradient ----
    nodes = 0
    origin = 0

    def options(self, here, left, used):
        """Places that can come next. `left` is a set, `used` the length travelled so far."""
        raise NotImplementedError

    def prior(self, i, j) -> float:
        """How tempting the step i -> j looks before any learning."""
        raise NotImplementedError


class Tour(Order):
    """Travelling salesman: visit every city once and return. Takes points, or any distance matrix (even asymmetric)."""

    kind = "tsp"
    cost_label = "tour length"
    budget = 20000
    best_method = "ils"

    def __init__(self, points=None, matrix=None, names=None, title="Your cities", hint=""):
        if matrix is None and not points:
            raise ValueError("a tour needs points or a distance matrix")
        self.has_points = matrix is None
        if self.has_points:
            self.points = [[float(a), float(b)] for a, b, *_ in points]
            self.d = [[math.dist(p, q) for q in self.points] for p in self.points]
        else:
            self.d = [[float(v) for v in row] for row in matrix]
            n = len(self.d)
            if any(len(row) != n for row in self.d):
                raise ValueError("the distance matrix must be square")
            self.points = [[math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)] for k in range(n)]
        self.size = self.nodes = len(self.d)
        if self.size < 4:
            raise ValueError("a tour needs at least 4 cities")
        self.names, self.title, self.hint = names, title, hint
        self.symmetric = all(abs(self.d[i][j] - self.d[j][i]) < 1e-9 for i in range(self.size) for j in range(i))
        self._reference = None

    def cost(self, x):
        d, total, here = self.d, 0.0, x[-1]
        for city in x:
            total += d[here][city]
            here = city
        return total

    def options(self, here, left, used):
        return list(left)

    def prior(self, i, j):
        return 1.0 / (self.d[i][j] + 1e-9)

    def reference(self):
        if self._reference is None:
            self._reference_tour = held_karp(self.d) if self.size <= 11 else strong_tour(self)
            self._reference = self.cost(self._reference_tour)
        return self._reference

    def target(self):
        return self.reference() * 1.01 + 1e-9

    def score(self, cost):
        gap = 100 * (cost / self.reference() - 1)
        length = f"{cost:.0f}" if cost >= 100 else f"{cost:.3g}"
        return f"{length} (+{gap:.1f}%)" if gap >= 0.05 else f"{length} (best known)"

    def edges(self, x):
        pairs = zip(x, x[1:] + x[:1])
        return {(min(p), max(p)) for p in pairs} if self.symmetric else set(pairs)

    def locate(self, x, cost):
        self.reference()
        if not hasattr(self, "_reference_edges"):
            self._reference_edges = self.edges(self._reference_tour)
        return 1 - len(self.edges(x) & self._reference_edges) / self.size, cost

    def spec(self):
        base = {"kind": self.kind, "title": self.title, "hint": self.hint}
        if self.names:
            base["names"] = self.names
        return {**base, "points": self.points} if self.has_points else {**base, "matrix": self.d}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "points": self.points, "names": self.names,
                "hasPoints": self.has_points, "reference": self.reference(), "spec": self.spec()}


class Harvest(Order):
    """Collect as much value as the battery allows and get home (the orienteering problem).

    A solution is an order of preference over the sites. Walking it, every site that still leaves enough range to
    return is visited, the others are skipped, so any order is feasible.
    """

    kind = "harvest"
    cost_label = "value left behind"
    budget = 20000
    best_method = "annealing"

    def __init__(self, points, values, range_limit=None, depot=None, title="Your sites", hint="", best=None):
        self.points = [[float(a), float(b)] for a, b, *_ in points]
        self.values = [float(v) for v in values]
        if len(self.points) != len(self.values) or len(self.points) < 3:
            raise ValueError("give at least 3 sites, each with a value")
        self.size = len(self.points)
        xs, ys = zip(*self.points)
        self.depot = [float(v) for v in depot] if depot else [sum(xs) / self.size, sum(ys) / self.size]
        self.nodes, self.origin = self.size + 1, self.size
        every = [*self.points, self.depot]
        self.d = [[math.dist(p, q) for q in every] for p in every]
        spread = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        self.range_limit = float(range_limit or 1.9 * spread)
        self.total = sum(self.values)
        self.title, self.hint = title, hint
        self._best_order = best  # from a long offline search, if somebody ran one
        self._reference = None

    def walk(self, x):
        d, home, here, used, seen = self.d, self.origin, self.origin, 0.0, []
        for site in x:
            step = used + d[here][site]
            if step + d[site][home] <= self.range_limit:
                used, here = step, site
                seen.append(site)
        return seen, used + d[here][home]

    def cost(self, x):
        seen, length = self.walk(x)
        # the last term only breaks ties: of two equal harvests, prefer the shorter trip
        return self.total - sum(self.values[s] for s in seen) + 1e-3 * length / self.range_limit

    def neighbour(self, x, rng, size=0.3):
        """Change the trip itself, not the order of sites that are skipped anyway."""
        seen = self.walk(x)[0]
        inside = set(seen)
        rest = [s for s in range(self.size) if s not in inside]
        kind = rng.random()
        if rest and (kind < 0.45 or len(seen) < 2):  # visit one more; whatever no longer fits drops out
            site, stops = rest.pop(rng.randrange(len(rest))), [self.origin, *seen, self.origin]
            detour = [self.d[a][site] + self.d[site][b] - self.d[a][b] for a, b in zip(stops, stops[1:])]
            seen.insert(detour.index(min(detour)), site)
        elif rest and kind < 0.7:  # trade a site for another
            k, r = rng.randrange(len(seen)), rng.randrange(len(rest))
            seen[k], rest[r] = rest[r], seen[k]
        elif len(seen) > 1:  # straighten the trip
            i, j = sorted(rng.sample(range(len(seen)), 2))
            seen[i : j + 1] = seen[i : j + 1][::-1]
        rng.shuffle(rest)
        return seen + rest

    def options(self, here, left, used):
        d, home, limit = self.d, self.origin, self.range_limit
        return [s for s in left if used + d[here][s] + d[s][home] <= limit]

    def prior(self, i, j):
        return 0.0 if j == self.origin else self.values[j] / (self.d[i][j] + 1e-9)

    def reference(self):
        if self._reference is None:
            self._best_order = self._best_order or min((_anneal(self, 8000, seed) for seed in range(6)), key=self.cost)
            self._reference = self.cost(self._best_order)
        return self._reference

    def target(self):
        return self.reference() + 0.01 * self.total

    def score(self, cost):
        return f"{self.total - cost:.0f} of {self.total:.0f}"

    def locate(self, x, cost):
        self.reference()
        mine, best = set(self.walk(x)[0]), set(self.walk(self._best_order)[0])
        return 1 - len(mine & best) / max(1, len(mine | best)), cost

    def view(self, x):
        seen, length = self.walk(x)
        return {"t": seen, "v": round(sum(self.values[s] for s in seen)), "l": round(length / self.range_limit, 3)}

    def spec(self):
        return {"kind": self.kind, "title": self.title, "hint": self.hint, "points": self.points, "values": self.values,
                "depot": self.depot, "range_limit": self.range_limit}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "points": self.points, "values": self.values,
                "depot": self.depot, "total": self.total, "reference": self.reference(), "spec": self.spec()}


# ---- reference solutions: computed outside any budget, only to know how good the methods are ----


def held_karp(d):
    """The exact shortest tour by dynamic programming, O(n^2 2^n)."""
    n = len(d)
    best = {(1 << k, k): (d[0][k], 0) for k in range(1, n)}
    for mask in range(2, 1 << n, 2):
        for last in range(1, n):
            if not mask >> last & 1 or mask == 1 << last:
                continue
            rest = mask ^ (1 << last)
            best[mask, last] = min((best[rest, k][0] + d[k][last], k) for k in range(1, n) if rest >> k & 1)
    mask = (1 << n) - 2
    last = min(range(1, n), key=lambda k: best[mask, k][0] + d[k][0])
    tour = []
    while mask:
        tour.append(last)
        mask, last = mask ^ (1 << last), best[mask, last][1]
    return [0, *reversed(tour)]


def descend(d, tour, symmetric):
    """2-opt and or-opt with constant-time gain checks, until no move helps."""
    n, better = len(tour), True
    while better:
        better = False
        if symmetric:
            for i in range(n - 1):
                for j in range(i + 2, n if i else n - 1):
                    a, b, c, e = tour[i], tour[i + 1], tour[j], tour[(j + 1) % n]
                    if d[a][c] + d[b][e] < d[a][b] + d[c][e] - 1e-9:
                        tour[i + 1 : j + 1] = tour[i + 1 : j + 1][::-1]
                        better = True
        for length in (1, 2, 3):
            for i in range(n):
                ring = tour[i:] + tour[:i]
                stretch, rest = ring[:length], ring[length:]
                head, tail, before, after = stretch[0], stretch[-1], rest[-1], rest[0]
                gain = d[before][head] + d[tail][after] - d[before][after]
                for k in range(len(rest) - 1):
                    a, b = rest[k], rest[k + 1]
                    if d[a][head] + d[tail][b] - d[a][b] < gain - 1e-9:
                        tour[:] = rest[: k + 1] + stretch + rest[k + 1 :]
                        better = True
                        break
    return tour


def double_bridge(tour, rng):
    """The classic kick: cut the tour into four and swap the middle two. 2-opt cannot undo it in one move."""
    a, b, c = sorted(rng.sample(range(1, len(tour)), 3))
    return tour[:a] + tour[b:c] + tour[a:b] + tour[c:]


def strong_tour(tour, kicks=60):
    rng = random.Random(7)
    length = tour.cost
    best = min((descend(tour.d, tour.random(rng), tour.symmetric) for _ in range(4)), key=length)
    for _ in range(kicks):
        trial = descend(tour.d, double_bridge(best, rng), tour.symmetric)
        if length(trial) < length(best):
            best = trial
    return best


def _anneal(problem, steps, seed):
    rng = random.Random(seed)
    x = problem.random(rng)
    cost = problem.cost(x)
    best, best_cost, hot = x, cost, 0.1 * problem.total
    for k in range(steps):
        y = problem.neighbour(x, rng)
        c = problem.cost(y)
        if c < cost or rng.random() < math.exp((cost - c) / (hot * 0.002 ** (k / steps))):
            x, cost = y, c
            if c < best_cost:
                best, best_cost = y, c
    return best
