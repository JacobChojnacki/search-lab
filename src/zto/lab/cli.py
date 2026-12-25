"""Command line: `zto lab`, `zto solve maze.txt`, `zto list`."""
from __future__ import annotations

import argparse
import sys

from zto.lab.api import PRESETS, compare, load, methods_for


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="zto", description="Watch search methods work on your problem.")
    commands = parser.add_subparsers(dest="command", required=True)

    lab = commands.add_parser("lab", help="open the interactive lab in the browser")
    lab.add_argument("--port", type=int, default=8765)
    lab.add_argument("--no-browser", action="store_true")

    solve = commands.add_parser("solve", help="solve a maze file, a CSV of points, a preset or a formula")
    solve.add_argument("problem", help="maze.txt, cities.csv, a preset such as 'trap', or a formula such as 'sin(3*x)+y^2'")
    solve.add_argument("-m", "--methods", help="comma-separated, see `zto list`; 'all' runs every one, a .py file runs your own")
    solve.add_argument("-b", "--budget", type=int, help="effort allowed per method")
    solve.add_argument("-s", "--seed", type=int, default=0)
    solve.add_argument("-o", "--html", help="write a page that replays the runs")

    commands.add_parser("list", help="show methods and presets")
    args = parser.parse_args(argv)

    if args.command == "lab":
        from zto.lab.server import serve

        serve(args.port, not args.no_browser)
        return 0
    if args.command == "list":
        for kind, group in PRESETS.items():
            print(f"\n{kind}   presets: {', '.join(group)}")
            for m in methods_for(kind):
                print(f"  {m.key:16} {m.title:24} {m.picture}")
        return 0
    try:
        problem = load(args.problem)
        names = [m.key for m in methods_for(problem)] if args.methods == "all" else args.methods and args.methods.split(",")
        report = compare(problem, names, args.budget, args.seed)
    except ValueError as error:
        print(f"zto: {error}", file=sys.stderr)
        return 2
    print(report.table())
    if problem.kind == "maze":
        print("\n" + _drawn(problem, report))
    if args.html:
        print(f"\nReplay written to {report.save_html(args.html)}")
    return 0


def _drawn(maze, report) -> str:
    best = min((r for r in report.runs if r["cost"] is not None), key=lambda r: r["cost"], default=None)
    if best is None or best["best"][-1] != maze.exit:
        return "No method found a way out."
    cells = list("".join(maze.rows))
    for i in best["best"][1:-1]:
        cells[i] = "•"
    w = maze.width
    return f"Best path ({best['title']}):\n" + "\n".join("".join(cells[k : k + w]) for k in range(0, len(cells), w))


if __name__ == "__main__":
    raise SystemExit(main())
