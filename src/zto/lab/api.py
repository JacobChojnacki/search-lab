"""Everything a user calls: `load` a problem, `solve` it with one method, `compare` several."""
from __future__ import annotations

import csv
import io
import json

from dataclasses import asdict, dataclass
from pathlib import Path as File

from zto.lab import methods as _register  # noqa: F401
from zto.lab.core import METHODS, BudgetExhausted, Method, Problem, Run
from zto.lab.flight import Flight, city
from zto.lab.landscape import Landscape
from zto.lab.maze import Maze, carve
from zto.lab.network import Network, island, moons, spiral
from zto.lab.own import build, from_file, wrap
from zto.lab.own_examples import EXAMPLES, WORDS
from zto.lab.explain import FAMILY, guide
from zto.lab.derive import SYMBOLS
from zto.lab.lineage import DERIVE, FAMILIES, GLOSSARY, NODES, TEMPLATE, _math
from zto.lab.presets import PRESETS, STARTERS, cities, sites
from zto.lab.routes import Harvest, Tour


def methods_for(problem) -> list[Method]:
    kind = problem if isinstance(problem, str) else problem.kind
    found = [m for (k, _), m in METHODS.items() if k == kind]
    if isinstance(problem, Tour) and not problem.has_points:
        found = [m for m in found if m.key != "elastic_net"]
    return found


def solve(problem: Problem, method="auto", budget: int | None = None, seed: int = 0, **params) -> dict:
    """Run one method and return its result together with the frames for the player.

    `method` is a key from `zto list`, the path of a .py file, or your own function `search(world)`, see `zto.lab.own`.
    """
    if isinstance(method, Method):
        chosen = method
    elif callable(method):
        chosen = wrap(method)
    elif str(method).endswith(".py"):
        chosen = from_file(method)
    else:
        chosen = METHODS.get((problem.kind, problem.best_method if method == "auto" else method))
    if chosen is None:
        names = ", ".join(m.key for m in methods_for(problem))
        raise ValueError(f"'{method}' does not solve {problem.kind} problems. Available: {names}")
    knobs = {p.name: p for p in chosen.params}
    if unknown := set(params) - set(knobs):
        raise ValueError(f"{chosen.key} has no parameter {', '.join(sorted(unknown))}. It has: {', '.join(knobs) or 'none'}")
    for name, value in params.items():
        if knobs[name].choices and value not in knobs[name].choices:
            raise ValueError(f"{name} must be one of {', '.join(knobs[name].choices)}")
        if knobs[name].integer:
            params[name] = int(value)
    key = chosen.key
    limit = int(budget or problem.budget)
    if limit < 1:
        raise ValueError("the budget must be positive")
    run = Run(problem, min(limit, chosen.max_effort or limit), seed)
    try:
        reason = chosen.fn(problem, run, **params) or "finished"
    except BudgetExhausted:
        reason = "budget spent"
    if run.best is not None:  # close on the result, not on whatever was being tried last
        run.frame(run.best, run.best_cost, reason, force=True)
    else:
        run.frames.append({**(run.frames[-1] if run.frames else {"b": None, "c": None}), "e": run.used, "n": reason})
    solved, score = run.best is not None and run.best_cost <= run._target, "No solution"
    if run.best is not None:
        crashed = problem.kind == "flight" and problem.collides(run.best)
        score, solved = ("Hits a building", False) if crashed else (problem.score(run.best_cost), solved)
    return {
        "method": key, "title": chosen.title, "family": chosen.family, "picture": chosen.picture,
        "params": {p.name: params.get(p.name, p.default) for p in chosen.params}, "seed": seed, "budget": run.budget,
        "effort": run.used, "reason": reason, "cost": None if run.best is None else run.best_cost,
        "best": None if run.best is None else problem.view(run.best), "solved": solved, "solvedAt": run.solved_at if solved else None,
        "score": score, "frames": run.frames,
    }


@dataclass
class Report:
    problem: dict
    runs: list

    def table(self) -> str:
        unit = self.problem["unit"]
        rows = [("method", "result", unit, "solved after", "why it stopped")]
        rows += [(r["title"], r["score"], f"{r['effort']}", str(r["solvedAt"] or "-"), r["reason"]) for r in self.runs]
        widths = [max(len(row[k]) for row in rows) for k in range(4)]
        lines = ["  ".join([*(cell.ljust(w) for cell, w in zip(row, widths)), row[4]]) for row in rows]
        return "\n".join([self.problem["title"], "", lines[0], "-" * min(110, max(map(len, lines))), *lines[1:]])

    def to_json(self) -> str:
        return json.dumps({"problem": self.problem, "runs": self.runs}, separators=(",", ":"))

    def save_html(self, path) -> File:
        """One self-contained page that replays these runs. Needs no server and no Python."""
        from zto.lab.player import replay_page

        path = File(path)
        path.write_text(replay_page(self), encoding="utf-8")
        return path


def compare(problem: Problem, methods=None, budget=None, seed=0, params: dict | None = None) -> Report:
    """Run several methods with the same budget and seed. `params` maps a method to its settings."""
    names = methods or STARTERS[problem.kind]
    if isinstance(problem, Tour) and not problem.has_points and methods is None:
        names = ["nearest", "two_opt", "annealing", "ants"]
    return Report(problem.describe(), [solve(problem, m, budget, seed, **((params or {}).get(m, {}) if isinstance(m, str) else {})) for m in names])


def from_spec(spec: dict) -> Problem:
    kind, rest = spec.get("kind"), {k: v for k, v in spec.items() if k != "kind"}
    if "preset" in rest:
        try:
            return PRESETS[kind][rest["preset"]][1]()
        except KeyError:
            raise ValueError(f"no preset '{rest['preset']}' for {kind}") from None
    builders = {"landscape": Landscape, "network": Network, "flight": Flight, "maze": Maze, "tsp": Tour, "harvest": Harvest}
    if kind not in builders:
        raise ValueError(f"unknown kind of problem: {kind}. Use one of {', '.join(builders)}")
    return builders[kind](**rest)


def load(source) -> Problem:
    """Build a problem from whatever is at hand.

    A preset name (`trap`, `italy`, `rastrigin`), a maze file or maze text, a CSV of points (x, y or name, x, y, and a
    value column to make it a harvest), a JSON spec, a distance matrix, or a formula in x and y.
    """
    if isinstance(source, Problem):
        return source
    if isinstance(source, dict):
        return from_spec(source)
    if not isinstance(source, (str, File)):
        return Tour(matrix=[list(row) for row in source])
    text = str(source)
    for kind, group in PRESETS.items():
        if text in group:
            return from_spec({"kind": kind, "preset": text})
    title = None
    if "\n" not in text and len(text) < 1000 and File(text).is_file():
        title, text = File(text).stem.replace("_", " "), File(text).read_text(encoding="utf-8")
    elif File(text).suffix in {".txt", ".csv", ".json"} and "\n" not in text:
        raise ValueError(f"no such file: {text}")
    if text.lstrip().startswith("{"):
        return from_spec(json.loads(text))
    if "#" in text and "\n" in text:
        return Maze(text, **({"title": title} if title else {}))
    if "\n" in text and "," in text:
        return parse_points(text, title)
    return Landscape(expr=text.strip())


def parse_points(text: str, title=None) -> Problem:
    rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text.strip())) if any(row)]

    def number(cell):
        try:
            return float(cell)
        except ValueError:
            return None

    if all(number(cell) is None for cell in rows[0]):
        rows = rows[1:]  # header
    named = number(rows[0][0]) is None
    names = [row.pop(0) for row in rows] if named else None
    table = [[number(cell) for cell in row] for row in rows]
    if any(None in row or len(row) != len(table[0]) for row in table):
        raise ValueError("every line needs the same columns: x, y or name, x, y (and a value for a harvest)")
    if len(table[0]) == 2:
        return Tour(table, names=names, title=title or "Your cities")
    if len(table[0]) == 3:
        return Harvest([row[:2] for row in table], [row[2] for row in table], title=title or "Your sites")
    if len(table[0]) in (5, 6) and len(table[0]) != len(table):
        return Flight(table, title=title or "Your city")
    if len(table[0]) == len(table):
        return Tour(matrix=table, names=names, title=title or "Your matrix")
    raise ValueError("expected 2 columns (cities), 3 (sites with a value), 5 (buildings: x, y, width, depth, height) or a square distance matrix")


def catalog() -> dict:
    """What the page needs to build its controls."""
    methods: dict[str, list] = {}
    for (kind, _), m in METHODS.items():
        info = {k: v for k, v in asdict(m).items() if k not in {"fn", "kinds"}}
        methods.setdefault(kind, []).append(info)
    presets = {kind: {key: title for key, (title, _) in group.items()} for kind, group in PRESETS.items()}
    budgets = {"landscape": Landscape.budget, "network": Network.budget, "flight": Flight.budget, "maze": Maze.budget, "tsp": Tour.budget, "harvest": Harvest.budget}
    return {"methods": methods, "presets": presets, "starters": STARTERS, "budgets": budgets, "examples": EXAMPLES, "words": WORDS,
            "lineage": {"nodes": NODES, "families": FAMILIES, "template": _math(TEMPLATE), "glossary": [[_math(a), b, c] for a, b, c in GLOSSARY], "derive": DERIVE, "symbols": SYMBOLS},
            "guide": {kind: {m["key"]: card for m in ms if (card := guide(kind, m["key"]))} for kind, ms in methods.items()},
            "families": FAMILY}


def _make(kind, size, seed, **options):
    if kind == "maze":
        size = min(61, max(9, int(size)))
        return carve(size, round(size * 0.66), options.get("loops", 0.08), options.get("mud", 0.0), seed)
    if kind == "network":
        shapes = {"spiral": spiral, "moons": moons, "island": island}
        wide = {k: options[k] for k in ("hidden", "activation") if k in options}
        return shapes[options.get("shape", "spiral")](min(400, max(20, int(size))), seed, title="Your points", hint="", **wide)
    if kind == "flight":
        return city(min(7, max(2, int(size))), seed, "Random city", "One tower per block, tallest in the middle.")
    if kind == "tsp":
        return cities(min(80, max(5, int(size))), seed, options.get("shape", "scattered"))
    return sites(min(70, max(5, int(size))), seed)


CHECKS = (64, 256, 1024, 4000)  # examples seen: the exercise compares the losses after each of these


def check(source: str, key: str) -> dict:
    """An exercise: does this code train exactly like the optimizer `key` of the family tree?

    Both run on the same points, first weights and batches. The settings come from the tree's own code for `key`, for every
    argument of `source` with the same name. Returns where the losses part, if they do."""
    node = next((n for n in NODES if n["key"] == key), None)
    if node is None or not node["code"]:
        raise ValueError(f"no exercise for {key}")
    defaults = {p.name: p.default for p in build(node["code"]).params}
    defaults.update({k: v for k, v in node.get("settings", {}).items() if k in defaults})  # as the tree runs it
    mine = build(source)
    settings = {p.name: defaults[p.name] for p in mine.params if p.name in defaults}
    problem, rows = load("moons"), []
    for budget in CHECKS:
        a = solve(problem, mine, budget, 2, **settings)
        b = solve(problem, node["lab"], budget, 2, **node.get("settings", {}))
        same = a["cost"] is not None and b["cost"] is not None and abs(a["cost"] - b["cost"]) <= 1e-9 * abs(b["cost"]) + 1e-12
        rows.append({"examples": budget, "mine": a["cost"], "theirs": b["cost"], "same": same})
        if not same:
            break
    return {"key": key, "title": node["title"], "same": all(r["same"] for r in rows), "rows": rows, "settings": settings}


def handle(request: str) -> str:
    """One JSON request in, one JSON answer out. The local server and the browser worker both speak only this."""
    try:
        ask = json.loads(request)
        op = ask["op"]
        if op == "catalog":
            answer = catalog()
        elif op == "describe":
            answer = load(ask["problem"]).describe()
            if "preset" in ask["problem"]:
                answer["preset"] = ask["problem"]["preset"]
        elif op == "make":
            answer = _make(ask["kind"], ask["size"], ask.get("seed", 0), **ask.get("options", {})).describe()
        elif op == "parse":
            answer = load(ask["text"]).describe()
        elif op == "game":
            from zto.lab.game import LEVELS, level, random_level  # the game is built on `solve`

            answer = {"levels": [level(n) for n in range(len(LEVELS))]} if ask.get("seed") is None else random_level(int(ask["seed"]))
        elif op == "solve":
            problem = _cached(ask["problem"])
            budget = min(200_000, int(ask.get("budget") or problem.budget))
            chosen, settings = ask["method"], ask.get("params", {})
            if chosen == "own":
                chosen = build(ask["source"])
                settings = {p.name: settings[p.name] for p in chosen.params if p.name in settings}  # sliders of an older version of the code
            elif not isinstance(chosen, str) or chosen.endswith(".py"):
                raise ValueError("unknown method")
            answer = solve(problem, chosen, budget, int(ask.get("seed", 0)), **settings)
            if chosen is not ask["method"]:
                answer["knobs"], answer["printed"] = [asdict(p) for p in chosen.params], "".join(chosen.fn.printed)
        elif op == "check":
            answer = check(ask["source"], ask["key"])
        else:
            raise ValueError(f"unknown request {op}")
        return json.dumps({"ok": answer}, separators=(",", ":"))
    except (ValueError, KeyError, TypeError, IndexError) as error:
        return json.dumps({"error": str(error) or type(error).__name__})


_last: dict = {}


def _cached(spec):
    """The page asks for one method at a time: keep the problem, and its costly reference solution, between requests."""
    key = json.dumps(spec, sort_keys=True)
    if key not in _last:
        problem = load(spec)
        _last.clear()
        _last[key] = problem
    return _last[key]
