from src.solution import Solution, is_valid
from src.neighborhood import swap_plus, swap_minus, swap_both, voisin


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