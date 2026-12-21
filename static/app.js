"use strict";
/* Interface web : HTML/CSS/JS simple, sans bibliothèque. Toutes les données viennent de /api/... (fetch).
   Les textes sont insérés avec textContent (fonction h) : jamais d'innerHTML avec des données. */

const $ = (sel, root = document) => root.querySelector(sel);
const state = { inference: true, meta: null, species: null, queries: null, compare: null, selectedQuery: null, opener: null };

/* ---------- petits outils ---------- */
// h("div", {class: "x"}, "texte", enfant...) crée un élément DOM
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(kid));
  return el;
}
const svg = (tag, attrs = {}, ...kids) => {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const kid of kids) el.append(kid.nodeType ? kid : document.createTextNode(kid));
  return el;
};

// Appel de l'API : ajoute toujours ?inference=... (valeur de l'interrupteur, sauf si on en impose une autre)
async function api(path, params = {}, inference = state.inference) {
  const qs = new URLSearchParams({ inference });
  for (const [k, v] of Object.entries(params)) if (v) qs.set(k, v);
  const r = await fetch(`/api${path}?${qs}`);
  const data = await r.json();
  if (!r.ok) throw new Error(data.error ? data.error.message : r.statusText);
  return data;
}
function showError(e) { const b = $("#banner"); b.textContent = "Erreur : " + e.message; b.hidden = false; }
function clearError() { $("#banner").hidden = true; }
const modeText = (inf) => (inf ? "avec inférence" : "sans inférence");

/* ---------- interrupteur d'inférence ---------- */
$("#inf").addEventListener("change", (e) => {
  state.inference = e.target.checked;
  $("#inf-text").textContent = state.inference ? "activée" : "désactivée";
  $(`input[name=view][value="${state.inference}"]`).checked = true;
  refresh();
  if (!$("#panel").hidden && state.currentEntity) openEntity(state.currentEntity, state.opener);
});

/* ---------- onglets ---------- */
const TABS = ["especes", "aires", "sparql", "inference"];
const loaders = { especes: fetchSpecies, aires: loadAreas, sparql: loadSparql, inference: loadInference };
let currentTab = "especes";
function showTab(name, focus = false) {
  if (!TABS.includes(name)) name = "especes";
  currentTab = name;
  for (const t of TABS) {
    const btn = $("#t-" + t);
    btn.setAttribute("aria-selected", t === name);
    btn.tabIndex = t === name ? 0 : -1;
    $("#tab-" + t).hidden = t !== name;
  }
  if (focus) $("#t-" + name).focus();
  history.replaceState(null, "", "#" + name);
  refresh();
}
function refresh() { clearError(); loaders[currentTab]().catch(showError); }
$("#tabs").addEventListener("click", (e) => { const b = e.target.closest("[data-tab]"); if (b) showTab(b.dataset.tab); });
$("#tabs").addEventListener("keydown", (e) => {   // flèches gauche/droite entre les onglets
  const i = TABS.indexOf(currentTab);
  if (e.key === "ArrowRight") showTab(TABS[(i + 1) % TABS.length], true);
  if (e.key === "ArrowLeft") showTab(TABS[(i + TABS.length - 1) % TABS.length], true);
});

/* ---------- 1. Espèces ---------- */
function fill(sel, items, first) {
  sel.replaceChildren(h("option", { value: "" }, first), ...items.map((i) => h("option", { value: i.value }, i.label)));
}
async function loadMeta() {
  if (state.meta) return;
  const m = (state.meta = await api("/meta"));
  fill($("#f-group"), m.groups.map((g) => ({ value: g.id, label: g.label })), "Tous les groupes");
  fill($("#f-status"), m.statuses.map((s) => ({ value: s.code, label: `${s.code} · ${s.label}` })), "Tous les statuts");
  fill($("#f-area"), m.areas.map((a) => ({ value: a.id, label: a.label })), "Toutes les aires");
  fill($("#f-gov"), m.governorates.map((g) => ({ value: g.id, label: g.label })), "Tous les gouvernorats");
}
function speciesParams() {
  return { group: $("#f-group").value, status: $("#f-status").value, area: $("#f-area").value, governorate: $("#f-gov").value };
}
async function fetchSpecies() {
  await loadMeta();
  const p = speciesParams();
  // Deux requêtes : mode courant et mode opposé, pour afficher « 15 avec inférence, 0 sans »
  const [cur, other] = await Promise.all([api("/species", p), api("/species", p, !state.inference)]);
  state.species = { cur: cur.results, other: other.results };
  renderSpecies();
}
function badge(code, label) { return h("span", { class: "badge s-" + code }, `${code} · ${label}`); }
function renderSpecies() {
  if (!state.species) return;
  const q = $("#f-q").value.trim().toLowerCase();
  const match = (s) => !q || `${s.label} ${s.scientific_name}`.toLowerCase().includes(q);
  const list = state.species.cur.filter(match), otherN = state.species.other.filter(match).length;
  const withN = state.inference ? list.length : otherN, withoutN = state.inference ? otherN : list.length;
  $("#count").replaceChildren(
    h("strong", {}, `${list.length} espèce${list.length > 1 ? "s" : ""}`), ` affichée${list.length > 1 ? "s" : ""} (${modeText(state.inference)}) · `,
    h("span", { class: "pill" + (state.inference ? " on" : "") }, `${withN} avec inférence`),
    h("span", { class: "pill" + (state.inference ? "" : " on") }, `${withoutN} sans inférence`));
  const cards = $("#cards");
  if (!list.length) {
    const hint = !state.inference && otherN > 0
      ? [`Aucun résultat sans inférence : ${otherN} résultat${otherN > 1 ? "s" : ""} apparaîtrai${otherN > 1 ? "ent" : "t"} avec l'inférence. `,
         h("button", { type: "button", class: "link", onclick: () => { $("#inf").click(); } }, "Activer l'inférence")]
      : ["Aucune espèce ne correspond aux filtres."];
    cards.replaceChildren(h("div", { class: "empty" }, ...hint));
    return;
  }
  cards.replaceChildren(...list.map((s) => h("article", { class: "card" },
    h("h3", {}, h("button", { type: "button", class: "link", onclick: (e) => openEntity(s.id, e.target) }, s.label)),
    h("p", { class: "sci" }, s.scientific_name),
    h("p", {}, badge(s.status, s.status_label)),
    h("p", {}, "Groupe : ", s.group ? s.group.label : "non typé (RDF brut)"),
    h("p", {}, "Aires : ", s.areas.length
      ? s.areas.map((a) => h("button", { type: "button", class: "chip", onclick: (e) => openEntity(a.id, e.target) }, a.label))
      : h("span", { class: "muted" }, "aucune aire connue")))));
}
$("#filters").addEventListener("change", () => fetchSpecies().catch(showError));
$("#filters").addEventListener("reset", () => setTimeout(() => fetchSpecies().catch(showError)));
$("#f-q").addEventListener("input", renderSpecies);      // la recherche texte filtre côté navigateur
$("#filters").addEventListener("submit", (e) => e.preventDefault());

/* ---------- 3. Fiche d'une entité ---------- */
function originBadge(t) {
  return t.kind === "explicit"
    ? h("span", { class: "org org-explicit" }, "explicite")
    : h("span", { class: "org org-inferred", title: "Première règle ayant produit ce triplet" }, `inféré · ${t.rule}`);
}
function tripleTable(title, rows, col) {
  if (!rows.length) return null;
  return h("div", { class: "table-wrap" }, h("table", {},
    h("caption", {}, title),
    h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Propriété"), h("th", { scope: "col" }, col + " et origine du triplet"))),
    h("tbody", {}, rows.map((t) => h("tr", {},
      h("td", {}, t.predicate),
      h("td", {}, t.other_id
        ? h("button", { type: "button", class: "link", onclick: () => openEntity(t.other_id, state.opener) }, t.other + (t.other_label ? ` (${t.other_label})` : ""))
        : t.other, h("div", {}, originBadge(t))))))));
}
async function openEntity(id, opener) {
  clearError();
  state.opener = opener || document.activeElement;
  try {
    const d = await api("/entities/" + encodeURIComponent(id));
    state.currentEntity = id;
    const nInf = d.triples.filter((t) => t.kind === "inferred").length;
    $("#panel-title").textContent = d.label || d.id;
    $("#panel-body").replaceChildren(h("div", {},
      h("p", { class: "muted" }, "ex:" + d.id),
      h("p", {}, "Types : ", d.types.length ? d.types.map((t) => h("span", { class: "chip" }, t)) : h("span", { class: "muted" }, "aucun type déclaré")),
      h("p", {}, `${d.triples.length} triplets (${modeText(d.inference)}) : ${d.triples.length - nInf} explicites, ${nInf} inférés.`),
      d.hidden_inferred ? h("p", { class: "empty" }, `${d.hidden_inferred} triplet${d.hidden_inferred > 1 ? "s" : ""} inféré${d.hidden_inferred > 1 ? "s" : ""} masqué${d.hidden_inferred > 1 ? "s" : ""} : activez l'inférence pour les voir.`) : null,
      tripleTable("Triplets dont cette entité est le sujet", d.triples.filter((t) => t.direction === "out"), "Valeur"),
      tripleTable("Triplets dont cette entité est l'objet", d.triples.filter((t) => t.direction === "in"), "Sujet")));
    $("#panel").hidden = false;
    $("#panel-close").focus();
  } catch (e) { showError(e); }
}
function closePanel() {
  $("#panel").hidden = true; state.currentEntity = null;
  if (state.opener && document.contains(state.opener)) state.opener.focus();
}
$("#panel-close").addEventListener("click", closePanel);
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#panel").hidden) closePanel(); });

/* ---------- 4. Aires protégées : carte SVG (hors ligne) + tableau ---------- */
// Contour schématique approximatif de la Tunisie (lon, lat) : décoratif, pas une donnée géographique officielle.
const OUTLINE = [[8.62,36.94],[9.2,37.25],[9.75,37.33],[10.2,37.2],[10.3,36.85],[10.9,37.0],[11.05,37.08],[11.1,36.85],[10.6,36.45],
  [10.55,36.0],[10.9,35.7],[11.05,35.5],[10.75,34.9],[10.2,34.3],[10.1,33.9],[10.9,33.7],[11.1,33.35],[11.55,33.15],[11.4,32.6],
  [10.7,32.0],[10.1,31.1],[9.55,30.25],[9.2,31.0],[9.0,32.4],[8.2,33.2],[7.65,33.7],[7.75,34.2],[8.2,34.6],[8.3,35.2],[8.45,35.57],
  [8.3,35.95],[8.35,36.4]];
const proj = (lon, lat) => [(lon - 7.4) * 100, (37.5 - lat) * 120];   // extrait lon 7,4..11,8 -> 0..440 ; lat 37,5..33,2 -> 0..516
const shortName = (l) => l.replace(/^(Parc national|Réserve naturelle) (de l'|de la |du |des |de )?/, "");

async function loadAreas() {
  const [cur, other] = await Promise.all([api("/areas"), api("/areas", {}, !state.inference)]);
  const list = cur.results;
  $("#areas-msg").replaceChildren(list.length ? "" : h("div", { class: "empty" },
    `Aucune aire protégée ${modeText(state.inference)} : dans le RDF brut, aucune aire n'est typée ex:ProtectedArea (seulement NationalPark, RamsarSite…). `,
    other.results.length ? `${other.results.length} aires apparaissent avec l'inférence (règle R4). ` : "",
    !state.inference ? h("button", { type: "button", class: "link", onclick: () => $("#inf").click() }, "Activer l'inférence") : ""));
  drawMap(list);
  $("#areas-table tbody").replaceChildren(...list.map((a) => h("tr", {},
    h("th", { scope: "row" }, a.label), h("td", {}, a.type), h("td", {}, a.governorates.map((g) => g.label).join(", ")),
    h("td", {}, String(a.species_count)),
    h("td", {}, h("button", { type: "button", class: "link", onclick: () => goSpecies({ area: a.id }) }, "Espèces"), " · ",
      h("button", { type: "button", class: "link", onclick: (e) => openEntity(a.id, e.target) }, "Fiche")))));
}
function drawMap(list) {
  const m = $("#map"); m.replaceChildren();
  for (let lon = 8; lon <= 11; lon++) { const [x] = proj(lon, 0); m.append(svg("line", { class: "grid", x1: x, y1: 0, x2: x, y2: 520 }), svg("text", { class: "gridtxt", x: x + 2, y: 514 }, lon + "°E")); }
  for (let lat = 34; lat <= 37; lat++) { const [, y] = proj(0, lat); m.append(svg("line", { class: "grid", x1: 0, y1: y, x2: 440, y2: y }), svg("text", { class: "gridtxt", x: 2, y: y - 2 }, lat + "°N")); }
  m.append(svg("polygon", { class: "land", points: OUTLINE.map(([lo, la]) => proj(lo, la).join(",")).join(" ") }));
  const placed = list.filter((a) => a.lat != null), missing = list.filter((a) => a.lat == null);
  let lastLabelY = -99;
  for (const a of placed.sort((p, q) => q.lat - p.lat)) {          // du nord au sud ; on décale les étiquettes qui se chevauchent
    const [x, y] = proj(a.long, a.lat), r = 7 + 1.6 * a.species_count, ly = Math.max(y, lastLabelY + 15);
    lastLabelY = ly;
    const left = x > 300;
    const g = svg("g", { class: "mk", tabindex: 0, role: "button", "aria-label": `${a.label}, ${a.species_count} espèces` },
      svg("circle", { cx: x, cy: y, r }), svg("text", { class: "n", x, y }, String(a.species_count)),
      svg("text", { class: "lbl", x: left ? x - r - 4 : x + r + 4, y: ly + 4, "text-anchor": left ? "end" : "start" }, shortName(a.label)));
    const select = () => { m.querySelectorAll(".mk").forEach((n) => n.classList.remove("sel")); g.classList.add("sel"); showAreaInfo(a); };
    g.addEventListener("click", select);
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(); } });
    m.append(g);
  }
  $("#area-info").replaceChildren(h("div", {}, h("p", { class: "muted" },
    placed.length ? "Choisissez une aire sur la carte (clic ou touche Entrée) pour voir ses détails." : "Aucune aire à afficher."),
    missing.length ? h("p", { class: "muted" }, "Sans coordonnées dans les données : " + missing.map((a) => a.label).join(", ") + ".") : null));
}
function showAreaInfo(a) {   // « popup » : carte de détail sous la carte
  $("#area-info").replaceChildren(
    h("h3", {}, a.label), h("p", {}, a.type), h("p", {}, "Gouvernorat : " + a.governorates.map((g) => g.label).join(", ")),
    h("p", {}, `${a.species_count} espèce${a.species_count > 1 ? "s" : ""} (${modeText(state.inference)})`),
    h("p", { class: "muted" }, `lat ${a.lat}, long ${a.long}`),
    h("button", { type: "button", class: "primary", onclick: () => goSpecies({ area: a.id }) }, "Voir les espèces de cette aire"), " ",
    h("button", { type: "button", onclick: (e) => openEntity(a.id, e.target) }, "Fiche détaillée"));
}
async function goSpecies(filters) {   // ouvre l'onglet Espèces avec des filtres
  await loadMeta();
  $("#filters").reset();
  if (filters.area) $("#f-area").value = filters.area;
  showTab("especes");
}

/* ---------- 5. Explorateur SPARQL (requêtes préparées uniquement) ---------- */
async function loadSparql() {
  if (!state.queries) {
    const [q, c] = await Promise.all([api("/queries"), api("/inference/compare")]);
    state.queries = q.results; state.compare = Object.fromEntries(c.results.map((r) => [r.query, r]));
    const diff = (id) => Math.abs(state.compare[id].with_inference - state.compare[id].without_inference);
    const best = state.queries.reduce((a, b) => (diff(b.id) > diff(a.id) ? b : a)).id;
    $("#q-select").replaceChildren(...state.queries.map((q) => h("option", { value: q.id },
      `${q.id === best ? "★ " : ""}${q.title} (${state.compare[q.id].without_inference} → ${state.compare[q.id].with_inference})`)));
    showQuery(best);
    $("#q-select").value = best;
  }
}
function showQuery(id) {
  const q = state.queries.find((x) => x.id === id);
  state.selectedQuery = id;
  $("#q-info").replaceChildren(h("h3", {}, q.title), h("p", {}, h("strong", {}, "Question : "), q.question), h("p", { class: "muted" }, q.note));
  $("#q-text").textContent = q.text;
  $("#q-result").replaceChildren();
}
$("#q-select").addEventListener("change", (e) => showQuery(e.target.value));
$("#q-run").addEventListener("click", () => runQuery().catch(showError));
document.querySelectorAll("input[name=view]").forEach((r) => r.addEventListener("change", () => { if ($("#q-result").children.length) runQuery().catch(showError); }));
async function runQuery() {
  clearError();
  const view = $("input[name=view]:checked").value === "true";
  const d = await api(`/queries/${encodeURIComponent(state.selectedQuery)}/run`, {}, view);
  const fmt = (n) => (d.type === "ASK" ? (n ? "vrai" : "faux") : String(n));
  const unit = d.type === "CONSTRUCT" ? " triplets" : d.type === "ASK" ? "" : " résultats";
  $("#q-result").replaceChildren(
    h("div", { class: "countbox" }, "Sans inférence : ", h("strong", {}, fmt(d.counts.without_inference)), unit),
    h("div", { class: "countbox" }, "Avec inférence : ", h("strong", {}, fmt(d.counts.with_inference)), unit),
    h("div", { class: "table-wrap" }, h("table", {}, h("caption", {}, `Résultats affichés : ${modeText(view)} (${d.count} ligne${d.count > 1 ? "s" : ""})`),
      h("thead", {}, h("tr", {}, d.columns.map((c) => h("th", { scope: "col" }, c)))),
      h("tbody", {}, d.rows.length ? d.rows.map((r) => h("tr", {}, r.map((v) => h("td", {}, v))))
        : h("tr", {}, h("td", { colspan: d.columns.length }, "Aucun résultat : le graphe brut ne contient pas ces faits explicitement."))))));
}

/* ---------- 6. Inférence : règles + graphique sans / avec ---------- */
async function loadInference() {
  const [rules, cmp] = await Promise.all([api("/rules"), api("/inference/compare")]);
  $("#inf-summary").textContent = `Le graphe passe de ${rules.triples_raw} à ${rules.triples_inferred} triplets (+${rules.triples_inferred - rules.triples_raw}). Les 5 règles sont écrites à la main en SPARQL UPDATE.`;
  $("#rules").replaceChildren(...rules.results.map((r) => h("article", { class: "card" },
    h("h3", {}, r.name), h("p", {}, r.explanation),
    h("p", {}, h("strong", {}, "Exemple : "), h("code", {}, r.example.premise), " donne ", h("code", {}, r.example.conclusion)),
    h("p", {}, `${r.added_alone} triplets ajoutés (règle seule sur le graphe brut), ${r.added_in_chain} dans la chaîne complète.`),
    h("details", {}, h("summary", {}, `Voir les ${r.triples.length} triplets ajoutés`),
      h("ul", {}, r.triples.map((t) => h("li", {}, h("code", {}, `${t.s} ${t.p} ${t.o}`)))),
      h("p", { class: "muted" }, "Règle SPARQL : ", h("code", {}, r.sparql))))));
  const max = Math.max(...cmp.results.flatMap((r) => [r.without_inference, r.with_inference]), 1);
  $("#chart").replaceChildren(...cmp.results.map((r) => {
    const ask = /ASK/.test(r.title), fmt = (n) => (ask ? (n ? "vrai" : "faux") : String(n));
    const line = (cls, label, n) => h("div", { class: "barline" }, h("span", { class: "lbl" }, label),
      h("span", { class: "trk" }, h("span", { class: "bar " + cls, style: `width:${(85 * n) / max}%`, "aria-hidden": "true" }), h("strong", {}, fmt(n))));
    return h("div", { class: "barrow" }, h("div", { class: "t" }, r.title),
      line("sans", "sans", r.without_inference), line("avec", "avec", r.with_inference));
  }));
}

/* ---------- démarrage ---------- */
window.addEventListener("hashchange", () => { if (location.hash.slice(1) !== currentTab) showTab(location.hash.slice(1)); });   // liens directs #aires, #sparql…
showTab(location.hash.slice(1));
