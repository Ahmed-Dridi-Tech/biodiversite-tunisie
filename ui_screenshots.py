"""Test réel de l'interface avec un navigateur sans fenêtre (Playwright + Edge/Chrome installé).
Prérequis : le serveur tourne (python app.py) et `pip install playwright`.
Lancer : python ui_screenshots.py   -> docs/screens/*.png ; affiche les erreurs console / réseau / débordements."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5000"
OUT = Path(__file__).parent / "docs" / "screens"
OUT.mkdir(parents=True, exist_ok=True)
VIEWPORTS = {"desktop": {"width": 1280, "height": 900}, "phone": {"width": 390, "height": 844}}
problems = []


def shot(page, vp, name, full=True):
    page.wait_for_timeout(250)
    page.screenshot(path=str(OUT / f"{vp}-{name}.png"), full_page=full)
    over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if over > 1:
        problems.append(f"{vp}/{name}: débordement horizontal de {over}px")
    print("capture", vp, name)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge", headless=True)
    for vp, size in VIEWPORTS.items():
        ctx = browser.new_context(viewport=size, locale="fr-FR")
        page = ctx.new_page()
        page.on("console", lambda m, vp=vp: problems.append(f"{vp} console {m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e, vp=vp: problems.append(f"{vp} pageerror: {e}"))
        page.on("request", lambda r, vp=vp: problems.append(f"{vp} requête externe: {r.url}") if not r.url.startswith(URL) else None)
        page.on("response", lambda r, vp=vp: problems.append(f"{vp} HTTP {r.status}: {r.url}") if r.status >= 400 else None)

        # 1. Espèces, inférence activée puis désactivée
        page.goto(URL + "/#especes"); page.wait_for_selector("#cards .card")
        shot(page, vp, "1-especes-on")
        page.select_option("#f-group", "Animal"); page.wait_for_function("document.querySelector('#count').textContent.includes('15 avec')")
        shot(page, vp, "2-animaux-on")
        page.click(".switch"); page.wait_for_function("document.querySelector('#count').textContent.includes('0 espèce')")
        shot(page, vp, "3-animaux-off")
        # 2. Fiche : inférence réactivée, recherche d'« Addax », ouverture du panneau
        page.click(".switch"); page.select_option("#f-group", ""); page.fill("#f-q", "addax"); page.wait_for_selector("#cards .card")
        page.click("#cards .card h3 button"); page.wait_for_selector("#panel:not([hidden]) .org-inferred")
        shot(page, vp, "4-fiche-addax", full=False)
        page.evaluate("document.querySelector('#panel').scrollTop = 9999")
        shot(page, vp, "4b-fiche-inferes", full=False)
        page.keyboard.press("Escape")
        # 3. Aires : carte, clic sur un marqueur, puis mode sans inférence
        page.click("#t-aires"); page.wait_for_selector("#map .mk")
        page.click("#map .mk[aria-label^=\"Parc national de l'Ichkeul\"] circle")
        shot(page, vp, "5-aires-on")
        page.click(".switch"); page.wait_for_selector("#areas-msg .empty")
        shot(page, vp, "6-aires-off")
        page.click(".switch")
        # 4. Explorateur SPARQL : requête qui change le plus, sans puis avec inférence
        page.click("#t-sparql"); page.wait_for_selector("#q-text:not(:empty)")
        page.click("#q-run"); page.wait_for_selector("#q-result table")
        shot(page, vp, "7-sparql-on")
        page.check("input[name=view][value=false]"); page.wait_for_selector("#q-result caption:has-text('sans inférence')")
        shot(page, vp, "8-sparql-off")
        # 5. Inférence : règles + graphique
        page.click("#t-inference"); page.wait_for_selector(".barrow")
        shot(page, vp, "9-inference")
        # 6. Clavier : l'interrupteur doit avoir un focus visible
        page.goto(URL + "/#especes"); page.wait_for_selector("#cards .card"); page.keyboard.press("Tab"); page.keyboard.press("Tab")
        shot(page, vp, "10-focus-clavier", full=False)
        ctx.close()
    # Page d'erreur API vue dans le navigateur
    page = browser.new_context(viewport=VIEWPORTS["desktop"]).new_page()
    page.goto(URL + "/api/entities/Atlantide")
    page.screenshot(path=str(OUT / "desktop-11-erreur-404.png"))
    browser.close()

# Les 404 de la page d'erreur attendue ne comptent pas comme problème
problems = [x for x in problems if "Atlantide" not in x]
print("\nPROBLÈMES :" if problems else "\nAucun problème (console, réseau, débordement).")
for x in problems:
    print(" -", x)
sys.exit(1 if problems else 0)
