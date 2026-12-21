"""Inférence RDFS « faite main » : 5 règles écrites en SPARQL UPDATE (aucun raisonneur boîte noire).

Usage : python inference.py   -> écrit rdf/inferred.ttl et docs/inference_report.md
Module réutilisable : load_raw(), infer(), per_rule_alone(), run_query(), load_queries().
"""
from pathlib import Path
from rdflib import Graph

BASE = Path(__file__).parent
PREFIXES = """
PREFIX ex:   <http://example.org/biodiv#>
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

# Les 5 règles. Chacune ajoute des triplets au graphe (INSERT ... WHERE ...).
RULES = {
    # R1 : si p est une sous-propriété de q, alors (s p o) implique (s q o)
    "R1 subPropertyOf": """INSERT { ?s ?q ?o } WHERE { ?p rdfs:subPropertyOf ?q . ?s ?p ?o }""",
    # R2 : si p a pour domaine C, alors (s p o) implique (s rdf:type C)
    "R2 domain": """INSERT { ?s a ?c } WHERE { ?p rdfs:domain ?c . ?s ?p ?o }""",
    # R3 : si p a pour range C, alors (s p o) implique (o rdf:type C) ; on ignore les littéraux
    "R3 range": """INSERT { ?o a ?c } WHERE { ?p rdfs:range ?c . ?s ?p ?o . FILTER(isIRI(?o)) }""",
    # R4 : si x est de type C et C est sous-classe (transitive) de D, alors x est de type D
    "R4 subClassOf": """INSERT { ?x a ?d } WHERE { ?x a ?c . ?c rdfs:subClassOf+ ?d }""",
    # R5 (règle personnalisée) : statut CR, EN ou VU => ex:ThreatenedSpecies
    "R5 espèce menacée": """INSERT { ?s a ex:ThreatenedSpecies } WHERE {
        ?s ex:hasStatus ?st . ?st ex:iucnCode ?code . FILTER(?code IN ("CR", "EN", "VU")) }""",
}


def load_raw():
    """Graphe brut = schéma + données, sans aucune inférence."""
    g = Graph()
    g.parse(BASE / "rdf" / "schema.ttl", format="turtle")
    g.parse(BASE / "rdf" / "data.ttl", format="turtle")
    return g


def copy_graph(g):
    c = Graph()
    for prefix, ns in g.namespaces():
        c.bind(prefix, ns)
    for t in g:
        c.add(t)
    return c


# Explication et exemple réel (tiré de data.ttl) de chaque règle, affichés dans l'interface web.
RULE_DOCS = {
    "R1": ("Une sous-propriété implique sa propriété parente.",
           "SarcelleMarbree wintersIn Ichkeul", "SarcelleMarbree occursIn Ichkeul"),
    "R2": ("Le domaine d'une propriété donne le type du sujet.",
           "Fennec hasStatus LC", "Fennec a Species"),
    "R3": ("La portée d'une propriété donne le type de l'objet.",
           "Chambi locatedIn Kasserine", "Kasserine a Governorate"),
    "R4": ("Une instance d'une classe est aussi instance de ses classes parentes.",
           "Addax a Mammal", "Addax a Animal"),
    "R5": ("Règle personnalisée : statut UICN CR, EN ou VU = espèce menacée.",
           "Addax hasStatus CR", "Addax a ThreatenedSpecies"),
}


def apply_rule(g, name, prov=None):
    """Applique une règle une fois ; retourne le nombre de nouveaux triplets.
    Si prov (dict) est fourni, on y note quelle règle a produit chaque nouveau triplet."""
    before = set(g) if prov is not None else None
    n0 = len(g)
    g.update(PREFIXES + RULES[name])
    if prov is not None:
        for t in set(g) - before:
            prov.setdefault(t, name)
    return len(g) - n0


def infer(raw, rules=None, prov=None):
    """Applique les règles en boucle jusqu'au point fixe. Retourne (graphe_inféré, {règle: nb ajoutés}).
    prov (optionnel) reçoit {triplet: nom de la première règle qui l'a produit}."""
    g = copy_graph(raw)
    added = {r: 0 for r in (rules or RULES)}
    changed = True
    while changed:                      # on recommence tant qu'une règle produit du nouveau
        changed = False
        for r in added:
            n = apply_rule(g, r, prov)
            added[r] += n
            changed = changed or n > 0
    return g, added


def per_rule_alone(raw):
    """Effet de chaque règle appliquée SEULE sur le graphe brut."""
    out = {}
    for r in RULES:
        g = copy_graph(raw)
        out[r] = apply_rule(g, r)
    return out


def load_queries():
    """Retourne {nom: texte} pour chaque queries/*.rq."""
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted((BASE / "queries").glob("*.rq"))}


def run_query(g, text):
    """Exécute une requête ; retourne (nombre de résultats, lignes triées pour comparer)."""
    res = g.query(text)
    if res.type == "ASK":
        return int(res.askAnswer), [str(res.askAnswer)]
    if res.type == "CONSTRUCT":
        rows = sorted(" ".join(str(x) for x in t) for t in res.graph)
        return len(rows), rows
    rows = sorted(" | ".join(str(v) for v in r) for r in res)
    return len(rows), rows


def write_outputs():
    raw = load_raw()
    full, added = infer(raw)
    alone = per_rule_alone(raw)

    # rdf/inferred.ttl = uniquement les triplets déduits (nouveaux par rapport au brut)
    new = Graph()
    for prefix, ns in raw.namespaces():
        new.bind(prefix, ns)
    for t in full - raw:
        new.add(t)
    new.serialize(BASE / "rdf" / "inferred.ttl", format="turtle")

    L = ["# Rapport d'inférence RDFS", "",
         f"Triplets : **{len(raw)} bruts** -> **{len(full)} après inférence** (**+{len(new)}** déduits).", "",
         "## 1. Effet de chaque règle", "",
         "« Seule » = règle appliquée une fois sur le graphe brut. « Dans la chaîne » = apport lors du calcul complet "
         "(point fixe), les règles se nourrissant les unes des autres.", "",
         "| Règle | Triplets (seule) | Triplets (dans la chaîne) |", "|---|---:|---:|"]
    L += [f"| {r} | {alone[r]} | {added[r]} |" for r in RULES]
    L += ["", "## 2. Requêtes sans / avec inférence", "",
          "Nombre de résultats (ASK : 0 = false, 1 = true ; CONSTRUCT : nombre de triplets construits).", "",
          "| Requête | Sans inférence | Avec inférence | Résultats identiques ? |", "|---|---:|---:|:---:|"]
    for name, text in load_queries().items():
        n0, r0 = run_query(raw, text)
        n1, r1 = run_query(full, text)
        L.append(f"| {name} | {n0} | {n1} | {'oui' if r0 == r1 else '**non**'} |")
    (BASE / "docs" / "inference_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    write_outputs()
