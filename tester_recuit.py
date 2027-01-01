import random
import matplotlib.pyplot as plt
from src.data_loader import load_benchmark
from src.solution import solution_initiale, is_valid
from src.evaluation import cout, evaluer_solution
from src.neighborhood import voisin
from src.simulated_annealing import recuit_simule, ParamsSA

def visualiser_recuit(historique):
    iterations = [ligne["iter"] for ligne in historique]
    couts_courants = [ligne["cout_courant"] for ligne in historique]
    meilleurs_couts = [ligne["cout_best"] for ligne in historique]
    temperatures = [ligne["T"] for ligne in historique]

    # Graphique 1 : évolution des coûts
    plt.figure(figsize=(10, 5))

    plt.plot(iterations, couts_courants, marker="o",
             label="Coût courant")

    plt.plot(iterations, meilleurs_couts, marker="o",
             label="Meilleur coût")

    plt.xlabel("Nombre d'itérations")
    plt.ylabel("Coût")
    plt.title("Évolution des coûts pendant le recuit simulé")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    # Graphique 2 : évolution de la température
    plt.figure(figsize=(10, 5))

    plt.plot(iterations, temperatures, marker="o",
             label="Température")

    plt.xlabel("Nombre d'itérations")
    plt.ylabel("Température")
    plt.title("Refroidissement du recuit simulé")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    plt.show()
# 1. Charger l'instance
instance = load_benchmark(
    "data/raw/benchmarks/GSRC/n10.block",
    "data/raw/benchmarks/GSRC/n10.nets"
)

print("\n========== DONNÉES CHARGÉES ==========")
print("Nombre de composants :", len(instance["components"]))
print("Nombre de terminaux :", len(instance["terminals"]))
print("Nombre de nets :", len(instance["nets"]))
print("Contour :", instance["metadata"]["outline"])
from src.simulated_annealing import recuit_simule, ParamsSA
from src.neighborhood import voisin
from src.solution import solution_initiale
from src.evaluation import (
    creer_fonction_cout,
    evaluer_solution
)

# Chargement de l'instance
instance = load_benchmark(
    "data/raw/benchmarks/GSRC/n10.block",
    "data/raw/benchmarks/GSRC/n10.nets"
)

# Solution initiale
sol0 = solution_initiale(instance, seed=42)

# Fonction de coût optimisée
cout_rapide = creer_fonction_cout(instance=instance)

# Vérification de l'admissibilité
def verifier_admissibilite(solution, instance):
    return evaluer_solution(
        solution,
        instance
    ).est_admissible

# Paramètres
params = ParamsSA(
    T0=None,
    alpha=0.95,
    iters_palier=50,
    T_min=0.01,
    max_iter=1000,
    seed=42
)

# Exécution
resultat = recuit_simule(
    instance=instance,
    sol0=sol0,
    voisin=voisin,
    cout=cout_rapide,
    p=params,
    admissible=verifier_admissibilite
)

print("\n========== RÉSULTAT DU RECUIT ==========")
print("Coût initial :", resultat["cout_initial"])
print("Meilleur coût :", resultat["cout_best"])
print("Solution admissible :", resultat["solution_admissible"])
print("Itérations :", resultat["iterations"])
print("Temps :", resultat["temps"])
print("Taux d'acceptation :", resultat["taux_acceptation"])
#visualiser_recuit(resultat["historique"])
print("\n========== ÉVOLUTION PAR TEMPÉRATURE ==========")

print(f"{'Itération':<12} {'Température':<15} {'Coût courant':<18} {'Meilleur coût':<18}")

for ligne in resultat["historique"]:
    print(
        f"{ligne['iter']:<12} "
        f"{ligne['T']:<15.6f} "
        f"{ligne['cout_courant']:<18.6f} "
        f"{ligne['cout_best_global']:<18.6f}"
    )
# 6. Afficher les résultats
meilleure_solution = resultat["best"]

print("\n========== RÉSULTAT DU RECUIT ==========")
print("Meilleur coût :", resultat["cout_best"])
print("Nombre d'itérations :", resultat["iterations"])
print("Temps d'exécution :", resultat["temps"], "secondes")
print("Meilleure solution valide :", is_valid(meilleure_solution, instance))

print("\n========== COMPARAISON ==========")
print("Coût initial :", resultat["cout_initial"])
print("Meilleur coût :", resultat["cout_best"])

amelioration = (
    (resultat["cout_initial"] - resultat["cout_best"])
    / resultat["cout_initial"]
) * 100

print(f"Amélioration du coût : {amelioration:.2f}%")