import json
import pytest
import random

from collections import Counter

from src.data_generator import (
    generate_instance,
    calibrate,
    is_feasible
)


@pytest.mark.parametrize("n", [10, 25, 75, 150, 300])
@pytest.mark.parametrize("seed", [42, 43, 44])
def test_generated_instance(n, seed):

    instance = generate_instance(n, seed)
    params = calibrate(n)

    components = instance["components"]
    terminals = instance["terminals"]
    nets = instance["nets"]
    outline = instance["metadata"]["outline"]

    assert len(components) == n
    assert len(terminals) == params["n_terminals"]
    assert len(nets) == params["n_nets"]

    ids = {
        c["id"] for c in components + terminals
    }

    assert len(ids) == len(components) + len(terminals)

    for net in nets:
        assert len(net) >= 2
        assert set(net).issubset(ids)
        assert len(net) == len(set(net))

    occurrences = Counter(
        member for net in nets for member in net
    )

    for c in components:
        assert occurrences[c["id"]] >= 1

    for t in terminals:
        assert occurrences[t["id"]] == 1

    positions = {(t["x"], t["y"]) for t in terminals}

    assert len(positions) == len(terminals)

    W, H = outline

    for t in terminals:
        assert 0 <= t["x"] <= W
        assert 0 <= t["y"] <= H
        assert t["x"] in (0, W) or t["y"] in (0, H)

    assert is_feasible(components, outline)

    # Vérifier la compatibilité JSON
    json.dumps(instance)

def test_reproducibility():

    assert generate_instance(75, 42) == generate_instance(75, 42)

@pytest.mark.parametrize("n", [0, 5, 301, 1000])
def test_invalid_size(n):

    with pytest.raises(ValueError):
        generate_instance(n)


def test_json_export(tmp_path):

    from src.data_generator import save_instance

    instance = generate_instance(75, 42)

    path = tmp_path / "instance.json"

    save_instance(instance, path)

    with path.open("r", encoding="utf-8") as file:
        loaded = json.load(file)

    assert loaded == instance


def test_different_seeds():

    instance1 = generate_instance(75, 42)
    instance2 = generate_instance(75, 43)

    assert instance1 != instance2


def test_independance_random_global():

    random.seed(10)

    instance1 = generate_instance(75, 42)

    random.seed(999)

    instance2 = generate_instance(75, 42)

    assert instance1 == instance2

def test_random_state_preserved():

    etat_avant = random.getstate()

    generate_instance(75, 42)

    etat_apres = random.getstate()

    assert etat_avant == etat_apres
    