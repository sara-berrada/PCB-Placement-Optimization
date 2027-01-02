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
from pcb_ui.quality import quality_html, quality_rows
from pcb_ui.workspace import _sample
from src.data_generator import generate_instance
from src.evaluation import EvalConfig, cout, creer_fonction_cout, evaluer_solution
from src.neighborhood import voisin
from src.simulated_annealing import recuit_simule
from src.solution import solution_initiale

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
    ParamsSA(T0=.001), ParamsSA(iters_palier=1),
])
def test_reject_inconsistent_parameters(params):
    assert invalid_params(params)
    with pytest.raises(ValueError):
        demonstrate(params)


@pytest.mark.parametrize("values", [
    {"alpha": 1}, {"alpha": 0}, {"T_min": 0}, {"iters_palier": 0}, {"max_iter": 0},
])
def test_engine_rejects_out_of_range_parameters(values):
    with pytest.raises(ValueError):
        ParamsSA(**values)


def test_limit_inside_a_plateau_is_respected():
    p = ParamsSA(seed=1, max_iter=150)
    assert invalid_params(p) is None
    assert demonstrate(p)["iterations"] == 150


def test_repeatable_demo_and_export():
    p = ParamsSA(seed=14, max_iter=1000)
    before = random.getstate()
    result = demonstrate(p)
    assert random.getstate() == before
    assert result["historique"] == demonstrate(p)["historique"]
    assert result["iterations"] == 1000
    assert result["cout_best"] <= result["cout_initial"]
    lines = history_csv(result).splitlines()
    assert lines[0] == "iter,T,cout_courant,cout_best_global,cout_best_admissible,accepte"
    assert len(lines) == 1001  # en-tête, puis une ligne par itération


def test_injection_and_no_automatic_fallback():
    instance = read_instance(catalog()["GSRC · n10"])
    p = ParamsSA(T0=1., seed=17, max_iter=100)
    with pytest.raises(RuntimeError):
        optimize(Services(), instance, p)

    def initial(data, seed):
        assert data is instance and seed == 17
        return 10

    services = Services(initial=initial,neighbor=lambda s, data, rng=None: s, cost=lambda s, data: s)
    start, result = optimize(services, instance, p)
    assert start == result["best"] == 10
    assert result["iterations"] == 100


def test_admissible_placement_is_kept_without_changing_the_engine_result():
    instance = generate_instance(10, 42)
    p = ParamsSA(seed=42, max_iter=5000)
    fast = creer_fonction_cout(instance=instance)
    blind = optimize(Services(solution_initiale, voisin, fast), instance, p)[1]
    assert not evaluer_solution(blind["best"], instance).est_admissible

    start, result = optimize(
        Services(solution_initiale, voisin, fast, evaluate=evaluer_solution), instance, p)
    assert evaluer_solution(result["best"], instance).est_admissible
    # Le raccourci de bridge.py doit donner le même résultat qu'un contrôle systématique.
    direct = recuit_simule(instance, start, voisin, fast, p,
                           lambda s, i: evaluer_solution(s, i).est_admissible)
    for key in ("best", "cout_best", "best_global", "historique"):
        assert result[key] == direct[key]


def test_chart_sampling_keeps_both_ends():
    for size in (1, 1999, 2000, 2001, 100_000):
        history = [{"iter": i + 1} for i in range(size)]
        rows = _sample(history)
        assert len(rows) <= 2001
        assert rows[0] is history[0] and rows[-1] is history[-1]
        assert len({r["iter"] for r in rows}) == len(rows)


def test_app_controls_results_and_reset():
    app = AppTest.from_file(str(APP), default_timeout=12).run()
    assert not app.exception
    assert app.selectbox(key="source").value == "GSRC · n10"
    app.number_input(key="plateau").set_value(1)  # plus de 50 000 paliers
    _rerun(app)
    assert app.error and app.button(key="launch").disabled
    app.button(key="reset").click()
    _rerun(app)
    assert app.number_input(key="plateau").value == 100
    assert not app.error
    app.toggle(key="auto").set_value(False)
    _rerun(app)
    app.number_input(key="initial").set_value(0.001)
    _rerun(app)
    assert app.button(key="launch").disabled
    app.number_input(key="initial").set_value(100.)
    _rerun(app)
    app.number_input(key="limit").set_value(1000)
    _rerun(app)
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception and not app.warning
    assert app.session_state["latest"][2]["historique"]
    assert len(app.get("plotly_chart")) == 3
    app.toggle(key="temperature").set_value(True)
    _rerun(app)
    assert not app.exception and len(app.get("plotly_chart")) == 3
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
    # Script en ASCII : AppTest l'écrit avec l'encodage du système (cp1252 sous Windows).
    app = AppTest.from_string("""
from pcb_ui.workspace import render
from pcb_ui.bridge import Services, catalog, read_instance
import streamlit as st
render(Services(
    generate=lambda count, seed: read_instance(catalog()["GSRC \\u00b7 n10"]),
    initial=lambda instance, seed: 3,
    neighbor=lambda value, instance, rng=None: value,
    cost=lambda value, instance: value,
    show=lambda instance, start, best: st.success(f"{start} puis {best}"),
))
""",default_timeout=60 ).run()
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


def test_quality_reports_real_measures_and_missing_constraints():
    instance = read_instance(catalog()["GSRC · n10"])
    row = [dict(p, x=300 * (i % 5), y=300 * (i // 5)) for i, p in enumerate(instance["components"])]
    wide = evaluer_solution(row, instance)
    rows = {r[0]: r for r in quality_rows(instance, wide, wide)}
    assert rows["Violations thermiques"][2] == rows["Connexions trop longues"][2] == "Non définie"
    assert rows["Dépassement du contour (x / y)"][4]  # 5 colonnes de 300 dépassent 800
    assert "Placement non valide" in quality_html(instance, wide, wide)

    # Avec des contraintes définies, les violations sont comptées et signalées.
    a, b = (p["id"] for p in instance["components"][:2])
    limited = dict(instance, thermal_pairs=[(a, b)], d_th=5000, d_max=1)
    result = evaluer_solution(row, limited)
    rows = {r[0]: r for r in quality_rows(limited, result, result)}
    assert rows["Violations thermiques"][2].startswith("1 (") and rows["Violations thermiques"][4]
    assert rows["Connexions trop longues"][4]


def test_quality_verdict_names_unchecked_constraints():
    instance = read_instance(catalog()["GSRC · n10"])
    best = optimize(Services(solution_initiale, voisin, cout), instance, ParamsSA(seed=42, max_iter=1000))[1]["best"]
    result = evaluer_solution(best, instance)
    html = quality_html(instance, result, result)
    assert result.est_admissible and "Placement valide" in html
    assert "thermique, longueur maximale" in html


def test_app_shows_quality_after_run():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.number_input(key="limit").set_value(500)
    _rerun(app)
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception and not app.warning
    assert any("Qualité du placement" in block.proto.body for block in app.get("html"))
    # Le dessin des placements est réservé au membre 6 (show).
    assert not any(radio.label == "Placement à afficher" for radio in app.radio)


def test_default_weights_match_team_cost():
    # Les poids par défaut et la version rapide ne changent pas le résultat de l'équipe.
    instance = read_instance(catalog()["GSRC · n10"])
    p = ParamsSA(seed=42, max_iter=500)
    fast = creer_fonction_cout(EvalConfig(), instance=instance)
    results = [optimize(Services(solution_initiale, voisin, c), instance, p)[1] for c in (cout, fast)]
    assert results[0]["historique"] == results[1]["historique"]


def test_app_weights_reach_engine_and_invalidate_results():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert app.number_input(key="w_thermal").disabled and app.number_input(key="w_length").disabled
    app.number_input(key="limit").set_value(500)
    app.number_input(key="w_area").set_value(0.)
    app.number_input(key="w_wire").set_value(1.)
    _rerun(app)
    app.button(key="launch").click()
    _rerun(app)
    assert not app.exception and not app.error
    _, initial, result = app.session_state["latest"]
    instance = read_instance(catalog()["GSRC · n10"])
    config = EvalConfig(alpha=0., beta=1.)
    assert result["cout_initial"] == pytest.approx(cout(initial, instance, config))
    assert result["cout_best"] == pytest.approx(cout(result["best"], instance, config))

    app.number_input(key="w_wire").set_value(0.)
    _rerun(app)
    assert "latest" not in app.session_state
    assert app.error and app.button(key="launch").disabled
    app.button(key="reset").click()
    _rerun(app)
    assert app.number_input(key="w_area").value == EvalConfig().alpha and not app.error


def test_recuit_reproductible():

    instance = {
        "metadata": {"outline": [100, 100]},
        "components": [
            {"id": "A", "width": 10, "height": 10},
            {"id": "B", "width": 10, "height": 10},
            {"id": "C", "width": 15, "height": 15}
        ],
        "nets": [["A", "B"], ["B", "C"]],
        "thermal_pairs": [["A", "C"]],
        "d_th": 5,
        "d_max": 40
    }

    services = Services(
        initial=solution_initiale,
        neighbor=voisin,
        cost=cout
    )

    p = ParamsSA(seed=42, max_iter=1000)

    etat_avant = random.getstate()

    initial1, result1 = optimize(
        services, instance, p
    )

    initial2, result2 = optimize(
        services, instance, p
    )

    assert initial1 == initial2
    assert result1["best"] == result2["best"]
    assert result1["cout_best"] == result2["cout_best"]
    assert result1["historique"] == result2["historique"]

    assert random.getstate() == etat_avant