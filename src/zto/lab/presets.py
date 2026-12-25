"""Ready-made problems."""
from __future__ import annotations

import math
import random

from zto.lab.flight import city, slalom, window
from zto.lab.landscape import LANDSCAPES, Landscape
from zto.lab.maze import Maze, carve, swamp, trap
from zto.lab.network import breast_cancer, island, lesion, moons, noisy_labels, other_scanner, spiral
from zto.lab.routes import Harvest, Tour

ITALY = {
    "Torino": (45.07, 7.69), "Milano": (45.46, 9.19), "Genova": (44.41, 8.93), "Verona": (45.44, 10.99),
    "Venezia": (45.44, 12.32), "Trieste": (45.65, 13.77), "Bologna": (44.49, 11.34), "Firenze": (43.77, 11.26),
    "Pisa": (43.72, 10.40), "Perugia": (43.11, 12.39), "Ancona": (43.62, 13.51), "Roma": (41.90, 12.50),
    "L'Aquila": (42.35, 13.40), "Pescara": (42.46, 14.21), "Napoli": (40.85, 14.27), "Bari": (41.12, 16.87),
    "Potenza": (40.64, 15.80), "Lecce": (40.35, 18.17), "Cosenza": (39.30, 16.25), "Reggio": (38.11, 15.65),
}


def italy() -> Tour:
    """Straight-line distances in kilometres on a flat projection around 42 degrees north."""
    points = [[(lon - 7) * 111.2 * math.cos(math.radians(42)), (46 - lat) * 111.2] for lat, lon in ITALY.values()]
    return Tour([[round(a, 1), round(b, 1)] for a, b in points], names=list(ITALY), title="Twenty Italian cities",
                hint="Straight-line kilometres, mainland only.")


def cities(n=40, seed=1, shape="scattered") -> Tour:
    rng = random.Random(seed)
    if shape == "clusters":
        hubs = [(rng.uniform(15, 85), rng.uniform(15, 85)) for _ in range(max(2, n // 7))]
        points = [[min(99, max(1, rng.gauss(c, 6))) for c in hubs[k % len(hubs)]] for k in range(n)]
        hint = "Cheap inside a cluster, expensive between them: the order of the clusters decides."
    elif shape == "ring":
        points = [[50 + 45 * math.cos(2 * math.pi * k / n), 50 + 45 * math.sin(2 * math.pi * k / n)] for k in range(n)]
        rng.shuffle(points)
        hint = "You can see the answer. The methods cannot."
    else:
        points, hint = [[rng.uniform(2, 98), rng.uniform(2, 98)] for _ in range(n)], "Uniformly scattered."
    return Tour([[round(a, 1), round(b, 1)] for a, b in points], title=f"{n} cities, {shape}", hint=hint)


def course_matrix() -> Tour:
    """The 10-city matrix of the course notebooks: random integers, different in each direction, optimum 46."""
    from zto.RandomNumberGenerator import RandomNumberGenerator

    generator = RandomNumberGenerator(10)
    d = [[generator.nextInt(1, 30) for _ in range(10)] for _ in range(10)]
    return Tour(matrix=[[0 if i == j else v for j, v in enumerate(row)] for i, row in enumerate(d)],
                title="Lab 5 matrix, 10 cities", hint="Only distances, no map, and A to B differs from B to A. Optimum 46.")


def sites(n=30, seed=3, reach=1.9, best=None) -> Harvest:
    """Rich sites far out, poor ones near the base."""
    rng = random.Random(seed)
    points, values = [], []
    for _ in range(n):
        a, b = rng.uniform(3, 97), rng.uniform(3, 97)
        points.append([round(a, 1), round(b, 1)])
        values.append(max(1, round(math.hypot(a - 50, b - 50) * rng.uniform(0.2, 1.1))))
    return Harvest(points, values, range_limit=round(reach * 133), depot=[50, 50], title=f"{n} resource sites",
                   hint="The richest sites are far out. The battery does not reach them all.", best=best)


# Best trips found by 24 long runs each (annealing with 120 000 steps, and ants); at least four runs agreed on each.
BEST = {
    "sites": [9, 6, 16, 10, 19, 17, 27, 4, 11, 23, 26, 20, 18, 8, 28, 15],
    "long": [14, 18, 20, 26, 23, 11, 4, 27, 17, 19, 22, 10, 16, 6, 9, 24, 3, 13, 2, 7, 5, 29, 8, 28, 15],
    # waypoints of the best flights out of 30 long runs, the best six of which lie within 0.3 % of each other
    "window": [29.33, 64.25, 12.46, 35.27, 64.66, 14.43, 54.13, 66.75, 15.2, 54.57, 64.54, 14.46, 65.87, 47.37, 11.99, 86.74, 33.78, 9.39],
    "downtown": [8.15, 58.76, 6.01, 29.58, 58.24, 6.01, 46.39, 56.75, 6.02, 63.68, 57.26, 6.01, 75.65, 55.56, 5.99, 89.06, 56.74, 6.0],
    "slalom": [20.88, 61.08, 8.01, 26.68, 87.96, 7.98, 61.97, 49.03, 8.01, 57.76, 28.3, 7.98, 70.86, 21.28, 8.01, 82.13, 35.37, 7.98],
    "dense": [9, 36, 2, 25, 15, 1, 19, 42, 26, 21, 5, 41, 18, 7, 28, 22],
}

PRESETS = {
    "landscape": {name: (item[0], lambda name=name: Landscape(name)) for name, item in LANDSCAPES.items()},
    "network": {
        "spiral": ("Spiral", spiral),
        "moons": ("Two moons", lambda: moons(hidden=(8,))),
        "island": ("Island", lambda: island(hidden=(6,))),
        "noisy": ("Overlapping moons", lambda: moons(
            noise=0.22, hidden=(8, 8), title="Overlapping moons",
            hint="The two kinds overlap, so the loss never reaches zero and the gradient never stops shaking.")),
        "squeezed": ("Inputs out of scale", lambda: moons(
            hidden=(8,), scale=(2, 0.04), title="Inputs out of scale",
            hint="Two moons again, but the network gets one coordinate fifty times smaller, like metres next to kilometres.")),
        "few": ("Few noisy points", lambda: moons(
            n=30, seed=7, noise=0.2, hidden=(16, 16), title="Few noisy points",
            hint="Thirty points and 337 weights: the network can learn every point by heart. The held-out points show whether it learned the shape.")),
        "lesion": ("Small lesion", lesion),
        "lesion_dice": ("Small lesion, Dice + cross-entropy", lambda: lesion(loss="dice + cross-entropy", title="Small lesion, Dice + cross-entropy")),
        "flipped": ("Noisy labels", noisy_labels),
        "scanner": ("Another scanner", other_scanner),
        "cancer": ("Breast cancer (real data)", breast_cancer),
        "deep": ("Deep and fading", lambda: moons(
            hidden=(6, 6, 6, 6), activation="sigmoid", title="Deep and fading",
            hint="Four sigmoid layers. On the way back each one multiplies the slope by a quarter at most, so the first layer hears a whisper.")),
    },
    "flight": {
        "window": ("The window", lambda: window(BEST["window"])),
        "downtown": ("Downtown", lambda: city(best=BEST["downtown"])),
        "slalom": ("Slalom", lambda: slalom(BEST["slalom"])),
    },
    "maze": {
        "trap": ("The trap", trap),
        "labyrinth": ("Labyrinth", lambda: carve(31, 21, 0.08, 0, 4, "Labyrinth", "Several routes, many dead ends.")),
        "swamp": ("The swamp", swamp),
        "muddy": ("Muddy labyrinth", lambda: carve(31, 21, 0.2, 0.25, 9, "Muddy labyrinth", "Loops and slow ground.")),
        "corridors": ("One way only", lambda: carve(25, 17, 0, 0, 2, "One way only", "Exactly one path exists.")),
    },
    "tsp": {
        "scattered": ("Scattered", cities),
        "italy": ("Italy", italy),
        "clusters": ("Clusters", lambda: cities(35, 5, "clusters")),
        "ring": ("Ring", lambda: cities(24, 2, "ring")),
        "course": ("Lab 5 matrix", course_matrix),
    },
    "harvest": {
        "sites": ("Rich and far", lambda: sites(best=BEST["sites"])),
        "long": ("Long battery", lambda: sites(30, 3, 3.0, BEST["long"])),
        "dense": ("Many small sites", lambda: sites(45, 8, 1.6, BEST["dense"])),
    },
}

# What the page opens with: one representative of each way of searching.
STARTERS = {
    "flight": ["gradient", "cma_es", "astar", "tree_polish"],
    "landscape": ["gradient", "momentum", "annealing", "cma_es"],
    "network": ["sgd", "momentum", "adamw", "muon"],
    "maze": ["gradient", "potential", "astar", "q_learning"],
    "tsp": ["elastic_net", "two_opt", "annealing", "ants"],
    "harvest": ["greedy_value", "policy_gradient", "annealing", "ants"],
}
