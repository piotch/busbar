# Plan du pilote ECR NGED

## Références méthodologiques

Le [Metadata Quality Assessment de data.europa.eu](https://data.europa.eu/mqa/methodology?locale=en) fournit un précédent pour publier des critères explicites et des mesures par ressource. Ses indicateurs évaluent principalement les métadonnées. Les contrôles du pilote portent sur le contenu de l’ECR.

L’[ontologie Busbar](../../busbar-ontology.ttl) aide à définir les objets et relations métier auxquels les contrôles se rapportent. [DQV](https://www.w3.org/TR/vocab-dqv/) décrit les dimensions, métriques et mesures. DCAT identifie l’édition et sa distribution. PROV-O relie la mesure à l’artefact évalué et à l’activité qui l’a produite.

## Étapes

1. **Identifier une livraison via Tour.** Retrouver le fichier source, confirmer son édition et son périmètre, puis enregistrer sa référence et son empreinte SHA-256. Le journal indique où chercher et ce que l’on sait de la copie historique disponible.
2. **Préparer les contrôles candidats.** Lire le schéma de la livraison et les contrôles ECR de Tour. Pour chaque contrôle proposé, préciser le champ ou concept, la population évaluée, le calcul et ce qu’un échec permet de conclure. Relever séparément les contrôles de transformation aux étapes `Intermediate`, `Primary` et `Master Data` où l’ECR est effectivement traité.
3. **Valider ensemble la grille avant de calculer les scores.** Confirmer les catégories publiques, les métriques, leurs dénominateurs, les seuils vert, orange et rouge et les conditions du statut « Non évalué ».
4. **Mesurer et vérifier.** Appliquer la grille validée à la livraison NGED. Vérifier les effectifs, les cas limites et la traçabilité. Examiner les écarts avec les sorties de Tour quand les artefacts sont disponibles.
5. **Produire une heatmap locale et un exemple RDF.** À partir du même rapport, afficher la mesure, la raison de la couleur et l’édition évaluée, puis exposer ces données dans Busbar. Les autres DNO restent « Non évalué » dans le pilote.
6. **Relire et itérer.** Vérifier les conclusions qu’un lecteur externe peut tirer. Utiliser une deuxième édition NGED pour éprouver la mise à jour, puis un deuxième DNO pour vérifier si les mesures restent comparables.

## Contrôles candidats à discuter

| Catégorie publique | Contrôle candidat sur la livraison | Point à confirmer |
| --- | --- | --- |
| Identification | Mesurer la présence d’un identifiant et, si le registre prévoit une ligne par identifiant, son unicité. | Le champ source, l’entité qu’il identifie et la granularité des lignes. |
| Localisation | Mesurer la part des enregistrements dotés de coordonnées exploitables. | Le référentiel de coordonnées et l’objet localisé, par exemple le projet ou son poste de raccordement. |
| Statut de raccordement | Mesurer la part des enregistrements dont le statut est renseigné et interprétable. | Les valeurs reconnues et leur sens dans cette édition. |
| Capacité déclarée | Mesurer la part des enregistrements où le champ de capacité en MW pertinent pour le statut est interprétable. | Le type de capacité, le traitement des valeurs manquantes et la convention de signe de chaque champ. |

Les contrôles de Tour inspirent la grille. La normalisation d’un libellé de poste, par exemple, est vérifiable dans Tour en comparant l’entrée et la sortie. Sur le CSV source, on peut mesurer si ce libellé est renseigné. Une difficulté de traitement qui empêche une mesure fiable donne lieu au statut « Non évalué », avec sa raison.

## Critère de réussite

Pour chaque case NGED colorée, un lecteur peut retrouver l’édition et la règle appliquée, comprendre ce que la couleur indique pour son état des lieux et reproduire le calcul.
