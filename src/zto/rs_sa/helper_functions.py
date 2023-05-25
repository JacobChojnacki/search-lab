import numpy as np
import random
from typing import List, Tuple
import time
from functools import wraps
import seaborn as sns
import matplotlib.pyplot as plt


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

def calculate_distance(solution: List[int], distance_matrix: np.array) -> int:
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


# ------------------ Plotting Functions ---------------------------- #


# ------------------ Function to plot the distance matrix ---------------------------- #

# Function to plotting the average distance for each algorithm
def plot_distance(df_distance, title):
    # Set style to whitegrid and color palette to husl
    sns.set_style("whitegrid")
    sns.set_palette("husl")

    # Set figure size
    plt.figure(figsize=(12, 6))

    # Create the barplot using Seaborn
    ax = sns.barplot(x=df_distance.index, y=df_distance['Distance'], ci=None)

    # Set the title and axis labels
    plt.title('Distances between Cities', fontsize=20, fontweight='bold', pad=20)
    plt.xlabel('Algorithm', fontsize=14, fontweight='bold', labelpad=10)
    plt.ylabel('Distance (km)', fontsize=14, fontweight='bold', labelpad=10)

    # Customize the tick labels and font size
    plt.xticks(rotation=45, ha='right', fontsize=12)
    plt.yticks(fontsize=12)

    # Add horizontal grid lines
    ax.yaxis.grid(True, linestyle='--', alpha=0.7)

    # Remove the top and right spines
    sns.despine(top=True, right=True)

    # Add value labels to the bars
    for p in ax.patches:
        ax.annotate(format(p.get_height(), '.0f'),
                    (p.get_x() + p.get_width() / 2, p.get_height()),
                    ha='center', va='bottom', fontsize=12, fontweight='bold')

    # Add a horizontal line at y=0 for better visual separation
    plt.axhline(y=0, color='gray', alpha=0.7)

    # Save the plot
    # plt.savefig(f'./Images/{title}_barplot.png', dpi=300, bbox_inches='tight')

    # Show the plot
    plt.show()

# ------------------ Function to plot the average time for each algorithm ---------------------------- #

# Function to plot the time taken by each algorithm
def plot_time(df_time, title):
        # Set style and color palette
    sns.set_style("whitegrid")
    sns.set_palette("pastel")

    # Create figure and axes
    fig, ax = plt.subplots(figsize=(8, 8))

    # Define data
    sizes = df_time['Time']
    labels = df_time.index

    # Plot pie chart
    wedges, texts, autotexts = ax.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, pctdistance=0.85, textprops={'fontsize': 14})

    # Set title and legend
    ax.set_title('Algorithm Execution Time', fontsize=18, fontweight='bold')
    ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))

    # Change font size of text in wedges and autotexts
    for text in texts:
        text.set_fontsize(14)
    for autotext in autotexts:
        autotext.set_fontsize(14)

    # Save the plot
    # plt.savefig(f'./Images/{title}.png', dpi=300, bbox_inches='tight')
    # Show plot
    plt.show()

# ------------------ Function to plot the average distance for each algorithm for different cooling methods ---------------------------- #

    
# Function to plot the results of the different cooling methods
def plot_cooling_methods(Simulated_Annealing, title='Average Distance for Different Cooling Methods'):
    # Calculate the average distance for each cooling method
    average_distances = Simulated_Annealing.mean(axis=0).sort_values()

    # Plotting the bar chart
    plt.figure(figsize=(10, 5))
    ax = sns.barplot(x=average_distances.index, y=average_distances.values, palette='Blues')

    # Adding annotations
    for i, distance in enumerate(average_distances):
        ax.annotate(f"{distance:.2f}", (i, distance), ha='center', va='bottom', color='black')

    # Formatting the plot
    ax.set_title('Average Distance for Different Cooling Methods')
    ax.set_ylabel('Distance')
    ax.set_xlabel('Cooling Method')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    plt.xticks(rotation=45)
    # plt.savefig(f'./Images/{title}.png', dpi=300, bbox_inches='tight')
    # Display the plot
    plt.show()