"""Tests de la partie évaluation (Membre 3).

Exemple de base : deux composants 2x2 connectés (c = 1), alpha = beta = 1,
sans normalisation, lambda = 10. Chaque résultat se vérifie à la main.
"""
import json
import math
from pathlib import Path

import pytest

from pcb_ui.bridge import Services, optimize
from pcb_ui.quality import quality_html
from src.decoding import decoder, positions as get_positions
from src.evaluation import (
    STATUT_NON_DEFINIE,
    STATUT_RESPECTEE,
    STATUT_VIOLEE,
    EvalConfig,
    cout,
    creer_fonction_cout,
    distance_bord_a_bord,
    evaluer_solution,
)
from src.experiment_metrics import ExperimentEvaluator
from src.neighborhood import voisin
from src.simulated_annealing import ParamsSA
from src.solution import solution_initiale

ROOT = Path(__file__).resolve().parents[1]

CFG = EvalConfig(alpha=1, beta=1, normalize=False)

INSTANCE = {
    "components": [{"id": "a", "width": 2, "height": 2},
                   {"id": "b", "width": 2, "height": 2}],
    "connections": [("a", "b", 1)],
}


def placement(x, y=0):
    """a est fixé en (0, 0), b est placé en (x, y)."""
    return [{"id": "a", "x": 0, "y": 0, "width": 2, "height": 2},
            {"id": "b", "x": x, "y": y, "width": 2, "height": 2}]


def test_surface_distance_cout():
    r = evaluer_solution(placement(2), INSTANCE, CFG)
    assert r.surface == 8                  # 4 x 2
    assert r.distance_connexions == 2      # centres (1,1) et (3,1)
    assert r.cout_total == 10              # 8 + 2
    assert r.est_admissible


def test_poids_alpha_beta():
    cfg = EvalConfig(alpha=2, beta=3, normalize=False)
    assert cout(placement(2), INSTANCE, cfg) == 22      # 2x8 + 3x2


def test_chevauchement():
    r = evaluer_solution(placement(1), INSTANCE, CFG)
    assert r.nb_chevauchements == 1
    assert r.penalite_chevauchement == 2   # zone commune 1 x 2
    assert r.cout_total == 27              # 6 + 1 + 10x2
    assert not r.est_admissible


def test_limite_coordonnee_negative():
    r = evaluer_solution(placement(-2), INSTANCE, CFG)
    assert r.depassement_x == 2
    assert not r.est_dans_outline
    assert not r.est_admissible


def test_limite_contour():
    inst = {**INSTANCE, "metadata": {"outline": [4, 4]}}
    r = evaluer_solution(placement(5), inst, CFG)
    assert r.depassement_x == 3            # largeur 7 au lieu de 4
    assert not r.est_admissible


def test_distance_thermique():
    inst = {**INSTANCE, "thermal_pairs": [("a", "b")], "d_th": 1}
    r = evaluer_solution(placement(2), inst, CFG)   # bords collés
    assert r.nb_violations_thermiques == 1
    assert r.penalite_thermique == 1
    assert r.cout_total == 20              # 10 + 10x1


def test_longueur_maximale():
    inst = {**INSTANCE, "d_max": 4}
    r = evaluer_solution(placement(5), inst, CFG)   # distance 5
    assert r.nb_violations_connexions == 1
    assert r.penalite_connexion == 1
    assert r.cout_total == 29              # 14 + 5 + 10x1


def test_version_rapide_identique():
    f = creer_fonction_cout(CFG, instance=INSTANCE)
    assert f(placement(1), INSTANCE) == pytest.approx(cout(placement(1), INSTANCE, CFG))


# ---------------------------------------------------------------------------
# Distinction contrainte respectée / violée / non définie (C1 à C4)
# ---------------------------------------------------------------------------

def test_statuts_contraintes_non_definies_vs_respectees():
    # INSTANCE ne définit ni contour, ni paires thermiques, ni d_max
    r_libre = evaluer_solution(placement(2), INSTANCE, CFG)
    assert r_libre.statut_c1_contour == STATUT_NON_DEFINIE
    assert r_libre.statut_c2_chevauchement == STATUT_RESPECTEE
    assert r_libre.statut_c3_thermique == STATUT_NON_DEFINIE
    assert r_libre.statut_c4_connexion == STATUT_NON_DEFINIE
    assert r_libre.contraintes_respectees == ("chevauchement",)
    assert r_libre.contraintes_non_definies == ("contour", "thermique", "connexion")
    assert r_libre.contraintes_violees == ()
    assert not r_libre.toutes_contraintes_definies
    assert r_libre.est_admissible

    # Instance complète : C1, C2, C3 et C4 toutes définies et respectées
    inst_complete = {
        **INSTANCE,
        "metadata": {"outline": [10, 10]},
        "thermal_pairs": [("a", "b")],
        "d_th": 2.0,
        "d_max": 10.0,
    }
    r_ok = evaluer_solution(placement(5), inst_complete, CFG)  # écart bord = 3, dist centres = 5
    assert r_ok.statuts_contraintes == {
        "contour": STATUT_RESPECTEE,
        "chevauchement": STATUT_RESPECTEE,
        "thermique": STATUT_RESPECTEE,
        "connexion": STATUT_RESPECTEE,
    }
    assert r_ok.contraintes_non_definies == ()
    assert r_ok.contraintes_violees == ()
    assert r_ok.toutes_contraintes_definies
    assert r_ok.est_admissible


def test_statuts_contraintes_violees_individuellement():
    assert evaluer_solution(placement(-2), INSTANCE, CFG).statut_c1_contour == STATUT_VIOLEE

    inst_outline = {**INSTANCE, "metadata": {"outline": [4, 4]}}
    assert evaluer_solution(placement(5), inst_outline, CFG).statut_c1_contour == STATUT_VIOLEE

    r_ov = evaluer_solution(placement(1), INSTANCE, CFG)
    assert r_ov.statut_c2_chevauchement == STATUT_VIOLEE
    assert "chevauchement" in r_ov.contraintes_violees

    inst_th = {**INSTANCE, "thermal_pairs": [("a", "b")], "d_th": 4.0}
    r_th = evaluer_solution(placement(5), inst_th, CFG)  # écart bord = 3 < 4
    assert r_th.statut_c3_thermique == STATUT_VIOLEE
    assert "thermique" in r_th.contraintes_violees

    inst_cnx = {**INSTANCE, "d_max": 4.0}
    r_cnx = evaluer_solution(placement(5), inst_cnx, CFG)  # dist centres = 5 > 4
    assert r_cnx.statut_c4_connexion == STATUT_VIOLEE
    assert "connexion" in r_cnx.contraintes_violees


def test_statuts_cas_limites_c3_c4():
    # Paires thermiques présentes mais d_th = 0 -> C3 non définie
    inst_th_zero = {**INSTANCE, "thermal_pairs": [("a", "b")], "d_th": 0.0}
    assert evaluer_solution(placement(2), inst_th_zero, CFG).statut_c3_thermique == STATUT_NON_DEFINIE

    # Seuil spécifique par paire -> C3 active même si d_th global = 0
    inst_pair_dth = {**INSTANCE, "thermal_pairs": [{"u": "a", "v": "b", "d_th": 3.0}]}
    r_pair = evaluer_solution(placement(4), inst_pair_dth, CFG)  # écart bord = 2 < 3
    assert r_pair.statut_c3_thermique == STATUT_VIOLEE
    assert r_pair.penalite_thermique == pytest.approx(1.0)

    # Surcharge de d_th et d_max via EvalConfig
    cfg_seuils = EvalConfig(alpha=1, beta=1, d_th=5.0, d_max=3.0, normalize=False)
    r_cfg = evaluer_solution(placement(5), {**INSTANCE, "thermal_pairs": [("a", "b")]}, cfg_seuils)
    assert r_cfg.statut_c3_thermique == STATUT_VIOLEE
    assert r_cfg.statut_c4_connexion == STATUT_VIOLEE

    # d_max défini mais aucune connexion -> C4 non définie
    inst_sans_cnx = {"components": INSTANCE["components"], "d_max": 5.0}
    assert evaluer_solution(placement(2), inst_sans_cnx, CFG).statut_c4_connexion == STATUT_NON_DEFINIE


# ---------------------------------------------------------------------------
# Géométrie bord-à-bord, mode HPWL et normalisation
# ---------------------------------------------------------------------------

def test_distance_bord_a_bord_cas_geometriques():
    a = {"x": 0, "y": 0, "width": 2, "height": 2}
    assert distance_bord_a_bord(a, {"x": 5, "y": 0, "width": 2, "height": 2}) == pytest.approx(3.0)
    assert distance_bord_a_bord(a, {"x": 0, "y": 6, "width": 2, "height": 2}) == pytest.approx(4.0)
    assert distance_bord_a_bord(a, {"x": 5, "y": 6, "width": 2, "height": 2}) == pytest.approx(5.0)
    assert distance_bord_a_bord(a, {"x": 2, "y": 0, "width": 2, "height": 2}) == pytest.approx(0.0)


def test_mode_hpwl_hypernet_et_c4():
    inst = {
        "metadata": {"outline": [20, 20]},
        "components": INSTANCE["components"],
        "terminals": [{"id": "t1", "x": 0, "y": 0}],
        "nets": [["a", "b", "t1"]],
        "d_max": 4.0,
    }
    # Centres : a=(1,1), b=(6,1), t1=(0,0) -> boîte [0,6]x[0,1] -> HPWL = 6 + 1 = 7
    # Paires : d(a,b)=5 (>4 -> +1), d(a,t1)=sqrt(2), d(b,t1)=sqrt(37) (>4 -> +sqrt(37)-4)
    cfg_hpwl = EvalConfig(alpha=1, beta=1, wirelength_mode="hpwl", normalize=False)
    r = evaluer_solution(placement(5), inst, cfg_hpwl)
    assert r.distance_connexions == pytest.approx(7.0)
    assert r.nb_violations_connexions == 2
    assert r.penalite_connexion == pytest.approx((5.0 - 4.0) + (math.hypot(6.0, 1.0) - 4.0))
    assert r.statut_c4_connexion == STATUT_VIOLEE


def test_mode_normalise_calcul_exact():
    inst = {
        **INSTANCE,
        "metadata": {"outline": [10, 10]},
    }
    cfg_norm = EvalConfig(alpha=0.5, beta=0.5, normalize=True)
    r = evaluer_solution(placement(2), inst, cfg_norm)
    expected_area_term = 8.0 / 100.0
    expected_wire_term = 2.0 / math.hypot(10.0, 10.0)
    expected = 0.5 * expected_area_term + 0.5 * expected_wire_term
    assert r.cout_brut == pytest.approx(expected)
    assert r.cout_total == pytest.approx(expected)


# ---------------------------------------------------------------------------
# Compatibilité avec les vraies instances (GSRC, MCNC, générées) et enrichies
# ---------------------------------------------------------------------------

def _charger_carte(relative_path: str) -> dict:
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def test_benchmark_gsrc_n10_et_coherence_rapide():
    n10 = _charger_carte("data/test_cards/GSRC/n10.json")
    sol = solution_initiale(n10, seed=42)
    r = evaluer_solution(sol, n10)

    assert math.isfinite(r.cout_total)
    assert r.statut_c1_contour in (STATUT_RESPECTEE, STATUT_VIOLEE)
    assert r.statut_c2_chevauchement == STATUT_RESPECTEE
    assert r.nb_chevauchements == 0
    assert r.statut_c3_thermique == STATUT_NON_DEFINIE
    assert r.statut_c4_connexion == STATUT_NON_DEFINIE
    assert r.contraintes_non_definies == ("thermique", "connexion")

    # Équivalence stricte entre evaluer_solution, cout et creer_fonction_cout
    assert cout(sol, n10) == pytest.approx(r.cout_total)
    fast = creer_fonction_cout(EvalConfig(), instance=n10)
    assert fast(sol, n10) == pytest.approx(r.cout_total)


def test_benchmark_mcnc_apte_terminaux_externes():
    apte = _charger_carte("data/test_cards/MCNC/apte.json")
    sol = solution_initiale(apte, seed=42)
    r = evaluer_solution(sol, apte)

    assert math.isfinite(r.cout_total)
    assert r.nb_chevauchements == 0
    assert r.statut_c2_chevauchement == STATUT_RESPECTEE
    assert r.statut_c3_thermique == STATUT_NON_DEFINIE
    assert r.statut_c4_connexion == STATUT_NON_DEFINIE

    # Cohérence avec les contrôles complémentaires du Membre 7
    measures = ExperimentEvaluator(apte).measure_placement(decoder(sol, apte)["positions"])
    assert measures.dimension_mismatches == 0
    assert (measures.outside_components == 0) == r.est_dans_outline


def test_instance_generee_pcb75():
    pcb75 = _charger_carte("data/generated/pcb_75_seed42.json")
    sol = solution_initiale(pcb75, seed=42)
    r = evaluer_solution(sol, pcb75)

    assert math.isfinite(r.cout_total)
    assert r.nb_chevauchements == 0
    assert cout(sol, pcb75) == pytest.approx(r.cout_total)
    assert creer_fonction_cout(EvalConfig(), instance=pcb75)(sol, pcb75) == pytest.approx(r.cout_total)


def test_instance_generee_dynamique():
    pytest.importorskip("numpy")
    from src.data_generator import generate_instance

    inst = generate_instance(15, seed=42)
    sol = solution_initiale(inst, seed=42)
    r = evaluer_solution(sol, inst)
    assert math.isfinite(r.cout_total)
    assert r.statut_c2_chevauchement == STATUT_RESPECTEE
    assert cout(sol, inst) == pytest.approx(r.cout_total)


def test_instance_enrichie_thermique_et_dmax_sur_n10():
    n10 = _charger_carte("data/test_cards/GSRC/n10.json")
    sol = solution_initiale(n10, seed=42)
    comp_ids = [c["id"] for c in n10["components"]]

    # Seuils très stricts -> C3 et C4 définies et violées
    n10_strict = {
        **n10,
        "thermal_pairs": [(comp_ids[0], comp_ids[1]), (comp_ids[2], comp_ids[3])],
        "d_th": 5000.0,
        "d_max": 1.0,
    }
    r_strict = evaluer_solution(sol, n10_strict)
    assert r_strict.toutes_contraintes_definies
    assert r_strict.statut_c3_thermique == STATUT_VIOLEE
    assert r_strict.statut_c4_connexion == STATUT_VIOLEE
    assert not r_strict.est_admissible

    # Seuils relâchés sur une paire réellement séparée -> C3 et C4 définies et respectées
    decoded_positions = decoder(sol, n10)["positions"]
    paire_separee = next(
        (a["id"], b["id"])
        for i, a in enumerate(decoded_positions)
        for b in decoded_positions[i + 1:]
        if distance_bord_a_bord(a, b) > 1.0
    )
    n10_souple = {
        **n10,
        "thermal_pairs": [paire_separee],
        "d_th": 1.0,
        "d_max": 1e6,
    }
    r_souple = evaluer_solution(sol, n10_souple)
    assert r_souple.toutes_contraintes_definies
    assert r_souple.statut_c3_thermique == STATUT_RESPECTEE
    assert r_souple.statut_c4_connexion == STATUT_RESPECTEE
    assert r_souple.cout_total < r_strict.cout_total


# ---------------------------------------------------------------------------
# Intégration bout-en-bout : Membres 2, 3, 4, 5 et 7
# ---------------------------------------------------------------------------

def test_integration_recuit_simule_bridge_ui_et_metriques():
    n10 = _charger_carte("data/test_cards/GSRC/n10.json")
    cfg = EvalConfig()
    services = Services(
        initial=solution_initiale,
        neighbor=voisin,
        cost=creer_fonction_cout(cfg, instance=n10),
        evaluate=evaluer_solution,
        positions=get_positions,
    )
    params = ParamsSA(alpha=0.90, iters_palier=25, max_iter=500, seed=42)
    initial, result = optimize(services, n10, params)

    assert result["cout_best"] <= result["cout_initial"]

    eval_init = evaluer_solution(initial, n10, cfg)
    eval_best = evaluer_solution(result["best"], n10, cfg)
    assert eval_best.nb_chevauchements == 0
    assert eval_best.cout_total == pytest.approx(result["cout_best"])

    # Compatibilité avec la table qualité du Membre 5
    html = quality_html(n10, eval_init, eval_best)
    assert "Surface occupée" in html

    # Compatibilité avec le suivi d'expériences du Membre 7
    run = ExperimentEvaluator(n10).measure_run(
        get_positions(n10, initial),
        get_positions(n10, result["best"]),
        scenario_id="GSRC/n10",
        method="Recuit simulé",
        seed=42,
        final_cost=result["cout_best"],
        duration_seconds=result["temps"],
        admissible=eval_best.est_admissible,
    )
    assert run.final.dimension_mismatches == 0


# ---------------------------------------------------------------------------
# Validation des entrées et gestion des erreurs
# ---------------------------------------------------------------------------

def test_config_et_entrees_invalides():
    with pytest.raises(ValueError):
        EvalConfig(alpha=-1.0)
    with pytest.raises(ValueError):
        EvalConfig(lambda_overlap=-0.5)
    with pytest.raises(ValueError):
        EvalConfig(d_max=0.0)
    with pytest.raises(ValueError):
        EvalConfig(wirelength_mode="manhattan")  # type: ignore[arg-type]

    # Coordonnée NaN
    with pytest.raises(ValueError):
        evaluer_solution(placement(float("nan")), INSTANCE, CFG)

    # Doublon ou composant manquant dans le placement
    with pytest.raises(ValueError):
        evaluer_solution([placement(2)[0], placement(2)[0]], INSTANCE, CFG)
    with pytest.raises(ValueError):
        evaluer_solution([placement(2)[0]], INSTANCE, CFG)

    # Paire thermique avec identifiant inconnu
    with pytest.raises(ValueError):
        evaluer_solution(placement(2), {**INSTANCE, "thermal_pairs": [("a", "inconnu")]}, CFG)
