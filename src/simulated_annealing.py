import math
import random
import time
from dataclasses import dataclass


@dataclass
class ParamsSA:

    T0: float | None = None
    alpha: float = 0.95
    iters_palier: int = 100
    T_min: float = 1e-3
    max_iter: int = 100_000
    seed: int | None = None


def calibrer_T0(sol0, instance, voisin, cout, taux=0.8, n=50):

    """
    Calcule une température initiale permettant
    d'accepter une dégradation moyenne avec
    une probabilité égale à taux.
    """

    c0 = cout(sol0, instance)

    deltas = [
        d for d in (
            cout(voisin(sol0), instance) - c0
            for _ in range(n)
        )
        if d > 0
    ]

    moy = sum(deltas) / len(deltas) if deltas else 1.0

    return -moy / math.log(taux)


def recuit_simule(instance, sol0, voisin, cout, p=None):

    p = p or ParamsSA()

    # Générateur indépendant pour l'acceptation
    rng_acceptation = random.Random(
        f"{p.seed}:acceptation"
        if p.seed is not None
        else None
    )

    t0 = time.time()

    # Température initiale
    T = (
        p.T0
        if p.T0 is not None
        else calibrer_T0(sol0, instance, voisin, cout)
    )

    # Solution courante
    cur = sol0
    c_cur = cout(sol0, instance)

    # Meilleure solution rencontrée
    best = cur
    c_best = c_cur

    c_init = c_cur
    it = 0
    historique = []

    # Boucle principale du recuit
    while T > p.T_min and it < p.max_iter:

        for _ in range(p.iters_palier):

            # Génération d'un voisin
            cand = voisin(cur)

            # Évaluation du voisin
            c = cout(cand, instance)

            # Variation du coût
            d = c - c_cur

            # Critère d'acceptation de Metropolis
            if d <= 0 or (
                rng_acceptation.random() < math.exp(-d / T)
            ):

                cur = cand
                c_cur = c

                # Mise à jour de la meilleure solution
                if c_cur < c_best:

                    best = cur
                    c_best = c_cur

            it += 1

        # Enregistrement du palier
        historique.append({
            "iter": it,
            "T": T,
            "cout_courant": c_cur,
            "cout_best": c_best
        })

        # Refroidissement géométrique
        T *= p.alpha

    return {
        "best": best,
        "cout_best": c_best,
        "cout_initial": c_init,
        "historique": historique,
        "iterations": it,
        "temps": time.time() - t0
    }


if __name__ == "__main__":

    # Test sur un problème jouet
    seed = 42

    # Générateurs indépendants
    rng_initial = random.Random(seed)

    rng_voisin = random.Random(
        f"{seed}:voisinage"
    )

    def cout_jouet(s, inst):

        return sum(x * x for x in s)

    def voisin_jouet(s):

        candidat = s.copy()

        i = rng_voisin.randrange(len(s))

        candidat[i] += rng_voisin.uniform(-1, 1)

        return candidat

    sol0 = [
        rng_initial.uniform(-10, 10)
        for _ in range(5)
    ]

    res = recuit_simule(
        None,
        sol0,
        voisin_jouet,
        cout_jouet,
        ParamsSA(seed=seed)
    )

    print(
        f"Coût initial : {res['cout_initial']:.2f}"
        f" -> Coût final : {res['cout_best']:.4f}"
        f" ({res['iterations']} itérations, "
        f"{res['temps']:.2f}s)"
    )