"""Tests de la partie évaluation (Membre 3).

Exemple de base : deux composants 2x2 connectés (c = 1), alpha = beta = 1,
sans normalisation, lambda = 10. Chaque résultat se vérifie à la main.
"""
import pytest

from src.evaluation import EvalConfig, cout, creer_fonction_cout, evaluer_solution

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