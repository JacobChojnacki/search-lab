"""The family tree of optimizers: what each one changed, and why. Plain words first, the rule in code second.

Every node names the problem its parent had. The page adds what our own runs say about the pair, good or bad.
"""
from __future__ import annotations

import re

from zto.lab import own_examples as code

# lab: the built-in method; settings: how to run it if not with its defaults; parents: the nodes it grew from;
# stage and versus: the problem and the optimizer it is shown training against, side by side
NODES = [
    {
        "key": "gd", "stage": "spiral", "versus": "sgd", "title": "Gradient descent", "year": 1847, "who": "Cauchy", "family": "one rate for all",
        "lab": "sgd", "settings": {"batch": 160}, "parents": [], "code": code.GD,
        "short": "Step downhill along the slope.",
        "picture": "A hiker who surveys the whole mountain before every single step: careful, but slow.",
        "remembers": "Nothing.",
        "careful": "Every step needs every example. With millions of them, one step takes ages.",
    },
    {
        "key": "sgd", "stage": "spiral", "versus": "gd", "title": "SGD", "year": 1951, "who": "Robbins and Monro", "family": "one rate for all",
        "lab": "sgd", "parents": ["gd"], "code": code.SGD,
        "short": "Guess the slope from a few examples.",
        "picture": "The same hiker in fog, judging the slope by the few stones at her feet: wrong in detail, right on average, and ten times more steps per hour.",
        "remembers": "Nothing.",
        "careful": "One step size for every weight, and it shakes with every batch.",
    },
    {
        "key": "momentum", "stage": "squeezed", "versus": "sgd", "title": "Momentum", "year": 1964, "who": "Polyak", "family": "one rate for all",
        "lab": "momentum", "parents": ["sgd"], "code": code.MOMENTUM,
        "short": "Keep part of the last step.",
        "picture": "A heavy ball instead of a hiker: the wobbles cancel out, the common direction gathers speed.",
        "remembers": "One number per weight: its speed.",
        "careful": "A ball with speed can overshoot. One more number to choose: how much of the last step to keep.",
    },
    {
        "key": "nesterov", "stage": "spiral", "versus": "momentum", "title": "Nesterov momentum", "year": 1983, "who": "Nesterov", "family": "one rate for all",
        "lab": "nesterov", "parents": ["momentum"], "code": code.NESTEROV,
        "short": "Look where the speed is taking you.",
        "picture": "The heavy ball looks ahead and leans into the curve early.",
        "remembers": "One number per weight: its speed.",
        "careful": "A small change: in many runs it hardly differs from plain momentum.",
    },
    {
        "key": "adagrad", "stage": "squeezed", "versus": "sgd", "title": "Adagrad", "year": 2011, "who": "Duchi, Hazan and Singer", "family": "a rate per weight",
        "lab": "adagrad", "parents": ["sgd"], "code": code.ADAGRAD,
        "short": "Give every weight its own step size.",
        "picture": "Every weight walks in its own shoes: those that moved a lot have worn them out and take small steps. The shoes never get replaced.",
        "remembers": "One number per weight: the sum of its squared slopes.",
        "careful": "The sum only grows, so every step size only shrinks. Long trainings can come to a halt.",
    },
    {
        "key": "rmsprop", "stage": "deep", "versus": "adagrad", "title": "RMSprop", "year": 2012, "who": "Hinton", "family": "a rate per weight",
        "lab": "rmsprop", "parents": ["adagrad"], "code": code.RMSPROP,
        "short": "The same, but forget old slopes.",
        "picture": "The same shoes, but they are judged by the last few steps only.",
        "remembers": "One number per weight: a fading average of its squared slopes.",
        "careful": "No memory of direction: it still wobbles like SGD.",
    },
    {
        "key": "adam", "stage": "squeezed", "versus": "momentum", "title": "Adam", "year": 2015, "who": "Kingma and Ba", "family": "a rate per weight",
        "lab": "adam", "parents": ["momentum", "rmsprop"], "code": code.ADAM,
        "short": "Momentum and RMSprop together.",
        "picture": "The heavy ball, with its own gears for every weight.",
        "remembers": "Two numbers per weight: an average slope and an average squared slope.",
        "careful": "Weight decay, the usual way to keep weights small, gets divided by the step size too, so it hits different weights differently. AdamW fixes that.",
    },
    {
        "key": "nadam", "stage": "spiral", "versus": "adam", "title": "NAdam", "year": 2016, "who": "Dozat", "family": "a rate per weight",
        "lab": "nadam", "parents": ["adam", "nesterov"], "code": code.NADAM,
        "short": "Adam with Nesterov's look ahead.",
        "picture": "Adam that already leans into the next step.",
        "remembers": "Two numbers per weight, as Adam.",
        "careful": "As with Nesterov, the gain is usually small. Here it is the version without Dozat's momentum schedule.",
    },
    {
        "key": "adamw", "stage": "spiral", "versus": "adam", "title": "AdamW", "year": 2019, "who": "Loshchilov and Hutter", "family": "a rate per weight",
        "lab": "adamw", "parents": ["adam"], "code": code.ADAMW,
        "short": "Adam, and every weight shrinks a little.",
        "picture": "Adam on a rubber band: every weight is pulled gently back towards zero, equally hard, whatever its slope.",
        "remembers": "Two numbers per weight, as Adam.",
        "careful": "Its benefit is mostly better results on new data. This lab measures the loss on the training points only, so here it looks much like Adam.",
    },
    {
        "key": "muon", "stage": "deep", "versus": "adamw", "title": "Muon", "year": 2024, "who": "Jordan and others", "family": "whole matrices",
        "lab": "muon", "parents": ["nesterov"], "code": code.MUON,
        "short": "Treat a layer as one matrix, not a pile of numbers.",
        "picture": "Not a ball on the mountain but a sheet pulled tight: it is pushed equally hard in every direction the gradient points to, so quiet directions move as well.",
        "remembers": "One number per weight: its speed.",
        "careful": "Only for the weight matrices of hidden layers: biases and the output layer still use AdamW. Each step costs a few extra matrix products. The code here is a simplified version.",
    },
    {
        "key": "noise_muon", "stage": "noisy", "versus": "muon", "title": "Noise-gated Muon", "year": 2026, "who": "this lab, an experiment", "family": "whole matrices",
        "lab": "noise_muon", "parents": ["muon"], "code": None,
        "short": "Our experiment: Muon that ignores the noise.",
        "picture": "Muon with a noise gate: a full push only for directions louder than the hiss.",
        "remembers": "One number per weight, and how loud the noise is in each layer.",
        "careful": "Not a published method. In our tests it did not beat Muon: on points that can be separated, the noise fades together with the slope.",
    },
]
FAMILIES = ["one rate for all", "a rate per weight", "whole matrices"]

# For every node: the problem its parent had (None for the first), the fix, and the update rule, line by line, each with the
# lines of code that do it (as in the editor snippet) and a note.
# The rule is written in a small notation that _math turns into HTML: frac{a}{b}, sqrt{a}, hat{a}, x_t, x^{t+1}, <- for
# "becomes", and [[...]] around what is new compared with the parent. A third item "was" marks a line of the parent's rule
# shown for comparison. In notes, $...$ is math.
WHY = {
    "gd": (None,
           "The slope of the loss tells every weight which way is down. Take a small step that way, and repeat.",
           [("g = ∇L_{all}(w)", "g = world.slope(w, world.examples)", "the slope, computed from every example"),
            ("w <- w - η g", "w = [wi - rate * gi for wi, gi in zip(w, g)]", "a small step downhill; $η$ is the step size (rate)")]),
    "sgd": ("Gradient descent looks at every example before it takes a single step. With many examples, each step takes ages.",
            "Guess the slope from a small random batch. Each step is rougher, but the same work buys many more of them.",
            [("g = ∇L_{[[B]]}(w)", "g = world.slope(w, batch)", "$B$: a small random batch, new at every step"),
             ("w <- w - η g", "w = [wi - rate * gi for wi, gi in zip(w, g)]", "unchanged")]),
    "momentum": ("SGD zigzags across narrow valleys and wobbles with every batch.",
                 "Keep part of the last step. The wobbles cancel out, and speed builds up along the valley floor.",
                 [("g = ∇L_B(w)", "g = world.slope(w)", "the slope from a batch, as in SGD"),
                  ("[[m <- β m + g]]", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "new: the speed $m$ keeps $β$ = 0.9 of the last step"),
                  ("w <- w - η [[m]]", "w = [wi - rate * mi for wi, mi in zip(w, m)]", "step along the speed, not along the slope")]),
    "nesterov": ("Momentum notices a bend only after it has flown past it.",
                 "Step from where the speed is about to carry you, so it brakes before the bend.",
                 [("m <- β m + g", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "the speed, as in Momentum"),
                  ("w <- w - η [[(g + β m)]]", "ahead = [gi + beta * mi for mi, gi in zip(m, g)]\nw = [wi - rate * ai for wi, ai in zip(w, ahead)]",
                   "new: the slope plus where the speed goes next")]),
    "adagrad": ("One step size for all weights is too big for some and too small for others, for example when one input is in metres and another in kilometres.",
                "Divide each weight's step by the size of all its past slopes: busy weights take short steps, quiet ones long.",
                [("[[s <- s + g^2]]", "s = [si + gi * gi\n     for si, gi in zip(s, g)]", "new: $s$ adds up the squared slopes, one number per weight"),
                 ("w <- w - η [[frac{g}{sqrt{s} + ε}]]", "w = [wi - rate * gi / (sqrt(si) + 1e-8)\n     for wi, gi, si in zip(w, g, s)]",
                  "new: each step is divided by that weight's own history; $ε$ = 1e-8 only avoids dividing by zero")]),
    "rmsprop": ("Adagrad adds up every slope it has ever seen. The sum only grows, so its steps shrink until they die out.",
                "Keep a fading average of the squared slopes instead, so a weight that has gone quiet gets its stride back.",
                [("s <- s + g^2", "s = [si + gi * gi\n     for si, gi in zip(s, g)]", "Adagrad: the sum of every squared slope", "was"),
                 ("s <- [[β]] s + [[(1 - β)]] g^2", "s = [beta * si + (1 - beta) * gi * gi\n     for si, gi in zip(s, g)]",
                  "new: keep $β$ = 0.9 of the old average, add a tenth of the new squared slope"),
                 ("w <- w - η frac{g}{sqrt{s} + ε}", "w = [wi - rate * gi / (sqrt(si) + 1e-8)\n     for wi, gi, si in zip(w, g, s)]", "unchanged")]),
    "adam": ("Momentum remembers the direction but has one step size for all weights. RMSprop has a step size per weight but no memory of direction.",
             "Use both. And because both averages start at zero, scale them up during the first steps.",
             [("m <- β_1 m + (1 - β_1) g", "m = [b1 * mi + (1 - b1) * gi\n     for mi, gi in zip(m, g)]", "direction, as in Momentum (now an average)"),
              ("s <- β_2 s + (1 - β_2) g^2", "s = [b2 * si + (1 - b2) * gi * gi\n     for si, gi in zip(s, g)]", "size, as in RMSprop"),
              ("[[hat{m} = frac{m}{1 - β_1^t}]],  [[hat{s} = frac{s}{1 - β_2^t}]]", "up = 1 - b1 ** t\ndown = 1 - b2 ** t",
               "new: undo the start at zero; $t$ counts the steps. In the code: mi / up and si / down"),
              ("w <- w - η frac{hat{m}}{sqrt{hat{s}} + ε}", "w = [wi - rate * (mi / up) / (sqrt(si / down) + 1e-8)\n     for wi, mi, si in zip(w, m, s)]",
               "Momentum's direction, RMSprop's step size")]),
    "nadam": ("Adam's momentum still overshoots bends, just as plain momentum does.",
              "Add Nesterov's look ahead: use where the average will be after this step.",
              [("m, s, hat{s}", "# m, s, up, down: as in Adam", "as in Adam"),
               ("w <- w - η frac{hat{m}}{sqrt{hat{s}} + ε}", "w = [wi - rate * (mi / up) / (sqrt(si / down) + 1e-8)\n     for wi, mi, si in zip(w, m, s)]", "Adam", "was"),
               ("w <- w - η frac{[[β_1 frac{m}{1 - β_1^{t+1}} + (1 - β_1) frac{g}{1 - β_1^t}]]}{sqrt{hat{s}} + ε}",
                "up1 = 1 - b1 ** (t + 1)\nw = [wi - rate * (b1 * mi / up1 + (1 - b1) * gi / up)\n     / (sqrt(si / down) + 1e-8)\n     for wi, mi, si, gi in zip(w, m, s, g)]",
                "new: the top mixes the next step's average with the fresh slope")]),
    "adamw": ("In Adam, weight decay is added to the slope, so it is divided by each weight's step size as well: weights with big slopes are hardly kept small.",
              "Shrink every weight directly, by the same share, outside the division.",
              [("g <- g + λ w", "g = [gi + decay * wi for gi, wi in zip(g, w)]", "Adam's weight decay: added to the slope, so later divided by $sqrt{hat{s}}$", "was"),
               ("w <- w - η frac{hat{m}}{sqrt{hat{s}} + ε} [[- η λ w]]", "w = [wi - rate * (mi / up) / (sqrt(si / down) + 1e-8)\n     - rate * decay * wi\n     for wi, mi, si in zip(w, m, s)]",
                "new: every weight shrinks by the same share; $λ$ = 0.01")]),
    "muon": ("Every optimizer above treats each weight on its own. In a layer, a few strong directions then take over each step, and the rest are barely learned.",
             "Treat the layer's momentum as one matrix and give every direction in it the same length.",
             [("M <- β M + G", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "$G$: the slopes of one layer, as a matrix; $M$: its speed"),
              ("G + β M = U Σ V^T", "ahead = [gi + beta * mi for mi, gi in zip(m, g)]\nlayers = world.matrices(ahead)",
               "as in Nesterov, then cut into one matrix per layer. $U$, $V$: its directions, $Σ$: their strengths"),
              ("[[O = U V^T]]", "o = world.orthogonalize(layer)", "new: every strength set to 1 (five Newton–Schulz steps)"),
              ("W <- W - η · 0.2 sqrt{max(r, c)} · [[O]]", "size = 0.2 * sqrt(max(len(layer), len(layer[0])))\nsteps.append([[size * x for x in row] for row in o])\nw = [wi - rate * oi for wi, oi in zip(w, step)]",
               "$r × c$: the shape of the layer. Biases and the output layer still use AdamW")]),
    "noise_muon": ("Muon turns every direction up to full length, the noise of the batch included.",
                   "Measure the noise from the two halves of each batch, and shrink the directions buried in it to a plain SGD step.",
                   [("M <- β M + G,   G + β M = U Σ V^T", "", "as in Muon"),
                    ("O = U V^T", "o = world.orthogonalize(layer)", "Muon: every strength becomes 1", "was"),
                    ("O = U [[frac{Σ}{sqrt{Σ^2 + τ^2}}]] V^T", "",
                     "new: $τ$ is how big pure noise looks, measured from the gap between the two halves of the batch. Far above it a strength becomes 1, as in Muon; deep in it, it stays a plain step. Not in the editor: it needs the singular values")]),
}

def _esc(text):
    """Escape for HTML. (Not html.escape: the html module is left out of the Python that runs in the browser.)"""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


_WORDS = re.compile(r"([A-Za-z][A-Za-z']*)(?: (?!(?:frac|sqrt|hat)\{|sum\b)[A-Za-z][A-Za-z']+)*")
_FUNCTIONS = {"max", "min", "argmax", "argmin", "log", "exp", "polar"}
_SHORT = {"if", "on", "in", "of", "to", "by", "or", "is", "at"}
_LIMITS = {"<mo>∑</mo>", "<mi>max</mi>", "<mi>min</mi>", "<mi>argmax</mi>", "<mi>argmin</mi>"}


def _math(src):
    """The small notation of WHY as MathML, which browsers draw themselves: fractions, roots, hats, sub- and superscripts,
    and <mrow class="new"> around what is new."""
    def group(s, i):  # s[i] is "{": the text up to the matching "}", and where it ends
        depth = 0
        for j in range(i, len(s)):
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            if depth == 0:
                return s[i + 1:j], j + 1
        raise ValueError(f"unclosed brace in {src!r}")

    def row(xml):
        return f"<mrow>{xml}</mrow>"

    def walk(s):
        atoms, i = [], 0  # each atom: [xml, base, sub, sup] so that a later ^ can join an earlier _
        def add(xml):
            atoms.append([xml, None, None, None])
        while i < len(s):
            c = s[i]
            if s.startswith("frac{", i):
                a, i = group(s, i + 4)
                b, i = group(s, i)
                add(f"<mfrac>{row(walk(a))}{row(walk(b))}</mfrac>")
            elif s.startswith("sqrt{", i):
                a, i = group(s, i + 4)
                add(f"<msqrt>{walk(a)}</msqrt>")
            elif s.startswith("hat{", i):
                a, i = group(s, i + 3)
                add(f'<mover accent="true">{row(walk(a))}<mo>^</mo></mover>')
            elif s.startswith("[[", i):
                j = s.index("]]", i)
                add(f'<mrow class="new">{walk(s[i + 2:j])}</mrow>')
                i = j + 2
            elif c in "_^":
                a, i = group(s, i + 1) if s[i + 1] == "{" else (s[i + 1], i + 2)
                arg = "<mo>⊤</mo>" if (a, c) == ("T", "^") else row(walk(a))
                last = atoms.pop()
                base, sub = (last[1], last[2]) if last[1] is not None else (last[0], None)
                big = base in _LIMITS  # limits go under a sum, max or argmin
                if c == "_":
                    add(f"<munder>{base}{arg}</munder>" if big else f"<msub>{base}{arg}</msub>"); atoms[-1][1:3] = [base, arg]
                elif sub is not None:
                    add(f"<munderover>{base}{sub}{arg}</munderover>" if big else f"<msubsup>{base}{sub}{arg}</msubsup>")
                else:
                    add(f"<mover>{base}{arg}</mover>" if big else f"<msup>{base}{arg}</msup>")
            elif s.startswith("<-", i):
                add("<mo>←</mo>"); i += 2
            elif c == " ":
                j = i
                while j < len(s) and s[j] == " ":
                    j += 1
                if j - i >= 2 and atoms:
                    add('<mspace width="0.8em"></mspace>')
                i = j
            elif c.isdigit() or (c == "." and i + 1 < len(s) and s[i + 1].isdigit()):
                j = i
                while j < len(s) and (s[j].isdigit() or s[j] == "."):
                    j += 1
                add(f"<mn>{s[i:j]}</mn>"); i = j
            elif c.isascii() and c.isalpha() and (words := _WORDS.match(s, i)) and len(words.group(1)) > 1 \
                    and not (len(words.group(0)) == 2 and words.group(0) not in _SHORT):  # "ij" is two indices, "if" a word
                text, i = words.group(0), words.end()
                if text in _FUNCTIONS:
                    add(f"<mi>{text}</mi>")
                elif text == "sum":
                    add("<mo>∑</mo>")
                else:  # words: keep their spaces, and a space on each side where the source has one
                    before = "\u00a0" if s[max(0, words.start() - 1)] == " " and words.start() else ""
                    after = "\u00a0" if i < len(s) and s[i] == " " else ""
                    add(f"<mtext>{before}{_esc(text).replace(' ', chr(160))}{after}</mtext>")
            elif c.isalpha():
                add(f"<mi>{_esc(c)}</mi>"); i += 1
            else:
                fixed = ' stretchy="false"' if c in "()" else ""
                add(f"<mo{fixed}>{_esc({'-': '−', '*': '·'}.get(c, c))}</mo>"); i += 1
        return "".join(a[0] for a in atoms)

    return f'<math displaystyle="true">{walk(src)}</math>'


def _note(text):
    """A note: plain words, with $...$ parts as math."""
    parts = text.split("$")
    return "".join(_math(p).replace(' displaystyle="true"', "") if k % 2 else _esc(p) for k, p in enumerate(parts))


for _n in NODES:
    _problem, _fix, _rule = WHY[_n["key"]]
    _n.update(problem=_problem, fix=_fix,
              rule=[{"eq": _math(r[0]), "code": r[1], "why": _note(r[2]), "was": len(r) > 3} for r in _rule])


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
