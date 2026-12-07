"""Erzeugt die Einreichungstexte aus den aktuellen Ergebnissen (site/data/daten.js).

Aufruf: python -I einreichung/texte.py
Schreibt kurzbeschreibung.txt, methodik.txt, ki.txt und feedback_*.txt in
diesen Ordner. So bleiben die Zahlen im Formular und auf der Webseite gleich,
auch wenn die Daten vor der Einreichung neu abgerufen werden.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
DATEN = HIER.parent / "site" / "data" / "daten.js"
MAX_KURZ = 1500


def lade() -> dict:
    raw = DATEN.read_text(encoding="utf-8")
    return json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))


def n(v: float) -> str:
    return f"{round(v):,}".replace(",", ".")


def pct(v: float) -> str:
    return f"{round(v * 100)} %"


def texte(d: dict) -> dict[str, str]:
    s, p = d["summen"], d["parameter"]
    r = p["radius_m"]
    bz = sorted((b for b in d["bezirke"] if b["anteil_ab65_mit_bf"] is not None), key=lambda b: b["anteil_ab65_mit_bf"])
    schlecht, gut = bz[0], bz[-1]
    u, nb = d["umbau"][-1], d["neubau"][-1]
    kurz = (
        "„Toiletten in Reichweite?“ zeigt, wo in Berlin ältere Menschen, Menschen, die auf Barrierefreiheit angewiesen sind, "
        "und Familien mit kleinen Kindern weit zur nächsten öffentlichen Toilette laufen müssen. Die Datenstory verknüpft vier offene "
        f"Datensätze: die {s['toiletten_gesamt']} öffentlichen Toiletten mit Angaben zu Barrierefreiheit, Wickeltisch, Betriebszeit und Entgelt, "
        f"Einwohner mit Altersgruppen je Wohnblock (Einwohnerdichte 2025), den Grünanlagenbestand mit {n(s['spielplaetze'])} Spielplätzen "
        "und die Planungsräume (LOR 2021). "
        f"Ergebnis: {n(s['ab65_ohne_bf'])} Menschen ab 65 ({pct(s['anteil_ab65_ohne_bf'])}) haben keine barrierefreie öffentliche Toilette "
        f"in {r} m Luftlinie; in {schlecht['bezirk']} haben nur {pct(schlecht['anteil_ab65_mit_bf'])} der Älteren eine, in {gut['bezirk']} "
        f"{pct(gut['anteil_ab65_mit_bf'])}. {n(s['unter6_ohne_wickeltisch'])} Kinder unter 6 haben keine Toilette mit Wickeltisch in {r} m, "
        f"{n(s['spielplaetze_ohne_toilette'])} Spielplätze keine Toilette in {r} m. Eine interaktive Karte zeigt drei Kennzahlen für alle "
        "542 Planungsräume, jeder Kiez lässt sich per Auswahlliste abrufen. Ein nachvollziehbares Verfahren vergleicht zwei Wege: "
        f"{len(d['umbau'])} Umbauten bestehender Anlagen erreichen {n(u['kumuliert'])} ältere Menschen neu, {len(d['neubau'])} neue Standorte "
        f"{n(nb['kumuliert'])}. Für Senatsverwaltung, Bezirksämter, Seniorenvertretungen, Behindertenbeauftragte und Familien. "
        "Zahlen, CSV-Dateien und Quellcode sind offen und reproduzierbar."
    )
    methodik = (
        "1. Daten: Abruf von vier Datensätzen (fünf Ebenen) über die offenen WFS-Dienste von gdi.berlin.de (GeoJSON, EPSG:25833); "
        "Abrufzeit und SHA-256 je Datei werden protokolliert.\n"
        f"2. Für jeden bewohnten Block der Einwohnerdichte 2025 ({n(s['bloecke_bewohnt'])} Blöcke, {n(s['einwohner'])} Einwohner, "
        "mit Altersgruppen) wird ein Punkt innerhalb des Blocks gebildet (shapely representative_point).\n"
        "3. Toiletten nach Merkmalen getrennt: für alle nutzbar (ohne reine Pissoirs und Veranstaltungstoiletten), barrierefrei nach "
        "DIN 18040-1 (Feld barrierefrei = ja), mit Wickeltisch (ohne Raucherlokale, Zutritt ab 18), rund um die Uhr (Betriebszeit beginnt mit 24h), "
        "kostenlos (Nutzungsentgelt 0).\n"
        f"4. Luftlinie (KD-Baum, scipy) vom Block zur nächsten passenden Toilette; Grenze {r} m (größter Einzugsbereich wohnungsnaher "
        "Grünanlagen im Umweltatlas), Vergleichsrechnung mit 300 und 1.000 m. Ältere Menschen ab 65 dienen als Näherung für Menschen, die auf "
        "Barrierefreiheit angewiesen sind, Kinder unter 6 für Familien mit Wickelkindern.\n"
        f"5. Spielplätze und Grünanlagen: Abstand der Fläche zur nächsten Toilette (shapely STRtree); Grünanlagen ab {p['park_min_ha']} ha "
        f"gelten als versorgt, wenn eine Toilette in der Anlage oder höchstens {p['park_rand_m']} m vom Rand liegt.\n"
        "6. Summen je Planungsraum (LOR 2021) und Bezirk.\n"
        f"7. Vorschläge: gieriges Maximum-Coverage-Verfahren über die Menschen ab 65 ohne barrierefreie Toilette in {r} m, einmal mit "
        f"den {s['umbau_kandidaten']} nicht barrierefreien Anlagen in öffentlicher Verantwortung als Kandidaten (Umbau), einmal mit allen "
        f"Wohnblöcken (Neubau), je {p['vorschlaege']} Runden.\n"
        "8. Darstellung: statische Webseite (HTML, CSS, JavaScript ohne externe Bibliotheken, ohne Tracking), SVG-Karte mit drei Kennzahlen, "
        "Tabellen als Alternative zu allen Grafiken, Tastaturbedienung, helles und dunkles Farbschema mit nachgerechneten Kontrasten.\n"
        "Werkzeuge: Python 3.11 mit numpy, scipy, shapely; pytest für Tests der Auswertung; Playwright für automatische "
        "Darstellungstests (Desktop, Mobil, Dunkelmodus).\n"
        "Generative KI: Claude (Anthropic) für Recherche der Datensätze, Programmcode, Textentwürfe, Testfälle und Prüfungen; "
        "alle Zahlen entstehen im offenen Skript, die Verantwortung für Inhalt und Richtigkeit liegt beim Autor.\n"
        "Grenzen: Luftlinie statt Fußweg, ein Punkt je Block, Altersgruppen als Näherung, Toiletten nur so vollständig wie der Datensatz.\n"
        "Aufbereitungsskripte: https://github.com/kastratidev/berlin-toiletten-in-reichweite (Ordner pipeline, Anleitung im README)."
    )
    ki = (
        "Claude (Anthropic): Recherche der passenden Datensätze, Programmcode für Auswertung und Webseite, Textentwürfe, "
        "Testfälle und Prüfungen. Alle Zahlen entstehen im offenen Auswertungsskript und lassen sich mit dem Quellcode nachrechnen."
    )
    fb_qualitaet = (
        f"Öffentliche Toiletten: Betriebszeiten als Freitext mit {s['oeffnung_schreibweisen']} verschiedenen Schreibweisen "
        "(z. B. „24h“, „Mo-Sa: 10-19 Uhr“, „Öffnungszeiten Pächter“), bei "
        f"{[o['anzahl'] for o in d['oeffnung'] if o['klasse'] == 'keine Angabe'][0]} Anlagen leer. Bei den für alle nutzbaren Anlagen fehlt die "
        f"Angabe zur Barrierefreiheit {s['barrierefrei_unbekannt']}-mal, „barrierearm“ {s['barrierearm_unbekannt']}-mal, Wickeltisch "
        f"{s['wickeltisch_unbekannt']}-mal, Nutzungsentgelt {s['entgelt_unbekannt']}-mal. Kategorie uneinheitlich geschrieben "
        "(„im Straßenland“ und „Im Straßenland“), die Abkürzung „Bestand im ToiV“ wird nicht erklärt. Kein Datum der letzten Prüfung je Anlage; "
        "das Feld standort mischt Adresse und Lagebeschreibung.\n"
        f"Grünanlagenbestand: Leere Werte stehen als Leerzeichen statt leer (z. B. baujahr bei {n(s['gruen_baujahr_leerzeichen'])} "
        f"von {n(s['gruenanlagen'])} Grünanlagen). Anlagen mit eigener Verwaltung oder Eintritt (z. B. Botanischer Garten, Pfaueninsel) "
        "stehen im Bestand, ihre Toiletten aber nicht im Toiletten-Datensatz.\n"
        "Einwohnerdichte 2025 und LOR: Keine Auffälligkeiten."
    )
    fb_fehlend = (
        "Ein Merkmal für den Zugang mit Euroschlüssel; öffentlich nutzbare Toiletten in Bahnhöfen, Einkaufszentren und Einrichtungen mit Eintritt; "
        "im Grünanlagenbestand ein Feld „Toilette in der Anlage“; je Block oder Planungsraum Kinder unter 3 Jahren (Wickelalter) und "
        "Menschen mit Schwerbehinderung, damit der Bedarf nicht über das Alter geschätzt werden muss."
    )
    fb_wuensche = (
        "Betriebszeiten maschinenlesbar, etwa im Format opening_hours von OpenStreetMap; ein Statusfeld für Störungen und "
        "Schließungen (z. B. Winterschließung) mit Datum; eine dauerhafte ID je Anlage, die auch die App „Berliner Toilette“ nutzt; "
        "Aktualisierung öfter als einmal im Jahr."
    )
    return {"kurzbeschreibung": kurz, "methodik": methodik, "ki": ki, "feedback_qualitaet": fb_qualitaet,
            "feedback_fehlend": fb_fehlend, "feedback_wuensche": fb_wuensche}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t = texte(lade())
    if len(t["kurzbeschreibung"]) > MAX_KURZ:
        raise SystemExit(f"Kurzbeschreibung zu lang: {len(t['kurzbeschreibung'])} Zeichen")
    for name, text in t.items():
        if "—" in text or "–" in text:
            raise SystemExit(f"Gedankenstrich in {name}")
        (HIER / f"{name}.txt").write_text(text + "\n", encoding="utf-8")
        print(f"{name}.txt: {len(text)} Zeichen")


if __name__ == "__main__":
    main()
