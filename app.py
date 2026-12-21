"""Service web REST (Flask) : interroge le graphe RDF avec SPARQL et renvoie du JSON.

Lancer : python app.py  -> http://127.0.0.1:5000/api
Tous les endpoints acceptent ?inference=true|false (défaut : true).
Sécurité : les paramètres sont validés (regex) puis passés via initBindings ;
on ne concatène JAMAIS une valeur utilisateur dans le texte d'une requête SPARQL.
"""
import re
from flask import Flask, jsonify, request
from rdflib import URIRef, Literal
from inference import load_raw, infer, load_queries, run_query

EXNS = "http://example.org/biodiv#"
PREFIXES = f"""PREFIX ex: <{EXNS}>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,59}$")   # identifiant local (ex: Ichkeul)
STATUS_ORDER = ["CR", "EN", "VU", "NT", "LC"]

# Deux graphes chargés une seule fois au démarrage : brut et inféré.
RAW = load_raw()
INFERRED, RULES_ADDED = infer(RAW)
QUERIES = load_queries()

app = Flask(__name__)
app.json.sort_keys = True          # clés JSON toujours dans le même ordre
app.json.ensure_ascii = False      # accents lisibles


class ApiError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


# ---------- erreurs JSON ----------
def error_response(code, message):
    return jsonify({"error": {"code": code, "message": message}}), code

@app.errorhandler(ApiError)
def on_api_error(e): return error_response(e.code, e.message)
@app.errorhandler(404)
def on_404(e): return error_response(404, "Ressource introuvable.")
@app.errorhandler(405)
def on_405(e): return error_response(405, "Méthode non autorisée : seuls les GET sont acceptés.")
@app.errorhandler(Exception)
def on_500(e):
    app.logger.exception(e)
    return error_response(500, "Erreur interne du serveur.")


# ---------- outils ----------
def check_params(allowed):
    """Rejette les paramètres inconnus (400) et renvoie le graphe choisi par ?inference."""
    unknown = sorted(set(request.args) - set(allowed) - {"inference"})
    if unknown:
        raise ApiError(400, f"Paramètre(s) inconnu(s) : {', '.join(unknown)}.")
    value = request.args.get("inference", "true").lower()
    if value not in ("true", "false"):
        raise ApiError(400, "Le paramètre inference doit valoir true ou false.")
    return INFERRED if value == "true" else RAW, value == "true"

def get_id(name):
    """Valide un identifiant (regex) et renvoie l'URI correspondante, ou None si absent."""
    value = request.args.get(name)
    if value is None:
        return None
    if not ID_RE.match(value):
        raise ApiError(400, f"Paramètre {name} invalide : lettres, chiffres et _ uniquement (2 à 60 caractères).")
    return URIRef(EXNS + value)

def must_exist(uri, name):
    """404 si l'URI n'apparaît nulle part dans les données (on teste toujours dans le graphe complet)."""
    if (uri, None, None) not in INFERRED and (None, None, uri) not in INFERRED:
        raise ApiError(404, f"{name} : identifiant inconnu ({str(uri).replace(EXNS, '')}).")

def select(g, query, bindings=None):
    """Exécute un SELECT paramétré ; renvoie une liste de dictionnaires {variable: valeur texte}."""
    res = g.query(PREFIXES + query, initBindings=bindings or {})
    return [{str(v): (str(r[v]) if r[v] is not None else None) for v in res.vars} for r in res]

def local(uri):
    return uri.replace(EXNS, "")

def reply(inference, **payload):
    payload["inference"] = inference
    return jsonify(payload)


# ---------- endpoints ----------
@app.get("/api")
def index():
    return jsonify({"endpoints": [
        "/api/species?group=&status=&area=&governorate=",
        "/api/entities/<id>", "/api/areas?governorate=", "/api/species-by-status",
        "/api/governorates/threatened", "/api/taxonomy", "/api/inference/compare?query="],
        "note": "Ajouter ?inference=false pour interroger le graphe brut."})


@app.get("/api/species")
def species():
    g, inf = check_params(["group", "status", "area", "governorate"])
    bind, where = {}, ""
    if (grp := get_id("group")) is not None:
        must_exist(grp, "Groupe"); bind["group"] = grp; where += "?s a ?group .\n"
    if (area := get_id("area")) is not None:
        must_exist(area, "Aire"); bind["area"] = area; where += "?s ex:occursIn ?area .\n"
    if (gov := get_id("governorate")) is not None:
        must_exist(gov, "Gouvernorat"); bind["gov"] = gov; where += "?s ex:occursIn ?a2 . ?a2 ex:locatedIn ?gov .\n"
    if (status := request.args.get("status")) is not None:
        if status not in STATUS_ORDER:
            raise ApiError(400, f"Paramètre status invalide : valeurs possibles {', '.join(STATUS_ORDER)}.")
        bind["code"] = Literal(status); where += "?s ex:hasStatus ?st . ?st ex:iucnCode ?code .\n"
    rows = select(g, f"""SELECT DISTINCT ?s ?label ?nom ?statut WHERE {{
        ?s ex:hasStatus ?st0 ; rdfs:label ?label ; ex:scientificName ?nom . ?st0 ex:iucnCode ?statut .
        {where} }} ORDER BY ?label""", bind)
    result = [{"id": local(r["s"]), "label": r["label"], "scientific_name": r["nom"], "status": r["statut"]} for r in rows]
    return reply(inf, count=len(result), filters=dict(sorted(request.args.items())), results=result)


@app.get("/api/entities/<id>")
def entity(id):
    g, inf = check_params([])
    if not ID_RE.match(id):
        raise ApiError(400, "Identifiant invalide : lettres, chiffres et _ uniquement (2 à 60 caractères).")
    uri = URIRef(EXNS + id)
    must_exist(uri, "Entité")
    props, types = {}, []
    for r in g.query("SELECT ?p ?o WHERE { ?s ?p ?o }", initBindings={"s": uri}):
        value = local(str(r.o))
        if str(r.p).endswith("#type"):
            types.append(value)
        else:
            props.setdefault(g.namespace_manager.qname(r.p), []).append(value)
    label = (props.get("rdfs:label") or [None])[0]
    incoming = {}
    for r in g.query("SELECT ?p ?x WHERE { ?x ?p ?s }", initBindings={"s": uri}):
        incoming.setdefault(local(str(r.p)), []).append(local(str(r.x)))
    return reply(inf, id=id, label=label, types=sorted(set(types)),
                 properties={k: sorted(v) for k, v in props.items()},
                 incoming={k: sorted(v) for k, v in incoming.items()})


@app.get("/api/areas")
def areas():
    g, inf = check_params(["governorate"])
    bind, where = {}, ""
    if (gov := get_id("governorate")) is not None:
        must_exist(gov, "Gouvernorat"); bind["gov"] = gov; where = "?a ex:locatedIn ?gov ."
    rows = select(g, f"""SELECT ?a ?label (COUNT(DISTINCT ?e) AS ?n) WHERE {{
        ?a a ex:ProtectedArea ; rdfs:label ?label . {where}
        OPTIONAL {{ ?e ex:occursIn ?a }} }}
        GROUP BY ?a ?label ORDER BY DESC(?n) ?label""", bind)
    result = [{"id": local(r["a"]), "label": r["label"], "species_count": int(r["n"])} for r in rows]
    return reply(inf, count=len(result), results=result)


@app.get("/api/species-by-status")
def species_by_status():
    g, inf = check_params([])
    rows = select(g, """SELECT ?code ?statut ?s ?label WHERE {
        ?s ex:hasStatus ?st ; rdfs:label ?label . ?st ex:iucnCode ?code ; rdfs:label ?statut }
        ORDER BY ?label""")
    groups = {}
    for r in rows:
        grp = groups.setdefault(r["code"], {"code": r["code"], "label": r["statut"], "species": []})
        grp["species"].append(local(r["s"]))
    result = [dict(groups[c], count=len(groups[c]["species"])) for c in STATUS_ORDER if c in groups]
    return reply(inf, count=len(result), results=result)


@app.get("/api/governorates/threatened")
def governorates_threatened():
    g, inf = check_params([])
    rows = select(g, """SELECT DISTINCT ?g ?gl ?s WHERE {
        ?s a ex:ThreatenedSpecies ; ex:occursIn ?a . ?a ex:locatedIn ?g . ?g rdfs:label ?gl }
        ORDER BY ?gl ?s""")
    groups = {}
    for r in rows:
        grp = groups.setdefault(r["g"], {"id": local(r["g"]), "label": r["gl"], "threatened_species": []})
        grp["threatened_species"].append(local(r["s"]))
    result = sorted((dict(v, count=len(v["threatened_species"])) for v in groups.values()),
                    key=lambda d: (-d["count"], d["label"]))
    return reply(inf, count=len(result), results=result)


@app.get("/api/taxonomy")
def taxonomy():
    g, inf = check_params([])
    rows = select(g, """SELECT ?classe (COUNT(DISTINCT ?e) AS ?n) WHERE {
        ?c rdfs:subClassOf* ex:Species ; rdfs:label ?classe . OPTIONAL { ?e a ?c } }
        GROUP BY ?classe ORDER BY DESC(?n) ?classe""")
    result = [{"class": r["classe"], "species_count": int(r["n"])} for r in rows]
    return reply(inf, count=len(result), results=result)


@app.get("/api/inference/compare")
def compare():
    check_params(["query"])                       # ?inference est accepté mais ici on compare toujours les deux
    name = request.args.get("query")
    if name is not None:
        if not re.match(r"^q[0-9]{2}_[a-z_]{1,50}$", name):
            raise ApiError(400, "Paramètre query invalide (ex: q03_animaux).")
        if name not in QUERIES:
            raise ApiError(404, f"Requête inconnue : {name}.")
    result = []
    for qname, text in QUERIES.items():
        if name in (None, qname):
            n0, n1 = run_query(RAW, text)[0], run_query(INFERRED, text)[0]
            result.append({"query": qname, "without_inference": n0, "with_inference": n1})
    return jsonify({"count": len(result), "results": result,
                    "rules_triples_added": dict(sorted(RULES_ADDED.items()))})


if __name__ == "__main__":
    app.run(debug=False)
