"""Add a method of your own: one function. It gets the meter, the recorder and the player for free."""
import math

from zto.lab import Param, compare, load, method


@method("threshold", "Threshold accepting", "local", ("tsp", "harvest", "landscape"),
        "Annealing without dice: any worsening below a shrinking limit is accepted.",
        (Param("limit", "First limit", 0.05, 0.001, 0.5, log=True),))
def threshold_accepting(problem, run, limit=0.05):
    x = problem.random(run.rng)
    cost = run.evaluate(x)  # pays one unit, remembers the best, ends the run when the budget is gone
    scale = abs(cost)
    while True:
        y = problem.neighbour(x, run.rng, 0.2)
        c = run.evaluate(y)
        if c - cost < limit * scale * math.exp(-6 * run.progress):
            x, cost = y, c
        run.frame(x, cost, "accepting small losses")  # most frames are dropped, so call it freely


report = compare(load("italy"), ["threshold", "annealing", "two_opt"])
print(report.table())
report.save_html("own_method.html")
