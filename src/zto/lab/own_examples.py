"""Starting points for the editor on the page, and the words the code can use there. All of them run in the tests."""

SEARCH = '''import math

def search(world, stride=0.1):
    """Roll downhill. Stuck? Start again elsewhere."""
    x = world.start
    while True:
        cost = world.cost(x)
        step = stride * world.size
        while step > 0.0001 * world.size:
            g = world.slope(x)
            length = math.hypot(*g) or 1
            y = [a - step * b / length
                 for a, b in zip(x, g)]
            new = world.cost(y)
            if new < cost:
                x, cost = world.clip(y), new
            else:
                step /= 2
        x = world.random()
'''

SHAKY = '''import math
import random

def search(world, noise=2.0, stride=0.03):
    """Follow a compass that shakes less and less."""
    x = world.start
    while True:
        calm = 1 - world.progress
        g = world.slope(x)
        length = math.hypot(*g) or 1
        step = stride * world.size * calm
        x = [a + step * (noise * random.gauss(0, 1)
                         - b / length)
             for a, b in zip(x, g)]
        x = world.clip(x)
        world.cost(x)
'''

DARTS = '''def search(world, darts=20):
    """Throw darts, step to the best, aim closer."""
    best = world.start
    low = world.cost(best)
    while True:
        aim = (1 - world.progress) ** 3
        throws = [world.neighbour(best, aim)
                  for _ in range(darts)]
        world.show(throws)
        for x in throws:
            cost = world.cost(x)
            if cost < low:
                best, low = x, cost
'''

PLAIN = '''def search(world, rate=1.0, batch=16):
    """SGD: a small step against the slope. That is all."""
    w = world.start
    while True:
        g = world.slope(w, batch)
        w = [a - rate * b for a, b in zip(w, g)]
'''

BY_HAND = '''from math import sqrt

def search(world, rate=0.1, b1=0.9, b2=0.999):
    """Adam by hand, line by line as in the paper."""
    w = world.start
    m = [0.0] * world.dim      # average slope
    v = [0.0] * world.dim      # average squared slope
    t = 0
    while True:
        t += 1
        g = world.slope(w)
        m = [b1 * a + (1 - b1) * b for a, b in zip(m, g)]
        v = [b2 * a + (1 - b2) * b * b for a, b in zip(v, g)]
        up = 1 - b1 ** t       # both start at zero,
        down = 1 - b2 ** t     # so scale them up
        w = [a - rate * (p / up) / (sqrt(q / down) + 1e-8)
             for a, p, q in zip(w, m, v)]
'''

COOLED = '''from math import cos, pi

def search(world, rate=0.3, beta=0.9):
    """Momentum, with a rate that fades like a cosine."""
    w = world.start
    speed = [0.0] * world.dim
    while True:
        now = rate * (1 + cos(pi * world.progress)) / 2
        g = world.slope(w)
        speed = [beta * s + b for s, b in zip(speed, g)]
        w = [a - now * s for a, s in zip(w, speed)]
        world.say(f"rate {now:.3f}")
'''

HERD = '''def search(world, crowd=60):
    """Many wild paths meet, mix and get better."""
    herd = [world.random() for _ in range(crowd)]
    herd = [(world.cost(x), x) for x in herd]
    while True:
        herd.sort()
        herd = herd[:crowd // 3]
        world.show([x for _, x in herd])
        while len(herd) < crowd:
            a, b = world.rng.sample(herd[:crowd // 3], 2)
            child = world.mix(a[1], b[1])
            child = world.neighbour(child, 0.1)
            herd.append((world.cost(child), child))
'''

SHAKE = '''def search(world, shake=0.3):
    """Shake the path, keep it when it gets better."""
    x = world.start
    cost = world.cost(x)
    size = shake
    while True:
        y = world.neighbour(x, size)
        new = world.cost(y)
        if new < cost:
            x, cost = y, new
            size = min(1, size * 1.5)
        else:
            size = max(0.01, size * 0.95)
        world.say(f"shaking by {size:.2f}")
'''

FLOOD = '''def search(world):
    """Water: it fills every corridor evenly."""
    came = {world.start: None}
    queue = [world.start]
    while queue:
        cell = queue.pop(0)
        for near in world.look(cell):
            if near not in came:
                came[near] = cell
                queue.append(near)
        if cell == world.exit:
            world.finish(came)
    return "no way out"
'''

NOSE = '''import heapq

def search(world, trust=1.0):
    """Go where the exit seems close, but count steps."""
    came = {world.start: None}
    paid = {world.start: 0}
    heap = [(0, world.start)]
    while heap:
        _, cell = heapq.heappop(heap)
        if cell == world.exit:
            world.finish(came)
        for near in world.look(cell):
            steps = paid[cell] + world.price(near)
            if steps < paid.get(near, 1e9):
                came[near] = cell
                paid[near] = steps
                guess = trust * world.blocks(near)
                heapq.heappush(heap, (steps + guess, near))
    return "no way out"
'''

UNTANGLE = '''def search(world):
    """Turn a stretch of the tour around if it helps."""
    x = world.start
    cost = world.cost(x)
    while True:
        i, j = sorted(world.rng.sample(range(world.size), 2))
        y = x[:i] + x[i:j + 1][::-1] + x[j + 1:]
        new = world.cost(y)
        if new <= cost:
            x, cost = y, new
'''

CLOCK = '''import math

def search(world):
    """Go round like a clock hand, then tidy up."""
    n = world.size
    mx = sum(p[0] for p in world.points) / n
    my = sum(p[1] for p in world.points) / n
    x = sorted(range(n), key=lambda i: math.atan2(
        world.points[i][1] - my,
        world.points[i][0] - mx))
    cost = world.cost(x)
    while True:
        y = world.neighbour(x)
        new = world.cost(y)
        if new <= cost:
            x, cost = y, new
'''

COOL = '''import math

def search(world, heat=10.0):
    """Accept worse trips while hot, then cool down."""
    x = world.start
    cost = world.cost(x)
    while True:
        warm = heat * 0.001 ** world.progress
        y = world.neighbour(x)
        new = world.cost(y)
        luck = world.rng.random()
        if luck < math.exp(min(0, (cost - new) / warm)):
            x, cost = y, new
        world.say(f"heat {warm:.2f}")
'''

RICH = '''def search(world):
    """Order the sites by value for the way there."""
    def worth(site):
        way = world.distance(world.base, site)
        return world.values[site] / (way + 1)

    x = sorted(range(world.size), key=worth,
               reverse=True)
    cost = world.cost(x)
    while True:
        y = world.neighbour(x)
        new = world.cost(y)
        if new < cost:
            x, cost = y, new
'''


# ---- the optimizers of the family tree, each as code that gives the same run as the built-in one ----

GD = '''def search(world, rate=1.0):
    \"\"\"Gradient descent: the exact slope, from every example.\"\"\"
    w = world.start
    while True:
        g = world.slope(w, world.examples)
        w = [a - rate * b for a, b in zip(w, g)]
'''

SGD = PLAIN

MOMENTUM = '''def search(world, rate=0.3, beta=0.9):
    \"\"\"Momentum: keep part of the last step.\"\"\"
    w = world.start
    speed = [0.0] * world.dim
    while True:
        g = world.slope(w)
        speed = [beta * s + b for s, b in zip(speed, g)]
        w = [a - rate * s for a, s in zip(w, speed)]
'''

NESTEROV = '''def search(world, rate=0.3, beta=0.9):
    \"\"\"Nesterov: step where the speed is taking you.\"\"\"
    w = world.start
    speed = [0.0] * world.dim
    while True:
        g = world.slope(w)
        speed = [beta * s + b for s, b in zip(speed, g)]
        ahead = [b + beta * s for s, b in zip(speed, g)]
        w = [a - rate * s for a, s in zip(w, ahead)]
'''

ADAGRAD = '''from math import sqrt

def search(world, rate=1.0):
    \"\"\"Adagrad: every weight gets its own step size.\"\"\"
    w = world.start
    total = [0.0] * world.dim   # all squared slopes so far
    while True:
        g = world.slope(w)
        total = [t + b * b for t, b in zip(total, g)]
        w = [a - rate * b / (sqrt(t) + 1e-8)
             for a, b, t in zip(w, g, total)]
'''

RMSPROP = '''from math import sqrt

def search(world, rate=0.1, memory=0.9):
    \"\"\"RMSprop: the same, but old slopes fade away.\"\"\"
    w = world.start
    recent = [0.0] * world.dim  # squared slopes, fading
    while True:
        g = world.slope(w)
        recent = [memory * r + (1 - memory) * b * b
                  for r, b in zip(recent, g)]
        w = [a - rate * b / (sqrt(r) + 1e-8)
             for a, b, r in zip(w, g, recent)]
'''

ADAM = '''from math import sqrt

def search(world, rate=0.1, b1=0.9, b2=0.999):
    \"\"\"Adam: momentum and RMSprop together.\"\"\"
    w = world.start
    m = [0.0] * world.dim       # average slope
    v = [0.0] * world.dim       # average squared slope
    t = 0
    while True:
        t += 1
        g = world.slope(w)
        m = [b1 * a + (1 - b1) * b for a, b in zip(m, g)]
        v = [b2 * a + (1 - b2) * b * b for a, b in zip(v, g)]
        up = 1 - b1 ** t        # both start at zero,
        down = 1 - b2 ** t      # so scale them up
        w = [a - rate * (p / up) / (sqrt(q / down) + 1e-8)
             for a, p, q in zip(w, m, v)]
'''

NADAM = '''from math import sqrt

def search(world, rate=0.1, b1=0.9, b2=0.999):
    \"\"\"NAdam: Adam that leans into the next step.\"\"\"
    w = world.start
    m = [0.0] * world.dim       # average slope
    v = [0.0] * world.dim       # average squared slope
    t = 0
    while True:
        t += 1
        g = world.slope(w)
        m = [b1 * a + (1 - b1) * b for a, b in zip(m, g)]
        v = [b2 * a + (1 - b2) * b * b for a, b in zip(v, g)]
        up = 1 - b1 ** t        # both start at zero,
        down = 1 - b2 ** t      # so scale them up
        next_up = 1 - b1 ** (t + 1)
        w = [a - rate * (b1 * p / next_up + (1 - b1) * b / up)
             / (sqrt(q / down) + 1e-8)
             for a, p, q, b in zip(w, m, v, g)]
'''

ADAMW = '''from math import sqrt

def search(world, rate=0.1, b1=0.9, b2=0.999, decay=0.01):
    \"\"\"AdamW: Adam, and every weight shrinks a little.\"\"\"
    w = world.start
    m = [0.0] * world.dim       # average slope
    v = [0.0] * world.dim       # average squared slope
    t = 0
    while True:
        t += 1
        g = world.slope(w)
        m = [b1 * a + (1 - b1) * b for a, b in zip(m, g)]
        v = [b2 * a + (1 - b2) * b * b for a, b in zip(v, g)]
        up = 1 - b1 ** t        # both start at zero,
        down = 1 - b2 ** t      # so scale them up
        w = [a - rate * (p / up) / (sqrt(q / down) + 1e-8)
             - rate * decay * a
             for a, p, q in zip(w, m, v)]
'''

MUON = '''from math import sqrt

def search(world, rate=0.1, beta=0.95):
    \"\"\"Muon, simplified: whole layers, every direction equal.\"\"\"
    w = world.start
    speed = [0.0] * world.dim
    while True:
        g = world.slope(w)
        speed = [beta * s + b for s, b in zip(speed, g)]
        ahead = [b + beta * s for s, b in zip(speed, g)]
        layers = world.matrices(ahead)
        steps = []
        for m in layers[:-1]:
            size = 0.2 * sqrt(max(len(m), len(m[0])))
            o = world.orthogonalize(m)
            steps.append([[size * x for x in row] for row in o])
        steps.append(layers[-1])    # output layer: a plain step
        step = world.flat(steps)
        w = [a - rate * s for a, s in zip(w, step)]
'''

EXAMPLES = {
    "landscape": [["Roll down, then jump", SEARCH], ["A shaky compass", SHAKY], ["Only darts, no slope", DARTS]],
    "network": [["SGD in three lines", PLAIN], ["Adam by hand", BY_HAND], ["Momentum that slows down", COOLED],
                ["Muon, simplified", MUON]],
    "flight": [["Breed the best paths", HERD], ["Shake and keep", SHAKE], ["Many starts, each rolls down", SEARCH]],
    "maze": [["Water", FLOOD], ["Follow your nose", NOSE]],
    "tsp": [["Untangle", UNTANGLE], ["Round like a clock", CLOCK]],
    "harvest": [["Heat and cool", COOL], ["Best value first", RICH]],
}

_ANY = [
    ["world.start", "", "where to begin"],
    ["world.random()", "", "a random solution"],
    ["world.neighbour(x, 0.3)", "", "a solution close to x, the number says how close"],
    ["world.mix(a, b)", "", "a child of two solutions"],
    ["world.progress", "", "share of the effort used, 0 to 1"],
    ["world.rng", "", "random numbers that repeat with the seed"],
    ["world.say(text)", "", "a note under the picture"],
    ["print(x)", "", "shown below the code"],
]
_SMOOTH = [
    ["world.cost(x)", "1", "how high x lies, lower is better"],
    ["world.slope(x)", "4", "the gradient, it points uphill"],
    ["world.size", "", "width of the map"],
    ["world.clip(x)", "", "x moved back onto the map"],
    ["world.show(group)", "", "draw many solutions at once"],
]
WORDS = {
    "network": [
        ["world.slope(w, batch=16)", "batch", "the gradient on the next few examples, by backpropagation"],
        ["world.cost(w)", "examples / 3", "the loss over all examples"],
        ["world.dim", "", "number of weights"],
        ["world.matrices(w)", "", "the weights as one matrix per layer: a row per neuron, the bias last"],
        ["world.flat(layers)", "", "matrices back to one list"],
        ["world.orthogonalize(m)", "", "Muon's step: every direction of m equally long"],
        ["world.examples", "", "number of training points"],
        *_ANY,
    ],
    "landscape": [*_SMOOTH, *_ANY],
    "flight": [["world.cost(x)", "1", "metres flown, far more inside a building"], *_SMOOTH[1:], *_ANY],
    "maze": [
        ["world.look(cell)", "1", "the open cells next to it"],
        ["world.exit", "", "the cell to reach"],
        ["world.blocks(cell)", "", "steps to the exit if there were no walls"],
        ["world.price(cell)", "", "1 for floor, 5 for mud"],
        ["world.finish(came)", "", "hand in the way: a list of cells, or a dict of where you came from"],
        ["world.cost(turns)", "length", "score a list of turns, as random() makes them"],
        *_ANY,
    ],
    "tsp": [
        ["world.cost(x)", "1", "length of the tour, x lists every city once"],
        ["world.distance(a, b)", "1", "length of one road"],
        ["world.points", "", "where the cities are"],
        ["world.size", "", "how many there are"],
        *_ANY,
    ],
    "harvest": [
        ["world.cost(x)", "1", "value left behind, x lists sites in the order you want them"],
        ["world.distance(a, b)", "1", "metres between two sites, or a site and world.base"],
        ["world.values", "", "what each site is worth"],
        ["world.points", "", "where the sites are"],
        ["world.battery", "", "metres you can go"],
        ["world.size", "", "how many sites there are"],
        *_ANY,
    ],
}
