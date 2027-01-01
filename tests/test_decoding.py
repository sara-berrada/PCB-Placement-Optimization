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



def test_sans_contrainte_thermique():

    s = creer_solution()

    ancien = decoder(s, instance)

    nouvelle_instance = {
        **instance,
        "thermal_pairs": [],
        "d_th": 10
    }

    nouveau = decoder(s, nouvelle_instance)

    assert ancien == nouveau


def test_decoder_slack_horizontal():

    inst = {
        "metadata": {"outline": [20, 20]},
        "components": [
            {"id": "A", "width": 4, "height": 2},
            {"id": "B", "width": 2, "height": 2}
        ]
    }

    s = Solution(
        ["A", "B"],
        ["A", "B"],
        slack_x={"B": 3}
    )

    placement = decoder(s, inst)

    pos = {
        c["id"]: c for c in placement["positions"]
    }

    assert pos["A"]["x"] == 0
    assert pos["B"]["x"] == 7

    assert placement["width"] == 9

def test_decoder_placement_diagonal():

    inst = {
        "metadata": {"outline": [20, 20]},
        "components": [
            {"id": "A", "width": 2, "height": 2},
            {"id": "B", "width": 2, "height": 2}
        ]
    }

    s = Solution(
        ["A", "B"],
        ["A", "B"],
        slack_x={"B": 3},
        slack_y={"B": 6}
    )

    placement = decoder(s, inst)

    pos = {
        c["id"]: c for c in placement["positions"]
    }

    assert pos["A"]["x"] == 0
    assert pos["A"]["y"] == 0

    assert pos["B"]["x"] == 5
    assert pos["B"]["y"] == 6

    gx = pos["B"]["x"] - (
        pos["A"]["x"] + pos["A"]["width"]
    )

    gy = pos["B"]["y"] - (
        pos["A"]["y"] + pos["A"]["height"]
    )

    distance = (gx**2 + gy**2)**0.5

    assert gx == 3
    assert gy == 4
    assert distance == 5

def test_non_chevauchement_avec_slacks():

    for seed in range(100):

        s = solution_initiale(instance, seed)

        for c in s.gamma_plus:
            s.slack_x[c] = 2
            s.slack_y[c] = 3

        placement = decoder(s, instance)

        for a, b in combinations(
            placement["positions"], 2
        ):

            sans_chevauchement = (
                a["x"] + a["width"] <= b["x"]
                or b["x"] + b["width"] <= a["x"]
                or a["y"] + a["height"] <= b["y"]
                or b["y"] + b["height"] <= a["y"]
            )

            assert sans_chevauchement