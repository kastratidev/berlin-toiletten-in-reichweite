# Toiletten in Reichweite?

Öffentliche Toiletten, Barrierefreiheit und Wickeltische in Berlins Kiezen:
eine Datenstory mit offenen Daten des Landes Berlin, Beitrag zum
Open-Data-Ideenwettbewerb Berlin 2026/27.

**Webseite:** https://kastratidev.github.io/berlin-toiletten-in-reichweite/

Die Webseite in `site/` zeigt,

- wie viele Menschen ab 65 keine barrierefreie öffentliche Toilette in 500 m
  Luftlinie haben, wie viele Kinder unter 6 keine Toilette mit Wickeltisch
  (Berlin gesamt, je Bezirk, je Planungsraum),
- welche Spielplätze und großen Grünanlagen keine Toilette in der Nähe haben,
- ob der Umbau bestehender, nicht barrierefreier Anlagen oder neue Standorte
  mehr ältere Menschen erreichen (je zehn Vorschläge),
- wie viele Toiletten rund um die Uhr offen und kostenlos sind.

Die Seite ist statisch (HTML, CSS, JavaScript ohne Bibliotheken, ohne Tracking,
ohne externe Anfragen) und funktioniert auch direkt aus dem Dateisystem.

## Daten

| Datensatz | Herausgeber | Lizenz | Dienst |
|---|---|---|---|
| Öffentliche Toiletten | Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt | DL-DE Zero 2.0 | `gdi.berlin.de/services/wfs/toiletten` |
| Einwohnerdichte 2025 (Umweltatlas) | Amt für Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas) | CC BY 3.0 DE | `gdi.berlin.de/services/wfs/ua_einwohnerdichte_2025` |
| Grünanlagenbestand Berlin (einschließlich der öffentlichen Spielplätze), Layer `spielplaetze` und `gruenanlagen` | Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt, Grünflächeninformationssystem | DL-DE Zero 2.0 | `gdi.berlin.de/services/wfs/gruenanlagen` |
| LOR-Planungsräume 2021 | Amt für Statistik Berlin-Brandenburg | CC BY 3.0 DE | `gdi.berlin.de/services/wfs/lor_2021` |

Links zu den Datensatzseiten stehen in `pipeline/config.py`,
`einreichung/datensaetze.md` und auf der Webseite.

## Methode in Kürze

1. Jeder bewohnte Block der Einwohnerdichte 2025 wird durch einen Punkt im
   Block vertreten.
2. Toiletten werden nach Merkmalen getrennt: für alle nutzbar (ohne reine
   Pissoirs und Veranstaltungstoiletten), barrierefrei nach DIN 18040-1, mit
   Wickeltisch (ohne Raucherlokale), rund um die Uhr, kostenlos.
3. Luftlinie vom Block zur nächsten passenden Toilette, Grenze 500 m;
   Vergleich mit 300 und 1.000 m. Menschen ab 65 dienen als Näherung für
   Menschen, die auf Barrierefreiheit angewiesen sind, Kinder unter 6 für
   Familien mit Wickelkindern.
4. Spielplätze: Abstand der Fläche zur nächsten Toilette. Grünanlagen ab 5 ha:
   versorgt, wenn eine Toilette in der Anlage oder höchstens 100 m vom Rand liegt.
5. Summen je Planungsraum und Bezirk.
6. Vorschläge: gieriges Maximum-Coverage-Verfahren über die Menschen ab 65
   ohne barrierefreie Toilette, einmal mit den nicht barrierefreien Anlagen in
   öffentlicher Verantwortung als Kandidaten (Umbau), einmal mit allen
   Wohnblöcken (Neubau), je zehn Runden.

Alle Schwellenwerte stehen in `pipeline/config.py`. Grenzen der Auswertung
(Luftlinie statt Fußweg, ein Punkt je Block, Altersgruppen als Näherung,
Vollständigkeit des Toiletten-Datensatzes) stehen auf der Webseite im
Abschnitt „Daten und Methode“.

## Nachrechnen

Voraussetzung: Python 3.11 mit `numpy`, `scipy`, `shapely`; für Tests `pytest`,
für den Darstellungstest `playwright` mit Chromium.

```bash
python -I pipeline/fetch.py      # lädt die fünf Ebenen (ca. 60 MB) nach data/raw
python -I pipeline/analyse.py    # schreibt site/data/*.csv, *.geojson, daten.js
python -I einreichung/texte.py   # erzeugt die Formulartexte aus den Ergebnissen
python -I -m pytest -q tests     # Tests der Auswertung und der Ausgaben
python -I tests/render_check.py  # rendert die Seite headless (Desktop, Mobil, dunkel)
```

Ein anderer Ordner für die Rohdaten lässt sich mit der Umgebungsvariable
`BT_RAW_DIR` setzen. `data/raw/MANIFEST.json` hält Abrufzeit, URL und SHA-256
jeder Datei fest.

## Ordner

- `pipeline/` Abruf (`fetch.py`), Auswertung (`analyse.py`), Geometrie und
  Betriebszeiten (`geo.py`), Einstellungen (`config.py`)
- `site/` die Webseite, `site/data/` die Ergebnisse als CSV, GeoJSON und JS
- `tests/` Tests (`test_pipeline.py`) und Darstellungsprüfung (`render_check.py`)
- `einreichung/` Texte für das Einreichungsformular (`texte.py` erzeugt sie aus
  den Ergebnissen), Datensatzliste und Vorschaubild

## Einsatz von KI

Bei diesem Projekt wurde generative KI eingesetzt: Claude (Anthropic) für die
Recherche der Datensätze, den Programmcode der Auswertung und der Webseite,
Textentwürfe, Testfälle und Prüfungen. Alle Zahlen entstehen im
Auswertungsskript und lassen sich mit diesem Quellcode nachrechnen.

## Lizenzen

- Programmcode: MIT (`LICENSE`)
- Texte, Grafiken, abgeleitete Daten: CC BY 4.0 (`LICENSE-INHALTE.md`)
- Ausgangsdaten: Lizenzen der Herausgeber (Tabelle oben)
