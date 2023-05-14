import itertools
from TSP_Algorithms.helper_functions import timer

@timer
def brute_force(distances):
    '''
    A brute force solution is a solution that tries all possible permutations of the cities
    args:
        distances: a matrix of distances between cities
    returns:
        min_permutation: a permutation with the minimum distance
        min_distance: the minimum distance
    '''
    # Get amount of cities
    n = len(distances)
    # Get min distance
    min_distance = float('inf')
    min_permutation = None
    # iterate through all possible permutations of the vertices
    for permutation in itertools.permutations(range(n)):
        distance = distances[permutation[-1]][permutation[0]]  # distance from last to first city
        for i in range(n - 1):
            distance += distances[permutation[i]][permutation[i+1]]
        if distance < min_distance:
            min_distance = distance
            min_permutation = permutation + (permutation[0],)
    return min_permutation, min_distance