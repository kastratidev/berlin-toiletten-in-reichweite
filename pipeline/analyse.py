"""Analyse "Toiletten in Reichweite?": öffentliche Toiletten, Barrierefreiheit,
Wickeltische, Spielplätze und Grünanlagen in Berlin.

Aufruf:  python -I pipeline/analyse.py
Liest die Rohdaten aus RAW_DIR (siehe fetch.py) und schreibt:
  site/data/daten.js                          alle Werte + Kartengeometrie für die Webseite
  site/data/planungsraeume.csv                Kennzahlen je Planungsraum (542 Zeilen)
  site/data/bezirke.csv                       Kennzahlen je Bezirk
  site/data/vorschlaege.csv / .geojson        10 Umbauten und 10 Suchräume (WGS84)
  site/data/spielplaetze.csv                  alle Spielplätze mit Abstand zur nächsten Toilette
  site/data/gruenanlagen_ohne_toilette.csv    große Grünanlagen ohne Toilette in oder an der Anlage

Methode in Kurzform (Details: README.md und Webseite):
  1. Jeder bewohnte Block der Einwohnerdichte 2025 wird durch einen Punkt im
     Block vertreten (shapely representative_point), mit Altersgruppen.
  2. Luftlinie zur nächsten öffentlichen Toilette, getrennt nach Merkmalen
     (für alle nutzbar, barrierefrei nach DIN 18040-1, mit Wickeltisch,
     rund um die Uhr, kostenlos), KD-Baum in Metern (EPSG:25833).
  3. Spielplätze und Grünanlagen: Abstand der Fläche zur nächsten Toilette.
  4. Summen je Planungsraum (LOR 2021) und Bezirk.
  5. Vorschläge: gieriges Maximum-Coverage-Verfahren, einmal nur über bestehende,
     nicht barrierefreie Toiletten (Umbau), einmal über alle Wohnblöcke (Neubau).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely import STRtree
from shapely.geometry import Point, shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import geo  # noqa: E402

R = config.RADIUS_M


# ---------------------------------------------------------------- Laden

def load(name: str) -> list[dict]:
    with open(config.RAW_DIR / name, encoding="utf-8") as fh:
        return json.load(fh)["features"]


def _num(v) -> int:
    return int(v) if v is not None else 0


def build_blocks(ew_features: list[dict]) -> dict:
    keys, xs, ys, ew, a65, a80, u6, typ = [], [], [], [], [], [], [], []
    for f in ew_features:
        p = f["properties"]
        e = _num(p.get("ew2025"))
        if e <= 0:
            continue
        pt = shape(f["geometry"]).representative_point()
        keys.append(p["schluessel"])
        xs.append(pt.x)
        ys.append(pt.y)
        ew.append(e)
        a65.append(sum(_num(p.get(k)) for k in config.AGE_65_FIELDS))
        a80.append(sum(_num(p.get(k)) for k in config.AGE_80_FIELDS))
        u6.append(sum(_num(p.get(k)) for k in config.AGE_U6_FIELDS))
        typ.append(p.get("typklar") or "")
    return {
        "key": np.array(keys, dtype=object),
        "xy": np.column_stack([xs, ys]),
        "ew": np.array(ew, dtype=np.int64),
        "a65": np.array(a65, dtype=np.int64),
        "a80": np.array(a80, dtype=np.int64),
        "u6": np.array(u6, dtype=np.int64),
        "typ": np.array(typ, dtype=object),
    }


def bf_status(v) -> str:
    """Barrierefreiheit laut Datensatz: ja, nein, zum Teil oder unbekannt (leer)."""
    if v is None or str(v).strip() == "":
        return "unbekannt"
    return str(v).strip()


def toilets(features: list[dict]) -> dict:
    props = [f["properties"] for f in features]
    xy = np.array([f["geometry"]["coordinates"][:2] for f in features], dtype=float)
    kat = [(p.get("kategorie") or "").strip() for p in props]
    fuer_alle = np.array([k not in config.NICHT_FUER_ALLE_KATEGORIEN and (p.get("modelltyp") or "") != "Pissoir"
                          for k, p in zip(kat, props)])
    ab18 = np.array([p.get("raucherlokal") == "ja" for p in props])
    bf = np.array([bf_status(p.get("barrierefrei")) for p in props], dtype=object)
    klasse = np.array([geo.oeffnung_klasse(p.get("oeffnungszeiten")) for p in props], dtype=object)
    entgelt = [p.get("nutzungsentgelt") for p in props]
    return {
        "xy": xy, "props": props, "kat": kat,
        "fuer_alle": fuer_alle,
        "kindgerecht": fuer_alle & ~ab18,
        "ab18": ab18,
        "bf": bf,
        "barrierefrei": fuer_alle & (bf == "ja"),
        "rund_um_die_uhr": fuer_alle & (klasse == "rund um die Uhr"),
        "klasse": klasse,
        "kostenlos": fuer_alle & np.array([e is not None and float(e) == 0 for e in entgelt]),
        "entgelt_unbekannt": fuer_alle & np.array([e is None for e in entgelt]),
        "wickeltisch": fuer_alle & ~ab18 & np.array([p.get("wickeltisch") == "ja" for p in props]),
        "wickeltisch_unbekannt": fuer_alle & np.array([p.get("wickeltisch") is None for p in props]),
    }


def nearest_distance(points: np.ndarray, targets: np.ndarray) -> np.ndarray:
    if len(targets) == 0:
        return np.full(len(points), np.inf)
    d, _ = cKDTree(targets).query(points)
    return d


def polygon_distance(geoms: list, targets: np.ndarray) -> np.ndarray:
    """Abstand jeder Fläche zum nächsten Zielpunkt (0, wenn der Punkt in der Fläche liegt)."""
    if len(targets) == 0:
        return np.full(len(geoms), np.inf)
    tree = STRtree([Point(x, y) for x, y in targets])
    idx, dist = tree.query_nearest(geoms, return_distance=True, all_matches=False)
    out = np.full(len(geoms), np.inf)
    out[idx[0]] = dist
    return out


def assign_plr(points_xy: np.ndarray, plr_geoms: list) -> np.ndarray:
    tree = STRtree(plr_geoms)
    pts = [Point(x, y) for x, y in points_xy]
    inp, idx = tree.query(pts, predicate="within")
    out = np.full(len(pts), -1, dtype=np.int64)
    out[inp] = idx
    for i in np.where(out < 0)[0]:  # Punkte auf einer Grenze oder knapp außerhalb: nächster Planungsraum
        out[i] = int(tree.nearest(pts[i]))
    return out


# ---------------------------------------------------------------- Vorschläge

def greedy_sites(cand_xy: np.ndarray, demand_xy: np.ndarray, demand_w: np.ndarray,
                 radius: float, k: int) -> list[dict]:
    """Gieriges Maximum-Coverage: wählt k Kandidaten mit maximalem Zugewinn."""
    if len(demand_xy) == 0 or len(cand_xy) == 0:
        return []
    tree = cKDTree(demand_xy)
    lists = tree.query_ball_point(cand_xy, r=radius)
    lengths = np.array([len(lst) for lst in lists])
    flat = np.fromiter((i for lst in lists for i in lst), dtype=np.int64, count=int(lengths.sum()))
    # Zu welchem Kandidaten gehört jeder Eintrag in flat? (robust auch für Kandidaten ohne Bedarf im Radius)
    owner = np.repeat(np.arange(len(cand_xy)), lengths)
    covered = np.zeros(len(demand_xy), dtype=bool)
    picks = []
    for rank in range(1, k + 1):
        if not len(flat):
            break
        w = np.where(covered[flat], 0, demand_w[flat]).astype(np.float64)
        gains = np.rint(np.bincount(owner, weights=w, minlength=len(cand_xy))).astype(np.int64)
        best = int(np.argmax(gains))
        if gains[best] <= 0:
            break
        idx = np.array(lists[best], dtype=np.int64)
        newly = idx[~covered[idx]]
        covered[newly] = True
        picks.append({"rank": rank, "cand": best, "gain": int(gains[best]), "newly": newly})
    return picks


# ---------------------------------------------------------------- Hauptanalyse

def analyse() -> dict:
    B = build_blocks(load("ua_einwohnerdichte_2025.geojson"))
    T = toilets(load("toiletten.geojson"))
    sp_f = load("spielplaetze.geojson")
    ga_f = load("gruenanlagen.geojson")
    plr_f = load("a_lor_plr_2021.geojson")
    plr_geoms = [shape(f["geometry"]) for f in plr_f]
    plr_props = [f["properties"] for f in plr_f]
    n_plr = len(plr_geoms)

    B["plr"] = assign_plr(B["xy"], plr_geoms)
    txy = T["xy"]
    B["d_alle"] = nearest_distance(B["xy"], txy[T["fuer_alle"]])
    B["d_bf"] = nearest_distance(B["xy"], txy[T["barrierefrei"]])
    B["d_bf24"] = nearest_distance(B["xy"], txy[T["barrierefrei"] & T["rund_um_die_uhr"]])
    B["d_wt"] = nearest_distance(B["xy"], txy[T["wickeltisch"]])
    B["d_frei"] = nearest_distance(B["xy"], txy[T["kostenlos"]])
    gap_alle = B["d_alle"] > R
    gap_bf = B["d_bf"] > R
    gap_wt = B["d_wt"] > R

    def s(arr, mask=None):
        return int(arr.sum() if mask is None else arr[mask].sum())

    # ---- Spielplätze und Grünanlagen
    sp_geoms = [shape(f["geometry"]) for f in sp_f]
    sp_props = [f["properties"] for f in sp_f]
    sp_d = polygon_distance(sp_geoms, txy[T["kindgerecht"]])
    sp_pt = np.array([[g.representative_point().x, g.representative_point().y] for g in sp_geoms])
    sp_plr = assign_plr(sp_pt, plr_geoms)
    sp_ohne = sp_d > R
    ga_geoms = [shape(f["geometry"]) for f in ga_f]
    ga_props = [f["properties"] for f in ga_f]
    ga_ha = np.array([g.area / 1e4 for g in ga_geoms])
    gross = ga_ha >= config.PARK_MIN_HA
    ga_d = polygon_distance(ga_geoms, txy[T["fuer_alle"]])
    park_ohne = gross & (ga_d > config.PARK_RAND_M)

    fa = T["fuer_alle"]
    totals = {
        "einwohner": s(B["ew"]), "ab65": s(B["a65"]), "ab80": s(B["a80"]), "unter6": s(B["u6"]),
        "bloecke_bewohnt": int(len(B["ew"])),
        "ab65_ohne_bf": s(B["a65"], gap_bf),
        "ab80_ohne_bf": s(B["a80"], gap_bf),
        "ab65_ohne_bf24": s(B["a65"], B["d_bf24"] > R),
        "ab65_ohne_toilette": s(B["a65"], gap_alle),
        "einwohner_ohne_toilette": s(B["ew"], gap_alle),
        "einwohner_ohne_bf": s(B["ew"], gap_bf),
        "unter6_ohne_wickeltisch": s(B["u6"], gap_wt),
        "unter6_ohne_toilette": s(B["u6"], gap_alle),
        "ab65_ohne_kostenlos": s(B["a65"], B["d_frei"] > R),
        "toiletten_gesamt": int(len(txy)),
        "toiletten_fuer_alle": int(fa.sum()),
        "toiletten_pissoir": int(sum(1 for k, f in zip(T["kat"], fa) if not f and k != "Veranstaltungstoilette")),
        "toiletten_veranstaltung": int(sum(1 for k in T["kat"] if k == "Veranstaltungstoilette")),
        "toiletten_ab18": int((fa & T["ab18"]).sum()),
        "barrierefrei": int(T["barrierefrei"].sum()),
        "barrierefrei_nein": int((fa & (T["bf"] == "nein")).sum()),
        "barrierefrei_teil": int((fa & (T["bf"] == "zum Teil")).sum()),
        "barrierefrei_unbekannt": int((fa & (T["bf"] == "unbekannt")).sum()),
        "rund_um_die_uhr": int(T["rund_um_die_uhr"].sum()),
        "kostenlos": int(T["kostenlos"].sum()),
        "entgelt_unbekannt": int(T["entgelt_unbekannt"].sum()),
        "wickeltisch": int(T["wickeltisch"].sum()),
        "wickeltisch_unbekannt": int(T["wickeltisch_unbekannt"].sum()),
        "bf_24h_kostenlos": int((T["barrierefrei"] & T["rund_um_die_uhr"] & T["kostenlos"]).sum()),
        "wall": int(sum(1 for p, f in zip(T["props"], fa) if f and (p.get("betreiber") or "") == "Wall GmbH")),
        "spielplaetze": int(len(sp_geoms)),
        "spielplaetze_ohne_toilette": int(sp_ohne.sum()),
        "parks_gross": int(gross.sum()),
        "parks_ohne_toilette": int(park_ohne.sum()),
        "parks_ohne_toilette_ha": round(float(ga_ha[park_ohne].sum())),
        "parks_gross_ha": round(float(ga_ha[gross].sum())),
    }
    # Zählwerte für das Datenfeedback (Vollständigkeit und Schreibweisen)
    props_fa = [p for p, f in zip(T["props"], fa) if f]
    totals["barrierearm_unbekannt"] = sum(1 for p in props_fa if p.get("barrierearm") is None)
    totals["zahlungsart_unbekannt"] = sum(1 for p in props_fa if p.get("zahlungsart") is None)
    texte_oz = {(p.get("oeffnungszeiten") or "").strip() for p in T["props"]} - {""}
    totals["oeffnung_schreibweisen"] = len(texte_oz)
    totals["kategorien"] = len(set(T["kat"]))
    totals["kategorien_ohne_gross_klein"] = len({k.lower() for k in T["kat"]})
    totals["gruen_baujahr_leer"] = sum(1 for p in ga_props if not (p.get("baujahr") or "").strip())
    totals["gruen_baujahr_leerzeichen"] = sum(1 for p in ga_props if p.get("baujahr") == " ")
    totals["gruenanlagen"] = len(ga_props)
    for k, z, n in (("anteil_ab65_ohne_bf", "ab65_ohne_bf", "ab65"), ("anteil_ab65_ohne_toilette", "ab65_ohne_toilette", "ab65"),
                    ("anteil_unter6_ohne_wickeltisch", "unter6_ohne_wickeltisch", "unter6"),
                    ("anteil_einwohner_ohne_toilette", "einwohner_ohne_toilette", "einwohner"),
                    ("anteil_spielplaetze_ohne_toilette", "spielplaetze_ohne_toilette", "spielplaetze")):
        totals[k] = totals[z] / max(totals[n], 1)

    oeffnung = [{"klasse": c, "anzahl": int((fa & (T["klasse"] == c)).sum())}
                for c in ("rund um die Uhr", "zu bestimmten Zeiten", "nur zu Anlässen", "keine Angabe")]

    sensitivity = []
    for r in config.SENSITIVITAET_M:
        sensitivity.append({
            "radius_m": r,
            "ab65_ohne_bf": s(B["a65"], B["d_bf"] > r), "anteil_bf": s(B["a65"], B["d_bf"] > r) / totals["ab65"],
            "ab65_ohne_toilette": s(B["a65"], B["d_alle"] > r),
            "unter6_ohne_wickeltisch": s(B["u6"], B["d_wt"] > r),
            "spielplaetze_ohne": int((sp_d > r).sum()),
        })

    # ---- Planungsräume
    t_plr = assign_plr(txy, plr_geoms)

    def by_plr(values, mask=None):
        v = values if mask is None else np.where(mask, values, 0)
        return np.bincount(B["plr"], weights=v, minlength=n_plr).astype(np.int64)

    plr_ew, plr_a65, plr_u6 = by_plr(B["ew"]), by_plr(B["a65"]), by_plr(B["u6"])
    plr_gbf, plr_galle, plr_gwt = by_plr(B["a65"], gap_bf), by_plr(B["a65"], gap_alle), by_plr(B["u6"], gap_wt)
    plr_t = np.bincount(t_plr[fa], minlength=n_plr)
    plr_tbf = np.bincount(t_plr[T["barrierefrei"]], minlength=n_plr)
    plr_sp = np.bincount(sp_plr, minlength=n_plr)
    plr_sp_ohne = np.bincount(sp_plr[sp_ohne], minlength=n_plr)
    plr_rows = []
    for i, p in enumerate(plr_props):
        plr_rows.append({
            "id": p["plr_id"], "name": p["plr_name"], "bzr": p["bzr_name"],
            "bezirk": p["bez"].split(" - ", 1)[-1], "bez_nr": p["bez"].split(" - ", 1)[0],
            "einwohner": int(plr_ew[i]), "ab65": int(plr_a65[i]), "unter6": int(plr_u6[i]),
            "luecke65_bf": int(plr_gbf[i]), "luecke65_alle": int(plr_galle[i]), "lueckeu6_wt": int(plr_gwt[i]),
            "toiletten": int(plr_t[i]), "toiletten_bf": int(plr_tbf[i]),
            "spielplaetze": int(plr_sp[i]), "spielplaetze_ohne": int(plr_sp_ohne[i]),
        })

    # ---- Bezirke
    felder = ("einwohner", "ab65", "unter6", "luecke65_bf", "luecke65_alle", "lueckeu6_wt", "toiletten",
              "toiletten_bf", "spielplaetze", "spielplaetze_ohne")
    bez_rows: dict[str, dict] = {}
    for r in plr_rows:
        b = bez_rows.setdefault(r["bezirk"], {"bezirk": r["bezirk"], "nr": r["bez_nr"], **{k: 0 for k in felder}})
        for k in felder:
            b[k] += r[k]
    bezirke = sorted(bez_rows.values(), key=lambda b: b["nr"])
    for b in bezirke:
        b["anteil_ab65_mit_bf"] = round(1 - b["luecke65_bf"] / b["ab65"], 4) if b["ab65"] else None
        b["toiletten_je_10000"] = round(b["toiletten"] / b["einwohner"] * 1e4, 2) if b["einwohner"] else None

    # ---- Vorschläge: Umbau bestehender Anlagen und neue Suchräume
    demand = gap_bf & (B["a65"] > 0)
    dem_idx = np.where(demand)[0]
    umbau_idx = np.where(fa & (T["bf"] == "nein") & np.isin(np.array(T["kat"], dtype=object), config.UMBAU_KATEGORIEN))[0]
    neu_idx = np.arange(len(B["ew"]))
    totals["umbau_kandidaten"] = int(len(umbau_idx))
    # Obergrenze Umbau: alle Kandidaten zusammen erreichen höchstens so viele Ältere ohne barrierefreie Toilette
    if len(umbau_idx):
        d_alle = nearest_distance(B["xy"][demand], txy[umbau_idx])
        totals["umbau_alle_ab65"] = int(B["a65"][demand][d_alle <= R].sum())
    else:
        totals["umbau_alle_ab65"] = 0

    def vorschlaege(art: str, cand_xy: np.ndarray, cand_ids: np.ndarray) -> list[dict]:
        out, kum = [], 0
        for pk in greedy_sites(cand_xy, B["xy"][demand], B["a65"][demand], R, config.VORSCHLAEGE):
            ci = int(cand_ids[pk["cand"]])
            x, y = cand_xy[pk["cand"]]
            lat, lon = geo.utm33_to_wgs84(float(x), float(y))
            nb = dem_idx[pk["newly"]]
            kum += pk["gain"]
            plr_i = int(t_plr[ci]) if art == "umbau" else int(B["plr"][ci])
            pr = plr_rows[plr_i]
            v = {"art": art, "rang": pk["rank"], "x": round(float(x)), "y": round(float(y)),
                 "lat": round(lat, 6), "lon": round(lon, 6),
                 "planungsraum": pr["name"], "plr_id": pr["id"], "bezirk": pr["bezirk"],
                 "neu_ab65": pk["gain"], "neu_ab80": int(B["a80"][nb].sum()), "neu_unter6": int(B["u6"][nb].sum()),
                 "kumuliert": kum}
            if art == "umbau":
                p = T["props"][ci]
                v.update({"standort": (p.get("standort") or "").strip(), "kategorie": T["kat"][ci],
                          "modelltyp": p.get("modelltyp") or "", "betreiber": p.get("betreiber") or "",
                          "abstand_heute_m": round(float(nearest_distance(np.array([[x, y]]), txy[T["barrierefrei"]])[0]))})
            else:
                v.update({"standort": "", "kategorie": "", "modelltyp": "", "betreiber": "",
                          "abstand_heute_m": round(float(B["d_bf"][ci])), "flaechentyp": B["typ"][ci]})
            out.append(v)
        return out

    umbau = vorschlaege("umbau", txy[umbau_idx], umbau_idx)
    neubau = vorschlaege("neubau", B["xy"][neu_idx], neu_idx)

    spielplaetze = []
    for i, (g, p) in enumerate(zip(sp_geoms, sp_props)):
        x, y = sp_pt[i]
        lat, lon = geo.utm33_to_wgs84(float(x), float(y))
        spielplaetze.append({
            "name": (p.get("namenr") or "").strip(), "bezirk": (p.get("bezirkname") or "").strip(),
            "plr_id": plr_rows[int(sp_plr[i])]["id"], "flaeche_m2": round(g.area),
            "abstand_toilette_m": round(float(sp_d[i])), "ohne_toilette": bool(sp_ohne[i]),
            "x": round(float(x)), "y": round(float(y)), "lat": round(lat, 6), "lon": round(lon, 6),
        })
    parks = []
    for i in np.where(park_ohne)[0]:
        p = ga_props[i]
        pt = ga_geoms[i].representative_point()
        lat, lon = geo.utm33_to_wgs84(pt.x, pt.y)
        parks.append({"name": (p.get("namenr") or "").strip(), "bezirk": (p.get("bezirkname") or "").strip(),
                      "flaeche_ha": round(float(ga_ha[i]), 1), "abstand_toilette_m": round(float(ga_d[i])),
                      "lat": round(lat, 6), "lon": round(lon, 6)})
    parks.sort(key=lambda r: -r["flaeche_ha"])

    return {
        "B": B, "T": T, "plr_geoms": plr_geoms, "plr_props": plr_props,
        "totals": totals, "oeffnung": oeffnung, "sensitivity": sensitivity,
        "plr_rows": plr_rows, "bezirke": bezirke, "umbau": umbau, "neubau": neubau,
        "spielplaetze": spielplaetze, "parks": parks,
    }


# ---------------------------------------------------------------- Export

def build_map(res: dict) -> dict:
    union = unary_union(res["plr_geoms"])
    minx, miny, maxx, maxy = union.bounds
    pad = 500
    frame = geo.Frame(minx - pad, maxy + pad, config.SVG_SCALE_M)
    w, h = frame.xy(maxx + pad, miny - pad)
    plr = []
    for g, p in zip(res["plr_geoms"], res["plr_props"]):
        plr.append({"id": p["plr_id"], "d": geo.svg_path(g.simplify(config.SIMPLIFY_PLR_M, preserve_topology=True), frame)})
    bez: dict[str, list] = {}
    for g, p in zip(res["plr_geoms"], res["plr_props"]):
        bez.setdefault(p["bez"].split(" - ", 1)[-1], []).append(g)
    bez_out = []
    for name, geoms in bez.items():
        u = unary_union(geoms).simplify(config.SIMPLIFY_BEZ_M, preserve_topology=True)
        lp = u.representative_point()
        lx, ly = frame.xy(lp.x, lp.y)
        bez_out.append({"name": name, "d": geo.svg_path(u, frame), "lx": lx, "ly": ly})
    outline = geo.svg_path(union.simplify(config.SIMPLIFY_BEZ_M), frame)

    T = res["T"]
    toiletten = []
    for i, ((x, y), p) in enumerate(zip(T["xy"], T["props"])):
        if not T["fuer_alle"][i]:
            continue
        sx, sy = frame.xy(x, y)
        e = p.get("nutzungsentgelt")
        toiletten.append({
            "sx": sx, "sy": sy, "ort": (p.get("standort") or "").strip(), "kategorie": T["kat"][i],
            "bezirk": p.get("bezirk") or "", "bf": T["bf"][i], "uhr": T["klasse"][i],
            "zeiten": (p.get("oeffnungszeiten") or "").strip(),
            "entgelt": None if e is None else float(e), "wickeltisch": p.get("wickeltisch") or "unbekannt",
            "ab18": bool(T["ab18"][i]),
        })
    spiel = []
    for sp in res["spielplaetze"]:
        if sp["ohne_toilette"]:
            sx, sy = frame.xy(sp["x"], sp["y"])
            spiel.append({"sx": sx, "sy": sy, "name": sp["name"], "abstand": sp["abstand_toilette_m"]})
    for v in res["umbau"] + res["neubau"]:
        v["sx"], v["sy"] = frame.xy(v["x"], v["y"])
    return {"breite": w, "hoehe": h, "plr": plr, "bezirke": bez_out, "umriss": outline,
            "toiletten": toiletten, "spielplaetze": spiel}


def write_csv(name: str, rows: list[dict], fields: list[str]) -> None:
    with open(config.SITE_DATA / name, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)


def write_outputs(res: dict, manifest: dict | None = None) -> dict:
    config.SITE_DATA.mkdir(parents=True, exist_ok=True)
    karte = build_map(res)
    quellen, gesehen = [], set()
    for spec in config.LAYERS:
        if spec["portal"] in gesehen:
            continue
        gesehen.add(spec["portal"])
        quellen.append({"title": spec["title"].split(", Layer")[0], "portal": spec["portal"], "license": spec["license"],
                        "credit": spec["credit"], "wfs": f"{config.WFS_BASE}/{spec['service']}"})
    payload = {
        "erstellt": dt.date.today().isoformat(),
        "abgerufen": (manifest or {}).get("abgerufen"),
        "parameter": {"radius_m": R, "park_min_ha": config.PARK_MIN_HA, "park_rand_m": config.PARK_RAND_M,
                      "vorschlaege": config.VORSCHLAEGE},
        "summen": res["totals"], "oeffnung": res["oeffnung"], "sensitivitaet": res["sensitivity"],
        "bezirke": res["bezirke"], "planungsraeume": res["plr_rows"],
        "umbau": res["umbau"], "neubau": res["neubau"], "parks": res["parks"][:15],
        "karte": karte, "quellen": quellen,
    }
    js = "window.BT_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (config.SITE_DATA / "daten.js").write_text(js, encoding="utf-8")

    write_csv("planungsraeume.csv", res["plr_rows"],
              ["id", "name", "bzr", "bezirk", "einwohner", "ab65", "unter6", "luecke65_bf", "luecke65_alle",
               "lueckeu6_wt", "toiletten", "toiletten_bf", "spielplaetze", "spielplaetze_ohne"])
    write_csv("bezirke.csv", res["bezirke"],
              ["nr", "bezirk", "einwohner", "ab65", "unter6", "luecke65_bf", "anteil_ab65_mit_bf", "luecke65_alle",
               "lueckeu6_wt", "toiletten", "toiletten_bf", "toiletten_je_10000", "spielplaetze", "spielplaetze_ohne"])
    vf = ["art", "rang", "lat", "lon", "x", "y", "planungsraum", "plr_id", "bezirk", "standort", "kategorie",
          "modelltyp", "betreiber", "neu_ab65", "neu_ab80", "neu_unter6", "kumuliert", "abstand_heute_m"]
    write_csv("vorschlaege.csv", res["umbau"] + res["neubau"], vf)
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [v["lon"], v["lat"]]},
         "properties": {k: v[k] for k in ("art", "rang", "planungsraum", "bezirk", "standort", "neu_ab65", "kumuliert")}}
        for v in res["umbau"] + res["neubau"]]}
    (config.SITE_DATA / "vorschlaege.geojson").write_text(json.dumps(gj, ensure_ascii=False, indent=1), encoding="utf-8")
    write_csv("spielplaetze.csv", res["spielplaetze"],
              ["name", "bezirk", "plr_id", "flaeche_m2", "abstand_toilette_m", "ohne_toilette", "lat", "lon"])
    write_csv("gruenanlagen_ohne_toilette.csv", res["parks"],
              ["name", "bezirk", "flaeche_ha", "abstand_toilette_m", "lat", "lon"])
    return payload


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    manifest_path = config.RAW_DIR / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else None
    res = analyse()
    payload = write_outputs(res, manifest)
    print(json.dumps(payload["summen"], ensure_ascii=False, indent=1))
    print("Umbau 1-5:", [(v["rang"], v["standort"][:40], v["neu_ab65"]) for v in payload["umbau"][:5]])
    print("Neubau 1-5:", [(v["rang"], v["planungsraum"], v["neu_ab65"]) for v in payload["neubau"][:5]])
    print("Parks ohne Toilette:", [(p["name"], p["flaeche_ha"]) for p in payload["parks"][:5]])


if __name__ == "__main__":
    main()
