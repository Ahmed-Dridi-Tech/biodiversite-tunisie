# Biodiversité et aires protégées de Tunisie : mini-projet Web Sémantique

Binôme BDBI3 / BDIA3 (Polytech Intl). RDF, RDFS, SPARQL, inférence « maison » et service web REST (Flask).

## 1. Résumé

Un petit graphe de connaissances sur la biodiversité tunisienne : **30 espèces** (mammifères, oiseaux, reptiles, flore) avec leur statut UICN, **10 aires protégées** (parcs nationaux, sites Ramsar, réserve), **11 gouvernorats**, 6 régions, 7 habitats, 6 menaces. Le graphe brut compte **461 triplets** ; après inférence **600** (+139). Les statuts UICN ont été vérifiés le 21/12/2026 (voir section 12).

## Usage de l'IA générative

Une IA générative a été utilisée comme assistant pour la conception, le code et la documentation. Nous avons relu, testé et compris chaque partie du projet et pouvons l'expliquer.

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
| `app.py` | Application Flask : sert l'interface (`/`) et l'API REST (`/api/...`, 13 endpoints GET) |
| `static/index.html`, `style.css`, `app.js` | Interface web (HTML/CSS/JS simples, sans bibliothèque, sans Internet) |
| `ui_screenshots.py` | Test réel de l'interface avec un navigateur sans fenêtre (optionnel) ; images dans `docs/screens/` |
| `test_api.py` | Tests de tous les endpoints, des fichiers statiques et de toutes les erreurs (72 cas) |
| `make_slides.py` → `slides.pptx` | 5 diapositives en français, avec notes |

## 3. Lancer le projet

```bash
pip install -r requirements.txt
python inference.py     # écrit rdf/inferred.ttl et docs/inference_report.md
python test_api.py      # 72 tests, doit finir par SUCCES
python app.py           # interface : http://127.0.0.1:5000/   API : http://127.0.0.1:5000/api
python make_slides.py   # (re)génère slides.pptx
```
Test visuel de l'interface (optionnel, serveur lancé) : `pip install playwright` puis `python ui_screenshots.py` (utilise Edge ou Chrome installé).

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
| R1 subPropertyOf | `s p o` et `p ⊑ q` donne `s q o` | `SarcelleMarbree wintersIn Ichkeul` donne `… occursIn Ichkeul` | 7 | 7 |
| R2 domain | `s p o` et domaine de `p` = C donne `s a C` | `Fennec hasStatus LC` donne `Fennec a Species` | 63 | 63 |
| R3 range | `s p o` et portée de `p` = C donne `o a C` | `Chambi locatedIn Kasserine` donne `Kasserine a Governorate` | 46 | 26 |
| R4 subClassOf | `x a C` et `C ⊑+ D` donne `x a D` | `Addax a Mammal` donne `Addax a Animal` et `a Species` | 60 | 30 |
| R5 personnalisée | statut CR, EN ou VU donne `ThreatenedSpecies` | `Addax hasStatus CR` donne `Addax a ThreatenedSpecies` | 13 | 13 |

« Seule » = règle appliquée une fois sur le graphe brut ; « chaîne » = apport lors du calcul complet. Détail des requêtes sans / avec inférence : [docs/inference_report.md](docs/inference_report.md).

Extrait (sans → avec) : Q3 animaux 0 → 15 ; Q4 aires 0 → 10 ; Q5 aires à ≥ 3 espèces 4 → 5 ; Q8 multi-jointure 0 → 4 ; Q9 ASK faux → vrai ; Q10 CONSTRUCT 0 → 10 ; Q11 menacées sans aire 9 → 6.

## 6. Interface web

Ouvrir **http://127.0.0.1:5000/** après `python app.py`. Tout fonctionne **hors ligne** (polices système, carte dessinée en SVG, aucune bibliothèque). Une seule page avec quatre onglets, utilisable au clavier (flèches entre onglets, Échap pour fermer la fiche).

- **Interrupteur « Inférence RDFS : activée / désactivée »** (toujours visible en haut) : change `?inference=` de toutes les requêtes de la page. Le compteur affiche les deux modes côte à côte, par exemple « 15 avec inférence · 0 sans inférence ».
- **Espèces** : recherche par nom, filtres groupe, statut UICN, aire et gouvernorat (listes remplies par `/api/meta`). Cartes avec nom, nom scientifique, badge de statut (couleur **et** texte, palette Okabe-Ito adaptée au daltonisme), groupe et aires.
- **Fiche d'une entité** (panneau latéral, clic sur une carte ou une aire) : types et tous les triplets de l'entité, chacun marqué **explicite** ou **inféré · R1…R5** (première règle qui l'a produit), calculé côté serveur en comparant le graphe brut et le graphe inféré.
- **Aires protégées** : carte schématique (marqueurs issus de `geo:lat` / `geo:long`, taille = nombre d'espèces, détail et lien « Voir les espèces » au clic) et tableau des espèces par aire et gouvernorat. Sans inférence la liste est vide : aucune aire n'est typée `ex:ProtectedArea` dans le RDF brut.
- **Explorateur SPARQL** : liste des requêtes préparées (titre et question lus dans les commentaires des `.rq`), texte de la requête, bouton Exécuter, comptages « sans / avec inférence » et tableau de résultats avec choix du mode affiché. La requête qui change le plus (★) est Q3. **Seules les requêtes préparées sont exécutables** : le navigateur n'envoie jamais de SPARQL.
- **Inférence** : les 5 règles (explication, exemple réel, triplets ajoutés) et un graphique en barres « sans / avec » dessiné en CSS (barre hachurée = sans, pleine = avec, valeurs aussi en chiffres).
- Pied de page : « Données d'exemple à vérifier (UICN, sources) » et renvoi vers la section « Usage de l'IA générative » du README.

Limite assumée : le contour de la carte est schématique et approximatif (pas de fond de carte pour rester hors ligne).

## 7. API REST

Tous les endpoints sont en GET, renvoient du JSON (clés triées) et acceptent `?inference=true|false` (défaut : `true`).

| Endpoint | Paramètres | Contenu |
|---|---|---|
| `/` | | l'interface web |
| `/api` | | liste des endpoints |
| `/api/meta` | | options des filtres et compteurs |
| `/api/species` | `group`, `status` (CR/EN/VU/NT/LC/DD), `area`, `governorate` | espèces filtrées (groupe, statut, aires) |
| `/api/entities/<id>` | | fiche : types, propriétés, liens entrants, `triples` marqués `explicit` / `inferred` + règle |
| `/api/areas` | `governorate` | aires : lat, long, type, gouvernorats, nombre d'espèces |
| `/api/species-by-status` | | espèces regroupées par statut UICN |
| `/api/governorates/threatened` | | espèces menacées par gouvernorat |
| `/api/taxonomy` | | classes de la taxonomie + comptages |
| `/api/queries` | | requêtes préparées : id, titre, question, texte |
| `/api/queries/<id>/run` | | exécute UNE requête préparée : colonnes, lignes, comptages sans / avec |
| `/api/rules` | | les 5 règles, exemples, comptages et triplets ajoutés |
| `/api/inference/compare` | `query` (ex. `q03_animaux`) | comptages sans / avec inférence (compare toujours les deux) |

Erreurs JSON `{"error": {"code": …, "message": …}}` : **400** (paramètre invalide ou inconnu), **404** (identifiant ou route inconnus), **405** (méthode autre que GET), **500** (erreur interne).

## 8. Répartition du travail

- **Dev A** : schéma RDFS, données, inférence, diagramme.
- **Dev B** : requêtes SPARQL, API Flask, tests, démo.
- **Les deux** : diapositives et soutenance (chacun doit savoir expliquer toutes les parties).

## 9. Script de démo (3 minutes)

Lancer `python app.py`, ouvrir **http://127.0.0.1:5000/**.

1. **Espèces, inférence activée** : choisir le groupe « Animal » : **15 espèces**, et le compteur indique « 0 sans inférence ».
2. **Basculer l'interrupteur** (en haut à droite) : l'interface passe à **0 résultat**. Expliquer : personne n'est typé `Animal` explicitement (seulement `Mammal`, `Bird`, `Reptile`).
3. **Réactiver**, chercher « addax » et ouvrir sa fiche : chaque triplet est **explicite** ou **inféré**, avec la règle (`rdf:type Animal` vient de **R4**, `Species` de **R2**, `ThreatenedSpecies` de **R5**).
4. **Aires protégées** : carte, clic sur l'Ichkeul (5 espèces), « Voir les espèces de cette aire ». Option : désactiver l'inférence, la liste des aires est vide.
5. **Explorateur SPARQL** : la requête ★ (Q3) est déjà choisie. Exécuter : « Sans inférence : 0 · Avec inférence : 15 ». Basculer « sans inférence » pour voir le tableau vide.
6. (Si le temps le permet) onglet **Inférence** : les 5 règles et le graphique sans / avec.
7. **Cas d'erreur dans le navigateur** : `http://127.0.0.1:5000/api/entities/Atlantide` donne un 404 en JSON.

API (pour le jury technique) : `/api/species?group=Animal` (15) puis `/api/species?group=Animal&inference=false` (0).

## 10. Questions du jury

- **Pourquoi 0 résultat sans inférence ?** Les données ne déclarent que des classes feuilles (`Mammal`, `Bird`…). Pour SPARQL, `?e a ex:Animal` ne cherche que les triplets explicites. La règle R4 déduit `Animal` à partir de `subClassOf`.
- **Où tourne l'inférence ?** Dans `inference.py`, au démarrage : cinq `INSERT … WHERE` SPARQL UPDATE sur une copie du graphe rdflib en mémoire, répétés jusqu'au point fixe. `app.py` garde deux graphes (brut et inféré) et `?inference` choisit lequel interroger. Pas de triple store externe.
- **Sécurité face à l'injection SPARQL ?** Chaque paramètre est validé par expression régulière (ou liste blanche pour `status`), les paramètres inconnus sont refusés, et les valeurs sont liées avec `initBindings`. Le texte des requêtes est fixe : on ne concatène jamais une valeur utilisateur.
- **Limites de RDFS face à OWL ?** RDFS n'a ni disjonction, ni cardinalités, ni équivalences, ni propriétés inverses, symétriques ou transitives, ni classes définies par restriction. `domain` et `range` déduisent des types, ils ne valident rien. Pour « espèce menacée » il nous a fallu une règle personnalisée (R5). Enfin RDFS est en monde ouvert : « aucune aire connue » (Q11) ne veut pas dire « aucune aire ».
- **Pourquoi `Fennec` n'est-il pas un `Animal` ?** Il n'a pas de classe feuille déclarée : l'inférence en fait une `Species` (domaine de `hasStatus`) mais ne peut pas deviner qu'il est un `Mammal`. C'est pourquoi Q3 donne 15 et non 24.

## 11. Hypothèses et limites

Les statuts UICN ont été vérifiés par recherche web le 21/12/2026 (section 12). Aucune statistique n'a été inventée.

- Les statuts UICN sont des évaluations **mondiales** de l'espèce, pas des statuts propres à la Tunisie. Exemple : l'autruche (`LC`) est notée au niveau espèce, la sous-espèce nord-africaine est plus menacée.
- Les liens espèce / aire (`occursIn`, `breedsIn`, `wintersIn`) sont indicatifs. `occursIn` sert aussi pour des espèces réintroduites. Les liens non confirmés ont été retirés (perdrix gambra à Boukornine, mouflon à manchettes au Chambi, flamant rose à Chikly et au Chott el Djérid).
- Les menaces par espèce sont génériques (grandes catégories).
- Données creuses en `rdf:type` par choix pédagogique (gouvernorats, statuts, habitats, menaces, organisme, 3 aires (Sidi Toui, Feija, Chikly) et 9 espèces sans type).
- Seules les superficies confirmées par au moins une source officielle sont conservées (Ichkeul 12 600 ha, Boukornine 1 939 ha). Les autres aires n'ont pas de `areaHa` (démontre `OPTIONAL`).
- Le serveur traite les requêtes une par une (verrou) car l'analyseur SPARQL de rdflib n'est pas thread-safe ; le contour de la carte est dessiné à la main (schématique) ; `/api/inference/compare` ignore `?inference` (il compare toujours les deux graphes).

## 12. Sources et vérifications

Statuts appliqués (évaluations mondiales UICN, vérifiées le 21/12/2026) :

| Espèce | Statut | Source |
|---|---|---|
| Oryx algazelle (*Oryx dammah*) | EN (reclassé de « Éteint à l'état sauvage », déc. 2023) | https://iucn.org/node/40397 ; https://saharaconservation.org/scimitar-horned-oryx ; https://www.zsl.org/news-and-events/news/oryx-downlisted-conservation-success |
| Phoque moine (*Monachus monachus*) | VU (reclassé de EN, juin 2023) | https://www.mmc.gov/priority-topics/species-of-concern/mediterranean-monk-seal/ ; https://doaj.org/article/e4d0f476a0894fc5a230cd45b33b8073 |
| Vautour percnoptère (*Neophron percnopterus*) | EN | https://datazone.birdlife.org/species/factsheet/egyptian-vulture-neophron-percnopterus |
| Posidonie (*Posidonia oceanica*) | LC | https://en.wikipedia.org/wiki/Posidonia_oceanica |
| Chêne zéen (*Quercus canariensis*) | DD (évaluation 2017) | https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:295904-1 ; https://www.iucnredlist.org/species/78809256/78809271 |
| Tortue verte (*Chelonia mydas*) | **LC** (corrigé : était EN ; reclassée en octobre 2025) | https://news.mongabay.com/short-article/2025/10/green-turtle-rebounds-moving-from-endangered-to-least-concern/ ; https://www.oceanicsociety.org/news-and-announcements/green-sea-turtle-status-improvement-2025/ |
| Érismature à tête blanche (*Oxyura leucocephala*) | EN (conservé, fiche BirdLife) | https://en.wikipedia.org/wiki/White-headed_duck (citant BirdLife) ; statut EN demandé par l'équipe |
| Addax | CR | https://www.cms.int/species/addax-nasomaculatus ; https://en.wikipedia.org/wiki/Addax |
| Gazelle dorcas | VU | https://www.cms.int/species/gazella-dorcas |
| Gazelle leptocère | EN | https://complete.bioone.org/journals/mammalian-species/volume-55/issue-1032 |
| Mouflon à manchettes | VU | https://www.cms.int/es/taxonomy/term/5688 |
| Outarde houbara | VU | https://datazone.birdlife.org/species/factsheet/african-houbara-chlamydotis-undulata |
| Fuligule nyroca | NT | https://datazone.birdlife.org/species/factsheet/ferruginous-duck-aythya-nyroca |
| Flamant rose | LC | https://datazone.birdlife.org/species/factsheet/greater-flamingo-phoenicopterus-roseus |
| Tortue caouanne | VU | https://iucn-mtsg.org/updates/2015-loggerhead-redlist-assessments |
| Tortue mauresque | VU (évaluation mondiale de 1996) | https://iucn-tftsg.org/?p=9291 |
| Puffin de Scopoli, talève sultane, autruche, fennec, varan, perdrix gambra, oie cendrée, pin d'Alep, chêne-liège, acacia, genévrier de Phénicie | LC | pages Wikipedia (infobox UICN 3.1) des espèces correspondantes |
| Superficie Ichkeul (12 600 ha) | | https://rsis.ramsar.org/ris/213 |
| Superficie Boukornine (1 939 ha) | | https://en.wikipedia.org/wiki/Boukornine_National_Park |

Note sur l'érismature : l'infobox Wikipedia cite une évaluation BirdLife 2026 qui donnerait **VU**. Nous gardons EN (fiche BirdLife) ; **une mise à jour 2026 peut donner VU : à vérifier sur iucnredlist.org avant la soutenance.**

### A vérifier

- **Gazelle de Cuvier** (`EN` conservé) : sources contradictoires (CMS : EN ; Wikipedia, évaluation UICN 2016 : VU).
- **Sarcelle marbrée** (`VU` conservé) : la fiche BirdLife actuelle pourrait indiquer NT (non confirmé, page inaccessible).
- **Cerf de Barbarie** (`LC`) : c'est une sous-espèce de *Cervus elaphus* ; aucune évaluation propre confirmée.
- **Tortue mauresque** : évaluation mondiale ancienne (1996), statut VU non révisé.
- **Posidonie, autruche, fennec, oie cendrée, chêne-liège** : LC lu sur Wikipédia seulement (pas sur iucnredlist.org).
- **Superficies** : retirées pour Chambi (6 723 ha), Bou Hedma (16 488 ha), Sidi Toui (6 315 ha) et Feija (2 632 ha), car les sources donnent des valeurs différentes ou une seule source. Années de création à confirmer (Chambi 1977 ou 1980 ; Sidi Toui 1991 ou 1993 ; Feija ; Zembra).
- **Liens espèce / aire** conservés mais non confirmés par source écrite : addax, oryx, gazelle dorcas et autruche à Bou Hedma et Sidi Toui (réintroductions) ; gazelle de Cuvier au Chambi ; cerf de Barbarie, chêne-liège et chêne zéen à Feija ; pin d'Alep et genévrier au Chambi et à Boukornine.
- Coordonnées (approximatives), statut Ramsar des Îles Kuriat (non trouvé), gestionnaire DGF, rattachement des gouvernorats aux régions, statut « réserve naturelle » de Chikly.
