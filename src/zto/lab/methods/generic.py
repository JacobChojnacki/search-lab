"""Methods that need nothing but a cost and a way to change a solution. The same code runs on all problems."""
from __future__ import annotations

import math

from zto.lab.core import Param, method

ALL = ("landscape", "network", "flight", "tsp", "harvest", "maze")


@method("random", "Random search", "no memory", ALL, "Throwing darts blindfolded and keeping the best throw.")
def random_search(problem, run):
    while True:
        x = problem.random(run.rng)
        run.frame(x, run.evaluate(x), "a fresh guess, unrelated to the last one")


@method("hill_climb", "Hill climbing", "local", ALL, "A hiker in fog who only ever takes steps that go down.",
        (Param("step", "Step size", 0.15, 0.02, 1, log=True),))
def hill_climb(problem, run, step=0.15):
    x = problem.random(run.rng) if not problem.continuous else problem.start
    cost, failures = run.evaluate(x), 0
    while True:
        y = problem.neighbour(x, run.rng, step)
        c = run.evaluate(y)
        if c < cost:
            x, cost, failures = y, c, 0
            run.frame(x, cost, "stepped down")
        else:
            failures += 1
            run.frame(x, cost, f"{failures} tries without a better neighbour")


COOLING = {
    "geometric": lambda t0, t1, p: t0 * (t1 / t0) ** p,
    "linear": lambda t0, t1, p: t0 + (t1 - t0) * p,
    # the README's "logarithmic" rule t <- t / (1 + c t), written in closed form with c chosen to end at t1
    "lundy-mees": lambda t0, t1, p: t0 / (1 + p * (t0 / t1 - 1)),
}


@method("annealing", "Simulated annealing", "local", ALL,
        "Shaking a tray of marbles hard, then ever more gently, until they settle in the deepest dent.",
        (Param("heat", "Starting heat", 1.0, 0.05, 20, log=True),
         Param("cooling", "Cooling", "geometric", choices=tuple(COOLING))))
def annealing(problem, run, heat=1.0, cooling="geometric"):
    x = problem.random(run.rng) if not problem.continuous else problem.start
    cost = run.evaluate(x)
    # Heat only means something relative to the size of a typical worsening, so measure that first.
    climbs = []
    for _ in range(30):
        up = run.evaluate(problem.neighbour(x, run.rng, 0.5)) - cost
        if up > 0:
            climbs.append(up)
    hot = heat * (sum(climbs) / len(climbs) if climbs else abs(cost) * 0.1 + 1e-9)
    cold, worse = hot * 1e-3, 0
    while True:
        temperature = COOLING[cooling](hot, cold, run.progress)
        y = problem.neighbour(x, run.rng, max(0.02, math.sqrt(temperature / hot)))
        c = run.evaluate(y)
        if c <= cost or run.rng.random() < math.exp((cost - c) / temperature):
            worse += c > cost
            x, cost = y, c
        run.frame(x, cost, f"heat {100 * temperature / hot:.0f}% of start, {worse} uphill steps accepted",
                  T=round(temperature / hot, 4))


@method("genetic", "Genetic algorithm", "population", ALL,
        "Breeding: good solutions have children, children differ a little, the weak are forgotten.",
        (Param("population", "Population", 40, 8, 150, integer=True), Param("mutation", "Mutation rate", 0.4, 0, 1)))
def genetic(problem, run, population=40, mutation=0.4):
    rng = run.rng
    pool = []
    for _ in range(population):
        x = problem.random(rng)
        pool.append((run.evaluate(x), x))
    elite, generation = max(1, population // 10), 0
    while True:
        pool.sort(key=lambda member: member[0])
        points = [problem.sketch(x) for _, x in pool[::2]] if run.due and problem.continuous else None
        spread = pool[population // 2][0] - pool[0][0]
        run.frame(pool[0][1], pool[0][0], f"generation {generation}, median is {spread:.3g} behind the best", p=points)

        def parent():
            return min(rng.sample(pool, 3), key=lambda member: member[0])[1]  # tournament of three

        children = pool[:elite]
        while len(children) < population:
            child = problem.crossover(parent(), parent(), rng)
            if rng.random() < mutation:
                child = problem.neighbour(child, rng, 0.25)
            children.append((run.evaluate(child), child))
        pool, generation = children, generation + 1
