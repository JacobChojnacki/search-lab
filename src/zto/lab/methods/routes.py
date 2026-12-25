"""Methods for tours and resource collection."""
from __future__ import annotations

import math

from itertools import accumulate

from zto.lab.core import Param, method
from zto.lab.routes import double_bridge


@method("nearest", "Nearest neighbour", "greedy", ("tsp",),
        "A tourist without a plan: always the closest sight not seen yet, then a long way home.")
def nearest(problem, run):
    here, left = 0, set(range(1, problem.size))
    tour = [0]
    run.frame(tour, None, "start", force=True, open=1)
    while left:
        run.spend(len(left))
        here = min(left, key=lambda j: problem.d[here][j])
        left.remove(here)
        tour.append(here)
        if left:
            run.frame(tour[:], None, "went to the closest city left", force=True, open=1)
    run.frame(tour, run.evaluate(tour), "closed the loop", force=True)
    return "tour complete: a greedy rule never looks back"


@method("greedy_value", "Greedy by value", "greedy", ("harvest",),
        "A shopper who always grabs the best value per metre next, even if it leads into a corner.")
def greedy_value(problem, run):
    here, left, used, seen = problem.origin, set(range(problem.size)), 0.0, []
    while ways := problem.options(here, left, used):
        run.spend(len(ways))
        site = max(ways, key=lambda j: problem.prior(here, j))
        used += problem.d[here][site]
        here = site
        left.remove(site)
        seen.append(site)
        cost = problem.cost(seen)
        run.offer(seen[:], cost)
        run.frame(seen, cost, "took the best value per distance in reach", force=True)
    return "battery used up: a greedy rule never looks back"


@method("two_opt", "2-opt descent", "local", ("tsp",),
        "Untangling a string: undo crossings one by one until none is left. The closest relative of gradient descent here.")
def two_opt(problem, run):
    tour = problem.random(run.rng)
    cost = run.evaluate(tour)
    _untangle(problem, run, tour, cost)
    return "no swap of two roads helps any more: bottom of this valley"


def _untangle(problem, run, tour, cost, note="removed a crossing"):
    n, better = len(tour), True
    while better:
        better = False
        for i in range(n - 1):
            for j in range(i + 1, n):
                trial = tour[:i] + tour[i : j + 1][::-1] + tour[j + 1 :]
                c = run.evaluate(trial)
                if c < cost - 1e-9:
                    tour, cost, better = trial, c, True
                run.frame(tour, cost, note if better else "checking the remaining pairs")
    return tour, cost


@method("ils", "Iterated local search", "local", ("tsp",),
        "Untangle, give the string one sharp tug, untangle again, keep the better result.")
def iterated_local_search(problem, run):
    tour = problem.random(run.rng)
    tour, cost = _untangle(problem, run, tour, run.evaluate(tour))
    kicks = 0
    while True:
        trial = double_bridge(tour, run.rng)
        kicks += 1
        trial, c = _repair(problem, run, trial, run.evaluate(trial), f"repairing after kick {kicks}")
        if c < cost:
            tour, cost = trial, c


def _repair(problem, run, tour, cost, note):
    """Random descent: enough failed neighbours in a row count as a local optimum."""
    misses = 0
    while misses < 6 * len(tour):
        trial = problem.neighbour(tour, run.rng)
        c = run.evaluate(trial)
        if c < cost:
            tour, cost, misses = trial, c, 0
        else:
            misses += 1
        run.frame(tour, cost, note)
    return tour, cost


def _build(problem, rng, attraction):
    """Walk through the problem, choosing each next place with probability proportional to `attraction[here][next]`."""
    here, left, used = problem.origin, set(range(problem.size)), 0.0
    left.discard(here)
    route, choices = [here] if here < problem.size else [], []
    while ways := problem.options(here, left, used):
        row = attraction[here]
        totals = list(accumulate(row[j] for j in ways))
        dart, k = rng.random() * totals[-1], 0
        while totals[k] < dart and k < len(ways) - 1:
            k += 1
        choices.append((here, ways, k, totals[-1]))
        used += problem.d[here][ways[k]]
        here = ways[k]
        left.remove(here)
        route.append(here)
    return route, choices


def _strongest(problem, table):
    """The most attractive links, as [i, j, 0..100], for drawing."""
    n, links = problem.nodes, []
    for i in range(n):
        row = table[i]
        total = sum(row[j] for j in range(n) if j != i) or 1
        links += [(row[j] / total, i, j) for j in range(n) if j != i]
    links.sort(reverse=True)
    return [[i, j, round(100 * w)] for w, i, j in links[: 4 * n] if w > 0.04]


@method("ants", "Ant colony", "population", ("tsp", "harvest"),
        "Ants leave scent on good routes, scent fades, more ants follow the strong trails.",
        (Param("ants", "Ants per round", 20, 5, 60, integer=True), Param("fading", "Fading", 0.12, 0.01, 0.6, log=True)),
        max_effort=5000)
def ant_colony(problem, run, ants=20, fading=0.12, greed=2.0):
    n = problem.nodes
    scent = [[1.0] * n for _ in range(n)]
    lure = [[problem.prior(i, j) ** greed if i != j else 0.0 for j in range(n)] for i in range(n)]
    rounds = 0
    while True:
        attraction = [[s * v for s, v in zip(a, b)] for a, b in zip(scent, lure)]
        crowd = []
        for _ in range(ants):
            route, _ = _build(problem, run.rng, attraction)
            crowd.append((run.evaluate(route), route))
        cost, route = min(crowd, key=lambda item: item[0])
        rounds += 1
        if run.due:
            run.frame(route, cost, f"round {rounds}: the best ant refreshes its trail", ph=_strongest(problem, attraction))
        scent = [[max(0.02, s * (1 - fading)) for s in row] for row in scent]
        for path, weight in ((route, 1.0), (run.best, 0.5)):  # this round's best and the best ever
            stops = [problem.origin, *path] if problem.kind == "harvest" else path
            for i, j in zip(stops, stops[1:] + stops[:1]):
                scent[i][j] = min(1.0, scent[i][j] + fading * weight)
                if getattr(problem, "symmetric", True):
                    scent[j][i] = scent[i][j]


@method("policy_gradient", "Policy gradient", "gradient", ("tsp", "harvest"),
        "Gradient descent on habits: routes themselves have no slope, but the odds of choosing each road do.",
        (Param("rate", "Learning rate", 1.0, 0.05, 10, log=True), Param("batch", "Routes per step", 20, 5, 60, integer=True)),
        max_effort=5000)
def policy_gradient(problem, run, rate=1.0, batch=20, greed=2.0):
    """REINFORCE on a table of logits, one per road. Same table as the ants use, but updated by a derivative."""
    n = problem.nodes
    logits = [[greed * math.log(problem.prior(i, j) + 1e-12) if i != j else -30.0 for j in range(n)] for i in range(n)]
    rows = [max(v for j, v in enumerate(row) if j != i) for i, row in enumerate(logits)]
    logits = [[v - top for v in row] for row, top in zip(logits, rows)]
    steps = 0
    while True:
        attraction = [[math.exp(max(-30.0, v)) for v in row] for row in logits]
        plays = []
        for _ in range(batch):
            route, choices = _build(problem, run.rng, attraction)
            plays.append((run.evaluate(route), route, choices))
        costs = [c for c, _, _ in plays]
        mean = sum(costs) / batch
        spread = math.sqrt(sum((c - mean) ** 2 for c in costs) / batch) or 1.0
        steps += 1
        if run.due:
            cost, route, _ = min(plays, key=lambda item: item[0])
            run.frame(route, cost, f"step {steps}: average route {problem.score(mean)}", ph=_strongest(problem, attraction))
        for cost, _, choices in plays:
            push = rate * 0.5 * (mean - cost) / spread / math.sqrt(batch)  # better than average: make it likelier
            for here, ways, k, total in choices:
                row, odds = logits[here], attraction[here]
                for j in ways:
                    row[j] -= push * odds[j] / total
                row[ways[k]] += push


@method("elastic_net", "Elastic net (gradient)", "gradient", ("tsp",),
        "A rubber band dropped on the map: every city pulls the nearest bit of band, tension keeps it short.",
        (Param("tension", "Tension", 1.0, 0.2, 5, log=True),))
def elastic_net(problem, run, tension=1.0):
    """Durbin and Willshaw, 1987. Gradient descent on an energy for a ring of beads: the tour made continuous."""
    if not problem.has_points:
        return "needs cities on a map, not just a distance matrix"
    xs, ys = zip(*problem.points)
    left, low, scale = min(xs), min(ys), max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    cities = [((a - left) / scale, (b - low) / scale) for a, b in problem.points]
    n, m = len(cities), int(2.5 * len(cities))
    cx, cy = sum(a for a, _ in cities) / n, sum(b for _, b in cities) / n
    ring = [(cx + 0.12 * math.cos(2 * math.pi * k / m), cy + 0.12 * math.sin(2 * math.pi * k / m)) for k in range(m)]
    reach = 0.2
    while reach > 0.012:
        run.spend(4)
        pull, claim = [[0.0, 0.0] for _ in range(m)], []
        for a, b in cities:
            gaps = [(a - x) ** 2 + (b - y) ** 2 for x, y in ring]
            near = min(gaps)
            claim.append(gaps.index(near))
            soft = [math.exp((near - g) / (2 * reach * reach)) for g in gaps]
            total = sum(soft)
            for k, w in enumerate(soft):
                if w > 1e-4:
                    x, y = ring[k]
                    pull[k][0] += w / total * (a - x)
                    pull[k][1] += w / total * (b - y)
        stiff = 2.0 * reach * tension
        ring = [(x + 0.2 * p[0] + stiff * (ring[k - 1][0] - 2 * x + ring[(k + 1) % m][0]),
                 y + 0.2 * p[1] + stiff * (ring[k - 1][1] - 2 * y + ring[(k + 1) % m][1]))
                for k, ((x, y), p) in enumerate(zip(ring, pull))]
        tour = sorted(range(n), key=claim.__getitem__)
        cost = run.evaluate(tour)
        if run.due:
            band = [[round(x * scale + left, 4), round(y * scale + low, 4)] for x, y in ring]
            run.frame(tour, cost, f"each city now pulls beads within {100 * reach:.0f}% of the map", r=band)
        reach *= 0.996
    return "the band has settled on the cities"
