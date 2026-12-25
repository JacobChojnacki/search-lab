"""Ways through a maze. Every cell looked at costs one unit of effort."""
from __future__ import annotations

import heapq

from collections import deque

from zto.lab.core import Param, method
from zto.lab.maze import Path

GRID = ("maze",)


class Explorer:
    """Bookkeeping shared by the searches: who discovered whom, and which cells are new since the last frame."""

    def __init__(self, maze, run):
        self.maze, self.run, self.fresh = maze, run, []
        self.parent = {maze.start: None}

    def trace(self, cell) -> Path:
        path = Path()
        while cell is not None:
            path.append(cell)
            cell = self.parent[cell]
        path.reverse()
        return path

    def examine(self, cell, note, front=()):
        self.run.spend(1)
        self.fresh.append(cell)
        if self.run.due:
            self.run.frame(self.trace(cell), None, note, s=self.fresh, f=list(front))
            self.fresh = []

    def give_up(self):
        self.run.frame(Path([self.maze.start]), None, "", force=True, s=self.fresh, f=[])
        return "every reachable cell seen: there is no way out"

    def finish(self, cell, reason):
        path = self.trace(cell)
        cost = self.maze.path_cost(path)
        self.run.offer(path, cost)
        self.run.frame(path, cost, reason, force=True, s=self.fresh, f=[])
        return reason


@method("bfs", "Breadth-first", "systematic", GRID, "Water poured in at the start, spreading evenly into every corridor.")
def breadth_first(maze, run):
    walk, queue = Explorer(maze, run), deque([maze.start])
    while queue:
        here = queue.popleft()
        walk.examine(here, f"{len(queue)} cells on the shoreline", queue)
        if here == maze.exit:
            return walk.finish(here, "reached the exit with the fewest steps")
        for cell in maze.next[here]:
            if cell not in walk.parent:
                walk.parent[cell] = here
                queue.append(cell)
    return walk.give_up()


@method("dfs", "Depth-first", "systematic", GRID, "One hand on the wall and a ball of thread: go on until stuck, then back up.")
def depth_first(maze, run):
    walk, stack, done = Explorer(maze, run), [(maze.start, None)], set()
    while stack:
        here, came = stack.pop()
        if here in done:
            continue
        done.add(here)
        walk.parent[here] = came
        walk.examine(here, "following one corridor to its end")
        if here == maze.exit:
            return walk.finish(here, "reached the exit, not necessarily by a short path")
        stack += [(cell, here) for cell in reversed(maze.next[here]) if cell not in done]
    return walk.give_up()


def _best_first(maze, run, rank, note, reason):
    """Dijkstra, A* and greedy search are one algorithm: they differ only in how they rank the waiting cells."""
    walk, paid, done = Explorer(maze, run), {maze.start: 0}, set()
    heap = [(rank(0, maze.start), 0, maze.start)]
    while heap:
        _, _, here = heapq.heappop(heap)
        if here in done:
            continue
        done.add(here)
        walk.examine(here, note, {item[2] for item in heap} - done if run.due else ())
        if here == maze.exit:
            return walk.finish(here, reason)
        for cell in maze.next[here]:
            cost = paid[here] + maze.price[cell]
            if cell not in done and cost < paid.get(cell, float("inf")):
                paid[cell], walk.parent[cell] = cost, here
                heapq.heappush(heap, (rank(cost, cell), -cost, cell))
    return walk.give_up()


@method("dijkstra", "Dijkstra", "systematic", GRID, "Water again, but it flows slower through mud: always extend the cheapest path so far.")
def dijkstra(maze, run):
    return _best_first(maze, run, lambda paid, cell: paid, "extending the cheapest path so far", "reached the exit by the cheapest path")


@method("astar", "A*", "systematic", GRID, "Dijkstra with a compass: price paid so far plus the least it could still cost.")
def a_star(maze, run):
    return _best_first(maze, run, lambda paid, cell: paid + maze.blocks(cell), "cheapest path so far plus distance left",
                       "reached the exit by the cheapest path")


@method("greedy", "Greedy best-first", "systematic", GRID, "Only the compass: always the known cell closest to the exit. It remembers the others and can back out.")
def greedy_best_first(maze, run):
    return _best_first(maze, run, lambda paid, cell: maze.blocks(cell), "the known cell nearest to the exit",
                       "reached the exit, not necessarily by a short path")


@method("gradient", "Gradient descent", "gradient", GRID,
        "The ball in honey: it rolls straight towards the exit and stops at the first wall in the way.")
def descend_distance(maze, run):
    """Plain descent on the straight-line distance. A wall across the way is a false valley."""
    walk, here = Explorer(maze, run), maze.start
    while True:
        walk.examine(here, "one step closer as the crow flies")
        if here == maze.exit:
            return walk.finish(here, "rolled into the exit")
        cell = min(maze.next[here], key=maze.straight, default=here)
        if maze.straight(cell) >= maze.straight(here):
            run.frame(walk.trace(here), None, "stuck: every free neighbour is further from the exit", force=True, s=walk.fresh)
            return "stuck in a false valley: every free neighbour is further from the exit"
        walk.parent[cell] = here
        here = cell


@method("potential", "Descent on a potential", "gradient", GRID,
        "First let the landscape settle like a current from start to exit, then roll down it: no false valleys are left.")
def descend_potential(maze, run, over=1.9):
    """Solve Laplace's equation on the open cells, start held at 1 and exit at 0, then follow the steepest flow.

    A harmonic function has no local minima inside its domain, so descent cannot get stuck. The price is paid up front,
    in relaxation sweeps over the whole maze.
    """
    if maze.exit not in maze.to_exit or maze.start not in maze.to_exit:
        return "no current flows: there is no way out"
    level = {i: 1.0 for i in maze.to_exit}
    level[maze.exit] = 0.0
    inner = [i for i in level if i not in (maze.start, maze.exit)]
    links = {i: [(j, 2 / (maze.price[i] + maze.price[j])) for j in maze.next[i]] for i in level}
    weight = {i: sum(g for _, g in links[i]) for i in level}
    sweep, path = 0, Path()
    while not path or path[-1] != maze.exit:
        for _ in range(5):
            run.spend(len(level))
            for i in inner:
                level[i] += over * (sum(g * level[j] for j, g in links[i]) / weight[i] - level[i])
            sweep += 1
            run.frame(Path([maze.start]), None, f"sweep {sweep}: the landscape is settling",
                      w=maze.levels(level) if run.due else None)
        path = _roll(level, links, maze)
        run.spend(len(path))
    for k in range(1, len(path)):
        if len(path) < 120 or k % (len(path) // 60) == 0:
            run.frame(Path(path[: k + 1]), None, "rolling down the settled landscape", force=True)
    run.offer(path, maze.path_cost(path))
    return "rolled into the exit: a settled landscape has no false valleys"


def _roll(level, links, maze) -> Path:
    """Follow the strongest current (conductance times drop) until the exit, or until the landscape is not ready yet."""
    here, path = maze.start, Path([maze.start])
    while here != maze.exit:
        cell, _ = max(links[here], key=lambda link: link[1] * (level[here] - level[link[0]]))
        if level[cell] >= level[here]:
            break
        here = cell
        path.append(here)
    return path


@method("q_learning", "Q-learning", "learning", GRID,
        "A mouse in a maze: every bump and every step teaches it a little about how good each cell is.",
        (Param("explore", "Exploration", 0.05, 0, 0.5), Param("rate", "Learning rate", 0.8, 0.05, 1)))
def q_learning(maze, run, explore=0.05, rate=0.8):
    """Tabular, reward = minus the price of each cell. Starting at zero is optimistic, so untried moves look best."""
    q = {i: {j: 0.0 for j in maze.next[i]} for i in maze.open}
    rng, episode, worst = run.rng, 0, -1.0
    if not q[maze.start]:
        return "the start is walled in"
    while True:
        here, path, episode = maze.start, Path([maze.start]), episode + 1
        for _ in range(20 * len(maze.open)):
            run.spend(1)
            best = max(q[here].values())
            ways = list(q[here]) if rng.random() < explore else [j for j, v in q[here].items() if v == best]
            cell = rng.choice(ways)
            future = 0.0 if cell == maze.exit else max(q[cell].values())
            q[here][cell] += rate * (future - maze.price[cell] - q[here][cell])
            here = cell
            path.append(here)
            if run.due:
                value = {i: max(v.values()) for i, v in q.items() if v and i != maze.exit}
                worst = min(worst, *value.values())
                run.frame(_unloop(path), None, f"attempt {episode}, step {len(path)}",
                          w=maze.levels({i: v / worst if v else 0.0 for i, v in value.items()}))
            if here == maze.exit:
                short = _unloop(path)
                run.offer(short, maze.path_cost(short))
                break


def _unloop(path) -> Path:
    """Cut out every detour that returned to a cell already on the path."""
    place, short = {}, Path()
    for cell in path:
        if cell in place:
            for dropped in short[place[cell] + 1 :]:
                del place[dropped]
            del short[place[cell] + 1 :]
        else:
            place[cell] = len(short)
            short.append(cell)
    return short


@method("ants", "Ant colony", "population", GRID,
        "Ants wander, those who find the exit mark the way back, shorter ways collect more scent.",
        (Param("ants", "Ants per round", 12, 3, 40, integer=True), Param("fading", "Fading", 0.15, 0.01, 0.6, log=True)))
def ant_colony(maze, run, ants=12, fading=0.15):
    scent = {i: {j: 1.0 for j in maze.next[i]} for i in maze.open}
    rng, rounds, limit = run.rng, 0, 12 * len(maze.open)
    if not scent[maze.start]:
        return "the start is walled in"
    while True:
        rounds, home = rounds + 1, []
        for _ in range(ants):
            here, last, path = maze.start, None, Path([maze.start])
            while here != maze.exit and len(path) < limit:
                run.spend(1)
                ways = [j for j in scent[here] if j != last] or list(scent[here])  # no U-turn unless cornered
                here, last = rng.choices(ways, [scent[here][j] for j in ways])[0], here
                path.append(here)
                if run.due:
                    strong = {i: max(v.values(), default=0) for i, v in scent.items()}
                    run.frame(_unloop(path), None, f"round {rounds}, {len(home)} ants found the exit", w=maze.levels(strong))
            if here == maze.exit:
                short = _unloop(path)
                cost = maze.path_cost(short)
                run.offer(short, cost)
                home.append((cost, short))
        for i in scent:
            for j in scent[i]:
                scent[i][j] = max(0.05, scent[i][j] * (1 - fading))
        for cost, path in home:
            for i, j in zip(path, path[1:]):
                scent[i][j] = min(20.0, scent[i][j] + 3 * run.best_cost / cost / ants)
