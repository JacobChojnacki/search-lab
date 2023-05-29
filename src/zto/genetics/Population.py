import numpy as np

class Population():
    def __init__(self, bag, adjacency_mat, elitism_rate=0.1, tournament_size=3, adaptive_mutation=True, initial_mut_rate=0.1):
        self.bag = bag
        self.parents = []
        self.score = 0
        self.best = None
        self.adjacency_mat = adjacency_mat
        self.elitism_rate = elitism_rate
        self.tournament_size = tournament_size
        self.adaptive_mutation = adaptive_mutation
        self.mutation_rate = initial_mut_rate

    def fitness(self, chromosome):
        return sum([self.adjacency_mat[chromosome[i], chromosome[i + 1]] for i in range(len(chromosome) - 1)])

    def evaluate(self):
        distances = np.asarray([self.fitness(chromosome) for chromosome in self.bag])
        self.score = np.min(distances)
        self.best = self.bag[distances.tolist().index(self.score)]
        self.parents.append(self.best)
        if False in (distances[0] == distances):
            distances = np.max(distances) - distances
        return distances / np.sum(distances)

    def select(self, k=4):
        fit = self.evaluate()
        while len(self.parents) < k:
            tournament_indices = np.random.choice(len(fit), size=self.tournament_size, replace=False)
            tournament_fitness = fit[tournament_indices]
            winner_index = tournament_indices[np.argmax(tournament_fitness)]
            if fit[winner_index] > np.random.rand():
                self.parents.append(self.bag[winner_index])
        self.parents = np.asarray(self.parents)

    def crossover(self, p_cross=0.1):
        children = []
        count, size = self.parents.shape
        for _ in range(len(self.bag)):
            if np.random.rand() > p_cross:
                children.append(list(self.parents[np.random.randint(count, size=1)[0]]))
            else:
                parent1, parent2 = self.parents[np.random.randint(count, size=2), :]
                idx = np.random.choice(range(size), size=2, replace=False)
                start, end = min(idx), max(idx)
                child = [None] * size
                for i in range(start, end + 1, 1):
                    child[i] = parent1[i]
                pointer = 0
                for i in range(size):
                    if child[i] is None:
                        while parent2[pointer] in child:
                            pointer += 1
                        child[i] = parent2[pointer]
                children.append(child)
        return children

    def mutate(self, p_cross=0.1):
        next_bag = []
        children = self.crossover(p_cross)
        for child in children:
            if np.random.rand() < self.mutation_rate:
                next_bag.append(self.swap(child))
            else:
                next_bag.append(child)
        return next_bag

    def swap(self, chromosome):
        a, b = np.random.choice(len(chromosome), 2)
        chromosome[a], chromosome[b] = chromosome[b], chromosome[a]
        return chromosome

    def evolve(self, generations):
        elite_count = int(self.elitism_rate * len(self.bag))
        for _ in range(generations):
            self.select()
            next_generation = self.mutate()
            elites = self.bag[np.argsort([self.fitness(chromosome) for chromosome in self.bag])[:elite_count]]
            self.bag = np.concatenate((elites, next_generation), axis=0)

            if self.adaptive_mutation:
                self.update_mutation_rate()

        return self.best, self.score

    def update_mutation_rate(self):
        mutation_rate = 1 / (2 * len(self.bag))
        self.mutation_rate = max(self.mutation_rate, mutation_rate)




    
def initial_population(cities, adjacency_mat, population_size):
    return Population(
        np.asarray([np.random.permutation(cities) for _ in range(population_size)]), 
        adjacency_mat
    )