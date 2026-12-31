"""Member 6 visualization uses decoded data and a shared coordinate system."""

from pathlib import Path

from src.data_loader import load_benchmark
from src.decoding import decoder
from src.solution import solution_initiale
from src.visualization import placement_figure, shared_bounds


ROOT = Path(__file__).resolve().parents[1] / "data" / "raw" / "benchmarks"


def test_n10_rectangles_and_connections():
    block = ROOT / "GSRC" / "n10.block"
    instance = load_benchmark(block, block.with_suffix(".nets"))
    decoded = decoder(solution_initiale(instance, 42), instance)
    bounds = shared_bounds(instance, decoded, decoded)
    figure = placement_figure(instance, decoded, "Test", bounds)
    one_net = placement_figure(instance, decoded, "Test", bounds, selected_net=0)

    assert len(figure.layout.shapes) == len(instance["components"]) + 1
    assert all(trace.name != "Réseau sélectionné" for trace in figure.data)
    assert len(one_net.data[0].x) == 3 * len(instance["nets"][0])
    assert tuple(figure.layout.xaxis.range) == bounds[0]
    assert tuple(figure.layout.yaxis.range) == bounds[1]
    assert figure.layout.yaxis.scaleanchor == "x"


def test_external_terminals_remain_visible():
    block = ROOT / "MCNC" / "apte.block"
    instance = load_benchmark(block, block.with_suffix(".nets"))
    decoded = decoder(solution_initiale(instance, 42), instance)
    x_range, y_range = shared_bounds(instance, decoded, decoded)
    assert x_range[0] < min(0, *(t["x"] for t in instance["terminals"]))
    assert y_range[0] < min(0, *(t["y"] for t in instance["terminals"]))


def test_thermal_components_are_highlighted():
    instance = {
        "metadata": {"outline": [10, 10]},
        "components": [{"id": "A"}, {"id": "B"}],
        "terminals": [], "nets": [], "thermal_pairs": [["A", "B"]],
    }
    placement = {"positions": [
        {"id": "A", "x": 0, "y": 0, "width": 2, "height": 2},
        {"id": "B", "x": 3, "y": 0, "width": 2, "height": 2},
    ]}
    figure = placement_figure(instance, placement, "Test", shared_bounds(instance, placement))
    assert all(shape.line.color == "#a82f3c" for shape in figure.layout.shapes[1:])
