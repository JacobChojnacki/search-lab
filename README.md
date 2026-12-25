# TSP and the search lab

Course code for the travelling salesman problem, plus a lab in which you can **watch** search methods work on the same
problem side by side: gradient descent, annealing, evolution, swarms, ants, reinforcement learning and graph search.

![Four methods in the trap maze](Images/search_lab.png)

## Quick start

```bash
uv venv && uv pip install -e .        # or: python -m venv .venv && .venv/bin/pip install -e .
uv run zto lab                        # the interactive lab, on your machine
uv run zto solve examples/problems/my_maze.txt -m gradient,astar,q_learning -o maze.html
uv run zto solve examples/problems/cities.csv          # x, y or name, x, y
uv run zto solve examples/problems/sites.csv           # x, y, value: collect resources on a limited battery
uv run zto solve "sin(3*x)*cos(3*y) + 0.1*(x^2+y^2)"   # any formula in x and y
uv run zto list                       # all methods and ready-made problems
```

A maze is a text file: `#` wall, `.` or space floor, `~` mud (costs 5), `S` start, `E` exit. From Python:

```python
from zto.lab import Maze, compare, load

report = compare(load("maze.txt"), ["gradient", "potential", "astar", "q_learning"])
print(report.table())
report.save_html("maze.html")                          # a self-contained replay, opens anywhere

Maze.from_matrix(grid, start=(0, 0), exit=(9, 9))      # 0/1 array, 1 = wall
```

## What there is to compare

| Problem | One unit of effort | Methods |
|---|---|---|
| Surface | one function evaluation (a gradient costs 4) | gradient descent, momentum, Adam, BFGS, annealing, hill climbing, genetic, particle swarm, CMA-ES, random |
| Maze | one cell examined | gradient descent on distance, descent on a potential, A*, Dijkstra, breadth-first, depth-first, greedy, Q-learning, ants, annealing, hill climbing, genetic, random |
| Round trip (TSP) | one tour or neighbour scored | elastic net, policy gradient, 2-opt, iterated local search, annealing, hill climbing, genetic, ants, nearest neighbour, random |
| Harvest | one trip scored | policy gradient, greedy, annealing, hill climbing, genetic, ants, random |

Gradient descent needs a slope, and tours or mazes have none. The lab shows three ways to give them one: relax the
solution (elastic net: a rubber band instead of a tour), change the landscape (a potential without false valleys in the
maze), or descend on the probabilities of choices instead of the choices themselves (policy gradient).

## What the averages say

From `examples/benchmark.py`, 20 seeds each:

* **Surfaces.** On smooth valleys BFGS always arrives. On the bumpy ones plain gradient descent, momentum and Adam reach
  the lowest point in 0 % of runs from random starts, the genetic algorithm in 80 to 100 %.
* **Dimensions.** On a narrow bowl CMA-ES needs 122 evaluations in 2 dimensions and momentum 626. In 64 dimensions it is
  3432 against 1966. The comparison charges 4 evaluations per gradient whatever the dimension, as with backpropagation.
* **Mazes.** A* examines 110 to 225 cells and is exact. Q-learning ends at the same path but uses its whole budget of
  40 000, because it has to discover the map by walking.
* **Harvest.** The greedy rule brings home 67 to 81 % of the best known value, the ants 98 to 100 %.

Reference values are exact for mazes, known surfaces and tours up to 11 cities. Otherwise they are the best solution
found by a long separate search, and are called "best known".

## How it is built

```
src/zto/lab/core.py        Problem, Method, Run: the effort meter and the frame recorder
src/zto/lab/landscape.py   surfaces and the formula parser
src/zto/lab/maze.py        mazes and maze generators
src/zto/lab/routes.py      round trips, harvest, reference solvers
src/zto/lab/methods/       one short function per method
src/zto/lab/api.py         load, solve, compare, and the JSON interface of the page
src/zto/lab/web/           the page: draw.js draws a frame, app.js does the rest
```

Problems and methods never see each other. They meet in a `Run`, which counts effort, remembers the best solution and
keeps a frame for every 2.5 % more effort. That is why annealing is written once and solves all four problems.
`examples/own_method.py` adds a new method in one function. Put it in `src/zto/lab/methods/` (and import it there) to have it in the lab.

The lab has no dependencies beyond Python. `scripts/build_site.py` builds a static version in which the same package runs
inside the browser. Tests: `uv pip install -e ".[test]" && uv run pytest`.

## Course code

`src/zto/rs_sa` and `src/zto/genetics` hold the original lab exercises, `notebooks/` the original results. Two defects were
fixed later, so rerunning the notebooks gives different (better) numbers for these methods than the saved outputs:

* random search changed the *start* tour in every iteration instead of the current one, so it could never get more than
  one move away from it;
* in the genetic algorithm crossover was called with probability 0, and the way back to the first city was not counted.

### Random Search

<ol>
<li>Determine the initial solution*</li>
<li>As long as the stopping criterion is not met, repeat the following steps:</li>
<ol>
<li>Generate a new solution by randomly swapping two cities in the current solution</li>
<li>If the new solution is better than the current solution, then replace the current solution with the new solution</li>
</ol>
<li>Write out the solution of x</li>
</ol>

* `The initial solution can be generated randomly or by using a deterministic algorithm.`
* `The stopping criterion can be different:` 
<ul>
<li>local minimum reached</li>
<li>calculation time exceeded</li>
<li>exceeded number of iterations since the last improvement</li>
<li>combination of more than one of the above</li>
</ul>

### Simulated Annealing

<ol>
<li>Determine the initial solution x and initial temperature t</li>
<li>Perform x_best <- x</lo>
<li>As long as the stopping criterion is not met, repeat the following steps:</li>
<ol>
<li>Draw a new solution x' from the neighborhood of x</li>
<li>If f(x') < f(x) then x <- x'. Otherwise, execute x <- x' with a probability equal to p(x, x', t). </li>
<li>If f(x) < f(x_best) then execute x_best <- x.</li>
<li>Update t according to the cooling scheme adopted.</li>
</ol>
<li>Write out the solution of x_best</li>
</ol>

* `p(x, x', t) = exp(-(f(x') - f(x))/t)`
#### Cooling schemes:
<ul>
<li>Linear: t <- t - c</li>
<li>Geometric: t <- t * c</li>
<li>Lundy-Mees (called logarithmic in the course): t <- t / (1 + c * t)</li>
</ul>
