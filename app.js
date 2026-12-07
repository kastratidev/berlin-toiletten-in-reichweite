/* Toiletten in Reichweite? Darstellung der Analyse. Keine externen Bibliotheken, keine Tracker. */
(function () {
  "use strict";
  var D = window.BT_DATA;
  if (!D) { document.getElementById("stand").textContent = "Die Daten konnten nicht geladen werden."; return; }
  var S = D.summen;
  var NS = "http://www.w3.org/2000/svg";
  var nf = new Intl.NumberFormat("de-DE");
  function n(v) { return nf.format(Math.round(v)); }
  function pct(v) { return Math.round(v * 100).toLocaleString("de-DE") + " %"; }
  function euro(v) { return v === null ? "unbekannt" : v === 0 ? "kostenlos" : v.toLocaleString("de-DE", { minimumFractionDigits: 2 }) + " €"; }
  function el(tag, attrs, parent) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); }
    if (parent) parent.appendChild(e);
    return e;
  }
  function sv(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    if (attrs) for (var k in attrs) { if (k === "text") e.textContent = attrs[k]; else e.setAttribute(k, attrs[k]); }
    if (parent) parent.appendChild(e);
    return e;
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  var R = D.parameter.radius_m;
  var plrById = {};
  D.planungsraeume.forEach(function (p) { plrById[p.id] = p; });
  var vorschlagByPlr = {};
  D.umbau.concat(D.neubau).forEach(function (v) { (vorschlagByPlr[v.plr_id] = vorschlagByPlr[v.plr_id] || []).push(v); });
  function vName(v) { return v.art === "umbau" ? "Umbau U" + v.rang : "Suchraum N" + v.rang; }

  /* Kennzahlen für die Karte: Feld, Titel, Klassengrenzen (gewählt nach der Verteilung, damit jede Klasse besetzt ist) */
  var METRIKEN = [
    { feld: "luecke65_bf", option: "Ab 65 ohne barrierefreie Toilette", titel: "Menschen ab 65 ohne barrierefreie Toilette in " + R + " m", kurz: "ab 65 ohne barrierefreie Toilette", grenzen: [0, 250, 500, 1000, 1500] },
    { feld: "luecke65_alle", option: "Ab 65 ohne jede Toilette", titel: "Menschen ab 65 ohne jede öffentliche Toilette in " + R + " m", kurz: "ab 65 ohne Toilette", grenzen: [0, 250, 500, 1000, 1500] },
    { feld: "lueckeu6_wt", option: "Unter 6 ohne Wickeltisch", titel: "Kinder unter 6 ohne Toilette mit Wickeltisch in " + R + " m", kurz: "unter 6 ohne Wickeltisch", grenzen: [0, 100, 200, 300, 500] }
  ];
  var metrik = METRIKEN[0];
  function rangliste(m) { return D.planungsraeume.slice().sort(function (a, b) { return b[m.feld] - a[m.feld]; }); }

  /* ---------- Kopf und Kennzahlen ---------- */
  document.getElementById("stand").textContent = "Stand der Auswertung: " +
    new Date(D.erstellt).toLocaleDateString("de-DE") +
    (D.abgerufen ? " · Daten abgerufen am " + new Date(D.abgerufen).toLocaleDateString("de-DE") : "");
  document.getElementById("held-wert").textContent = n(S.ab65_ohne_bf);
  document.getElementById("held-text").textContent = "Menschen ab 65 Jahren haben in Berlin keine barrierefreie öffentliche Toilette in " +
    R + " m Luftlinie. Das sind " + pct(S.anteil_ab65_ohne_bf) + " aller älteren Menschen in der Stadt.";
  var kacheln = [
    ["Ab 65 ohne jede öffentliche Toilette in " + R + " m", n(S.ab65_ohne_toilette), pct(S.anteil_ab65_ohne_toilette) + " der Menschen ab 65"],
    ["Kinder unter 6 ohne Wickeltisch in " + R + " m", n(S.unter6_ohne_wickeltisch), pct(S.anteil_unter6_ohne_wickeltisch) + " der Kinder unter 6"],
    ["Spielplätze ohne Toilette in " + R + " m", n(S.spielplaetze_ohne_toilette) + " von " + n(S.spielplaetze), pct(S.anteil_spielplaetze_ohne_toilette) + " der öffentlichen Spielplätze"],
    ["Barrierefrei, rund um die Uhr und kostenlos", S.bf_24h_kostenlos + " von " + S.toiletten_fuer_alle, "der für alle nutzbaren Toiletten"]
  ];
  var kc = document.getElementById("kacheln");
  kacheln.forEach(function (k) {
    var d = el("div", { "class": "kachel" }, kc);
    el("p", { "class": "kachel-label", text: k[0] }, d);
    el("p", { "class": "kachel-wert", text: k[1] }, d);
    el("p", { "class": "kachel-zusatz", text: k[2] }, d);
  });
  var eo = document.getElementById("einordnung");
  eo.appendChild(document.createTextNode("Berlin hat 2017 ein "));
  el("a", { href: "https://www.berlin.de/sen/uvk/mobilitaet-und-verkehr/infrastruktur/oeffentliche-toiletten/berliner-toilettenkonzept/", text: "Toilettenkonzept" }, eo);
  eo.appendChild(document.createTextNode(" erarbeiten lassen, „Geschlechtergerechtigkeit und Inklusion“ ist eines seiner sieben Zielfelder; im Februar 2026 wurde die Umsetzung überprüft. " +
    "Diese Auswertung fragt, wie nah die " + n(S.toiletten_fuer_alle) + " für alle nutzbaren Toiletten aus dem offenen Datensatz bei den Menschen liegen, die sie am dringendsten brauchen: " +
    "ältere Menschen, Menschen, die auf Barrierefreiheit angewiesen sind, und Familien mit kleinen Kindern. Barrierefrei heißt hier: nach DIN 18040-1, so wie es der Datensatz angibt."));

  /* ---------- Tooltip ---------- */
  var tip = document.getElementById("tooltip");
  function zeigeTip(ev, html) {
    tip.innerHTML = html; tip.hidden = false;
    var x = ev.clientX + 14, y = ev.clientY + 14, w = tip.offsetWidth, h = tip.offsetHeight;
    if (x + w > window.innerWidth - 8) x = ev.clientX - w - 14;
    if (y + h > window.innerHeight - 8) y = ev.clientY - h - 14;
    tip.style.left = Math.max(4, x) + "px"; tip.style.top = Math.max(4, y) + "px";
  }
  function versteckeTip() { tip.hidden = true; }
  function punktVon(elm) { var r = elm.getBoundingClientRect(); return { clientX: r.right, clientY: r.top }; }

  /* ---------- Karte ---------- */
  function klasse(v) { var g = metrik.grenzen; if (v <= 0) return 0; for (var i = 1; i < g.length; i++) if (v <= g[i]) return i; return 5; }
  var K = D.karte;
  var ewQ = (function () {
    var e = D.planungsraeume.map(function (p) { return p.einwohner; }).filter(function (v) { return v > 0; }).sort(function (a, b) { return a - b; });
    return [e[Math.floor(e.length / 4)], e[Math.floor(e.length * 3 / 4)]];
  })();
  document.getElementById("karte-intro").textContent =
    "Je dunkler ein Planungsraum, desto mehr Menschen der gewählten Gruppe wohnen dort ohne passende Toilette in " + R +
    " m Luftlinie. Die Karte zeigt Menschen, nicht Anteile, weil es darum geht, wo die meisten Betroffenen wohnen. Die Hälfte der bewohnten Planungsräume hat zwischen " +
    n(Math.round(ewQ[0] / 100) * 100) + " und " + n(Math.round(ewQ[1] / 100) * 100) + " Einwohner. " +
    "Unter der Karte stehen die zehn Planungsräume mit der größten Lücke.";
  var svg = sv("svg", { viewBox: "0 0 " + K.breite + " " + K.hoehe, role: "img" }, document.getElementById("karte"));
  var gP = sv("g", {}, svg), gB = sv("g", {}, svg), gL = sv("g", {}, svg);
  var gT = sv("g", { "data-ebene": "toiletten" }, svg), gS = sv("g", { "data-ebene": "spiel" }, svg);
  var gU = sv("g", { "data-ebene": "umbau" }, svg), gN = sv("g", { "data-ebene": "neu" }, svg);
  var pfade = {};
  K.plr.forEach(function (f) {
    var p = plrById[f.id];
    var path = sv("path", { d: f.d, "class": "plr", "data-id": f.id }, gP);
    pfade[f.id] = path;
    path.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>" + esc(p.name) + "</strong>" + esc(p.bezirk) + "<br>" + n(p[metrik.feld]) + " " + esc(metrik.kurz) +
        " in " + R + " m<br>" + p.toiletten + " öffentliche Toiletten, davon " + p.toiletten_bf + " barrierefrei");
    });
    path.addEventListener("pointerleave", versteckeTip);
    path.addEventListener("click", function () { waehle(f.id, true); });
  });
  var bezPfade = {};
  K.bezirke.forEach(function (b) {
    bezPfade[b.name] = sv("path", { d: b.d, "class": "bez" }, gB);
    sv("text", { x: b.lx, y: b.ly, "class": "bez-label", "text-anchor": "middle", text: b.name.replace("-", "-​") }, gL);
  });
  sv("path", { d: K.umriss, "class": "umriss" }, gB);

  var marker = [];
  K.toiletten.forEach(function (t) {
    var c = sv("circle", { cx: t.sx, cy: t.sy, "class": "marker m-toilette" + (t.bf === "ja" ? "" : " nein") }, gT);
    c.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>" + esc(t.kategorie) + "</strong>" + esc(t.ort) + "<br>" + esc(t.bezirk) +
        "<br>Barrierefrei: " + esc(t.bf) + " · Wickeltisch: " + esc(t.wickeltisch) +
        "<br>" + (t.uhr === "rund um die Uhr" ? "Rund um die Uhr" : esc(t.zeiten.split("\n")[0] || t.uhr)) +
        " · " + euro(t.entgelt) + (t.ab18 ? "<br>Raucherlokal: Zutritt ab 18" : ""));
    });
    c.addEventListener("pointerleave", versteckeTip);
    marker.push({ e: c, typ: "kreis" });
  });
  K.spielplaetze.forEach(function (s) {
    var r = sv("rect", { "class": "marker m-spiel" }, gS);
    r.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>Spielplatz ohne Toilette in " + R + " m</strong>" + esc(s.name) + "<br>nächste Toilette " + n(s.abstand) + " m Luftlinie");
    });
    r.addEventListener("pointerleave", versteckeTip);
    marker.push({ e: r, typ: "quadrat", x: s.sx, y: s.sy });
  });
  function vorschlagMarker(v, gruppe) {
    var umbau = v.art === "umbau";
    var m = sv(umbau ? "polygon" : "rect", { "class": "marker " + (umbau ? "m-umbau" : "m-neu") }, gruppe);
    m.addEventListener("pointermove", function (ev) {
      zeigeTip(ev, "<strong>" + vName(v) + ": " + esc(umbau ? v.standort : v.planungsraum) + "</strong>" + esc(v.bezirk) + "<br>" +
        n(v.neu_ab65) + " Menschen ab 65 neu mit barrierefreier Toilette in " + R + " m<br>heute " + n(v.abstand_heute_m) + " m bis zur nächsten barrierefreien Toilette");
    });
    m.addEventListener("pointerleave", versteckeTip);
    m.addEventListener("click", function () { waehle(v.plr_id, true); });
    marker.push({ e: m, typ: umbau ? "dreieck" : "raute", x: v.sx, y: v.sy });
    if (v.rang <= 3) {
      var t = sv("text", { "class": "m-label", text: (umbau ? "U" : "N") + v.rang }, gruppe);
      marker.push({ e: t, typ: "label", x: v.sx, y: v.sy });
    }
  }
  D.umbau.forEach(function (v) { vorschlagMarker(v, gU); });
  D.neubau.forEach(function (v) { vorschlagMarker(v, gN); });
  function skaliereMarker() {
    var w = svg.getBoundingClientRect().width || 800;
    var u = svg.viewBox.baseVal.width / w; /* SVG-Einheiten je Bildschirmpixel */
    marker.forEach(function (m) {
      if (m.typ === "kreis") { m.e.setAttribute("r", 4 * u); m.e.setAttribute("stroke-width", 1.5 * u); }
      else if (m.typ === "quadrat") {
        var s = 7 * u; m.e.setAttribute("x", m.x - s / 2); m.e.setAttribute("y", m.y - s / 2);
        m.e.setAttribute("width", s); m.e.setAttribute("height", s); m.e.setAttribute("stroke-width", 1.4 * u);
      } else if (m.typ === "raute") {
        var q = 9 * u; m.e.setAttribute("x", m.x - q / 2); m.e.setAttribute("y", m.y - q / 2);
        m.e.setAttribute("width", q); m.e.setAttribute("height", q); m.e.setAttribute("stroke-width", 1.8 * u);
        m.e.setAttribute("transform", "rotate(45 " + m.x + " " + m.y + ")");
      } else if (m.typ === "dreieck") {
        var a = 13 * u;
        m.e.setAttribute("points", [m.x, m.y - a * 0.6, m.x - a / 2, m.y + a * 0.4, m.x + a / 2, m.y + a * 0.4].join(" "));
        m.e.setAttribute("stroke-width", 1.8 * u);
      } else if (m.typ === "label") {
        m.e.setAttribute("x", m.x + 8 * u); m.e.setAttribute("y", m.y - 6 * u);
        m.e.style.fontSize = (13 * u) + "px"; m.e.style.strokeWidth = (3 * u) + "px";
      }
    });
    gL.querySelectorAll("text").forEach(function (t) { t.style.fontSize = (12 * u) + "px"; t.style.strokeWidth = (3 * u) + "px"; });
  }
  skaliereMarker();
  window.addEventListener("resize", skaliereMarker);
  [["ebene-toiletten", gT], ["ebene-spiel", gS], ["ebene-umbau", gU], ["ebene-neu", gN]].forEach(function (p) {
    var cb = document.getElementById(p[0]);
    function upd() { p[1].style.display = cb.checked ? "" : "none"; }
    cb.addEventListener("change", upd); upd();
  });

  /* Legende, Top 10 und Färbung hängen von der gewählten Kennzahl ab */
  var lg = document.getElementById("legende");
  var lgTitel = el("span", {}, lg);
  var kl = el("span", { "class": "klassen" }, lg);
  var sym = el("span", {}, lg);
  sym.innerHTML = '<span class="sym sym-toilette" aria-hidden="true"></span> Toilette barrierefrei &nbsp; <span class="sym sym-toilette nein" aria-hidden="true"></span> nicht barrierefrei oder unbekannt &nbsp; ' +
    '<span class="sym sym-spiel" aria-hidden="true"></span> Spielplatz ohne Toilette in ' + R + ' m &nbsp; ' +
    '<span class="sym sym-umbau" aria-hidden="true"></span> Umbau-Vorschlag &nbsp; <span class="sym sym-neu" aria-hidden="true"></span> Suchraum (je Nr. 1 bis 3 beschriftet)';
  var farben = ["var(--null)", "var(--k1)", "var(--k2)", "var(--k3)", "var(--k4)", "var(--k5)"];
  var box = document.querySelector(".karte-box");
  var t10 = el("div", { "class": "top10" }, box);
  var t10h = el("h3", {}, t10);
  var ol = el("ol", {}, t10);
  var rang = {};
  function zeichneKennzahl() {
    var liste = rangliste(metrik);
    rang = {};
    liste.forEach(function (p, i) { rang[p.id] = i + 1; });
    K.plr.forEach(function (f) { pfade[f.id].setAttribute("class", "plr c" + klasse(plrById[f.id][metrik.feld]) + (f.id === aktiv ? " aktiv" : "")); });
    svg.setAttribute("aria-label", "Karte Berlins mit 542 Planungsräumen, Kennzahl: " + metrik.titel + ". Die größten Werte haben " +
      liste.slice(0, 3).map(function (p) { return p.name + " (" + p.bezirk + ", " + n(p[metrik.feld]) + ")"; }).join(", ") +
      ". Alle Werte sind über die Auswahl, die Liste und die CSV-Datei auch ohne Karte erreichbar.");
    lgTitel.textContent = metrik.titel + ":";
    kl.innerHTML = "";
    var g = metrik.grenzen;
    var labels = ["0"];
    for (var i = 1; i < g.length; i++) labels.push(n(g[i - 1] + 1) + " bis " + n(g[i]));
    labels.push("über " + n(g[g.length - 1]));
    labels.forEach(function (t, j) {
      var k = el("span", { "class": "klasse" }, kl);
      var f = el("span", { "class": "feld" + (j === 0 ? " null" : "") }, k); f.style.background = farben[j];
      el("span", { "class": "wert", text: t }, k);
    });
    document.getElementById("karte-quelle").textContent = "Fläche: " + metrik.titel + " Luftlinie, je Planungsraum (LOR 2021). " +
      "Punkte: öffentliche Toiletten laut Datensatz (ohne reine Pissoirs und Veranstaltungstoiletten), Spielplätze ohne Toilette in " + R + " m, Vorschläge aus diesem Projekt.";
    t10h.textContent = "Die zehn Planungsräume mit der größten Lücke: " + metrik.kurz;
    ol.innerHTML = "";
    liste.slice(0, 10).forEach(function (p) {
      var li = el("li", {}, ol);
      var b = el("button", { type: "button", "class": "linkknopf", text: p.name + " (" + p.bezirk + ")" }, li);
      el("span", { "class": "top10-wert", text: n(p[metrik.feld]) + " " + metrik.kurz + ", " + (p.toiletten === 1 ? "1 Toilette" : p.toiletten + " Toiletten") + " im Planungsraum" }, li);
      b.addEventListener("click", function () { waehle(p.id, true); document.getElementById("details").focus(); });
    });
    if (aktiv) zeigeDetails(aktiv);
  }
  var kz = document.getElementById("kennzahl");
  METRIKEN.forEach(function (m, i) { el("option", { value: String(i), text: m.option }, kz); });
  kz.addEventListener("change", function () { metrik = METRIKEN[+kz.value] || METRIKEN[0]; zeichneKennzahl(); });

  /* Auswahl und Details */
  var sel = document.getElementById("plr-wahl");
  var nachBezirk = {};
  D.planungsraeume.forEach(function (p) { (nachBezirk[p.bez_nr + " " + p.bezirk] = nachBezirk[p.bez_nr + " " + p.bezirk] || []).push(p); });
  Object.keys(nachBezirk).sort().forEach(function (k) {
    var og = el("optgroup", { label: k.slice(3) }, sel);
    nachBezirk[k].sort(function (a, b) { return a.name.localeCompare(b.name, "de"); }).forEach(function (p) {
      el("option", { value: p.id, text: p.name }, og);
    });
  });
  sel.addEventListener("change", function () { if (sel.value) waehle(sel.value, false); });
  var zoomKnopf = document.getElementById("zoom"), gezoomt = false;
  function setzeAusschnitt() {
    if (gezoomt && aktiv) {
      var bb = bezPfade[plrById[aktiv].bezirk].getBBox(), pad = Math.max(bb.width, bb.height) * 0.06;
      var x0 = bb.x - pad, y0 = bb.y - pad, w0 = bb.width + 2 * pad, h0 = bb.height + 2 * pad, ar = K.breite / K.hoehe;
      if (w0 / h0 < ar) { var nw = h0 * ar; x0 -= (nw - w0) / 2; w0 = nw; } else { var nh = w0 / ar; y0 -= (nh - h0) / 2; h0 = nh; }
      svg.setAttribute("viewBox", x0 + " " + y0 + " " + w0 + " " + h0);
      zoomKnopf.textContent = "Ganz Berlin zeigen";
    } else {
      svg.setAttribute("viewBox", "0 0 " + K.breite + " " + K.hoehe);
      zoomKnopf.textContent = aktiv ? "Auf " + plrById[aktiv].bezirk + " zoomen" : "Auf Bezirk zoomen";
    }
    skaliereMarker();
  }
  zoomKnopf.addEventListener("click", function () { gezoomt = !gezoomt; setzeAusschnitt(); });
  var det = document.getElementById("details");
  det.setAttribute("tabindex", "-1");
  var aktiv = null;
  function zeigeDetails(id) {
    var p = plrById[id];
    var vs = vorschlagByPlr[id] || [];
    det.innerHTML = "";
    el("h3", { id: "details-titel", text: p.name }, det);
    el("p", { text: "Bezirksregion " + p.bzr + ", Bezirk " + p.bezirk }, det);
    var dl = el("dl", {}, det);
    [["Einwohner", n(p.einwohner)], ["davon ab 65", n(p.ab65)], ["davon unter 6", n(p.unter6)],
     ["Ab 65 ohne barrierefreie Toilette in " + R + " m", n(p.luecke65_bf)],
     ["Ab 65 ohne jede Toilette in " + R + " m", n(p.luecke65_alle)],
     ["Unter 6 ohne Wickeltisch in " + R + " m", n(p.lueckeu6_wt)],
     ["Öffentliche Toiletten im Planungsraum", n(p.toiletten)],
     ["davon barrierefrei", n(p.toiletten_bf)],
     ["Spielplätze ohne Toilette in " + R + " m", n(p.spielplaetze_ohne) + " von " + n(p.spielplaetze)],
     ["Rang nach Kennzahl (1 = größte Lücke)", p[metrik.feld] > 0 ? rang[id] + " von " + D.planungsraeume.length : "keine Lücke"]].forEach(function (r) {
      el("dt", { text: r[0] }, dl); el("dd", { text: r[1] }, dl);
    });
    if (vs.length) {
      el("p", { text: "Hier liegt " + vs.map(function (v) { return vName(v) + " (" + n(v.neu_ab65) + " Menschen ab 65 neu erreicht)"; }).join(", ") + "." }, det);
    }
    if (p.einwohner === 0) el("p", { text: "In diesem Planungsraum sind keine Einwohner gemeldet." }, det);
  }
  function waehle(id, vonKarte) {
    var p = plrById[id]; if (!p) return;
    if (aktiv && pfade[aktiv]) pfade[aktiv].classList.remove("aktiv");
    aktiv = id;
    var path = pfade[id]; path.classList.add("aktiv"); gP.appendChild(path);
    if (vonKarte) sel.value = id;
    if (history.replaceState) history.replaceState(null, "", "#plr=" + id);
    zoomKnopf.disabled = false; setzeAusschnitt();
    zeigeDetails(id);
  }
  zeichneKennzahl();
  var m = /plr=(\d{8})/.exec(location.hash);
  if (m && plrById[m[1]]) { sel.value = m[1]; waehle(m[1], false); }

  /* ---------- Tabellen ---------- */
  function tabelle(ziel, caption, spalten, zeilen) {
    var t = el("table", {}, ziel);
    el("caption", { text: caption }, t);
    var tr = el("tr", {}, el("thead", {}, t));
    var tb = el("tbody", {}, t);
    var sortKey = null, asc = true;
    spalten.forEach(function (s, i) {
      var th = el("th", { scope: "col", "class": s.zahl ? "zahl" : "" }, tr);
      var b = el("button", { type: "button", text: s.titel }, th);
      b.addEventListener("click", function () {
        asc = sortKey === i ? !asc : !s.zahl; sortKey = i;
        tr.querySelectorAll("th").forEach(function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", asc ? "ascending" : "descending");
        zeilen.sort(function (a, b2) {
          var x = s.wert(a), y = s.wert(b2);
          var c = typeof x === "number" ? x - y : String(x).localeCompare(String(y), "de");
          return asc ? c : -c;
        });
        fuelle();
      });
    });
    function fuelle() {
      tb.innerHTML = "";
      zeilen.forEach(function (z) {
        var r = el("tr", {}, tb);
        spalten.forEach(function (s, i) {
          var c = el(i === 0 ? "th" : "td", { "class": s.zahl ? "zahl" : "" }, r);
          if (i === 0) c.setAttribute("scope", "row");
          if (s.html) c.innerHTML = s.html(z); else c.textContent = s.anzeige ? s.anzeige(z) : s.wert(z);
        });
      });
    }
    fuelle();
    return t;
  }
  function osm(lat, lon, text) {
    return '<a href="https://www.openstreetmap.org/?mlat=' + lat + "&mlon=" + lon + "#map=17/" + lat + "/" + lon +
      '" rel="noopener">Karte<span class="sr-only"> für ' + esc(text) + "</span></a>";
  }

  /* Diagramme in echter Containerbreite zeichnen, damit Schrift auf dem Handy lesbar bleibt */
  function antwortend(id, zeichne) {
    var ziel = document.getElementById(id), zuletzt = 0, timer = null;
    function los() {
      var b = ziel.clientWidth || 760;
      if (Math.abs(b - zuletzt) < 30) return;
      zuletzt = b; ziel.innerHTML = ""; zeichne(b);
    }
    los();
    window.addEventListener("resize", function () { clearTimeout(timer); timer = setTimeout(los, 150); });
  }

  /* ---------- Bezirke: Balken ---------- */
  var bz = D.bezirke.filter(function (b) { return b.anteil_ab65_mit_bf !== null; })
    .sort(function (a, b) { return a.anteil_ab65_mit_bf - b.anteil_ab65_mit_bf; });
  var schlecht = bz[0], gut = bz[bz.length - 1];
  var proEw = D.bezirke.slice().sort(function (a, b) { return a.toiletten_je_10000 - b.toiletten_je_10000; });
  document.getElementById("bezirke-intro").textContent =
    "In " + schlecht.bezirk + " hat nur " + pct(schlecht.anteil_ab65_mit_bf) + " der Menschen ab 65 eine barrierefreie öffentliche Toilette in " + R +
    " m, in " + gut.bezirk + " sind es " + pct(gut.anteil_ab65_mit_bf) + ". Auf 10.000 Einwohner kommen in " + proEw[0].bezirk + " " +
    proEw[0].toiletten_je_10000.toLocaleString("de-DE") + " öffentliche Toiletten, in " + proEw[proEw.length - 1].bezirk + " " +
    proEw[proEw.length - 1].toiletten_je_10000.toLocaleString("de-DE") + ". Nach " + bz[0].bezirk + " haben " + bz[1].bezirk + " (" + pct(bz[1].anteil_ab65_mit_bf) + ") und " + bz[2].bezirk +
    " (" + pct(bz[2].anteil_ab65_mit_bf) + ") die niedrigsten Anteile.";
  document.getElementById("bezirke-quelle").textContent = "Anteil der Menschen ab 65, die eine barrierefreie öffentliche Toilette in höchstens " + R +
    " m Luftlinie haben. Sortiert vom niedrigsten Anteil.";
  function balken(breite) {
    var schmal = breite < 560;
    var W = schmal ? Math.max(260, breite) : 760, L = schmal ? 0 : 200, Rr = schmal ? 48 : 60, Z = schmal ? 44 : 32, B = schmal ? 16 : 18, top = 26;
    var H = top + bz.length * Z + 8;
    var c = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "group",
      "aria-label": "Balkendiagramm: Anteil der Menschen ab 65 mit barrierefreier Toilette in " + R + " m, je Bezirk. " +
        bz.map(function (b) { return b.bezirk + " " + pct(b.anteil_ab65_mit_bf); }).join(", ") }, document.getElementById("bezirke-chart"));
    var x = function (v) { return L + v * (W - L - Rr); };
    [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
      sv("line", { x1: x(t), x2: x(t), y1: top - 6, y2: H - 8, "class": t === 0 ? "basis" : "raster" }, c);
      sv("text", { x: x(t), y: 14, "text-anchor": schmal && t === 0 ? "start" : "middle", "class": "achse-text", text: pct(t) }, c);
    });
    bz.forEach(function (b, i) {
      var y = schmal ? top + i * Z + 22 : top + i * Z + (Z - B) / 2, w = Math.max(x(b.anteil_ab65_mit_bf) - L, 2);
      var g = sv("g", { "class": "zeile", tabindex: "0", role: "img",
        "aria-label": b.bezirk + ": " + pct(b.anteil_ab65_mit_bf) + " mit barrierefreier Toilette in " + R + " m, " + n(b.ab65) + " Menschen ab 65, " + b.toiletten_bf + " barrierefreie Toiletten" }, c);
      sv("rect", { x: 0, y: top + i * Z, width: W, height: Z, "class": "zeilen-rahmen" }, g);
      if (schmal) sv("text", { x: 0, y: top + i * Z + 16, text: b.bezirk, "font-size": 14 }, g);
      else sv("text", { x: L - 10, y: y + B / 2 + 5, "text-anchor": "end", text: b.bezirk, "font-size": 14 }, g);
      var r = Math.min(4, w / 2);
      sv("path", { "class": "balken", d: "M" + L + " " + y + "h" + (w - r) + "a" + r + " " + r + " 0 0 1 " + r + " " + r +
        "v" + (B - 2 * r) + "a" + r + " " + r + " 0 0 1 " + (-r) + " " + r + "h" + (-(w - r)) + "z" }, g);
      sv("text", { x: L + w + 6, y: y + B / 2 + 5, text: pct(b.anteil_ab65_mit_bf), "font-size": 13 }, g);
      var tipText = "<strong>" + esc(b.bezirk) + "</strong>" + n(b.ab65) + " Menschen ab 65<br>" +
        n(b.ab65 - b.luecke65_bf) + " davon mit barrierefreier Toilette in " + R + " m<br>" + b.toiletten + " öffentliche Toiletten, " + b.toiletten_bf + " barrierefrei";
      g.addEventListener("pointermove", function (ev) { zeigeTip(ev, tipText); });
      g.addEventListener("pointerleave", versteckeTip);
      g.addEventListener("focus", function () { zeigeTip(punktVon(g.querySelector(".balken")), tipText); });
      g.addEventListener("blur", versteckeTip);
    });
  }
  antwortend("bezirke-chart", balken);
  tabelle(document.getElementById("bezirke-tabelle"), "Kennzahlen je Bezirk (Spaltenköpfe sortieren die Tabelle)", [
    { titel: "Bezirk", wert: function (b) { return b.bezirk; } },
    { titel: "Ab 65", zahl: 1, wert: function (b) { return b.ab65; }, anzeige: function (b) { return n(b.ab65); } },
    { titel: "davon ohne barrierefreie Toilette in " + R + " m", zahl: 1, wert: function (b) { return b.luecke65_bf; }, anzeige: function (b) { return n(b.luecke65_bf); } },
    { titel: "Anteil mit", zahl: 1, wert: function (b) { return b.anteil_ab65_mit_bf || 0; }, anzeige: function (b) { return b.anteil_ab65_mit_bf === null ? "keine" : pct(b.anteil_ab65_mit_bf); } },
    { titel: "Unter 6 ohne Wickeltisch", zahl: 1, wert: function (b) { return b.lueckeu6_wt; }, anzeige: function (b) { return n(b.lueckeu6_wt); } },
    { titel: "Toiletten", zahl: 1, wert: function (b) { return b.toiletten; } },
    { titel: "davon barrierefrei", zahl: 1, wert: function (b) { return b.toiletten_bf; } },
    { titel: "Toiletten je 10.000 Einwohner", zahl: 1, wert: function (b) { return b.toiletten_je_10000 || 0; }, anzeige: function (b) { return (b.toiletten_je_10000 || 0).toLocaleString("de-DE"); } },
    { titel: "Spielplätze ohne Toilette", zahl: 1, wert: function (b) { return b.spielplaetze_ohne; }, anzeige: function (b) { return b.spielplaetze_ohne + " von " + b.spielplaetze; } }
  ], D.bezirke.slice());

  /* ---------- Umbau oder Neubau: Kurve mit zwei Reihen ---------- */
  var U = D.umbau, N = D.neubau, uL = U[U.length - 1], nL = N[N.length - 1];
  var summe = (uL ? uL.kumuliert : 0) + (nL ? nL.kumuliert : 0);
  document.getElementById("vorschlag-intro").textContent =
    "Wie lässt sich die Lücke am schnellsten verkleinern? Variante 1: bestehende, nicht barrierefreie Anlagen in öffentlicher Verantwortung umbauen (" +
    S.umbau_kandidaten + " kommen laut Datensatz in Frage). Variante 2: neue barrierefreie Toiletten in den Wohngebieten. Beide Male wählt ein einfaches, nachvollziehbares Verfahren " +
    "nacheinander den Standort, der die meisten Menschen ab 65 ohne barrierefreie Toilette in " + R + " m neu erreicht. " +
    U.length + " Umbauten erreichen " + n(uL.kumuliert) + " Menschen, " + N.length + " neue Standorte " + n(nL.kumuliert) + ". " +
    "Selbst beides zusammen erreicht höchstens " + n(summe) + " von " + n(S.ab65_ohne_bf) + " (" + pct(summe / S.ab65_ohne_bf) + "). " +
    "Würden alle " + S.umbau_kandidaten + " Anlagen umgebaut, hätten " + n(S.umbau_alle_ab65) + " Ältere (" + pct(S.umbau_alle_ab65 / S.ab65_ohne_bf) +
    ") danach eine barrierefreie Toilette in " + R + " m: Die meisten Betroffenen wohnen dort, wo es heute gar keine öffentliche Anlage gibt, die sich umbauen ließe.";
  document.getElementById("kurve-quelle").textContent = "Menschen ab 65, die durch die gewählten Standorte neu eine barrierefreie Toilette in " + R +
    " m hätten. Durchgezogene Linie mit Kreisen: neue Standorte. Gestrichelte Linie mit Quadraten: Umbau bestehender Anlagen. Gieriges Auswahlverfahren, Schritt für Schritt.";
  function kurve(breite) {
    var schmal = breite < 560;
    var W = schmal ? Math.max(260, breite) : 760, H = schmal ? 260 : 300, L = schmal ? 48 : 64, Rr = schmal ? 14 : 150, T = 16, Bm = 40,
      kmax = Math.max(U.length, N.length);
    var ymax = Math.ceil(Math.max(uL.kumuliert, nL.kumuliert) / 5000) * 5000;
    var x = function (k) { return L + k / kmax * (W - L - Rr); };
    var y = function (v) { return T + (1 - v / ymax) * (H - T - Bm); };
    var c = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", tabindex: "0", "class": "fokusbar", "aria-describedby": "kurve-hilfe",
      "aria-label": "Liniendiagramm: Mit 1, 5 und " + kmax + " neuen Standorten werden " +
        [1, 5, kmax].map(function (k) { return n(N[k - 1].kumuliert); }).join(", ") + " Menschen ab 65 neu erreicht, mit 1, 5 und " + kmax + " Umbauten " +
        [1, 5, kmax].map(function (k) { return n(U[k - 1].kumuliert); }).join(", ") + "." }, document.getElementById("kurve"));
    for (var t = 0; t <= ymax; t += ymax / 4) {
      sv("line", { x1: L, x2: W - Rr, y1: y(t), y2: y(t), "class": t === 0 ? "basis" : "raster" }, c);
      sv("text", { x: L - 8, y: y(t) + 4, "text-anchor": "end", "class": "achse-text", text: n(t) }, c);
    }
    for (var k = 0; k <= kmax; k += 2) sv("text", { x: x(k), y: H - Bm + 18, "text-anchor": "middle", "class": "achse-text", text: k }, c);
    sv("text", { x: (L + W - Rr) / 2, y: H - 4, "text-anchor": "middle", "class": "achse-text", text: "Anzahl Standorte" }, c);
    function reihe(V, zwei, name) {
      var pts = [{ k: 0, y: 0 }].concat(V.map(function (v) { return { k: v.rang, y: v.kumuliert }; }));
      var d = pts.map(function (p, i) { return (i ? "L" : "M") + x(p.k).toFixed(1) + " " + y(p.y).toFixed(1); }).join("");
      sv("path", { d: d, "class": "linie" + (zwei ? " zwei" : "") }, c);
      pts.slice(1).forEach(function (p) {
        if (zwei) sv("rect", { x: x(p.k) - 4, y: y(p.y) - 4, width: 8, height: 8, "class": "punkt zwei" }, c);
        else sv("circle", { cx: x(p.k), cy: y(p.y), r: 4, "class": "punkt" }, c);
      });
      var last = V[V.length - 1];
      if (schmal) sv("text", { x: x(last.rang), y: y(last.kumuliert) + (zwei ? 40 : -10), "text-anchor": "end", "class": "reihen-label", text: name + ": " + n(last.kumuliert) }, c);
      else sv("text", { x: x(last.rang) + 10, y: y(last.kumuliert) + 5, "class": "reihen-label", text: name + ": " + n(last.kumuliert) }, c);
    }
    reihe(N, false, "Neu bauen");
    reihe(U, true, "Umbauen");
    var kreuz = sv("line", { y1: T, y2: H - Bm, "class": "fadenkreuz", visibility: "hidden" }, c);
    var treffer = sv("rect", { x: L, y: T, width: W - L - Rr, height: H - T - Bm, fill: "transparent" }, c);
    var status = el("p", { "class": "sr-only", "aria-live": "polite" }, document.getElementById("kurve"));
    el("p", { "class": "sr-only", id: "kurve-hilfe", text: "Mit den Pfeiltasten links und rechts die Schritte durchgehen." }, document.getElementById("kurve"));
    var kAktiv = 0;
    function text(k) {
      var nv = N[k - 1], uv = U[k - 1];
      return [nv ? k + " neue Standorte: " + n(nv.kumuliert) + " Menschen ab 65 neu erreicht (Nr. " + k + ": " + nv.planungsraum + ", plus " + n(nv.neu_ab65) + ")" : "",
              uv ? k + " Umbauten: " + n(uv.kumuliert) + " (Nr. " + k + ": " + uv.standort + ", plus " + n(uv.neu_ab65) + ")" : ""];
    }
    function zeigeSchritt(k, ev) {
      kAktiv = k;
      kreuz.setAttribute("x1", x(k)); kreuz.setAttribute("x2", x(k)); kreuz.setAttribute("visibility", "visible");
      if (!ev) {
        var bx = c.getBoundingClientRect();
        ev = { clientX: bx.left + x(k) * bx.width / W, clientY: bx.top + y(N[k - 1].kumuliert) * bx.height / H };
      }
      var tx = text(k);
      zeigeTip(ev, "<strong>" + k + " Standorte</strong>" + esc(tx[0]) + "<br>" + esc(tx[1]));
      return tx;
    }
    function verstecke() { kreuz.setAttribute("visibility", "hidden"); versteckeTip(); }
    treffer.addEventListener("pointermove", function (ev) {
      var bx = c.getBoundingClientRect(), sx = (ev.clientX - bx.left) * W / bx.width;
      zeigeSchritt(Math.max(1, Math.min(kmax, Math.round((sx - L) / (W - L - Rr) * kmax))), ev);
    });
    treffer.addEventListener("pointerleave", verstecke);
    c.addEventListener("keydown", function (ev) {
      var k = kAktiv || 0;
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") k = Math.min(kmax, k + 1);
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") k = Math.max(1, k - 1);
      else if (ev.key === "Home") k = 1;
      else if (ev.key === "End") k = kmax;
      else if (ev.key === "Escape") { verstecke(); return; }
      else return;
      ev.preventDefault();
      status.textContent = zeigeSchritt(k).join(". ") + ".";
    });
    c.addEventListener("blur", function () { kAktiv = 0; verstecke(); });
  }
  antwortend("kurve", kurve);
  tabelle(document.getElementById("umbau-tabelle"), "Umbau zur barrierefreien Toilette: die " + U.length + " wirksamsten Anlagen", [
    { titel: "Rang", zahl: 1, wert: function (v) { return v.rang; }, anzeige: function (v) { return "U" + v.rang; } },
    { titel: "Anlage", wert: function (v) { return v.standort; } },
    { titel: "Art", wert: function (v) { return v.kategorie; } },
    { titel: "Bezirk", wert: function (v) { return v.bezirk; } },
    { titel: "Ab 65 neu erreicht", zahl: 1, wert: function (v) { return v.neu_ab65; }, anzeige: function (v) { return n(v.neu_ab65); } },
    { titel: "Heute bis zur nächsten barrierefreien", zahl: 1, wert: function (v) { return v.abstand_heute_m; }, anzeige: function (v) { return n(v.abstand_heute_m) + " m"; } },
    { titel: "Lage", wert: function (v) { return v.lat; }, html: function (v) { return osm(v.lat, v.lon, "Umbau U" + v.rang); } }
  ], U.slice());
  tabelle(document.getElementById("neubau-tabelle"), "Neue barrierefreie Toilette: die " + N.length + " wirksamsten Suchräume", [
    { titel: "Rang", zahl: 1, wert: function (v) { return v.rang; }, anzeige: function (v) { return "N" + v.rang; } },
    { titel: "Planungsraum", wert: function (v) { return v.planungsraum; } },
    { titel: "Bezirk", wert: function (v) { return v.bezirk; } },
    { titel: "Ab 65 neu erreicht", zahl: 1, wert: function (v) { return v.neu_ab65; }, anzeige: function (v) { return n(v.neu_ab65); } },
    { titel: "davon ab 80", zahl: 1, wert: function (v) { return v.neu_ab80; }, anzeige: function (v) { return n(v.neu_ab80); } },
    { titel: "Heute bis zur nächsten barrierefreien", zahl: 1, wert: function (v) { return v.abstand_heute_m; }, anzeige: function (v) { return n(v.abstand_heute_m) + " m"; } },
    { titel: "Lage", wert: function (v) { return v.lat; }, html: function (v) { return osm(v.lat, v.lon, "Suchraum N" + v.rang); } }
  ], N.slice());

  /* ---------- Spielplätze und Parks ---------- */
  var spAnteil = D.bezirke.filter(function (b) { return b.spielplaetze > 0; })
    .sort(function (a, b) { return a.spielplaetze_ohne / a.spielplaetze - b.spielplaetze_ohne / b.spielplaetze; });
  var spGut = spAnteil[0], spSchlecht = spAnteil[spAnteil.length - 1];
  var st = document.getElementById("spiel-text");
  [
    n(S.spielplaetze_ohne_toilette) + " der " + n(S.spielplaetze) + " öffentlichen Spielplätze (" + pct(S.anteil_spielplaetze_ohne_toilette) +
      ") haben keine Toilette in " + R + " m Luftlinie, die Kinder nutzen dürfen (ohne reine Pissoirs, Veranstaltungstoiletten und Raucherlokale). " +
      "In " + spSchlecht.bezirk + " gilt das für " + spSchlecht.spielplaetze_ohne + " von " + spSchlecht.spielplaetze + " Spielplätzen, in " +
      spGut.bezirk + " für " + spGut.spielplaetze_ohne + " von " + spGut.spielplaetze + ". Auf der Karte lassen sie sich als eigene Ebene einblenden.",
    "Für Familien zählt auch der Wickeltisch: " + n(S.unter6_ohne_wickeltisch) + " Kinder unter 6 (" + pct(S.anteil_unter6_ohne_wickeltisch) +
      ") wohnen weiter als " + R + " m von einer öffentlichen Toilette mit Wickeltisch entfernt. Laut Datensatz haben " + S.wickeltisch + " der " +
      S.toiletten_fuer_alle + " Toiletten einen, bei " + S.wickeltisch_unbekannt + " fehlt die Angabe.",
    "Von den " + S.parks_gross + " Grünanlagen ab " + D.parameter.park_min_ha + " ha haben " + S.parks_ohne_toilette + " keine Toilette in der Anlage oder höchstens " +
      D.parameter.park_rand_m + " m vom Rand entfernt, zusammen " + n(S.parks_ohne_toilette_ha) + " von " + n(S.parks_gross_ha) + " ha. Die größten:"
  ].forEach(function (t) { el("p", { text: t }, st); });
  tabelle(document.getElementById("park-tabelle"), "Die " + D.parks.length + " größten Grünanlagen ohne Toilette in oder an der Anlage", [
    { titel: "Grünanlage", wert: function (p) { return p.name; } },
    { titel: "Bezirk", wert: function (p) { return p.bezirk; } },
    { titel: "Fläche", zahl: 1, wert: function (p) { return p.flaeche_ha; }, anzeige: function (p) { return p.flaeche_ha.toLocaleString("de-DE") + " ha"; } },
    { titel: "Nächste Toilette vom Rand", zahl: 1, wert: function (p) { return p.abstand_toilette_m; }, anzeige: function (p) { return n(p.abstand_toilette_m) + " m"; } },
    { titel: "Lage", wert: function (p) { return p.lat; }, html: function (p) { return osm(p.lat, p.lon, p.name); } }
  ], D.parks.slice());
  document.getElementById("park-hinweis").textContent =
    "Nicht im Datensatz sind Toiletten in Einrichtungen mit Eintritt oder eigener Verwaltung (zum Beispiel im Botanischen Garten oder auf der Pfaueninsel) " +
    "und in Gaststätten außerhalb des Kooperationsprogramms. Bei solchen Anlagen zeigt die Tabelle eine Lücke in den offenen Daten, nicht unbedingt eine fehlende Toilette.";

  /* ---------- Angebot: Öffnung, Kosten, Ausstattung ---------- */
  var oe = {};
  D.oeffnung.forEach(function (o) { oe[o.klasse] = o.anzahl; });
  var at = document.getElementById("angebot-text");
  [
    "Der Datensatz nennt " + S.toiletten_gesamt + " Anlagen. " + S.toiletten_fuer_alle + " davon sind für alle nutzbar; " + S.toiletten_pissoir +
      " sind reine Pissoirs und " + S.toiletten_veranstaltung + " öffnen nur bei Veranstaltungen. " + S.wall + " der für alle nutzbaren Toiletten betreibt die Wall GmbH.",
    "Rund um die Uhr offen sind " + S.rund_um_die_uhr + ", kostenlos " + S.kostenlos + ". Alles zugleich, barrierefrei, rund um die Uhr und kostenlos, bieten " +
      S.bf_24h_kostenlos + " Toiletten. Wer abends oder nachts eine barrierefreie Toilette braucht, hat es noch schwerer: " + n(S.ab65_ohne_bf24) +
      " Menschen ab 65 haben keine barrierefreie, rund um die Uhr geöffnete Toilette in " + R + " m. Keine kostenlose Toilette in " + R + " m haben " +
      n(S.ab65_ohne_kostenlos) + " Menschen ab 65.",
    "Bei " + S.barrierefrei_unbekannt + " Anlagen fehlt die Angabe zur Barrierefreiheit, bei " + (oe["keine Angabe"] || 0) +
      " die Betriebszeit. Diese Lücken stehen auch im Datenfeedback dieses Beitrags."
  ].forEach(function (t) { el("p", { text: t }, at); });
  var fa = S.toiletten_fuer_alle;
  tabelle(document.getElementById("angebot-tabelle"), "Was die " + fa + " für alle nutzbaren Toiletten laut Datensatz bieten", [
    { titel: "Merkmal", wert: function (r) { return r[0]; } },
    { titel: "Anzahl", zahl: 1, wert: function (r) { return r[1]; } },
    { titel: "Anteil", zahl: 1, wert: function (r) { return r[1] / fa; }, anzeige: function (r) { return pct(r[1] / fa); } }
  ], [
    ["Barrierefrei nach DIN 18040-1", S.barrierefrei], ["nicht barrierefrei", S.barrierefrei_nein], ["teilweise barrierefrei", S.barrierefrei_teil],
    ["Barrierefreiheit unbekannt", S.barrierefrei_unbekannt], ["Rund um die Uhr geöffnet", oe["rund um die Uhr"] || 0],
    ["Zu bestimmten Zeiten geöffnet", oe["zu bestimmten Zeiten"] || 0], ["Nur zu Anlässen (Trauerfeier, mit Schlüssel)", oe["nur zu Anlässen"] || 0],
    ["Betriebszeit unbekannt", oe["keine Angabe"] || 0], ["Kostenlos", S.kostenlos], ["Mit Wickeltisch (ohne Raucherlokale)", S.wickeltisch],
    ["Barrierefrei, rund um die Uhr und kostenlos", S.bf_24h_kostenlos]
  ]);

  /* ---------- Methode ---------- */
  var me = document.getElementById("methode");
  [
    "Grundlage sind vier Datensätze von daten.berlin.de (fünf Ebenen), abgerufen über die offenen WFS-Schnittstellen des Landes Berlin: Öffentliche Toiletten, " +
      "Einwohnerdichte 2025 mit Altersgruppen, der Grünanlagenbestand mit den öffentlichen Spielplätzen und die Planungsräume (LOR 2021).",
    "Für jeden bewohnten Block aus der Einwohnerdichte 2025 (" + n(S.bloecke_bewohnt) + " Blöcke, " + n(S.einwohner) + " Einwohner) nimmt die Auswertung einen Punkt " +
      "innerhalb des Blocks und misst die Luftlinie zur nächsten öffentlichen Toilette, getrennt nach Merkmalen: für alle nutzbar, barrierefrei, mit Wickeltisch, " +
      "rund um die Uhr geöffnet, kostenlos. Die Grenze von " + R + " m entspricht dem größten Einzugsbereich, den der Umweltatlas für wohnungsnahe Grünanlagen ansetzt; " +
      "ein Vergleich mit 300 und 1.000 m steht unten.",
    "Für alle nutzbar heißt: keine reinen Pissoirs und keine Veranstaltungstoiletten. Für Kinder zählen zusätzlich die " + S.toiletten_ab18 +
      " Raucherlokale nicht, die erst ab 18 zugänglich sind. Barrierefrei heißt: Feld „barrierefrei“ gleich „ja“ (DIN 18040-1); „barrierearm“ zählt nicht. " +
      "Betriebszeiten werden aus dem Freitext in vier Klassen eingeteilt; „rund um die Uhr“ heißt: Der Text beginnt mit „24h“.",
    "Spielplätze und Grünanlagen: gemessen wird der Abstand der Fläche, nicht ihres Mittelpunkts, zur nächsten Toilette. Grünanlagen ab " + D.parameter.park_min_ha +
      " ha gelten als Orte für längere Aufenthalte; sie zählen als versorgt, wenn eine Toilette in der Anlage oder höchstens " + D.parameter.park_rand_m + " m vom Rand liegt.",
    "Vorschläge: gieriges Maximum-Coverage-Verfahren. Bedarf sind die Menschen ab 65 ohne barrierefreie Toilette in " + R + " m. Kandidaten für den Umbau sind die " +
      S.umbau_kandidaten + " nicht barrierefreien Anlagen in öffentlicher Verantwortung (Kategorien Bestand im ToiV, Park oder autarke, Sanitärcontainer, öffentliches Gebäude, Friedhof, Forsten und im Straßenland); " +
      "Kandidaten für neue Toiletten sind die Punkte aller bewohnten Blöcke. Die Berechnung ist ein Python-Skript (numpy, scipy, shapely) und liegt mit Tests im Quellcode."
  ].forEach(function (t) { el("p", { text: t }, me); });
  var gr = document.getElementById("grenzen");
  [
    "Luftlinie ist kürzer als der echte Fußweg. Wer an einer breiten Straße, an Bahngleisen oder am Wasser wohnt, läuft oft weiter. Für sich genommen macht das die Lücke eher kleiner, als sie ist; fehlende Toiletten im Datensatz (siehe unten) wirken in die andere Richtung.",
    "Ein Block wird durch einen Punkt vertreten. Bei großen Blöcken kann ein Teil der Bewohner näher oder weiter weg wohnen.",
    "Wie viele Menschen in einem Block auf eine barrierefreie Toilette angewiesen sind, steht in keinem offenen Datensatz. Menschen ab 65 dienen als Näherung, weil Einschränkungen beim Gehen mit dem Alter häufiger werden. Für Wickeltische dienen Kinder unter 6 als Näherung; kleinere Altersgruppen gibt es je Block nicht.",
    "Der Datensatz enthält vor allem Anlagen der Wall GmbH, Kooperationstoiletten und Toiletten in öffentlichen Gebäuden. Toiletten in Kaufhäusern, Gaststätten, Bahnhöfen außerhalb des Datensatzes oder in Einrichtungen mit Eintritt fehlen; dort können die Lücken kleiner sein.",
    "Toiletten in Bürgerämtern, Bibliotheken oder auf Friedhöfen sind nur zu deren Öffnungszeiten nutzbar, zählen aber in der Grundauswertung mit. Die Auswertung „rund um die Uhr“ zeigt den Unterschied.",
    "Laut Datensatzbeschreibung können Positionen wegen der Erfassungsgenauigkeit abweichen. Einwohner stammen aus der Einwohnerdichte 2025, Toiletten, Spielplätze und Grünanlagen vom Abrufdatum.",
    "Die Vorschläge ersetzen keine Standortplanung: Leitungen, Gehwegbreite, Eigentum, Denkmalschutz und Kosten sind in den offenen Daten nicht enthalten."
  ].forEach(function (t) { el("li", { text: t }, gr); });
  tabelle(document.getElementById("sensitivitaet"), "Lücken je nach Entfernungsgrenze (Luftlinie)", [
    { titel: "Grenze", zahl: 1, wert: function (s) { return s.radius_m; }, anzeige: function (s) { return n(s.radius_m) + " m"; } },
    { titel: "Ab 65 ohne barrierefreie Toilette", zahl: 1, wert: function (s) { return s.ab65_ohne_bf; }, anzeige: function (s) { return n(s.ab65_ohne_bf); } },
    { titel: "Anteil", zahl: 1, wert: function (s) { return s.anteil_bf; }, anzeige: function (s) { return pct(s.anteil_bf); } },
    { titel: "Ab 65 ohne jede Toilette", zahl: 1, wert: function (s) { return s.ab65_ohne_toilette; }, anzeige: function (s) { return n(s.ab65_ohne_toilette); } },
    { titel: "Unter 6 ohne Wickeltisch", zahl: 1, wert: function (s) { return s.unter6_ohne_wickeltisch; }, anzeige: function (s) { return n(s.unter6_ohne_wickeltisch); } },
    { titel: "Spielplätze ohne Toilette", zahl: 1, wert: function (s) { return s.spielplaetze_ohne; }, anzeige: function (s) { return n(s.spielplaetze_ohne); } }
  ], D.sensitivitaet.slice());
  var ql = document.getElementById("quellen");
  D.quellen.forEach(function (q) {
    var li = el("li", {}, ql);
    el("a", { href: q.portal, text: q.title }, li);
    el("span", { text: ": " + q.credit + ". Lizenz: " + q.license + ". Abruf über " + q.wfs }, li);
  });
})();
