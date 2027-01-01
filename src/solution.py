import random
import math
from dataclasses import dataclass, field


@dataclass
class Solution:

    gamma_plus: list[str]
    gamma_minus: list[str]

    slack_x: dict[str, float] = field(default_factory=dict)
    slack_y: dict[str, float] = field(default_factory=dict)


def solution_initiale(instance, seed=None):

    rng = random.Random(seed)

    ids = [c["id"] for c in instance["components"]]

    gamma_plus = ids.copy()
    gamma_minus = ids.copy()

    rng.shuffle(gamma_plus)
    rng.shuffle(gamma_minus)

    slack_x = {c: 0.0 for c in ids}
    slack_y = {c: 0.0 for c in ids}

    return Solution(
        gamma_plus,
        gamma_minus,
        slack_x,
        slack_y
    )


def is_valid(solution, instance):

    ids = {c["id"] for c in instance["components"]}
    n = len(ids)

    return (
        len(solution.gamma_plus) == n
        and len(solution.gamma_minus) == n
        and set(solution.gamma_plus) == ids
        and set(solution.gamma_minus) == ids

        and set(solution.slack_x).issubset(ids)
        and set(solution.slack_y).issubset(ids)

        and all(
            math.isfinite(v) and v >= 0
            for v in solution.slack_x.values()
        )

        and all(
            math.isfinite(v) and v >= 0
            for v in solution.slack_y.values()
        )
    )