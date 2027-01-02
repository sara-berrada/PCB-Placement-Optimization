# Atelier PCB · interface graphique (membre 5)

Interface Streamlit pour choisir une carte, régler le recuit simulé, lancer
l'optimisation et juger le placement obtenu. Elle utilise les vrais modules de
l'équipe : elle ne contient aucun algorithme de placement ni aucun calcul de coût.

## Lancer l'interface

Depuis la racine du dépôt :

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Sous Windows, créer l'environnement avec `py -m venv .venv`, puis remplacer
`.venv/bin/python` par `.venv\Scripts\python`.
Version actuelle testée avec Python 3.9.6, Streamlit 1.50.0 et Plotly 7.1.0.

Lancer les tests :

```sh
.venv/bin/python -m pytest -q pcb_ui/tests
```

## Utilisation

1. **Instance.** Choisir l'un des 11 benchmarks (GSRC, MCNC) ou « Générer une
   instance » : de 10 à 300 composants, avec une graine. L'onglet **Instance**
   montre le contour, les terminaux fixes (y compris hors contour sur MCNC) et
   l'inventaire des composants. Cliquer sur un composant affiche sa taille et son
   nombre de réseaux.
2. **Recuit simulé.** Température initiale (automatique ou fixée), facteur α de
   refroidissement, température minimale, itérations par palier, limite
   d'itérations et graine. Le calcul s'arrête à la limite, même au milieu d'un
   palier.
3. **Poids du coût.** Importance de la surface et des connexions, puis pénalités.
   Ces poids ne sont pas le facteur α du recuit. Une pénalité est grisée si
   l'instance ne définit pas la contrainte correspondante.
4. **Lancer l'optimisation.** L'onglet **Exécution** affiche :
   - le coût initial, le meilleur coût, le gain, les itérations et la durée ;
   - le verdict « Placement valide » ou « Placement non valide » ;
   - un tableau initial / optimisé : surface, dimensions, longueur des connexions,
     dépassement du contour et violations ;
   - la courbe des coûts ou de la température. L'export CSV contient une ligne par
     itération ; la courbe n'en affiche qu'environ 2 000 au plus.

   Si le recuit rencontre un placement valide, il garde le meilleur d'entre eux,
   même si un placement non valide coûte moins cher. La courbe montre alors les deux.

   Sous la courbe, deux plans à la même échelle montrent les placements initial
   et optimisé. Un réseau peut être sélectionné pour voir ses membres et les
   terminaux fixes peuvent être affichés sur demande. Les traits sont un schéma
   2D des connexions demandées, pas des pistes de cuivre routées. Les composants
   de paires thermiques sont colorés en rouge lorsque l'instance en définit.

Changer l'instance ou un réglage efface le dernier résultat. Les coûts obtenus avec
des poids différents ne se comparent pas : comparer la surface et les connexions.

## Limites connues

- Les benchmarks GSRC et MCNC ne contiennent ni paires thermiques ni longueur
  maximale de connexion : l'interface affiche « Non définie » et le verdict le
  précise. Les instances générées définissent ces deux contraintes.
- Le calcul est synchrone et le moteur ne communique pas son avancement : il n'y a
  pas de barre de progression. Sur `n300`, 2 000 itérations prennent environ 20 s.
- Un gain élevé ne garantit pas un placement valide : toujours lire le verdict.

## Raccordement aux modules de l'équipe

Tout passe par `render(Services(...))` dans `app.py` :

| Champ | Fonction branchée | Signature attendue |
|---|---|---|
| `initial` | `src.solution.solution_initiale` | `(instance, graine) -> solution` |
| `neighbor` | `src.neighborhood.voisin` | `(solution, instance, rng) -> nouvelle solution` |
| `cost` | `src.evaluation.cout` | `(solution, instance) -> nombre à minimiser` |
| `weighted_cost` | `src.evaluation.creer_fonction_cout` | `(EvalConfig, instance) -> fonction de coût` |
| `evaluate` | `src.evaluation.evaluer_solution` | `(solution, instance) -> EvaluationResult` |
| `diagnose` | `app.experiment_diagnostics` | `(instance, solution) -> contrôles complémentaires` |
| `experiment_run` | `app.experiment_run` | `(instance, départ, résultat, nom, graine) -> essai mesuré` |
| `summarize_runs` | `ExperimentEvaluator.summarize_runs` | `(essais) -> statistiques` |
| `positions` | non branché | `(instance, solution) -> liste de {id, x, y, width, height}` |
| `generate` | `src.data_generator.generate_instance` | `(nombre de composants, graine) -> instance` |
| `show` | `src.visualization.show_placements` | `(instance, départ, meilleure) -> None` |

- `initial`, `neighbor` et `cost` sont obligatoires pour optimiser. Sans eux,
  l'interface revient à un essai numérique du recuit, signalé « Mode démonstration ».
  Une erreur ne déclenche jamais cet essai à la place d'un placement.
- `weighted_cost`, s'il est fourni, affiche la section des poids et remplace `cost`
  pendant le calcul.
- `evaluate`, s'il est fourni, sert aussi à contrôler la validité pendant le recuit.
- `voisin` doit renvoyer une nouvelle solution sans modifier la précédente.
- Une instance suit le format de `load_benchmark` : `metadata` (outline, num_blocks,
  num_terminals), `components` (id, width, height), `terminals` (id, x, y) et `nets`.
- `x` et `y` désignent le coin inférieur gauche, dans le repère des terminaux.
- `show` reçoit l'instance, la solution initiale et la meilleure solution. La fonction
  du membre 6 les décode et les dessine avec Plotly dans Streamlit. Le crochet
  `positions` reste disponible pour le dessin simple de `preview.py`, sans être
  branché en parallèle afin d'éviter deux rendus identiques.

## Fichiers

| Fichier | Rôle |
|---|---|
| `app.py` | Branche les fonctions de l'équipe |
| `pcb_ui/workspace.py` | Réglages, lancement et affichage des résultats |
| `pcb_ui/bridge.py` | Communication avec le moteur et contrôle des paramètres |
| `pcb_ui/quality.py` | Verdict et tableau de qualité |
| `pcb_ui/preview.py`, `scene.css`, `scene.js` | Plan de la carte et inventaire |
| `pcb_ui/style.css`, `.streamlit/config.toml` | Style et thème clair |
| `src/visualization.py` | Plans des placements et liens entre composants |
| `src/experiment_metrics.py` | Comptes complémentaires et statistiques entre essais |

## Répartition des mesures

- Déjà affichés par l'interface et le module d'évaluation : coût initial/final,
  gain, durée, surface, largeur/hauteur, longueur des connexions, dépassement
  du contour, chevauchements, violations thermiques et connexions trop longues
  lorsque l'instance définit ces deux dernières contraintes.
- Complément dans **Exécution** : nombre de composants hors contour
  et nombre de composants dont les dimensions diffèrent de l'instance source,
  chacun pour le placement initial et optimisé. Le dépassement existant mesure
  une distance ; ce nouveau compte indique combien de composants sont touchés.
- **Exécution** conserve les essais de la session pour une même carte et les
  mêmes réglages hors graine, puis affiche leur nombre, le coût final moyen,
  son écart-type, le meilleur coût, la durée moyenne et le taux de placements
  admissibles. Relancer une graine
  remplace l'essai précédent de cette graine. Ce journal n'est pas persisté
  après la fermeture de la session.
