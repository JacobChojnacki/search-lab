from zto.RandomNumberGenerator import RandomNumberGenerator
from itertools import permutations
import numpy as np
from time import time
import pandas as pd
import os 

def timer_func(func):
    # This function shows the execution time of 
    # the function object passed
    def wrap_func(*args, **kwargs):
        t1 = time()
        result = func(*args, **kwargs)
        return result, abs(time() - t1)
    return wrap_func

def get_distance(distances, path, come_back=False):
    # for k in range(len(path)):
    #     print(k, end=' ')
    #     print([path[k],path[(k+1)%len(path)]], distances[path[k]][path[(k+1)%len(path)]])
    if come_back:
        return sum(distances[path[k]][path[(k+1)%len(path)]] for k in range(len(path)))
    else: 
        return sum(distances[path[k]][path[(k+1)%len(path)]] for k in range(len(path)-1))

def tsp_shortest_path(distances):
    # Step 1: Find the shortest path starting from node 0
    path = [0]
    distances = np.array(distances, np.float32)
    np.fill_diagonal(distances, np.inf)
    for _ in range(distances.shape[0]-1):
        current_node = path[-1]
        row = distances[current_node]
        row[current_node] = np.inf # set current node distance to infinity to avoid self-loops
        for node in path:
            row[node] = np.inf # set distance to already visited nodes to infinity
        next_node = np.argmin(row)
        path.append(next_node)
    return path, get_distance(distances, path, True)


    
@timer_func
def tsp_brutal(dist_matrix):
    n = len(dist_matrix)
    shortest_path, threshold = tsp_shortest_path(dist_matrix)
    remaining = [[0, i]for i in range(1, n) if get_distance(dist_matrix, [0, i]) < threshold]
    tmp = []
    for _ in range(1, len(dist_matrix)-1):
        tmp = {}
        for node in range(len(remaining)):
            for i in range(1, n):
                if i not in remaining[node]:
                    tmp[tuple(list(remaining[node]) +[i])] = get_distance(dist_matrix, list(remaining[node])+[i], come_back=True)               

        remaining = list(tmp.keys())
    
    tmp = dict(sorted(tmp.items(), key=lambda item: item[1]))

    shortest_path, threshold  =  list(tmp.keys())[0], list(tmp.values())[0]
    return shortest_path, threshold  

@timer_func
def tsp_bnb(dist_matrix):
    n = len(dist_matrix)
    shortest_path, threshold = tsp_shortest_path(dist_matrix)
    remaining = [[0, i]for i in range(1, n) if get_distance(dist_matrix, [0, i]) < threshold]
    tmp = []
    for _ in range(1, len(dist_matrix)-1):
        tmp = {}
        for node in range(len(remaining)):
            for i in range(1, n):
                if i not in remaining[node] and get_distance(dist_matrix, list(remaining[node])+[i], come_back=False) < threshold:
                    tmp[tuple(list(remaining[node]) +[i])] = get_distance(dist_matrix, list(remaining[node])+[i],True)               

        remaining = list(tmp.keys())

    if len(tmp)>0:
        tmp = dict(sorted(tmp.items(), key=lambda item: item[1]))

        if list(tmp.values())[0] < threshold:

            shortest_path, threshold  =  list(tmp.keys())[0], list(tmp.values())[0]
    return shortest_path, threshold   

@timer_func
def tsp_branch_and_bound_beam_search(dist_matrix, k):
    n = len(dist_matrix)
    shortest_path, threshold = tsp_shortest_path(dist_matrix)
    remaining = [[0, i]for i in range(1, n) if get_distance(dist_matrix, [0, i]) < threshold]
    tmp = []
    for _ in range(1, len(dist_matrix)-1):
        tmp = {}
        for node in range(len(remaining)):
            for i in range(1, n):
                if i not in remaining[node] and get_distance(dist_matrix, list(remaining[node])+[i], come_back=False) < threshold:
                    tmp[tuple(list(remaining[node]) +[i])] = get_distance(dist_matrix, list(remaining[node])+[i], come_back=True)               
        tmp = dict(sorted(tmp.items(), key=lambda item: item[1]))
        remaining = list(tmp.keys())[0:k]
    if len(tmp)>0:
        shortest_path, threshold  =  list(tmp.keys())[0], list(tmp.values())[0]
    return shortest_path, threshold

def tsp_branch_and_bound_2(matrix):
    n = len(matrix)
    initial_node = (0, [0], list(range(1, n)))
    priority_queue = [initial_node]
    best_path = None
    best_length = float('inf')
    while priority_queue:
        priority_queue = sorted(priority_queue)
        bound, path_so_far, remaining_nodes = priority_queue.pop(0)
        if bound >= best_length:
            continue
        if not remaining_nodes:
            length = matrix[path_so_far[-1]][0] + sum(matrix[path_so_far[i]][path_so_far[(i+1) % n]] for i in range(n-1))
            if length < best_length:
                best_path = path_so_far
                best_length = length
        else:
            for i in range(len(remaining_nodes)):
                next_node = remaining_nodes[i]
                new_path_so_far = path_so_far + [next_node]
                new_remaining_nodes = remaining_nodes[:i] + remaining_nodes[i+1:]
                new_bound = bound + matrix[path_so_far[-1]][next_node]
                if new_remaining_nodes:
                    new_bound += min(matrix[new_path_so_far[-1]][k] for k in new_remaining_nodes)
                priority_queue.append((new_bound, new_path_so_far, new_remaining_nodes))
    best_path.append(0)
    return best_path, best_length

# # distance_matrix = [[11, 13, 10, 2, 22], [10, 5, 16, 17, 30], [21, 14, 19, 24, 18], [11, 20, 19, 3, 15], [6, 8, 16, 8, 24]]
# distance_matrix = [[1,2,3], [3,4,5], [1,10,7]]
# print(tsp_brutal(distance_matrix))
# print(tsp_bruteforce(distance_matrix))
# print(tsp_bruteforce(distance_matrix, tsp_bnb(distance_matrix)[0][0]))