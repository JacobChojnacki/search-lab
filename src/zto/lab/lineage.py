"""The family tree of optimizers: what each one changed, and why. Plain words first, the rule in code second.

Every node names the problem its parent had. The page adds what our own runs say about the pair, good or bad.
"""
from __future__ import annotations

from zto.lab import own_examples as code

# lab: the built-in method; settings: how to run it if not with its defaults; parents: the nodes it grew from;
# stage and versus: the problem and the optimizer it is shown training against, side by side
NODES = [
    {
        "key": "gd", "stage": "spiral", "versus": "sgd", "title": "Gradient descent", "year": 1847, "who": "Cauchy", "family": "one rate for all",
        "lab": "sgd", "settings": {"batch": 160}, "parents": [], "code": code.GD,
        "short": "Step downhill along the slope.",
        "fixed": "The start of it all. The slope of the loss tells every weight which way is down; take a small step that way and repeat.",
        "picture": "A hiker who surveys the whole mountain before every single step: careful, but slow.",
        "remembers": "Nothing.",
        "careful": "Every step needs every example. With millions of them, one step takes ages.",
    },
    {
        "key": "sgd", "stage": "spiral", "versus": "gd", "title": "SGD", "year": 1951, "who": "Robbins and Monro", "family": "one rate for all",
        "lab": "sgd", "parents": ["gd"], "code": code.SGD,
        "short": "Guess the slope from a few examples.",
        "fixed": "Gradient descent needs every example for one step. SGD looks at a small random batch: each step is rougher, but you get many more steps for the same work. Stochastic means the slope comes from a random batch. The steps themselves are not random.",
        "picture": "The same hiker in fog, judging the slope by the few stones at her feet: wrong in detail, right on average, and ten times more steps per hour.",
        "remembers": "Nothing.",
        "careful": "One step size for every weight, and it shakes with every batch.",
    },
    {
        "key": "momentum", "stage": "squeezed", "versus": "sgd", "title": "Momentum", "year": 1964, "who": "Polyak", "family": "one rate for all",
        "lab": "momentum", "parents": ["sgd"], "code": code.MOMENTUM,
        "short": "Keep part of the last step.",
        "fixed": "SGD zigzags across narrow valleys and wobbles with every batch. Keeping part of the last step averages the wobble out and builds up speed along the valley floor. It also rolls through small dips.",
        "picture": "A heavy ball instead of a hiker: the wobbles cancel out, the common direction gathers speed.",
        "remembers": "One number per weight: its speed.",
        "careful": "A ball with speed can overshoot. One more number to choose: how much of the last step to keep.",
    },
    {
        "key": "nesterov", "stage": "spiral", "versus": "momentum", "title": "Nesterov momentum", "year": 1983, "who": "Nesterov", "family": "one rate for all",
        "lab": "nesterov", "parents": ["momentum"], "code": code.NESTEROV,
        "short": "Look where the speed is taking you.",
        "fixed": "Momentum notices a bend only after flying past it. Nesterov steps as if it were already where its speed is carrying it, so it brakes before the bend.",
        "picture": "The heavy ball looks ahead and leans into the curve early.",
        "remembers": "One number per weight: its speed.",
        "careful": "A small change: in many runs it hardly differs from plain momentum.",
    },
    {
        "key": "adagrad", "stage": "squeezed", "versus": "sgd", "title": "Adagrad", "year": 2011, "who": "Duchi, Hazan and Singer", "family": "a rate per weight",
        "lab": "adagrad", "parents": ["sgd"], "code": code.ADAGRAD,
        "short": "Give every weight its own step size.",
        "fixed": "One step size is too big for some weights and too small for others, for example when one input is in metres and another in kilometres. Adagrad divides each weight's step by the size of all its past slopes, so quiet weights take long steps and busy ones short.",
        "picture": "Every weight walks in its own shoes: those that moved a lot have worn them out and take small steps. The shoes never get replaced.",
        "remembers": "One number per weight: the sum of its squared slopes.",
        "careful": "The sum only grows, so every step size only shrinks. Long trainings can come to a halt.",
    },
    {
        "key": "rmsprop", "stage": "deep", "versus": "adagrad", "title": "RMSprop", "year": 2012, "who": "Hinton", "family": "a rate per weight",
        "lab": "rmsprop", "parents": ["adagrad"], "code": code.RMSPROP,
        "short": "The same, but forget old slopes.",
        "fixed": "Adagrad adds up every slope it has ever seen, so its steps die out. RMSprop keeps a fading average instead, so a weight that has gone quiet gets its stride back.",
        "picture": "The same shoes, but they are judged by the last few steps only.",
        "remembers": "One number per weight: a fading average of its squared slopes.",
        "careful": "No memory of direction: it still wobbles like SGD.",
    },
    {
        "key": "adam", "stage": "squeezed", "versus": "momentum", "title": "Adam", "year": 2015, "who": "Kingma and Ba", "family": "a rate per weight",
        "lab": "adam", "parents": ["momentum", "rmsprop"], "code": code.ADAM,
        "short": "Momentum and RMSprop together.",
        "fixed": "It joins the two big ideas: momentum remembers the direction, RMSprop sets a step size per weight. It also corrects the first steps, when both averages still start from zero and would be too small.",
        "picture": "The heavy ball, with its own gears for every weight.",
        "remembers": "Two numbers per weight: an average slope and an average squared slope.",
        "careful": "Weight decay, the usual way to keep weights small, gets divided by the step size too, so it hits different weights differently. AdamW fixes that.",
    },
    {
        "key": "nadam", "stage": "spiral", "versus": "adam", "title": "NAdam", "year": 2016, "who": "Dozat", "family": "a rate per weight",
        "lab": "nadam", "parents": ["adam", "nesterov"], "code": code.NADAM,
        "short": "Adam with Nesterov's look ahead.",
        "fixed": "Adam's momentum also overshoots bends. NAdam adds Nesterov's look ahead to it.",
        "picture": "Adam that already leans into the next step.",
        "remembers": "Two numbers per weight, as Adam.",
        "careful": "As with Nesterov, the gain is usually small. Here it is the version without Dozat's momentum schedule.",
    },
    {
        "key": "adamw", "stage": "spiral", "versus": "adam", "title": "AdamW", "year": 2019, "who": "Loshchilov and Hutter", "family": "a rate per weight",
        "lab": "adamw", "parents": ["adam"], "code": code.ADAMW,
        "short": "Adam, and every weight shrinks a little.",
        "fixed": "In Adam, weight decay goes through the gradient and is divided by each weight's step size, so weights with large slopes are hardly kept in check. AdamW shrinks every weight directly, by the same share. It is the default for most large models today.",
        "picture": "Adam on a rubber band: every weight is pulled gently back towards zero, equally hard, whatever its slope.",
        "remembers": "Two numbers per weight, as Adam.",
        "careful": "Its benefit is mostly better results on new data. This lab measures the loss on the training points only, so here it looks much like Adam.",
    },
    {
        "key": "muon", "stage": "deep", "versus": "adamw", "title": "Muon", "year": 2024, "who": "Jordan and others", "family": "whole matrices",
        "lab": "muon", "parents": ["nesterov"], "code": code.MUON,
        "short": "Treat a layer as one matrix, not a pile of numbers.",
        "fixed": "Every optimizer above looks at each weight on its own. In a layer, a few strong directions then dominate each step and the rest are barely learned. Muon takes the layer's momentum as one matrix and gives every direction in it the same length.",
        "picture": "Not a ball on the mountain but a sheet pulled tight: it is pushed equally hard in every direction the gradient points to, so quiet directions move as well.",
        "remembers": "One number per weight: its speed.",
        "careful": "Only for the weight matrices of hidden layers: biases and the output layer still use AdamW. Each step costs a few extra matrix products. The code here is a simplified version.",
    },
    {
        "key": "noise_muon", "stage": "noisy", "versus": "muon", "title": "Noise-gated Muon", "year": 2026, "who": "this lab, an experiment", "family": "whole matrices",
        "lab": "noise_muon", "parents": ["muon"], "code": None,
        "short": "Our experiment: Muon that ignores the noise.",
        "fixed": "Muon turns every direction up to full length, the noise of the batch included. This version measures the noise from the two halves of each batch and shrinks the directions buried in it to a plain SGD step.",
        "picture": "Muon with a noise gate: a full push only for directions louder than the hiss.",
        "remembers": "One number per weight, and how loud the noise is in each layer.",
        "careful": "Not a published method. In our tests it did not beat Muon: on points that can be separated, the noise fades together with the slope.",
    },
]
FAMILIES = ["one rate for all", "a rate per weight", "whole matrices"]


def _plane(deltas, turns=300):
    """The two directions in which a set of weight changes is largest (uncentred PCA, by power iteration)."""
    import math
    import random

    dim, rng, found = len(deltas[0]), random.Random(0), []
    for _ in range(2):
        v = [rng.gauss(0, 1) for _ in range(dim)]
        for _ in range(turns):
            for d in found:  # stay at right angles to the first direction
                dot = sum(a * b for a, b in zip(v, d))
                v = [a - dot * b for a, b in zip(v, d)]
            scores = [sum(a * b for a, b in zip(row, v)) for row in deltas]
            v = [sum(s * row[j] for s, row in zip(scores, deltas)) for j in range(dim)]
            size = math.sqrt(sum(a * a for a in v)) or 1.0
            v = [a / size for a in v]
        found.append(v)
    total = sum(a * a for row in deltas for a in row) or 1.0
    held = sum(sum(a * b for a, b in zip(row, d)) ** 2 for row in deltas for d in found)
    return found, held / total


def hill(problem, runs, cells=37):
    """The real loss of the network on the flat slice through the first weights that holds most of both trainings.

    Returns the height map (0 lowest, 999 highest, of log10(loss + 0.001)), each frame's place on the slice and the height of
    its true loss, and the share of the movement the slice holds. The true loss can sit above or below the sheet, because
    the weights also move in directions the slice leaves out."""
    import math

    start = runs[0]["frames"][0]["x"]
    deltas = [[a - b for a, b in zip(f["x"], start)] for r in runs for f in r["frames"]]
    (d1, d2), share = _plane(deltas)
    places = [[(sum(a * b for a, b in zip(f["x"], d1)) - sum(a * b for a, b in zip(start, d1)),
                sum(a * b for a, b in zip(f["x"], d2)) - sum(a * b for a, b in zip(start, d2))) for f in r["frames"]] for r in runs]
    xs, ys = [p[0] for r in places for p in r], [p[1] for r in places for p in r]
    edge = lambda v: (min(v) - 0.2 * (max(v) - min(v) or 1), max(v) + 0.2 * (max(v) - min(v) or 1))
    (x0, x1), (y0, y1) = edge(xs), edge(ys)
    log = lambda v: math.log10(min(v, 1e6) + 1e-3)
    raw = [[log(problem.cost([w + (x0 + (x1 - x0) * i / (cells - 1)) * a + (y0 + (y1 - y0) * j / (cells - 1)) * b
                                for w, a, b in zip(start, d1, d2)])) for i in range(cells)] for j in range(cells)]
    path = [log(f["c"]) for r in runs for f in r["frames"]]
    low, high = min(min(map(min, raw)), min(path)), max(path) + 0.3
    norm = lambda v: round(999 * (min(v, high) - low) / (high - low))
    def sheet(px, py):  # the sheet's height under a point of the slice, for the check below
        u, v = (px - x0) / (x1 - x0) * (cells - 1), (py - y0) / (y1 - y0) * (cells - 1)
        i, j = min(cells - 2, int(u)), min(cells - 2, int(v))
        s, t = u - i, v - j
        return (raw[j][i] * (1 - s) + raw[j][i + 1] * s) * (1 - t) + (raw[j + 1][i] * (1 - s) + raw[j + 1][i + 1] * s) * t
    gap = [abs(norm(log(f["c"])) - norm(sheet(*p))) for r, pl in zip(runs, places) for f, p in zip(r["frames"], pl)]
    return {"cells": cells, "grid": [norm(v) for row in raw for v in row], "share": round(share, 3), "gap": round(sum(gap) / len(gap)), "weights": len(start),
            "paths": [[[round((p[0] - x0) / (x1 - x0), 4), round((p[1] - y0) / (y1 - y0), 4), norm(log(f["c"]))]
                       for f, p in zip(r["frames"], pl)] for r, pl in zip(runs, places)]}


def _record(job):
    from zto.lab.api import load, solve

    key, stage, seed, frames = job
    m = next(x for x in NODES if x["key"] == key)
    run = solve(load(stage), m["lab"], seed=seed, **m.get("settings", {}))
    shown = [f for f in run["frames"] if "h" in f]
    pick = sorted({round(i * (len(shown) - 1) / (frames - 1)) for i in range(frames)})
    return f"{key}@{stage}", {"score": run["score"], "solvedAt": run["solvedAt"], "frames": [shown[i] for i in pick]}


def _land(job):
    from zto.lab.api import load

    node, runs = job
    return node, hill(load(next(n for n in NODES if n["key"] == node)["stage"]), runs)


def recordings(seed=0, frames=70, workers=2):
    """Everything the Optimizers tab plays: one training per optimizer and problem, and one hill per pair."""
    from multiprocessing import Pool

    jobs = sorted({(k, n["stage"], seed, frames) for n in NODES for k in (n["key"], n["versus"])})
    with Pool(workers) as pool:
        runs = dict(pool.map(_record, jobs))
        lands = dict(pool.map(_land, [(n["key"], [runs[f"{n['versus']}@{n['stage']}"], runs[f"{n['key']}@{n['stage']}"]]) for n in NODES]))
    slim = {k: {"score": r["score"], "solvedAt": r["solvedAt"], "frames": [{"e": f["e"], "c": f["c"], "ok": f.get("ok")} for f in r["frames"]]}
            for k, r in runs.items()}
    return {"seed": seed, "runs": slim, "hills": lands}
