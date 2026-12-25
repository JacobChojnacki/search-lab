"""How each method of the lab works: the idea, when it shines, where it struggles, and its rule as equations with the
Python that does it.

The code beside each equation is a sketch in the words of the editor (world.cost, world.neighbour, ...): the core lines of
the built-in method, without its bookkeeping. The rules use the same small notation as lineage.py (see WHY there).
Network optimizers are not repeated here: their card comes from the family tree.
"""
from __future__ import annotations

import re

from zto.lab.lineage import NODES, _math, _note

# key, or key@kind where a method means something different on one kind of problem:
# (what it does, when it shines, where it struggles, [(equation, code, note), ...])
GUIDE = {
    "random": ("Draw a fresh solution at random every time and keep the best one ever seen.",
               "A yardstick: anything smarter has to beat it. Fine when you know nothing about the problem.",
               "It never learns where good solutions are, so in many dimensions it almost never lands near one.",
               [("x ∼ uniform", "x = world.random()", "a fresh guess, unrelated to the last one"),
                ("x^* <- x  if  f(x) < f(x^*)", "if world.cost(x) < best_cost:\n    best, best_cost = x, world.cost(x)", "$x^*$: the best so far; $f$: the cost")]),
    "hill_climb": ("Try a small change; keep it only if it is better.",
                   "Smooth problems with one valley, and as a final polish after a global method.",
                   "Stops in the first dip it finds: it never accepts a step uphill.",
                   [("y = x + small change", "y = world.neighbour(x, step)", "a solution close to $x$; step says how close"),
                    ("x <- y  if  f(y) < f(x)", "if world.cost(y) < world.cost(x):\n    x = y", "only ever downhill")]),
    "annealing": ("Like hill climbing, but sometimes accept a worse step. Early on often, later almost never.",
                  "Rugged problems with many dips, where a little uphill now leads to a deeper valley later.",
                  "Needs a good cooling schedule; cool too fast and it is hill climbing, too slow and it wanders.",
                  [("T = T_0 (frac{T_1}{T_0})^p", "heat = hot * (cold / hot) ** world.progress",
                    "$p$ goes from 0 to 1 as the effort is spent; $T_1$ = $T_0$/1000. $T_0$ is set from the size of a typical worsening"),
                   ("y = x + change of size sqrt{T / T_0}", "y = world.neighbour(x, max(0.02, sqrt(heat / hot)))", "big moves while hot, small when cold"),
                   ("x <- y  if  u < e^{-(f(y) - f(x)) / T}", "worse = world.cost(y) - world.cost(x)\nif worse <= 0 or world.rng.random() < exp(-worse / heat):\n    x = y",
                    "$u$: a random number in [0, 1). Better steps always pass; a worse one passes with a chance that shrinks as it cools (Metropolis rule)")]),
    "genetic": ("Keep a population. The fitter ones have children by mixing; children mutate a little; the weakest are dropped.",
                "Problems where good parts of different solutions can be combined, such as routes made of good stretches.",
                "Many evaluations per improvement, and many settings: population, mutation, selection.",
                [("a = argmin_{3 random} f", "a = min(world.rng.sample(pool, 3), key=world.cost)", "tournament of three: pick three at random, keep the best"),
                 ("child = mix(a, b)", "child = world.mix(a, b)", "crossover: half from each parent"),
                 ("child <- child + change   (chance μ)", "if world.rng.random() < mutation:\n    child = world.neighbour(child, 0.25)", "$μ$ = 0.4"),
                 ("next = best 10% + children", "pool = sorted(pool, key=world.cost)[:elite] + children", "the best tenth survives unchanged (elitism)")]),
    "bfgs": ("Gradient descent that learns the curvature from its own past slopes and jumps to where the valley floor should be.",
             "Smooth valleys, even long and narrow ones: few steps, each well aimed.",
             "Only finds the valley it starts in, like every gradient method.",
             [("d = -H g", "g = world.slope(x)\nd = [-sum(h * gj for h, gj in zip(row, g)) for row in H]", "$H$: its estimate of the inverse curvature (Hessian), $g$: the slope"),
              ("y = x + α d,  α ← α/2  until  f(y) ≤ f(x) + 10^{-4} α g^T d", "a = 1.0\nwhile world.cost([xi + a * di for xi, di in zip(x, d)]) > f + 1e-4 * a * fall:\n    a /= 2",
               "backtracking: halve the jump until it pays off (Armijo rule); fall = $g^T d$"),
              ("s = y - x,   q = g(y) - g(x)", "s = [b - a for a, b in zip(x, y)]\nq = [b - a for a, b in zip(g, world.slope(y))]", "how far it moved, and how the slope changed"),
              ("H <- (I - ρ s q^T) H (I - ρ q s^T) + ρ s s^T,   ρ = frac{1}{q^T s}", "H = bfgs_update(H, s, q)",
               "the BFGS update: $H$ now maps the change in slope back onto the move")]),
    "multistart": ("Run BFGS from many random starts and keep the best valley found.",
                   "Landscapes with several valleys: one of the starts is bound to land in the right one.",
                   "Pays for a full descent at every start, including all the ones that end in the same valley.",
                   [("x_0 ∼ uniform", "x = world.random()", "a new random start"),
                    ("x^*_k = BFGS(x_0)", "x = bfgs(world, x, patience=1e-4)", "descend until a step gains less than 0.01% of the cost"),
                    ("x^* = argmin_k f(x^*_k)", "best = min(best, x, key=world.cost)", "the deepest valley of all the starts")]),
    "pso": ("A flock of points; each is pulled towards the best spot it has seen and the best spot the flock has seen.",
            "Rugged landscapes in a few dimensions, without any slope.",
            "Can converge too early on a good-looking spot; struggles as the dimension grows.",
            [("v_i <- ω v_i + c r_1 (p_i - x_i) + c r_2 (p^* - x_i)",
              "v = [w * vj + c * r() * (pj - xj) + c * r() * (bj - xj)\n     for vj, xj, pj, bj in zip(v, x, own_best, flock_best)]",
              "$ω$ = 0.72 inertia, $c$ = 1.49 pull, $r_1$, $r_2$ random in [0, 1); $p_i$: this bird's best, $p^*$: the flock's best"),
             ("x_i <- x_i + v_i", "x = world.clip([xj + vj for xj, vj in zip(x, v)])", "fly, then stay on the map"),
             ("p_i <- x_i  if  f(x_i) < f(p_i)", "if world.cost(x) < world.cost(own_best):\n    own_best = x", "remember its own best")]),
    "cma_es": ("A cloud of samples from a stretched bell curve: it moves to the better half, stretches along the valley and shrinks onto the bottom.",
               "Narrow, tilted or badly scaled valleys without a slope: it learns their shape. Often the best method without gradients.",
               "Many samples per step, and it can collapse into a false valley (here it then restarts with twice as many samples).",
               [("x_k = m + σ y_k,   y_k ∼ N(0, C)", "y = sample(C)\nx = [mi + sigma * yi for mi, yi in zip(m, y)]",
                 "$m$: the centre, $σ$: the size, $C$: the shape (covariance) of the cloud"),
                ("m <- m + σ sum_{k ≤ μ} w_k y_k", "m = [mi + sigma * sum(wk * y[i] for wk, y in best_half)\n     for i, mi in enumerate(m)]",
                 "move to a weighted average of the best half, $w_k$ larger for better samples"),
                ("C <- (1 - c_1 - c_μ) C + c_1 p_c p_c^T + c_μ sum_k w_k y_k y_k^T", "C = shrink * C + c1 * outer(pc, pc) + cmu * weighted_outer(best_half)",
                 "stretch the cloud along the steps that worked; $p_c$ remembers the recent direction"),
                ("σ <- σ e^{c_σ / d_σ (‖p_σ‖ / E‖N(0, I)‖ - 1)}", "sigma *= exp(cs / ds * (norm(ps) / chi - 1))",
                 "grow when the steps keep going the same way, shrink when they cancel out")]),
    "astar": ("Search the cells in order of the cost paid so far plus the least the rest could cost.",
              "Finding the cheapest way when a good lower bound on the remaining cost is known: it looks at far fewer cells than Dijkstra.",
              "Needs a heuristic that never overestimates; with a poor one it is no better than Dijkstra.",
              [("f(n) = g(n) + h(n)", "heapq.heappush(heap, (paid[n] + world.blocks(n), n))",
                "$g$: price paid to reach $n$, $h$: steps to the exit if there were no walls"),
               ("n = argmin_{open} f", "_, here = heapq.heappop(heap)", "always open the most promising cell"),
               ("g(m) <- g(n) + price(m)  if smaller", "for m in world.look(here):\n    cost = paid[here] + world.price(m)\n    if cost < paid.get(m, inf):\n        paid[m], came[m] = cost, here",
                "remember the cheaper way to each neighbour and where it came from")]),
    "astar@flight": ("Fill the air with cubes and search them like a maze with A*: cost so far plus straight-line distance to the goal.",
                     "Finds the gap in a wall that local methods push against for ever.",
                     "Pays for every cube it checks, and its path follows the grid until it is pulled tight.",
                     [("f(n) = g(n) + ‖n - goal‖", "heapq.heappush(heap, (paid[n] + dist(centre(n), goal), n))", "$g$: metres flown so far, climbing included"),
                      ("n = argmin_{open} f", "_, here = heapq.heappop(heap)", "open the cube with the best outlook"),
                      ("path <- pull tight", "path = shorten(path)", "drop every corner that a straight line can skip")]),
    "tree": ("RRT*: grow a tree of straight branches towards random points until it reaches the goal, then keep rewiring it shorter.",
             "Finding any way through cluttered space fast, in many dimensions.",
             "Its ways are crooked at first and only slowly get shorter.",
             [("q ∼ uniform  (goal with chance 8%)", "dart = goal if world.rng.random() < 0.08 else random_point()", "a random dart"),
              ("q_{near} = argmin_k ‖k - q‖", "near = min(nodes, key=lambda k: dist(k, dart))", "the closest branch"),
              ("q_{new} = q_{near} + min(1, frac{r}{‖q - q_{near}‖}) (q - q_{near})", "new = step_towards(near, dart, reach)", "grow at most $r$ metres towards the dart, if nothing is in the way"),
              ("parent = argmin_{k near} g(k) + ‖k - q_{new}‖", "parent = min(close, key=lambda k: paid[k] + dist(k, new))\n# then rewire close nodes through new if that is shorter",
               "the star in RRT*: connect to the cheapest neighbour and rewire the others")]),
    "tree_polish": ("A random tree finds the way through, then BFGS polishes the shape of the path.",
                    "This is how real drones plan: a global search for the topology, a gradient method for the last metres.",
                    "Two methods to tune, and the polish keeps the tree's choice of gap.",
                    [("path = RRT(start, goal)", "path = grow_tree(world, reach)", "any way through"),
                     ("path <- pull tight", "path = shorten(path)", "straighten what can be straightened"),
                     ("path <- BFGS(path)", "path = bfgs(world, fit(path))", "round the corners by gradient descent on the length")]),
    "nearest": ("Always go to the closest city not yet visited, then return home.",
                "A decent tour in one pass, almost free.",
                "Never looks back: the last legs are often long and cross the earlier ones.",
                [("next = argmin_{j unvisited} d(here, j)", "here = min(left, key=lambda j: world.distance(here, j))", "the closest city left"),
                 ("tour = start, next, next, …, start", "tour.append(here)\nleft.remove(here)", "close the loop at the end")]),
    "two_opt": ("Cut two roads and reconnect the tour the other way round whenever that makes it shorter: it removes crossings one by one.",
                "Tours: a crossing is always a waste, and removing all of them gives a good tour quickly.",
                "Stops at a tour where no single swap helps, which is not always the best tour.",
                [("Δ = d(a, c) + d(b, d) - d(a, b) - d(c, d)", "trial = x[:i] + x[i:j + 1][::-1] + x[j + 1:]",
                  "roads $a$–$b$ and $c$–$d$ become $a$–$c$ and $b$–$d$: the stretch between is reversed"),
                 ("x <- trial  if  Δ < 0", "if world.cost(trial) < world.cost(x):\n    x = trial", "keep it only if the tour got shorter")]),
    "ils": ("Untangle the tour with local search, kick it with a double bridge, untangle again, keep the better tour.",
            "Escaping the local optimum of 2-opt while keeping most of the good tour.",
            "Needs many rounds of local search; each kick is blind.",
            [("x = LocalSearch(random tour)", "x = untangle(world, world.random())", "first descent"),
             ("y = LocalSearch(DoubleBridge(x))", "y = repair(world, double_bridge(x))", "cut the tour into four pieces A B C D, rejoin as A C B D, then descend again"),
             ("x <- y  if  f(y) < f(x)", "if world.cost(y) < world.cost(x):\n    x = y", "keep the better of the two")]),
    "ants": ("Many ants build routes step by step, choosing roads by scent and by how attractive they look; scent fades and is laid on the best routes.",
             "Route problems, where good roads tend to be part of good routes.",
             "Many routes per round, and it can lock onto one strong trail.",
             [("P(j | i) ∝ τ_{ij} η_{ij}^2", "j = world.rng.choices(ways, [scent[i][j] * lure[i][j] ** 2 for j in ways])[0]",
               "$τ$: scent on road $i$→$j$, $η$: how good it looks (shorter road, or more value per metre)"),
              ("τ <- (1 - ρ) τ", "scent = [[max(0.02, t * (1 - fading)) for t in row] for row in scent]", "scent fades; $ρ$ = 0.12"),
              ("τ_{ij} <- τ_{ij} + ρ  on the round's best,  + ρ/2 on the best ever", "for i, j in roads(best_route):\n    scent[i][j] = min(1.0, scent[i][j] + fading)",
               "good routes are marked, so the next ants follow them more often")]),
    "ants@maze": ("Ants wander through the maze choosing passages by scent; those that reach the exit mark their way, shorter ways more strongly.",
                  "Finding short ways without any compass.",
                  "Slow: most early ants wander for a long time before one finds the exit.",
                  [("P(j | i) ∝ τ_{ij}", "j = world.rng.choices(ways, [scent[i][j] for j in ways])[0]", "no U-turn unless cornered"),
                   ("τ <- (1 - ρ) τ", "scent[i][j] = max(0.05, scent[i][j] * (1 - fading))", "scent fades; $ρ$ = 0.15"),
                   ("τ_{ij} <- τ_{ij} + 3 frac{L^*}{L · ants}", "for i, j in roads(path):\n    scent[i][j] += 3 * best_length / length / ants",
                    "every ant that got out marks its way, loops cut out; $L$: its length, $L^*$: the best so far")]),
    "policy_gradient": ("Routes have no slope, but the odds of choosing each road do: make the roads of better-than-average routes likelier.",
                        "Shows how gradient descent reaches discrete problems: the idea behind reinforcement learning.",
                        "Noisy: every step needs a batch of sampled routes.",
                        [("π(j | i) = frac{e^{θ_{ij}}}{sum_k e^{θ_{ik}}}", "odds = [exp(theta[i][j]) for j in ways]", "a softmax over the roads out of $i$; $θ$ is one number per road"),
                         ("A = frac{mean - cost}{spread}", "push = rate * 0.5 * (mean - cost) / spread / sqrt(batch)", "advantage: how much better than the batch average this route was"),
                         ("θ <- θ + η A ∇_θ log π(route)", "for j in ways:\n    theta[i][j] -= push * odds[j] / total\ntheta[i][chosen] += push",
                          "REINFORCE: $∂ log π(k|i) / ∂θ_{ij}$ = [$j$ = $k$] − $π(j|i)$")]),
    "elastic_net": ("A rubber band of beads dropped on the map: every city pulls the nearest beads, the band's tension keeps it short, and the pull narrows over time.",
                    "Shows gradient descent on a tour by making the tour continuous; the result is a tour without crossings.",
                    "Needs cities on a map, and the final tour depends on how slowly the pull narrows.",
                    [("y_k <- y_k + 0.2 sum_i w_{ik} (x_i - y_k) + κ (y_{k-1} - 2 y_k + y_{k+1})",
                      "pull = sum(w[i][k] * (c - bead) for i, c in enumerate(cities))\nbead += 0.2 * pull + stiff * (prev - 2 * bead + next)",
                      "$x_i$: city, $y_k$: bead; the last term is the band's tension"),
                     ("w_{ik} = frac{e^{-‖x_i - y_k‖^2 / 2K^2}}{sum_l e^{-‖x_i - y_l‖^2 / 2K^2}}", "w = softmax([-dist2(c, b) / (2 * K * K) for b in ring])",
                      "each city shares its pull among the beads near it"),
                     ("K <- 0.996 K", "K *= 0.996", "the pull narrows, until each city holds one bead")]),
    "greedy_value": ("Always go to the site with the best value per metre that the battery can still reach.",
                     "A good plan in one pass.",
                     "Never looks back: it can run into a corner far from the remaining good sites.",
                     [("next = argmax_{j reachable} frac{value_j}{d(here, j)}", "here = max(ways, key=lambda j: world.values[j] / world.distance(here, j))",
                       "best value per metre among the sites in reach")]),
    "bfs": ("Look at the cells in order of how many steps they are from the start, like water spreading evenly.",
            "The way with the fewest steps.",
            "Ignores what each step costs, so it walks straight through mud.",
            [("queue: first in, first out", "here = queue.popleft()", "the oldest cell waiting"),
             ("add every unseen neighbour", "for m in world.look(here):\n    if m not in came:\n        came[m] = here\n        queue.append(m)", "remember where each cell was reached from")]),
    "dfs": ("Follow one corridor to its end, then back up to the last fork: a ball of thread.",
            "Little memory; finds some way out.",
            "The way it finds can be very long.",
            [("stack: last in, first out", "here, came_from = stack.pop()", "the newest cell waiting"),
             ("push the unseen neighbours", "stack += [(m, here) for m in world.look(here) if m not in done]", "go deeper first")]),
    "dijkstra": ("Always extend the cheapest path found so far, like water that flows slower through mud.",
                 "The cheapest way, whatever each step costs.",
                 "Spreads in every direction, also away from the exit.",
                 [("n = argmin_{open} g(n)", "_, here = heapq.heappop(heap)", "the cheapest cell waiting"),
                  ("g(m) <- g(n) + price(m)  if smaller", "cost = paid[here] + world.price(m)\nif cost < paid.get(m, inf):\n    paid[m] = cost\n    heapq.heappush(heap, (cost, m))",
                   "$g$: price paid to reach a cell; floor 1, mud 5")]),
    "greedy": ("Always open the known cell closest to the exit, ignoring what the way so far cost.",
               "Fast in open spaces.",
               "Can take long, expensive ways: it only looks forward.",
               [("n = argmin_{open} h(n)", "heapq.heappush(heap, (world.blocks(m), m))", "$h$: steps to the exit if there were no walls")]),
    "gradient@maze": ("Step to the neighbour that is closest to the exit as the crow flies; stop when none is closer.",
                      "Shows plain descent on a distance, and why it fails.",
                      "A wall across the way is a false valley: it gets stuck.",
                      [("next = argmin_{m ∈ neighbours} ‖m - exit‖", "nxt = min(world.look(here), key=straight)", "one step closer as the crow flies"),
                       ("stop  if  ‖next - exit‖ ≥ ‖here - exit‖", "if straight(nxt) >= straight(here):\n    break", "every free neighbour is further away")]),
    "potential": ("First let the maze settle like an electric current from start to exit (a harmonic potential), then roll down it.",
                  "A landscape without false valleys: a harmonic function has no local minima inside, so descent cannot get stuck.",
                  "Pays up front, with sweeps over the whole maze.",
                  [("φ_i <- φ_i + ω (frac{sum_j c_{ij} φ_j}{sum_j c_{ij}} - φ_i)", "level[i] += 1.9 * (sum(c * level[j] for j, c in links[i]) / weight[i] - level[i])",
                    "Laplace's equation by over-relaxation, $ω$ = 1.9; $φ$ = 1 at the start, 0 at the exit; $c$ is lower through mud"),
                   ("next = argmax_j c_{ij} (φ_i - φ_j)", "nxt = max(links[here], key=lambda l: l[1] * (level[here] - level[l[0]]))[0]",
                    "follow the strongest current")]),
    "q_learning": ("A mouse learns how good each move is from experience: each step updates its estimate from the next cell's best.",
                   "Learning a way without a map or a compass, just by trying. The core of reinforcement learning.",
                   "Needs many attempts; early on it wanders.",
                   [("a = argmax_a Q(s, a)   (random with chance ε)", "best = max(Q[here].values())\nnxt = world.rng.choice([m for m, v in Q[here].items() if v == best])",
                     "mostly the best known move; $ε$ = 0.05"),
                    ("Q(s, a) <- Q(s, a) + α (r + max_{a'} Q(s', a') - Q(s, a))", "future = 0 if nxt == world.exit else max(Q[nxt].values())\nQ[here][nxt] += rate * (future - world.price(nxt) - Q[here][nxt])",
                     "$r$ = − the price of the cell, $α$ = 0.8. Starting at 0 is optimistic, so untried moves look best")]),
}

GRADIENT_KEYS = {"gradient": "gd", "momentum": "momentum", "nesterov": "nesterov", "rmsprop": "rmsprop", "adam": "adam", "nadam": "nadam"}
# the same rules as the network optimizers, told for a point on a map
ON_A_MAP = {
    "gradient": ("Step straight down the slope, a fixed share of it each time.", "Smooth landscapes with one valley.",
                 "Stops in the first dip it reaches, and zigzags in long narrow valleys."),
    "momentum": ("Keep part of the last step, so speed builds up along the valley floor.", "Long, gently sloped valleys; it coasts through small dips.",
                 "Overshoots, and adds a setting: how much of the last step to keep."),
    "nesterov": ("Momentum that takes its step from where its speed is heading.", "Brakes before a bend instead of after it.",
                 "Often hardly differs from plain momentum."),
    "rmsprop": ("Divide each direction's step by a fading average of its squared slopes.", "Landscapes that are steep one way and flat the other.",
                "No memory of direction: it still wobbles."),
    "adam": ("Momentum and RMSprop together, corrected for their start at zero.", "Works with little tuning on most smooth problems.",
             "Can keep circling near the bottom instead of settling, and still stops in the first valley."),
    "nadam": ("Adam with Nesterov's look ahead.", "The same problems as Adam.", "The gain over Adam is usually small."),
}
_WHY = {n["key"]: n for n in NODES}


def _plain(src):
    return src.replace("[[", "").replace("]]", "")


def _for_points(rule):
    """A network optimizer's rule, for a point on a map: weights w become a position x, and nothing is marked as new."""
    rows = []
    for row in rule:
        if len(row) > 3 or row[1].startswith("#"):
            continue
        eq, code, note = row[:3]
        eq = re.sub(r"(?<![A-Za-z])w(?![A-Za-z])", "x", _plain(eq)).replace("∇L_{all}(x)", "∇f(x)").replace("∇L_B(x)", "∇f(x)")
        code = re.sub(r"\bwi\b", "xi", re.sub(r"\bw\b", "x", code)).replace("world.slope(x, world.examples)", "world.slope(x)")
        rows.append((eq, code, note.replace("from every example", "of the landscape under $x$").replace("from a batch, as in SGD", "of the landscape")))
    return rows


def guide(kind, key):
    """One method's card for one kind of problem, or None."""
    if kind == "network" and key in _WHY:
        return {"tree": key}  # the page takes the card from the family tree
    if kind in ("landscape", "flight") and key in GRADIENT_KEYS:
        from zto.lab.lineage import WHY
        (idea, strong, weak), rows, tree = ON_A_MAP[key], _for_points(WHY[GRADIENT_KEYS[key]][2]), GRADIENT_KEYS[key]
    else:
        entry = GUIDE.get(f"{key}@{kind}") or GUIDE.get(key)
        if entry is None:
            return None
        idea, strong, weak, rows = entry
        tree = None
    return {"idea": idea, "strong": strong, "weak": weak, "tree": tree,
            "rule": [{"eq": _math(eq), "code": code, "why": _note(note), "was": False} for eq, code, note in rows]}
