import random
from src.solution import Solution


def copier_solution(solution):

    return Solution(
        solution.gamma_plus.copy(),
        solution.gamma_minus.copy(),
        solution.slack_x.copy(),
        solution.slack_y.copy()
    )


def swap_plus(solution, rng=None):

    rng = rng if rng is not None else random

    s = copier_solution(solution)

    i, j = rng.sample(
        range(len(s.gamma_plus)), 2
    )

    s.gamma_plus[i], s.gamma_plus[j] = (
        s.gamma_plus[j], s.gamma_plus[i]
    )

    return s


def swap_minus(solution, rng=None):

    rng = rng if rng is not None else random

    s = copier_solution(solution)

    i, j = rng.sample(
        range(len(s.gamma_minus)), 2
    )

    s.gamma_minus[i], s.gamma_minus[j] = (
        s.gamma_minus[j], s.gamma_minus[i]
    )

    return s


def swap_both(solution, rng=None):

    rng = rng if rng is not None else random

    s = copier_solution(solution)

    a, b = rng.sample(s.gamma_plus, 2)

    i = s.gamma_plus.index(a)
    j = s.gamma_plus.index(b)

    s.gamma_plus[i], s.gamma_plus[j] = (
        s.gamma_plus[j], s.gamma_plus[i]
    )

    i = s.gamma_minus.index(a)
    j = s.gamma_minus.index(b)

    s.gamma_minus[i], s.gamma_minus[j] = (
        s.gamma_minus[j], s.gamma_minus[i]
    )

    return s


def modifier_slack(solution, instance, axe, rng=None):

    rng = rng if rng is not None else random

    s = copier_solution(solution)

    # Choisir un composant aléatoirement
    c = rng.choice(s.gamma_plus)

    outline = instance.get("metadata", {}).get("outline")

    # Dimension de référence selon l'axe
    if outline is not None:
        limite = outline[0] if axe == "x" else outline[1]
    else:
        dimension = "width" if axe == "x" else "height"

        limite = sum(
            comp[dimension]
            for comp in instance["components"]
        )

    # Choisir le dictionnaire correspondant
    slack = s.slack_x if axe == "x" else s.slack_y

    ancien = slack.get(c, 0.0)

    # Variation entre 1 % et 5 % de la dimension
    pas = rng.uniform(
        0.01 * limite,
        0.05 * limite
    )

    # Augmentation ou diminution
    if ancien == 0:
        variation = pas
    else:
        variation = rng.choice([-pas, pas])

    # Garantir un espacement positif ou nul
    slack[c] = max(
        0.0,
        min(limite, ancien + variation)
    )

    return s


def modifier_slack_x(solution, instance, rng=None):

    return modifier_slack(
        solution, instance, "x", rng=rng
    )


def modifier_slack_y(solution, instance, rng=None):

    return modifier_slack(
        solution, instance, "y", rng=rng
    )


def voisin(solution, instance, rng=None):

    rng = rng if rng is not None else random

    mouvements = [
        swap_plus,
        swap_minus,
        swap_both
    ]

    metadata = instance.get("metadata", {})

    # Activer les nouveaux mouvements si des
    # contraintes thermiques ou de distance existent
    contraintes_actives = (
        bool(instance.get("thermal_pairs"))
        or instance.get(
            "d_max", metadata.get("d_max")
        ) is not None
    )

    if contraintes_actives:

        mouvements.extend([
            modifier_slack_x,
            modifier_slack_y
        ])

    mouvement = rng.choice(mouvements)

    if mouvement in (modifier_slack_x, modifier_slack_y):

        return mouvement(
            solution, instance, rng=rng
        )

    return mouvement(solution, rng=rng)