"""How each method of the lab works: the problem it fixes, the fix, the price, and its rule as equations with the Python
that does it.

The code beside each equation is a sketch in the words of the editor (world.cost, world.neighbour, ...): the core lines of
the built-in method, without its bookkeeping. The rules use the same small notation as lineage.py (see WHY there).
Network optimizers are not repeated here: their card comes from the family tree.
"""
from __future__ import annotations

import re

from zto.lab.derive import key_of
from zto.lab.derive_lab import SAME
from zto.lab.lineage import NODES, _math, _note

# key, or key@kind where a method means something different on one kind of problem:
# (the problem of a simpler method, the fix, the price it pays, [(equation, code, note), ...])
GUIDE = {
    "random": ("You know nothing about the problem yet.",
               "Draw random solutions and keep the best.",
               "It never learns where the good ones are; hopeless in many dimensions.",
               [("x ∼ uniform", "x = world.random()", "a fresh guess, unrelated to the last one"),
                ("x^* <- x  if  f(x) < f(x^*)", "if world.cost(x) < best_cost:\n    best, best_cost = x, world.cost(x)", "$x^*$: the best so far; $f$: the cost")]),
    "hill_climb": ("Random search forgets every good solution it finds.",
                   "Change the best solution a little; keep the change only if it is better.",
                   "Stops in the first dip.",
                   [("y = x + small change", "y = world.neighbour(x, step)", "a solution close to $x$; step says how close"),
                    ("x <- y  if  f(y) < f(x)", "if world.cost(y) < world.cost(x):\n    x = y", "only ever downhill")]),
    "annealing": ("Hill climbing stops in the first dip.",
                  "Sometimes accept a worse step: often early on, almost never at the end.",
                  "Needs a cooling schedule; cool too fast and it is hill climbing again.",
                  [("T = T_0 (frac{T_1}{T_0})^p", "heat = hot * (cold / hot) ** world.progress",
                    "$p$ goes from 0 to 1 as the effort is spent; $T_1$ = $T_0$/1000. $T_0$ is set from the size of a typical worsening"),
                   ("y = x + change of size sqrt{T / T_0}", "y = world.neighbour(x, max(0.02, sqrt(heat / hot)))", "big moves while hot, small when cold"),
                   ("x <- y  if  u < e^{-(f(y) - f(x)) / T}", "worse = world.cost(y) - world.cost(x)\nif worse <= 0 or world.rng.random() < exp(-worse / heat):\n    x = y",
                    "$u$: a random number in [0, 1). Better steps always pass; a worse one passes with a chance that shrinks as it cools (Metropolis rule)")]),
    "genetic": ("One searcher explores one place at a time.",
                "Keep a population; mix good solutions and mutate the children.",
                "Many evaluations per improvement, and many settings.",
                [("a = argmin_{3 random} f", "a = min(world.rng.sample(pool, 3), key=world.cost)", "tournament of three: pick three at random, keep the best"),
                 ("child = mix(a, b)", "child = world.mix(a, b)", "crossover: half from each parent"),
                 ("child <- child + change   (chance μ)", "if world.rng.random() < mutation:\n    child = world.neighbour(child, 0.25)", "$μ$ = 0.4"),
                 ("next = best 10% + children", "pool = sorted(pool, key=world.cost)[:elite] + children", "the best tenth survives unchanged (elitism)")]),
    "bfgs": ("Gradient descent takes many small steps in long, narrow valleys.",
             "Learn the valley's curvature from past slopes and jump to its floor.",
             "Still stops in the valley where it starts.",
             [("d = -H g", "g = world.slope(x)\nd = [-sum(h * gj for h, gj in zip(row, g)) for row in H]", "$H$: its estimate of the inverse curvature (Hessian), $g$: the slope"),
              ("y = x + α d,  α ← α/2  until  f(y) ≤ f(x) + 10^{-4} α g^T d", "a = 1.0\nwhile world.cost([xi + a * di for xi, di in zip(x, d)]) > f + 1e-4 * a * fall:\n    a /= 2",
               "backtracking: halve the jump until it pays off (Armijo rule); fall = $g^T d$"),
              ("s = y - x,   q = g(y) - g(x)", "s = [b - a for a, b in zip(x, y)]\nq = [b - a for a, b in zip(g, world.slope(y))]", "how far it moved, and how the slope changed"),
              ("H <- (I - ρ s q^T) H (I - ρ q s^T) + ρ s s^T,   ρ = frac{1}{q^T s}", "H = bfgs_update(H, s, q)",
               "the BFGS update: $H$ now maps the change in slope back onto the move")]),
    "multistart": ("One descent finds only the valley it starts in.",
                   "Restart BFGS from many random places and keep the deepest valley.",
                   "Pays a full descent per start, often into the same valley.",
                   [("x_0 ∼ uniform", "x = world.random()", "a new random start"),
                    ("x^*_k = BFGS(x_0)", "x = bfgs(world, x, patience=1e-4)", "descend until a step gains less than 0.01% of the cost"),
                    ("x^* = argmin_k f(x^*_k)", "best = min(best, x, key=world.cost)", "the deepest valley of all the starts")]),
    "pso": ("A single searcher without a slope explores slowly.",
            "A flock: each point is pulled to its own best spot and to the flock's.",
            "Can settle too early; weak in many dimensions.",
            [("v_i <- ω v_i + c r_1 (p_i - x_i) + c r_2 (p^* - x_i)",
              "v = [w * vj + c * r() * (pj - xj) + c * r() * (bj - xj)\n     for vj, xj, pj, bj in zip(v, x, own_best, flock_best)]",
              "$ω$ = 0.72 inertia, $c$ = 1.49 pull, $r_1$, $r_2$ random in [0, 1); $p_i$: this bird's best, $p^*$: the flock's best"),
             ("x_i <- x_i + v_i", "x = world.clip([xj + vj for xj, vj in zip(x, v)])", "fly, then stay on the map"),
             ("p_i <- x_i  if  f(x_i) < f(p_i)", "if world.cost(x) < world.cost(own_best):\n    own_best = x", "remember its own best")]),
    "cma_es": ("Random steps ignore the shape of the valley.",
               "Sample from a bell curve that learns the valley's shape and size.",
               "Many samples per step; it can collapse into a false valley (then it restarts).",
               [("x_k = m + σ y_k,   y_k ∼ N(0, C)", "y = sample(C)\nx = [mi + sigma * yi for mi, yi in zip(m, y)]",
                 "$m$: the centre, $σ$: the size, $C$: the shape (covariance) of the cloud"),
                ("m <- m + σ sum_{k ≤ μ} w_k y_k", "m = [mi + sigma * sum(wk * y[i] for wk, y in best_half)\n     for i, mi in enumerate(m)]",
                 "move to a weighted average of the best half, $w_k$ larger for better samples"),
                ("C <- (1 - c_1 - c_μ) C + c_1 p_c p_c^T + c_μ sum_k w_k y_k y_k^T", "C = shrink * C + c1 * outer(pc, pc) + cmu * weighted_outer(best_half)",
                 "stretch the cloud along the steps that worked; $p_c$ remembers the recent direction"),
                ("σ <- σ e^{c_σ / d_σ (‖p_σ‖ / E‖N(0, I)‖ - 1)}", "sigma *= exp(cs / ds * (norm(ps) / chi - 1))",
                 "grow when the steps keep going the same way, shrink when they cancel out")]),
    "astar": ("Dijkstra spreads in every direction, also away from the exit.",
              "Rank cells by the price paid plus the least the rest can cost.",
              "Needs a guess of the rest that is never too high.",
              [("f(n) = g(n) + h(n)", "heapq.heappush(heap, (paid[n] + world.blocks(n), n))",
                "$g$: price paid to reach $n$, $h$: steps to the exit if there were no walls"),
               ("n = argmin_{open} f", "_, here = heapq.heappop(heap)", "always open the most promising cell"),
               ("g(m) <- g(n) + price(m)  if smaller", "for m in world.look(here):\n    cost = paid[here] + world.price(m)\n    if cost < paid.get(m, inf):\n        paid[m], came[m] = cost, here",
                "remember the cheaper way to each neighbour and where it came from")]),
    "astar@flight": ("Local methods push against a wall for ever.",
                     "Cut the air into cubes, search them with A*, then pull the path tight.",
                     "Pays for every cube it checks.",
                     [("f(n) = g(n) + ‖n - goal‖", "heapq.heappush(heap, (paid[n] + dist(centre(n), goal), n))", "$g$: metres flown so far, climbing included"),
                      ("n = argmin_{open} f", "_, here = heapq.heappop(heap)", "open the cube with the best outlook"),
                      ("path <- pull tight", "path = shorten(path)", "drop every corner that a straight line can skip")]),
    "tree": ("A grid of cubes costs too much in open space.",
             "Grow straight branches towards random points, and rewire them to shorter ways.",
             "Its paths are crooked at first.",
             [("q ∼ uniform  (goal with chance 8%)", "dart = goal if world.rng.random() < 0.08 else random_point()", "a random dart"),
              ("q_{near} = argmin_k ‖k - q‖", "near = min(nodes, key=lambda k: dist(k, dart))", "the closest branch"),
              ("q_{new} = q_{near} + min(1, frac{r}{‖q - q_{near}‖}) (q - q_{near})", "new = step_towards(near, dart, reach)", "grow at most $r$ metres towards the dart, if nothing is in the way"),
              ("parent = argmin_{k near} g(k) + ‖k - q_{new}‖", "parent = min(close, key=lambda k: paid[k] + dist(k, new))\n# then rewire close nodes through new if that is shorter",
               "the star in RRT*: connect to the cheapest neighbour and rewire the others")]),
    "tree_polish": ("The tree finds the gap but leaves a crooked path; gradient methods polish but cannot find the gap.",
                    "Grow a tree first, then polish its path with BFGS.",
                    "Two methods to tune.",
                    [("path = RRT(start, goal)", "path = grow_tree(world, reach)", "any way through"),
                     ("path <- pull tight", "path = shorten(path)", "straighten what can be straightened"),
                     ("path <- BFGS(path)", "path = bfgs(world, fit(path))", "round the corners by gradient descent on the length")]),
    "nearest": ("Trying every tour is impossible.",
                "Always go to the closest city not yet visited.",
                "Never looks back: long last legs and crossings.",
                [("next = argmin_{j unvisited} d(here, j)", "here = min(left, key=lambda j: world.distance(here, j))", "the closest city left"),
                 ("tour = start, next, next, …, start", "tour.append(here)\nleft.remove(here)", "close the loop at the end")]),
    "two_opt": ("Greedy tours have crossings.",
                "Reverse a stretch of the tour whenever that makes it shorter.",
                "Stops when no single swap helps.",
                [("Δ = d(a, c) + d(b, d) - d(a, b) - d(c, d)", "trial = x[:i] + x[i:j + 1][::-1] + x[j + 1:]",
                  "roads $a$–$b$ and $c$–$d$ become $a$–$c$ and $b$–$d$: the stretch between is reversed"),
                 ("x <- trial  if  Δ < 0", "if world.cost(trial) < world.cost(x):\n    x = trial", "keep it only if the tour got shorter")]),
    "ils": ("2-opt stops at the first tour that no swap improves.",
            "Kick the tour with a double bridge, untangle again, keep the better tour.",
            "Many rounds of local search, and each kick is blind.",
            [("x = LocalSearch(random tour)", "x = untangle(world, world.random())", "first descent"),
             ("y = LocalSearch(DoubleBridge(x))", "y = repair(world, double_bridge(x))", "cut the tour into four pieces A B C D, rejoin as A C B D, then descend again"),
             ("x <- y  if  f(y) < f(x)", "if world.cost(y) < world.cost(x):\n    x = y", "keep the better of the two")]),
    "ants": ("A greedy rule builds one route and never learns.",
             "Many ants build routes by scent; good routes get more scent.",
             "Many routes per round; it can lock onto one trail.",
             [("P(j | i) ∝ τ_{ij} η_{ij}^2", "j = world.rng.choices(ways, [scent[i][j] * lure[i][j] ** 2 for j in ways])[0]",
               "$τ$: scent on road $i$→$j$, $η$: how good it looks (shorter road, or more value per metre)"),
              ("τ <- (1 - ρ) τ", "scent = [[max(0.02, t * (1 - fading)) for t in row] for row in scent]", "scent fades; $ρ$ = 0.12"),
              ("τ_{ij} <- τ_{ij} + ρ  on the round's best,  + ρ/2 on the best ever", "for i, j in roads(best_route):\n    scent[i][j] = min(1.0, scent[i][j] + fading)",
               "good routes are marked, so the next ants follow them more often")]),
    "ants@maze": ("Without a map, a single walker gets lost.",
                  "Ants wander by scent; those who get out mark their way, shorter ways more.",
                  "A slow start: early ants wander for long.",
                  [("P(j | i) ∝ τ_{ij}", "j = world.rng.choices(ways, [scent[i][j] for j in ways])[0]", "no U-turn unless cornered"),
                   ("τ <- (1 - ρ) τ", "scent[i][j] = max(0.05, scent[i][j] * (1 - fading))", "scent fades; $ρ$ = 0.15"),
                   ("τ_{ij} <- τ_{ij} + 3 frac{L^*}{L · ants}", "for i, j in roads(path):\n    scent[i][j] += 3 * best_length / length / ants",
                    "every ant that got out marks its way, loops cut out; $L$: its length, $L^*$: the best so far")]),
    "policy_gradient": ("A route has no slope to follow.",
                        "Give each road a probability, and push the probabilities towards better-than-average routes.",
                        "Noisy: every step needs a batch of routes.",
                        [("π(j | i) = frac{e^{θ_{ij}}}{sum_k e^{θ_{ik}}}", "odds = [exp(theta[i][j]) for j in ways]", "a softmax over the roads out of $i$; $θ$ is one number per road"),
                         ("A = frac{mean - cost}{spread}", "push = rate * 0.5 * (mean - cost) / spread / sqrt(batch)", "advantage: how much better than the batch average this route was"),
                         ("θ <- θ + η A ∇_θ log π(route)", "for j in ways:\n    theta[i][j] -= push * odds[j] / total\ntheta[i][chosen] += push",
                          "REINFORCE: $∂ log π(k|i) / ∂θ_{ij}$ = [$j$ = $k$] − $π(j|i)$")]),
    "elastic_net": ("A tour is discrete, so gradient descent cannot move it.",
                    "Make it a rubber band: cities pull it, tension keeps it short.",
                    "Needs cities on a map; the result depends on how slowly the pull narrows.",
                    [("y_k <- y_k + 0.2 sum_i w_{ik} (x_i - y_k) + κ (y_{k-1} - 2 y_k + y_{k+1})",
                      "pull = sum(w[i][k] * (c - bead) for i, c in enumerate(cities))\nbead += 0.2 * pull + stiff * (prev - 2 * bead + next)",
                      "$x_i$: city, $y_k$: bead; the last term is the band's tension"),
                     ("w_{ik} = frac{e^{-‖x_i - y_k‖^2 / 2K^2}}{sum_l e^{-‖x_i - y_l‖^2 / 2K^2}}", "w = softmax([-dist2(c, b) / (2 * K * K) for b in ring])",
                      "each city shares its pull among the beads near it"),
                     ("K <- 0.996 K", "K *= 0.996", "the pull narrows, until each city holds one bead")]),
    "greedy_value": ("Planning every order of sites is impossible.",
                     "Always take the best value per metre still in reach.",
                     "Never looks back: it can end in a corner.",
                     [("next = argmax_{j reachable} frac{value_j}{d(here, j)}", "here = max(ways, key=lambda j: world.values[j] / world.distance(here, j))",
                       "best value per metre among the sites in reach")]),
    "bfs": ("Wandering may never find the exit.",
            "Visit the cells in order of how many steps they are from the start.",
            "Ignores what a step costs, so it walks through mud.",
            [("queue: first in, first out", "here = queue.popleft()", "the oldest cell waiting"),
             ("add every unseen neighbour", "for m in world.look(here):\n    if m not in came:\n        came[m] = here\n        queue.append(m)", "remember where each cell was reached from")]),
    "dfs": ("Breadth-first keeps a big front in memory.",
            "Follow one corridor to its end, then back up.",
            "The way it finds can be very long.",
            [("stack: last in, first out", "here, came_from = stack.pop()", "the newest cell waiting"),
             ("push the unseen neighbours", "stack += [(m, here) for m in world.look(here) if m not in done]", "go deeper first")]),
    "dijkstra": ("Breadth-first ignores the price of each step.",
                 "Always extend the cheapest path found so far.",
                 "Spreads in every direction.",
                 [("n = argmin_{open} g(n)", "_, here = heapq.heappop(heap)", "the cheapest cell waiting"),
                  ("g(m) <- g(n) + price(m)  if smaller", "cost = paid[here] + world.price(m)\nif cost < paid.get(m, inf):\n    paid[m] = cost\n    heapq.heappush(heap, (cost, m))",
                   "$g$: price paid to reach a cell; floor 1, mud 5")]),
    "greedy": ("Dijkstra looks everywhere.",
               "Always open the known cell closest to the exit.",
               "Ignores the price paid, so its ways can be long and costly.",
               [("n = argmin_{open} h(n)", "heapq.heappush(heap, (world.blocks(m), m))", "$h$: steps to the exit if there were no walls")]),
    "gradient@maze": ("Systematic search looks at many cells.",
                      "Step to the neighbour closest to the exit as the crow flies.",
                      "A wall across the way is a false valley: it gets stuck.",
                      [("next = argmin_{m ∈ neighbours} ‖m - exit‖", "nxt = min(world.look(here), key=straight)", "one step closer as the crow flies"),
                       ("stop  if  ‖next - exit‖ ≥ ‖here - exit‖", "if straight(nxt) >= straight(here):\n    break", "every free neighbour is further away")]),
    "potential": ("Plain descent gets stuck behind walls.",
                  "First let a current settle from start to exit, then roll down it: no false valleys are left.",
                  "Pays up front, with sweeps over the whole maze.",
                  [("φ_i <- φ_i + ω (frac{sum_j c_{ij} φ_j}{sum_j c_{ij}} - φ_i)", "level[i] += 1.9 * (sum(c * level[j] for j, c in links[i]) / weight[i] - level[i])",
                    "Laplace's equation by over-relaxation, $ω$ = 1.9; $φ$ = 1 at the start, 0 at the exit; $c$ is lower through mud"),
                   ("next = argmax_j c_{ij} (φ_i - φ_j)", "nxt = max(links[here], key=lambda l: l[1] * (level[here] - level[l[0]]))[0]",
                    "follow the strongest current")]),
    "q_learning": ("Without a map or a compass there is nothing to follow.",
                   "Learn how good each move is from experience, one step at a time.",
                   "Needs many attempts, and wanders early on.",
                   [("a = argmax_a Q(s, a)   (random with chance ε)", "best = max(Q[here].values())\nnxt = world.rng.choice([m for m, v in Q[here].items() if v == best])",
                     "mostly the best known move; $ε$ = 0.05"),
                    ("Q(s, a) <- Q(s, a) + α (r + max_{a'} Q(s', a') - Q(s, a))", "future = 0 if nxt == world.exit else max(Q[nxt].values())\nQ[here][nxt] += rate * (future - world.price(nxt) - Q[here][nxt])",
                     "$r$ = − the price of the cell, $α$ = 0.8. Starting at 0 is optimistic, so untried moves look best")]),
}

GRADIENT_KEYS = {"gradient": "gd", "momentum": "momentum", "nesterov": "nesterov", "rmsprop": "rmsprop", "adam": "adam", "nadam": "nadam"}
# the same rules as the network optimizers, told for a point on a map
FAMILY = {"gradient": "Gradient methods follow the slope downhill: fast, but they stop in the first valley.",
          "local": "Local search changes a solution a little and keeps what helps.",
          "population": "Population methods search with many solutions at once and share what they find.",
          "no memory": "No memory: every guess starts from scratch.",
          "systematic": "Systematic search visits the possibilities in a clever order, never twice.",
          "tree": "Random trees grow towards random points until they reach the goal.",
          "greedy": "Greedy rules take the best-looking next step and never look back.",
          "learning": "Learning methods improve their estimates by trial and error.",
          "one rate for all": "These optimizers give every weight the same step size.",
          "a rate per weight": "These optimizers give every weight its own step size.",
          "whole matrices": "These optimizers treat a layer as one matrix."}
ON_A_MAP = {
    "gradient": ("Random search ignores the slope.", "Step straight down the slope.", "Stops in the first dip, and zigzags in narrow valleys."),
    "momentum": ("Gradient descent zigzags in narrow valleys.", "Average the steps into a speed.", "It overshoots."),
    "nesterov": ("The speed reacts to bends too late.", "Measure the slope where the speed is heading.", "A small gain."),
    "rmsprop": ("One step size fits steep and flat directions badly.", "Divide each direction's step by a fading average of its squared slopes.", "No speed, so it still wobbles."),
    "adam": ("Momentum has one step size; RMSprop has no speed.", "Use both, corrected for starting at zero.", "Still stops in the first valley."),
    "nadam": ("Adam overshoots like Momentum.", "Add Nesterov's look ahead.", "A small gain over Adam."),
}
_WHY = {n["key"]: n for n in NODES}


def _plain(src):
    return src.replace("[[", "").replace("]]", "")


def _for_points(rule):
    """A network optimizer's rule, for a point on a map: weights w become a position x, nothing is marked, and the shared
    step w <- w - eta * D / S is written out."""
    rows, keys = [], []
    for row in rule:
        if len(row) > 3 or row[1].startswith("#"):
            continue
        keys.append(key_of(row[0]))
        eq, code, note = row[:3]
        code = code.replace("⟦", "").replace("⟧", "")
        eq = re.sub(r"(?<![A-Za-z])w(?![A-Za-z])", "x", _plain(eq)).replace("∇L_{all}(x)", "∇f(x)").replace("∇L_B(x)", "∇f(x)").replace("∇L_{B}(x)", "∇f(x)")
        code = re.sub(r"\bwi\b", "xi", re.sub(r"\bw\b", "x", code)).replace("world.slope(x, world.examples)", "world.slope(x)").replace("world.slope(x, batch)", "world.slope(x)")
        note = note.replace("from every example", "of the landscape under $x$").replace("$B$: a small random batch, new at every step", "the slope of the landscape")
        rows.append((eq, code, note))
    if not any(r[0].startswith("x <-") for r in rows):
        rows.append(("x <- x - η frac{D}{S}", "x = [xi - rate * di / Si\n     for xi, di, Si in zip(x, d, S)]", "the step, the same for all of them"))
        keys.append("step")
    return rows, keys


def guide(kind, key):
    """One method's card for one kind of problem, or None."""
    if kind == "network" and key in _WHY:
        return {"tree": key}  # the page takes the card from the family tree
    if kind in ("landscape", "flight") and key in GRADIENT_KEYS:
        from zto.lab.lineage import WHY
        (problem, fix, price), (rows, keys), tree = ON_A_MAP[key], _for_points(WHY[GRADIENT_KEYS[key]]["rule"]), GRADIENT_KEYS[key]
    else:
        name = f"{key}@{kind}" if f"{key}@{kind}" in GUIDE else key
        entry = GUIDE.get(name)
        if entry is None:
            return None
        problem, fix, price, rows = entry
        tree, sheet = None, f"lab:{SAME.get(name, name)}"
        return {"problem": problem, "fix": fix, "price": price, "tree": tree, "cast": sheet,
                "rule": [{"eq": _math(eq), "code": code, "why": _note(note), "was": False, "dk": sheet if k == 0 else None} for k, (eq, code, note) in enumerate(rows)]}
    return {"problem": problem, "fix": fix, "price": price, "tree": tree,
            "rule": [{"eq": _math(eq), "code": code, "why": _note(note), "was": False, "dk": dk} for (eq, code, note), dk in zip(rows, keys)]}
