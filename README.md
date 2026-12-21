# Biodiversité et aires protégées de Tunisie : mini-projet Web Sémantique

Binôme BDBI3 / BDIA3 (Polytech Intl). RDF, RDFS, SPARQL, inférence « maison » et service web REST (Flask).

## 1. Résumé

Un petit graphe de connaissances sur la biodiversité tunisienne : **30 espèces** (mammifères, oiseaux, reptiles, flore) avec leur statut UICN, **10 aires protégées** (parcs nationaux, sites Ramsar, réserve), **11 gouvernorats**, 6 régions, 7 habitats, 6 menaces. Le graphe brut compte **467 triplets** ; après inférence **609** (+142).

**Déclaration d'usage de l'IA** : le code a été généré avec l'aide de Claude Code (IA générative), puis relu et testé. Il est volontairement simple et commenté. Chaque membre du binôme doit pouvoir expliquer chaque fichier.

## 2. Structure

| Fichier | Rôle |
|---|---|
| `rdf/schema.ttl` | Vocabulaire RDFS (19 classes, 14 propriétés) |
| `rdf/data.ttl` | Données brutes, volontairement creuses en `rdf:type` |
| `rdf/inferred.ttl` | Triplets déduits (généré par `inference.py`) |
| `queries/q01…q11*.rq` | 11 requêtes SPARQL commentées en français |
| `inference.py` | `load_raw()`, `infer()`, `per_rule_alone()`, rapport |
| `docs/inference_report.md` | Comparatif sans / avec inférence (généré) |
| `docs/schema.dot / .png / .svg` | Schéma graphique (Graphviz) |
| `app.py` | API REST Flask (8 endpoints GET) |
| `test_api.py` | Tests de tous les endpoints et de toutes les erreurs (35 cas) |
| `make_slides.py` → `slides.pptx` | 5 diapositives en français, avec notes |

## 3. Lancer le projet

```bash
pip install -r requirements.txt
python inference.py     # écrit rdf/inferred.ttl et docs/inference_report.md
python test_api.py      # 35 tests, doit finir par SUCCES
python app.py           # http://127.0.0.1:5000/api
python make_slides.py   # (re)génère slides.pptx
```
Le schéma se régénère avec Graphviz : `dot -Tpng -Gdpi=100 docs/schema.dot -o docs/schema.png` (idem `-Tsvg`).

## 4. Le schéma expliqué

- **Taxonomie** (`rdfs:subClassOf`) : `Species > Animal > Mammal / Bird / Reptile`, `Species > Plant > Tree`, et `ThreatenedSpecies` (classe remplie par la règle R5).
- **Lieux** : `Place > Governorate / Region / ProtectedArea > NationalPark / NatureReserve / RamsarSite`. La propriété `partOf` relie gouvernorat, région et Tunisie.
- **Sous-propriétés** (`rdfs:subPropertyOf`) : `breedsIn` et `wintersIn` sont des sous-propriétés de `occursIn`.
- **Domain / range** sur les 14 propriétés (`occursIn`, `locatedIn`, `partOf`, `hasStatus`, `livesIn`, `threatenedBy`, `hasHabitat`, `managedBy`, `scientificName`, `areaHa`, `establishedYear`, `iucnCode`…).
- **Réutilisation** : `foaf:Organization` (notre `Organization` en est sous-classe), `geo:lat` / `geo:long` (WGS84), `dcterms`, `rdfs:label` et `rdfs:comment`.

## 5. Règles d'inférence

Implémentées à la main en SPARQL UPDATE dans `inference.py` (aucun raisonneur). Elles tournent en boucle jusqu'au point fixe.

| Règle | Principe | Exemple concret | Triplets (seule) | Dans la chaîne |
|---|---|---|---:|---:|
| R1 subPropertyOf | `s p o` et `p ⊑ q` donne `s q o` | `SarcelleMarbree wintersIn Ichkeul` donne `… occursIn Ichkeul` | 10 | 10 |
| R2 domain | `s p o` et domaine de `p` = C donne `s a C` | `Fennec hasStatus LC` donne `Fennec a Species` | 62 | 62 |
| R3 range | `s p o` et portée de `p` = C donne `o a C` | `Chambi locatedIn Kasserine` donne `Kasserine a Governorate` | 47 | 26 |
| R4 subClassOf | `x a C` et `C ⊑+ D` donne `x a D` | `Addax a Mammal` donne `Addax a Animal` et `a Species` | 60 | 30 |
| R5 personnalisée | statut CR, EN ou VU donne `ThreatenedSpecies` | `Addax hasStatus CR` donne `Addax a ThreatenedSpecies` | 14 | 14 |

« Seule » = règle appliquée une fois sur le graphe brut ; « chaîne » = apport lors du calcul complet. Détail des requêtes sans / avec inférence : [docs/inference_report.md](docs/inference_report.md).

Extrait (sans → avec) : Q3 animaux 0 → 15 ; Q4 aires 0 → 10 ; Q5 aires à ≥ 3 espèces 4 → 5 ; Q8 multi-jointure 0 → 4 ; Q9 ASK faux → vrai ; Q10 CONSTRUCT 0 → 11 ; Q11 menacées sans aire 10 → 6.

## 6. API REST

Tous les endpoints sont en GET, renvoient du JSON (clés triées) et acceptent `?inference=true|false` (défaut : `true`).

| Endpoint | Paramètres | Contenu |
|---|---|---|
| `/api` | | liste des endpoints |
| `/api/species` | `group`, `status` (CR/EN/VU/NT/LC), `area`, `governorate` | espèces filtrées |
| `/api/entities/<id>` | | fiche : types, propriétés, liens entrants |
| `/api/areas` | `governorate` | aires protégées + nombre d'espèces |
| `/api/species-by-status` | | espèces regroupées par statut UICN |
| `/api/governorates/threatened` | | espèces menacées par gouvernorat |
| `/api/taxonomy` | | classes de la taxonomie + comptages |
| `/api/inference/compare` | `query` (ex. `q03_animaux`) | comptages sans / avec inférence (compare toujours les deux) |

Erreurs JSON `{"error": {"code": …, "message": …}}` : **400** (paramètre invalide ou inconnu), **404** (identifiant ou route inconnus), **405** (méthode autre que GET), **500** (erreur interne).

## 7. Répartition du travail

- **Dev A** : schéma RDFS, données, inférence, diagramme.
- **Dev B** : requêtes SPARQL, API Flask, tests, démo.
- **Les deux** : diapositives et soutenance (chacun doit savoir expliquer toutes les parties).

## 8. Script de démo (3 minutes)

Lancer `python app.py`, puis ouvrir dans l'ordre :

1. `http://127.0.0.1:5000/api/species?group=Animal` : **15 animaux** (avec inférence).
2. `http://127.0.0.1:5000/api/species?group=Animal&inference=false` : **0 résultat**, personne n'est typé `Animal` explicitement.
3. `http://127.0.0.1:5000/api/entities/Ichkeul` : fiche de l'aire, avec les espèces qui y hivernent ou s'y reproduisent.
4. `http://127.0.0.1:5000/api/entities/Bizerte` puis `…/Bizerte?inference=false` : le type `Governorate` n'existe qu'après inférence.
5. `http://127.0.0.1:5000/api/governorates/threatened` : menaces par gouvernorat (Médenine 3, Sidi Bouzid 3, Bizerte 2…).
6. `http://127.0.0.1:5000/api/inference/compare` : tableau sans / avec pour les 11 requêtes.
7. **Cas d'erreur** : `http://127.0.0.1:5000/api/entities/Atlantide` donne un 404 JSON ; `…/api/species?status=XX` donne un 400.

## 9. Questions du jury

- **Pourquoi 0 résultat sans inférence ?** Les données ne déclarent que des classes feuilles (`Mammal`, `Bird`…). Pour SPARQL, `?e a ex:Animal` ne cherche que les triplets explicites. La règle R4 déduit `Animal` à partir de `subClassOf`.
- **Où tourne l'inférence ?** Dans `inference.py`, au démarrage : cinq `INSERT … WHERE` SPARQL UPDATE sur une copie du graphe rdflib en mémoire, répétés jusqu'au point fixe. `app.py` garde deux graphes (brut et inféré) et `?inference` choisit lequel interroger. Pas de triple store externe.
- **Sécurité face à l'injection SPARQL ?** Chaque paramètre est validé par expression régulière (ou liste blanche pour `status`), les paramètres inconnus sont refusés, et les valeurs sont liées avec `initBindings`. Le texte des requêtes est fixe : on ne concatène jamais une valeur utilisateur.
- **Limites de RDFS face à OWL ?** RDFS n'a ni disjonction, ni cardinalités, ni équivalences, ni propriétés inverses, symétriques ou transitives, ni classes définies par restriction. `domain` et `range` déduisent des types, ils ne valident rien. Pour « espèce menacée » il nous a fallu une règle personnalisée (R5). Enfin RDFS est en monde ouvert : « aucune aire connue » (Q11) ne veut pas dire « aucune aire ».
- **Pourquoi `Fennec` n'est-il pas un `Animal` ?** Il n'a pas de classe feuille déclarée : l'inférence en fait une `Species` (domaine de `hasStatus`) mais ne peut pas deviner qu'il est un `Mammal`. C'est pourquoi Q3 donne 15 et non 24.

## 10. Hypothèses et points à vérifier par les étudiants

**Les données sont un « échantillon à vérifier » :** elles ont été écrites de mémoire, sans recherche web, et aucune source n'a été consultée. Aucune statistique n'a été inventée ; toute valeur douteuse est signalée ci-dessous.

Hypothèses de modélisation :
- Les statuts UICN sont des évaluations **mondiales** de l'espèce, pas des statuts propres à la Tunisie. Exemple : l'autruche (`LC`) est notée au niveau espèce, la sous-espèce nord-africaine est plus menacée.
- Les liens espèce / aire (`occursIn`, `breedsIn`, `wintersIn`) sont indicatifs. `occursIn` sert aussi pour des espèces réintroduites.
- Les menaces par espèce sont génériques (grandes catégories).
- Données creuses en `rdf:type` par choix pédagogique (gouvernorats, statuts, habitats, menaces, organisme, 3 aires (Sidi Toui, Feija, Chikly) et 9 espèces sans type).

À vérifier (source : UICN Red List, Ramsar Sites Information Service, DGF) :
- Statuts UICN : oryx algazelle (`EN` depuis la réévaluation de 2023), érismature à tête blanche (`EN`), phoque moine (`VU`), vautour percnoptère (`EN`), posidonie (`LC`), chêne zéen (`LC`).
- Présence de chaque espèce dans chaque aire, surtout : gazelle de Cuvier au Chambi, perdrix gambra à Boukornine, flamant rose à Chikly et au Chott el Djérid, addax / oryx / gazelle dorcas / autruche à Bou Hedma et Sidi Toui.
- Aires : années de création, superficies (`areaHa`), coordonnées (approximatives), statut de « réserve naturelle » de Chikly, statut Ramsar des Îles Kuriat et du Chott el Djérid, gouvernorat de Bou Hedma (Sidi Bouzid), gestionnaire DGF pour tous les parcs.
- Rattachement des gouvernorats aux six régions de développement.
- Zembra, les Îles Kuriat, le Chott el Djérid et Chikly n'ont pas de superficie ou de gestionnaire saisis (volontaire : démontre `OPTIONAL`).

Autres décisions : Graphviz a été utilisé en version portable pour le rendu du schéma ; `/api/inference/compare` ignore `?inference` (il compare toujours les deux graphes) ; `slides.pptx` est rendu en images avec PowerPoint pour vérifier l'absence de débordement.
