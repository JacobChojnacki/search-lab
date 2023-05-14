import numpy as np
import random
from typing import List, Tuple
import time
from functools import wraps

# ------------------ Distance Matrix ------------------ #

def generate_random_numbers(generator, n):
    '''
    Function to generate random numbers for the distance matrix of size n x n
    args:
        generator: random number generator
        n: size of the distance matrix
    return:
        distance_matrix: n x n distance matrix
    '''
    # Generate a random distance matrix of size n x n
    distance_matrix = np.array([[generator.nextInt(1,30) for _ in range(n)] for _ in range(n)])
    # Set the diagonal elements to 0
    np.fill_diagonal(distance_matrix, 0)
    return distance_matrix

# ------------------ Random Solution ------------------ #

def generate_random_solution(distances):
    '''A random solution is a random permutation of the cities
        args:
            distances: a matrix of distances between cities
        returns:
            a random solution    
    '''
    cities = list(range(len(distances)))
    tour = random.sample(cities, len(cities))
    return tour

# ------------------ Nearest Neighbour Solution ------------------

def generate_nn_solution(distances):
    """
    A nearest neighbour solution is a solution that starts at a random city and then
    always goes to the nearest city until all cities are visited
    args:
        distances: a matrix of distances between cities
    returns:
        a nearest neighbour solution
    """
    cities = list(range(len(distances)))
    start = random.choice(cities)
    cities.remove(start)
    tour = [start]
    while cities:
        nearest_city = min(cities, key=lambda city: distances[tour[-1]][city])
        cities.remove(nearest_city)
        tour.append(nearest_city)
    return tour

# ------------------ distance calculation for path ------------------ #

def calculate_distance(solution: List[int], distance_matrix: List[List[int]]) -> int:
    """Calculate the total distance of a TSP solution."""
    n = len(solution)
    distance = distance_matrix[solution[-1]][solution[0]]  # distance from last to first city
    for i in range(n - 1):
        distance += distance_matrix[solution[i]][solution[i+1]]
    return distance

# ------------------ Timer Function --------------------------------- #
def timer(func):
    """
    A decorator which calculates how long a function took to run.
    Args:
        func: any function
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        t_start = time.time()
        
        result = func(*args, **kwargs)
        
        t_total = time.time() - t_start
        
        return result, t_total
    return wrapper