from src.solution import Solution
import math
from collections.abc import Mapping
from src.solution import Solution


def construire_graphes(solution):

    gamma_plus = solution.gamma_plus
    gamma_minus = solution.gamma_minus

    n = len(gamma_plus)

    GH = {c: [] for c in gamma_plus}
    GV = {c: [] for c in gamma_plus}

    pos_minus = {
        c: i for i, c in enumerate(gamma_minus)
    }

    for i in range(n):
        for j in range(i + 1, n):

            a = gamma_plus[i]
            b = gamma_plus[j]

            if pos_minus[a] < pos_minus[b]:
                GH[a].append(b)

            else:
                GV[b].append(a)

    return GH, GV


def plus_long_chemin(graphe, poids, ordre, slack=None):

    if slack is None:
        slack = {}

    distances = {c: 0 for c in graphe}

    for u in ordre:

        # Ajouter l'espacement propre au composant
        distances[u] += slack.get(u, 0)

        for v in graphe[u]:

            distances[v] = max(
                distances[v],
                distances[u] + poids[u]
            )

    return distances

def decoder(solution, instance):

    GH, GV = construire_graphes(solution)

    largeurs = {
        c["id"]: c["width"]
        for c in instance["components"]
    }

    hauteurs = {
        c["id"]: c["height"]
        for c in instance["components"]
    }

    # Positions horizontales
    x = plus_long_chemin(
        GH,
        largeurs,
        solution.gamma_plus,
        solution.slack_x
    )

    # Positions verticales
    y = plus_long_chemin(
        GV,
        hauteurs,
        solution.gamma_minus,
        solution.slack_y
    )

    positions = []

    for c in solution.gamma_plus:

        positions.append({
            "id": c,
            "x": x[c],
            "y": y[c],
            "width": largeurs[c],
            "height": hauteurs[c]
        })

    W = max(x[c] + largeurs[c] for c in x)

    H = max(y[c] + hauteurs[c] for c in y)

    return {
        "positions": positions,
        "width": W,
        "height": H,
        "area": W * H
    }

def est_faisable(placement, instance):

    W_pcb, H_pcb = instance["metadata"]["outline"]

    W = placement["width"]
    H = placement["height"]

    return W <= W_pcb and H <= H_pcb


def calculer_depassement(placement, instance):

    W_pcb, H_pcb = instance["metadata"]["outline"]

    depassement_x = max(0, placement["width"] - W_pcb)
    depassement_y = max(0, placement["height"] - H_pcb)

    return depassement_x, depassement_y


def positions(instance, solution):

    return decoder(solution, instance)["positions"]