"""The contract between problems and methods, and the recorder that makes a run watchable.

A *problem* knows how to score a candidate solution. A *method* decides which candidate to try next.
Neither knows about the other: they only meet inside a `Run`, which counts the effort spent, remembers the best
solution, and samples frames for the player. Because every method pays through the same meter, results are comparable.
"""
from __future__ import annotations

import math
import random

from dataclasses import dataclass, field
from typing import Any, Callable

FRAME_GROWTH = 0.025  # a new frame every 2.5 % more effort, so a run of any length gives a few hundred frames


class BudgetExhausted(Exception):
    """Raised by the meter. Methods may loop forever and let this end them."""


@dataclass(frozen=True)
class Param:
    """A knob of a method. The page builds its controls from these."""

    name: str
    label: str
    default: Any
    low: float = 0
    high: float = 1
    log: bool = False
    integer: bool = False
    choices: tuple = ()


@dataclass(frozen=True)
class Method:
    key: str
    title: str
    family: str
    kinds: tuple
    picture: str  # one sentence to remember the method by
    fn: Callable
    params: tuple = ()
    max_effort: int | None = None  # for methods whose single evaluation is expensive to compute


METHODS: dict[tuple, Method] = {}  # (problem kind, method key) -> method


def method(key, title, family, kinds, picture, params=(), max_effort=None):
    """Register a search function `fn(problem, run, **params) -> reason it stopped`."""

    def register(fn):
        for kind in kinds:
            METHODS[kind, key] = Method(key, title, family, tuple(kinds), picture, fn, tuple(params), max_effort)
        return fn

    return register


class Problem:
    """Base class. A subclass that fills in the first five methods can be solved by every generic method."""

    kind = ""
    unit = "evaluations"
    cost_label = "cost"
    budget = 5000
    best_method = ""
    spread = 1.0  # shrinks the first cloud of a sampler where a solution has many coupled coordinates
    draws_best = True  # False when a frame should not carry the best solution as well
    continuous = False  # True when solutions are vectors with a `start`, a `gradient` and a `clip`

    def random(self, rng):
        raise NotImplementedError

    def neighbour(self, x, rng, size=0.3):
        """A solution close to x. `size` in (0, 1] scales the step where that means something."""
        raise NotImplementedError

    def crossover(self, a, b, rng):
        raise NotImplementedError

    def cost(self, x) -> float:
        """Always minimised."""
        raise NotImplementedError

    def effort(self, x) -> int:
        """How much of the budget scoring x uses."""
        return 1

    # ---- what the player needs ----
    def view(self, x):
        """x as plain JSON, ready to draw."""
        return x

    def sketch(self, x):
        """A coarser `view`, for drawing a whole population."""
        return self.view(x)

    def locate(self, x, cost):
        """(distance from x to the best known solution, height of x): its place in the solution space."""
        return None

    def reference(self) -> float:
        """The optimum, or the best cost known."""
        raise NotImplementedError

    def target(self) -> float:
        """A cost at or below this counts as solved."""
        return self.reference()

    def score(self, cost) -> str:
        return f"{cost:.4g}"

    def describe(self) -> dict:
        return {"kind": self.kind, "unit": self.unit, "costLabel": self.cost_label}

    def spec(self) -> dict:
        """The smallest JSON from which `load` rebuilds this problem."""
        raise NotImplementedError


@dataclass
class Run:
    """One method working on one problem: effort meter, best-so-far and recorder."""

    problem: Problem
    budget: int
    seed: int = 0
    used: int = 0
    best: Any = None
    best_cost: float = math.inf
    solved_at: int | None = None
    frames: list = field(default_factory=list)

    def __post_init__(self):
        self.rng = random.Random(self.seed)
        self._target = self.problem.target()
        self._next_frame = 0.0
        self._shown_best = None

    @property
    def progress(self) -> float:
        """Share of the budget used, 0 to 1. Cooling schedules follow this."""
        return min(1.0, self.used / self.budget)

    def spend(self, effort: int = 1):
        if self.used + effort > self.budget:
            raise BudgetExhausted
        self.used += effort

    def offer(self, x, cost) -> bool:
        """Hand in a finished solution. Returns True when it is a new best."""
        if cost >= self.best_cost:
            return False
        self.best, self.best_cost = x, cost
        if self.solved_at is None and cost <= self._target:
            self.solved_at = self.used
        return True

    def evaluate(self, x) -> float:
        self.spend(self.problem.effort(x))
        cost = self.problem.cost(x)
        self.offer(x, cost)
        return cost

    @property
    def due(self) -> bool:
        """True when the next `frame` call will be kept. Guard expensive drawing data with it."""
        return self.used >= self._next_frame

    def frame(self, x, cost=None, note="", force=False, **extra):
        """Show the current state. Most calls are dropped, so call it as often as you like."""
        if not (force or self.due):
            return
        self._next_frame = self.used + max(1.0, self.used * FRAME_GROWTH)
        frame = {"e": self.used, "b": _short(self.best_cost), "c": _short(cost)}
        if note:
            frame["n"] = note
        if x is not None:
            frame["x"] = self.problem.view(x)
            place = self.problem.locate(x, cost)
            if place:
                frame["d"], frame["h"] = _short(place[0]), _short(place[1])
        if self.problem.draws_best and self.best is not None and self.best is not self._shown_best:
            frame["bx"] = self.problem.view(self.best)
            self._shown_best = self.best
        for key, value in extra.items():
            if value is not None:
                frame[key] = value
        self.frames.append(frame)


def _short(value):
    """Five significant digits: enough to draw, small enough to ship."""
    if value is None or math.isinf(value) or math.isnan(value):
        return None
    return float(f"{value:.5g}")
