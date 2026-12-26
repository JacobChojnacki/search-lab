import itertools
import json
import math
import random

import statistics

import pytest

from zto.lab import Flight, Harvest, Landscape, Maze, Run, Tour, compare, load, methods_for, solve
from zto.lab.api import PRESETS, catalog, from_spec, handle
from zto.lab.landscape import LANDSCAPES, compile_expression

EVERY = [(kind, name, m.key) for kind, name in [("landscape", "rastrigin"), ("flight", "window"), ("maze", "trap"), ("maze", "muddy"), ("tsp", "italy"),
                                               ("tsp", "course"), ("harvest", "sites")]
         for m in methods_for(load(name))]


def is_path(maze, path):
    return path[0] == maze.start and all(b in maze.next[a] for a, b in zip(path, path[1:]))


@pytest.mark.parametrize("kind,name,key", EVERY)
def test_every_method_reports_honestly(kind, name, key):
    """Within budget, a valid solution, the cost it claims, frames in order, reproducible, plain JSON."""
    problem = from_spec({"kind": kind, "preset": name})
    run = solve(problem, key, budget=2500, seed=3)
    assert 0 < run["effort"] <= 2500
    efforts = [f["e"] for f in run["frames"]]
    assert efforts == sorted(efforts) and efforts[-1] == run["effort"]
    bests = [f["b"] for f in run["frames"] if f["b"] is not None]
    assert bests == sorted(bests, reverse=True)
    assert json.dumps(run, allow_nan=False) == json.dumps(solve(problem, key, budget=2500, seed=3), allow_nan=False)
    if run["cost"] is None:
        return
    if kind == "tsp":
        assert sorted(run["best"]) == list(range(problem.size))
        assert problem.cost(run["best"]) == pytest.approx(run["cost"])
        assert run["cost"] >= problem.reference() - 1e-6
    elif kind == "harvest":
        trip = run["best"]["t"]
        stops = [problem.depot, *(problem.points[i] for i in trip), problem.depot]
        assert sum(math.dist(a, b) for a, b in zip(stops, stops[1:])) <= problem.range_limit + 1e-9
        assert len(set(trip)) == len(trip)
        assert problem.total - sum(problem.values[i] for i in trip) == pytest.approx(run["cost"], abs=2e-3)
    elif kind == "flight":
        assert run["best"][0] == pytest.approx(problem.a) and run["best"][-1] == pytest.approx(problem.b)
        assert run["score"] == "Hits a building" or run["cost"] >= 0.99 * problem.reference()
    elif kind == "maze":
        assert is_path(problem, run["best"])
        if run["best"][-1] == problem.exit:
            assert problem.path_cost(run["best"]) == run["cost"] >= problem.reference()


def test_exact_solver_agrees_with_brute_force():
    rng = random.Random(0)
    for symmetric in (True, False):
        d = [[0 if i == j else rng.randint(1, 30) for j in range(7)] for i in range(7)]
        if symmetric:
            d = [[d[min(i, j)][max(i, j)] for j in range(7)] for i in range(7)]
        tour = Tour(matrix=d)
        assert tour.reference() == min(tour.cost([0, *p]) for p in itertools.permutations(range(1, 7)))


def test_course_matrix_has_the_optimum_found_in_the_notebook():
    assert load("course").reference() == 46


@pytest.mark.parametrize("name", PRESETS["maze"])
def test_exact_searches_find_the_cheapest_path(name):
    maze = load(name)
    assert solve(maze, "astar")["cost"] == solve(maze, "dijkstra")["cost"] == maze.reference()


def test_the_trap_separates_gradient_descent_from_the_rest():
    runs = {r["method"]: r for r in compare(load("trap"), ["gradient", "potential", "astar"]).runs}
    assert runs["gradient"]["cost"] is None and "stuck" in runs["gradient"]["reason"]
    assert runs["potential"]["cost"] is not None
    assert runs["astar"]["solved"]


@pytest.mark.parametrize("name", LANDSCAPES)
def test_known_optima_are_optima(name):
    surface = Landscape(name)
    for point in surface.optima():
        assert surface.cost(point) == pytest.approx(surface.optimum, abs=1e-3)
    rng = random.Random(0)
    assert all(surface.cost(surface.random(rng)) >= surface.optimum - 1e-3 for _ in range(2000))


def test_gradient_methods_solve_a_bowl_and_fail_on_flat_steps():
    for key in ("momentum", "adam", "bfgs"):
        assert solve(Landscape("bowl"), key)["solved"]
        assert not solve(Landscape("terraces"), key)["solved"]


def test_a_maze_without_exit_route_is_reported_not_crashed():
    maze = Maze("#######\n#S.#.E#\n#######")
    for m in methods_for(maze):
        run = solve(maze, m.key, budget=500)
        assert not run["solved"] and run["frames"] and run["score"] in ("No solution", "No way out")


@pytest.mark.parametrize("bad", ["__import__('os')", "x.real", "(lambda: 1)()", "[x]", "x if y else 1", "open('f')", "'a'", "z", "x +"])
def test_formulas_cannot_run_code(bad):
    with pytest.raises(ValueError):
        compile_expression(bad)


def test_formulas_survive_overflow_and_undefined_points():
    assert Landscape(expr="9^9^9 + x", bounds=(0, 1)).cost([0, 0]) == 1e12
    assert Landscape(expr="sqrt(x) + y^2", bounds=(-1, 1)).optimum == pytest.approx(0, abs=1e-6)


def test_load_recognises_its_inputs(tmp_path):
    (tmp_path / "m.txt").write_text("#####\n#S.E#\n#####")
    (tmp_path / "c.csv").write_text("name,x,y\nA,0,0\nB,0,1\nC,1,1\nD,1,0")
    (tmp_path / "s.csv").write_text("x,y,value\n0,0,1\n0,1,2\n1,1,3")
    assert isinstance(load(tmp_path / "m.txt"), Maze)
    cities = load(str(tmp_path / "c.csv"))
    assert isinstance(cities, Tour) and cities.names == list("ABCD") and cities.reference() == pytest.approx(4)
    assert isinstance(load(tmp_path / "s.csv"), Harvest)
    assert isinstance(load("sin(x) + y^2"), Landscape)
    assert load([[0, 1, 2, 3], [1, 0, 4, 5], [2, 4, 0, 6], [3, 5, 6, 0]]).size == 4
    for bad in ("missing.txt", "#####\n#S..#\n#####", "a,1,2\nb,3"):
        with pytest.raises(ValueError):
            load(bad)


def test_specs_rebuild_the_same_problem():
    for kind, group in PRESETS.items():
        for name in group:
            problem = load(name)
            assert load(json.loads(json.dumps(problem.spec()))).describe()["spec"] == problem.spec(), (kind, name)


def test_the_meter_cannot_be_overdrawn():
    from zto.lab.core import BudgetExhausted

    run = Run(load("bowl"), budget=3)
    for _ in range(3):
        run.evaluate([1, 1])
    with pytest.raises(BudgetExhausted):
        run.evaluate([0, 0])
    assert run.used == 3


def test_unknown_names_are_explained():
    with pytest.raises(ValueError, match="Available"):
        solve(load("trap"), "adam")
    with pytest.raises(ValueError, match="has no parameter"):
        solve(load("bowl"), "gradient", speed=3)
    assert "error" in json.loads(handle('{"op":"nope"}'))
    assert set(catalog()["methods"]) == set(PRESETS)


def test_replay_page_is_self_contained(tmp_path):
    maze = Maze("#####\n#S.E#\n#####", title="</script><script>alert(1)</script>")
    page = compare(maze, ["astar"]).save_html(tmp_path / "r.html").read_text(encoding="utf-8")
    assert "alert(1)</script>" not in page
    assert '<script src=' not in page and "style.css" not in page


def test_flight_gradient_matches_finite_differences():
    problem, rng, h = load("downtown"), random.Random(0), 1e-5
    for _ in range(4):
        x = problem.random(rng)
        for i, slope in enumerate(problem.gradient(x)):
            up, down = list(x), list(x)
            up[i] += h
            down[i] -= h
            assert slope == pytest.approx((problem.cost(up) - problem.cost(down)) / (2 * h), abs=1e-4)


@pytest.mark.parametrize("name", PRESETS["flight"])
def test_best_known_flights_touch_nothing(name):
    problem = load(name)
    problem.reference()
    assert not problem.collides(problem._best)
    assert min(problem.gap(p)[0] for p in problem.curve(problem._best, problem._fine)) > 0


def test_only_a_search_finds_the_window():
    runs = {r["method"]: r for r in compare(load("window"), ["gradient", "tree_polish"]).runs}
    assert runs["gradient"]["score"] == "Hits a building" and not runs["gradient"]["solved"]
    assert runs["tree_polish"]["solved"]


def test_a_new_city_gets_a_reference_and_bad_ones_are_refused():
    problem = Flight([[40, 20, 20, 60, 50]])
    assert problem.reference() > 92 and not problem.collides(problem._best)
    for bad in ([[0, 40, 20, 20, 30]], [[40, 40, -5, 5, 5]], [[1, 2, 3]]):
        with pytest.raises(ValueError):
            Flight(bad)


def test_learning_rate_can_be_too_high():
    assert solve(load("bowl"), "gradient", rate=6)["solved"]
    assert solve(load("bowl"), "gradient", rate=24)["cost"] > 100


# ---- the game ----

def _deepest(play, crowd=True):
    from zto.lab.game import height
    spots = [p for step in play["path"] for p in (step.get("p") or [step["x"]])]
    return 1 - min(height(play, *p) for p in spots)


def test_the_levels_teach_what_they_say():
    from zto.lab.game import LEVELS, level
    plays = [level(n) for n in range(len(LEVELS))]
    assert _deepest(plays[0]) > 0.98 and _deepest(plays[1]) > 0.98  # the ball reaches the bottom of a single valley
    assert _deepest(plays[2]) < 0.7  # and is caught by the shallow one
    assert len({tuple(step["x"]) for step in plays[3]["path"]}) == 1  # flat steps: it never moves
    assert _deepest(plays[4]) > 0.98  # the crowd finds the deepest of six
    for play in plays:
        assert len(play["path"]) == play["turns"] + 1 and len(play["grid"]) == play["cells"] ** 2
        assert min(play["grid"]) <= 3 and max(play["grid"]) == 999


@pytest.mark.parametrize("seed", range(12))
def test_random_game_maps_are_complete(seed):
    answer = json.loads(handle(json.dumps({"op": "game", "seed": seed})), parse_constant=pytest.fail)["ok"]
    assert len(answer["path"]) == answer["turns"] + 1 and min(answer["grid"]) <= 3
    assert all(-5 <= v <= 5 for step in answer["path"] for v in step["x"])
    assert load(answer["spec"]).describe()["spec"]["expr"] == answer["spec"]["expr"]


# ---- code of the user's own ----

def _own(source, kind="landscape", preset="rastrigin", **more):
    return json.loads(handle(json.dumps({"op": "solve", "problem": {"kind": kind, "preset": preset}, "method": "own", "source": source, **more})), parse_constant=pytest.fail)


@pytest.mark.parametrize("kind, title", [(k, t) for k, group in catalog()["examples"].items() for t, _ in group])
def test_every_example_in_the_editor_runs(kind, title):
    source = dict(catalog()["examples"][kind])[title]
    assert max(map(len, source.split("\n"))) <= 64  # fits the editor without scrolling
    for preset in PRESETS[kind]:
        run = _own(source, kind, preset, budget=1500)["ok"]
        assert run["method"] == "own" and run["effort"] <= 1500 and run["cost"] is not None
        assert _own(source, kind, preset, budget=1500)["ok"]["frames"] == run["frames"]  # same seed, same run


def test_every_word_in_the_help_exists():
    from zto.lab.own import WORLDS
    for kind, words in catalog()["words"].items():
        problem = from_spec({"kind": kind, "preset": next(iter(PRESETS[kind]))})
        world = WORLDS[kind](problem, Run(problem, 100))
        for word, *_ in words:
            if word.startswith("world."):
                assert hasattr(world, word[6:].split("(")[0]), word


@pytest.mark.parametrize("source, says", [
    ("def search(world)\n    pass", "Line 1"),
    ("def search(world):\n    x = world.start\n    y = foo", "Line 3: NameError"),
    ("def search(world):\n    world.cost([1])", "Line 2: a solution here is a list of 2 numbers"),
    ("def search(world):\n    world.cost([1, float('nan')])", "not a finite number"),
    ("def search(world):\n    pass", "without looking at anything"),
    ("def search(world):\n    exit()", "SystemExit"),
    ("def search(world, n):\n    pass", "give n a default"),
    ("def search():\n    pass", "needs one argument"),
    ("x = 1", "def search(world):"),
])
def test_wrong_code_gets_an_answer_a_beginner_can_use(source, says):
    assert says in _own(source)["error"]


def test_the_meter_cannot_be_dodged():
    greedy = "def search(world):\n  while True:\n    try:\n      world.cost(world.random())\n    except Exception:\n      pass"
    assert _own(greedy, budget=300)["ok"]["effort"] == 300
    jump = "def search(world):\n    world.look(world.start)\n    world.finish([world.start, world.exit])"
    assert "not been reached" in _own(jump, "maze", "trap")["error"]
    assert "exactly once" in _own("def search(world):\n    world.cost([0, 1])", "tsp", "italy")["error"]


def test_code_that_never_ends_is_stopped(monkeypatch):
    monkeypatch.setattr("zto.lab.own.SECONDS", 0.3)
    assert "still running" in _own("def search(world):\n    while True: pass")["error"]
    assert "still running" in _own("while True: pass")["error"]
    assert "0.3 seconds" in _own("def search(world):\n    world.cost(world.start)\n    while True: pass")["ok"]["reason"]


def test_defaults_become_sliders_and_print_is_shown():
    source = "def search(world, step=0.5, n=4, name='x'):\n    print('n is', n)\n    world.cost(world.start)"
    run = _own(source, params={"n": 7, "gone": 1})["ok"]
    assert [k["name"] for k in run["knobs"]] == ["step", "n"] and run["printed"] == "n is 7\n"


def test_own_functions_and_files_race_with_the_others(tmp_path):
    def mine(world):
        while True:
            world.cost(world.random())

    file = tmp_path / "my_idea.py"
    file.write_text("def search(world):\n    world.cost(world.start)")
    report = compare(load("ackley"), ["gradient", mine, str(file)], budget=200)
    assert [r["title"] for r in report.runs] == ["Gradient descent", "mine", "my idea"]
    with pytest.raises(ZeroDivisionError):  # your own function, your own traceback
        solve(load("ackley"), lambda world: 1 / 0)


def test_the_server_only_answers_to_its_own_name():
    from http.client import HTTPConnection
    from http.server import ThreadingHTTPServer
    from threading import Thread
    from zto.lab.server import Handler
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        for host, status in (("localhost:8765", 200), ("127.0.0.1", 200), ("evil.example", 403), ("localhost.evil.example", 403)):
            link = HTTPConnection("127.0.0.1", server.server_port)
            link.request("POST", "/api", '{"op":"catalog"}', {"Host": host, "Content-Type": "application/json"})
            assert link.getresponse().status == status, host
    finally:
        server.shutdown()


# ---- training a network ----

OPTIMIZERS = ["sgd", "momentum", "nesterov", "adagrad", "rmsprop", "adam", "nadam", "adamw", "muon", "noise_muon"]


@pytest.mark.parametrize("name", ["spiral", "island", "deep"])
@pytest.mark.parametrize("activation", ["tanh", "relu", "sigmoid"])
def test_backpropagation_agrees_with_small_differences(name, activation):
    from zto.lab.network import Network
    base = load(name)
    net = Network(base.points[:6], base.hidden, activation)
    x = net.begin(5)
    slope, loss = net.gradient(x, range(6))
    assert loss == pytest.approx(net.cost(x))
    for i in range(0, net.dim, 7):
        up, down = x[:], x[:]
        up[i] += 1e-6
        down[i] -= 1e-6
        assert slope[i] == pytest.approx((net.cost(up) - net.cost(down)) / 2e-6, abs=1e-7)


def test_every_optimizer_learns_the_two_moons():
    problem, first = load("moons"), None
    for name in OPTIMIZERS:
        run = solve(problem, name, seed=1)
        assert run["solved"], name
        first = first or run["frames"][0]
        assert run["frames"][0]["x"] == first["x"]  # the same first weights for all
        assert run["effort"] <= run["budget"] == problem.budget


def test_optimizer_rules_match_the_textbook():
    from zto.lab.methods import optimizers as o
    # after one step momentum equals SGD, and the ones that divide by the size of the slope all move by the rate itself
    g = [0.5, -4.0]
    assert o.sgd(0.1)(g) == o.momentum(0.1)(g) == pytest.approx([-0.05, 0.4])
    assert o.adagrad(0.1)(g) == o.adam(0.1)(g) == pytest.approx([-0.1, 0.1])
    assert o.nesterov(0.1)(g) == pytest.approx([-0.095, 0.76])
    step = o.momentum(0.1)
    step(g)
    assert step(g) == pytest.approx([-0.095, 0.76])  # 1 + 0.9 slopes
    step = o.adam(0.1)
    step([1.0])
    m, v = (0.9 * 0.1 + 0.1 * 3) / (1 - 0.81), (0.999 * 0.001 + 0.001 * 9) / (1 - 0.999**2)
    assert step([3.0]) == pytest.approx([-0.1 * m / math.sqrt(v)])


def test_the_matrix_pieces_of_muon():
    from zto.lab.methods.optimizers import _mul, _t, damped_polar, eigh, newton_schulz
    rng = random.Random(4)
    for rows, cols in ((8, 8), (8, 2), (3, 7)):
        m = [[rng.gauss(0, 1) for _ in range(cols)] for _ in range(rows)]
        short = m if rows <= cols else _t(m)
        k = len(short)
        lam, q = eigh(_mul(short, _t(short)))
        back = [[sum(q[i][a] * lam[a] * q[j][a] for a in range(k)) for j in range(k)] for i in range(k)]
        assert sum(back, []) == pytest.approx(sum(_mul(short, _t(short)), []), abs=1e-9)
        polar, _ = damped_polar(m, 0.0)  # no noise: every singular value becomes exactly 1
        square = _mul(polar, _t(polar)) if rows <= cols else _mul(_t(polar), polar)
        assert sum(square, []) == pytest.approx([float(i == j) for i in range(k) for j in range(k)], abs=1e-9)
        quiet, _ = damped_polar(m, 1e4)  # all of it buried in noise: a gradient step, divided by the noise edge
        assert [1e4 * v for row in quiet for v in row] == pytest.approx(sum(m, []), rel=1e-5)
        ns = newton_schulz(m)  # Muon's five steps: near 1, not exactly 1
        sizes = [math.sqrt(max(0.0, v)) for v in eigh(_mul(ns, _t(ns)) if rows <= cols else _mul(_t(ns), ns))[0]]
        assert all(0.6 < v < 1.25 for v in sizes)


def test_the_noise_sample_has_the_noise_of_the_batch():
    from zto.lab.methods.optimizers import _halves
    net = load("spiral")
    x, rng = net.begin(0), random.Random(0)
    full, _ = net.gradient(x, range(len(net.points)))
    batches = [rng.sample(range(len(net.points)), 16) for _ in range(300)]
    spread = [sum((a - b) ** 2 for a, b in zip(net.gradient(x, b)[0], full)) for b in batches]
    sample = [sum(v * v for v in _halves(net, x, b, None)[2]) for b in batches]
    assert statistics.mean(sample) == pytest.approx(statistics.mean(spread), rel=0.25)


def test_a_rate_per_weight_helps_when_inputs_are_out_of_scale():
    problem = load("squeezed")
    done = {name: sum(solve(problem, name, seed=s)["solved"] for s in range(4)) for name in ("sgd", "rmsprop")}
    assert done["sgd"] == 0 and done["rmsprop"] == 4


def test_the_slope_fades_through_sigmoid_layers():
    net = load("deep")
    slope, _ = net.gradient(net.begin(0), range(len(net.points)))
    sizes = net.per_layer(slope)
    assert sizes == sorted(sizes) and sizes[0] < sizes[-1] / 100
    assert solve(net, "sgd", rate=100, batch=1)["reason"].startswith(("the weights blew up", "budget"))


def test_network_problems_are_checked():
    from zto.lab.network import Network
    points = [[0, 0, 0], [1, 1, 1], [0, 1, 0], [1, 0, 1]]
    assert Network(points).describe()["sizes"] == [2, 8, 8, 1]
    assert Network([[100 * x, y, t] for x, y, t in points]).scale == [0.02, 0.02]
    for wrong in (dict(points=points[:3]), dict(points=[[0, 0, 1]] * 5), dict(points=points, hidden=[]), dict(points=points, activation="step"),
                  dict(points=[*points, [float("nan"), 0, 1]])):
        with pytest.raises(ValueError):
            Network(**wrong)


def test_the_page_computes_the_same_network():
    """draw.js repeats the forward pass in JavaScript."""
    import shutil
    import subprocess
    from zto.lab.player import WEB
    if not shutil.which("node"):
        pytest.skip("needs node")
    for name in ("spiral", "deep", "squeezed"):
        net = load(name)
        x, n = net.begin(3), 5
        code = f"const document={{}};{(WEB / 'draw.js').read_text(encoding='utf-8')};console.log(JSON.stringify([...netField({json.dumps(net.describe())},{json.dumps(x)},{n})]))"
        field = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        low, high = net.bounds
        for k, value in enumerate(field):
            spot = [low + (high - low) * v / (n - 1) for v in (k % n, k // n)]
            z = net._forward(net._layers(x), [spot[0] * net.scale[0], spot[1] * net.scale[1], 1.0])[1]
            assert value == pytest.approx(1 / (1 + math.exp(-z)), abs=1e-5)


# ---- the family tree ----

def test_the_family_tree_holds_together():
    from zto.lab.lineage import FAMILIES, NODES
    keys, methods = {n["key"]: n for n in NODES}, {m["key"] for m in catalog()["methods"]["network"]}
    for n in NODES:
        assert n["lab"] in methods and n["family"] in FAMILIES
        assert all(p in keys and keys[p]["year"] < n["year"] for p in n["parents"])
        assert all(n[f] for f in ("short", "fix", "price", "picture", "rule", "table")) and bool(n["change"]) == bool(n["parents"]) and bool(n["problem"]) == bool(n["parents"])
        for r in n["rule"]:  # the notation is fully turned into HTML, and the marks are balanced
            assert not any(t in r["eq"] + r["why"] for t in ("{", "}", "[[", "]]", "$", "<-"))
            assert r["eq"].startswith("<math") and r["eq"].count("<mrow") == r["eq"].count("</mrow>")
        assert n["parents"] == [] or any('class="new"' in r["eq"] for r in n["rule"])
        for r in n["rule"]:  # the code beside each equation is really in the snippet
            if r["code"] and not r["was"]:
                assert all(line.strip() in n["code"] for line in r["code"].replace("⟦", "").replace("⟧", "").split("\n") if not line.startswith("#")), (n["key"], r["code"])
        assert n["versus"] in keys and n["stage"] in PRESETS["network"]
        if n["code"]:
            assert max(map(len, n["code"].split("\n"))) <= 64


@pytest.mark.parametrize("key", ["gd", "sgd", "momentum", "nesterov", "adagrad", "rmsprop", "adam", "nadam", "adamw", "lion"])
def test_the_code_in_the_tree_is_the_optimizer_itself(key):
    from zto.lab.lineage import NODES
    from zto.lab.own import build
    node = next(n for n in NODES if n["key"] == key)
    method = build(node["code"])
    mine = solve(load("moons"), method, budget=4000, seed=2, **{k: v for k, v in node.get("settings", {}).items() if k in {p.name for p in method.params}})
    theirs = solve(load("moons"), node["lab"], budget=4000, seed=2, **node.get("settings", {}))
    assert mine["cost"] == pytest.approx(theirs["cost"], rel=1e-9, abs=1e-12)


def test_the_recorded_trainings_match_the_tree():
    from zto.lab.lineage import NODES
    from zto.lab.player import WEB
    film = json.loads((WEB / "tree.json").read_text(encoding="utf-8"))
    assert film["spectrum"]["adamw"][0] == film["spectrum"]["muon"][0] == 1.0
    for n in NODES:
        hill, runs = film["hills"][n["key"]], [film["runs"][f"{k}@{n['stage']}"] for k in (n["versus"], n["key"])]
        assert len(hill["grid"]) == hill["cells"] ** 2 and all(0 <= v <= 999 for v in hill["grid"])
        assert hill["share"] >= 0.8 and hill["weights"] == load(n["stage"]).dim
        for k in (n["key"], n["versus"]):
            band = film["bands"][f"{k}@{n['stage']}"]
            low, mid, high = band["c"]
            assert len(band["e"]) == len(low) == len(mid) == len(high) == 40 and all(a <= b <= c for a, b, c in zip(low, mid, high))
        for path, run in zip(hill["paths"], runs):
            assert len(run["frames"]) >= 20 and len(path) == len(run["frames"])
            assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y, _ in path)


@pytest.mark.parametrize("key", ["momentum", "adamw", "lion"])
def test_an_exercise_passes_with_the_answer_and_not_with_the_start(key):
    from zto.lab.api import check
    from zto.lab.lineage import NODES
    node = next(n for n in NODES if n["key"] == key)
    start = next(n for n in NODES if n["key"] == node["exercise"])["code"]
    assert check(node["code"], key)["same"] and not check(start, key)["same"]
    answer = json.loads(handle(json.dumps({"op": "check", "source": node["code"], "key": key})))["ok"]
    assert answer["same"] and len(answer["rows"]) == 4


def test_new_optimizers_schedules_and_held_out_points():
    from zto.lab.methods.optimizers import factor
    assert factor("constant", 0.7) == 1.0 and factor("warmup + cosine", 0.0) < 0.1 and factor("warmup + cosine", 1.0) == pytest.approx(0.0, abs=1e-12)
    assert max(factor("warmup + cosine", p / 100) for p in range(101)) == pytest.approx(1.0, abs=0.01)
    few = load("few")
    assert len(few.points) == 30 and len(few.test) == 200 and from_spec(few.spec()).test == few.test
    for key in ("lion", "schedule_free", "shampoo"):
        run = solve(load("moons"), key, budget=3000, seed=1)
        assert run["cost"] < 0.5 and any("t" in f for f in run["frames"]), key
    plain, falling = (solve(load("spiral"), "adam", budget=3000, seed=0, schedule=s) for s in ("constant", "warmup + cosine"))
    assert plain["cost"] != falling["cost"]


def test_simplified_muon_learns_and_layers_round_trip():
    from zto.lab.lineage import NODES
    from zto.lab.own import Weights, build
    assert solve(load("moons"), build(next(n for n in NODES if n["key"] == "muon")["code"]), seed=1)["solved"]
    net = load("spiral")
    world = Weights(net, Run(net, 100))
    w = net.begin(0)
    assert world.flat(world.matrices(w)) == w and [len(t) for t in world.matrices(w)] == net.sizes[1:]
    with pytest.raises(ValueError):
        world.flat(world.matrices(w)[:-1])


def test_the_browser_has_every_module_the_lab_imports():
    """The page runs the lab in Pyodide with only the standard modules listed in scripts/stdlib.txt: load it with the others blocked."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    have = sorted({p.split("/")[0].removesuffix(".py") for p in (root / "scripts" / "stdlib.txt").read_text().split()})
    probe = f"""
import sys
have = set({have!r})
class Block:
    def find_spec(self, name, path=None, target=None):
        top = name.split(".")[0]
        frame = sys._getframe(1)  # who asks: only the lab's own imports count, the standard library's insides differ by version
        while frame and "importlib" in frame.f_code.co_filename:
            frame = frame.f_back
        ours = frame is not None and "/zto/" in frame.f_code.co_filename.replace("\\\\", "/")
        if not ours or top in have or top not in sys.stdlib_module_names:
            return None
        import importlib.machinery
        found = importlib.machinery.PathFinder.find_spec(top)  # Python source must be shipped; compiled modules are built into Pyodide
        if found and (found.origin or "").endswith(".py"):
            raise ModuleNotFoundError("left out of the browser: " + name)
sys.meta_path.insert(0, Block())
from zto.lab.api import catalog, handle
catalog()
handle('{{"op": "game"}}')
"""
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    done = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]


def test_every_lab_method_has_a_card_with_its_rule():
    from zto.lab.lineage import NODES
    tree = {n["key"] for n in NODES}
    c = catalog()
    for kind, methods in c["methods"].items():
        for m in methods:
            card = c["guide"][kind][m["key"]]
            if kind == "network" and m["key"] in tree:
                assert card == {"tree": m["key"]}
                continue
            assert card["problem"] and card["fix"] and card["price"] and card["rule"], (kind, m["key"])
            assert m["family"] in c["families"]
            for r in card["rule"]:
                assert r["eq"].startswith("<math") and r["code"] and not any(t in r["eq"] + r["why"] for t in ("{", "}", "[[", "]]", "$", "<-"))


# ---- the medical world ----

@pytest.mark.parametrize("loss", ["cross-entropy", "focal", "dice", "dice + cross-entropy"])
def test_the_medical_losses_have_true_slopes(loss):
    from zto.lab.network import Network
    base = load("lesion")
    some = [p for p in base.points if p[2]][:3] + [p for p in base.points if not p[2]][:9]
    net = Network(some, (6,), loss=loss)
    x = net.begin(3)
    slope, value = net.gradient(x, range(len(some)))
    assert value == pytest.approx(net.cost(x))
    for i in range(0, net.dim, 5):
        up, down = x[:], x[:]
        up[i] += 1e-6
        down[i] -= 1e-6
        assert slope[i] == pytest.approx((net.cost(up) - net.cost(down)) / 2e-6, abs=1e-6)


@pytest.mark.parametrize("name", ["lesion", "lesion_dice", "flipped", "scanner", "cancer"])
def test_medical_problems_report_dice_and_calibration(name):
    net = load(name)
    assert net.measures and net.test and from_spec(net.spec()).test == net.test
    assert from_spec(net.spec()).loss == net.loss
    run = solve(net, "adam", budget=1500, seed=0)
    reports = [f["m"] for f in run["frames"] if "m" in f]
    report = reports[-1]
    assert set(report) == {"dice", "recall", "found", "of", "bins", "ece", "temp", "eceT"} and len(report["bins"]) == 10
    assert 0 <= report["dice"] <= 1 and report["recall"] == pytest.approx(report["found"] / report["of"], abs=1e-3)
    assert report["eceT"] <= report["ece"] + 1e-9
    assert set(reports[0]) == {"dice", "recall", "found", "of"}  # the calibration is measured only near the end


def test_the_lesion_is_rare_and_the_cancer_data_is_real():
    from zto.lab.wdbc import POINTS
    lesion = load("lesion")
    assert 0.03 < sum(p[2] for p in lesion.points) / len(lesion.points) < 0.05
    assert len(lesion.test) == 1000 and sum(p[2] for p in lesion.test) == 40
    assert len(POINTS) == 569 and sum(p[2] for p in POINTS) == 212
    cancer = load("cancer")
    assert len(cancer.points) + len(cancer.test) == 569


def test_clipping_accumulating_and_the_range_test():
    from zto.lab.methods.optimizers import factor
    assert factor("range test", 0.0) == pytest.approx(1e-4) and factor("range test", 1.0) == pytest.approx(10.0)
    base = solve(load("spiral"), "adam", budget=2000, seed=0, batch=2)
    for extra in ({"clip": 1.0}, {"accumulate": 8}):
        run = solve(load("spiral"), "adam", budget=2000, seed=0, batch=2, **extra)
        assert run["cost"] != base["cost"] and math.isfinite(run["cost"])


def test_every_card_has_pytorch_and_gd_has_its_edge_of_stability():
    from zto.lab.lineage import NODES
    from zto.lab.player import WEB
    assert all(n["torch"].strip() and (n["state"] is None) == (n["key"] == "shampoo") for n in NODES)
    assert all("torch.optim." in n["torch"] for n in NODES if n["key"] in ("sgd", "adam", "adamw", "muon"))
    film = json.loads((WEB / "tree.json").read_text(encoding="utf-8"))
    for rate, rows in film["sharpness"].items():
        top = max(r[2] for r in rows)
        assert top > 2 / float(rate)  # it climbs past the line once, then is held near or below it
        assert rows[-1][2] < 1.2 * 2 / float(rate)


def test_every_equation_says_where_it_comes_from():
    from zto.lab.derive import DERIVATIONS, FROM
    from zto.lab.lineage import DERIVE, NODES, WHY
    rows = [r[0].replace("[[", "").replace("]]", "") for w in WHY.values() for r in w["rule"]]
    assert set(rows) == set(FROM)  # a new equation needs its derivation, or an explicit None
    assert set(FROM.values()) - {None} == set(DERIVATIONS)  # and no derivation is left unused
    for n in NODES:
        for r in n["rule"]:
            assert r["dk"] or "as in" in r["why"], (n["key"], r["eq"][:60])
    for d in DERIVE.values():
        assert d["title"] and d["picture"] and d["hook"] and len(d["steps"]) >= 2 and all(note for _, note in d["steps"])
        assert len(d["quiz"]["options"]) == 3 and d["quiz"]["why"] and all(len(c) == 5 for c in d["cast"])
        assert d["viz"] is None or d["viz"][1] < len(d["steps"])
    assert all(set(n["words"]) == {"D", "S", "change"} for n in NODES)


def test_every_lab_method_has_a_sheet_and_its_letters_mean_what_they_mean_there():
    from zto.lab.explain import guide
    from zto.lab.lineage import DERIVE
    for kind, methods in catalog()["methods"].items():
        for m in methods:
            g = guide(kind, m["key"])
            if not g or set(g) == {"tree"}:
                continue
            keys = [r["dk"] for r in g["rule"] if r.get("dk")]
            assert keys and all(k in DERIVE for k in keys), (kind, m["key"])
    astar = DERIVE["lab:astar"]
    assert dict((c[0], c[1]) for c in astar["cast"])["g"] == "price paid"  # not the slope
    for k, d in DERIVE.items():
        if k.startswith("lab:"):
            assert len(d["quiz"]["options"]) == 3 and d["hook"] and d["picture"] and len(d["steps"]) >= 2, k
