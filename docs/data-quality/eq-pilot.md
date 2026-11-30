# Pilote CIM EQ NGED East Midlands

La question publique est de savoir si la livraison permet d’inventorier les équipements et de lire leurs liens dans le modèle publié. Le pilote applique les cinq catégories de qualité à un modèle RDF/XML et aux archives qui le livrent.

## Livraison

L’API CKAN désigne le paquet LTDS CIM East Midlands. Son téléchargement a renvoyé HTTP 403. L’évaluation a utilisé le fichier EQ historique conservé dans le checkout voisin `bsr_cim`, qui correspond par son nom et son en-tête à [l’édition cataloguée dans Busbar](../../catalogue.ttl). Le fichier déclare le profil Equipment 6.0, le scénario du 18 septembre 2025 et l’autorité NGED/LTDS/EMIDS. Le rapport contient son empreinte SHA-256. [Catalogue NGED](https://connecteddata.nationalgrid.co.uk/dataset/ltds-common-information-model)

## Contrôles

Les contrôles préliminaires portent sur le profil déclaré, la lecture RDF/XML, la présence des liens des terminaux, leur résolution dans le fichier EQ et la lisibilité numérique des tensions nominales. La résolution d’une référence dans ce fichier ne valide pas la topologie électrique. Une référence absente doit être examinée avec les fichiers associés avant d’affecter la couleur.

L’archive SHACL publique d’Ofgem consultée contient une définition EQ datée de décembre 2023 qui déclare une version de contraintes 1.0.0. Sa correspondance avec Equipment 6.0 reste à établir. La page BSI consultée a renvoyé HTTP 403. La validation métier SHACL et l’intégrité du paquet sont signalées comme non évaluées. [Direction LTDS et archive SHACL d’Ofgem](https://www.ofgem.gov.uk/decision/long-term-development-statement-direction)

## Livrables

- [Heatmap](pilot-eq/index.html)
- [Mesures et provenance JSON](pilot-eq/report.json)
- [Mesures DQV et provenance RDF](pilot-eq/assessment.ttl)

Depuis la racine du dépôt, rejouer l’évaluation sur le fichier historique.

```bash
uv run --no-project --with 'rdflib>=7.1,<8' python -m scripts.nged_eq_quality \
  /chemin/vers/LTDS_EMIDS_2025-02_EQ_2025-09-18_v1.0.xml --output docs/data-quality/pilot-eq
uv run --no-project --with 'rdflib>=7.1,<8' python -m unittest discover -s scripts/tests
```

## Deuxième exécution

La validité métier affiche **orange** pour l’analyse des distances. La règle Busbar exige une longueur finie et strictement positive pour chaque segment de ligne. **1 892 segments sur 1 897 (99,74 %) satisfont la règle. Cinq déclarent une longueur de zéro.** Une exception suffit à écarter le vert pour cet usage, car la longueur d’un chemin qui emprunte l’un de ces segments pourrait être sous-estimée. Les seuils de 90 % et 99 % continuent de s’appliquer aux autres mesures. La règle est un choix de méthode pour le pilote et la conformité SHACL reste non évaluée. Vérifier s’il s’agit de liaisons modélisées à longueur nulle ou de valeurs manquantes encodées par zéro.

Deux contrôles supplémentaires de cohérence passent. Les 1 897 segments ont deux terminaux rattachés à des nœuds distincts. Les 1 886 extrémités de transformateurs sont associées au même transformateur que leur terminal.

## Jeu de contraintes identifié

Les notes du cycle LTDS de novembre 2025 identifient `LTDS_Complete_EQ_Edition6.ttl` comme jeu de contraintes EQ du Stage 1.3 et `LTDS_Merged_EQ_RDFSv2020_v6-0-0.rdf` comme profil RDFS associé. Le fichier NGED du pilote déclare Equipment 6.0. Ofgem indique que la bibliothèque et son historique sont désormais hébergés sur le GB CIM Engagement Hub de BSI. [Direction LTDS d’Ofgem](https://www.ofgem.gov.uk/decision/long-term-development-statement-direction)

La validation attend le paquet d’artefacts Stage 1.3 contenant ce fichier Turtle et sa documentation d’applicabilité. La page de version BSI a renvoyé HTTP 403. L’ancien dépôt cité dans les notes ne fournit plus son arborescence publique à l’URL testée. Le ZIP Ofgem de 2024 contient `LTDS_Merged_EQ_SHACL.ttl` en version 1.0.0 et n’établit pas la compatibilité avec le profil du pilote.

## Diagnostic SHACL sans compte BSI

Le diagnostic a utilisé cinq contraintes de cardinalité de l’archive publique Ofgem de 2024, toutes avec une cardinalité de 1 à 1 sur leurs classes cibles. Les deux relations d’un terminal vers son équipement et son nœud ont été contrôlées sur 24 276 terminaux. La relation au terminal et le numéro d’extrémité ont été contrôlés sur 1 886 extrémités de transformateurs. La présence d’une longueur a été contrôlée sur 1 897 segments de ligne. **pySHACL a retourné zéro violation sur ces cinq contraintes.**

La source est `LTDS_Merged_EQ_SHACL.ttl` (SHA-256 `2f16de16858738ca9e2998b6653e03d214b400d3f050129c3d0aeff8bfdbf3b5`). Seuls les chemins, classes cibles et bornes de cardinalité sélectionnés ont été utilisés. La présence d’une longueur reste compatible avec une valeur de zéro. Le résultat de conformité au profil EQ 6.0 complet reste non évalué. [Archive SHACL publique d’Ofgem](https://www.ofgem.gov.uk/sites/default/files/2024-04/Grid_Modelling_Appendix_6_LTDS_Subset_of_CGMES_Constraints_in_SHACL.zip)

## Archives récupérées via Tour

Le ZIP historique fourni le 30 novembre 2026 contient un seul EQ du 18 septembre 2025, profil Equipment 6.0. Son XML a le même SHA-256 que l’artefact déjà évalué. La copie de Tour confirme donc l’identité du fichier du pilote.

Le second ZIP contient trois cas imbriqués. Les deux cas « réseau existant » utilisent le même EQ du 21 mai 2026, profil Equipment 8.0. Le premier accompagne cet EQ des profils SC et SCR. Le second l’accompagne du profil SYSCAP. Le cas prospectif 2026–2027 contient un autre EQ et un SYSCAP, avec une date de scénario au 1er avril 2027. Les contrôles CRC des archives passent et toutes les dépendances déclarées dans les en-têtes se résolvent dans leur cas.

Les contrôles Busbar rejoués sur l’EQ du réseau existant donnent 22 544 terminaux avec les deux références attendues et résolues dans le fichier. Les 1 935 segments ont deux terminaux sur des nœuds distincts, et les 1 874 extrémités de transformateur satisfont le contrôle de rattachement. Le contrôle de longueur reste orange pour l’analyse des distances. 1 927 segments sur 1 935 satisfont la règle de longueur strictement positive. Les constats restent propres à chaque version du modèle.

Les deux archives contiennent les données CIM. Le jeu de contraintes SHACL de référence reste à obtenir, en Equipment 6.0 pour le fichier historique ou en Equipment 8.0 pour le fichier de mai.

## Comparaison des éditions

| Contrôle | EQ 6.0, septembre 2025 | EQ 8.0, mai 2026 |
| --- | ---: | ---: |
| Références de terminal résolues dans EQ | 48 552 / 48 552 | 45 088 / 45 088 |
| Segments à deux extrémités distinctes | 1 897 / 1 897 | 1 935 / 1 935 |
| Rattachement des extrémités de transformateur | 1 886 / 1 886 | 1 874 / 1 874 |
| Longueur strictement positive | 1 892 / 1 897 (99,74 %) | 1 927 / 1 935 (99,59 %) |
| Longueur déclarée égale à zéro | 5 | 8 |

Les populations diffèrent entre les éditions. La comparaison porte sur les résultats de chaque fichier et aucune correspondance individuelle d’équipements entre éditions n’a été établie. Pour mai 2026, les trois cas du ZIP contiennent les profils attendus et leurs dépendances déclarées se résolvent dans chaque cas. Les mesures d’équipement portent sur le seul EQ du réseau existant, commun aux deux cas existants.

- [Heatmap de mai 2026](pilot-eq-2026/index.html)
- [Rapport JSON de mai 2026](pilot-eq-2026/report.json)
- [Export RDF de mai 2026](pilot-eq-2026/assessment.ttl)

Pour rejouer ce résultat à partir du ZIP téléchargé dans Tour, depuis la racine du dépôt.

```bash
uv run --no-project --with 'rdflib>=7.1,<8' python -m scripts.nged_eq_quality \
  /chemin/vers/07d584aee2740fd7f80c86e5819c7406.zip --output docs/data-quality/pilot-eq-2026
```

## Contrôles Tour sur le cas existant de mai 2026

L’extracteur CIM de Tour et les trois transformations `Intermediate` ont été exécutés sur l’EQ 8.0 du cas FaultLevel Existing. Les Parquet ont été générés dans un répertoire temporaire et utilisés comme entrées des fonctions de test existantes de Tour pour NGED East Midlands.

- **Circuits** — les deux contrôles d’identifiant et de puissance nominale maximale passent sur la sortie de 6 305 circuits. Les 1 935 segments AC ont quatre valeurs saisonnières positives après transformation.
- **Transformateurs** — les quatre contrôles passent sur 936 transformateurs. Ils vérifient l’identifiant, le type, l’ordre des tensions et l’absence de groupe BSP pour les transformateurs classés BSP.
- **Postes** — le contrôle d’identifiant passe. Le contrôle du type émet un avertissement sur **215 postes sur 733 (29,33 %)**. Les libellés hors liste Tour sont `other party` (204), `switching site` (7) et `other dno boundary` (4). Il s’agit d’un écart à la liste attendue par Tour (`gsp`, `bsp`, `primary`). La conformité de ces libellés au profil LTDS fait l’objet d’une vérification distincte.
- **Primary** — la fonction de regroupement de Tour, exécutée sur les sorties locales, forme 477 groupes (387 Primary, 76 BSP, 14 GSP). Le pipeline complet applique aussi des corrections et enrichit les coordonnées à partir d’une autre source. Les tests de la sortie Primary complète restent à exécuter.

L’avertissement de classification est conservé comme résultat Tour sur sa sortie `Intermediate`. La heatmap de la livraison EQ reste fondée sur les contrôles explicitement appliqués au modèle source.

## Contrôles complémentaires sur les caractéristiques assignées

La sous-catégorie **Transformer ratings** vérifie séparément la tension et la puissance apparente assignées de chaque extrémité, ainsi que l’ordre des tensions entre les extrémités 1 et 2, selon la convention qui place le côté haute tension en premier. Les trois contrôles passent sur les deux éditions. L’écart observé entre une tension assignée de 11,5 kV et une tension de base de 11 kV reste descriptif jusqu’à la définition d’une tolérance justifiée.

Le contrôle des puissances saisonnières de circuit reste un diagnostic de la donnée transformée. Tour relie les points de limite saisonniers aux équipements, retient le maximum en cas de valeurs multiples, remplace les valeurs manquantes par zéro et convertit les limites de courant en MVA à partir de la tension nominale. Un futur contrôle de la livraison devra établir la couverture des valeurs avant ces opérations. [Contrôles implémentés](implemented-checks.md)
