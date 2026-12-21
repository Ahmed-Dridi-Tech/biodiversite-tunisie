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

# ---- erreurs 400 ----
check("400 inference invalide", "/api/species?inference=peut-etre", 400)
check("400 status inconnu", "/api/species?status=XX", 400)
check("400 group avec caractères interdits", "/api/species?group=Bird%27%20OR%201%3D1", 400)
check("400 paramètre inconnu", "/api/species?foo=1", 400)
check("400 identifiant entité invalide", "/api/entities/a-b", 400)
check("400 query compare invalide", "/api/inference/compare?query=DROP", 400)
# ---- erreurs 404 ----
check("404 entité inconnue", "/api/entities/Atlantide", 404)
check("404 aire inconnue", "/api/species?area=Atlantide", 404)
check("404 gouvernorat inconnu", "/api/areas?governorate=Atlantide", 404)
check("404 requête compare inconnue", "/api/inference/compare?query=q99_inconnue", 404)
check("404 route inexistante", "/api/nimporte", 404)
# ---- erreur 405 ----
check("405 POST interdit", "/api/species", 405, method="post")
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
