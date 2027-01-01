from src.neighborhood import (
    modifier_slack_x,
    modifier_slack_y
)
from src.solution import (
    Solution,
    solution_initiale,
    is_valid
)

from src.neighborhood import (
    swap_plus,
    swap_minus,
    swap_both,
    modifier_slack_x,
    modifier_slack_y,
    voisin
)
import random

instance = {
    "components": [
        {"id": "A"},
        {"id": "B"},
        {"id": "C"},
        {"id": "D"}
    ]
}


def creer_solution():
    return Solution(
        ["A", "B", "C", "D"],
        ["B", "D", "A", "C"]
    )


def test_swap_plus():
    s = creer_solution()
    v = swap_plus(s)

    assert v.gamma_plus != s.gamma_plus
    assert v.gamma_minus == s.gamma_minus
    assert is_valid(v, instance)


def test_swap_minus():
    s = creer_solution()
    v = swap_minus(s)

    assert v.gamma_plus == s.gamma_plus
    assert v.gamma_minus != s.gamma_minus
    assert is_valid(v, instance)


def test_swap_both():
    s = creer_solution()
    v = swap_both(s)

    assert v.gamma_plus != s.gamma_plus
    assert v.gamma_minus != s.gamma_minus
    assert is_valid(v, instance)

    # Vérifier que les mêmes composants sont échangés
    modifies_plus = {
        a for a, b in zip(s.gamma_plus, v.gamma_plus)
        if a != b
    }

    modifies_minus = {
        a for a, b in zip(s.gamma_minus, v.gamma_minus)
        if a != b
    }

    assert len(modifies_plus) == 2
    assert modifies_plus == modifies_minus


def test_voisin():
    s = creer_solution()

    for _ in range(100):
        v = voisin(s, instance)

        assert is_valid(v, instance)
        assert v != s


def test_solution_originale():
    s = creer_solution()

    swap_plus(s)
    swap_minus(s)
    swap_both(s)
    voisin(s, instance)

    assert s == creer_solution()


def test_modifier_slack_x():

    inst = {
        "metadata": {"outline": [100, 100]},
        "components": [
            {"id": "A", "width": 10, "height": 10},
            {"id": "B", "width": 10, "height": 10}
        ]
    }

    s = solution_initiale(inst, seed=42)

    voisin = modifier_slack_x(s, inst)

    assert voisin.gamma_plus == s.gamma_plus
    assert voisin.gamma_minus == s.gamma_minus

    assert voisin.slack_x != s.slack_x
    assert voisin.slack_y == s.slack_y

    assert is_valid(voisin, inst)


def test_modifier_slack_y():

    inst = {
        "metadata": {"outline": [100, 100]},
        "components": [
            {"id": "A", "width": 10, "height": 10},
            {"id": "B", "width": 10, "height": 10}
        ]
    }

    s = solution_initiale(inst, seed=42)

    voisin = modifier_slack_y(s, inst)

    assert voisin.gamma_plus == s.gamma_plus
    assert voisin.gamma_minus == s.gamma_minus

    assert voisin.slack_y != s.slack_y
    assert voisin.slack_x == s.slack_x

    assert is_valid(voisin, inst)

def test_swap_conserve_slacks():

    s = Solution(
        ["A", "B"],
        ["A", "B"],
        slack_x={"A": 3, "B": 5},
        slack_y={"A": 2, "B": 4}
    )

    for mouvement in [swap_plus, swap_minus, swap_both]:

        voisin = mouvement(s)

        assert voisin.slack_x == s.slack_x
        assert voisin.slack_y == s.slack_y

        assert voisin.slack_x is not s.slack_x
        assert voisin.slack_y is not s.slack_y

def test_sequence_voisins_reproductible():

    s1 = solution_initiale(instance, seed=42)
    s2 = solution_initiale(instance, seed=42)

    rng1 = random.Random(100)
    rng2 = random.Random(100)

    for _ in range(100):

        s1 = voisin(s1, instance, rng=rng1)
        s2 = voisin(s2, instance, rng=rng2)

        assert s1 == s2

def test_voisin_random_state_preserved():

    s = solution_initiale(instance, seed=42)

    rng = random.Random(100)

    etat_avant = random.getstate()

    voisin(s, instance, rng=rng)

    etat_apres = random.getstate()

    assert etat_avant == etat_apres

def test_voisinage_enrichi_reproductible():

    inst = {
        "metadata": {"outline": [100, 100]},
        "components": [
            {"id": "A", "width": 10, "height": 10},
            {"id": "B", "width": 15, "height": 10},
            {"id": "C", "width": 10, "height": 20}
        ],
        "d_max": 30
    }

    s1 = solution_initiale(inst, seed=42)
    s2 = solution_initiale(inst, seed=42)

    rng1 = random.Random(100)
    rng2 = random.Random(100)

    for _ in range(100):

        s1 = voisin(s1, inst, rng=rng1)
        s2 = voisin(s2, inst, rng=rng2)

        assert s1 == s2
        assert is_valid(s1, inst)