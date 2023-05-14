from typing import List
from TSP_Algorithms.helper_functions import calculate_distance, timer
import numpy as np
import math

# ------------------ Random Search (RS) basic ------------------ #

@timer
def TSP_RS(distance_matrix: List[List[int]], sample_solution: List[int], num_iterations: int):
    """
    Random Search algorithm for the Travelling Salesman Problem (TSP) randomly swaps two cities in the solution
    args: 
        distance_matrix: a matrix of distances between cities
        sample_solution: a random solution
        num_iterations: number of iterations for the random search
    returns:
        metaheuristic_solution: a solution found by the algorithm
        metaheuristic_distance: the distance of the solution found by the algorithm
    """
    best_solution = sample_solution.copy()
    best_distance = calculate_distance(sample_solution, distance_matrix)
    
    for _ in range(num_iterations):
        neighbour_1 = math.floor(np.random.rand() * len(sample_solution))
        neighbour_2 = math.floor(np.random.rand() * len(sample_solution))

        while neighbour_2 == neighbour_1:
            neighbour_2 = np.random.randint(len(sample_solution))

        new_solution = sample_solution.copy()
        new_solution[neighbour_1], new_solution[neighbour_2] = new_solution[neighbour_2], new_solution[neighbour_1]

        new_distance = calculate_distance(new_solution, distance_matrix)

        if new_distance < best_distance:
            best_solution = new_solution.copy()
            best_distance = new_distance
    
    return best_solution, best_distance

# ------------------ Random Search (RS) with 2-opt ------------------ #

@timer
def TSP_RS_2_opt(distance_matrix: List[List[int]], sample_solution: List[int], num_iterations: int):
    """
    Random Search algorithm for the Travelling Salesman Problem using 2-opt (reverse) operator
    args: 
        distance_matrix: a matrix of distances between cities
        sample_solution: a random solution
        num_iterations: number of iterations for the random search
    returns:
        metaheuristic_solution: a solution found by the algorithm
        metaheuristic_distance: the distance of the solution found by the algorithm
    """
    best_solution = sample_solution.copy()
    best_distance = calculate_distance(sample_solution, distance_matrix)
    
    for _ in range(num_iterations):
        # randomly select two edges to reverse
        i = np.random.randint(len(sample_solution))
        j = np.random.randint(len(sample_solution))
        if i > j:
            i, j = j, i
        
        # reverse the selected edges
        new_solution = sample_solution[:i] + list(reversed(sample_solution[i:j+1])) + sample_solution[j+1:]
        
        new_distance = calculate_distance(new_solution, distance_matrix)

        if new_distance < best_distance:
            best_solution = new_solution.copy()
            best_distance = new_distance
    
    return best_solution, best_distance