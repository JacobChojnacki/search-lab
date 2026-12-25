"""Averages over many seeds, because one run of a random method proves nothing. Writes benchmark.json."""
import json
import random
import statistics
import sys

from multiprocessing import Pool

from zto.lab import Landscape, load, methods_for, solve
from zto.lab.landscape import LANDSCAPES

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
    if run["cost"] is None or run["score"] == "No way out":
        quality = 0.0
    elif problem.kind == "harvest":
        quality = (problem.total - run["cost"]) / (problem.total - problem.reference())
    else:
        quality = problem.reference() / run["cost"]
    return name, key, min(1.0, quality), run["effort"]


def on_dimension(job):
    dim, key, seed = job
    rng = random.Random(seed)
    problem = Landscape("bowl", dim=dim, start=[rng.choice((-1, 1)) * rng.uniform(2, 5) for _ in range(dim)])
    run = solve(problem, key, budget=100_000, seed=seed)
    return dim, key, run["solvedAt"]


def main():
    result = {"seeds": SEEDS}
    with Pool() as pool:
        jobs = [(n, m.key, s) for n in LANDSCAPES for m in methods_for("landscape") for s in range(SEEDS)]
        table = {}
        for name, key, solved, _ in pool.imap_unordered(on_landscape, jobs, 8):
            table.setdefault(key, {}).setdefault(name, []).append(solved)
        result["landscape"] = {k: {n: sum(v) / len(v) for n, v in row.items()} for k, row in table.items()}
        for kind, names in {"maze": ["trap", "labyrinth", "swamp"], "tsp": ["scattered", "italy", "clusters"],
                            "harvest": ["sites", "long", "dense"]}.items():
            jobs = [(n, m.key, s) for n in names for m in methods_for(kind) for s in range(SEEDS)]
            table = {}
            for name, key, quality, effort in pool.imap_unordered(on_preset, jobs, 4):
                table.setdefault(key, {}).setdefault(name, []).append((quality, effort))
            result[kind] = {k: {n: [statistics.mean(q for q, _ in v), statistics.median(e for _, e in v)]
                                for n, v in row.items()} for k, row in table.items()}
        dims, keys = [2, 4, 8, 16, 32, 64], ["momentum", "cma_es", "hill_climb", "random"]
        table = {}
        for dim, key, at in pool.imap_unordered(on_dimension, [(d, k, s) for d in dims for k in keys for s in range(5)]):
            table.setdefault(key, {}).setdefault(dim, []).append(at)
        result["dimension"] = {k: {d: statistics.median(v) if all(v) else None for d, v in sorted(row.items())}
                               for k, row in table.items()}
    path = sys.argv[1] if len(sys.argv) > 1 else "benchmark.json"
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
