import numpy as np
import random

np.random.seed(42)
random.seed(42)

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
        # i - 1 wraps around, so the way back to the first city is counted
        return sum([self.adjacency_mat[chromosome[i - 1], chromosome[i]] for i in range(len(chromosome))])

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

    def crossover(self, p_cross=0.1, two_point=True, uniform=False, sbx=False):
        children = []
        count, size = self.parents.shape
        for _ in range(len(self.bag)):
            if np.random.rand() > p_cross:
                children.append(list(self.parents[np.random.randint(count, size=1)[0]]))
            else:
                if two_point:
                    parent1, parent2 = self.parents[np.random.randint(count, size=2), :]
                    idx = np.random.choice(range(size), size=2, replace=False)
                    start, end = min(idx), max(idx)
                    child = [None] * size
                    child[start:end+1] = parent1[start:end+1]
                    pointer = 0
                    for i in range(size):
                        if child[i] is None:
                            while parent2[pointer] in child:
                                pointer += 1
                            child[i] = parent2[pointer]
                    children.append(child)

                if uniform:
                    parent1, parent2 = self.parents[np.random.randint(count, size=2), :]
                    kept = [city if np.random.rand() < 0.5 else None for city in parent1]
                    missing = (city for city in parent2 if city not in kept)  # each city exactly once
                    child = [next(missing) if city is None else city for city in kept]
                    children.append(child)

        return children


    def mutate(self, p_mut=0.1, p_cross=0.8, inversion=True, insertion=False, scramble=False):
        next_bag = []
        children = self.crossover(p_cross=p_cross)  # Perform mutations on crossover offspring
        for child in children:
            if np.random.rand() < p_mut:
                if inversion:
                    child = self.inversion(child)
                if insertion:
                    child = self.insertion(child)
                if scramble:
                    child = self.scramble(child)
            next_bag.append(child)
        return next_bag

    def inversion(self, chromosome):
        start, end = np.random.choice(len(chromosome), size=2, replace=False)
        if start > end:
            start, end = end, start
        chromosome[start:end+1] = chromosome[start:end+1][::-1]
        return chromosome

    def insertion(self, chromosome):
        gene = np.random.choice(len(chromosome))
        position = np.random.choice(len(chromosome))
        chromosome.insert(position, chromosome.pop(chromosome.index(gene)))
        return chromosome

    def scramble(self, chromosome):
        start, end = np.random.choice(len(chromosome), size=2, replace=False)
        if start > end:
            start, end = end, start
        genes = chromosome[start:end+1]
        np.random.shuffle(genes)
        chromosome[start:end+1] = genes
        return chromosome

    def swap(self, chromosome):
        a, b = np.random.choice(len(chromosome), 2)
        chromosome[a], chromosome[b] = chromosome[b], chromosome[a]
        return chromosome

    def evolve(self, generations, elitism=True, crowding=False):
        elite_count = int(self.elitism_rate * len(self.bag))
        for _ in range(generations):
            self.select()
            next_generation = self.mutate()

            if elitism:
                elites = self.bag[np.argsort([self.fitness(chromosome) for chromosome in self.bag])[:elite_count]]
                self.bag = np.concatenate((elites, next_generation), axis=0)
            else:
                self.bag = next_generation

            if crowding:
                self.crowding()

            if self.adaptive_mutation:
                self.update_mutation_rate()

            self.evaluate()

        return self.best, self.score
    
    def crowding(self):
        distances = np.zeros(len(self.bag))
        for i in range(len(self.bag)):
            for j in range(len(self.bag)):
                if i == j:
                    continue
                distances[i] += np.linalg.norm(self.bag[i] - self.bag[j])

        sorted_indices = np.argsort(distances)
        self.bag = self.bag[sorted_indices]

    def update_mutation_rate(self):
        mutation_rate = 1 / (2 * len(self.bag))
        self.mutation_rate = max(self.mutation_rate, mutation_rate)

    
def initial_population(cities, adjacency_mat, population_size):
    return Population(
        np.asarray([np.random.permutation(cities) for _ in range(population_size)]), 
        adjacency_mat
    )