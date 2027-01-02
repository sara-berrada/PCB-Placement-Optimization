"""Contrat d'interface avec les modules de l'équipe. Aucun algorithme de placement."""

from __future__ import annotations

import csv
import io
import math
import random
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any, Callable

from src.data_loader import load_benchmark
from src.evaluation import EvalConfig
from src.simulated_annealing import ParamsSA, recuit_simule

ROOT = Path(__file__).resolve().parents[1] / "data" / "raw" / "benchmarks"
_RANDOM_LOCK = Lock()


@dataclass(frozen=True)
class Services:
    """Une fonction manquante ne doit jamais être remplacée par un résultat fictif."""

    initial: Callable[[dict, int | None], Any] | None = None
    neighbor: Callable[..., Any] | None = None
    cost: Callable[[Any, dict], float] | None = None
    generate: Callable[[int, int], dict] | None = None
    show: Callable[[dict, Any, Any], None] | None = None
    positions: Callable[[dict, Any], list[dict]] | None = None
    evaluate: Callable[[Any, dict], Any] | None = None
    weighted_cost: Callable[[EvalConfig, dict], Callable[[Any, dict], float]] | None = None
    diagnose: Callable[[dict, Any], Any] | None = None
    experiment_run: Callable[[dict, Any, dict, str, int | None], Any] | None = None
    summarize_runs: Callable[[list], Any] | None = None

    @property
    def ready(self) -> bool:
        return all(callable(f) for f in (self.initial, self.neighbor, self.cost))


def catalog(root: Path = ROOT) -> dict[str, Path]:
    """Retenir uniquement les paires complètes du dépôt, dans l'ordre n10, n30…"""
    blocks = sorted(root.glob("*/*.block"), key=lambda p: (p.parent.name, len(p.stem), p.stem))
    return {f"{p.parent.name} · {p.stem}": p for p in blocks if p.with_suffix(".nets").is_file()}


def read_instance(block: Path) -> dict:
    instance = load_benchmark(block, block.with_suffix(".nets"))
    check_instance(instance)
    return instance


def check_instance(instance: dict) -> None:
    """Vérifie ce que l'interface consomme, sans imposer de règles de placement."""
    meta = instance["metadata"]
    width, height = meta["outline"]
    components, terminals = instance["components"], instance["terminals"]
    if not components or width <= 0 or height <= 0:
        raise ValueError("L’instance doit avoir une surface positive et au moins un composant.")
    if len(components) != meta["num_blocks"] or len(terminals) != meta["num_terminals"]:
        raise ValueError("Les effectifs ne correspondent pas aux métadonnées.")
    for block in components:
        if min(block["width"], block["height"]) <= 0:
            raise ValueError("Les dimensions d’un composant sont invalides.")
    for terminal in terminals:
        # Les jeux MCNC contiennent des terminaux hors du contour.
        if not all(math.isfinite(terminal[key]) for key in ("x", "y")):
            raise ValueError("Coordonnées de terminal invalides.")
    ids = {block["id"] for block in [*components, *terminals]}
    if len(ids) != len(components) + len(terminals):
        raise ValueError("Identifiants de composants ou terminaux en double.")
    if any(pin not in ids for net in instance["nets"] for pin in net):
        raise ValueError("Un réseau contient un identifiant inconnu.")


def invalid_params(p: ParamsSA) -> str | None:
    # ParamsSA refuse déjà lui-même les valeurs hors domaine (α, T_min, palier, limite).
    if p.T0 is not None and p.T0 <= p.T_min:
        return "La température initiale doit dépasser la température minimale."
    if p.max_iter // p.iters_palier > 50_000:
        return "Réduis la limite ou augmente le palier pour rester sous 50 000 paliers."
    return None


def invalid_weights(config: EvalConfig) -> str | None:
    if config.alpha == config.beta == 0:
        return "Donne un poids positif à la surface ou aux connexions."
    return None


@contextmanager
def _random_scope(seed):
    # Le moteur a ses propres générateurs, mais un service peut utiliser le module
    # random global : isoler les sessions Streamlit et restaurer l'état même sur erreur.
    with _RANDOM_LOCK:
        previous = random.getstate()
        try:
            random.seed(seed)  # None : nouvelle entropie, même si l’état est restauré.
            yield
        finally:
            random.setstate(previous)


def _admissibility(services: Services):
    """Coût et contrôle d'admissibilité à passer au moteur.

    Le moteur contrôle chaque candidat, mais n'utilise la réponse que si son coût
    bat le meilleur coût admissible. L'évaluation complète, lente, est donc évitée
    dans les autres cas, sans changer le résultat.
    """
    if not services.evaluate:
        return services.cost, None
    last, last_cost, best = None, math.inf, math.inf

    def cost(solution, instance):
        nonlocal last, last_cost
        last, last_cost = solution, services.cost(solution, instance)
        return last_cost

    def admissible(solution, instance):
        nonlocal best
        known = solution is last
        if known and last_cost >= best:
            return False
        valid = services.evaluate(solution, instance).est_admissible
        if valid and known:
            best = last_cost
        return valid

    return cost, admissible


def optimize(
    services: Services,
    instance: dict,
    p: ParamsSA
) -> tuple[Any, dict]:

    error = invalid_params(p)

    if error:
        raise ValueError(error)

    if not services.ready:
        raise RuntimeError(
            "Solution initiale, voisinage et coût PCB requis."
        )

    cost, admissible = _admissibility(services)

    with _random_scope(p.seed):

        # Génération de la solution initiale
        initial = services.initial(
            instance, p.seed
        )

        # Exécution du recuit simulé
        result = recuit_simule(
            instance,
            initial,
            services.neighbor,
            cost,
            p,
            admissible
        )

    return initial, result


def demonstrate(p: ParamsSA) -> dict:
    """Exemple numérique du __main__ du moteur, sans instance ni coût PCB."""
    error = invalid_params(p)
    if error:
        raise ValueError(error)

    def perturb(values, _instance, rng):
        candidate = values.copy()
        candidate[rng.randrange(len(values))] += rng.uniform(-1, 1)
        return candidate

    def sum_of_squares(values, _instance):
        return sum(x * x for x in values)

    with _random_scope(p.seed):
        return recuit_simule(None, [8., -6., 5., -4., 2.], perturb, sum_of_squares, p)


def history_csv(result: dict) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=(
        "iter", "T", "cout_courant", "cout_best_global", "cout_best_admissible", "accepte"))
    writer.writeheader()
    writer.writerows(result["historique"])
    return buffer.getvalue()
