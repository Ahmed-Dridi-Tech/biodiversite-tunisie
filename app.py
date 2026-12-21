"""Application web : interface (static/) + service REST (/api/...) qui interroge le graphe RDF en SPARQL.

Lancer : python app.py  -> http://127.0.0.1:5000/   (interface)   et   /api   (API JSON)
Tous les endpoints de données acceptent ?inference=true|false (défaut : true).
Sécurité : les paramètres sont validés (regex) puis passés via initBindings ;
on ne concatène JAMAIS une valeur utilisateur dans une requête SPARQL, et le navigateur
ne peut exécuter QUE les requêtes préparées du dossier queries/ (jamais de SPARQL libre).
"""
import re
import threading
from flask import Flask, jsonify, request, send_from_directory
from rdflib import URIRef, Literal, Namespace, RDF, RDFS
from inference import (BASE, RULES, RULE_DOCS, load_raw, infer, per_rule_alone,
                       load_queries, run_query)

EXNS = "http://example.org/biodiv#"
EX = Namespace(EXNS)
PREFIXES = f"""PREFIX ex: <{EXNS}>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX geo: <http://www.w3.org/2003/01/geo/wgs84_pos#>
"""
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,59}$")          # identifiant local (ex: Ichkeul)
QUERY_ID_RE = re.compile(r"^q[0-9]{2}_[a-z0-9_]{1,50}$")     # identifiant de requête (ex: q03_animaux)
STATUS_ORDER = ["CR", "EN", "VU", "NT", "LC", "DD"]
GROUP_PRIORITY = ["Mammal", "Bird", "Reptile", "Tree", "Plant", "Animal", "Species"]   # type affiché sur une carte
AREA_TYPES = ["NationalPark", "NatureReserve", "RamsarSite"]

# Chargés une seule fois au démarrage : graphe brut, graphe inféré, et « quelle règle a produit quoi ».
RAW = load_raw()
PROV = {}
INFERRED, RULES_ADDED = infer(RAW, prov=PROV)
ALONE = per_rule_alone(RAW)
QUERIES = load_queries()
LABELS = {str(s): str(o) for s, o in INFERRED.subject_objects(RDFS.label)}

app = Flask(__name__, static_folder=str(BASE / "static"), static_url_path="/static")
app.json.sort_keys = True          # clés JSON toujours dans le même ordre
app.json.ensure_ascii = False      # accents lisibles


# Le parseur SPARQL de rdflib n'est pas thread-safe et l'interface envoie plusieurs requêtes en parallèle :
# on traite donc les requêtes une par une (largement suffisant pour une démo).
LOCK = threading.Lock()

@app.before_request
def acquire_lock(): LOCK.acquire()
@app.teardown_request
def release_lock(e=None): LOCK.release()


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
    return str(uri).replace(EXNS, "")

def term_text(t):
    """Texte court d'un terme RDF : ex:Addax, rdfs:label, ou le littéral."""
    if isinstance(t, URIRef):
        if str(t).startswith(EXNS):
            return "ex:" + local(t)
        try:
            return INFERRED.namespace_manager.qname(t)
        except Exception:
            return str(t)
    return str(t)

def label_of(t):
    return LABELS.get(str(t))

def reply(inference, **payload):
    payload["inference"] = inference
    return jsonify(payload)

def ref(uri):
    """{id, label} d'une ressource du vocabulaire ex:."""
    return {"id": local(uri), "label": label_of(uri) or local(uri)}


# ---------- interface web ----------
@app.get("/")
def home():
    return send_from_directory(app.static_folder, "index.html")   # send_from_directory interdit de sortir du dossier


# ---------- endpoints API ----------
@app.get("/api")
def index():
    return jsonify({"endpoints": [
        "/api/meta", "/api/species?group=&status=&area=&governorate=", "/api/entities/<id>",
        "/api/areas?governorate=", "/api/species-by-status", "/api/governorates/threatened", "/api/taxonomy",
        "/api/queries", "/api/queries/<id>/run", "/api/rules", "/api/inference/compare?query="],
        "note": "Ajouter ?inference=false pour interroger le graphe brut. L'interface est sur /."})


@app.get("/api/meta")
def meta():
    """Options des filtres (toujours calculées sur le graphe inféré, pour que les listes soient pleines) + compteurs."""
    check_params([])
    g = INFERRED
    groups = select(g, "SELECT DISTINCT ?c ?l WHERE { ?c rdfs:subClassOf* ex:Species ; rdfs:label ?l } ORDER BY ?l")
    statuses = select(g, "SELECT ?code ?l WHERE { ?s a ex:ConservationStatus ; ex:iucnCode ?code ; rdfs:label ?l }")
    areas = select(g, "SELECT DISTINCT ?a ?l WHERE { ?a a ex:ProtectedArea ; rdfs:label ?l } ORDER BY ?l")
    govs = select(g, "SELECT DISTINCT ?a ?l WHERE { ?x ex:locatedIn ?a . ?a rdfs:label ?l } ORDER BY ?l")
    n_species = select(g, "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s ex:hasStatus ?x }")[0]["n"]
    return jsonify({
        "groups": [{"id": local(r["c"]), "label": r["l"]} for r in groups if local(r["c"]) != "Species"],
        "statuses": [{"code": r["code"], "label": r["l"]} for r in sorted(statuses, key=lambda r: STATUS_ORDER.index(r["code"]))],
        "areas": [{"id": local(r["a"]), "label": r["l"]} for r in areas],
        "governorates": [{"id": local(r["a"]), "label": r["l"]} for r in govs],
        "counts": {"species": int(n_species), "areas": len(areas), "governorates": len(govs),
                   "triples_raw": len(RAW), "triples_inferred": len(INFERRED), "triples_added": len(INFERRED) - len(RAW)}})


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
    rows = select(g, f"""SELECT DISTINCT ?s ?label ?nom ?statut ?stl WHERE {{
        ?s ex:hasStatus ?st0 ; rdfs:label ?label ; ex:scientificName ?nom . ?st0 ex:iucnCode ?statut ; rdfs:label ?stl .
        {where} }} ORDER BY ?label""", bind)
    result = []
    for r in rows:
        uri = URIRef(r["s"])
        types = {local(t) for t in g.objects(uri, RDF.type)}
        best = next((t for t in GROUP_PRIORITY if t in types), None)   # type le plus précis disponible
        result.append({"id": local(uri), "label": r["label"], "scientific_name": r["nom"],
                       "status": r["statut"], "status_label": r["stl"],
                       "group": ref(EX[best]) if best else None,
                       "areas": sorted((ref(a) for a in g.objects(uri, EX.occursIn)), key=lambda d: d["label"])})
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

    # Tous les triplets de la fiche, chacun marqué explicite / inféré (+ règle) en comparant RAW et INFERRED.
    triples = []
    def add(direction, t, other):
        kind = "explicit" if t in RAW else "inferred"
        triples.append({"direction": direction, "predicate": term_text(t[1]), "other": term_text(other),
                        "other_id": local(other) if str(other).startswith(EXNS) else None,
                        "other_label": label_of(other), "kind": kind,
                        "rule": PROV.get(t, "?").split(" ")[0] if kind == "inferred" else None})
    for p, o in g.predicate_objects(uri):
        add("out", (uri, p, o), o)
    for s_, p in g.subject_predicates(uri):
        add("in", (s_, p, uri), s_)
    triples.sort(key=lambda d: (d["direction"], d["predicate"], d["other"]))
    # Avec inference=false : combien de triplets inférés l'interface ne montre pas ?
    hidden = 0 if inf else sum(1 for t in list(INFERRED.triples((uri, None, None))) + list(INFERRED.triples((None, None, uri)))
                               if t not in RAW)
    return reply(inf, id=id, label=label, types=sorted(set(types)),
                 properties={k: sorted(v) for k, v in props.items()},
                 incoming={k: sorted(v) for k, v in incoming.items()},
                 triples=triples, hidden_inferred=hidden)


@app.get("/api/areas")
def areas():
    g, inf = check_params(["governorate"])
    bind, where = {}, ""
    if (gov := get_id("governorate")) is not None:
        must_exist(gov, "Gouvernorat"); bind["gov"] = gov; where = "?a ex:locatedIn ?gov ."
    rows = select(g, f"""SELECT ?a ?label ?lat ?lon (COUNT(DISTINCT ?e) AS ?n) WHERE {{
        ?a a ex:ProtectedArea ; rdfs:label ?label . {where}
        OPTIONAL {{ ?a geo:lat ?lat ; geo:long ?lon }}
        OPTIONAL {{ ?e ex:occursIn ?a }} }}
        GROUP BY ?a ?label ?lat ?lon ORDER BY DESC(?n) ?label""", bind)
    result = []
    for r in rows:
        uri = URIRef(r["a"])
        kinds = [label_of(EX[t]) for t in AREA_TYPES if (uri, RDF.type, EX[t]) in g]
        result.append({"id": local(uri), "label": r["label"], "species_count": int(r["n"]),
                       "lat": float(r["lat"]) if r["lat"] else None, "long": float(r["lon"]) if r["lon"] else None,
                       "type": " · ".join(kinds) if kinds else "Aire protégée",
                       "governorates": sorted((ref(x) for x in g.objects(uri, EX.locatedIn)), key=lambda d: d["label"])})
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


# ---------- requêtes préparées ----------
def describe_query(name, text):
    """Titre / question / note : lus dans les commentaires # en tête du fichier .rq ; texte = requête sans commentaires."""
    comments = [l[1:].strip() for l in text.splitlines() if l.startswith("#")]
    body = "\n".join(l for l in text.splitlines() if not l.startswith("#")).strip()
    m = re.match(r"^Q(\d+) \((.*?)\) - (.*)$", comments[0]) if comments else None
    title, question = (f"Q{int(m.group(1))} · {m.group(2)}", m.group(3)) if m else (name, comments[0] if comments else "")
    return {"id": name, "title": title, "question": question, "note": " ".join(comments[1:]), "text": body}

QUERY_INFO = {n: describe_query(n, t) for n, t in QUERIES.items()}


@app.get("/api/queries")
def queries_list():
    check_params([])
    return jsonify({"count": len(QUERY_INFO), "results": list(QUERY_INFO.values())})


@app.get("/api/queries/<qid>/run")
def queries_run(qid):
    """Exécute UNE requête préparée (jamais de texte SPARQL venu du navigateur)."""
    g, inf = check_params([])
    if not QUERY_ID_RE.match(qid):
        raise ApiError(400, "Identifiant de requête invalide (ex: q03_animaux).")
    if qid not in QUERIES:
        raise ApiError(404, f"Requête inconnue : {qid}.")
    res = g.query(QUERIES[qid])
    show = lambda t: "" if t is None else term_text(t)
    if res.type == "ASK":
        kind, columns, rows = "ASK", ["résultat"], [["oui" if res.askAnswer else "non"]]
    elif res.type == "CONSTRUCT":
        kind, columns = "CONSTRUCT", ["sujet", "propriété", "objet"]
        rows = sorted([show(x) for x in t] for t in res.graph)
    else:
        kind, columns = "SELECT", [str(v) for v in res.vars]
        rows = [[show(r[v]) for v in res.vars] for r in res]
    return reply(inf, id=qid, type=kind, columns=columns, rows=rows, count=len(rows),
                 counts={"without_inference": run_query(RAW, QUERIES[qid])[0],
                         "with_inference": run_query(INFERRED, QUERIES[qid])[0]})


# ---------- règles d'inférence ----------
@app.get("/api/rules")
def rules():
    check_params([])
    result = []
    for name in RULES:
        rid = name.split(" ")[0]
        explanation, premise, conclusion = RULE_DOCS[rid]
        added = sorted([term_text(x) for x in t] for t, r in PROV.items() if r == name)
        result.append({"id": rid, "name": name, "explanation": explanation,
                       "example": {"premise": premise, "conclusion": conclusion},
                       "sparql": " ".join(RULES[name].split()),
                       "added_alone": ALONE[name], "added_in_chain": RULES_ADDED[name],
                       "triples": [{"s": a, "p": b, "o": c} for a, b, c in added]})
    return jsonify({"count": len(result), "results": result,
                    "triples_raw": len(RAW), "triples_inferred": len(INFERRED)})


@app.get("/api/inference/compare")
def compare():
    check_params(["query"])                       # ?inference est accepté mais ici on compare toujours les deux
    name = request.args.get("query")
    if name is not None:
        if not QUERY_ID_RE.match(name):
            raise ApiError(400, "Paramètre query invalide (ex: q03_animaux).")
        if name not in QUERIES:
            raise ApiError(404, f"Requête inconnue : {name}.")
    result = []
    for qname, text in QUERIES.items():
        if name in (None, qname):
            n0, n1 = run_query(RAW, text)[0], run_query(INFERRED, text)[0]
            result.append({"query": qname, "title": QUERY_INFO[qname]["title"],
                           "without_inference": n0, "with_inference": n1})
    return jsonify({"count": len(result), "results": result,
                    "rules_triples_added": dict(sorted(RULES_ADDED.items()))})


if __name__ == "__main__":
    app.run(debug=False)
