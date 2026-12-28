import random
from dataclasses import dataclass

@dataclass
class Solution:
    gamma_plus: list[str]
    gamma_minus: list[str]


def solution_initiale(instance, seed=None):

    rng = random.Random(seed)

    ids = [c["id"] for c in instance["components"]]

    gamma_plus = ids.copy()
    gamma_minus = ids.copy()

    rng.shuffle(gamma_plus)
    rng.shuffle(gamma_minus)

    return Solution(gamma_plus, gamma_minus)

def is_valid(solution, instance):

    ids = {c["id"] for c in instance["components"]}
    n = len(ids)

    return (
        len(solution.gamma_plus) == n
        and len(solution.gamma_minus) == n
        and set(solution.gamma_plus) == ids
        and set(solution.gamma_minus) == ids
    )

