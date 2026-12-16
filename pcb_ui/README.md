# Atelier PCB · interface graphique (membre 5)

Base de travail : `sara-berrada/PCB-Placement-Optimization`, branche `main`,
révision `1f62b2cd5ce62d52f5ef1b92cfba6d825f3e74b7`.

## Installation depuis les fichiers livrés

Le ZIP est un **complément** au dépôt : il ne contient ni les données ni le moteur.
Dans une copie du projet, vérifier que `app.py` est encore vide et que `pcb_ui/`
n'existe pas. Extraire `app.py` et le dossier `pcb_ui/` à la racine, au même niveau
que `src/`. Si ces chemins ont déjà été modifiés, comparer les versions avant de
les fusionner. Si vous utilisez le correctif Git séparé, **ne pas** extraire aussi le ZIP :
vérifier avec `git apply --check chemin/atelier-pcb.patch` puis utiliser
`git apply chemin/atelier-pcb.patch` sur la copie de travail.

Depuis la racine du dépôt, dans un environnement virtuel. Interface testée avec
Python 3.13.5 + Streamlit 1.40.2 et Python 3.12.16 + Streamlit 1.68.0,
avec Plotly 7.2.0 dans les deux cas :

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Sous Windows, remplacer `python` par `py` si nécessaire.
Pour vérifier les changements et les tests, sans les publier :

```sh
python -m pytest -q pcb_ui/tests
git status --short --untracked-files=all
```

## Parcours de vérification

1. **Instance.** Le sélecteur parcourt les paires `.block` / `.nets` de
   `data/raw/benchmarks/{GSRC,MCNC}` et appelle le vrai `load_benchmark`.
   Sur GSRC · n10 : contour 800 × 800, 10 composants, 69 terminaux et 118 réseaux.
   Le plan présente les coordonnées réelles de tous les terminaux, y compris
   hors du contour sur MCNC. Les composants sont tous dans l’inventaire ; leur
   taille est relative à une échelle commune, distincte de celle du plan. Cliquer,
   toucher ou utiliser Tab puis Entrée pour sélectionner un gabarit et lire son
   nombre de réseaux. La sélection ne déplace rien sur le plan. La grille de
   fond seule suit légèrement la souris ; l’effet respecte les préférences de
   réduction des animations et est inactif au toucher.
2. **Recuit.** Laisser le calibrage automatique ou indiquer une température
   initiale supérieure au seuil. La limite doit être un multiple des itérations
   par palier : le moteur teste l'arrêt entre deux paliers. Pour protéger
   l'interface, l'historique est limité à 50 000 paliers. La graine par défaut est 42.
3. **Tester le recuit.** À cette révision, `solution.py`, `neighborhood.py` et
   `evaluation.py` sont encore vides. La démonstration appelle réellement
   `recuit_simule` sur la somme des carrés de cinq nombres, indépendamment de la
   carte. Ce n'est **pas** une optimisation de PCB. Les coûts, la durée, le nombre
   d'itérations, la courbe et le CSV proviennent de cette exécution réelle.
4. **Exécution.** Basculer entre coûts et température, puis télécharger les
   mesures par palier. Changer l'instance ou les paramètres invalide le dernier
   calcul. Le moteur étant synchrone, aucun pourcentage fictif n'est affiché.

## Raccordement aux autres membres

Le seul point de raccordement est `render(Services(...))` dans `app.py`. Aucun
nom de fonction n'est présumé dans les modules encore vides. Importer les fonctions
validées par l'équipe et, si nécessaire, adapter leurs signatures dans l'interface.
Voici le contrat proposé (noms illustratifs, pas des imports existants) :

```python
render(Services(
    initial=solution_initiale,   # (instance, graine) -> solution
    neighbor=voisin,             # (solution, instance) -> nouvelle solution
    cost=cout,                   # (solution, instance) -> nombre fini à minimiser
    generate=generer,            # facultatif : (nombre_composants, graine) -> instance
    show=afficher,               # facultatif : (instance, départ, meilleure) -> None
    positions=projeter,          # facultatif : (instance, solution) -> liste de rectangles
))
```

- Quand les **trois premières** fonctions sont branchées, le bouton devient
  **Lancer l'optimisation**. L'adaptateur passe l'instance choisie, la solution
  initiale, les fonctions et un `ParamsSA` au moteur existant. Le voisin doit
  produire une nouvelle solution sans modifier la précédente. Une erreur ne
  déclenche jamais la démonstration à la place d'un placement.
- Le générateur active une entrée **Générer une instance** dans le sélecteur.
  Il doit produire le même dictionnaire sérialisable en JSON que `load_benchmark` :
  `metadata` (outline, num_blocks, num_terminals), `components` (id, width,
  height), `terminals` (id, x, y) et `nets` (listes d'identifiants).
- Le rappel `show` peut intégrer les visualisations de l’équipe via Streamlit.
  Le rappel facultatif `positions` expose chaque composant réel, une seule fois :
  `{id, x, y, width, height}`. Les `x,y` désignent le coin inférieur gauche
  dans le même repère que les terminaux du chargeur. Les dimensions sont les
  dimensions placées, rotation incluse. L’interface affiche tous les rectangles
  sans déplacer ni redimensionner les données, dans un cadre identique pour la
  solution initiale et celle optimisée. Elle ne calcule aucun placement et ne
  fabrique pas d’images avant/après en l’absence de coordonnées réelles.
- Les tests injectent des fonctions minimales isolées pour vérifier ce passage
  de données. La validation d'un placement PCB complet attend les vrais modules.
