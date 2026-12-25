"""Continuous problems: find the lowest point of a surface."""
from __future__ import annotations

import ast
import math
import random

from zto.lab.core import Problem, _short

TAU = 2 * math.pi


def _bowl(x):  # curvature grows from 1 to 30 across the axes: a long, narrow valley
    n = len(x)
    return sum(30 ** (i / max(1, n - 1)) * v * v for i, v in enumerate(x))


def _banana(x):
    return sum(100 * (b - a * a) ** 2 + (1 - a) ** 2 for a, b in zip(x, x[1:]))


def _himmelblau(x):
    a, b = x[0], x[1]
    return (a * a + b - 11) ** 2 + (a + b * b - 7) ** 2


def _rastrigin(x):
    return 10 * len(x) + sum(v * v - 10 * math.cos(TAU * v) for v in x)


def _ackley(x):
    n = len(x)
    near = math.exp(-0.2 * math.sqrt(sum(v * v for v in x) / n))
    waves = math.exp(sum(math.cos(TAU * v) for v in x) / n)
    return 20 + math.e - 20 * near - waves


def _schwefel(x):
    return 418.9828872724338 * len(x) - sum(v * math.sin(math.sqrt(abs(v))) for v in x)


def _terraces(x):  # flat steps: the slope is zero almost everywhere
    return sum(math.floor(abs(v) + 0.5) ** 2 for v in x)


# name: (title, function, low, high, start, optimum, what it teaches)
LANDSCAPES = {
    "bowl": ("Narrow bowl", _bowl, -5, 5, (-4.2, 2.6), 0.0, "One valley, very different slopes along its two axes."),
    "banana": ("Banana valley", _banana, -2, 2, (-1.4, 1.6), 0.0, "Rosenbrock: easy to reach the valley, slow to follow it."),
    "himmelblau": ("Four valleys", _himmelblau, -5, 5, (-0.4, -1.0), 0.0, "Himmelblau: four equally good answers."),
    "rastrigin": ("Egg box", _rastrigin, -5.12, 5.12, (3.3, 2.4), 0.0, "Rastrigin: about a hundred false valleys around one true one."),
    "ackley": ("Crater field", _ackley, -5, 5, (3.6, -3.2), 0.0, "Ackley: a rippled plain with one deep hole in the middle."),
    "schwefel": ("Far corner", _schwefel, -500, 500, (-120, -300), 0.0, "Schwefel: the best valley is far from the second best."),
    "terraces": ("Terraces", _terraces, -5, 5, (3.7, -3.3), 0.0, "Flat steps: a gradient of exactly zero almost everywhere."),
}


class Landscape(Problem):
    kind = "landscape"
    cost_label = "height"
    budget = 3000
    best_method = "cma_es"
    continuous = True
    gradient_effort = 4
    """Price of one gradient, in evaluations. In two dimensions this is literal (central differences: 2 x 2). In n
    dimensions reverse-mode differentiation gives the whole gradient for a small constant number of evaluations, so the
    price stays the same: the reason gradients win when there are millions of parameters."""

    def __init__(self, name="rastrigin", expr=None, bounds=None, start=None, dim=2):
        self.name, self.expr, self.dim = name, expr, dim
        if expr:
            low, high = bounds or (-5, 5)
            self.title, self.f, self.hint = expr if len(expr) < 70 else "Your own surface", compile_expression(expr), "Your own function."
            start, self.optimum = start or (low + 0.8 * (high - low), low + 0.75 * (high - low)), None
        else:
            self.title, self.f, low, high, default, self.optimum, self.hint = LANDSCAPES[name]
            start = start or default
            low, high = bounds or (low, high)
        if name == "himmelblau" and dim != 2 and not expr:
            raise ValueError("himmelblau is defined in two dimensions only")
        if not low < high:
            raise ValueError("the lower bound must be below the upper bound")
        self.low, self.high, self.span = float(low), float(high), float(high) - float(low)
        self.start = [self._clip(start[i % len(start)]) for i in range(dim)]
        probe = random.Random(1)
        heights = sorted(self.cost(self.random(probe)) for _ in range(400))
        if self.optimum is None or bounds:
            self.optimum, self.best_point = self._scan()
        self.typical = heights[len(heights) // 2] - self.optimum or 1.0
        slopes = sorted(math.hypot(*self.gradient(self.random(probe))) for _ in range(60))
        self.typical_slope = slopes[30] or slopes[-1] or 1.0

    # ---- scoring ----
    def cost(self, x):
        try:
            value = self.f(x)
        except (ValueError, ZeroDivisionError, OverflowError):
            return 1e12  # outside the function's domain
        return value if isinstance(value, (int, float)) and math.isfinite(value) else 1e12

    def gradient(self, x):
        h, grad = 1e-6 * self.span, []
        for i in range(self.dim):
            up, down = list(x), list(x)
            up[i] += h
            down[i] -= h
            grad.append((self.cost(up) - self.cost(down)) / (2 * h))
        return grad

    # ---- moves ----
    def _clip(self, v):
        return min(self.high, max(self.low, float(v)))

    def clip(self, x):
        return [self._clip(v) for v in x]

    def random(self, rng):
        return [rng.uniform(self.low, self.high) for _ in range(self.dim)]

    def neighbour(self, x, rng, size=0.3):
        return self.clip(v + rng.gauss(0, 0.2 * size * self.span) for v in x)

    def crossover(self, a, b, rng):
        return self.clip(p + rng.uniform(-0.25, 1.25) * (q - p) for p, q in zip(a, b))

    # ---- reference ----
    def _scan(self):
        """Grid search, then zoom in: only for functions whose optimum nobody told us."""
        if self.dim != 2:
            raise ValueError("a custom function is searched in two dimensions")
        best, centre, half = (math.inf, None), (self.low + self.span / 2,) * 2, self.span / 2
        for steps in (120, 20, 20, 20, 20, 20, 20):
            for i in range(steps + 1):
                for j in range(steps + 1):
                    p = self.clip((centre[0] - half + 2 * half * i / steps, centre[1] - half + 2 * half * j / steps))
                    best = min(best, (self.cost(p), p))
            centre, half = best[1], half * (0.02 if steps == 120 else 0.15)
        return best

    def reference(self):
        return self.optimum

    def target(self):
        return self.optimum + 1e-3 * abs(self.typical)

    def score(self, cost):
        return f"{cost:.3g}" if abs(cost) >= 1e-4 else "0.0000"

    def optima(self):
        known = {
            "banana": [[1.0, 1.0]],
            "himmelblau": [[3.0, 2.0], [-2.805118, 3.131312], [-3.779310, -3.283186], [3.584428, -1.848126]],
            "schwefel": [[420.9687, 420.9687]],
        }
        if hasattr(self, "best_point"):
            return [self.best_point]
        return known.get(self.name, [[0.0, 0.0]])

    def locate(self, x, cost):
        if self.dim != 2:
            return None
        return min(math.dist(x, o) for o in self.optima()) / self.span, cost

    def view(self, x):
        return [_short(v) for v in x[:2]]

    def spec(self):
        base = {"kind": self.kind, "bounds": [self.low, self.high], "start": self.start[:2]}
        return {**base, "expr": self.expr} if self.expr else {"kind": self.kind, "name": self.name, "start": self.start[:2]}

    def describe(self, cells=90):
        """Adds a height map on a log scale, 0 (lowest) to 999 (highest)."""
        rest = self.start[2:]
        at = [self.low + self.span * (k + 0.5) / cells for k in range(cells)]
        raw = [[self.cost([x, y, *rest]) for x in at] for y in at]
        floor, scale = min(map(min, raw)), abs(self.typical) * 0.05
        logs = [[math.log1p((v - floor) / scale) for v in row] for row in raw]
        top = max(v for row, real in zip(logs, raw) for v, r in zip(row, real) if r < 1e12) or 1.0
        grid = [min(999, round(999 * v / top)) for row in logs for v in row]
        return {**super().describe(), "title": self.title, "hint": self.hint, "bounds": [self.low, self.high],
                "start": self.start[:2], "optimum": self.optimum, "optima": self.optima(), "cells": cells, "grid": grid, "spec": self.spec()}


_NAMES = {"pi": math.pi, "e": math.e}
_CALLS = {name: getattr(math, name) for name in ("sin", "cos", "tan", "exp", "log", "sqrt", "tanh", "floor", "atan", "hypot")}
_CALLS |= {"abs": abs, "min": min, "max": max}
_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Load, ast.Call, ast.Add, ast.Sub, ast.Mult,
          ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd)


def compile_expression(text: str):
    """Turn 'sin(3*x) + y**2' into a function. Only arithmetic and the names above are accepted: nothing else can run."""
    if len(text) > 400:
        raise ValueError("the formula is too long")
    try:
        tree = ast.parse(text.replace("^", "**").strip(), mode="eval")
    except SyntaxError as error:
        raise ValueError(f"could not read the formula: {error.msg}") from None
    for node in ast.walk(tree):
        if not isinstance(node, _NODES):
            raise ValueError(f"{type(node).__name__} is not allowed in a formula")
        if isinstance(node, ast.Name) and node.id not in {"x", "y", *_NAMES, *_CALLS}:
            raise ValueError(f"unknown name '{node.id}': use x, y, pi, e and {', '.join(sorted(_CALLS))}")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in _CALLS):
            raise ValueError(f"unknown function '{ast.unparse(node.func)[:30]}': use {', '.join(sorted(_CALLS))}")
        if isinstance(node, ast.Constant) and not (isinstance(node.value, (int, float)) and not isinstance(node.value, bool)):
            raise ValueError("only numbers are allowed")
    # Constants become floats, so 9**9**9 overflows at once instead of building a giant integer.
    tree = ast.fix_missing_locations(_Floats().visit(tree))
    code = compile(tree, "<formula>", "eval")
    scope = {"__builtins__": {}, **_NAMES, **_CALLS}
    return lambda x: eval(code, scope, {"x": x[0], "y": x[1]})  # noqa: S307 - whitelisted above


class _Floats(ast.NodeTransformer):
    def visit_Constant(self, node):
        return ast.copy_location(ast.Constant(float(node.value)), node)
