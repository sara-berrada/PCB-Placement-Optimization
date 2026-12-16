"""Tests de la frontière UI : vrai chargeur, vrai moteur et services factices isolés."""

import random
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from pcb_ui.bridge import (
    ParamsSA, Services, catalog, demonstrate, history_csv, invalid_params, optimize, read_instance,
)
from pcb_ui.preview import board_svg, check_positions, overview_html

APP = Path(__file__).resolve().parents[2] / "app.py"


def _rerun(app):
    """Normalise l'ancien AppTest quand il lit un onglet simple comme une liste."""
    for group in app.get("button_group"):
        if group.key != "tab" or group.value not in ("Instance", "Exécution"):
            continue
        try:
            _ = group.indices
        except ValueError:
            # Streamlit 1.51 itère sur la chaîne ("I", "n", ...) au lieu
            # d'envoyer l'option entière au widget. Le navigateur l'envoie déjà.
            group.set_value([group.value])
    return app.run()


def test_catalog_and_preview():
    files = catalog()
    assert len(files) >= 11
    for name, path in files.items():
        instance = read_instance(path)
        drawing = ET.fromstring(board_svg(instance))
        pins = drawing.findall("circle")
        assert len(pins) == len(instance["terminals"]), name
        assert {p.attrib["data-terminal"] for p in pins} == {p["id"] for p in instance["terminals"]}
        assert not drawing.findall("rect[@data-component]")
    n10 = read_instance(files["GSRC · n10"])
    assert n10["metadata"]["outline"] == [800, 800]
    assert len(n10["nets"]) == 118
    assert overview_html(n10).count('class="part"') == 10
    apte = read_instance(files["MCNC · apte"])
    assert len(ET.fromstring(board_svg(apte)).findall('circle[@class="pin outside"]')) == 47


def test_canonical_projection_normalizes_nothing():
    instance = read_instance(catalog()["GSRC · n10"])
    placements = [dict(p, x=i*50, y=i*17) for i,p in enumerate(instance["components"])]
    with pytest.raises(ValueError):
        check_positions(instance, placements[:-1])
    with pytest.raises(ValueError):
        check_positions(instance, [*placements[1:], dict(placements[0], x=float("nan"))])
    drawing = ET.fromstring(board_svg(instance, check_positions(instance, placements)))
    board = drawing.find('rect[@class="outline"]').attrib
    scale = float(board["width"])/800
    for i, (element, part) in enumerate(zip(drawing.findall('rect[@class="placed"]'), placements)):
        bounds = element.attrib
        assert bounds["data-component"] == part["id"]
        assert float(bounds["x"]) == pytest.approx(float(board["x"]) + i*50*scale)
        assert float(bounds["width"]) == pytest.approx(part["width"]*scale)


def test_unavailable_instance(tmp_path):
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / "incomplete.block").touch()
    assert catalog(tmp_path) == {}


@pytest.mark.parametrize("params", [
    ParamsSA(alpha=1), ParamsSA(alpha=0), ParamsSA(T0=.001), ParamsSA(T_min=0),
    ParamsSA(iters_palier=0), ParamsSA(max_iter=99), ParamsSA(iters_palier=1),
])
def test_reject_inconsistent_parameters(params):
    assert invalid_params(params)
    with pytest.raises(ValueError):
        demonstrate(params)


def test_repeatable_demo_and_export():
    p = ParamsSA(seed=14, max_iter=1000)
    before = random.getstate()
    result = demonstrate(p)
    assert random.getstate() == before
    assert result["historique"] == demonstrate(p)["historique"]
    assert result["iterations"] == 1000
    assert result["cout_best"] <= result["cout_initial"]
    assert len(history_csv(result).splitlines()) == 11


def test_injection_and_no_automatic_fallback():
    instance = read_instance(catalog()["GSRC · n10"])
    p = ParamsSA(T0=1., seed=17, max_iter=100)
    with pytest.raises(RuntimeError):
        optimize(Services(), instance, p)

    def initial(data, seed):
        assert data is instance and seed == 17
        return 10

    services = Services(initial=initial, neighbor=lambda s, data: s, cost=lambda s, data: s)
    start, result = optimize(services, instance, p)
    assert start == result["best"] == 10
    assert result["iterations"] == 100


def test_app_controls_results_and_reset():
    app = AppTest.from_file(str(APP), default_timeout=12).run()
    assert not app.exception
    assert app.selectbox(key="source").value == "GSRC · n10"
    app.number_input(key="limit").set_value(101)
    _rerun(app)
    assert app.error and app.button(key="launch").disabled
    app.button(key="reset").click()
    _rerun(app)
    assert app.number_input(key="limit").value == 100_000
    assert not app.error
    app.toggle(key="auto").set_value(False)
    _rerun(app)
    app.number_input(key="initial").set_value(0.001)
    _rerun(app)
    assert app.button(key="launch").disabled
    app.number_input(key="initial").set_value(100.)
    _rerun(app)
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception and not app.warning
    assert app.session_state["latest"][2]["historique"]
    assert len(app.get("plotly_chart")) == 1
    app.toggle(key="temperature").set_value(True)
    _rerun(app)
    assert not app.exception and len(app.get("plotly_chart")) == 1
    app.selectbox(key="source").select("MCNC · xerox")
    _rerun(app)
    assert not app.exception and "latest" not in app.session_state
    assert app.session_state["tab"] == "Instance"


def test_no_iterations():
    app = AppTest.from_file(str(APP), default_timeout=12).run()
    app.number_input(key="minimum").set_value(1e6)
    _rerun(app)
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception
    assert "Aucun palier" in app.warning[0].value
    assert not app.get("plotly_chart")


def test_injected_generation_and_placement_path():
    # Services locaux de test : le vrai module de génération n'est pas requis.
    app = AppTest.from_string("""
from pcb_ui.workspace import render
from pcb_ui.bridge import Services, catalog, read_instance
import streamlit as st
render(Services(
    generate=lambda count, seed: read_instance(catalog()["GSRC · n10"]),
    initial=lambda instance, seed: 3,
    neighbor=lambda value, instance: value,
    cost=lambda value, instance: value,
    show=lambda instance, start, best: st.success(f"{start} puis {best}"),
))
""", default_timeout=12).run()
    app.selectbox(key="source").select("Générer une instance")
    _rerun(app)
    assert app.button(key="launch").disabled
    next(button for button in app.button if button.label == "Générer").click()
    _rerun(app)
    assert not app.button(key="launch").disabled
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception and app.success[0].value == "3 puis 3"


def test_empty_seed_draws_new_entropy(monkeypatch):
    # Simuler deux sources d’entropie connues pour éviter un test probabiliste.
    real_seed = random.seed
    entropy = iter([192, 377])

    def seed(value):
        real_seed(next(entropy) if value is None else value)

    monkeypatch.setattr(random, "seed", seed)
    p = ParamsSA(seed=None, max_iter=500)
    before = random.getstate()
    assert demonstrate(p)["historique"] != demonstrate(p)["historique"]
    assert random.getstate() == before
