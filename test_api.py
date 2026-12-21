"""Tests du web service : chaque endpoint et chaque cas d'erreur. Lancer : python test_api.py"""
import sys
from app import app

client = app.test_client()
failures = []

def check(label, url, status=200, test=None, method="get"):
    """Appelle l'URL, vérifie le code HTTP, le JSON, puis un test optionnel sur le contenu."""
    r = getattr(client, method)(url)
    ok = r.status_code == status and r.is_json
    data = r.get_json() if r.is_json else None
    if ok and test:
        ok = bool(test(data))
    print(("OK   " if ok else "FAIL ") + f"{label:<55} {r.status_code} {url}")
    if not ok:
        failures.append(label)

# ---- cas nominaux ----
check("index", "/api", test=lambda d: len(d["endpoints"]) >= 7)
check("espèces (toutes, avec inférence)", "/api/species", test=lambda d: d["count"] == 30)
check("espèces filtre group=Animal (inférence)", "/api/species?group=Animal", test=lambda d: d["count"] == 15)
check("espèces filtre group=Animal (brut) = 0", "/api/species?group=Animal&inference=false", test=lambda d: d["count"] == 0)
check("espèces filtre status=CR", "/api/species?status=CR", test=lambda d: [e["id"] for e in d["results"]] == ["Addax"])
check("espèces filtre area=Ichkeul (inférence)", "/api/species?area=Ichkeul", test=lambda d: d["count"] == 5)
check("espèces filtre area=Ichkeul (brut) = 0", "/api/species?area=Ichkeul&inference=false", test=lambda d: d["count"] == 0)
check("espèces filtre governorate=Bizerte", "/api/species?governorate=Bizerte", test=lambda d: d["count"] == 5)
check("espèces filtres combinés", "/api/species?group=Bird&status=EN&area=Ichkeul", test=lambda d: d["count"] == 1)
check("fiche entité Ichkeul", "/api/entities/Ichkeul", test=lambda d: "ProtectedArea" in d["types"] and "SarcelleMarbree" in d["incoming"]["wintersIn"])
check("fiche entité Bizerte : type déduit", "/api/entities/Bizerte", test=lambda d: "Governorate" in d["types"])
check("fiche entité Bizerte brut : sans type", "/api/entities/Bizerte?inference=false", test=lambda d: d["types"] == [])
check("aires + comptages", "/api/areas", test=lambda d: d["count"] == 10 and d["results"][0]["species_count"] == 5)
check("aires filtre governorate", "/api/areas?governorate=Tozeur", test=lambda d: d["count"] == 1)
check("aires (brut) = 0", "/api/areas?inference=false", test=lambda d: d["count"] == 0)
check("espèces par statut", "/api/species-by-status", test=lambda d: d["results"][0]["code"] == "CR" and sum(x["count"] for x in d["results"]) == 30)
check("menacées par gouvernorat", "/api/governorates/threatened", test=lambda d: d["count"] > 0)
check("menacées par gouvernorat (brut) = 0", "/api/governorates/threatened?inference=false", test=lambda d: d["count"] == 0)
check("taxonomie", "/api/taxonomy", test=lambda d: d["count"] == 8)
check("comparaison toutes requêtes", "/api/inference/compare", test=lambda d: d["count"] == 11)
check("comparaison q03", "/api/inference/compare?query=q03_animaux", test=lambda d: d["results"][0]["without_inference"] == 0 and d["results"][0]["with_inference"] == 15)

# ---- interface web et fichiers statiques ----
def check_static(label, url, status, mime=None, forbid=None):
    """Page ou fichier statique : code HTTP, type MIME, et (pour les tentatives d'évasion) aucun fuite de code."""
    r = client.get(url)
    ok = r.status_code == status and (mime is None or r.mimetype == mime) and (forbid is None or forbid.encode() not in r.data)
    print(("OK   " if ok else "FAIL ") + f"{label:<55} {r.status_code} {url}")
    if not ok:
        failures.append(label)

check_static("page d'accueil / (HTML)", "/", 200, "text/html")
check_static("static/app.js", "/static/app.js", 200)
check_static("static/style.css", "/static/style.css", 200, "text/css")
check_static("404 fichier statique absent", "/static/absent.js", 404)
for i, evil in enumerate(["/static/../app.py", "/static/%2e%2e/app.py", "/static/..%2fapp.py", "/static/%2e%2e%2fapp.py",
                          "/static/....//app.py", "/static/..%5capp.py", "/static/%252e%252e/app.py"]):
    check_static(f"évasion de chemin n°{i + 1} refusée", evil, 404, forbid="ApiError")
check("405 POST sur /", "/", 405, method="post")

# ---- nouveaux endpoints ----
check("meta : options et compteurs", "/api/meta", test=lambda d: d["counts"]["species"] == 30 and d["counts"]["areas"] == 10
      and d["counts"]["governorates"] == 11 and d["counts"]["triples_added"] == 139
      and "Mammal" in [g["id"] for g in d["groups"]] and [x["code"] for x in d["statuses"]] == ["CR", "EN", "VU", "NT", "LC", "DD"])
check("meta : listes pleines même sans inférence", "/api/meta?inference=false", test=lambda d: len(d["areas"]) == 10)
check("espèces : groupe, statut et aires de chaque carte", "/api/species?status=CR",
      test=lambda d: d["results"][0]["group"]["id"] == "Mammal" and d["results"][0]["status_label"] == "En danger critique"
      and [a["id"] for a in d["results"][0]["areas"]] == ["BouHedma", "SidiToui"])
check("espèces : fennec = Species par inférence", "/api/species?inference=true", test=lambda d: [r for r in d["results"] if r["id"] == "Fennec"][0]["group"]["id"] == "Species")
check("espèces : fennec non typé en brut", "/api/species?inference=false", test=lambda d: [r for r in d["results"] if r["id"] == "Fennec"][0]["group"] is None)
check("aires : lat, long, type, gouvernorats", "/api/areas", test=lambda d: [a for a in d["results"] if a["id"] == "Ichkeul"][0]["lat"] == 37.15
      and [a for a in d["results"] if a["id"] == "Ichkeul"][0]["type"] == "Parc national · Site Ramsar (zone humide)"
      and [a for a in d["results"] if a["id"] == "SidiToui"][0]["lat"] is None
      and len([a for a in d["results"] if a["id"] == "ChottElDjerid"][0]["governorates"]) == 2)
check("fiche : triplet inféré avec règle R4", "/api/entities/Addax", test=lambda d: {"predicate": "rdf:type", "other": "ex:Animal", "kind": "inferred", "rule": "R4"}.items()
      <= [t for t in d["triples"] if t["other"] == "ex:Animal"][0].items())
check("fiche : triplet inféré par R1 (espèce -> aire)", "/api/entities/SarcelleMarbree", test=lambda d: any(
      t["predicate"] == "ex:occursIn" and t["kind"] == "inferred" and t["rule"] == "R1" for t in d["triples"]))
check("fiche : triplet explicite", "/api/entities/Addax", test=lambda d: any(t["predicate"] == "ex:hasStatus" and t["kind"] == "explicit" and t["rule"] is None for t in d["triples"]))
check("fiche en brut : tout explicite + inférés masqués", "/api/entities/Bizerte?inference=false",
      test=lambda d: all(t["kind"] == "explicit" for t in d["triples"]) and d["hidden_inferred"] > 0)
check("liste des requêtes préparées", "/api/queries", test=lambda d: d["count"] == 11 and d["results"][0]["title"] == "Q1 · SELECT simple"
      and d["results"][0]["question"] and not any(l.startswith("#") for l in d["results"][0]["text"].splitlines()) and d["results"][0]["id"] == "q01_especes_statut")
check("exécution q03 avec inférence", "/api/queries/q03_animaux/run", test=lambda d: d["count"] == 15 and d["counts"] == {"with_inference": 15, "without_inference": 0})
check("exécution q03 sans inférence", "/api/queries/q03_animaux/run?inference=false", test=lambda d: d["count"] == 0 and d["rows"] == [])
check("exécution q09 (ASK)", "/api/queries/q09_ask_menacee_ramsar/run", test=lambda d: d["type"] == "ASK" and d["rows"] == [["oui"]])
check("exécution q10 (CONSTRUCT)", "/api/queries/q10_construct_gouvernorats/run", test=lambda d: d["columns"] == ["sujet", "propriété", "objet"] and d["count"] == 10)
check("règles : 5 règles avec exemples et comptages", "/api/rules", test=lambda d: [r["id"] for r in d["results"]] == ["R1", "R2", "R3", "R4", "R5"]
      and [r["added_alone"] for r in d["results"]] == [7, 63, 46, 60, 13]
      and all(len(r["triples"]) == r["added_in_chain"] and r["example"]["premise"] for r in d["results"]))
check("comparaison : titres présents", "/api/inference/compare", test=lambda d: all(r["title"] for r in d["results"]))

# ---- erreurs 400 ----
check("400 inference invalide", "/api/species?inference=peut-etre", 400)
check("400 status inconnu", "/api/species?status=XX", 400)
check("400 group avec caractères interdits", "/api/species?group=Bird%27%20OR%201%3D1", 400)
check("400 paramètre inconnu", "/api/species?foo=1", 400)
check("400 identifiant entité invalide", "/api/entities/a-b", 400)
check("400 query compare invalide", "/api/inference/compare?query=DROP", 400)
check("400 exécution : inference invalide", "/api/queries/q03_animaux/run?inference=oui", 400)
check("400 exécution : identifiant de requête invalide", "/api/queries/DROP/run", 400)
check("400 exécution : SPARQL libre refusé (paramètre inconnu)", "/api/queries/q03_animaux/run?query=SELECT%20*%20WHERE%20%7B%3Fs%20%3Fp%20%3Fo%7D", 400)
check("400 meta : paramètre inconnu", "/api/meta?x=1", 400)
check("400 règles : inference invalide", "/api/rules?inference=2", 400)
# ---- erreurs 404 ----
check("404 entité inconnue", "/api/entities/Atlantide", 404)
check("404 aire inconnue", "/api/species?area=Atlantide", 404)
check("404 gouvernorat inconnu", "/api/areas?governorate=Atlantide", 404)
check("404 requête compare inconnue", "/api/inference/compare?query=q99_inconnue", 404)
check("404 route inexistante", "/api/nimporte", 404)
check("404 exécution : requête inconnue", "/api/queries/q99_inconnue/run", 404)
check("404 exécution : évasion de chemin", "/api/queries/..%2f..%2fapp/run", 404)
# ---- erreur 405 ----
check("405 POST interdit", "/api/species", 405, method="post")
check("405 POST sur /api/queries/<id>/run", "/api/queries/q03_animaux/run", 405, method="post")
check("405 DELETE interdit", "/api/entities/Ichkeul", 405, method="delete")

# ---- erreur 500 : on casse volontairement un objet interne pour vérifier la réponse JSON ----
import app as app_module
saved = app_module.QUERIES
app_module.QUERIES = None            # /api/inference/compare va lever une exception
app.config["PROPAGATE_EXCEPTIONS"] = False
app.logger.disabled = True
check("500 erreur interne en JSON", "/api/inference/compare", 500)
app_module.QUERIES = saved

print(f"\n{'ECHEC' if failures else 'SUCCES'} : {len(failures)} test(s) en échec")
sys.exit(1 if failures else 0)
