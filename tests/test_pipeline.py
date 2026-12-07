"""Tests für Auswertung, Ausgaben und Einreichungstexte.

Aufruf: python -I -m pytest -q tests
Die Tests brauchen keine Rohdaten und kein Netz: Sie prüfen die reinen
Funktionen mit kleinen Beispielen und die erzeugten Dateien in site/data.
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import analyse  # noqa: E402
import config  # noqa: E402
import geo  # noqa: E402

SITE = ROOT / "site"
DATA = SITE / "data"
EIN = ROOT / "einreichung"


@pytest.fixture(scope="module")
def d() -> dict:
    raw = (DATA / "daten.js").read_text(encoding="utf-8")
    assert raw.startswith("window.BT_DATA = ")
    return json.loads(raw[raw.index("=") + 1:].strip().rstrip(";"))


def lies_csv(name: str) -> list[dict]:
    with open(DATA / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ------------------------------------------------------------ Geometrie

@pytest.mark.parametrize("lat,lon", [(52.5163, 13.3777), (52.3400, 13.0900), (52.6700, 13.7600), (48.2082, 16.3738)])
def test_utm_hin_und_zurueck(lat, lon):
    x, y = geo.wgs84_to_utm33(lat, lon)
    lat2, lon2 = geo.utm33_to_wgs84(x, y)
    assert abs(lat - lat2) < 1e-7 and abs(lon - lon2) < 1e-7


def _krueger(lat: float, lon: float) -> tuple[float, float]:
    """Unabhängige Referenz: Krüger-Reihe (4. Ordnung in n), GRS80, UTM-Zone 33."""
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - 2 / 3 * n ** 2 + 5 / 16 * n ** 3 + 41 / 180 * n ** 4,
          13 / 48 * n ** 2 - 3 / 5 * n ** 3 + 557 / 1440 * n ** 4,
          61 / 240 * n ** 3 - 103 / 140 * n ** 4,
          49561 / 161280 * n ** 4]
    phi, dl = math.radians(lat), math.radians(lon - 15)
    c = 2 * math.sqrt(n) / (1 + n)
    t = math.sinh(math.atanh(math.sin(phi)) - c * math.atanh(c * math.sin(phi)))
    xi, eta = math.atan(t / math.cos(dl)), math.atanh(math.sin(dl) / math.sqrt(1 + t * t))
    e = eta + sum(al[j] * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j in range(4))
    nn = xi + sum(al[j] * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j in range(4))
    return 500000 + k0 * A * e, k0 * A * nn


@pytest.mark.parametrize("lat,lon", [(52.516275, 13.377704), (52.4, 13.1), (52.65, 13.7)])
def test_utm_gegen_unabhaengige_formel(lat, lon):
    x, y = geo.wgs84_to_utm33(lat, lon)
    xr, yr = _krueger(lat, lon)
    assert abs(x - xr) < 0.05 and abs(y - yr) < 0.05


def test_svg_pfad_quadrat_mit_loch():
    f = geo.Frame(0, 1000, 10)
    p = Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)], [[(400, 400), (600, 400), (600, 600), (400, 600)]])
    s = geo.svg_path(p, f)
    assert s.count("M") == 2 and s.count("z") == 2


def test_naechste_distanz():
    dd = analyse.nearest_distance(np.array([[0, 0], [300, 400]], float), np.array([[0, 0]], float))
    assert np.allclose(dd, [0, 500])


def test_flaechenabstand_innen_null_aussen_kante():
    quadrat = Polygon([(0, 0), (100, 0), (100, 100), (0, 100)])
    weit = Polygon([(1000, 0), (1100, 0), (1100, 100), (1000, 100)])
    ziele = np.array([[50, 50], [400, 50]], float)
    dd = analyse.polygon_distance([quadrat, weit], ziele)
    assert dd[0] == 0, "Toilette in der Fläche: Abstand 0"
    assert abs(dd[1] - 600) < 1e-9, "Abstand zur Kante, nicht zum Mittelpunkt"


# ------------------------------------------------------------ Betriebszeiten und Merkmale

@pytest.mark.parametrize("text,erwartet", [
    ("24h", "rund um die Uhr"),
    ("24h\n Winterschließzeit bei Temperaturen unter 4 bis 5 Grad Minus", "rund um die Uhr"),
    ("24 h", "rund um die Uhr"),
    ("Mo-Sa 07:00-22:00\nSo 10:00-22:00", "zu bestimmten Zeiten"),
    ("April-Oktober", "zu bestimmten Zeiten"),
    ("Mit Schlüssel während Trauerfeiern", "nur zu Anlässen"),
    ("bei Veranstaltungen (Termine werden über Website abgerufen)", "nur zu Anlässen"),
    (None, "keine Angabe"),
    ("   ", "keine Angabe"),
])
def test_oeffnung_klasse(text, erwartet):
    assert geo.oeffnung_klasse(text) == erwartet


def _toilette(**p):
    basis = {"kategorie": "Berliner", "modelltyp": "BT mit 1 Platz", "raucherlokal": "nein", "barrierefrei": "ja",
             "oeffnungszeiten": "24h", "nutzungsentgelt": 0.5, "wickeltisch": "nein"}
    basis.update(p)
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": basis}


def test_toiletten_merkmale():
    T = analyse.toilets([
        _toilette(),
        _toilette(kategorie="Pissoir", modelltyp="Pissoir"),
        _toilette(kategorie="Veranstaltungstoilette"),
        _toilette(kategorie="Kooperationstoilette", raucherlokal="ja", wickeltisch="ja", nutzungsentgelt=0),
        _toilette(barrierefrei=None, oeffnungszeiten="Mo-Fr 8-18 Uhr", nutzungsentgelt=None, wickeltisch=None),
    ])
    assert T["fuer_alle"].tolist() == [True, False, False, True, True]
    assert T["kindgerecht"].tolist() == [True, False, False, False, True]
    assert T["barrierefrei"].tolist() == [True, False, False, True, False]
    assert T["bf"].tolist()[4] == "unbekannt"
    assert T["rund_um_die_uhr"].tolist() == [True, False, False, True, False]
    assert T["kostenlos"].tolist() == [False, False, False, True, False]
    assert T["wickeltisch"].tolist() == [False, False, False, False, False], "Raucherlokal zählt nicht für Familien"
    assert T["entgelt_unbekannt"].tolist()[4] and T["wickeltisch_unbekannt"].tolist()[4]


# ------------------------------------------------------------ Gierige Standortwahl

def test_greedy_gewinne_fallen_und_summe_stimmt():
    rng = np.random.default_rng(7)
    demand = rng.uniform(0, 5000, size=(400, 2))
    w = rng.integers(1, 50, size=400)
    cand = rng.uniform(0, 5000, size=(120, 2))
    picks = analyse.greedy_sites(cand, demand, w, 500, 10)
    gains = [p["gain"] for p in picks]
    assert gains == sorted(gains, reverse=True)
    gedeckt = set()
    for p in picks:
        neu = set(int(i) for i in p["newly"])
        assert not (neu & gedeckt), "ein Nachfragepunkt darf nur einmal zählen"
        gedeckt |= neu
        assert p["gain"] == int(w[list(neu)].sum())
    gewaehlt = cand[[p["cand"] for p in picks]]
    dist = np.sqrt(((demand[:, None, :] - gewaehlt[None, :, :]) ** 2).sum(-1)).min(1)
    assert sum(gains) == int(w[dist <= 500].sum())


def test_greedy_kandidaten_ohne_bedarf():
    """Kandidaten ohne Nachfrage im Radius (auch am Ende der Liste) dürfen die Auswahl nicht stören."""
    demand = np.array([[0, 0], [10, 0]], float)
    w = np.array([3, 4])
    for cand in (np.array([[0, 0], [5000, 5000]], float), np.array([[5000, 5000], [0, 0]], float),
                 np.array([[9000, 0], [0, 0], [5000, 5000]], float)):
        picks = analyse.greedy_sites(cand, demand, w, 500, 3)
        assert len(picks) == 1 and picks[0]["gain"] == 7
        assert np.allclose(cand[picks[0]["cand"]], [0, 0])
    assert analyse.greedy_sites(np.array([[5000, 5000]], float), demand, w, 500, 2) == []


def test_greedy_erster_ist_optimal():
    demand = np.array([[0, 0], [10, 0], [2000, 0]], float)
    w = np.array([5, 5, 7])
    cand = np.array([[5, 0], [2000, 0]], float)
    picks = analyse.greedy_sites(cand, demand, w, 500, 2)
    assert picks[0]["cand"] == 0 and picks[0]["gain"] == 10 and picks[1]["gain"] == 7


# ------------------------------------------------------------ Plausibilität der Ergebnisse

def test_summen_plausibel(d):
    s = d["summen"]
    assert 3_700_000 < s["einwohner"] < 4_100_000
    assert 0.15 < s["ab65"] / s["einwohner"] < 0.25
    assert s["ab80_ohne_bf"] <= s["ab65_ohne_bf"] <= s["ab65_ohne_bf24"] <= s["ab65"]
    assert s["ab65_ohne_toilette"] <= s["ab65_ohne_bf"], "wer keine Toilette hat, hat auch keine barrierefreie"
    assert s["unter6_ohne_toilette"] <= s["unter6_ohne_wickeltisch"] <= s["unter6"]
    assert s["toiletten_fuer_alle"] + s["toiletten_pissoir"] + s["toiletten_veranstaltung"] == s["toiletten_gesamt"]
    assert s["barrierefrei"] + s["barrierefrei_nein"] + s["barrierefrei_teil"] + s["barrierefrei_unbekannt"] == s["toiletten_fuer_alle"]
    assert s["bf_24h_kostenlos"] <= min(s["barrierefrei"], s["rund_um_die_uhr"], s["kostenlos"])
    assert s["spielplaetze_ohne_toilette"] <= s["spielplaetze"]
    assert s["parks_ohne_toilette"] <= s["parks_gross"] and s["parks_ohne_toilette_ha"] <= s["parks_gross_ha"]
    assert abs(s["anteil_ab65_ohne_bf"] - s["ab65_ohne_bf"] / s["ab65"]) < 1e-12


def test_oeffnungsklassen_vollstaendig(d):
    assert sum(o["anzahl"] for o in d["oeffnung"]) == d["summen"]["toiletten_fuer_alle"]
    assert [o for o in d["oeffnung"] if o["klasse"] == "rund um die Uhr"][0]["anzahl"] == d["summen"]["rund_um_die_uhr"]


def test_sensitivitaet_monoton(d):
    reihen = sorted(d["sensitivitaet"], key=lambda r: r["radius_m"])
    for feld in ("ab65_ohne_bf", "ab65_ohne_toilette", "unter6_ohne_wickeltisch", "spielplaetze_ohne"):
        werte = [r[feld] for r in reihen]
        assert werte == sorted(werte, reverse=True), feld
    mitte = [r for r in reihen if r["radius_m"] == config.RADIUS_M][0]
    s = d["summen"]
    assert mitte["ab65_ohne_bf"] == s["ab65_ohne_bf"] and mitte["spielplaetze_ohne"] == s["spielplaetze_ohne_toilette"]


def test_planungsraeume_vollstaendig(d):
    p, s = d["planungsraeume"], d["summen"]
    assert len(p) == 542 and len({r["id"] for r in p}) == 542
    assert sum(r["einwohner"] for r in p) == s["einwohner"], "jeder Block genau einem Planungsraum zugeordnet"
    assert sum(r["luecke65_bf"] for r in p) == s["ab65_ohne_bf"]
    assert sum(r["luecke65_alle"] for r in p) == s["ab65_ohne_toilette"]
    assert sum(r["lueckeu6_wt"] for r in p) == s["unter6_ohne_wickeltisch"]
    assert sum(r["toiletten"] for r in p) == s["toiletten_fuer_alle"]
    assert sum(r["toiletten_bf"] for r in p) == s["barrierefrei"]
    assert sum(r["spielplaetze"] for r in p) == s["spielplaetze"]
    assert sum(r["spielplaetze_ohne"] for r in p) == s["spielplaetze_ohne_toilette"]
    for r in p:
        assert r["luecke65_alle"] <= r["luecke65_bf"] <= r["ab65"]


def test_bezirke_summen(d):
    b = d["bezirke"]
    assert len(b) == 12
    assert sum(x["luecke65_bf"] for x in b) == d["summen"]["ab65_ohne_bf"]
    assert sum(x["toiletten"] for x in b) == d["summen"]["toiletten_fuer_alle"]
    for x in b:
        assert 0 <= x["anteil_ab65_mit_bf"] <= 1
        assert abs(x["toiletten_je_10000"] - x["toiletten"] / x["einwohner"] * 1e4) < 0.01


@pytest.mark.parametrize("art", ["umbau", "neubau"])
def test_vorschlaege_kumuliert(d, art):
    v = d[art]
    assert len(v) == config.VORSCHLAEGE
    kum, vorher = 0, None
    for i, x in enumerate(v, start=1):
        kum += x["neu_ab65"]
        assert x["rang"] == i and x["kumuliert"] == kum and x["art"] == art
        assert x["neu_ab80"] <= x["neu_ab65"]
        assert x["abstand_heute_m"] > config.RADIUS_M or art == "umbau"
        assert vorher is None or x["neu_ab65"] <= vorher, "Zugewinne fallen"
        vorher = x["neu_ab65"]
        assert 52.33 < x["lat"] < 52.68 and 13.08 < x["lon"] < 13.77
        lat, lon = geo.utm33_to_wgs84(x["x"], x["y"])
        assert abs(lat - x["lat"]) < 1e-5 and abs(lon - x["lon"]) < 1e-5
    assert v[-1]["kumuliert"] <= d["summen"]["ab65_ohne_bf"]


def test_umbau_nur_oeffentliche_nicht_barrierefreie(d):
    for x in d["umbau"]:
        assert x["kategorie"] in config.UMBAU_KATEGORIEN
        assert x["standort"]
    assert d["summen"]["umbau_kandidaten"] <= d["summen"]["barrierefrei_nein"]


# ------------------------------------------------------------ Ausgabedateien stimmen überein

def test_csv_gleich_daten_js(d):
    p = {r["id"]: r for r in lies_csv("planungsraeume.csv")}
    assert len(p) == 542
    for r in d["planungsraeume"]:
        c = p[r["id"]]
        assert int(c["luecke65_bf"]) == r["luecke65_bf"] and int(c["einwohner"]) == r["einwohner"]
    v = lies_csv("vorschlaege.csv")
    assert [int(x["neu_ab65"]) for x in v] == [x["neu_ab65"] for x in d["umbau"] + d["neubau"]]
    b = lies_csv("bezirke.csv")
    assert sum(int(x["luecke65_bf"]) for x in b) == d["summen"]["ab65_ohne_bf"]
    sp = lies_csv("spielplaetze.csv")
    assert len(sp) == d["summen"]["spielplaetze"]
    assert sum(1 for x in sp if x["ohne_toilette"] == "True") == d["summen"]["spielplaetze_ohne_toilette"]
    for x in sp:
        assert (int(x["abstand_toilette_m"]) > config.RADIUS_M) == (x["ohne_toilette"] == "True") or \
            abs(int(x["abstand_toilette_m"]) - config.RADIUS_M) <= 1
    pk = lies_csv("gruenanlagen_ohne_toilette.csv")
    assert len(pk) == d["summen"]["parks_ohne_toilette"]
    assert all(float(x["flaeche_ha"]) >= config.PARK_MIN_HA - 0.05 and int(x["abstand_toilette_m"]) >= config.PARK_RAND_M for x in pk)


def test_geojson_gueltig(d):
    g = json.loads((DATA / "vorschlaege.geojson").read_text(encoding="utf-8"))
    alle = d["umbau"] + d["neubau"]
    assert g["type"] == "FeatureCollection" and len(g["features"]) == len(alle)
    for f, v in zip(g["features"], alle):
        lon, lat = f["geometry"]["coordinates"]
        assert abs(lon - v["lon"]) < 1e-6 and abs(lat - v["lat"]) < 1e-6


def test_karte_vollstaendig(d):
    k = d["karte"]
    assert len(k["plr"]) == 542 and len(k["bezirke"]) == 12
    assert len(k["toiletten"]) == d["summen"]["toiletten_fuer_alle"]
    assert len(k["spielplaetze"]) == d["summen"]["spielplaetze_ohne_toilette"]
    assert sum(1 for t in k["toiletten"] if t["bf"] == "ja") == d["summen"]["barrierefrei"]
    for m in k["toiletten"] + k["spielplaetze"] + d["umbau"] + d["neubau"]:
        assert 0 <= m["sx"] <= k["breite"] and 0 <= m["sy"] <= k["hoehe"]


def test_quellen_mit_lizenz(d):
    q = d["quellen"]
    assert len(q) == len({s["portal"] for s in config.LAYERS})
    for x in q:
        assert x["license"] and x["credit"] and x["portal"].startswith("https://daten.berlin.de/datensaetze/")
    ew = [x for x in q if "Einwohnerdichte" in x["title"]][0]
    assert "CC BY 3.0 DE" in ew["license"] and "Amt für Statistik" in ew["credit"]


# ------------------------------------------------------------ Webseite

def test_html_verweise_und_barrierefreiheit():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert '<html lang="de">' in html
    for ref in re.findall(r'(?:src|href)="([^"#]+)"', html):
        if ref.startswith(("http://", "https://")):
            continue
        assert (SITE / ref).exists(), f"fehlende Datei: {ref}"
    scripts = re.findall(r'<script[^>]*src="([^"]+)"', html)
    assert scripts and all(not s.startswith("http") for s in scripts), "keine externen Skripte"
    assert "<link" not in html.replace('<link rel="stylesheet" href="style.css">', ""), "keine externen Stylesheets"
    for img in re.findall(r"<img[^>]*>", html):
        assert "alt=" in img
    assert 'class="skip"' in html


def test_jedes_bedienelement_hat_eine_beschriftung():
    from html.parser import HTMLParser

    class Pruefer(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tiefe, self.felder = 0, []

        def handle_starttag(self, tag, attrs):
            if tag == "label":
                self.tiefe += 1
            elif tag in ("input", "select"):
                self.felder.append((dict(attrs).get("id"), self.tiefe > 0))

        def handle_endtag(self, tag):
            if tag == "label":
                self.tiefe -= 1

    pr = Pruefer()
    pr.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert len(pr.felder) >= 6
    for fid, in_label in pr.felder:
        assert in_label, f"Feld ohne Beschriftung: {fid}"


def test_keine_tracker():
    for f in ("index.html", "app.js"):
        t = (SITE / f).read_text(encoding="utf-8")
        for verboten in ("google-analytics", "googletagmanager", "fetch(", "XMLHttpRequest", "cookie", "localStorage"):
            assert verboten not in t


def test_keine_steuerzeichen_im_quelltext():
    dateien = list((ROOT / "pipeline").glob("*.py")) + list((ROOT / "tests").glob("*.py")) + \
        [SITE / "app.js", SITE / "index.html", SITE / "style.css"] + list(EIN.glob("*.py"))
    for f in dateien:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", t), f"Steuerzeichen in {f.name}"


# ------------------------------------------------------------ Einreichungstexte

def test_kurzbeschreibung_laenge():
    t = (EIN / "kurzbeschreibung.txt").read_text(encoding="utf-8").strip()
    assert 300 < len(t) <= 1500


def test_texte_zahlen_aktuell(d):
    t = (EIN / "kurzbeschreibung.txt").read_text(encoding="utf-8")
    zahl = f"{d['summen']['ab65_ohne_bf']:,}".replace(",", ".")
    assert zahl in t, "Kurzbeschreibung passt nicht zu daten.js: texte.py erneut ausführen"


def test_keine_langen_striche():
    dateien = [SITE / "index.html", SITE / "app.js", SITE / "style.css", ROOT / "README.md"]
    dateien += list(EIN.glob("*.txt")) + list(EIN.glob("*.md"))
    for f in dateien:
        if f.exists():
            t = f.read_text(encoding="utf-8")
            assert "—" not in t and "–" not in t, f"Gedankenstrich in {f.name}"
