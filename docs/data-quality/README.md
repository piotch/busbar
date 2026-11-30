# Pilote qualité des données DNO

Busbar vise une heatmap publique, actualisée au fil des éditions, avec les DNO en colonnes et les catégories de contrôles en lignes. Elle doit aider un lecteur à déterminer s’il peut dresser un premier état des lieux des projets recensés dans un registre de capacité.

Le pilote porte sur **une édition de l’Embedded Capacity Register (ECR) de NGED**. Les couleurs porteront sur cette livraison précise. L’édition pilote retenue est celle d’août 2026.

- [Catégories et contrôles implémentés](implemented-checks.md)
- [Aperçu interactif de la heatmap EQ](preview/index.html)
- [Plan et méthode](plan.md)
- [Règles ECR et contrôles candidats](controls.md)
- [Journal des constats et des réalisations](journal.md)
- [Issue GitHub #18](https://github.com/piotch/busbar/issues/18)
- [Heatmap du pilote NGED](pilot/index.html)
- [Rapport JSON](pilot/report.json) et [mesures RDF](pilot/assessment.ttl)

Pour rejouer les mesures sur le CSV fixé par son empreinte, exécuter depuis la racine du dépôt.

```bash
python3 scripts/nged_quality.py /chemin/vers/nged_ecr_aug_2026.csv --output docs/data-quality/pilot
uv run --no-project --with 'rdflib>=7.1,<8' python -m unittest discover -s scripts/tests
```

## Pilote complémentaire CIM EQ

[Livraison, contrôles et heatmap NGED East Midlands](eq-pilot.md)

The interactive EQ preview embeds the two checked-in pilot reports so it works when opened directly from disk. Update `preview/reports.js` from the corresponding JSON reports when refreshing this preview. The individual generated reports are reproducible from the source files with the commands above and in the EQ pilot notes.
