"""Your own method in a file of its own. The page has an editor for the same thing.

    zto solve ackley -m gradient,cma_es,examples/my_search.py
    zto solve trap   -m astar,examples/my_search.py
"""


def search(world, step=0.3):
    """Take a step, stay if it is better, and take smaller steps as time runs out."""
    x = world.random()
    cost = world.cost(x)
    while True:
        y = world.neighbour(x, step * (1 - world.progress))
        new = world.cost(y)
        if new <= cost:
            x, cost = y, new
