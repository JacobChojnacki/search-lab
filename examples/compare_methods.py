"""Three problems, a handful of methods each, one replay page per problem."""
from pathlib import Path

from zto.lab import Landscape, Maze, compare, load

here = Path(__file__).parent

# 1. Your own maze from a text file. Every cell looked at costs one unit of effort.
maze = load(here / "problems" / "my_maze.txt")
report = compare(maze, ["gradient", "potential", "astar", "q_learning"])
print(report.table(), "\n")
report.save_html("maze.html")

# 2. Your own function, typed as a formula.
surface = Landscape(expr="sin(3*x) * cos(3*y) + 0.1*(x**2 + y**2)", bounds=(-4, 4), start=(3, 3))
report = compare(surface, ["gradient", "adam", "annealing", "cma_es"], budget=2000)
print(report.table(), "\n")
report.save_html("surface.html")

# 3. The same maze from a 0/1 grid, for example a NumPy array.
grid = [[1, 1, 1, 1, 1], [1, 0, 0, 0, 1], [1, 1, 1, 0, 1], [1, 0, 0, 0, 1], [1, 1, 1, 1, 1]]
print(compare(Maze.from_matrix(grid, start=(1, 1), exit=(3, 1)), ["astar", "dfs"]).table())
