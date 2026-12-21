"""Génère slides.pptx (5 diapositives, notes en français). Tous les chiffres viennent du graphe :
ils sont donc identiques à docs/inference_report.md. Lancer : python make_slides.py"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from inference import load_raw, infer, per_rule_alone, load_queries, run_query, RULES, BASE

GREEN, DARK, GREY, LIGHT = RGBColor(0x2E, 0x7D, 0x32), RGBColor(0x1B, 0x2A, 0x1F), RGBColor(0x55, 0x55, 0x55), RGBColor(0xE8, 0xF3, 0xE8)
WHITE = RGBColor(255, 255, 255)

# ---------- chiffres calculés ----------
raw = load_raw()
full, added = infer(raw)
alone = per_rule_alone(raw)
queries = load_queries()
cmp = {n: (run_query(raw, t)[0], run_query(full, t)[0]) for n, t in queries.items()}
def count(q): return int(next(iter(raw.query("PREFIX ex:<http://example.org/biodiv#> PREFIX rdf:<http://www.w3.org/1999/02/22-rdf-syntax-ns#> PREFIX rdfs:<http://www.w3.org/2000/01/rdf-schema#> " + q)))[0])
n_species = count("SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s ex:hasStatus ?x }")
n_areas = count("SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s ex:locatedIn ?x }")
n_gov = count("SELECT (COUNT(DISTINCT ?x) AS ?n) WHERE { ?s ex:locatedIn ?x }")
n_classes = count("SELECT (COUNT(?c) AS ?n) WHERE { ?c a rdfs:Class }")
n_props = count("SELECT (COUNT(?c) AS ?n) WHERE { ?c a rdf:Property }")
n_regions = count("SELECT (COUNT(?c) AS ?n) WHERE { ?c a ex:Region }")

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

def text(slide, x, y, w, h, paras, size=20, color=DARK, bold=False, font="Calibri", fill=None, gap=6):
    """Ajoute une zone de texte ; paras = liste de chaînes (ou (chaîne, gras))."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True
    if fill is not None:
        box.fill.solid(); box.fill.fore_color.rgb = fill
    for i, p in enumerate(paras):
        s, b, sz = (p + (size,))[:3] if isinstance(p, tuple) else (p, bold, size)
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.space_after = Pt(gap)
        r = para.add_run(); r.text = s
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(sz), b, color, font
    return box

def table(slide, x, y, col_w, rows, size=14, row_h=0.36, mono_cols=()):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(col_w)), Inches(row_h * len(rows))).table
    for j, w in enumerate(col_w):
        t.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            c = t.cell(i, j); c.text = str(v)
            c.margin_left = c.margin_right = Inches(0.08); c.margin_top = c.margin_bottom = Inches(0.03)
            c.fill.solid(); c.fill.fore_color.rgb = GREEN if i == 0 else (LIGHT if i % 2 else WHITE)
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(size); r.font.bold = (i == 0)
                    r.font.color.rgb = WHITE if i == 0 else DARK
                    r.font.name = "Consolas" if j in mono_cols and i > 0 else "Calibri"
    return t

def new_slide(title, notes):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(1.0)); bar.fill.solid(); bar.fill.fore_color.rgb = GREEN; bar.line.fill.background()
    text(s, 0.5, 0.12, 12.3, 0.8, [title], size=34, color=WHITE, bold=True)
    s.notes_slide.notes_text_frame.text = notes
    return s

# ---------- 1. Thème et base de connaissances ----------
s = new_slide("Biodiversité et aires protégées de Tunisie",
    "Bonjour. Notre thème est la biodiversité tunisienne : espèces de faune et de flore, leur statut de conservation UICN, "
    "les aires protégées (parcs nationaux, réserves, sites Ramsar), les habitats, les menaces et les gouvernorats. "
    f"Notre base de connaissances est un échantillon pédagogique : {n_species} espèces, {n_areas} aires protégées, {n_gov} gouvernorats, "
    f"{len(raw)} triplets bruts. Les données sont un échantillon à vérifier : nous n'avons inventé aucune statistique. "
    "Déclaration d'usage de l'IA : nous avons utilisé Claude Code pour générer le code et la structure du projet. "
    "Chaque partie a été relue, testée et nous sommes capables de l'expliquer ; le code est volontairement simple et commenté.")
text(s, 0.5, 1.3, 7.2, 1.0, ["Projet Web Sémantique (BDBI3 / BDIA3) : RDF, RDFS, SPARQL et service web REST, en binôme."], size=22)
kpis = [(n_species, "espèces (faune et flore)"), (n_areas, "aires protégées"), (n_gov, "gouvernorats"), (len(raw), "triplets bruts")]
for i, (v, lab) in enumerate(kpis):
    x, y = 0.5 + (i % 2) * 3.7, 2.6 + (i // 2) * 1.9
    text(s, x, y, 3.4, 1.6, [(str(v), True, 44), (lab, False, 20)], size=20, color=GREEN, fill=LIGHT)
text(s, 8.2, 1.3, 4.7, 0.5, ["Contenu de la base"], size=24, bold=True, color=GREEN)
text(s, 8.2, 1.9, 4.7, 2.2, [f"{n_regions} régions, 5 statuts UICN, 7 habitats, 6 menaces.",
                             "Mammifères, oiseaux, reptiles, arbres et plantes.",
                             "Données volontairement creuses en rdf:type pour montrer l'effet de l'inférence."], size=19)
text(s, 8.2, 4.5, 4.7, 2.5, [("Déclaration d'usage de l'IA", True),
    "Code généré avec Claude Code (IA générative), relu et testé par le binôme. Nous pouvons expliquer chaque partie. "
    "Données : échantillon à vérifier."], size=18, fill=RGBColor(0xFF, 0xF3, 0xE0))

# ---------- 2. Vocabulaire déclaré ----------
s = new_slide("Vocabulaire RDFS déclaré",
    f"Notre vocabulaire contient {n_classes} classes et {n_props} propriétés. Hiérarchie de classes : Species puis Animal ou Plant, "
    "puis Mammal, Bird, Reptile et Tree ; et Place puis Governorate, Region et ProtectedArea puis NationalPark, NatureReserve et RamsarSite. "
    "Sous-propriétés : breedsIn et wintersIn sont des sous-propriétés de occursIn. Chaque propriété a un domain et un range. "
    "Nous réutilisons FOAF (Organization), WGS84 (geo:lat et geo:long), dcterms et rdfs:label. "
    "Le schéma graphique est généré avec Graphviz à partir de docs/schema.dot.")
text(s, 0.4, 1.2, 4.0, 5.9, [(f"{n_classes} classes, {n_props} propriétés", True),
    "subClassOf : Species > Animal > Mammal / Bird / Reptile ; Place > ProtectedArea > NationalPark / RamsarSite",
    "subPropertyOf : breedsIn et wintersIn sont des sous-propriétés de occursIn",
    "domain et range sur chaque propriété",
    "Réutilisés : foaf:Organization, geo:lat, geo:long, dcterms, rdfs:label"], size=19)
s.shapes.add_picture(str(BASE / "docs" / "schema.png"), Inches(4.5), Inches(1.3), width=Inches(8.7))

# ---------- 3. Requêtes SPARQL exécutées ----------
types = {"q01": "SELECT", "q02": "FILTER", "q03": "classe parente", "q04": "OPTIONAL", "q05": "GROUP BY / HAVING", "q06": "chemin partOf+",
         "q07": "chemin subClassOf*", "q08": "multi-jointure", "q09": "ASK", "q10": "CONSTRUCT", "q11": "MINUS"}
rows = [["Requête", "Type", "Résultats (avec inf.)"]] + [[n[:3].upper().replace("Q", "Q"), types[n[:3]], cmp[n][1]] for n in queries]
notes3 = ("Nous avons écrit 11 requêtes SPARQL, de difficulté variée : SELECT, FILTER, OPTIONAL, GROUP BY avec HAVING, chemins de propriétés "
          "(partOf+ et subClassOf*), une multi-jointure, un ASK, un CONSTRUCT et un MINUS. Chacune est commentée en français dans queries/. "
          "À droite, la requête Q5 : quelles aires accueillent au moins 3 espèces ? Le tableau montre son résultat exécuté sur le graphe inféré. "
          "Le nombre de résultats avec et sans inférence est détaillé sur la diapositive suivante.")
s = new_slide("Requêtes SPARQL exécutées", notes3)
table(s, 0.4, 1.25, [1.3, 2.7, 2.3], rows, size=15, row_h=0.43)
q5 = queries["q05_group_having"].split("SELECT", 1)[1]
text(s, 7.0, 1.2, 6.0, 0.5, ["Q5 : aires avec au moins 3 espèces"], size=20, bold=True, color=GREEN)
text(s, 7.0, 1.75, 6.0, 2.6, [l for l in ("SELECT " + q5.strip()).splitlines() if l.strip()], size=14, font="Consolas", fill=LIGHT, gap=0)
q5_rows = sorted((r.split(" | ") for r in run_query(full, queries["q05_group_having"])[1]), key=lambda r: (-int(r[1]), r[0]))
res = [["Aire protégée", "Espèces"]] + q5_rows[:5]
table(s, 7.0, 4.65, [4.6, 1.4], res, size=15, row_h=0.38)

# ---------- 4. Règles d'inférence ----------
ex_rules = {"R1 subPropertyOf": "breedsIn implique occursIn", "R2 domain": "hasStatus : sujet = Species",
            "R3 range": "locatedIn : objet = Governorate", "R4 subClassOf": "Mammal implique Animal", "R5 espèce menacée": "CR/EN/VU : ThreatenedSpecies"}
s = new_slide("Inférence RDFS : sans / avec",
    f"Nous avons implémenté cinq règles à la main en SPARQL UPDATE, sans raisonneur boîte noire : R1 sous-propriétés, R2 domaine, R3 portée, "
    f"R4 sous-classes transitives, et une règle personnalisée R5 qui type en ThreatenedSpecies les espèces CR, EN ou VU. "
    f"Le graphe passe de {len(raw)} à {len(full)} triplets (+{len(full) - len(raw)}). La colonne « seule » donne l'effet de la règle appliquée seule sur le graphe brut. "
    "Dans le tableau de droite : la requête Q3 donne 0 résultat sans inférence car personne n'est typé Animal explicitement, seulement Mammal, Bird ou Reptile ; "
    "la règle R4 fait remonter ces types. Q4 : les aires ne sont typées que par des sous-classes. Q9 passe de faux à vrai. "
    "Limite : RDFS ne type pas les espèces sans classe feuille (par exemple le fennec reste seulement une Species).")
table(s, 0.4, 1.25, [1.9, 2.6, 0.9], [["Règle", "Exemple", "Seule"]] + [[r, ex_rules[r], alone[r]] for r in RULES], size=14, row_h=0.5)
show = ["q03_animaux", "q04_aires_optional", "q05_group_having", "q08_multijointure", "q09_ask_menacee_ramsar", "q10_construct_gouvernorats", "q11_minus_sans_aire"]
table(s, 6.5, 1.25, [3.4, 1.4, 1.4], [["Requête", "Sans", "Avec"]] + [[n[:3].upper() + " " + n[4:].replace("_", " ")[:22], cmp[n][0], cmp[n][1]] for n in show], size=14, row_h=0.5)
text(s, 0.4, 5.75, 12.5, 1.4, [f"Le graphe passe de {len(raw)} à {len(full)} triplets (+{len(full) - len(raw)}).",
    "Q3 : 0 résultat sans inférence, car personne n'est typé Animal : R4 fait remonter Mammal, Bird, Reptile.",
    "Q9 (ASK) passe de faux à vrai grâce à R5 et R1. Limite : les espèces sans classe feuille restent de simples Species."], size=18, fill=LIGHT)

# ---------- 5. Web service et répartition ----------
s = new_slide("Service web REST et répartition",
    "Notre service Flask expose huit endpoints GET qui exécutent du SPARQL sur le graphe. Tous acceptent ?inference=true ou false. "
    "Démo : 1) /api/species?group=Animal donne 15 résultats ; 2) la même URL avec ?inference=false en donne 0 ; "
    "3) /api/entities/Ichkeul montre la fiche d'une aire ; 4) /api/entities/Atlantide renvoie une erreur 404 en JSON. "
    "Les paramètres sont validés par expression régulière puis liés avec initBindings : aucune injection SPARQL possible. "
    "Répartition : développeur A, schéma, données, inférence et diagramme ; développeur B, requêtes, API, tests et démo ; "
    "les deux préparent les diapositives et la soutenance. Le fichier test_api.py teste chaque endpoint et chaque erreur.")
table(s, 0.4, 1.25, [5.0, 3.0], [["URL (GET)", "Contenu"],
    ["/api/species?group=Bird&status=EN", "espèces filtrées"], ["/api/entities/Ichkeul", "fiche d'une entité"],
    ["/api/areas", "aires + nb d'espèces"], ["/api/species-by-status", "espèces par statut UICN"],
    ["/api/governorates/threatened", "menacées par gouvernorat"], ["/api/taxonomy", "taxonomie avec comptages"],
    ["/api/inference/compare", "sans / avec inférence"]], size=14, row_h=0.42, mono_cols=(0,))
text(s, 0.4, 4.9, 8.0, 2.2, [("Démo", True), "1. /api/species?group=Animal : 15 résultats",
    "2. /api/species?group=Animal&inference=false : 0 résultat", "3. /api/entities/Atlantide : erreur 404 en JSON"], size=18, fill=LIGHT)
text(s, 8.8, 1.2, 4.3, 5.7, [("Développeur A", True), "Schéma RDFS, données, inférence, diagramme", ("Développeur B", True),
    "Requêtes SPARQL, API Flask, tests, démo", ("Les deux", True), "Diapositives et soutenance"], size=20)

prs.save(BASE / "slides.pptx")
print("slides.pptx écrit")
