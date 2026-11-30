# Journal du pilote ECR NGED

## 27 novembre 2026

### Sources et provenance

- Tour déclare l’ECR NGED via CKAN sous la clé `nationalgrid.co.uk/ecr` dans `workflows/inventory/nged.py`. Le dossier `data/` du checkout examiné contient des fichiers `.gitkeep`. La livraison et les sorties ETL restent à retrouver.
- L’inventaire historique de Tour, `docs/reports/legacy_inventory.yml`, cite `nged_ecr_jan_2026.csv` sans URL de téléchargement et avec une date qui diffère de celle du nom de fichier.
- Une copie candidate dans le checkout voisin `bsr_cim` contient 6 944 lignes de données. Son SHA-256 est `52914fadc08c21a9f205af596d7e804f99eb1f7ce854c62a06cd872191ad1c36`. Le portail NGED référence un fichier du même nom pour janvier 2026. L’identité entre la copie locale et le téléchargement officiel reste à vérifier. [Portail NGED](https://connecteddata.nationalgrid.co.uk/dataset/embedded-capacity-register)

### Contrôles et transformations repérés

- `workflows/tests/intermediate/test_ecr.py` vérifie l’identifiant projet utilisé par Tour, signale des capacités négatives et vérifie la normalisation des libellés de postes.
- `workflows/etl/intermediate_ecr.py` filtre les lignes NGED dont le maximum des capacités enregistrées, raccordée et acceptée, est inférieur à 1 MW. NGED annonce un registre couvrant les ressources à partir de 50 kW. Les mesures sur le fichier livré et celles sur la sortie intermédiaire peuvent donc avoir des dénominateurs différents. [Périmètre annoncé par NGED](https://commercial.nationalgrid.co.uk/our-network/embedded-capacity-register)

### État du pilote

Le périmètre et les contrôles candidats sont consignés dans le [plan](plan.md). La récupération d’une livraison vérifiable via Tour et la validation conjointe de la grille sont les prochaines étapes. Les mesures de qualité et la heatmap restent à produire.

### Livraison retenue pour le pilote

Le fichier a été récupéré sur le portail CKAN configuré pour la source `nationalgrid.co.uk/ecr` dans Tour. La ressource `82a4ae83-77a3-4e7b-9060-8072ed96de9d` s’intitule **ECR AUG 2026** et indique une dernière modification le **14 août 2026**. Le CSV téléchargé compte **7 211 enregistrements**, **60 colonnes** et **5 915 173 octets**. Son SHA-256 est `d2b5606f15eb968f3f6cf2160338010bf0a038eac0820e8050cc7022c022e10a`. La copie de travail est dans `/tmp/busbar-nged/nged_ecr_aug_2026.csv`. [Métadonnées CKAN](https://connecteddata.nationalgrid.co.uk/api/3/action/resource_show?id=82a4ae83-77a3-4e7b-9060-8072ed96de9d) · [Téléchargement NGED](https://connecteddata.nationalgrid.co.uk/dataset/55621879-bd56-48d8-8179-36daa38ede99/resource/82a4ae83-77a3-4e7b-9060-8072ed96de9d/download/nged_ecr_aug_2026.csv)

L’ancienne URL dont le nom évoque janvier renvoie actuellement les mêmes octets que l’URL officielle d’août. L’empreinte diffère de celle du fichier historique de `bsr_cim`. Le nom présent dans l’URL ne suffit donc pas à dater une livraison.

La [grille de contrôles](controls.md) est prête pour la revue conjointe. Le calcul des mesures attend la validation des règles.

### Première exécution

Les cinq catégories validées figurent dans la [heatmap locale](pilot/index.html). Les en-têtes attendus et la largeur des lignes satisfont le contrôle de conformité. Les **7 211** enregistrements ont un statut reconnu et une capacité enregistrée applicable renseignée, numérique et non négative. La cohérence chronologique est **non évaluée**. Aucun enregistrement ne renseigne les deux dates.

La première exécution utilise le CSV source. Les sorties `Intermediate`, `Primary` et `Master Data` de cette édition restent à examiner. Les agrégats, la provenance et les résultats RDF sont disponibles dans le [rapport JSON](pilot/report.json) et l’[évaluation RDF](pilot/assessment.ttl).

### Exploration de contrôles complémentaires

Sur le même CSV de 7 211 enregistrements, 6 050 lignes (83,90 %) ont une paire latitude–longitude numérique dans les plages usuelles et différente de `(0, 0)`. La mesure indique la couverture par les coordonnées publiées. L’objet localisé et la précision restent à confirmer.

Au moins un libellé de poste est renseigné sur 7 163 lignes (99,33 %). Le poste primaire est renseigné sur 5 942 lignes (82,40 %). La couverture du primaire se mesure ici sur tout le fichier à titre descriptif. Pour une note publique, il faut déterminer à quelles lignes ce niveau s’applique.

Parmi les 5 598 lignes au statut `connected`, 5 546 (99,07 %) ont une date de raccordement lisible. Parmi ces dates, 25 sont postérieures au 14 août 2026, date de dernière modification indiquée par CKAN. Un contrôle de cohérence sur cet écart demande de confirmer la date de référence de l’édition et le sens de `date_connected`. Les 1 613 lignes au statut `accepted to connect` ont une date d’acceptation lisible.

Ces résultats exploratoires n’ont pas modifié les couleurs de la heatmap.

### Pilote CIM EQ

Le [pilote EQ East Midlands](eq-pilot.md) a été exécuté sur le fichier historique Equipment 6.0 du 18 septembre 2025. Le ZIP officiel actuel et la version BSI consultée ont renvoyé HTTP 403. La heatmap distingue les mesures exécutées et la validation métier SHACL, qui reste à faire avec les contraintes compatibles.

### Itération CIM EQ

La deuxième exécution ajoute trois contrôles métier et de cohérence. Cinq segments de ligne déclarent une longueur de zéro et déclenchent une réserve orange pour les analyses de distance. Les deux contrôles sur les associations des segments et des extrémités de transformateurs passent. [Détails](eq-pilot.md#deuxième-exécution)

## 30 novembre 2026

Le ZIP de Tour a servi à générer un [second résultat EQ](pilot-eq-2026/index.html), pour le modèle existant de mai 2026. Le rapport enregistre séparément l’empreinte de l’archive et celle du fichier EQ. La [comparaison des éditions](eq-pilot.md#comparaison-des-éditions) présente les mesures communes et le périmètre de chaque population.
