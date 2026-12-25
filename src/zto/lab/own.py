"""Your own method: a few lines of Python that search the same problems, at the same price, as the built-in ones.

    def search(world, stride=0.1):
        x = world.start
        while True:
            ...
            world.cost(x)

`world` is all the code gets. It charges for every look, records the frames for the player, and ends the search when the
budget is spent, so the function may loop for ever. Extra arguments with a number as default become sliders.
"""
from __future__ import annotations

import inspect
import math
import random
import sys
import time

from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path as File

from zto.lab.core import BudgetExhausted, Method, Param
from zto.lab.maze import Path
from zto.lab.methods.optimizers import measure, newton_schulz

NAME, SECONDS, PRINTED = "<your method>", 10, 4000


class Stop(BaseException):
    """Ends a search from inside `world`. Not an Exception, so that an `except Exception` in the code lets it through."""


class OutOfTime(BaseException):
    pass


class World:
    """What every method may use, on every problem."""

    def __init__(self, problem, run):
        self._problem, self._run, self._note, self._crowd, self._slope = problem, run, "", False, None
        self._watch = None
        self.rng = run.rng

    @property
    def left(self) -> int:
        return self._run.budget - self._run.used

    @property
    def progress(self) -> float:
        return self._run.progress

    @property
    def start(self):
        if not hasattr(self, "_start"):
            self._start = self._first()
        return self._start[:] if isinstance(self._start, list) else self._start

    def _first(self):
        return self.random()

    def random(self):
        return self._problem.random(self.rng)

    def neighbour(self, x, size=0.3):
        return self._problem.neighbour(self._check(x), self.rng, min(1.0, max(1e-6, size)))

    def mix(self, a, b):
        return self._problem.crossover(self._check(a), self._check(b), self.rng)

    def cost(self, x) -> float:
        x = self._check(x)
        cost = self._pay(lambda: self._run.evaluate(x))
        if not self._crowd:
            self._run.frame(x, cost, self._note, g=self._slope)
            self._slope = None
        return cost

    def show(self, group):
        """Draw a whole group of solutions instead of the last one looked at."""
        self._crowd = True
        if self._run.due and group:
            group = [self._check(x) for x in group]
            points = [self._problem.sketch(x) for x in group] if self._problem.continuous else None
            best = self._run.best
            self._run.frame(group[0] if best is None else best, None if best is None else self._run.best_cost, self._note, p=points)

    def say(self, text):
        self._note = str(text)[:120]

    def _pay(self, act):
        """Do something that costs effort. The meter limits it, so the clock on the code stands still meanwhile."""
        began = time.monotonic()
        try:
            return act()
        except BudgetExhausted:
            raise Stop("budget spent") from None
        finally:
            if self._watch:
                self._watch.end += time.monotonic() - began

    def _check(self, x):
        raise NotImplementedError


class Smooth(World):
    """Surfaces and flights: a solution is a list of numbers."""

    def __init__(self, problem, run):
        super().__init__(problem, run)
        self.size, self.dim = problem.span, problem.dim

    def _first(self):
        return list(self._problem.start)

    def _check(self, x):
        return self._problem.clip(self._check_numbers(x))

    def _check_numbers(self, x):
        try:
            x = [float(v) for v in x]
        except (TypeError, ValueError):
            raise ValueError(f"a solution here is a list of {self.dim} numbers, not {_say(x)}") from None
        if len(x) != self.dim:
            raise ValueError(f"a solution here is a list of {self.dim} numbers, not {len(x)}")
        if not all(map(math.isfinite, x)):
            raise ValueError(f"the solution holds something that is not a finite number: {_say(x)}")
        return x

    def clip(self, x):
        return self._check(x)

    def slope(self, x):
        x = self._check(x)
        self._pay(lambda: self._run.spend(self._problem.gradient_effort))
        g = self._problem.gradient(x)
        length = math.hypot(*g) or 1
        self._slope = [round(-v / length, 3) for v in g[:2]]
        return list(g)


class Weights(World):
    """Training a network: a solution is the list of its weights."""

    def __init__(self, problem, run):
        super().__init__(problem, run)
        self.dim, self.examples = problem.dim, len(problem.points)
        self._queue, self._before = [], None

    def _first(self):
        return self._problem.begin(self._run.seed)

    _check = Smooth._check_numbers

    def slope(self, x, batch=16):
        """Backpropagation on the next few points. They come in random order, and every point once per epoch."""
        x, n = self._check(x), self.examples
        batch = max(1, min(int(batch), n))
        if len(self._queue) < batch:
            self._queue = self.rng.sample(range(n), n)
        chosen, self._queue = self._queue[:batch], self._queue[batch:]
        if self._run.due:
            move = self._before and [a - b for a, b in zip(x, self._before)]
            measure(self._problem, self._run, x, self.start, move, self._note)
        self._before = x
        self._pay(lambda: self._run.spend(batch))
        return self._problem.gradient(x, chosen)[0]

    def matrices(self, w):
        """The weights layer by layer, as matrices: a row per neuron, a column per input, the bias in the last column."""
        return [[row[:] for row in table] for table in self._problem._layers(self._check(w))]

    def flat(self, layers):
        """Matrices in the shape `matrices` gives, back to one list of weights."""
        try:
            w = [float(v) for table in layers for row in table for v in row]
        except TypeError:
            raise ValueError("flat() needs a list of matrices, as matrices() gives") from None
        if len(w) != self.dim:
            raise ValueError(f"the matrices hold {len(w)} numbers, the network has {self.dim} weights")
        return w

    def orthogonalize(self, m):
        """Muon's five Newton-Schulz steps: the matrix with every singular value close to 1. Free of charge."""
        try:
            m = [[float(v) for v in row] for row in m]
        except TypeError:
            raise ValueError("orthogonalize() needs a matrix: a list of rows of numbers") from None
        if not m or len({len(row) for row in m}) != 1 or not m[0]:
            raise ValueError("orthogonalize() needs a matrix whose rows are all as long")
        return newton_schulz(m)


class Places(World):
    """Round trips and harvests: a solution is an order of places, numbered from 0."""

    def __init__(self, problem, run):
        super().__init__(problem, run)
        self.size = problem.size
        self.points = [tuple(p) for p in problem.points]
        if problem.kind == "harvest":
            self.values, self.base, self.battery = list(problem.values), problem.origin, problem.range_limit

    def _check(self, x):
        try:
            order = [int(v) for v in x]
        except (TypeError, ValueError):
            raise ValueError(f"a solution here is a list of places, not {_say(x)}") from None
        whole, known = self._problem.kind == "tsp", set(order)
        if len(known) < len(order) or not known <= set(range(self.size)) or (whole and len(order) < self.size):
            rule = f"every place from 0 to {self.size - 1} exactly once" if whole else f"places from 0 to {self.size - 1}, none of them twice"
            raise ValueError(f"an order needs {rule}, not {_say(x)}")
        return order

    def distance(self, a, b) -> float:
        self._pay(lambda: self._run.spend(1))
        return self._problem.d[a][b]


class Corridors(World):
    """Mazes. Either look at cells one by one and hand in a path, or treat a list of turns as the solution."""

    def __init__(self, problem, run):
        super().__init__(problem, run)
        self.exit = problem.exit
        self._came, self._fresh, self._waiting = {problem.start: None}, [], {problem.start: None}

    def _first(self):
        return self._problem.start

    def _check(self, x):
        if not isinstance(x, (list, tuple)) or not all(isinstance(v, int) for v in x):
            raise ValueError(f"cost() in a maze needs a list of turns such as random() gives, not {_say(x)}")
        return list(x)

    def _known(self, cell):
        if cell not in self._came:
            raise ValueError(f"cell {_say(cell)} has not been reached yet: look() has to return it first")

    def look(self, cell) -> list:
        self._known(cell)
        self._pay(lambda: self._run.spend(1))
        self._fresh.append(cell)
        self._waiting.pop(cell, None)
        near = self._problem.next[cell]
        for other in near:
            if other not in self._came:
                self._came[other], self._waiting[other] = cell, None
        if self._run.due:
            self._run.frame(self._trace(self._came, cell), None, self._note, s=self._fresh, f=list(self._waiting))
            self._fresh = []
        return list(near)

    def price(self, cell) -> int:
        self._known(cell)
        return self._problem.price[cell]

    def blocks(self, cell) -> int:
        self._known(cell)
        return self._problem.blocks(cell)

    def _trace(self, came, cell):
        path = Path()
        while cell is not None and len(path) <= len(self._problem.price):
            path.append(cell)
            cell = came.get(cell)
        path.reverse()
        return path

    def finish(self, path):
        """Hand in a path as a list of cells, or a dict that says for each cell where you came from."""
        path = self._trace(path, self.exit) if isinstance(path, dict) else Path(path)
        for cell in path:
            self._known(cell)
        if not path or path[0] != self._problem.start or path[-1] != self.exit:
            raise ValueError("the path has to lead from the start to the exit")
        if any(b not in self._problem.next[a] for a, b in zip(path, path[1:])):
            raise ValueError("the path jumps between cells that are not next to each other")
        cost = self._problem.path_cost(path)
        self._run.offer(path, cost)
        self._run.frame(path, cost, "handed in a path", force=True, s=self._fresh, f=[])
        raise Stop("handed in a path to the exit")


WORLDS = {"landscape": Smooth, "network": Weights, "flight": Smooth, "tsp": Places, "harvest": Places, "maze": Corridors}


def _say(x) -> str:
    text = repr(x)
    return text if len(text) < 60 else text[:57] + "..."


# ---- running code that may be wrong ----


class _Enough(BaseException):
    pass


def _every_turn() -> bool:
    """Does this Python report a line on every turn of `while True: pass`? Python 3.10 does not, so there the clock has
    to be checked on single instructions. The probe itself is stopped by counting instructions."""
    seen, probe = {"line": 0, "opcode": 0}, "<probe>"

    def count(frame, event, arg):
        if frame.f_code.co_filename != probe:
            return None
        frame.f_trace_opcodes = True
        if event in seen:
            seen[event] += 1
            if seen["opcode"] > 200:
                raise _Enough
        return count

    before = sys.gettrace()
    sys.settrace(count)
    try:
        exec(compile("while True: pass", probe, "exec"), {})
    except _Enough:
        pass
    finally:
        sys.settrace(before)
    return seen["line"] >= 20


class _Watch:
    """Stops code that runs too long, even `while True: pass`, by checking the clock on each of its lines."""

    lines = _every_turn()

    def __init__(self, seconds):
        self.end, self.ticks = time.monotonic() + seconds, 0

    def _line(self, frame, event, arg):
        self.ticks += 1
        if (self.lines or self.ticks % 512 == 0) and time.monotonic() > self.end:
            raise OutOfTime
        return self._line

    def _enter_frame(self, frame, event, arg):
        if frame.f_code.co_filename != NAME:
            return None
        if not self.lines:
            frame.f_trace_opcodes = True
        return self._line

    def __enter__(self):
        self.before = sys.gettrace()
        sys.settrace(self._enter_frame)
        return self

    def __exit__(self, *_):
        sys.settrace(self.before)


def _explain(error) -> ValueError:
    """The message a beginner needs: which line, and what is wrong there."""
    if isinstance(error, SyntaxError) and error.filename == NAME:
        return ValueError(f"Line {error.lineno}: {error.msg}")
    line, trace = None, error.__traceback__
    while trace:
        if trace.tb_frame.f_code.co_filename == NAME:
            line = trace.tb_lineno
        trace = trace.tb_next
    kind = "" if type(error) is ValueError else f"{type(error).__name__}: "
    more = ". Ready to use are math, random, heapq, itertools, functools and collections" if isinstance(error, ModuleNotFoundError) else ""
    return ValueError((f"Line {line}: " if line else "") + kind + (str(error) or "stopped") + more)


def build(source: str) -> Method:
    """Turn the text of a method into a Method. The text has to define `search(world)`."""
    if len(source) > 50_000:
        raise ValueError("the code is too long")
    printed: list[str] = []

    def note(*values, sep=" ", end="\n", **_):
        if sum(map(len, printed)) < PRINTED:
            printed.append(sep.join(map(str, values))[:PRINTED] + end)

    space = {"__name__": "your_method", "print": note}
    try:
        with _Watch(SECONDS):
            exec(compile(source, NAME, "exec", dont_inherit=True), space)
    except OutOfTime:
        raise ValueError(f"the code outside search() was still running after {SECONDS} seconds") from None
    except KeyboardInterrupt:
        raise
    except BaseException as error:
        raise _explain(error) from None
    search = space.get("search")
    if not inspect.isfunction(search):
        raise ValueError("the code has to define a function: def search(world):")
    return replace(wrap(search, SECONDS, printed), title="My method")


def wrap(search, seconds=None, printed=None) -> Method:
    """Make a Method of a plain function `search(world, ...)`."""
    names = list(inspect.signature(search).parameters.values())
    if not names:
        raise ValueError("search needs one argument, the world: def search(world):")
    params = []
    for p in names[1:]:
        v = p.default
        if v is p.empty:
            if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY):
                raise ValueError(f"give {p.name} a default value, such as {p.name}=1")
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            low = max(1, v // 10) if isinstance(v, int) else v / 10
            params.append(Param(p.name, p.name.replace("_", " ").capitalize(), v, low, max(v * 10, low + 1), log=True, integer=isinstance(v, int)))

    def fn(problem, run, **settings):
        world, state = WORLDS[problem.kind](problem, run), random.getstate()
        random.seed(run.seed)  # so that `import random` gives the same run for the same seed too
        try:
            with _Watch(seconds) if seconds else nullcontext() as world._watch:
                answer = search(world, **settings)
            reason = answer if isinstance(answer, str) and answer else "search() returned"
        except Stop as stop:
            reason = str(stop)
        except OutOfTime:
            if not run.frames:
                raise ValueError(f"still running after {seconds} seconds without a single look. Is there a loop that never calls world?") from None
            reason = f"stopped after {seconds} seconds of computing"
        except KeyboardInterrupt:
            raise
        except BaseException as error:
            if seconds is None:
                raise  # a function from your own file: let Python show the full story
            raise _explain(error) from None
        finally:
            random.setstate(state)
        if not run.frames:
            raise ValueError("search() ended without looking at anything. Call world.cost(x) to score a solution")
        return reason

    fn.printed = printed if printed is not None else []
    lines = (inspect.getdoc(search) or "Your own code.").split("\n")
    return Method("own", search.__name__, "your own", tuple(WORLDS), lines[0][:160], fn, tuple(params))


def from_file(path) -> Method:
    path = File(path)
    if not path.is_file():
        raise ValueError(f"no such file: {path}")
    return replace(build(path.read_text(encoding="utf-8")), title=path.stem.replace("_", " "))
