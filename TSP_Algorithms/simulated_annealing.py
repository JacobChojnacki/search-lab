from TSP_Algorithms.helper_functions import calculate_distance, timer
import numpy as np
import math
from typing import List

# ------------------ Simulated Annealing (SA) basic ------------------ #
@timer
def TSP_SA_Book(distance_matrix, sample_solution, time):
    """
    Random Search algorithm for the Travelling Salesman Problem
    args: 
        distance_matrix: a matrix of distances between cities
        sample_solution: a random solution
    returns:
        metaheuristic_solution: a solution found by the algorithm
    """
    neighbour_1 = math.floor(np.random.rand() * len(sample_solution))
    neighbour_2 = math.floor(np.random.rand() * len(sample_solution))
    
    new_solution = sample_solution.copy()
    
    new_solution[neighbour_1] = sample_solution[neighbour_2]
    new_solution[neighbour_2] = sample_solution[neighbour_1]
    
    distance1 = calculate_distance(sample_solution, distance_matrix)
    distance2 = calculate_distance(new_solution, distance_matrix)
    
    final_solution = sample_solution.copy()
    
    random_number = np.random.rand()
    temperature = 1/((time/1000) + 1)
    
    if ((distance2 > distance1 and (random_number) < (temperature)) or (distance1 > distance2)):
        final_solution = new_solution.copy()
    return [final_solution, min(distance1, distance2)]

# ------------------ Simulated Annealing (SA) fine-tuned ------------------ #
@timer
def TSP_SA_FT(distance_matrix: np.array,
              sample_solution: np.array, 
              initial_temperature: float, 
              cooling_factor: float = 0.95, 
              stopping_temperature: float = 0.01, 
              num_iterations_per_temp: int = 1000, 
              max_iterations: int = 100000,
              cooling_method: str = "exponential"):
    """
    Simulated Annealing algorithm for the Travelling Salesman Problem
    args:
        distance_matrix: a matrix of distances between cities
        sample_solution: a random solution
        initial_temperature: the initial temperature for the algorithm
        cooling_factor: the factor by which the temperature is reduced at each iteration
        stopping_temperature: the minimum temperature at which the algorithm stops
        num_iterations_per_temp: the number of iterations to perform at each temperature
        max_iterations: the maximum number of iterations to perform
        cooling_method: the cooling method to use ("exponential", "linear", "custom_exponential", "sigmoid", "logarithmic", "fast_exponential", "fast_linear")
    returns:
        final_solution: a solution found by the algorithm
        final_distance: the distance of the final solution
    """
    current_solution = sample_solution.copy()
    current_distance = calculate_distance(current_solution, distance_matrix)
    final_solution = current_solution.copy()
    final_distance = current_distance
    
    n = len(current_solution)
    temperature = initial_temperature
    iterations = 0
    
    while temperature > stopping_temperature and iterations < max_iterations:
        for _ in range(num_iterations_per_temp):
            
            # neighbour_1 = np.random.randint(len(current_solution))
            # neighbour_2 = np.random.randint(len(current_solution))
            
            # while neighbour_2 == neighbour_1:
            #     neighbour_2 = np.random.randint(len(current_solution))
            
            neighbour_1, neighbour_2 = np.random.choice(n, size=2, replace=False)
            
            new_solution = current_solution.copy()
            new_solution[neighbour_1], new_solution[neighbour_2] = new_solution[neighbour_2], new_solution[neighbour_1]
            new_distance = calculate_distance(new_solution, distance_matrix)
            
            delta = new_distance - current_distance
            
            if delta < 0 or np.exp(-delta/temperature) > np.random.rand():
                current_solution = new_solution.copy()
                current_distance = new_distance
            
            if current_distance < final_distance:
                final_solution = current_solution.copy()
                final_distance = current_distance
            
            iterations += 1
            if iterations >= max_iterations:
                break
               
        if cooling_method == "exponential":
            temperature *= cooling_factor
        elif cooling_method == "linear":
            temperature -= cooling_factor
        elif cooling_method == "custom_exponential":
            temperature = initial_temperature * np.exp(-cooling_factor * iterations)
        elif cooling_method == "sigmoid":
            temperature = initial_temperature / (1 + np.exp(iterations / cooling_factor))
        elif cooling_method == "logarithmic":
            temperature = initial_temperature / np.log(iterations + 1)
        elif cooling_method == "fast_exponential":
            temperature = initial_temperature / (1 + cooling_factor * iterations)
        elif cooling_method == "fast_linear":
            temperature = initial_temperature * (1 - cooling_factor * iterations)
    
    return final_solution, final_distance

# ------------------ Simulated Annealing (SA) fine-tuned (worse version) ------------------ #
@timer
def TSP_SA(distance_matrix, sample_solution, initial_temperature, cooling_factor=0.95, stopping_temperature=0.01,  max_iterations: int = 100000, cooling_method="exponential"):
    """
    Simulated Annealing algorithm for the Travelling Salesman Problem
    args:
        distance_matrix: a matrix of distances between cities
        sample_solution: a random solution
        initial_temperature: the initial temperature for the algorithm
        cooling_factor: the factor by which the temperature is reduced at each iteration
        stopping_temperature: the minimum temperature at which the algorithm stops
        cooling_method: the cooling method to use ("exponential", "linear", "custom_exponential", "sigmoid", "logarithmic", "fast_exponential", "fast_linear")
    returns:
        final_solution: a solution found by the algorithm
        final_distance: the distance of the final solution
    """
    current_solution = sample_solution.copy()
    current_distance = calculate_distance(current_solution, distance_matrix)
    final_solution = current_solution.copy()
    final_distance = current_distance
    iterations = 0
    
    temperature = initial_temperature
    
    while temperature > stopping_temperature and max_iterations > iterations and temperature > 0:
        neighbour_1 = np.random.randint(len(current_solution))
        neighbour_2 = np.random.randint(len(current_solution))
        
        while neighbour_2 == neighbour_1:
            neighbour_2 = np.random.randint(len(current_solution))
        
        new_solution = current_solution.copy()
        new_solution[neighbour_1], new_solution[neighbour_2] = new_solution[neighbour_2], new_solution[neighbour_1]
        new_distance = calculate_distance(new_solution, distance_matrix)
        
        delta = new_distance - current_distance
        
        if delta < 0 or np.exp(-delta/temperature) > np.random.rand():
            current_solution = new_solution.copy()
            current_distance = new_distance
        
        if current_distance < final_distance:
            final_solution = current_solution.copy()
            final_distance = current_distance
        
        iterations += 1
        
        if cooling_method == "exponential":
            temperature *= cooling_factor
        elif cooling_method == "linear":
            temperature -= cooling_factor
        elif cooling_method == "custom_exponential":
            temperature = initial_temperature * np.exp(-cooling_factor * iterations)
        elif cooling_method == "sigmoid":
            temperature = initial_temperature / (1 + np.exp(iterations / cooling_factor))
        elif cooling_method == "logarithmic":
            temperature = initial_temperature / np.log(iterations + 1)
        elif cooling_method == "fast_exponential":
            temperature = initial_temperature / (1 + cooling_factor * iterations)
        elif cooling_method == "fast_linear":
            temperature = initial_temperature * (1 - cooling_factor * iterations)
    
    return final_solution, final_distance