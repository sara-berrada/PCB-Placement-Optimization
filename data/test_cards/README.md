# Cartes de test issues des benchmarks

Les 11 fichiers JSON de `GSRC/` et `MCNC/` sont des copies structurées des paires
`.block` / `.nets` déjà présentes dans `data/raw/benchmarks/`. Ils utilisent le
schéma retourné par `src.data_loader.load_benchmark` : `metadata`, `components`,
`terminals` et `nets`. Le fichier `manifest.json` donne, pour chaque carte, les
chemins et empreintes SHA-256 des sources et de l'export, ainsi que les effectifs.

Aucun composant, réseau, terminal, coefficient de connexion ou contrainte thermique
n'a été ajouté. Les coordonnées d'origine sont conservées, y compris celles de
terminaux MCNC situés hors du contour déclaré. Le contour est ici une donnée
source ; son interprétation comme limite ou variable d'optimisation reste à
définir avec l'équipe avant les expériences.

Pour reconstruire ces fichiers à partir des benchmarks :

```sh
python scripts/export_test_cards.py
```

Ces cartes sont les entrées de test. Elles ne contiennent ni placements calculés,
ni scores, ni résultats d'expérimentation.
