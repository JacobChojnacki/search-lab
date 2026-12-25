"""Regressions in the original course modules."""
import random

import numpy as np

from zto.genetics.Population import initial_population
from zto.RandomNumberGenerator import RandomNumberGenerator
from zto.rs_sa.helper_functions import calculate_distance, generate_random_numbers, generate_random_solution
from zto.rs_sa.random_search import TSP_RS, TSP_RS_2_opt


def instance(n=40):
    np.random.seed(0)
    random.seed(0)
    d = generate_random_numbers(RandomNumberGenerator(10), n)
    return d, generate_random_solution(d)


def test_random_search_moves_on_from_the_start():
    """It used to try only single changes of the start tour, however many iterations it was given."""
    d, start = instance()
    for search in (TSP_RS, TSP_RS_2_opt):
        (tour, distance), _ = search(d, start, 5000)
        assert sorted(tour) == list(range(40)) and calculate_distance(tour, d) == distance
        assert sum(a != b for a, b in zip(tour, start)) > 10


def test_genetic_algorithm_recombines_and_counts_the_way_home():
    d, start = instance(12)
    population = initial_population(list(range(12)), d, 20)
    assert population.fitness(np.array(start)) == calculate_distance(start, d)
    population.select(6)
    for options in ({"two_point": True}, {"two_point": False, "uniform": True}):
        children = population.crossover(p_cross=1.1, **options)
        assert all(sorted(map(int, c)) == list(range(12)) for c in children)
    parents = {tuple(map(int, p)) for p in population.parents}
    assert any(tuple(map(int, c)) not in parents for c in population.mutate(p_mut=0))
