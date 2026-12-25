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


def recordings(seed=0, frames=70):
    """One recorded training per optimizer and problem that the page shows, thinned to `frames` frames."""
    from zto.lab.api import load, solve

    problems, runs = {}, {}
    for n in NODES:
        problems.setdefault(n["stage"], load(n["stage"]).describe())
        for k in (n["key"], n["versus"]):
            m = next(x for x in NODES if x["key"] == k)
            if f"{k}@{n['stage']}" in runs:
                continue
            run = solve(load(n["stage"]), m["lab"], seed=seed, **m.get("settings", {}))
            shown = [f for f in run["frames"] if "h" in f]
            pick = sorted({round(i * (len(shown) - 1) / (frames - 1)) for i in range(frames)})
            runs[f"{k}@{n['stage']}"] = {"score": run["score"], "solvedAt": run["solvedAt"], "frames": [
                {"e": f["e"], "c": f["c"], "ok": f.get("ok"), "x": [float(f"{v:.3g}") for v in f["x"]]} for f in (shown[i] for i in pick)]}
    for p in problems.values():
        p.pop("spec", None)
    return {"seed": seed, "problems": problems, "runs": runs}
