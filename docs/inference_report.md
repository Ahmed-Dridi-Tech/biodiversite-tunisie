# Rapport d'inférence RDFS

Triplets : **461 bruts** -> **600 après inférence** (**+139** déduits).

## 1. Effet de chaque règle

« Seule » = règle appliquée une fois sur le graphe brut. « Dans la chaîne » = apport lors du calcul complet (point fixe), les règles se nourrissant les unes des autres.

| Règle | Triplets (seule) | Triplets (dans la chaîne) |
|---|---:|---:|
| R1 subPropertyOf | 7 | 7 |
| R2 domain | 63 | 63 |
| R3 range | 46 | 26 |
| R4 subClassOf | 60 | 30 |
| R5 espèce menacée | 13 | 13 |

## 2. Requêtes sans / avec inférence

Nombre de résultats (ASK : 0 = false, 1 = true ; CONSTRUCT : nombre de triplets construits).

| Requête | Sans inférence | Avec inférence | Résultats identiques ? |
|---|---:|---:|:---:|
| q01_especes_statut | 30 | 30 | oui |
| q02_especes_menacees_filter | 13 | 13 | oui |
| q03_animaux | 0 | 15 | **non** |
| q04_aires_optional | 0 | 10 | **non** |
| q05_group_having | 4 | 5 | **non** |
| q06_property_path_partof | 11 | 11 | oui |
| q07_taxonomie_subclassof | 8 | 8 | **non** |
| q08_multijointure | 0 | 4 | **non** |
| q09_ask_menacee_ramsar | 0 | 1 | **non** |
| q10_construct_gouvernorats | 0 | 10 | **non** |
| q11_minus_sans_aire | 9 | 6 | **non** |
