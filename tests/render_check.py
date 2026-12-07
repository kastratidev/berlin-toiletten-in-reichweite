"""Rendert die Seite headless (lokale Datei, kein Netz) und prüft Grundfunktionen.

Aufruf: python -I tests/render_check.py [Screenshot-Ordner]
Prüft: keine JS-Fehler, keine externen Anfragen, Karte mit 542 Flächen,
Auswahl füllt die Details, Kennzahl-Wechsel färbt die Karte neu, Zoom,
Tastatur an Balken und Kurve, Tabellen vorhanden, kein waagrechter Überlauf,
helles und dunkles Farbschema bei 1280, 390 und 320 px.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
url = (ROOT / "site" / "index.html").as_uri()
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "_shots"
shots.mkdir(parents=True, exist_ok=True)
PLR = "07100101"  # Wittenbergplatz, Tempelhof-Schöneberg
fehler, extern = [], []
ok = True
with sync_playwright() as p:
    b = p.chromium.launch()
    for schema in ("light", "dark"):
        for breite in (1280, 390, 320):
            pg = b.new_page(viewport={"width": breite, "height": 900}, color_scheme=schema)
            pg.on("pageerror", lambda e: fehler.append(str(e)))
            pg.on("console", lambda m: fehler.append(m.text) if m.type == "error" else None)
            pg.on("request", lambda r: extern.append(r.url) if not r.url.startswith("file:") else None)
            pg.goto(url)
            pg.wait_for_timeout(400)
            n_plr = pg.locator("#karte path.plr").count()
            held = pg.locator("#held-wert").inner_text()
            pg.locator("#plr-wahl").focus()
            pg.keyboard.press("ArrowDown")
            pg.select_option("#plr-wahl", PLR)
            pg.wait_for_timeout(100)
            det = pg.locator("#details").inner_text()
            tabellen = pg.locator("table").count()
            # Kennzahl wechseln: Färbung und Top-10-Überschrift ändern sich
            klassen0 = pg.eval_on_selector_all("#karte path.plr", "els => els.map(e => e.getAttribute('class')).join('|')")
            top0 = pg.locator(".top10 h3").inner_text()
            pg.select_option("#kennzahl", "2")
            pg.wait_for_timeout(100)
            klassen1 = pg.eval_on_selector_all("#karte path.plr", "els => els.map(e => e.getAttribute('class')).join('|')")
            top1 = pg.locator(".top10 h3").inner_text()
            kennzahl_ok = klassen0 != klassen1 and top0 != top1 and "Wickeltisch" in pg.locator("#legende").inner_text()
            pg.select_option("#kennzahl", "0")
            # Ebenen: Spielplätze einblenden
            pg.locator("#ebene-spiel").check()
            spiel_sichtbar = pg.locator("g[data-ebene=spiel]").evaluate("g => g.style.display !== 'none'")
            n_spiel = pg.locator("#karte rect.m-spiel").count()
            vb0 = pg.locator("#karte svg").get_attribute("viewBox")
            pg.locator("#zoom").click()
            vb1 = pg.locator("#karte svg").get_attribute("viewBox")
            zoom_ok = vb0 != vb1
            pg.locator("#karte").screenshot(path=str(shots / f"karte-zoom-{schema}-{breite}.png"))
            pg.locator("#zoom").click()
            zoom_ok &= pg.locator("#karte svg").get_attribute("viewBox") == vb0
            # Tastatur: Balkenzeile fokussieren zeigt Tooltip; Kurve mit Pfeiltaste bedienen
            pg.locator("#bezirke-chart .zeile").first.focus()
            tip_balken = pg.locator("#tooltip").is_visible()
            pg.locator("#kurve svg").focus()
            pg.keyboard.press("ArrowRight")
            pg.keyboard.press("ArrowRight")
            tip_kurve = pg.locator("#tooltip").inner_text()
            status = pg.locator("#kurve [aria-live]").inner_text()
            tastatur_ok = tip_balken and "2 Standorte" in tip_kurve and status.startswith("2 neue Standorte") and "2 Umbauten" in status
            pg.keyboard.press("Escape")
            ueberlauf = pg.evaluate("document.documentElement.scrollWidth") - breite
            einzel = (n_plr == 542 and held not in ("…", "") and "Wittenbergplatz" in det and tabellen >= 6
                      and kennzahl_ok and spiel_sichtbar and n_spiel > 0 and zoom_ok and tastatur_ok and ueberlauf <= 0)
            ok &= einzel
            print(f"{schema}/{breite}: PLR={n_plr} held={held!r} tabellen={tabellen} details_ok={'Wittenbergplatz' in det} "
                  f"kennzahl_ok={kennzahl_ok} spiel={n_spiel}/{spiel_sichtbar} zoom_ok={zoom_ok} tastatur_ok={tastatur_ok} "
                  f"ueberlauf_px={ueberlauf} -> {'OK' if einzel else 'FEHLER'}")
            if breite == 1280 and schema == "light":
                pg.locator("#kurve").screenshot(path=str(shots / "kurve-tastatur.png"))
            pg.screenshot(path=str(shots / f"seite-{schema}-{breite}.png"), full_page=True)
            pg.close()
    b.close()
print("JS-Fehler:", fehler or "keine")
print("Externe Anfragen:", extern or "keine")
ok &= not fehler and not extern
print("ERGEBNIS:", "OK" if ok else "FEHLER")
sys.exit(0 if ok else 1)
