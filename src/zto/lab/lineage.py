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
        "key": "adamw", "stage": "few", "versus": "adam", "title": "AdamW", "year": 2019, "who": "Loshchilov and Hutter", "family": "a rate per weight",
        "lab": "adamw", "settings": {"decay": 0.1}, "parents": ["adam"], "code": code.ADAMW,
        "short": "Adam, and every weight shrinks a little.",
        "picture": "Adam on a rubber band: every weight is pulled gently back towards zero, equally hard, whatever its slope.",
        "remembers": "Two numbers per weight, as Adam.",
        "careful": "Its benefit is mostly better results on new data. This lab measures the loss on the training points only, so here it looks much like Adam.",
    },
    {
        "key": "shampoo", "stage": "spiral", "versus": "adagrad", "title": "Shampoo", "year": 2018, "who": "Gupta, Koren and Singer", "family": "whole matrices",
        "lab": "shampoo", "parents": ["adagrad"], "code": None,
        "short": "Adagrad for a whole layer.",
        "picture": "", "remembers": "Two small matrices per layer.", "careful": "",
    },
    {
        "key": "lion", "stage": "deep", "versus": "adamw", "title": "Lion", "year": 2023, "who": "Chen and others (found by a program search)", "family": "a rate per weight",
        "lab": "lion", "parents": ["adamw"], "code": code.LION,
        "short": "Keep only the sign: every weight steps equally far.",
        "picture": "", "remembers": "One number per weight: its speed.", "careful": "",
    },
    {
        "key": "schedule_free", "stage": "squeezed", "versus": "adamw", "title": "Schedule-Free AdamW", "year": 2024, "who": "Defazio and others", "family": "a rate per weight",
        "lab": "schedule_free", "parents": ["adamw"], "code": code.SCHEDULE_FREE,
        "short": "Average your own path instead of lowering the rate.",
        "picture": "", "remembers": "Two copies of the weights and one number per weight.", "careful": "",
    },
    {
        "key": "muon", "stage": "deep", "versus": "adamw", "title": "Muon", "year": 2024, "who": "Jordan and others", "family": "whole matrices",
        "lab": "muon", "parents": ["shampoo", "nesterov"], "code": code.MUON,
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
# Every optimizer fills the same template, w <- w - eta * D / S (- eta * lambda * w for AdamW): a direction D and a
# scale S per weight. For each node: the problem its parent had, the fix, the price it pays, an optional note, a picture
# (always the ball on the hill), the row of the comparison table, the one change in code, and the rule.
# Rules use a small notation that _math turns into MathML: frac{a}{b}, sqrt{a}, hat{a}, x_t, x^{t+1}, <- for "becomes",
# [[...]] around what changed. A row ending in "was" is the parent's version, shown faded above the new one, with its
# changed part marked in the parent's colour. In notes, $...$ is math. The code beside each row is in the editor snippet.
WHY = {
    "gd": dict(
        problem=None, fix="Step downhill along the slope, measured on all examples.", price="Every step needs a pass over all the data.",
        picture="A ball that measures the whole hill before every step: sure, but slow.",
        table=("all examples", "g", "1", "nothing"), change=None,
        rule=[("g = ∇L_{all}(w)", "g = world.slope(w, world.examples)", "the slope, from every example"),
              ("D = g", "d = g", "go straight down the slope"),
              ("S = 1", "S = [1.0] * world.dim", "the same step for every weight")]),
    "sgd": dict(
        problem="Each step needs a pass over all the data.", fix="Estimate the slope from a small random batch.", price="The steps are noisy.",
        picture="The same ball in fog, feeling only the ground under it: wrong in detail, right on average, and many more steps.",
        table=("a batch", "g", "1", "nothing"), change=("world.slope(w, world.examples)", "world.slope(w, batch)"),
        rule=[("g = ∇L_{[[all]]}(w)", "g = world.slope(w, world.examples)", "Gradient descent: every example", "was"),
              ("g = ∇L_{[[B]]}(w)", "g = world.slope(w, batch)", "$B$: a small random batch, new at every step"),
              ("D = g,   S = 1", "d = g", "")]),
    "momentum": dict(
        problem="Noisy steps zigzag across narrow valleys.", fix="Average the steps into a speed.", price="It overshoots.",
        picture="A heavy ball: it keeps rolling, so the wobbles cancel and it speeds up along the valley.",
        table=("a batch", "m", "1", "1: speed"), change=("d = g", "d = m"),
        rule=[("[[m <- β m + g]]", "⟦m = [beta * mi + gi for mi, gi in zip(m, g)]⟧", "the speed $m$ keeps $β$ = 0.9 of the last step"),
              ("D = [[g]]", "d = g", "SGD: the slope now", "was"),
              ("D = [[m]]", "d = m", "go with the speed"),
              ("S = 1", "S = [1.0] * world.dim", "")]),
    "nesterov": dict(
        problem="The speed reacts to a bend too late.", fix="Measure the slope where the speed is heading.", price="A small gain: often it looks like Momentum.",
        picture="The heavy ball looks where it is rolling and brakes before the bend.",
        table=("a batch", "g + β m", "1", "1: speed"), change=("d = m", "d = g + beta * m"),
        rule=[("m <- β m + g", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "the speed, as in Momentum"),
              ("D = [[m]]", "d = m", "Momentum", "was"),
              ("D = [[g + β m]]", "d = [gi + beta * mi for mi, gi in zip(m, g)]", "the slope plus where the speed goes next"),
              ("S = 1", "S = [1.0] * world.dim", "")]),
    "adagrad": dict(
        problem="One step size fits no weight well: too big for some, too small for others.", fix="Scale each weight's step by its own slope history.",
        price="The history only grows, so steps only shrink: training can stall.",
        picture="A ball with its own stride in every direction: steep directions get short strides, and strides only ever shrink.",
        table=("a batch", "g", "sqrt{s},  s = sum of g^2", "1: squares"), change=("S = 1", "S = sqrt(s) + eps"),
        rule=[("[[s <- s + g^2]]", "s = [si + gi * gi\n     for si, gi in zip(s, g)]", "size memory: all squared slopes added up, per weight"),
              ("D = g", "d = g", ""),
              ("S = [[1]]", "S = [1.0] * world.dim", "SGD: the same step for every weight", "was"),
              ("S = [[sqrt{s} + ε]]", "S = [sqrt(si) + 1e-8 for si in s]", "busy weights step short, quiet ones long; $ε$ only avoids dividing by zero")]),
    "rmsprop": dict(
        problem="Adagrad's history only grows, so it stalls.", fix="Forget old slopes: keep a fading average instead of a sum.", price="It has no speed, so it still wobbles.",
        picture="The same strides, judged by the last few steps only, so they can grow again.",
        table=("a batch", "g", "sqrt{s},  s fading", "1: squares"), change=("s = s + g*g", "s = beta*s + (1-beta)*g*g"),
        rule=[("s <- [[s + g^2]]", "s = [si + gi * gi\n     for si, gi in zip(s, g)]", "Adagrad: a sum that only grows", "was"),
              ("s <- [[β s + (1 - β) g^2]]", "s = [beta * si + (1 - beta) * gi * gi\n     for si, gi in zip(s, g)]", "keep $β$ = 0.9 of the old average, add a tenth of the new"),
              ("D = g,   S = sqrt{s} + ε", "d = g\nS = [sqrt(si) + 1e-8 for si in s]", "as in Adagrad")]),
    "adam": dict(
        problem="Momentum has a speed but one step size; RMSprop has a step size per weight but no speed.", fix="Use both, and correct them for starting at zero.",
        price="Weight decay ends up divided by the step size, so it acts unevenly.",
        picture="A heavy ball with its own stride in every direction.",
        table=("a batch", "hat{m}", "sqrt{hat{s}}", "2: speed, squares"), change=("d = m;  S = sqrt(s)", "d = m / up;  S = sqrt(s / down)"),
        rule=[("m <- β_1 m + (1 - β_1) g", "m = [b1 * mi + (1 - b1) * gi\n     for mi, gi in zip(m, g)]", "speed, from Momentum (now an average)"),
              ("s <- β_2 s + (1 - β_2) g^2", "s = [b2 * si + (1 - b2) * gi * gi\n     for si, gi in zip(s, g)]", "size memory, from RMSprop"),
              ("D = [[frac{m}{1 - β_1^t}]] = hat{m}", "⟦up = 1 - b1 ** t⟧\nd = [mi ⟦/ up⟧ for mi in m]", "both averages start at zero; dividing by $1 - β^t$ undoes that ($t$ counts steps)"),
              ("S = [[sqrt{frac{s}{1 - β_2^t}}]] + ε", "⟦down = 1 - b2 ** t⟧\nS = [sqrt(si ⟦/ down⟧) + 1e-8 for si in s]", "RMSprop's scale, corrected the same way")]),
    "nadam": dict(
        problem="Adam's speed overshoots bends, like Momentum's.", fix="Add Nesterov's look ahead to Adam.", price="A small gain over Adam.",
        note="Here without Dozat's momentum schedule.", picture="Adam's ball, looking where it rolls.",
        table=("a batch", "hat{m} one step ahead", "sqrt{hat{s}}", "2: speed, squares"), change=("d = m / up", "d = b1*m/up1 + (1-b1)*g/up"),
        rule=[("m, s, S", "# m, s, up, down, S: as in Adam", "as in Adam"),
              ("D = [[frac{m}{1 - β_1^t}]]", "d = [⟦mi⟧ / up for ⟦mi in m⟧]", "Adam", "was"),
              ("D = [[β_1 frac{m}{1 - β_1^{t+1}} + (1 - β_1) frac{g}{1 - β_1^t}]]", "⟦up1 = 1 - b1 ** (t + 1)⟧\nd = [⟦b1 * mi / up1 + (1 - b1) * gi⟧ / up\n     for ⟦mi, gi in zip(m, g)⟧]",
               "where the speed will be after this step, mixed with the fresh slope")]),
    "adamw": dict(
        problem="Adam's weight decay goes through the slope, so it gets scaled differently for every weight.", fix="Shrink the weights directly, outside the scaling.",
        price="One more setting, the decay; too much and the network cannot fit the points.", picture="Adam's ball on a rubber band to the middle: every weight is pulled back equally.",
        note="Shown here on thirty noisy points: watch the held-out loss, the dashed line.",
        table=("a batch", "hat{m}", "sqrt{hat{s}}", "2: speed, squares"), change=("g = g + decay*w", "w = w - rate*decay*w"),
        rule=[("D, S", "# m, s, d, S: as in Adam", "as in Adam"),
              ("g <- g [[+ λ w]]", "g = [gi ⟦+ decay * wi⟧ for gi, wi in zip(g, w)]", "Adam with weight decay: added to the slope, so later divided by $S$", "was"),
              ("w <- w - η frac{D}{S} [[- η λ w]]", "w = [wi - rate * di / Si ⟦- rate * decay * wi⟧\n     for wi, di, Si in zip(w, d, S)]", "every weight shrinks by the same share; $λ$ = 0.01 by default, 0.1 in this run")]),
    "shampoo": dict(
        problem="Adagrad scales each weight alone and ignores how the slopes of a layer point together.", fix="Keep the layer's squared slopes as two matrices and divide by their fourth roots.",
        price="Two matrix roots per layer, refreshed every 10 steps.", note="Not in the editor: it needs matrix roots. Biases and the output layer use Adam.",
        picture="Adagrad's ball, but its strides follow the directions the layer has moved in, not the axes.",
        table=("a batch", "G", "L^{1/4} (·) R^{1/4},  L, R = sums of G G^T, G^T G", "2 small matrices per layer"), change=("S = sqrt(s) per weight", "L^(-1/4) G R^(-1/4) per layer"),
        rule=[("[[L <- L + G G^T,   R <- R + G^T G]]", "", "$G$: one layer's slopes as a matrix; $L$ and $R$ add up its squared slopes from the left and from the right"),
              ("S = [[sqrt{s}]],  s = sum of g^2", "S = [sqrt(si) + 1e-8 for si in s]", "Adagrad: each weight divided by its own history", "was"),
              ("frac{D}{S} = [[L^{-1/4} G R^{-1/4}]]", "", "a whole layer divided by the root of its history. With no sums, $L$ = $G G^T$, this is exactly $U V^T$: Muon's step")]),
    "lion": dict(
        problem="Adam divides by a running average of squared slopes, which costs memory and still lets sizes vary.", fix="Keep only the sign of a mix of speed and slope.",
        price="Every weight steps exactly the step size, so it needs a smaller rate and keeps wobbling near the bottom.",
        note="Found in 2023 by a computer search over update rules.",
        picture="A heavy ball that only asks which way, never how steep: every weight takes the same stride.",
        table=("a batch", "sign(β_1 m + (1 - β_1) g)", "1", "1: speed"), change=("d = m / up;  S = sqrt(s / down)", "d = sign(u);  S = 1"),
        rule=[("[[u = β_1 m + (1 - β_1) g]]", "⟦u = [b1 * mi + (1 - b1) * gi for mi, gi in zip(m, g)]⟧", "a mix of the speed and the fresh slope, $β_1$ = 0.9"),
              ("m <- β_2 m + (1 - β_2) g", "m = [b2 * mi + (1 - b2) * gi for mi, gi in zip(m, g)]", "the speed itself keeps more: $β_2$ = 0.99"),
              ("D = frac{m}{1 - β_1^t},   S = sqrt{frac{s}{1 - β_2^t}} + ε", "d = [mi / up for mi in m]\nS = [sqrt(si / down) + 1e-8 for si in s]", "AdamW", "was"),
              ("[[D = sign(u),   S = 1]]", "⟦d = [(ui > 0) - (ui < 0) for ui in u]⟧", "only which way counts: in a deep network where slopes whisper, every weight still moves"),
              ("w <- w - η frac{D}{S} - η λ w", "w = [wi + (-rate * di / Si - rate * decay * wi)\n     for wi, di, Si in zip(w, d, S)]", "weight decay as in AdamW, here $λ$ = 0.1")]),
    "schedule_free": dict(
        problem="AdamW needs its rate lowered towards the end, and the schedule has to know when the end is.", fix="Step with a constant rate, but keep the average of the path as the weights.",
        price="Two copies of the weights, and the slope is taken at a point in between.",
        note="In the editor the loss is measured where the slope is taken, between the two copies, so its curve differs a little from the built-in one.",
        picture="AdamW's ball keeps rolling at full speed, and the weights we keep are where it has been on average.",
        table=("a batch at y", "g(y)", "sqrt{hat{s}}", "2 copies + squares"), change=("w = step(w)", "z = step(z);  w = average(w, z)"),
        rule=[("[[y = (1 - β_1) z + β_1 w]]", "⟦y = [(1 - b1) * zi + b1 * wi for zi, wi in zip(z, w)]⟧", "$z$: where the steps go, $w$: their average; the slope is taken at $y$, in between"),
              ("g = ∇L_B(y),   D = g,   S = sqrt{hat{s}} + ε", "g = world.slope(y)\nd = g\nS = [sqrt(si / down) + 1e-8 for si in s]", "AdamW's scale, without its speed"),
              ("[[z <- z - η frac{D}{S}]]", "⟦z = [zi - rate * di / Si for zi, di, Si in zip(z, d, S)]⟧", "the steps, with a constant rate"),
              ("[[w <- (1 - c) w + c z,   c = frac{1}{t + 1}]]", "⟦c = 1 / (t + 1)⟧\n⟦w = [(1 - c) * wi + c * zi for wi, zi in zip(w, z)]⟧", "the weights are the average of every $z$ so far: the averaging does what a falling rate would do")]),
    "muon": dict(
        problem="Scaling each weight on its own lets a few strong directions take over a layer's step.", fix="Give every direction of a layer the same length.",
        price="Extra matrix maths per step.", note="Only for the weight matrices of hidden layers: biases and the output layer use AdamW. The code here is simplified.",
        picture="A ball pushed equally hard in every direction its layer can move, so weak directions move too.",
        table=("a batch", "G + β M", "(M M^T)^{1/2}, per layer", "1: speed"), change=("S = sqrt(s) per weight", "d = orthogonalize(layer)"),
        rule=[("M <- β M + G", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "$G$: one layer's slopes as a matrix, $M$: its speed"),
              ("D = G + β M", "d = [gi + beta * mi for mi, gi in zip(m, g)]", "as in Nesterov"),
              ("S = [[sqrt{s}]],  per weight", "S = [sqrt(si) + 1e-8 for si in s]", "Adam and RMSprop: each weight divided by its own squared slopes", "was"),
              ("frac{D}{S} = [[(D D^T)^{-1/2} D = U V^T]]", "o = world.orthogonalize(layer)",
               "the same idea for a whole layer: divided by the square root of its squared slopes as a matrix, so every direction gets length 1. This is Shampoo with no memory: $L$ = $D D^T$, $R$ = $D^T D$"),
              ("w <- w - η · 0.2 sqrt{max(r, c)} · U V^T", "size = 0.2 * sqrt(max(len(layer), len(layer[0])))\nlayers[k] = [[size * x for x in row] for row in o]", "$r × c$: the layer's shape")]),
    "noise_muon": dict(
        problem="Muon gives the noise directions of a batch full length too.", fix="Give full length only to directions louder than the noise.",
        price="Did not beat Muon in our tests.", note="Not a published method; not in the editor, because it needs the singular values.",
        picture="Muon's ball, ignoring pushes no louder than the hiss.",
        table=("a batch", "G + β M", "(M M^T + τ^2 I)^{1/2}", "1: speed, noise"), change=("orthogonalize(layer)", "gate(layer, noise)"),
        rule=[("M <- β M + G,   D = G + β M", "", "as in Muon"),
              ("frac{D}{S} = [[(D D^T)^{-1/2}]] D", "o = world.orthogonalize(layer)", "Muon", "was"),
              ("frac{D}{S} = [[(D D^T + τ^2 I)^{-1/2}]] D = U frac{Σ}{sqrt{Σ^2 + τ^2}} V^T", "",
               "$τ$: how big pure noise looks, from the gap between the two halves of the batch. Strong directions get length 1, those inside the noise stay plain steps")]),
}

def _esc(text):
    """Escape for HTML. (Not html.escape: the html module is left out of the Python that runs in the browser.)"""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


_WORDS = re.compile(r"([A-Za-z][A-Za-z']*)(?: (?!(?:frac|sqrt|hat)\{|sum\b)[A-Za-z][A-Za-z']+)*")
_FUNCTIONS = {"max", "min", "argmax", "argmin", "log", "exp", "polar"}
_SHORT = {"if", "on", "in", "of", "to", "by", "or", "is", "at"}
_LIMITS = {"<mo>∑</mo>", "<mi>max</mi>", "<mi>min</mi>", "<mi>argmax</mi>", "<mi>argmin</mi>"}


def _math(src, mark="new"):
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
                add(f'<mrow class="{mark}">{walk(s[i + 2:j])}</mrow>')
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


# The same optimizer in PyTorch, with the settings this lab uses, and what differs. state: numbers kept per weight.
TORCH = {
    "gd": ("torch.optim.SGD(model.parameters(), lr=1.0)\n# one step per pass over all the data: a DataLoader with batch_size=len(dataset)", 0, ""),
    "sgd": ("torch.optim.SGD(model.parameters(), lr=1.0)\n# DataLoader(dataset, batch_size=16, shuffle=True)", 0, ""),
    "momentum": ("torch.optim.SGD(model.parameters(), lr=0.3, momentum=0.9)", 1, "PyTorch uses the same form: v <- mu v + g, w <- w - lr v."),
    "nesterov": ("torch.optim.SGD(model.parameters(), lr=0.3, momentum=0.9, nesterov=True)", 1, "Same form: the step is g + mu v."),
    "adagrad": ("torch.optim.Adagrad(model.parameters(), lr=1.0, eps=1e-8)", 1, "PyTorch's default eps is 1e-10."),
    "rmsprop": ("torch.optim.RMSprop(model.parameters(), lr=0.1, alpha=0.9, eps=1e-8)", 1, "PyTorch's default alpha (our beta) is 0.99."),
    "adam": ("torch.optim.Adam(model.parameters(), lr=0.1, betas=(0.9, 0.999), eps=1e-8)", 2, "The lab's rate is high because the networks are tiny; 1e-3 is the usual start."),
    "nadam": ("torch.optim.NAdam(model.parameters(), lr=0.1, betas=(0.9, 0.999))", 2, "PyTorch's NAdam keeps Dozat's momentum schedule, so it differs a little from the lab's."),
    "adamw": ("torch.optim.AdamW(model.parameters(), lr=0.1, weight_decay=0.1)", 2, "Same decay: w <- w (1 - lr weight_decay). PyTorch's default weight_decay is 0.01."),
    "shampoo": ("# not in PyTorch itself; Meta's Distributed Shampoo:\n# github.com/facebookresearch/optimizers", None,
                "Real implementations cut big layers into blocks, because the matrices L and R grow with the square of a layer's sides."),
    "lion": ("# pip install lion-pytorch\nfrom lion_pytorch import Lion\nLion(model.parameters(), lr=0.1, betas=(0.9, 0.99), weight_decay=0.1)", 1,
             "Same decay as AdamW. Lion wants a rate 3 to 10 times smaller than AdamW's."),
    "schedule_free": ("# pip install schedulefree\nimport schedulefree\nopt = schedulefree.AdamWScheduleFree(model.parameters(), lr=1.0, warmup_steps=0)\nopt.train()  # before training; opt.eval() before testing",
                      2, "train() and eval() switch the weights between y and the average x."),
    "muon": ("hidden = [p for n, p in model.named_parameters() if p.ndim == 2 and 'head' not in n]\nrest = [p for p in model.parameters() if all(p is not q for q in hidden)]\n"
             "torch.optim.Muon(hidden, lr=0.1, momentum=0.95, nesterov=True,\n                 weight_decay=0.0, adjust_lr_fn=\"match_rms_adamw\")\ntorch.optim.AdamW(rest, lr=0.1)", 1,
             "In PyTorch since 2.9. match_rms_adamw is the 0.2 sqrt(max(r, c)) scaling used here. Conv kernels must be reshaped to 2D first."),
    "noise_muon": ("# not published: this lab's experiment", 1, ""),
}

# Common wrong beliefs, put right in one or two sentences
MYTHS = {
    "gd": "Myth: the exact slope is always better. Per unit of work, a rough slope from a batch usually gets further.",
    "sgd": "Myth: the noise of SGD is only a cost. It also shakes the weights out of narrow dips, which is thought to help on new data; how much is still debated.",
    "momentum": "Myth: momentum is mainly for jumping out of local minima. Mostly it damps the zigzag across narrow valleys and speeds up along them.",
    "adam": "Myth: Adam always beats SGD. Tuned SGD with momentum often matches it, and on many image tasks it generalises as well or better.",
    "adamw": "Myth: weight decay and an L2 penalty are the same thing. For SGD they are; for Adam they are not, and that difference is AdamW.",
    "muon": "Myth: Muon replaces AdamW everywhere. It handles hidden weight matrices only; embeddings, biases and output layers still use AdamW.",
}

# Work one step out by hand: one weight, three slopes, every number shown
def _by_hand(key):
    import math
    g, w, rows = [0.5, -0.2, 0.4], 1.0, []
    if key == "momentum":
        eta, beta, m = 0.1, 0.9, 0.0
        for t, gt in enumerate(g, 1):
            m = beta * m + gt
            w -= eta * m
            rows.append({"t": t, "g": gt, "m": round(m, 6), "step": round(-eta * m, 6), "w": round(w, 6)})
        return {"given": "w = 1, η = 0.1, β = 0.9, m starts at 0", "cols": ["t", "g", "m", "step", "w"], "rows": rows,
                "formula": ["m <- β m + g", "w <- w - η m"]}
    if key == "rmsprop":
        eta, beta, s = 0.1, 0.9, 0.0
        for t, gt in enumerate(g, 1):
            s = beta * s + (1 - beta) * gt * gt
            step = -eta * gt / (math.sqrt(s) + 1e-8)
            w += step
            rows.append({"t": t, "g": gt, "s": round(s, 6), "step": round(step, 6), "w": round(w, 6)})
        return {"given": "w = 1, η = 0.1, β = 0.9, s starts at 0, ε left out", "cols": ["t", "g", "s", "step", "w"], "rows": rows,
                "formula": ["s <- β s + (1 - β) g^2", "w <- w - η frac{g}{sqrt{s}}"]}
    if key == "adam":
        eta, b1, b2, m, s = 0.1, 0.9, 0.999, 0.0, 0.0
        for t, gt in enumerate(g, 1):
            m = b1 * m + (1 - b1) * gt
            s = b2 * s + (1 - b2) * gt * gt
            mh, sh = m / (1 - b1**t), s / (1 - b2**t)
            step = -eta * mh / (math.sqrt(sh) + 1e-8)
            w += step
            rows.append({"t": t, "g": gt, "m": round(m, 6), "s": round(s, 6), "m̂": round(mh, 6), "ŝ": round(sh, 6), "step": round(step, 6), "w": round(w, 6)})
        return {"given": "w = 1, η = 0.1, β₁ = 0.9, β₂ = 0.999, m and s start at 0, ε left out", "cols": ["t", "g", "m", "s", "m̂", "ŝ", "step", "w"], "rows": rows,
                "formula": ["m <- β_1 m + (1 - β_1) g", "s <- β_2 s + (1 - β_2) g^2", "hat{m} = frac{m}{1 - β_1^t},   hat{s} = frac{s}{1 - β_2^t}", "w <- w - η frac{hat{m}}{sqrt{hat{s}}}"]}
    return None


# The template every optimizer fills, and the words the page uses, shown once above the tree
TEMPLATE = "w <- w - η frac{D}{S}"
GLOSSARY = [("w", "weight", "one number of the network; training changes them"),
            ("L", "loss", "how wrong the network is, lower is better: the height of the hill"),
            ("g", "slope (gradient)", "for every weight, which way the loss rises fastest"),
            ("η", "step size (learning rate)", "how far one step goes"),
            ("B", "batch", "the few examples one slope is measured on"),
            ("m", "speed", "a running average of past slopes"),
            ("s", "size memory", "a running record of each weight's squared slopes"),
            ("D", "direction", "which way to step"),
            ("S", "scale", "what each weight's step is divided by")]

from zto.lab.derive import CAST_MEANING, DERIVATIONS, EXTRA, SYMBOLS, WORDS, key_of  # noqa: E402  (they need nothing from here)


def _derivation(d, x, cast):
    """One derivation as the page draws it: MathML and HTML, its cast of symbols, a line to remember, a question."""
    q, options, right, why = x["quiz"]
    return {"title": _note(d["title"]), "picture": d["picture"], "hook": x["hook"],
            "steps": [[_math(eq) if eq else "", _note(text)] for eq, text in d["steps"]],
            "cast": [list(c) for c in cast], "quiz": {"q": _note(q), "options": [_note(o) for o in options], "answer": right, "why": _note(why)},
            "viz": list(x["viz"]) if "viz" in x else None}


from zto.lab.derive_lab import LAB  # noqa: E402

# where each equation comes from: the cards open these from a row; the lab's other methods under "lab:" + their key
DERIVE = {k: _derivation(d, EXTRA[k], [(c, *(CAST_MEANING.get((k, c)) or SYMBOLS[c])) for c in EXTRA[k]["cast"]]) for k, d in DERIVATIONS.items()}
DERIVE |= {f"lab:{k}": _derivation(d, d, d["cast"]) for k, d in LAB.items()}

for _n in NODES:
    _w = WHY[_n["key"]]
    _n.update(problem=_w["problem"], fix=_w["fix"], price=_w["price"], note=_w.get("note"), picture=_w["picture"],
              table=dict(zip(("slope", "D", "S", "memory"), _w["table"])), change=_w["change"],
              rule=[{"eq": _math(r[0], "old" if len(r) > 3 else "new"), "code": r[1], "why": _note(r[2]), "was": len(r) > 3,
                     "dk": key_of(r[0])} for r in _w["rule"]])
    _n["table"]["D"], _n["table"]["S"] = _math(_n["table"]["D"]), _math(_n["table"]["S"])
    _n["myth"] = MYTHS.get(_n["key"])
    _n["words"] = dict(zip(("D", "S", "change"), WORDS[_n["key"]]))
    _n["torch"], _n["state"], _n["torch_note"] = TORCH[_n["key"]]
    _hand = _by_hand(_n["key"])
    if _hand:
        _hand["formula"] = [_math(f) for f in _hand["formula"]]
    _n["byhand"] = _hand
    # an exercise: start from the parent's code and change it until it trains exactly like this optimizer
    _from = next((k for k in _n["parents"] if (getattr(code, k.upper(), None) or {"gd": code.GD}.get(k))), None)
    _n["exercise"] = _from if _n["code"] and _n["key"] not in ("muon", "schedule_free") and _from else None


# ---- the recordings the Optimizers tab plays ----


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
        bands = dict(pool.map(_band, sorted({(k, n["stage"]) for n in NODES for k in (n["key"], n["versus"])})))
    slim = {k: {"score": r["score"], "solvedAt": r["solvedAt"],
                "frames": [{"e": f["e"], "c": f["c"], "ok": f.get("ok"), **({"t": f["t"]} if "t" in f else {})} for f in r["frames"]]}
            for k, r in runs.items()}
    return {"seed": seed, "runs": slim, "hills": lands, "bands": bands, "spectrum": spectrum(), "sharpness": sharpness()}


def sharpness(rates=(0.5, 1.0), steps=500, every=10, seed=0):
    """Full-batch gradient descent on the spiral: the largest curvature of the loss (top Hessian eigenvalue, by power
    iteration on finite-difference Hessian-vector products) every `every` steps. It climbs until it reaches 2 / rate and
    then hovers there: the edge of stability (Cohen et al. 2021)."""
    import math
    import random

    from zto.lab.api import load

    problem = load("spiral")
    every_point = list(range(len(problem.points)))
    slope = lambda w: problem.gradient(w, every_point)  # noqa: E731
    out = {}
    for rate in rates:
        x, v, rows = problem.begin(seed), None, []
        for step in range(steps):
            g, loss = slope(x)
            if step % every == 0:
                rng = random.Random(step)
                v = v or [rng.gauss(0, 1) for _ in x]
                top = 0.0
                for _ in range(12):
                    size = math.sqrt(sum(a * a for a in v)) or 1.0
                    v = [a / size for a in v]
                    up, down = slope([a + 1e-3 * b for a, b in zip(x, v)])[0], slope([a - 1e-3 * b for a, b in zip(x, v)])[0]
                    hv = [(a - b) / 2e-3 for a, b in zip(up, down)]
                    top = sum(a * b for a, b in zip(hv, v))
                    v = hv
                rows.append([step, float(f"{loss:.4g}"), float(f"{top:.4g}")])
            x = [a - rate * b for a, b in zip(x, g)]
        out[str(rate)] = rows
    return out


GRID = [round(50 * (30_000 / 50) ** (i / 39)) for i in range(40)]  # examples seen, spaced evenly on a log scale


def _band(job, seeds=20):
    """The middle half of 20 trainings: the loss below which a quarter, half and three quarters of them are, along GRID."""
    from zto.lab.api import load, solve

    key, stage = job
    m = next(x for x in NODES if x["key"] == key)
    curves = {"c": [], "t": []}
    for seed in range(seeds):
        run = solve(load(stage), m["lab"], seed=seed, **m.get("settings", {}))
        shown = [f for f in run["frames"] if "h" in f]
        for field in curves:
            if all(field in f for f in shown):
                at, line = 0, []
                for e in GRID:
                    while at + 1 < len(shown) and shown[at + 1]["e"] <= e:
                        at += 1
                    line.append(min(shown[at][field], 1e3))
                curves[field].append(line)

    def quartiles(lines):
        cols = [sorted(col) for col in zip(*lines)]
        q = lambda col, p: col[min(len(col) - 1, int(p * len(col)))]  # noqa: E731
        return [[float(f"{q(col, p):.3g}") for col in cols] for p in (0.25, 0.5, 0.75)]

    return f"{key}@{stage}", {"e": GRID, **{field: quartiles(lines) for field, lines in curves.items() if lines}}


def spectrum(stage="deep", steps=150, seed=0):
    """How long each direction of one hidden layer's step is, longest first, as a share of the longest: AdamW and Muon
    after `steps` steps on the same batches. Muon's should all be about equal."""
    import math
    import random

    from zto.lab.api import load
    from zto.lab.methods.optimizers import _mul, _t, adam, eigh, muon

    problem, out = load(stage), {}
    for name, make in (("adamw", lambda: adam(0.1)), ("muon", lambda: muon(problem, 0.1))):
        rule, x, rng, order, move = make(), problem.begin(seed), random.Random(seed), [], None
        n = len(problem.points)
        for _ in range(steps):
            if len(order) < 16:
                order = rng.sample(range(n), n)
            chosen, order = order[:16], order[16:]
            move = rule(problem.gradient(x, chosen)[0])
            x = [a + b for a, b in zip(x, move)]
        start, end, width = problem.slices[1]
        layer = [[move[k + c] for c in range(width - 1)] for k in range(start, end, width)]
        lam, _ = eigh(_mul(layer, _t(layer)))
        values = sorted((math.sqrt(max(v, 0.0)) for v in lam), reverse=True)
        out[name] = [round(v / values[0], 3) for v in values]
    return out
