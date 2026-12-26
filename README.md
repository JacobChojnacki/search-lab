# Search lab

**Four search methods, one problem, equal effort. Watch who finds the way.**

### [Open the live demo](https://jacobchojnacki.github.io/search-lab/)

Nothing to install: the Python solvers run right in your browser. The page has three parts: **Play** (a game against the
methods), **Optimizers** (where the training optimizers come from) and **Lab** (pick a terrain and race any methods on it).

[![A drone has to cross a walled city. Gradient descent and CMA-ES get stuck in the wall, A* and a random tree find the window](Images/flight.gif)](https://jacobchojnacki.github.io/search-lab/#flight)

A wall up to the ceiling, one small window. Gradient descent (A) pushes against the wall for ever. A\* (C) fills the air
with cubes until it leaks through. The winner (D) lets a random tree find the window and a gradient round the corners.

This is an interactive lab for optimization and search, from gradient descent to ant colonies, written in plain Python
with a 3D page on top. Draw your own maze, city or map, type your own function, and see what each method does with it. To run it on your own machine:

```bash
git clone https://github.com/JacobChojnacki/search-lab && cd search-lab
uv venv && uv pip install -e .
uv run zto lab
```

## First, play against it

[![You and gradient descent search the same map in the fog. The ball rolls into the first valley and stays there](Images/game.gif)](https://jacobchojnacki.github.io/search-lab/#game)

A map lies under fog. One click is one look, and with every look a real method takes one step next to you. Find the deepest
spot before your looks run out, then the fog lifts and you see what both of you missed. Five short levels, from a
single valley that gradient descent wins to a staircase where it cannot move at all, then random maps without end. No formulas needed,
and any map opens in the lab with one click.

## Six worlds

<table>
<tr>
<td width="50%"><img src="Images/surface.gif" alt="Gradient descent with four learning rates on the same valley"><br>
<b>Surface.</b> The same gradient descent with four learning rates: too timid, safe, rattling but fastest, exploding. Click anywhere to drop the ball there, or type your own formula.</td>
<td width="50%"><img src="Images/maze.gif" alt="Four methods in a maze with a pocket"><br>
<b>Maze.</b> The exit is right behind the wall. Whoever only looks at the distance walks into the pocket. Click to build and break walls.</td>
</tr>
<tr>
<td><img src="Images/tour.gif" alt="Elastic net, 2-opt, annealing and ants on forty cities"><br>
<b>Round trip.</b> The travelling salesman as a rubber band, a tangled string, a cooling metal and an ant colony.</td>
<td><img src="Images/harvest.gif" alt="Collecting resources on a limited battery"><br>
<b>Harvest.</b> Collect as much as the battery allows and get home. Taking the best value next costs a quarter of the harvest.</td>
</tr>
</table>

The last two are the **network** above and the **flight** at the top: six waypoints, 18 numbers, one smooth curve. Draw buildings from above, set their
height, and let the drones find a way.

## How networks learn

[![Four optimizers train the same small network. The sheet twists itself around a spiral, first with RMSprop and Adam, last with plain SGD](Images/network.gif)](https://jacobchojnacki.github.io/search-lab/#network)

The same network, the same first weights, the same examples in the same order. Only the rule that turns a gradient into a
step is different: SGD, momentum, Nesterov, Adagrad, RMSprop, Adam, NAdam, AdamW or Muon. The sheet is what the network answers,
the bars show how far the weights of each layer move per step. Backpropagation and all the rules are plain Python, Muon's matrix steps included, in
[`network.py`](src/zto/lab/network.py) and [`optimizers.py`](src/zto/lab/methods/optimizers.py).

* **Inputs out of scale:** one input is fifty times smaller. SGD never learns it in 20 runs, RMSprop always does.
* **A slope that fades:** four sigmoid layers. With SGD the first layer hardly moves, with Adam every layer does. And still
  momentum gets there in 13 of 20 runs and Adam in 9: equal strides are not everything.
* **Muon:** the only one that learns in all 20 runs on all five problems, with one rate for all of them.
* **Adam at four rates:** ten times too high, and the network learns nothing. The same goes for the other seven, almost without exception.

Draw your own points, change the layers, or write an optimizer yourself: SGD is three lines in the editor.

One rule is our own experiment, **noise-gated Muon**. Muon gives every direction of a layer's momentum the same length,
noise included; the gate measures the noise from the two halves of each batch and shrinks the directions buried in it to
an SGD step. It did not beat Muon here: on points that can be separated, the noise fades together with the gradient. Where
the classes overlap and the rate is three times too high, it ended at a loss of 0.26 instead of Muon's 0.31, but Muon at the
right rate reached 0.13.

## Medical data: what the loss does not tell you

Five problems in the Network world are built the way medical images go wrong. Each reports, on points the training never
sees, the **Dice** score and **recall** of the positive class, and a **calibration chart**: when the network says 90%, is it
right 90% of the time? The chart gives the calibration error (ECE) as it is and after temperature scaling.

* **Small lesion:** one point in 25 is positive, as with lesion voxels. A network that says "healthy" everywhere is 96% right.
  The held-out set has 1,000 points, 40 of them positive, and the panels say how many of the 40 were found.
  Under *Your problem* the loss can be cross-entropy, focal, Dice alone, or Dice + cross-entropy. Dice alone got stuck at
  "healthy everywhere" with all four optimizers here: its slope vanishes once the outputs saturate. Added to cross-entropy, as
  nnU-Net trains, it found the lesion, except with Adam at its default rate in three runs of four; at a third of the rate Adam
  found it every time.
* **Noisy labels:** 15% of the training labels are flipped. On clean held-out labels every optimizer was less sure than it should be
  (ECE about 0.12), and one temperature brought that down to 0.015 to 0.05.
* **Another scanner:** the held-out points are the same shapes, 35% larger and shifted. The training loss goes to about zero
  for everybody; the held-out loss ranged from 0.22 (SGD) to about 0.4 (Muon).
* **Real data:** 569 breast-cancer cases (Breast Cancer Wisconsin, Diagnostic), squeezed to two numbers with PCA; 169 held out.
* **Batch of 2, as in 3D MRI:** Adam with batch 2 stalled near a loss of 0.1 in half of the runs. Adding up the slopes of 8 such
  batches before each step trained exactly like a batch of 16, and clipping each slope to length 1 reached the bottom every time.

*Where do 8 runs disagree?* under a panel trains the same method from 8 other first weights and shades the map where their
answers differ: a cheap picture of what the network does not know.

The numbers in this README come from Python on a computer. The page runs the same code in the browser (Pyodide), where the
last digits of floating-point maths can differ, and a training that is on a knife edge (Adam with batch 2, say) can then end
differently. The claims above were checked over several seeds in both.

The data set is by W. Wolberg, O. Mangasarian, N. Street and W. Street, from the
[UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic)
(DOI [10.24432/C5DW2B](https://doi.org/10.24432/C5DW2B)), under CC BY 4.0. It is reduced to two principal components here.

## Where optimizers come from

The **Optimizers** tab starts from one idea: every optimizer answers three questions (which slope, which way, how far for each
weight) and then takes the same step, $w \leftarrow w - \eta\,D/S$, with a direction $D$ and a scale $S$. A side-by-side table
shows all fourteen filling in those two slots, and prints on one page. The family tree goes from gradient descent (1847) through
Adam, Shampoo, AdamW and Lion to Muon and Schedule-Free AdamW (2024). Each card says which problem of its parent it fixed, what
that costs, and which common belief about it is wrong.

Click one and it trains next to its parent as two balls rolling down a 3D hill, the real loss of that network over the flat slice
of its weights in which the two moved most. Before it plays, the card asks you to guess which one gets there first, and then says
whether you were right. The loss curve shows the middle half of 20 runs, not one lucky seed, and a second chart shows how touchy each
optimizer is about its learning rate. AdamW is shown where its gain is real: on thirty noisy points, where the loss on held-out points
(dashed) tells learning the shape from learning the points by heart.

Every rule is written as equations beside the Python that does each step, the change from the parent marked in both.
Every symbol is coloured the same way everywhere, in maths and in code (the slope $g$, the speed $m$, the size memory $s$,
the direction $D$, the scale $S$), and pointing at or tapping one opens a card: what it is, its name in the code, its size.
Under each equation, *Where does this come from?* opens a sheet that walks through the derivation one step at a time
(why the gradient points downhill, why momentum is a sum of old slopes, why Adam divides by $1-\beta^t$, why Muon's step
is $UV^\top$, why Shampoo uses fourth roots), with a picture to play with on the key step (the rate and the valley, the
memory of $\beta$, the bias correction over time, Newton-Schulz pushing singular values to 1, Nesterov braking before the
bottom, the memory Shampoo saves), a line to remember, and a question to check yourself. The Lab's methods have the same
sheets (why annealing accepts a worse step, why A* adds a guess, why ants let scent evaporate, why random search fails in
many directions), and there a letter's card gives its meaning for that method: in A*, $g$ is the price paid, not a slope. Answered questions come back in a small review deck after 1, 3, 7 and 21 days. The
side-by-side table says in words what each optimizer's $D$ and $S$ do, and what changed. That code runs
in the editor and trains exactly like the built-in optimizer. **Exercises** use that: start from SGD's code, turn it into Momentum,
press *Check*, and the page says whether your losses match Momentum's to nine digits or where they part. Momentum, RMSprop and Adam
also have one step to work out by hand. *Lecture mode* shows one card at a time in large type; the arrow keys walk the tree.
Every card has its own link, such as `#optimizers/adam`.

Every card also gives the optimizer as one line of PyTorch with a copy button, and how much memory it keeps per weight: for a
30-million-weight model such as a 3D U-Net, Adam's two numbers per weight are 240 MB on top of the weights. A **range test**
(Smith 2017) trains once while the rate grows ten-thousandfold and shows where the loss is lowest. The gradient-descent cards show
the **edge of stability** (Cohen et al. 2021): the steepest curvature of the loss climbs until it reaches 2 divided by the rate,
and goes no higher. Each card has five tabs (Overview, The rule, Practice, Learning rate, In PyTorch), each with its own link such as
`#optimizers/adam/rule`, and the page remembers which exercises you solved.

**In the lab too.** Under the four panels, *How they work* explains each method racing there, in every world: what it does, when it shines,
where it struggles, and its rule as equations with the Python that does each step beside them.

**Test it fairly.** In the Network editor, one button runs your optimizer on all five problems from the same five sets of
first weights and the same batches as the built-in ones, and puts it in the same table.

## Then beat them with your own

![A few lines of Python in the editor on the right, racing against gradient descent, annealing and CMA-ES on the left](Images/own_method.png)

Open *Your own method* in any of the six worlds, write a few lines of Python and press Run. Your code races against the
built-in methods on the same problem, for the same price: a look costs 1, a gradient costs 4, and the meter stops you when
the budget is gone.

```python
def search(world, step=0.3):          # a number as default becomes a slider
    x = world.random()
    cost = world.cost(x)
    while True:                       # the budget ends the loop
        y = world.neighbour(x, step)
        new = world.cost(y)
        if new < cost:
            x, cost = y, new
```

There are working examples to start from, a list of everything `world` can do, and errors that name the line. Everything runs in
your browser and stays there. The same function works from a file:

```bash
uv run zto solve ackley -m gradient,cma_es,examples/my_search.py
```

## What you can do with it

* **Share an experiment as a link:** *Copy link* puts the problem, the methods and their settings into the address. Every chart
  saves as PNG or SVG.
* **Turn all four panels at once** by dragging one. Scrub through time, step by step, at equal effort.
* **One-click experiments** set up a comparison and say what to look for: *Four learning rates*, *Stuck in the wall*,
  *Fewest steps or cheapest*, *Two tables, two rules*.
* **See the solution space:** one chart shows progress against effort, another where each method has been, by distance from
  the best known answer.
* **Bring your own problem**, in the page or from the command line:

```bash
uv run zto solve examples/problems/my_maze.txt -m gradient,astar,q_learning -o maze.html
uv run zto solve examples/problems/cities.csv          # x, y or name, x, y
uv run zto solve examples/problems/sites.csv           # x, y, value
uv run zto solve examples/problems/city.csv            # x, y, width, depth, height: a city to fly through
uv run zto solve "sin(3*x)*cos(3*y) + 0.1*(x^2+y^2)"   # any formula in x and y
uv run zto list                                        # all methods and ready-made problems
```

A maze is a text file: `#` wall, `.` or space floor, `~` mud (costs 5), `S` start, `E` exit. `-o` writes a replay that opens
anywhere, without Python. The same from code:

```python
from zto.lab import Maze, compare, load

report = compare(load("maze.txt"), ["gradient", "potential", "astar", "q_learning"])
print(report.table())
report.save_html("maze.html")

Maze.from_matrix(grid, start=(0, 0), exit=(9, 9))      # 0/1 array, 1 = wall
```

## What the averages say

One run of a random method proves nothing, so `examples/benchmark.py` repeats everything with 20 seeds.

| | Finding | Numbers |
|---|---|---|
| **Flight** | Search finds the way, the gradient shapes it | Tree, then gradient: 99 to 100 % of the best known quality in all three cities. Gradient descent alone: 0 %, 71 %, 0 % |
| **Surface** | On bumps the slope lies | Gradient descent, momentum and Adam reach the lowest point in 0 % of runs. BFGS started again and again: 75 to 100 %. Genetic algorithm: 80 to 100 % |
| **Network** | The rate matters more than the optimizer | On the spiral all ten reach a loss of 0.1 in 85 to 100 % of runs, SGD after 6000 examples, NAdam after 1600. With ten times the rate: 0 to 10 % |
| **Dimensions** | Gradients win when there are many | Evaluations to the bottom of a narrow bowl, CMA-ES against momentum: 122 to 626 in 2 dimensions, 3432 to 1966 in 64 |
| **Maze** | Knowing the map beats learning it | A\* examines 110 to 225 cells. Q-learning finds the same path with its whole budget of 40 000 |
| **Harvest** | Greed is expensive | Greedy rule: 67 to 81 % of the best known harvest. Ants: 98 to 100 % |

A gradient is charged as 4 evaluations in every dimension, as with backpropagation. Reference values are exact for mazes,
known surfaces and tours up to 11 cities. Otherwise they are the best solution of a long separate search, and are called
"best known".

## Gradient descent where there is no gradient

Tours and mazes have no slope. The lab shows four ways to get one:

| Idea | Method | Picture |
|---|---|---|
| Relax the solution | Elastic net (tours) | a rubber band instead of a list of cities |
| Change the landscape | Descent on a potential (mazes) | let a current settle, then roll down it: no false valleys are left |
| Descend on the odds | Policy gradient (tours, harvest) | the route has no derivative, the probability of each road does |
| Let a search choose the valley | Tree, then gradient (flight) | a vine finds the gap, a ball rounds the corners |

## How it is built

```
src/zto/lab/core.py        Problem, Method, Run: the effort meter and the frame recorder
src/zto/lab/landscape.py   surfaces and the formula parser
src/zto/lab/flight.py      3D flights: B-spline, distance to buildings, analytic gradient
src/zto/lab/network.py     a small neural network with backpropagation
src/zto/lab/maze.py        mazes and maze generators
src/zto/lab/routes.py      round trips, harvest, reference solvers
src/zto/lab/methods/       one short function per method
src/zto/lab/own.py         your own method: what it may use, what it pays, what it hears when it fails
src/zto/lab/game.py        the levels of the game
src/zto/lab/api.py         load, solve, compare, and the JSON interface of the page
src/zto/lab/web/           the page: gl.js draws in 3D, draw.js in 2D, app.js does the rest
```

Problems and methods never see each other. They meet in a `Run`, which counts effort, remembers the best solution and
keeps a frame for every 2.5 % more effort. That is why annealing is written once and solves all six problems, and why the
flight could use every gradient method without a change to any of them. `examples/own_method.py` adds a new method in one
function. Put it in `src/zto/lab/methods/` (and import it there) to have it in the lab.

The lab needs nothing beyond Python; the page ships with [three.js](https://threejs.org) (MIT). `scripts/build_site.py`
builds a static version in which the same package runs inside the browser through WebAssembly (one Python per spare
processor core, up to four, so the four panels train side by side), and
`.github/workflows/demo.yml` publishes it as the [live demo](https://jacobchojnacki.github.io/search-lab/) on every push to `main`. The animations above are
filmed from real runs by `scripts/film.py`. Tests: `uv pip install -e ".[test]" && uv run pytest`; the page itself is tested in a real browser with
`uv pip install -e ".[browser]" && uv run playwright install chromium && uv run pytest tests/test_browser.py`.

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
