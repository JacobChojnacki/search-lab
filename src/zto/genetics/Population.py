import numpy as np

class Population:
    """
    Class representing a population in a genetic algorithm.
    """

    def __init__(self, bag, adjacency_mat, elitism_rate=0.1, tournament_size=3, adaptive_mutation=True,
                 initial_mut_rate=0.1):
        """
        Initialize the Population object.

        Parameters:
            bag (array-like): The initial population of chromosomes.
            adjacency_mat (numpy.ndarray): The adjacency matrix representing the distances between cities.
            elitism_rate (float): The percentage of elite individuals to be preserved in each generation.
            tournament_size (int): The size of the tournament selection pool.
            adaptive_mutation (bool): Flag indicating whether to use adaptive mutation rate.
            initial_mut_rate (float): The initial mutation rate.
        """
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
        """
        Calculate the fitness (total distance) of a chromosome.

        Parameters:
            chromosome (array-like): The chromosome to calculate the fitness for.

        Returns:
            float: The fitness value of the chromosome.
        """
        return sum([self.adjacency_mat[chromosome[i], chromosome[i + 1]] for i in range(len(chromosome) - 1)])

    def evaluate(self):
        """
        Evaluate the fitness of the population and update the best chromosome.

        Returns:
            numpy.ndarray: The normalized fitness values of the population.
        """
        distances = np.asarray([self.fitness(chromosome) for chromosome in self.bag])
        self.score = np.min(distances)
        self.best = self.bag[distances.tolist().index(self.score)]
        self.parents.append(self.best)
        if False in (distances[0] == distances):
            distances = np.max(distances) - distances
        return distances / np.sum(distances)

    def select(self, k=4):
        """
        Perform tournament selection to choose parents for the next generation.

        Parameters:
            k (int): The number of parents to select.

        Returns:
            None
        """
        fit = self.evaluate()
        while len(self.parents) < k:
            tournament_indices = np.random.choice(len(fit), size=self.tournament_size, replace=False)
            tournament_fitness = fit[tournament_indices]
            winner_index = tournament_indices[np.argmax(tournament_fitness)]
            if fit[winner_index] > np.random.rand():
                self.parents.append(self.bag[winner_index])
        self.parents = np.asarray(self.parents)

    def crossover(self, p_cross=0.1, two_point=True, uniform=False, sbx=False):
        """
        Perform crossover to generate offspring from selected parents.

        Parameters:
            p_cross (float): The probability of performing crossover for each offspring.
            two_point (bool): Flag indicating whether to use two-point crossover.
            uniform (bool): Flag indicating whether to use uniform crossover.
            sbx (bool): Flag indicating whether to use simulated binary crossover.

        Returns:
            list: The generated offspring.
        """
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
                    child = [parent1[i] if np.random.rand() < 0.5 else parent2[i] for i in range(size)]
                    children.append(child)

        return children

    def mutate(self, p_mut=0.1, inversion=True, insertion=False, scramble=False):
        """
        Perform mutation on the offspring.

        Parameters:
            p_mut (float): The probability of performing mutation for each offspring.
            inversion (bool): Flag indicating whether to use inversion mutation.
            insertion (bool): Flag indicating whether to use insertion mutation.
            scramble (bool): Flag indicating whether to use scramble mutation.

        Returns:
            list: The mutated offspring.
        """
        next_bag = []
        children = self.crossover(p_cross=0)  # Perform mutations on crossover offspring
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
        """
        Perform inversion mutation on a chromosome.

        Parameters:
            chromosome (array-like): The chromosome to mutate.

        Returns:
            list: The mutated chromosome.
        """
        start, end = np.random.choice(len(chromosome), size=2, replace=False)
        if start > end:
            start, end = end, start
        chromosome[start:end+1] = chromosome[start:end+1][::-1]
        return chromosome

    def insertion(self, chromosome):
        """
        Perform insertion mutation on a chromosome.

        Parameters:
            chromosome (array-like): The chromosome to mutate.

        Returns:
            list: The mutated chromosome.
        """
        gene = np.random.choice(len(chromosome))
        position = np.random.choice(len(chromosome))
        chromosome.insert(position, chromosome.pop(chromosome.index(gene)))
        return chromosome

    def scramble(self, chromosome):
        """
        Perform scramble mutation on a chromosome.

        Parameters:
            chromosome (array-like): The chromosome to mutate.

        Returns:
            list: The mutated chromosome.
        """
        start, end = np.random.choice(len(chromosome), size=2, replace=False)
        if start > end:
            start, end = end, start
        genes = chromosome[start:end+1]
        np.random.shuffle(genes)
        chromosome[start:end+1] = genes
        return chromosome

    def swap(self, chromosome):
        """
        Perform swap mutation on a chromosome.

        Parameters:
            chromosome (array-like): The chromosome to mutate.

        Returns:
            list: The mutated chromosome.
        """
        a, b = np.random.choice(len(chromosome), 2)
        chromosome[a], chromosome[b] = chromosome[b], chromosome[a]
        return chromosome

    def evolve(self, generations, elitism=True, crowding=False):
        """
        Evolve the population for a given number of generations.

        Parameters:
            generations (int): The number of generations to evolve.
            elitism (bool): Flag indicating whether to use elitism.
            crowding (bool): Flag indicating whether to use crowding.

        Returns:
            tuple: A tuple containing the best chromosome and its fitness score.
        """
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
        """
        Perform crowding selection to remove similar individuals from the population.

        Returns:
            None
        """
        distances = np.zeros(len(self.bag))
        for i in range(len(self.bag)):
            for j in range(len(self.bag)):
                if i == j:
                    continue
                distances[i] += np.linalg.norm(self.bag[i] - self.bag[j])

        sorted_indices = np.argsort(distances)
        self.bag = self.bag[sorted_indices]

    def update_mutation_rate(self):
        """
        Update the mutation rate based on the size of the population.

        Returns:
            None
        """
        mutation_rate = 1 / (2 * len(self.bag))
        self.mutation_rate = max(self.mutation_rate, mutation_rate)

    
def initial_population(cities, adjacency_mat, population_size):
    return Population(
        np.asarray([np.random.permutation(cities) for _ in range(population_size)]), 
        adjacency_mat
    )