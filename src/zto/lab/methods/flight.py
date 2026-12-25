"""Searches that look at points in space. Checking 48 points costs as much as scoring one whole path."""
from __future__ import annotations

import heapq
import math
import random

from zto.lab.core import BudgetExhausted, Param, Run, method
from zto.lab.flight import CEILING, FLOOR, SAMPLES, SIZE, Polyline
from zto.lab.methods.gradient import quasi_newton

SPACE = ("flight",)


class Scanner:
    """Counts looked-at points and charges the meter one evaluation per 48 of them."""

    def __init__(self, problem, run):
        self.problem, self.run, self.points = problem, run, 0

    def free(self, p) -> bool:
        self.points += 1
        if self.points == SAMPLES:
            self.points = 0
            self.run.spend(1)
        return self.problem.gap(p)[0] >= 0.5 * self.problem.clearance

    def clear(self, p, q, step=1.5) -> bool:
        """Is the straight flight from p to q free?"""
        n = max(1, math.ceil(math.dist(p, q) / step))
        return all(self.free([a + (b - a) * k / n for a, b in zip(p, q)]) for k in range(1, n + 1))

    def shorten(self, path) -> Polyline:
        """Pull the string tight: from each corner fly straight to the furthest corner in sight."""
        tight, k = Polyline([path[0]]), 0
        while k < len(path) - 1:
            j = len(path) - 1
            while j > k + 1 and not self.clear(path[k], path[j]):
                j -= 1
            tight.append(path[j])
            k = j
        return tight


def _length(p, q, climbing):
    return math.dist(p, q) + climbing * max(0.0, q[2] - p[2])


@method("astar", "A* on a grid", "systematic", SPACE,
        "Fill the air with cubes and search them like a maze, with a compass. Thorough, and it pays for every cube.",
        (Param("cell", "Cube size", 4, 3, 10),))
def a_star(problem, run, cell=4.0):
    look = Scanner(problem, run)
    path = grid_search(problem, look, cell, run)
    if path is None:
        return "every reachable cube seen: there is no way through on this grid"
    path = look.shorten(path)
    run.frame(path, run.evaluate(path), "found a way and pulled it tight", force=True)
    return "found the best way on the grid, then pulled it tight"


def grid_search(problem, look, cell, run=None):
    n, floors = int(SIZE / cell), int((CEILING - FLOOR) / cell)
    centre = lambda c: [(c[0] + 0.5) * cell, (c[1] + 0.5) * cell, FLOOR + (c[2] + 0.5) * cell]  # noqa: E731
    at = lambda p: tuple(min(m - 1, max(0, int(v / cell))) for v, m in zip((p[0], p[1], p[2] - FLOOR), (n, n, floors)))  # noqa: E731
    first, last = at(problem.a), at(problem.b)
    moves = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if i or j or k]
    paid, parent, done, known, fresh = {first: 0.0}, {first: None}, set(), {first: True, last: True}, []
    heap = [(0.0, first)]
    while heap:
        _, here = heapq.heappop(heap)
        if here in done:
            continue
        done.add(here)
        fresh.append([round(v, 1) for v in centre(here)])
        if run and run.due:
            run.frame(Polyline(_trace(parent, here, centre, problem)), None, "opening the cube with the best outlook", v=fresh, cube=cell)
            fresh = []
        if here == last:
            return [*_trace(parent, here, centre, problem)[:-1], problem.b]
        p = centre(here)
        for i, j, k in moves:
            there = (here[0] + i, here[1] + j, here[2] + k)
            if not (0 <= there[0] < n and 0 <= there[1] < n and 0 <= there[2] < floors) or there in done:
                continue
            q = centre(there)
            if there not in known:
                known[there] = look.free(q)
            if not known[there]:
                continue
            cost = paid[here] + _length(p, q, problem.climbing)
            if cost < paid.get(there, math.inf) and look.clear(p, q, cell / 2):
                paid[there], parent[there] = cost, here
                heapq.heappush(heap, (cost + _length(q, problem.b, problem.climbing), there))
    return None


def _trace(parent, cell, centre, problem):
    path = []
    while cell is not None:
        path.append(centre(cell))
        cell = parent[cell]
    path[-1] = problem.a
    path.reverse()
    return path


class Tree:
    """RRT*: throw a dart, grow the nearest branch towards it, then rewire neighbours that got a shorter way home."""

    def __init__(self, problem, run, reach):
        self.problem, self.run, self.look, self.reach = problem, run, Scanner(problem, run), reach
        self.nodes, self.parent, self.paid, self.kids = [list(problem.a)], [None], [0.0], [set()]
        self.goal, self.news = None, []

    def grow(self):
        problem, rng = self.problem, self.run.rng
        dart = problem.b if rng.random() < 0.08 else [rng.uniform(0, SIZE), rng.uniform(0, SIZE), rng.uniform(FLOOR, CEILING)]
        gaps = [(p[0] - dart[0]) ** 2 + (p[1] - dart[1]) ** 2 + (p[2] - dart[2]) ** 2 for p in self.nodes]
        near = gaps.index(min(gaps))
        far = math.sqrt(gaps[near])
        if far < 1e-9:
            return
        t = min(1.0, self.reach / far)
        new = [a + t * (b - a) for a, b in zip(self.nodes[near], dart)]
        if not self.look.clear(self.nodes[near], new):
            return
        i = len(self.nodes)
        circle = sorted((math.dist(p, new), k) for k, p in enumerate(self.nodes) if abs(p[0] - new[0]) < 1.6 * self.reach)
        circle = [k for d, k in circle if d < 1.6 * self.reach][:8]
        cost, best = min((self.paid[k] + _length(self.nodes[k], new, problem.climbing), k) for k in {near, *circle})
        if best != near and not self.look.clear(self.nodes[best], new):
            cost, best = self.paid[near] + _length(self.nodes[near], new, problem.climbing), near
        self.nodes.append(new)
        self.parent.append(best)
        self.paid.append(cost)
        self.kids.append(set())
        self.kids[best].add(i)
        self.news.append([i, best, *(round(v, 1) for v in new)])
        for k in circle:
            shorter = cost + _length(new, self.nodes[k], problem.climbing)
            if k != best and shorter < self.paid[k] - 1e-9 and self.look.clear(new, self.nodes[k]):
                self.kids[self.parent[k]].discard(k)
                self.parent[k] = i
                self.kids[i].add(k)
                self.news.append([k, i])
                self._discount(k, self.paid[k] - shorter)
        if math.dist(new, problem.b) < 1e-6:
            self.goal = i

    def _discount(self, root, saved):
        stack = [root]
        while stack:
            k = stack.pop()
            self.paid[k] -= saved
            stack += self.kids[k]

    def path(self, k) -> Polyline:
        out = Polyline()
        while k is not None:
            out.append(self.nodes[k])
            k = self.parent[k]
        out.reverse()
        return out

    def show(self, note):
        if self.run.due:
            self.run.frame(self.path(self.goal if self.goal is not None else len(self.nodes) - 1), None, note, tr=self.news)
            self.news = []


REACH = Param("reach", "Branch length", 9, 3, 25)


@method("tree", "Random tree (RRT*)", "tree", SPACE,
        "A vine that grows towards random darts until it touches the goal, then keeps tidying its branches.", (REACH,), max_effort=300)
def random_tree(problem, run, reach=9.0):
    tree, last = Tree(problem, run, reach), None
    while True:
        tree.grow()
        if tree.goal is not None and tree.paid[tree.goal] != last:
            last = tree.paid[tree.goal]
            path = tree.path(tree.goal)
            run.evaluate(path)
        tree.show(f"{len(tree.nodes)} branches, " + ("still looking for the goal" if tree.goal is None else f"best way {last:.0f} m"))


@method("tree_polish", "Tree, then gradient", "tree", SPACE,
        "The vine finds the right gap, the ball in honey rounds the corners: each does what the other cannot.", (REACH,))
def tree_polish(problem, run, reach=9.0):
    """How real drones plan: a global search for the way through, a gradient method for the last metres."""
    rounds = 0
    while True:
        rounds += 1
        tree = Tree(problem, run, reach)
        while tree.goal is None:
            tree.grow()
            tree.show(f"round {rounds}: growing, {len(tree.nodes)} branches")
        path = tree.look.shorten(tree.path(tree.goal))
        run.frame(path, run.evaluate(path), f"round {rounds}: the tree is through", force=True, tr=tree.news)
        quasi_newton(problem, run, problem.fit(path), f"round {rounds}: polishing, ", patience=1e-4)
        run.frame(run.best, run.best_cost, f"round {rounds}: polished", force=True, tr=[])


def plan_reference(problem, rounds=4, budget=6000):
    """A good path outside any budget: grid search and trees for the way through, BFGS for the shape."""
    problem._reference, problem._best_curve, problem._best = 1.0, problem.curve(problem.start), None  # not known yet
    run = Run(problem, budget, seed=5)
    run._next_frame = math.inf
    starts = [problem.start]
    path = grid_search(problem, Scanner(problem, Run(problem, 10**9)), 4.0)
    if path:
        starts.append(problem.fit(Scanner(problem, Run(problem, 10**9)).shorten(path)))
    rng = random.Random(5)
    starts += [problem.random(rng) for _ in range(rounds)]
    found = []
    for x in starts:
        one = Run(problem, budget // len(starts), seed=1)
        try:
            quasi_newton(problem, one, x, patience=1e-5)
        except BudgetExhausted:
            pass
        found.append((problem.collides(one.best), one.best_cost, one.best))
    try:
        polished = Run(problem, budget // 3, seed=2)
        tree_polish(problem, polished)
    except BudgetExhausted:
        if polished.best is not None and not isinstance(polished.best, Polyline):
            found.append((problem.collides(polished.best), polished.best_cost, polished.best))
    problem._reference = None
    return min(found, key=lambda item: item[:2])[2]
