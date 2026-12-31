"""Independent measurements for PCB experiments.

This module measures placements. It does not optimize them or define the
application's objective function. Cost values must come from the solver's
shared evaluation function, so runs stay comparable.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from statistics import fmean, pstdev
from typing import Iterable, Mapping


_EPSILON = 1e-9


@dataclass(frozen=True)
class PlacementMeasures:
    outside_components: int
    dimension_mismatches: int


@dataclass(frozen=True)
class RunMeasures:
    scenario_id: str
    method: str
    seed: int | None
    final_cost: float
    duration_seconds: float
    admissible: bool
    initial: PlacementMeasures
    final: PlacementMeasures

    def as_row(self) -> dict:
        """Return a flat record suitable for a later CSV experiment report."""
        row = {
            "scenario_id": self.scenario_id,
            "method": self.method,
            "seed": self.seed,
            "final_cost": self.final_cost,
            "duration_seconds": self.duration_seconds,
            "admissible": self.admissible,
        }
        row.update({f"initial_{key}": value for key, value in asdict(self.initial).items()})
        row.update({f"final_{key}": value for key, value in asdict(self.final).items()})
        return row


@dataclass(frozen=True)
class SummaryMeasures:
    scenario_id: str
    method: str
    runs: int
    mean_final_cost: float
    std_final_cost: float
    best_final_cost: float
    mean_duration_seconds: float
    admissibility_rate: float

    def as_row(self) -> dict:
        return asdict(self)


def _finite(value: object, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite number")
    return number


class ExperimentEvaluator:
    """Measure a saved benchmark card and placements using the UI projection.

    A placement is an iterable of ``{id, x, y, width, height}`` dictionaries.
    Only checks absent from the app's quality table are computed here.
    """

    def __init__(self, instance: Mapping):
        metadata = instance["metadata"]
        width, height = metadata["outline"]
        self.outline = (_finite(width, "outline width"), _finite(height, "outline height"))
        if min(self.outline) <= 0:
            raise ValueError("outline dimensions must be positive")

        components = instance["components"]
        self.components = {}
        for part in components:
            identifier = part["id"]
            if identifier in self.components:
                raise ValueError(f"duplicate component ID: {identifier}")
            dimensions = (_finite(part["width"], "component width"),
                          _finite(part["height"], "component height"))
            if min(dimensions) <= 0:
                raise ValueError(f"non-positive component dimensions: {identifier}")
            self.components[identifier] = dimensions
        if not self.components:
            raise ValueError("the card needs at least one component")


    def measure_placement(self, positions: Iterable[Mapping]) -> PlacementMeasures:
        placed = {}
        for part in positions:
            identifier = part["id"]
            if identifier in placed:
                raise ValueError(f"duplicate placement: {identifier}")
            x = _finite(part["x"], "placement x")
            y = _finite(part["y"], "placement y")
            width = _finite(part["width"], "placement width")
            height = _finite(part["height"], "placement height")
            if width <= 0 or height <= 0:
                raise ValueError(f"non-positive placed dimensions: {identifier}")
            placed[identifier] = (x, y, width, height)

        expected = set(self.components)
        if set(placed) != expected:
            missing = sorted(expected - set(placed))
            extra = sorted(set(placed) - expected)
            raise ValueError(f"placement IDs differ from the card; missing={missing}, extra={extra}")

        outline_width, outline_height = self.outline
        outside = sum(
            x < -_EPSILON or y < -_EPSILON
            or x + width > outline_width + _EPSILON
            or y + height > outline_height + _EPSILON
            for x, y, width, height in placed.values()
        )
        mismatches = sum(
            not math.isclose(width, self.components[identifier][0], rel_tol=_EPSILON, abs_tol=_EPSILON)
            or not math.isclose(height, self.components[identifier][1], rel_tol=_EPSILON, abs_tol=_EPSILON)
            for identifier, (_, _, width, height) in placed.items()
        )
        return PlacementMeasures(
            outside_components=outside,
            dimension_mismatches=mismatches,
        )

    def measure_run(
        self,
        initial_positions: Iterable[Mapping],
        final_positions: Iterable[Mapping],
        *,
        scenario_id: str,
        method: str,
        seed: int | None,
        final_cost: float,
        duration_seconds: float,
        admissible: bool,
    ) -> RunMeasures:
        """Combine geometry with costs and timing reported by the application."""
        if not scenario_id or not method:
            raise ValueError("scenario_id and method are required")
        final_cost = _finite(final_cost, "final cost")
        duration_seconds = _finite(duration_seconds, "duration")
        if duration_seconds < 0:
            raise ValueError("duration cannot be negative")
        return RunMeasures(
            scenario_id=scenario_id,
            method=method,
            seed=seed,
            final_cost=final_cost,
            duration_seconds=duration_seconds,
            admissible=bool(admissible),
            initial=self.measure_placement(initial_positions),
            final=self.measure_placement(final_positions),
        )

    @staticmethod
    def summarize_runs(runs: Iterable[RunMeasures]) -> list[SummaryMeasures]:
        """Aggregate independent runs by scenario and method."""
        groups = defaultdict(list)
        for run in runs:
            groups[(run.scenario_id, run.method)].append(run)

        summaries = []
        for (scenario_id, method), group in sorted(groups.items()):
            costs = [run.final_cost for run in group]
            summaries.append(SummaryMeasures(
                scenario_id=scenario_id,
                method=method,
                runs=len(group),
                mean_final_cost=fmean(costs),
                std_final_cost=pstdev(costs),
                best_final_cost=min(costs),
                mean_duration_seconds=fmean(run.duration_seconds for run in group),
                admissibility_rate=fmean(run.admissible for run in group),
            ))
        return summaries
