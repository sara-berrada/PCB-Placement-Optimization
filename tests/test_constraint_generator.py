import random

import pytest

from src.data_generator import generate_instance
from src.constraint_generator import (
    reference_placement,
    generate_constraints,
    distance_bord_a_bord,
    generate_dmax,
)
from src.evaluation import evaluer_solution


@pytest.mark.parametrize("n", [10, 30, 75, 150, 300])
@pytest.mark.parametrize("seed", [42, 43, 44])
def test_generated_constraints(n, seed):
    instance = generate_instance(n, seed)

    assert instance["d_th"] > 0
    assert instance["d_max"] > 0
    assert len(instance["thermal_pairs"]) > 0

    ids = {c["id"] for c in instance["components"]}
    for a, b in instance["thermal_pairs"]:
        assert a in ids
        assert b in ids
        assert a != b


@pytest.mark.parametrize("n", [10, 30, 75, 150, 300])
@pytest.mark.parametrize("seed", [42, 43, 44])
def test_constraints_feasibility(n, seed):
    instance = generate_instance(n, seed)
    positions = reference_placement(
        instance["components"], instance["metadata"]["outline"]
    )
    result = evaluer_solution(positions, instance)

    assert result.est_dans_outline
    assert result.nb_chevauchements == 0
    assert result.nb_violations_thermiques == 0
    assert result.penalite_thermique == 0
    assert result.nb_violations_connexions == 0
    assert result.penalite_connexion == 0
    assert result.est_admissible


def test_constraints_reproducibility():
    instance = generate_instance(75, 42)
    assert generate_constraints(instance, seed=100) == generate_constraints(
        instance, seed=100
    )


def test_thermal_pairs_unique():
    instance = generate_instance(75, 42)
    pairs = [frozenset(pair) for pair in instance["thermal_pairs"]]
    assert len(pairs) == len(set(pairs))


def test_thermal_pairs_count():
    instance = generate_instance(75, 42)
    expected = max(1, round(0.10 * 75))
    assert 1 <= len(instance["thermal_pairs"]) <= expected


def test_enriched_instance_reproducibility():
    assert generate_instance(75, 42) == generate_instance(75, 42)


def test_constraints_random_state_preserved():
    instance = generate_instance(75, 42)
    state = random.getstate()
    generate_constraints(instance, seed=100)
    assert random.getstate() == state


def test_distance_diagonale():
    a = {"x": 0, "y": 0, "width": 2, "height": 2}
    b = {"x": 5, "y": 6, "width": 2, "height": 2}
    assert distance_bord_a_bord(a, b) == 5


def test_dmax_centres_et_terminaux():
    positions = [{"id": "A", "x": 0, "y": 0, "width": 2, "height": 2}]
    terminals = [{"id": "T", "x": 4, "y": 5}]
    assert generate_dmax(positions, terminals, [["A", "T"]]) == 5
