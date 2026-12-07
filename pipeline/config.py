"""Zentrale Einstellungen der Analyse "Toiletten in Reichweite?".

Alle Schwellenwerte stehen hier, damit sie in Code, Webseite und Methodik
identisch sind. Rohdaten liegen standardmaessig unter data/raw; ein anderer
Ordner kann ueber die Umgebungsvariable BT_RAW_DIR gesetzt werden.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.environ.get("BT_RAW_DIR", ROOT / "data" / "raw"))
SITE_DATA = ROOT / "site" / "data"

WFS_BASE = "https://gdi.berlin.de/services/wfs"
CRS = "EPSG:25833"  # ETRS89 / UTM Zone 33N, Meter

# Jeder Eintrag: WFS-Dienst, Layer, Dateiname, Datensatzseite auf daten.berlin.de, Lizenz, Quellenvermerk
LAYERS = [
    {
        "service": "toiletten",
        "layer": "toiletten",
        "file": "toiletten.geojson",
        "title": "Öffentliche Toiletten - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/offentliche-toiletten-wfs-ad2c0c24",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt Berlin",
    },
    {
        "service": "ua_einwohnerdichte_2025",
        "layer": "ua_einwohnerdichte_2025",
        "file": "ua_einwohnerdichte_2025.geojson",
        "title": "Einwohnerdichte 2025 (Umweltatlas) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/einwohnerdichte-2025-umweltatlas-wfs-b2654f6b",
        "license": "Creative Commons Namensnennung 3.0 Deutschland (CC BY 3.0 DE)",
        "credit": "Amt für Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas)",
    },
    {
        "service": "gruenanlagen",
        "layer": "spielplaetze",
        "file": "spielplaetze.geojson",
        "title": "Grünanlagenbestand Berlin (einschließlich der öffentlichen Spielplätze) - [WFS], Layer Spielplätze",
        "portal": "https://daten.berlin.de/datensaetze/grunanlagenbestand-berlin-einschliesslich-der-offentlichen-spielplatze-wfs-737fd0a4",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt Berlin, Grünflächeninformationssystem",
    },
    {
        "service": "gruenanlagen",
        "layer": "gruenanlagen",
        "file": "gruenanlagen.geojson",
        "title": "Grünanlagenbestand Berlin (einschließlich der öffentlichen Spielplätze) - [WFS], Layer Grünanlagen",
        "portal": "https://daten.berlin.de/datensaetze/grunanlagenbestand-berlin-einschliesslich-der-offentlichen-spielplatze-wfs-737fd0a4",
        "license": "Datenlizenz Deutschland - Zero - Version 2.0",
        "credit": "Senatsverwaltung für Mobilität, Verkehr, Klimaschutz und Umwelt Berlin, Grünflächeninformationssystem",
    },
    {
        "service": "lor_2021",
        "layer": "a_lor_plr_2021",
        "file": "a_lor_plr_2021.geojson",
        "title": "Lebensweltlich orientierte Räume (LOR) (01.01.2021) - [WFS]",
        "portal": "https://daten.berlin.de/datensaetze/lebensweltlich-orientierte-raume-lor-01-01-2021-wfs-34c86848",
        "license": "Creative Commons Namensnennung 3.0 Deutschland (CC BY 3.0 DE)",
        "credit": "Amt für Statistik Berlin-Brandenburg",
    },
]

# Erreichbarkeit (Luftlinie). 500 m entspricht dem maximalen Einzugsbereich,
# den der Umweltatlas fuer wohnungsnahe Gruenanlagen ansetzt; Vergleich mit 300 und 1.000 m.
RADIUS_M = 500
SENSITIVITAET_M = (300, 500, 1000)

# Gruenanlagen: ab dieser Groesse (Hektar) gilt eine Anlage als Ort fuer laengere Aufenthalte;
# "mit Toilette" heisst: Toilette in der Anlage oder hoechstens so weit vom Rand entfernt.
PARK_MIN_HA = 5
PARK_RAND_M = 100

# Altersgruppen der Einwohnerdichte 2025.
AGE_65_FIELDS = ("alter_65_u70", "alter_70_u75", "alter75_u80", "alter_80plus")
AGE_80_FIELDS = ("alter_80plus",)
AGE_U6_FIELDS = ("alter_u6",)

# Toiletten, die nicht fuer alle nutzbar sind: nur Urinal oder nur bei Veranstaltungen.
NICHT_FUER_ALLE_KATEGORIEN = ("Pissoir", "Veranstaltungstoilette")

# Vorschlaege: so viele Umbauten bestehender Anlagen bzw. neue Standorte werden gierig gewaehlt.
VORSCHLAEGE = 10
# Umbau kommt nur fuer Anlagen in oeffentlicher Verantwortung in Frage (nicht fuer Toiletten in
# Gaststaetten, Laeden oder Bahnhoefen, die nur mitbenutzt werden duerfen).
UMBAU_KATEGORIEN = ("Bestand im ToiV", "Park oder autarke", "Sanitärcontainer", "öffentliches Gebäude",
                    "Friedhof", "Forsten", "im Straßenland", "Im Straßenland")

# Kartenvereinfachung fuer die Webseite (Meter) und Massstab fuer SVG.
SIMPLIFY_PLR_M = 20
SIMPLIFY_BEZ_M = 40
SVG_SCALE_M = 10  # 1 SVG-Einheit = 10 m
