# Grille à valider pour l’ECR NGED d’août 2026

Cette grille évalue la livraison NGED pour un premier état des lieux des enregistrements du registre. Les métriques sont des propositions. Aucune couleur n’a été attribuée. La [fiche de provenance dans le journal](journal.md#livraison-retenue-pour-le-pilote) identifie le fichier.

| Catégorie proposée | Dimension | Mesure sur le CSV livré | Point à valider |
| --- | --- | --- | --- |
| Localisation | Complétude et validité | Part des lignes avec une paire `lat` et `lon` numérique, finie, dans des plages géographiques valides et différente de `(0, 0)`. Dénominateur : toutes les lignes. | Confirmer ce que les coordonnées localisent. Le test mesure la disponibilité d’une paire plausible. La précision spatiale demanderait une validation distincte. |
| Statut de raccordement | Validité | Part des lignes avec un statut reconnu dans `connection_status`, après retrait des espaces de bord et normalisation de la casse. Tour reconnaît `connected` et `accepted to connect`. Dénominateur : toutes les lignes. | Vérifier que les valeurs reconnues correspondent au périmètre annoncé par NGED. |
| Capacité enregistrée | Complétude et validité | Part des lignes dont la capacité enregistrée applicable au statut est numérique, finie et non négative. Utiliser `already_connected_registered_capacity(mw)` pour `connected` et `accepted_to_connect_registered_capacity(mw)` pour `accepted to connect`. Dénominateur : lignes au statut reconnu. Indiquer combien sont hors de ce dénominateur. | Confirmer le traitement de zéro et des absences déclarées. La mesure porte sur la capacité enregistrée, en MW. |
| Identification | Complétude | Recenser d’abord la documentation du champ `reference`. Si elle confirme un identifiant de l’entité visée, mesurer sa présence et envisager l’unicité à la granularité documentée. | Garder cette ligne « Non évalué » tant que le rôle du champ et la granularité ne sont pas confirmés. Tour teste son propre identifiant projet sur le Parquet. |

Pour chacune des mesures publiées, indiquer le numérateur, le dénominateur et l’édition. Un seuil commun peut simplifier la lecture du pilote. **Proposition à discuter** : vert à partir de 99 %, orange de 90 % à moins de 99 %, rouge en dessous de 90 %. Ces seuils expriment une tolérance proposée pour un état des lieux et devront être ajustés si un usage exige une couverture différente. Une population vide ou une règle dont les préconditions ne sont pas établies donne « Non évalué », avec la raison.

## Contrôles dans Tour

Tour filtre les enregistrements dont la capacité enregistrée est inférieure à 1 MW dans `Intermediate`. Comparer les effectifs avant et après ce filtre serait un contrôle de transformation. Tour vérifie aussi la normalisation des libellés de postes. Ce contrôle peut aider à expliquer une perte d’information entre deux sorties ETL. Les mesures proposées ici utilisent la livraison complète, avec les conditions d’application de chaque métrique.

La [méthodologie MQA](https://data.europa.eu/mqa/methodology?locale=en) fournit un exemple de publication des critères et des résultats. Busbar définit le sens métier des contrôles et DQV décrit les mesures. [Ontologie Busbar](../../busbar-ontology.ttl) · [DQV](https://www.w3.org/TR/vocab-dqv/)

## Contrôles complémentaires à valider

Une ligne de la heatmap peut regrouper plusieurs contrôles. Les règles ci-dessous sont proposées pour la revue du pilote. Leur applicabilité et leur effet sur la couleur restent à définir.

| Famille | Contrôle candidat sur l’ECR NGED | Point à valider |
| --- | --- | --- |
| Publication et accès | Vérifier que le lien annoncé renvoie un fichier accessible et que le format indiqué correspond à un CSV lisible. Vérifier que la licence ou les conditions d’accès sont identifiables. | Indiquer les conditions du contrôle d’accès, notamment une éventuelle authentification. Ces indicateurs portent sur la publication. |
| Fraîcheur | Mesurer l’âge de la livraison par rapport à la cadence mensuelle annoncée par NGED. | Retenir une date de publication vérifiable, avec une tolérance pour la cadence. |
| Localisation réseau | Mesurer séparément la part des lignes avec un poste renseigné à chaque niveau publié (`grid_supply_point`, `bulk_supply_point`, `primary`). | Vérifier les niveaux applicables avant de fixer les dénominateurs. La présence d’un libellé ne garantit pas son rattachement au bon poste. |
| Cohérence géographique | Vérifier si les coordonnées sont compatibles avec la zone déclarée dans `licence_area`, selon un référentiel de limites versionné. | Confirmer la sémantique des coordonnées et de la zone, ainsi que le traitement des points proches des limites. |
| Cohérence du raccordement | Mesurer, par statut, la présence et la lisibilité de la date correspondante (`date_connected` ou `date_accepted`). Tester ensuite des incohérences de chronologie sur les seules lignes où les dates décrivent la même séquence. | Définir les dates attendues pour chaque statut et les exceptions documentées. |

Les contrôles d’accès et de format s’inspirent du MQA. Les contrôles de couverture des postes s’inspirent des tests ECR de Tour, notamment de la couverture par niveau testée pour SPEN. Les contrôles géographiques et chronologiques sont des propositions métier pour NGED. [Méthodologie MQA](https://data.europa.eu/mqa/methodology?locale=en)

## Règles exécutées pour la version 1

| Catégorie validée | Règle exécutée |
| --- | --- |
| Conformité de la livraison | Contrôler les en-têtes nécessaires au pilote et la largeur des enregistrements. Le contrôle d’accès et la comparaison avec un dictionnaire publié restent des candidats. |
| Complétude | Compter les capacités enregistrées renseignées parmi les lignes au statut reconnu, avec un champ applicable par statut. |
| Validité technique | Compter les capacités renseignées qui se lisent comme des nombres finis. |
| Validité métier | Contrôler les statuts reconnus, puis le signe des capacités enregistrées interprétables. |
| Cohérence | Identifier les lignes comportant les deux dates requises pour un contrôle d’ordre chronologique. Vérifier qu’elles concernent le même raccordement avant d’évaluer l’ordre. |

La heatmap utilise provisoirement les seuils de 99 % et 90 %, avec la couleur la plus défavorable des contrôles évalués dans chaque catégorie. La source, les règles et les dénominateurs figurent dans le [rapport](pilot/report.json).
