"""Grid mazes: walls, floor, slow terrain, one start and one exit."""
from __future__ import annotations

import heapq
import math
import random

from zto.lab.core import Problem

WALL, MUD, MUD_COST = "#", "~", 5
LEVELS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


class Path(list):
    """An explicit walk, cell by cell. (A plain list of numbers is a set of turning instructions, see `Maze.walk`.)"""


class Maze(Problem):
    """Text format: `#` wall, space or `.` floor, `~` mud (costs 5), `S` start, `E` exit."""

    kind = "maze"
    unit = "cells examined"
    cost_label = "path cost"
    budget = 40000
    best_method = "astar"

    def __init__(self, text, title="Your maze", hint=""):
        rows = [line.rstrip("\r") for line in text.strip("\n").split("\n")]
        self.width, self.height = max(map(len, rows), default=0), len(rows)
        if self.width * self.height > 6000:
            raise ValueError("the maze is too large: keep it under 6000 cells")
        self.rows = [row.ljust(self.width, WALL) for row in rows]
        self.title, self.hint = title, hint
        flat = "".join(self.rows).upper().replace("G", "E")
        unknown = set(flat) - set("# .~SE")
        if unknown:
            raise ValueError(f"unknown maze characters: {' '.join(sorted(unknown))}. Use # . ~ S E")
        if flat.count("S") != 1 or flat.count("E") != 1:
            raise ValueError("the maze needs exactly one start S and one exit E")
        self.start, self.exit = flat.index("S"), flat.index("E")
        self.price = [math.inf if c == WALL else MUD_COST if c == MUD else 1 for c in flat]
        self.open = [i for i, p in enumerate(self.price) if p < math.inf]
        self.next = {i: self._around(i) for i in self.open}
        self.to_exit = self._distances(self.exit)  # true cost to the exit: used for scoring only, no method sees it
        self.genes = 4 * (self.width + self.height)

    @classmethod
    def from_matrix(cls, grid, start, exit, **kw):
        """From a 0/1 grid (1 = wall) such as a NumPy array, with (row, column) for start and exit."""
        rows = [["#" if v else "." for v in row] for row in grid]
        rows[start[0]][start[1]], rows[exit[0]][exit[1]] = "S", "E"
        return cls("\n".join("".join(row) for row in rows), **kw)

    def _around(self, i):
        x, y, w = i % self.width, i // self.width, self.width
        near = ((x + 1 < w, i + 1), (y + 1 < self.height, i + w), (x > 0, i - 1), (y > 0, i - w))
        return [j for inside, j in near if inside and self.price[j] < math.inf]

    def _distances(self, source):
        dist, heap = {source: 0}, [(0, source)]
        while heap:
            d, i = heapq.heappop(heap)
            if d > dist[i]:
                continue
            for j in self.next[i]:
                step = d + self.price[i]  # walking j -> i pays for entering i
                if step < dist.get(j, math.inf):
                    dist[j] = step
                    heapq.heappush(heap, (step, j))
        return dist

    def straight(self, i):
        """Straight-line distance to the exit: all that a method without a map can feel."""
        w = self.width
        return math.hypot(i % w - self.exit % w, i // w - self.exit // w)

    def blocks(self, i):
        """Horizontal plus vertical steps to the exit. Never overestimates, so A* stays exact."""
        w = self.width
        return abs(i % w - self.exit % w) + abs(i // w - self.exit // w)

    # ---- the same maze for generic methods: a list of turns, one used at every fork ----
    def walk(self, turns):
        here, path, seen, k = self.start, Path([self.start]), {self.start}, 0
        while here != self.exit:
            ways = [j for j in self.next[here] if j not in seen]
            if not ways:
                break  # dead end
            if len(ways) > 1:
                if k == len(turns):
                    break
                here = ways[turns[k] % len(ways)]
                k += 1
            else:
                here = ways[0]
            path.append(here)
            seen.add(here)
        self._last = (turns, path)
        return path

    def _path(self, x):
        if isinstance(x, Path):
            return x
        last = getattr(self, "_last", None)
        return last[1] if last and last[0] is x else self.walk(x)

    def random(self, rng):
        return [rng.randrange(12) for _ in range(self.genes)]

    def neighbour(self, x, rng, size=0.3):
        y = x[:]
        for _ in range(rng.randint(1, 3)):
            y[int(len(y) * rng.random() ** 2)] = rng.randrange(12)  # early turns matter most
        return y

    def crossover(self, a, b, rng):
        cut = rng.randrange(1, len(a))
        return a[:cut] + b[cut:]

    def effort(self, x):
        return len(self._path(x))

    def path_cost(self, path):
        return sum(self.price[i] for i in path[1:])

    def cost(self, x):
        path = self._path(x)
        if path[-1] == self.exit:
            return self.path_cost(path)
        return 10 * len(self.open) + 10 * self.straight(path[-1])  # any way out beats every failure

    # ---- reporting ----
    def reference(self):
        return self.to_exit.get(self.start, math.inf)

    def target(self):
        return self.to_exit.get(self.start, -math.inf)  # nothing counts as solved when there is no way out

    def score(self, cost):
        if cost >= 10 * len(self.open):
            return "No way out"
        extra = 100 * (cost / self.reference() - 1)
        return f"{cost:.0f} (+{extra:.0f}%)" if extra > 0 else f"{cost:.0f} (shortest)"

    def locate(self, x, cost):
        here = self._path(x)[-1]
        return (self.to_exit[here], self.straight(here)) if here in self.to_exit else None

    def view(self, x):
        return list(self._path(x))

    def levels(self, values: dict):
        """A value per cell as one character per cell, for drawing a field."""
        top = max(values.values(), default=0) or 1
        return "".join(LEVELS[int(61 * max(0, values[i]) / top)] if i in values else "-" for i in range(len(self.price)))

    def spec(self):
        return {"kind": self.kind, "title": self.title, "hint": self.hint, "text": "\n".join(self.rows)}

    def describe(self):
        return {**super().describe(), "title": self.title, "hint": self.hint, "width": self.width, "height": self.height,
                "start": self.start, "exit": self.exit, "solvable": self.start in self.to_exit, "spec": self.spec()}


# ---- generators ----


def carve(width=31, height=21, loops=0.08, mud=0.0, seed=0, title="Random maze", hint=""):
    """Recursive backtracking, then knock out a share of the inner walls so that several routes exist."""
    rng = random.Random(seed)
    width, height = max(7, width) | 1, max(7, height) | 1
    grid = [["#"] * width for _ in range(height)]
    stack = [(1, 1)]
    grid[1][1] = "."
    while stack:
        x, y = stack[-1]
        ways = [(dx, dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                if 0 < x + dx < width and 0 < y + dy < height and grid[y + dy][x + dx] == "#"]
        if not ways:
            stack.pop()
            continue
        dx, dy = rng.choice(ways)
        grid[y + dy // 2][x + dx // 2] = grid[y + dy][x + dx] = "."
        stack.append((x + dx, y + dy))
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            if grid[y][x] == "#" and (x + y) % 2 and rng.random() < loops:
                grid[y][x] = "."
            elif grid[y][x] == "." and rng.random() < mud:
                grid[y][x] = MUD
    grid[1][1], grid[height - 2][width - 2] = "S", "E"
    return Maze("\n".join(map("".join, grid)), title, hint)


def trap(title="The trap", hint="The exit is right behind the wall. Whoever only looks at the distance walks into the pocket."):
    """A pocket that opens towards the start and closes towards the exit."""
    width, height = 27, 17
    grid = [["#" if x in (0, width - 1) or y in (0, height - 1) else "." for x in range(width)] for y in range(height)]
    for x in range(8, 20):
        grid[3][x] = grid[13][x] = "#"
    for y in range(3, 14):
        grid[y][19] = "#"
    grid[8][3], grid[8][23] = "S", "E"
    return Maze("\n".join(map("".join, grid)), title, hint)


def swamp(title="The swamp", hint="Mud costs five times as much as floor: the path with the fewest steps is not the cheapest."):
    width, height = 27, 17
    grid = [["#" if x in (0, width - 1) or y in (0, height - 1) else "." for x in range(width)] for y in range(height)]
    for y in range(2, 14):
        for x in range(8, 19):
            grid[y][x] = MUD
    for y in range(5, 12):
        grid[y][13] = "#"
    grid[8][3], grid[8][23] = "S", "E"
    return Maze("\n".join(map("".join, grid)), title, hint)
