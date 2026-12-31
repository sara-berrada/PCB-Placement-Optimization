"""Checks for experiment measurements, independent of the solver."""

import json
from pathlib import Path

import pytest

from src.experiment_metrics import ExperimentEvaluator


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def card():
    return {
        "metadata": {"outline": [10, 10], "num_blocks": 2, "num_terminals": 1},
        "components": [
            {"id": "A", "width": 2, "height": 2},
            {"id": "B", "width": 2, "height": 2},
        ],
        "terminals": [{"id": "T", "x": 0, "y": 0}],
        "nets": [["A", "B", "T"]],
    }


@pytest.fixture
def placement():
    return [
        {"id": "A", "x": 0, "y": 0, "width": 2, "height": 2},
        {"id": "B", "x": 3, "y": 0, "width": 2, "height": 2},
    ]


def test_complementary_checks(card, placement):
    measured = ExperimentEvaluator(card).measure_placement(placement)
    assert measured.outside_components == 0
    assert measured.dimension_mismatches == 0


def test_outside_and_dimension_mismatch_are_measured(card, placement):
    evaluator = ExperimentEvaluator(card)
    outside = [placement[0], dict(placement[1], x=9)]
    assert evaluator.measure_placement(outside).outside_components == 1

    resized = [placement[0], dict(placement[1], width=3)]
    assert evaluator.measure_placement(resized).dimension_mismatches == 1


def test_missing_or_bad_positions_are_rejected(card, placement):
    evaluator = ExperimentEvaluator(card)
    with pytest.raises(ValueError, match="missing"):
        evaluator.measure_placement(placement[:1])
    with pytest.raises(ValueError, match="duplicate"):
        evaluator.measure_placement([*placement, placement[0]])
    with pytest.raises(ValueError, match="finite"):
        evaluator.measure_placement([placement[0], dict(placement[1], x=float("nan"))])


def test_run_scores_and_repeated_run_summary(card, placement):
    evaluator = ExperimentEvaluator(card)
    first = evaluator.measure_run(
        placement, placement, scenario_id="test/card", method="SA", seed=1,
        final_cost=12, duration_seconds=2, admissible=True,
    )
    second = evaluator.measure_run(
        placement, placement, scenario_id="test/card", method="SA", seed=2,
        final_cost=10, duration_seconds=4, admissible=False,
    )
    assert first.as_row()["final_outside_components"] == 0

    summary, = evaluator.summarize_runs([first, second])
    assert summary.runs == 2
    assert summary.mean_final_cost == 11
    assert summary.std_final_cost == 1
    assert summary.best_final_cost == 10
    assert summary.mean_duration_seconds == 3
    assert summary.admissibility_rate == 0.5


def test_saved_benchmark_card_accepts_external_terminals():
    path = ROOT / "data" / "test_cards" / "MCNC" / "apte.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    ExperimentEvaluator(card)
    assert any(x < 0 or y < 0 or x > 11894 or y > 6314
               for x, y in ((t["x"], t["y"]) for t in card["terminals"]))


def test_one_run_summary(card, placement):
    result = ExperimentEvaluator(card).measure_run(
        placement, placement, scenario_id="test/card", method="SA", seed=None,
        final_cost=0, duration_seconds=0, admissible=True,
    )
    summary, = ExperimentEvaluator.summarize_runs([result])
    assert summary.runs == 1
    assert summary.std_final_cost == 0
