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