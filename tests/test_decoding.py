from itertools import combinations

from src.solution import Solution, solution_initiale
from src.decoding import (
    construire_graphes,
    plus_long_chemin,
    decoder,
    est_faisable,
    calculer_depassement
)


instance = {
    "metadata": {"outline": [10, 10]},
    "components": [
        {"id": "A", "width": 4, "height": 3},
        {"id": "B", "width": 2, "height": 2},
        {"id": "C", "width": 3, "height": 4}
    ]
}


def creer_solution():
    return Solution(
        ["A", "B", "C"],
        ["B", "A", "C"]
    )

def test_construire_graphes():

    GH, GV = construire_graphes(creer_solution())

    assert GH == {
        "A": ["C"],
        "B": ["C"],
        "C": []
    }

    assert GV == {
        "A": [],
        "B": ["A"],
        "C": []
    }

def test_plus_long_chemin():

    s = creer_solution()

    GH, GV = construire_graphes(s)

    largeurs = {"A": 4, "B": 2, "C": 3}
    hauteurs = {"A": 3, "B": 2, "C": 4}

    x = plus_long_chemin(GH, largeurs, s.gamma_plus)
    y = plus_long_chemin(GV, hauteurs, s.gamma_minus)

    assert x == {"A": 0, "B": 0, "C": 4}
    assert y == {"A": 2, "B": 0, "C": 0}

def test_decoder():

    placement = decoder(creer_solution(), instance)

    positions = {
        c["id"]: (c["x"], c["y"])
        for c in placement["positions"]
    }

    assert positions == {
        "A": (0, 2),
        "B": (0, 0),
        "C": (4, 0)
    }

    assert placement["width"] == 7
    assert placement["height"] == 5
    assert placement["area"] == 35

def test_placement_faisable():

    placement = decoder(creer_solution(), instance)

    assert est_faisable(placement, instance)
    assert calculer_depassement(placement, instance) == (0, 0)


def test_placement_non_faisable():

    placement = decoder(creer_solution(), instance)

    petite_carte = {
        "metadata": {"outline": [5, 4]}
    }

    assert not est_faisable(placement, petite_carte)

    assert calculer_depassement(
        placement, petite_carte
    ) == (2, 1)

def test_absence_chevauchement():

    for seed in range(100):

        s = solution_initiale(instance, seed)

        placement = decoder(s, instance)

        for a, b in combinations(placement["positions"], 2):

            sans_chevauchement = (
                a["x"] + a["width"] <= b["x"]
                or b["x"] + b["width"] <= a["x"]
                or a["y"] + a["height"] <= b["y"]
                or b["y"] + b["height"] <= a["y"]
            )

            assert sans_chevauchement