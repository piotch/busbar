# Pilote qualité CIM EQ de NGED East Midlands

Le pilote évalue deux modèles LTDS Equipment du réseau existant de NGED East Midlands. La heatmap présente les opérateurs en colonnes et les catégories de qualité en lignes, avec les règles et les populations évaluées derrière chaque résultat.

- [Heatmap interactive](preview/index.html)
- [Catégories, exemples et contrôles implémentés](implemented-checks.md)
- [Livraisons, comparaison et reproduction](eq-pilot.md)
- [Journal du pilote](journal.md)
- [Issue GitHub #18](https://github.com/piotch/busbar/issues/18)

L’aperçu interactif embarque les deux rapports EQ versionnés pour fonctionner directement depuis le disque. Après une nouvelle évaluation, mettre à jour `preview/reports.js` à partir des rapports JSON correspondants.

Pour exécuter les tests du pilote depuis la racine du dépôt.

```bash
uv run --locked python -m unittest discover -s scripts/tests
```
