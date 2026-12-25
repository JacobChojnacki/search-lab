"""Averages over many seeds, because one run of a random method proves nothing.

    python examples/benchmark.py benchmark.json

Rows already in the file are kept, so a new method only costs its own runs. Delete the file to start over (about 15
minutes on two cores).
"""
import json
import os
import random
import statistics
import sys

from multiprocessing import Pool

from zto.lab import Landscape, load, methods_for, solve
from zto.lab.landscape import LANDSCAPES
from zto.lab.lineage import NODES

SEEDS = 20


def on_landscape(job):
    name, key, seed = job
    rng = random.Random(1000 + seed)
    low, high = LANDSCAPES[name][2:4]
    run = solve(Landscape(name, start=(rng.uniform(low, high), rng.uniform(low, high))), key, seed=seed)
    return name, key, run["solved"], run["solvedAt"]


def on_preset(job):
    name, key, seed = job
    problem = load(name)
    run = solve(problem, key, seed=seed)
    if run["cost"] is None or run["score"] in ("No way out", "Hits a building"):
        quality = 0.0
    elif problem.kind == "harvest":
        quality = (problem.total - run["cost"]) / (problem.total - problem.reference())
    else:
        quality = problem.reference() / run["cost"]
    return name, key, min(1.0, quality), run["effort"]


def on_network(job):
    """Did the loss get below 0.1, and after how many examples? `low` and `high` misjudge the learning rate tenfold."""
    name, key, seed = job
    rate = next((p.default for m in methods_for("network") if m.key == key for p in m.params if p.name == "rate"), None)
    wrong = {"low": 0.1, "high": 10}.get(name)
    run = solve(load("spiral" if wrong else name), key, seed=seed, **({"rate": rate * wrong} if wrong else {}))
    return name, key, float(run["solved"]), run["solvedAt"] or run["budget"]


TRIAL = ["spiral", "moons", "island", "squeezed", "deep"]  # the page's fair test runs your code on these, seeds 0 to 4


def on_trial(job):
    key, name, seed = job
    node = next(n for n in NODES if n["key"] == key)
    run = solve(load(name), node["lab"], seed=seed, **node.get("settings", {}))
    return key, name, run["solvedAt"]


def on_dimension(job):
    dim, key, seed = job
    rng = random.Random(seed)
    problem = Landscape("bowl", dim=dim, start=[rng.choice((-1, 1)) * rng.uniform(2, 5) for _ in range(dim)])
    run = solve(problem, key, budget=100_000, seed=seed)
    return dim, key, run["solvedAt"]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "benchmark.json"
    result = {"seeds": SEEDS}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            result = json.load(file)
    with Pool() as pool:
        jobs = [(n, m.key, s) for n in LANDSCAPES for m in methods_for("landscape") for s in range(SEEDS)
                if m.key not in result.get("landscape", {})]
        table = {}
        for name, key, solved, _ in pool.imap_unordered(on_landscape, jobs, 8):
            table.setdefault(key, {}).setdefault(name, []).append(solved)
        result.setdefault("landscape", {}).update({k: {n: sum(v) / len(v) for n, v in row.items()} for k, row in table.items()})
        for kind, names in {"flight": ["window", "downtown", "slalom"], "maze": ["trap", "labyrinth", "swamp"], "tsp": ["scattered", "italy", "clusters"],
                            "harvest": ["sites", "long", "dense"]}.items():
            jobs = [(n, m.key, s) for n in names for m in methods_for(kind) for s in range(SEEDS)
                    if m.key not in result.get(kind, {})]
            table = {}
            for name, key, quality, effort in pool.imap_unordered(on_preset, jobs, 4):
                table.setdefault(key, {}).setdefault(name, []).append((quality, effort))
            result.setdefault(kind, {}).update({k: {n: [statistics.mean(q for q, _ in v), statistics.median(e for _, e in v)]
                                for n, v in row.items()} for k, row in table.items()})
        jobs = [(n, m.key, s) for n in ("spiral", "moons", "island", "squeezed", "deep", "low", "high") for m in methods_for("network")
                for s in range(SEEDS) if m.key not in result.get("network", {}) and (n not in ("low", "high") or m.key not in ("random", "hill_climb", "annealing", "genetic"))]
        table = {}
        for name, key, solved, at in pool.imap_unordered(on_network, jobs, 1):
            table.setdefault(key, {}).setdefault(name, []).append((solved, at))
        result.setdefault("network", {}).update({k: {n: [statistics.mean(q for q, _ in v), statistics.median(a for _, a in v)]
                            for n, v in row.items()} for k, row in table.items()})
        jobs = [(n["key"], name, s) for n in NODES for name in TRIAL for s in range(5) if n["key"] not in result.get("trial", {})]
        table = {}
        for key, name, at in pool.imap_unordered(on_trial, jobs, 1):
            table.setdefault(key, {}).setdefault(name, []).append(at)
        result.setdefault("trial", {}).update({k: {n: [sum(a is not None for a in v), statistics.median(a or 30_000 for a in v)]
                                                   for n, v in row.items()} for k, row in table.items()})
        dims, keys = [2, 4, 8, 16, 32, 64], ["momentum", "cma_es", "hill_climb", "random"]
        table = {}
        for dim, key, at in pool.imap_unordered(on_dimension, [(d, k, s) for d in dims for k in keys for s in range(5)
                                                            if k not in result.get("dimension", {})]):
            table.setdefault(key, {}).setdefault(dim, []).append(at)
        result.setdefault("dimension", {}).update({k: {d: statistics.median(v) if all(v) else None for d, v in sorted(row.items())}
                                                   for k, row in table.items()})
    with open(path, "w", encoding="utf-8") as file:
        json.dump(result, file, indent=1)
    for section, rows in result.items():
        if section != "seeds":
            print("\n" + section)
            for key, row in rows.items():
                cells = (f"{v[0]:.2f}/{v[1]:.0f}" if isinstance(v, list) else str(v) for v in row.values())
                print(f"  {key:16}", "  ".join(f"{c:>12}" for c in cells))


if __name__ == "__main__":
    main()
