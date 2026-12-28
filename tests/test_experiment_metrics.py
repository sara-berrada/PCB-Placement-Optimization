"""Checks for member 7's measurements, independent of an unfinished solver."""

import json
import math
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


def test_geometry_and_hypernet_distances(card, placement):
    measured = ExperimentEvaluator(card).measure_placement(placement)
    assert measured.width_used == 5
    assert measured.height_used == 2
    assert measured.area_used == 10
    assert measured.component_area == 8
    assert measured.net_pair_distance == pytest.approx(3 + math.sqrt(2) + math.sqrt(17))
    assert measured.net_hpwl == 5
    assert measured.overlap_pairs == 0
    assert measured.outside_components == 0
    assert measured.geometric_feasible


def test_invalid_geometry_is_measured(card, placement):
    evaluator = ExperimentEvaluator(card)
    touching = [placement[0], dict(placement[1], x=2)]
    assert evaluator.measure_placement(touching).overlap_pairs == 0

    overlapping = [placement[0], dict(placement[1], x=1)]
    assert evaluator.measure_placement(overlapping).overlap_pairs == 1
    assert not evaluator.measure_placement(overlapping).geometric_feasible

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
        initial_cost=20, final_cost=12, duration_seconds=2, exact_cost=10,
    )
    second = evaluator.measure_run(
        placement, placement, scenario_id="test/card", method="SA", seed=2,
        initial_cost=20, final_cost=10, duration_seconds=4, exact_cost=10,
    )
    assert first.improvement_percent == 40
    assert first.exact_gap == 2
    assert first.exact_gap_percent == 20
    assert first.as_row()["final_area_used"] == 10

    summary, = evaluator.summarize_runs([first, second])
    assert summary.runs == 2
    assert summary.mean_final_cost == 11
    assert summary.std_final_cost == 1
    assert summary.best_final_cost == 10
    assert summary.mean_duration_seconds == 3
    assert summary.geometric_feasibility_rate == 1
    assert summary.exact_comparisons == 2
    assert summary.mean_exact_gap_percent == 10


def test_saved_benchmark_card_accepts_external_terminals():
    path = ROOT / "data" / "test_cards" / "MCNC" / "apte.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    evaluator = ExperimentEvaluator(card)
    assert len(evaluator.terminals) == 73
    assert any(x < 0 or y < 0 or x > 11894 or y > 6314
               for x, y in evaluator.terminals.values())


def test_zero_baseline_has_no_percentage(card, placement):
    result = ExperimentEvaluator(card).measure_run(
        placement, placement, scenario_id="test/card", method="exact", seed=None,
        initial_cost=0, final_cost=0, duration_seconds=0, exact_cost=0,
    )
    assert result.improvement_percent is None
    assert result.exact_gap == 0
    assert result.exact_gap_percent is None
    summary, = ExperimentEvaluator.summarize_runs([result])
    assert summary.exact_comparisons == 1
    assert summary.mean_exact_gap_percent is None
