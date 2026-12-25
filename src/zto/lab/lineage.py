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
        price="Its gain shows on new data, which this lab does not measure.", picture="Adam's ball on a rubber band to the middle: every weight is pulled back equally.",
        table=("a batch", "hat{m}", "sqrt{hat{s}}", "2: speed, squares"), change=("g = g + decay*w", "w = w - rate*decay*w"),
        rule=[("D, S", "# m, s, d, S: as in Adam", "as in Adam"),
              ("g <- g [[+ λ w]]", "g = [gi ⟦+ decay * wi⟧ for gi, wi in zip(g, w)]", "Adam with weight decay: added to the slope, so later divided by $S$", "was"),
              ("w <- w - η frac{D}{S} [[- η λ w]]", "w = [wi - rate * di / Si ⟦- rate * decay * wi⟧\n     for wi, di, Si in zip(w, d, S)]", "every weight shrinks by the same share; $λ$ = 0.01")]),
    "muon": dict(
        problem="Scaling each weight on its own lets a few strong directions take over a layer's step.", fix="Give every direction of a layer the same length.",
        price="Extra matrix maths per step.", note="Only for the weight matrices of hidden layers: biases and the output layer use AdamW. The code here is simplified.",
        picture="A ball pushed equally hard in every direction its layer can move, so weak directions move too.",
        table=("a batch", "G + β M", "(M M^T)^{1/2}, per layer", "1: speed"), change=("S = sqrt(s) per weight", "d = orthogonalize(layer)"),
        rule=[("M <- β M + G", "m = [beta * mi + gi for mi, gi in zip(m, g)]", "$G$: one layer's slopes as a matrix, $M$: its speed"),
              ("D = G + β M", "d = [gi + beta * mi for mi, gi in zip(m, g)]", "as in Nesterov"),
              ("S = [[sqrt{s}]],  per weight", "S = [sqrt(si) + 1e-8 for si in s]", "Adam and RMSprop: each weight divided by its own squared slopes", "was"),
              ("frac{D}{S} = [[(D D^T)^{-1/2} D = U V^T]]", "o = world.orthogonalize(layer)",
               "the same idea for a whole layer: divided by the square root of its squared slopes as a matrix, so every direction gets length 1"),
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

for _n in NODES:
    _w = WHY[_n["key"]]
    _n.update(problem=_w["problem"], fix=_w["fix"], price=_w["price"], note=_w.get("note"), picture=_w["picture"],
              table=dict(zip(("slope", "D", "S", "memory"), _w["table"])), change=_w["change"],
              rule=[{"eq": _math(r[0], "old" if len(r) > 3 else "new"), "code": r[1], "why": _note(r[2]), "was": len(r) > 3} for r in _w["rule"]])
    _n["table"]["D"], _n["table"]["S"] = _math(_n["table"]["D"]), _math(_n["table"]["S"])
