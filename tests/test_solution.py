from src.solution import Solution, solution_initiale, is_valid


instance = {
    "components": [
        {"id": "A"},
        {"id": "B"},
        {"id": "C"},
        {"id": "D"}
    ]
}


def test_solution_initiale():
    s = solution_initiale(instance, seed=42)

    assert is_valid(s, instance)


def test_reproductibilite():
    s1 = solution_initiale(instance, seed=42)
    s2 = solution_initiale(instance, seed=42)

    assert s1 == s2


def test_solution_valide():
    s = Solution(
        ["A", "B", "C", "D"],
        ["B", "D", "A", "C"]
    )

    assert is_valid(s, instance)


def test_solution_invalide():
    s = Solution(
        ["A", "B", "B", "D"],
        ["B", "D", "A", "C"]
    )

    assert not is_valid(s, instance)


def test_initialisation_slacks():

    s = solution_initiale(instance, seed=42)

    ids = {c["id"] for c in instance["components"]}

    assert set(s.slack_x) == ids
    assert set(s.slack_y) == ids

    assert all(v == 0 for v in s.slack_x.values())
    assert all(v == 0 for v in s.slack_y.values())

    assert is_valid(s, instance)


def test_slack_negatif():

    s = solution_initiale(instance, seed=42)

    c = s.gamma_plus[0]
    s.slack_x[c] = -5

    assert not is_valid(s, instance)


def test_slack_positif():

    s = solution_initiale(instance, seed=42)

    c = s.gamma_plus[0]

    s.slack_x[c] = 3
    s.slack_y[c] = 4

    assert is_valid(s, instance)