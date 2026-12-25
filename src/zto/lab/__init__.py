"""Search lab: watch gradient descent, annealing, ants, evolution and graph search work on the same problem.

    from zto.lab import load, compare
    report = compare(load("maze.txt"), ["gradient", "astar", "q_learning"])
    print(report.table())
    report.save_html("maze.html")
"""
from zto.lab.api import Report, compare, load, methods_for, solve
from zto.lab.core import Method, Param, Problem, Run, method
from zto.lab.flight import Flight
from zto.lab.landscape import Landscape
from zto.lab.maze import Maze
from zto.lab.routes import Harvest, Tour

__all__ = ["Flight", "Harvest", "Landscape", "Maze", "Method", "Param", "Problem", "Report", "Run", "Tour", "compare", "load", "method",
           "methods_for", "solve"]
