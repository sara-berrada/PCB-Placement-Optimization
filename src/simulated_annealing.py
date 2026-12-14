import math
import random
import time
from dataclasses import dataclass


@dataclass
class ParamsSA:
    T0: float = None          # None -> calibrée automatiquement
    alpha: float = 0.95       # facteur de refroidissement , un refroidissement lineaire , multiplie par alpha , choisi d etre proche de 1 pour que le refroidissement soit plus lent
    iters_palier: int = 100   # itérations par palier de température
    T_min: float = 1e-3       # arrêt : température minimale
    max_iter: int = 100_000   # arrêt : nombre max d'itérations
    seed: int = None          # reproductibilité, ceci fixe le hasard pour pouvoir refaire exactement le meme run

#
def calibrer_T0(sol0, instance, voisin, cout, taux=0.8, n=50):
    """T0 telle qu'une dégradation moyenne soit acceptée avec probabilité `taux`."""
    c0 = cout(sol0, instance) #on calcule le cout de la solution de departe c0
    deltas = [d for d in (cout(voisin(sol0), instance) - c0 for _ in range(n)) if d > 0] #on genere n voisins et on calcule cout du voisin - co, on garde seulement les degradations 
    moy = sum(deltas) / len(deltas) if deltas else 1.0
    return -moy / math.log(taux)

#fct principale RECUIT SIMULE
def recuit_simule(instance, sol0, voisin, cout, p=None):
    p = p or ParamsSA()
    if p.seed is not None:
        random.seed(p.seed)
    t0 = time.time()
    T = p.T0 if p.T0 is not None else calibrer_T0(sol0, instance, voisin, cout)
    cur, c_cur = sol0, cout(sol0, instance)
    best, c_best = cur, c_cur
    c_init, it, historique = c_cur, 0, []
    #chaque tour de while est un pallier , on fait iters_palier essaie a la meme temperature , on note l etat dans l historique , puis on refroidit 
    while T > p.T_min and it < p.max_iter:
        for _ in range(p.iters_palier):
            cand = voisin(cur)
            c = cout(cand, instance)
            d = c - c_cur
            if d <= 0 or random.random() < math.exp(-d / T): #on accepte si c est mieux , sinon avec la proba 
                cur, c_cur = cand, c
                if c_cur < c_best:
                    best, c_best = cur, c_cur
            it += 1 #compte les iterations
        historique.append({"iter": it, "T": T, "cout_courant": c_cur, "cout_best": c_best})
        T *= p.alpha

    return {
        "best": best, "cout_best": c_best, "cout_initial": c_init,
        "historique": historique, "iterations": it, "temps": time.time() - t0,
    }


if __name__ == "__main__":
    # Test sur un problème jouet : minimiser sum(x_i^2) (optimum = 0)
    cout_jouet = lambda s, inst: sum(x * x for x in s)
    voisin_jouet = lambda s: [x + random.uniform(-1, 1) if i == random.randrange(len(s)) else x
                              for i, x in enumerate(s)]
    sol0 = [random.uniform(-10, 10) for _ in range(5)]
    res = recuit_simule(None, sol0, voisin_jouet, cout_jouet, ParamsSA(seed=42))
    print(f"coût initial {res['cout_initial']:.2f} -> final {res['cout_best']:.4f} "
          f"({res['iterations']} it, {res['temps']:.2f}s)")