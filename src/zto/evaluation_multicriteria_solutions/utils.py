from zto.RandomNumberGenerator import RandomNumberGenerator
import copy
import math

generator = RandomNumberGenerator(1000)


class FlowShopSolution:
    def __init__(self, tasks_n, machines_m, execution_time, d):
        self.n = tasks_n
        self.m = machines_m
        self.p = execution_time
        self.d = d
        self.queue = [n for n in range(self.n)]
        self.C = None
        self.generate_random_solution()

    def generate_random_solution(self):
        """Generates a random solution by swapping positions in queue."""
        for n in range(self.n):
            pos_b = self._random_index_different_than(n)
            self.swap(n, pos_b)
        self.calc_C()

    def _random_index_different_than(self, n):
        pos_b = generator.nextInt(0, self.n - 1)
        while n == pos_b:
            pos_b = generator.nextInt(0, self.n - 1)
        return pos_b

    def swap(self, pos_a, pos_b):
        """Swaps two tasks in the queue."""
        self.queue[pos_a], self.queue[pos_b] = self.queue[pos_b], self.queue[pos_a]
        self.calc_C()

    def calc_C(self):
        """Calculates C matrix using queue and execution time."""
        C = [[0] * self.m for _ in range(self.n)]
        C[0][0] = self.p[self.queue[0]][0]
        for j in range(1, self.n):
            C[j][0] = C[j - 1][0] + self.p[self.queue[j]][0]
        for i in range(1, self.m):
            C[0][i] = C[0][i - 1] + self.p[self.queue[0]][i]
        for j in range(1, self.n):
            for i in range(1, self.m):
                C[j][i] = max(C[j - 1][i], C[j][i - 1]) + self.p[self.queue[j]][i]
        self.C = C

    def objective(self):
        """Calculates the objective function."""
        return self.C[-1][-1]

    def makespan(self):
        return self.objective()

    def total_flowtime(self):
        """Calculates total flow time."""
        return sum(row[-1] for row in self.C)

    def __ne__(self, other):
        """Checks inequality based on queue of tasks."""
        return self.queue != other.queue

    def __lt__(self, other):
        """Checks if the solution is better than another solution."""
        return  (self.makespan() <= other.makespan() and self.total_flowtime() < other.total_flowtime()) or (self.total_flowtime() <= other.total_flowtime() and self.makespan() < other.makespan())


    def generate_data(self):
        """Generates random execution times and due dates."""
        execution_time = [[generator.nextInt(1, 99) for _ in range(self.m)] for _ in range(self.n)]
        A = sum(sum(row) for row in execution_time)
        B = A // 2
        A = A // 6
        d = [generator.nextInt(A, B) for _ in range(self.n)]
        return execution_time, d
    
    def __repr__(self):
        return f'{self.queue}'
#
        #
class FlowShop:
    def __init__(self, tasks_n, machines_m):
        self.n = tasks_n
        self.m = machines_m
        self.execution_t  = [[generator.nextInt(1, 99) for _ in range(self.m)] for _ in range(self.n)]
        A = sum(sum(row) for row in self.execution_t)
        self.d =[generator.nextInt(A//2, A//6) for _ in range(self.n)]
        self.x = FlowShopSolution(self.n, self.m, self.execution_t, self.d)




    def gen_rand_solution_neighbour(self):
        """Generates a random neighbor solution."""
        x_tmp = copy.deepcopy(self.x)
        pos_a, pos_b = generator.nextInt(0, self.n - 1), generator.nextInt(0, self.n - 1)
        while pos_a == pos_b:
            pos_b = generator.nextInt(0, self.n - 1)
        x_tmp.swap(pos_a, pos_b)
        return x_tmp

    def calc_prob(self, f_x, f_x_tmp, t):
        """Calculates the probability of accepting worse solutions."""
        return math.exp(-(f_x_tmp - f_x) / t)

    def sim_annealing(self, iterations_n, seed=None):
        """Simulates annealing for n iterations."""
        if seed is not None:
            generator = RandomNumberGenerator(seed)
        P = [self.x]
        for _ in range(iterations_n):
            x_tmp = self.gen_rand_solution_neighbour()
            if x_tmp < self.x or generator.nextFloat(0, 1) < 0.7:
                self.x = x_tmp
                P.append(self.x)
        return P


