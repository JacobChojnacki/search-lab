import copy
import matplotlib.pyplot as plt
import utils


def generate_pareto_front(problem, iterations=100, seed=None):
    """Generates Pareto front using simulated annealing."""
    solutions = problem.sim_annealing(iterations, seed)
    pareto_front = copy.copy(solutions)

    for solution in solutions:
        if solution in pareto_front:
            for other_solution in pareto_front:
                if solution != other_solution and other_solution < solution:
                    pareto_front.remove(solution)
                    break
    pareto_front.sort(key=lambda x: x.makespan(), reverse=True)

    return solutions, pareto_front


def generate_vectors(solutions):
    """Generates makespan and total_flowtime vectors for given solutions."""
    makespans = [solution.makespan() for solution in solutions]
    total_flowtimes = [solution.total_flowtime() for solution in solutions]

    return makespans, total_flowtimes


def generate_Z(pareto_front):
    """Generates z1 and z2 values for HVI calculation."""
    z1 = pareto_front[0].makespan() * 1.3
    z2 = pareto_front[-1].total_flowtime() * 1.3

    return int(z1), int(z2)


def calculate_HVI(pareto_front, z1, z2):
    """Calculates Hypervolume Indicator (HVI)."""
    hvi = sum(
        (z1 - pareto_front[i].makespan()) * (pareto_front[i + 1].total_flowtime() - pareto_front[i].total_flowtime())
        for i in range(len(pareto_front) - 1))
    hvi += (z1 - pareto_front[-1].makespan()) * (z2 - pareto_front[-1].total_flowtime())

    return hvi

def scatter_plot_pareto(P, F, z1, z2, hvi, iterations):
    """Generates a scatter plot for Pareto front and HVI."""
    makespans, total_flowtimes = generate_vectors(P)

    fig, ax = plt.subplots()
    ax.scatter(makespans, total_flowtimes, c='b', label='Pareto Front')
    ax.plot([z1, z2], [z2, z2], 'r--', label='Z2')
    ax.plot([z1, z1], [z2, z1], 'g--', label='Z1')

    ax.set_xlabel('Makespan')
    ax.set_ylabel('Total Flowtime')
    ax.set_title(f'Pareto Front and HVI - Iterations: {iterations}')
    ax.legend()

    plt.show()


def scatter_plot_pareto_2d(P, F, z1, z2, hvi, iterations):
    """Generates a scatter plot for Pareto front in 2D."""
    makespans, total_flowtimes = generate_vectors(P)

    fig, ax = plt.subplots()
    ax.scatter(makespans, total_flowtimes, c='b', label='Pareto Front')
    ax.plot([z1, z2], [z2, z2], 'r--', label='Z2')
    ax.plot([z1, z1], [z2, z1], 'g--', label='Z1')

    ax.set_xlabel('Makespan')
    ax.set_ylabel('Total Flowtime')
    ax.set_title(f'Pareto Front - Iterations: {iterations}')
    ax.legend()

    plt.show()
if __name__ == '__main__':
    it = [2 ** i * 100 for i in range(5)]
    n = 10
    m = 3

    problem = utils.FlowShop(n, m)
    
    for idx, i in enumerate(it):
        problem_temp = copy.deepcopy(problem)
        P, F = generate_pareto_front(problem_temp, i, 10)
        if idx == 0:
            z1, z2 = generate_Z(F)
        hvi = calculate_HVI(F, z1, z2)

    scatter_plot_pareto(P, F, z1, z2, hvi, i)
    scatter_plot_pareto_2d(P, F, z1, z2, hvi, i)
