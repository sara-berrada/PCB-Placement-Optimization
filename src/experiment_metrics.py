"""Independent measurements for the member 7 PCB experiments.

This module measures placements. It does not optimize them or define the
application's objective function. Cost values must come from the solver's
shared evaluation function, so exact and heuristic runs stay comparable.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import combinations
from statistics import fmean, pstdev
from typing import Iterable, Mapping


_EPSILON = 1e-9


@dataclass(frozen=True)
class PlacementMeasures:
    width_used: float
    height_used: float
    area_used: float
    component_area: float
    net_pair_distance: float
    net_hpwl: float
    overlap_pairs: int
    outside_components: int
    dimension_mismatches: int
    geometric_feasible: bool


@dataclass(frozen=True)
class RunMeasures:
    scenario_id: str
    method: str
    seed: int | None
    initial_cost: float
    final_cost: float
    improvement_percent: float | None
    duration_seconds: float
    initial: PlacementMeasures
    final: PlacementMeasures
    exact_cost: float | None
    exact_gap: float | None
    exact_gap_percent: float | None

    def as_row(self) -> dict:
        """Return a flat record suitable for a later CSV experiment report."""
        row = {
            "scenario_id": self.scenario_id,
            "method": self.method,
            "seed": self.seed,
            "initial_cost": self.initial_cost,
            "final_cost": self.final_cost,
            "improvement_percent": self.improvement_percent,
            "duration_seconds": self.duration_seconds,
            "exact_cost": self.exact_cost,
            "exact_gap": self.exact_gap,
            "exact_gap_percent": self.exact_gap_percent,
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
    mean_final_area: float
    mean_final_net_pair_distance: float
    mean_duration_seconds: float
    geometric_feasibility_rate: float
    exact_comparisons: int
    mean_exact_gap_percent: float | None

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
    Components use lower-left coordinates. Terminals retain their fixed points.
    Every net is measured as all unordered pairs of its members, with unit
    weight; ``net_hpwl`` is also reported for hypernets. Neither metric claims
    to be the application's objective unless its cost function uses it.
    """

    def __init__(self, instance: Mapping):
        metadata = instance["metadata"]
        width, height = metadata["outline"]
        self.outline = (_finite(width, "outline width"), _finite(height, "outline height"))
        if min(self.outline) <= 0:
            raise ValueError("outline dimensions must be positive")

        components = instance["components"]
        terminals = instance["terminals"]
        self.components = {}
        self.terminals = {}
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

        for terminal in terminals:
            identifier = terminal["id"]
            if identifier in self.components or identifier in self.terminals:
                raise ValueError(f"duplicate terminal ID: {identifier}")
            self.terminals[identifier] = (
                _finite(terminal["x"], "terminal x"),
                _finite(terminal["y"], "terminal y"),
            )

        known = set(self.components) | set(self.terminals)
        self.nets = []
        for net in instance["nets"]:
            members = tuple(net)
            if len(members) < 2 or len(set(members)) != len(members) or not set(members) <= known:
                raise ValueError("each net needs distinct, known members")
            self.nets.append(members)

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
        overlaps = sum(
            min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > _EPSILON
            and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > _EPSILON
            for a, b in combinations(placed.values(), 2)
        )

        centers = {
            identifier: (x + width / 2, y + height / 2)
            for identifier, (x, y, width, height) in placed.items()
        }
        centers.update(self.terminals)
        pair_distances = []
        hpwls = []
        for net in self.nets:
            points = [centers[identifier] for identifier in net]
            pair_distances.extend(
                math.hypot(a[0] - b[0], a[1] - b[1])
                for a, b in combinations(points, 2)
            )
            xs, ys = zip(*points)
            hpwls.append(max(xs) - min(xs) + max(ys) - min(ys))

        width_used = max(0.0, *(x + width for x, _, width, _ in placed.values()))
        height_used = max(0.0, *(y + height for _, y, _, height in placed.values()))
        return PlacementMeasures(
            width_used=width_used,
            height_used=height_used,
            area_used=width_used * height_used,
            component_area=math.fsum(width * height for _, _, width, height in placed.values()),
            net_pair_distance=math.fsum(pair_distances),
            net_hpwl=math.fsum(hpwls),
            overlap_pairs=overlaps,
            outside_components=outside,
            dimension_mismatches=mismatches,
            geometric_feasible=not (outside or overlaps or mismatches),
        )

    def measure_run(
        self,
        initial_positions: Iterable[Mapping],
        final_positions: Iterable[Mapping],
        *,
        scenario_id: str,
        method: str,
        seed: int | None,
        initial_cost: float,
        final_cost: float,
        duration_seconds: float,
        exact_cost: float | None = None,
    ) -> RunMeasures:
        """Combine geometry with costs and timing reported by the application.

        ``exact_cost`` is meaningful only when both methods use the same card,
        constraints and objective. A negative gap signals inconsistent inputs.
        """
        if not scenario_id or not method:
            raise ValueError("scenario_id and method are required")
        initial_cost = _finite(initial_cost, "initial cost")
        final_cost = _finite(final_cost, "final cost")
        duration_seconds = _finite(duration_seconds, "duration")
        if duration_seconds < 0:
            raise ValueError("duration cannot be negative")
        exact_cost = None if exact_cost is None else _finite(exact_cost, "exact cost")
        gap = None if exact_cost is None else final_cost - exact_cost
        return RunMeasures(
            scenario_id=scenario_id,
            method=method,
            seed=seed,
            initial_cost=initial_cost,
            final_cost=final_cost,
            improvement_percent=(100 * (initial_cost - final_cost) / abs(initial_cost)
                                 if initial_cost else None),
            duration_seconds=duration_seconds,
            initial=self.measure_placement(initial_positions),
            final=self.measure_placement(final_positions),
            exact_cost=exact_cost,
            exact_gap=gap,
            exact_gap_percent=(100 * gap / abs(exact_cost) if exact_cost else None),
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
            exact_gaps = [run.exact_gap_percent for run in group if run.exact_gap_percent is not None]
            summaries.append(SummaryMeasures(
                scenario_id=scenario_id,
                method=method,
                runs=len(group),
                mean_final_cost=fmean(costs),
                std_final_cost=pstdev(costs),
                best_final_cost=min(costs),
                mean_final_area=fmean(run.final.area_used for run in group),
                mean_final_net_pair_distance=fmean(run.final.net_pair_distance for run in group),
                mean_duration_seconds=fmean(run.duration_seconds for run in group),
                geometric_feasibility_rate=fmean(run.final.geometric_feasible for run in group),
                exact_comparisons=sum(run.exact_cost is not None for run in group),
                mean_exact_gap_percent=fmean(exact_gaps) if exact_gaps else None,
            ))
        return summaries
