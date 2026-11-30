# Contrôles implémentés dans le pilote qualité Busbar

La [heatmap interactive](preview/index.html) compare les catégories de qualité des modèles LTDS Equipment (EQ). Elle permet de basculer entre les deux éditions évaluées de NGED East Midlands. L’ECR NGED a son propre [rapport de qualité](pilot/index.html). Les résultats portent sur des livraisons précises et les autres DNO sont affichés comme non évalués dans le pilote.

## Les cinq catégories

| Catégorie | Ce que le contrôle cherche à établir |
| --- | --- |
| **Conformité de la livraison** | Le fichier ou le paquet correspond aux éléments annoncés ou attendus par le contrôle. |
| **Complétude** | Les propriétés ou références attendues sont présentes pour les objets auxquels elles s’appliquent. |
| **Validité technique** | Le fichier et les valeurs peuvent être lus dans le format et le type attendus. |
| **Validité métier** | Une valeur est admissible compte tenu de ce qu’elle représente ou de l’usage évalué. |
| **Cohérence** | Les informations et références compatibles entre objets, fichiers ou propriétés peuvent être vérifiées. |

La complétude, la validité et la cohérence reprennent les dimensions du cadre britannique. Busbar distingue deux formes de validité pour rendre visibles les exigences métier. La conformité de la livraison s’inspire des contrôles de publication du portail européen. Les rapports RDF utilisent DQV pour les mesures et PROV-O pour les relier à l’évaluation. [Cadre britannique de qualité des données](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework) · [Méthodologie MQA](https://data.europa.eu/mqa/methodology?locale=en) · [DQV](https://www.w3.org/TR/vocab-dqv/)

## Contrôles du modèle CIM EQ de NGED East Midlands

La colonne historique ci-dessous correspond au rapport sur le fichier EQ autonome du **18 septembre 2025**. La colonne **21 mai 2026** correspond au modèle du réseau existant, partagé par deux cas du ZIP de Tour. Les contrôles de paquet et de dépendances couvrent aussi le troisième cas du ZIP. Les mesures d’équipement de mai portent sur le modèle existant.

| Catégorie | Contrôle et population évaluée | EQ 6.0, septembre 2025 | EQ 8.0, mai 2026 |
| --- | --- | ---: | ---: |
| Conformité | Le fichier EQ déclare la version de profil attendue. | 1 / 1 | 1 / 1 |
| Conformité | Chaque cas du ZIP contient les fichiers attendus et chacun déclare le profil attendu. | Non évalué dans le rapport historique | 3 / 3 |
| Complétude | Chaque terminal possède exactement une référence d’équipement. | 24 276 / 24 276 | 22 544 / 22 544 |
| Complétude | Chaque terminal possède exactement une référence de nœud de connectivité. | 24 276 / 24 276 | 22 544 / 22 544 |
| Validité technique | Le fichier EQ peut être lu comme RDF/XML. | 1 / 1 | 1 / 1 |
| Validité technique | Chaque tension nominale fournie se lit comme un nombre fini. | 6 / 6 | 5 / 5 |
| Validité métier | Chaque segment AC possède une seule longueur, finie et strictement positive, pour une analyse de distance. | **Orange** · 1 892 / 1 897 · 5 zéros | **Orange** · 1 927 / 1 935 · 8 zéros |
| Validité métier | Conformité au jeu officiel SHACL de la version EQ déclarée. | Non évalué | Non évalué |
| Cohérence | Parmi les terminaux dotés d’une référence d’équipement unique, cette référence se résout vers un objet typé dans EQ. | 24 276 / 24 276 | 22 544 / 22 544 |
| Cohérence | Parmi les terminaux dotés d’une référence de nœud unique, cette référence se résout vers un nœud de connectivité dans EQ. | 24 276 / 24 276 | 22 544 / 22 544 |
| Cohérence | Chaque segment AC a deux terminaux associés à deux nœuds distincts. | 1 897 / 1 897 | 1 935 / 1 935 |
| Cohérence | Chaque extrémité de transformateur et son terminal désignent le même transformateur. | 1 886 / 1 886 | 1 874 / 1 874 |
| Cohérence | Les identifiants de modèle sont présents et distincts dans chaque cas, et les dépendances déclarées dans les en-têtes se résolvent dans ce cas. | Non évalué dans le rapport historique | 3 / 3 |

Les contrôles chiffrés qui passent entièrement sont verts. La longueur nulle déclenche une réserve pour le calcul des distances. Les liens entre objets d’EQ, SYSCAP, SC et SCR restent à contrôler.

La heatmap reprend les [mesures EQ 6.0](pilot-eq/report.json) et les [mesures EQ 8.0](pilot-eq-2026/report.json). Les [détails des livraisons et la procédure de reproduction](eq-pilot.md) décrivent les fichiers d’entrée et leur identification.

## Contrôles de l’ECR NGED d’août 2026

| Catégorie | Contrôle et population évaluée | Résultat |
| --- | --- | --- |
| Conformité | Les en-têtes nécessaires au pilote apparaissent une seule fois et les lignes ont la largeur attendue. | 1 / 1 fichier |
| Complétude | Parmi les lignes dont le statut est reconnu, la capacité enregistrée applicable au statut est renseignée. | 7 211 / 7 211 |
| Validité technique | Les capacités applicables renseignées se lisent comme des nombres finis. | 7 211 / 7 211 |
| Validité métier | Le statut est reconnu comme `connected` ou `accepted to connect`. | 7 211 / 7 211 |
| Validité métier | Les capacités applicables et interprétables sont supérieures ou égales à zéro. | 7 211 / 7 211 |
| Cohérence | Les dates d’acceptation et de raccordement d’un même raccordement sont dans l’ordre attendu. Le pilote vérifie d’abord la présence des deux dates. | Non évalué · aucune paire de dates renseignée |

Les contrôles chiffrés de cette édition sont verts. Le détail des mesures figure dans le [rapport ECR](pilot/report.json).

## Attribution des couleurs

Pour une mesure évaluée, le taux est le nombre d’éléments qui satisfont la règle sur le nombre évalué. Les seuils provisoires sont **vert à partir de 99 %**, **orange de 90 % à moins de 99 %** et **rouge en dessous de 90 %**. Pour la longueur des segments EQ, toute exception écarte le vert, même au-dessus du seuil de 99 %. Une catégorie prend la couleur la plus défavorable parmi ses contrôles évalués. Le détail indique aussi les contrôles non évalués et leur raison. Une catégorie sans contrôle évalué apparaît en gris.

## Diagnostics réalisés en complément

- **SHACL ciblé** — cinq contraintes de cardinalité de l’annexe publique d’Ofgem ont été exécutées sur EQ 6.0, sans violation. Le résultat vaut pour ces cinq règles. [Diagnostic SHACL](eq-pilot.md#diagnostic-shacl-sans-compte-bsi)
- **Tour Intermediate** — huit contrôles Tour ont été exécutés sur les Parquet dérivés de l’EQ 8.0. Sept passent et un avertit que 215 postes sur 733 ont un libellé de type hors des trois catégories attendues par Tour. Ce constat porte sur la compatibilité avec Tour. [Contrôles Tour](eq-pilot.md#contrôles-tour-sur-le-cas-existant-de-mai-2026)
- **Tour Primary** — le regroupement produit 477 groupes sur les sorties locales. L’enrichissement géographique et les tests de la sortie Primary complète restent à exécuter. [Contrôles Tour](eq-pilot.md#contrôles-tour-sur-le-cas-existant-de-mai-2026)

Les [contrôles candidats](controls.md) et les [mesures exploratoires du journal](journal.md) donnent les pistes pour les prochaines itérations.
