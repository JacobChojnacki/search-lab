"""Levels of the game: you search a surface in the fog, and a real method searches it next to you.

A level is a surface (an ordinary formula, so it can be opened in the lab afterwards) and the recorded run of a rival.
One turn is one look for you and one step for the rival.
"""
from __future__ import annotations

import math
import random

from zto.lab.api import solve
from zto.lab.core import _short
from zto.lab.landscape import Landscape

LOW, HIGH, CELLS = -5, 5, 90


def valleys(*wells) -> str:
    """A plain with round valleys, given as (x, y, depth, width)."""
    return "".join(f"-{depth:g}*exp(-((x{-x:+g})^2+(y{-y:+g})^2)/{width:g})" for x, y, depth, width in wells)


# title, story, formula, rival, its settings, where it starts, turns, does the player get a compass, what it teaches
LEVELS = [
    ("Catch the ball", "Somewhere under the fog lies a valley. Click to look, one spot per turn. The blue ball looks for it too.",
     "sqrt(1+(x-2.1)^2+(y+1.6)^2)", "gradient", {"rate": 5.2}, (-3.4, 3.2), 8, False,
     "The ball never looks around. It feels the slope under itself and rolls. That feeling is the gradient, and in a single "
     "valley it beats looking at random."),
    ("Now you feel it too", "This time every look comes with a compass: the arrow points downhill, just like the ball feels it.",
     "sqrt(1+(x+2.3)^2+0.4*(y+2.2)^2+0.5*(x+2.3)*(y+2.2))", "gradient", {"rate": 5.2}, (3.6, 2.4), 8, True,
     "With the slope you need far fewer looks. You can even be bolder than the ball: it takes careful steps, you may jump."),
    ("The trap", "Two valleys, one is deeper. Nobody tells you which one you are in.",
     valleys((-2.4, 2.2, 0.62, 5), (2.7, -2.5, 1, 4.5)), "gradient", {"rate": 2.2}, (-4.3, 3.9), 10, True,
     "The ball rolled into the first valley and stayed: every way out goes up. That is a local minimum. You could leave, "
     "because you were willing to look somewhere worse."),
    ("Stairs", "The ground is cut into flat steps. The compass has nothing to say.",
     "floor(1.6*sqrt((x-2.6)^2+(y-1.9)^2))", "gradient", {"rate": 2.2}, (-3.7, -3.1), 9, True,
     "On a flat step the slope is exactly zero, so the ball does not move at all. You compared heights instead. Many "
     "methods do just that, and need no slope."),
    ("One against the crowd", "Six valleys, and a new rival: a crowd that looks at twenty spots every turn and then moves closer together.",
     valleys((-3.2, -2.9, 0.7, 2.6), (0.2, 3.3, 0.78, 2.4), (3.5, 0.3, 0.66, 2.6), (-3.4, 1.6, 0.6, 2.2),
             (2.6, -3.3, 1, 2.2), (-0.3, -0.4, 0.55, 2.2)),
     "cma_es", {"spread": 0.6, "offspring": 20}, (0, 0), 12, True,
     "A crowd shares what it finds and pulls together where it is deep. This is CMA-ES. Even so, on this map it finds the "
     "deepest valley only in about three out of five attempts."),
]
RIVALS = {
    "gradient": ("The ball", "Gradient descent", {"rate": 3}),
    "momentum": ("The heavy ball", "Momentum", {"rate": 2.0}),
    "annealing": ("The restless one", "Simulated annealing", {}),
    "cma_es": ("The crowd", "CMA-ES", {"spread": 0.45, "offspring": 12}),
}
LESSONS = {
    "gradient": "The ball followed the slope from where it started. Whether that was enough depended on luck: on which side of a ridge it began.",
    "momentum": "The heavy ball gathers speed. It can roll through a shallow dip that stops the ordinary ball, and it can overshoot a deep one.",
    "annealing": "The restless one accepts bad steps while it is hot and settles down as it cools.",
    "cma_es": "The crowd looks at twelve spots a turn and pulls together where it is deep.",
}


SEEDS = (0, 1, 2, 3, 7)  # with 7 the crowd finds the deepest valley


def level(number: int) -> dict:
    title, story, formula, rival, settings, start, turns, compass, lesson = LEVELS[number]
    return _play(title, story, formula, rival, settings, start, turns, compass, lesson, seed=SEEDS[number])


def random_level(seed: int) -> dict:
    """A new map every time: two to six valleys, one clearly the deepest, and a random rival."""
    rng = random.Random(seed)
    spots: list[tuple] = []
    count = rng.randint(2, 6)
    while len(spots) < count:
        x, y = rng.uniform(-3.9, 3.9), rng.uniform(-3.9, 3.9)
        if all(math.dist((x, y), s) > 2.7 for s in spots) or rng.random() < 0.01:
            spots.append((round(x, 1), round(y, 1)))
    wells = [(x, y, 1 if k == 0 else round(rng.uniform(0.45, 0.82), 2), round(rng.uniform(4, 7), 1))
             for k, (x, y) in enumerate(spots)]
    rival = rng.choice(list(RIVALS))
    start = (round(rng.uniform(-4.5, 4.5), 1), round(rng.uniform(-4.5, 4.5), 1))
    return _play("Unknown land", f"{count} valleys, one of them the deepest. Nobody has played this map before.", valleys(*wells) + "+0.004*(x^2+y^2)",
                 rival, RIVALS[rival][2], start, 12, True, LESSONS[rival], seed)


def _play(title, story, formula, rival, settings, start, turns, compass, lesson, seed) -> dict:
    surface = Landscape(expr=formula, bounds=(LOW, HIGH), start=start)
    # Annealing gets a budget of a few looks per turn, so that it cools down within the game.
    crowd, pace = rival == "cma_es", 6 if rival == "annealing" else 1
    budget = 32 + turns * pace if rival == "annealing" else 5000
    run = solve(surface, rival, budget=budget, seed=seed, **settings)
    frames = [f for f in run["frames"] if "x" in f]
    if rival == "annealing":
        frames = [max((f for f in frames if f["e"] <= 32 + pace * t), key=lambda f: f["e"], default=frames[0]) for t in range(turns + 1)]
    path, last = [], frames[0]
    for t in range(turns + 1):
        last = frames[t] if t < len(frames) else last
        path.append({"x": last["x"], **({"p": last["p"]} if crowd else {})})

    at = [LOW + (HIGH - LOW) * (k + 0.5) / CELLS for k in range(CELLS)]
    raw = [[surface.cost([x, y]) for x in at] for y in at]
    top = max(map(max, raw))
    grid = [round(999 * (v - surface.optimum) / (top - surface.optimum)) for row in raw for v in row]
    return {"title": title, "story": story, "lesson": lesson, "turns": turns, "compass": compass, "rival": rival,
            "rivalName": RIVALS[rival][0], "method": RIVALS[rival][1], "path": path, "cells": CELLS, "bounds": [LOW, HIGH],
            "grid": grid, "optima": [[_short(v) for v in surface.best_point]], "depth": 40 + 5 * random.Random(seed).randint(0, 16),
            "spec": {"kind": "landscape", "expr": formula, "bounds": [LOW, HIGH], "start": list(start)}}


def height(play: dict, x: float, y: float) -> float:
    """0 at the bottom, 1 at the top, read from the map the page draws."""
    n, (low, high) = play["cells"], play["bounds"]
    i, j = (min(n - 1, max(0, int((v - low) / (high - low) * n))) for v in (x, y))
    return play["grid"][j * n + i] / 999
