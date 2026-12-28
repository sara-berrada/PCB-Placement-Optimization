import random
from src.solution import Solution


def swap_plus(solution):

    gamma_plus = solution.gamma_plus.copy()
    gamma_minus = solution.gamma_minus.copy()

    i, j = random.sample(range(len(gamma_plus)), 2)

    gamma_plus[i], gamma_plus[j] = gamma_plus[j], gamma_plus[i]

    return Solution(gamma_plus, gamma_minus)

def swap_minus(solution):

    gamma_plus = solution.gamma_plus.copy()
    gamma_minus = solution.gamma_minus.copy()

    i, j = random.sample(range(len(gamma_minus)), 2)

    gamma_minus[i], gamma_minus[j] = gamma_minus[j], gamma_minus[i]

    return Solution(gamma_plus, gamma_minus)

def swap_both(solution):

    gamma_plus = solution.gamma_plus.copy()
    gamma_minus = solution.gamma_minus.copy()

    a, b = random.sample(gamma_plus, 2)

    i = gamma_plus.index(a)
    j = gamma_plus.index(b)

    gamma_plus[i], gamma_plus[j] = gamma_plus[j], gamma_plus[i]

    i = gamma_minus.index(a)
    j = gamma_minus.index(b)

    gamma_minus[i], gamma_minus[j] = gamma_minus[j], gamma_minus[i]

    return Solution(gamma_plus, gamma_minus)

def voisin(solution, instance):

    mouvement = random.choice([
        swap_plus,
        swap_minus,
        swap_both
    ])

    return mouvement(solution)


