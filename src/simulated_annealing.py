import copy
import math
import random
import time
from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class ParamsSA:
    T0: float | None = None
    alpha: float = 0.95
    iters_palier: int = 100
    T_min: float = 1e-3
    max_iter: int = 100_000
    seed: int | None = None

    def __post_init__(self):
        if self.T0 is not None:
            if not math.isfinite(self.T0) or self.T0 <= 0:
                raise ValueError("T0 doit être strictement positive.")

        if not 0 < self.alpha < 1:
            raise ValueError("alpha doit être compris entre 0 et 1.")

        if self.iters_palier <= 0:
            raise ValueError("iters_palier doit être strictement positif.")

        if not math.isfinite(self.T_min) or self.T_min <= 0:
            raise ValueError("T_min doit être strictement positive.")

        if self.max_iter <= 0:
            raise ValueError("max_iter doit être strictement positif.")


def calibrer_T0(
    sol0,
    instance,
    voisin,
    cout,
    rng,
    taux=0.8,
    n=50
):
    """
    Estime la température initiale à partir
    des dégradations observées sur des voisins.

    taux : probabilité souhaitée d'accepter
           une dégradation moyenne.
    n : nombre de voisins générés.
    """

    if not 0 < taux < 1:
        raise ValueError("taux doit être compris entre 0 et 1.")

    if n <= 0:
        raise ValueError("n doit être strictement positif.")

    c0 = cout(sol0, instance)

    deltas = []

    for _ in range(n):
        candidat = voisin(
            sol0,
            instance,
            rng=rng
        )

        delta = cout(candidat, instance) - c0

        if delta > 0:
            deltas.append(delta)

    # Aucune dégradation observée :
    # on utilise une température de secours.
    if not deltas:
        return 1.0

    delta_moyen = sum(deltas) / len(deltas)

    return -delta_moyen / math.log(taux)


def recuit_simule(
    instance,
    sol0,
    voisin,
    cout,
    p=None,
    admissible=None
):
    """
    Algorithme de recuit simulé pour le placement PCB.

    Paramètres
    ----------
    instance : données du problème PCB
    sol0 : solution initiale
    voisin : fonction de génération d'un voisin
    cout : fonction de coût à minimiser
    p : paramètres du recuit
    admissible : fonction retournant True si une solution
                 respecte toutes les contraintes.

    Retour
    ------
    Dictionnaire contenant les meilleures solutions,
    les coûts, l'historique et les statistiques.
    """

    p = p or ParamsSA()

    # Générateurs aléatoires indépendants
    rng_voisinage = random.Random(
        f"{p.seed}:voisinage" if p.seed is not None else None
    )

    rng_acceptation = random.Random(
        f"{p.seed}:acceptation" if p.seed is not None else None
    )

    rng_calibrage = random.Random(
        f"{p.seed}:calibrage" if p.seed is not None else None
    )

    debut = time.perf_counter()

    # 1. Température initiale
    if p.T0 is not None:
        T = p.T0
    else:
        T = calibrer_T0(
            sol0,
            instance,
            voisin,
            cout,
            rng=rng_calibrage
        )

    # 2. Initialisation de la solution courante
    cur = copy.deepcopy(sol0)
    c_cur = cout(cur, instance)

    if not math.isfinite(c_cur):
        raise ValueError("Le coût initial doit être fini.")

    # 3. Meilleure solution globale
    best_global = copy.deepcopy(cur)
    c_best_global = c_cur

    # 4. Meilleure solution admissible
    best_admissible = None
    c_best_admissible = float("inf")

    if admissible is not None and admissible(cur, instance):
        best_admissible = copy.deepcopy(cur)
        c_best_admissible = c_cur

    c_init = c_cur

    # 5. Statistiques
    iteration = 0
    acceptations = 0
    ameliorations = 0
    degradations_acceptees = 0

    historique = []

    # 6. Boucle principale
    while T > p.T_min and iteration < p.max_iter:

        for _ in range(p.iters_palier):

            if iteration >= p.max_iter:
                break

            # Génération d'un voisin
            candidat = voisin(
                cur,
                instance,
                rng=rng_voisinage
            )

            # Évaluation du candidat
            c_candidat = cout(candidat, instance)

            if not math.isfinite(c_candidat):
                raise ValueError(
                    "Le coût d'un candidat doit être fini."
                )

            # Différence de coût
            delta = c_candidat - c_cur

            # Critère de Metropolis
            accepte = (
                delta <= 0
                or rng_acceptation.random() < math.exp(-delta / T)
            )

            if accepte:

                cur = candidat
                c_cur = c_candidat
                acceptations += 1

                if delta < 0:
                    ameliorations += 1

                elif delta > 0:
                    degradations_acceptees += 1

                # Mise à jour de la meilleure solution globale
                if c_cur < c_best_global:
                    best_global = copy.deepcopy(cur)
                    c_best_global = c_cur

            # Vérification de l'admissibilité du candidat.
            # On vérifie aussi les candidats rejetés :
            # ils peuvent être les meilleurs placements admissibles.
            if admissible is not None and admissible(
                candidat,
                instance
            ):
                if c_candidat < c_best_admissible:
                    best_admissible = copy.deepcopy(candidat)
                    c_best_admissible = c_candidat

            iteration += 1

            # Historique détaillé à chaque itération
            historique.append({
                "iter": iteration,
                "T": T,
                "cout_courant": c_cur,
                "cout_best_global": c_best_global,
                "cout_best_admissible": (
                    c_best_admissible
                    if best_admissible is not None
                    else None
                ),
                "accepte": accepte
            })

        # Refroidissement géométrique
        T *= p.alpha

    # 7. Sélection de la solution finale
    # Priorité à une solution admissible si elle existe.
    if best_admissible is not None:
        best = best_admissible
        cout_best = c_best_admissible
        solution_admissible = True
    else:
        best = best_global
        cout_best = c_best_global
        solution_admissible = (
            admissible is None
        )

    temps = time.perf_counter() - debut

    # 8. Résultats
    return {
        "best": best,
        "cout_best": cout_best,

        "best_global": best_global,
        "cout_best_global": c_best_global,

        "best_admissible": best_admissible,
        "cout_best_admissible": (
            c_best_admissible
            if best_admissible is not None
            else None
        ),

        "solution_admissible": solution_admissible,

        "cout_initial": c_init,
        "historique": historique,
        "iterations": iteration,
        "temps": temps,

        "acceptations": acceptations,
        "ameliorations": ameliorations,
        "degradations_acceptees": degradations_acceptees,

        "taux_acceptation": (
            acceptations / iteration if iteration > 0 else 0.0
        )
    }


if __name__ == "__main__":

    # Test sur un problème mathématique simple
    seed = 42

    def cout_jouet(solution, instance):
        return sum(x * x for x in solution)

    def voisin_jouet(solution, instance, rng=None):
        rng = rng if rng is not None else random

        candidat = solution.copy()

        i = rng.randrange(len(candidat))
        candidat[i] += rng.uniform(-1, 1)

        return candidat

    rng_initial = random.Random(seed)

    sol0 = [
        rng_initial.uniform(-10, 10)
        for _ in range(5)
    ]

    params = ParamsSA(
        alpha=0.95,
        iters_palier=100,
        T_min=1e-3,
        max_iter=10_000,
        seed=seed
    )

    resultat = recuit_simule(
        instance=None,
        sol0=sol0,
        voisin=voisin_jouet,
        cout=cout_jouet,
        p=params
    )

    print("\n========== RÉSULTAT DU RECUIT ==========")
    print(f"Coût initial : {resultat['cout_initial']:.6f}")
    print(f"Meilleur coût : {resultat['cout_best']:.6f}")
    print(f"Itérations : {resultat['iterations']}")
    print(f"Temps : {resultat['temps']:.4f} secondes")
    print(f"Taux d'acceptation : {resultat['taux_acceptation']:.2%}")