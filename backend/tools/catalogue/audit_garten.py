"""Garten audit (1 January 2027): eighteen jobs the trade was missing.

The gardener's hour, slabs, feeding a lawn, the yearly visit to an irrigation
system, a garden gate, planting, edging stones, repairs of paving and fences,
digging out a shrub, a tree check with a report, a garden plan, shaping the
ground, a natural stone wall, getting the garden ready for winter, graves,
meadows and pond care. The Gartenpflege of a whole year is a package
(`bundles.py`, "garten_jahrespflege"), because it is a list of these visits.
What was wrong in the jobs that existed is fixed where it stood
(garten_deep.py, garten_gold.py, pricing.py, export.py).

**Bands.** Only where a page prices the job in that country. Every page was
opened on 1 January 2027; the figure is what the page states. Where a country
has no page the band stays None, the confidence is "low" and the job names the
country in `offer_without_band`: the card then shows no market range.

**Hours.** No page states working times, so every hour range below is an
estimate of this audit unless a line names another job of the catalogue it is
taken from. Material without a page is marked "est.". Both are corrected by
the business's own accepted quotes.

**Keys.** Question keys are prefixed per job and priced inline; alljobs.py
asserts that no key here is priced in `pricing.PRICING`.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from garten_deep import G, S_BAUM, S_GALA, S_PFL, Q_LEITUNGEN
from garten_gold import AM_GRUEN, CI_BEET, DAIBAU_GRUEN, DAIBAU_TEICH, _weg

BOTH = ["AT", "DE"]


def _s(url, figure, unit, as_of, vat, country):
    """One structured source (see sources.py)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


_DB = "https://www.daibau.at/baukostenrechner/"
_CI = "https://www.clean-invoice.com/wissen/gewerke/"
_HJ = "https://www.hausjournal.net/"
_AM = "https://angebots-meister.de/blog/galabau-preise-2026"


def _am(figure, unit):
    return _s(_AM, figure, unit, "2026-12-21", "net", "DE")


def _db(page, figure, unit, as_of="2027"):
    return _s(_DB + page, figure, unit, as_of, "unknown", "AT")


def _ci(page, figure, unit, as_of="2026-03-05"):
    return _s(_CI + page, figure, unit, as_of, "unknown", "DE")


MJ_STUNDE = _s("https://meister-job.de/was-kosten-gartenpflege/",
               "Helfer 15–25, Gärtner 25–40, Landschaftsgärtner 35–60 €/h; Geräte 10–150 € "
               "pauschal", "h", "2026-10-18", "net", "DE")
LOKALI = _s("https://lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich",
            "Betrieb in Wien: Rasen 30, Hecke 35, Unkraut 25 €/h; Steiermark ab 50 € je Einsatz",
            "h", "2026-12-07", "unknown", "AT")
KALB = _s("https://garten-kalb.de/unsere-preise",
          "Baumkontrolle Einzelbaum nach FLL mit Kontrollbericht 70 €, jeder weitere 25 €, "
          "zuzüglich Anfahrt", "Stk", "2027", "net", "DE")


def _leitungen():
    return replace(Q_LEITUNGEN)


def _pick(key, label, options, default, **kw):
    return Q(key, label, "choice", options=options, default=default, affects="variant", **kw)


def _num(key, label, unit, default, **kw):
    return Q(key, label, "number", unit=unit, affects="variant", default=default, **kw)


def _mat(key, label, unit, rng, **kw):
    return Op(key, label, unit, (0.0, 0.0), kind=kw.pop("kind", "material"),
              material_per_unit=rng, **kw)


def _job(key, label, unit, **kw):
    kw.setdefault("segment", S_GALA)
    kw.setdefault("messy", False)
    kw.setdefault("rate_trade", "galabau")
    kw.setdefault("confidence", "low")
    at, de = kw.pop("at", None), kw.pop("de", None)
    return J(key=f"garten.{key}", trade="garten", group=G, label_de=label, unit=unit,
             market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de)) if b is None], **kw)


def _gruen(key):
    """Green waste by the m³ (20-40 EUR, as on garten.gruenschnitt_abholung)."""
    return Op("gruengut", "Grünschnitt abfahren und entsorgen, je m³", "m³", (0.25, 0.40),
              material_per_unit=(20, 40), qty_from=key)


# ── The gardener's hour ──────────────────────────────────────────────────
# One hour ordered is one hour billed, as on montage.stunde. Upkeep runs at
# the Gartenpflege rate, building at the GaLaBau rate. DE 25-60 net: the
# Gärtner and the Landschaftsgärtner of meister-job.de. AT: lokali.at shows
# single firms' hours, not a range. Machines: inside the page's 10-150 EUR.
STUNDE = _job(
    "stunde", "Gärtner nach Stunden (Regie)", "h", rate_trade="garten_pflege",
    setup_hours=(0.3, 0.5), typical_size=(2, 8), de=(25, 60), sources=[MJ_STUNDE, LOKALI],
    note_keys=["regie_abrechnung"],
    guided_form=[
        Q("gs_stunden", "Geschätzte Arbeitszeit", "number", unit="h", affects="qty", default=4),
        _num("gs_personen", "Wie viele Personen", "Pers.", 1),
        _pick("gs_arbeit", "Art der Arbeit",
              [("pflege", "Pflege (jäten, schneiden, aufräumen)"),
               ("bau", "Bauen und Anlegen")], "pflege",
              drops={"bau": ["pflege"]}, adds={"bau": ["bau"]}),
        _pick("gs_geraet", "Geräte",
              [("hand", "Handwerkzeug"), ("motor", "Motorsense, Heckenschere, Säge"),
               ("haecksler", "Häcksler")], "hand",
              adds={"motor": ["motor"], "haecksler": ["haecksler"]}),
        _num("gs_gruen", "Grünschnitt mitnehmen", "m³", 0),
        Q("gs_rhythmus", "Häufigkeit", "choice", affects="note",
          options=[("einmalig", "Einmalig"), ("14_taegig", "14-tägig in der Saison"),
                   ("monatlich", "Monatlich in der Saison")], default="einmalig",
          note_if={"14_taegig": "wartungsvertrag", "monatlich": "wartungsvertrag"})],
    operations=[
        Op("pflege", "Gartenpflege, Arbeitszeit", "h", (1.0, 1.0), qty_from="each:gs_personen",
           uplift_exempt=True),
        Op("bau", "Gartenbau, Arbeitszeit", "h", (1.0, 1.0), qty_from="each:gs_personen",
           rate_trade="galabau", uplift_exempt=True),
        _mat("motor", "Motorgeräte mit Treibstoff", "psch", (20, 40), qty_from="once", kind="other"),
        _mat("haecksler", "Häcksler, Einsatz", "psch", (60, 120), qty_from="once", kind="other"),
        _gruen("gs_gruen")])

# ── Platten ──────────────────────────────────────────────────────────────
# DE 80-150 net: angebots-meister, slabs in Splitt with the base. AT 60-150:
# daibau "Steinplatten auf Schotter 60-120", its projects Wieselburg, Neufeld
# and Wien 90-150. Ground, base and bed take the hours of garten.pflaster
# without the heavy load. Slabs: hausjournal (2022) Beton 15-20, Feinsteinzeug
# 25-50, Naturstein 30-70; Stelzlager 10-20; laying bonded 40-60 against
# 30-40 loose; Randsteine in Beton 25-50 €/lfm. Joints 8-20 net.
PLATTEN = _job(
    "platten_verlegen", "Terrassen- oder Gehwegplatten verlegen", "m2", segment=S_PFL,
    setup_hours=(1.8, 3.0), typical_size=(10, 50), at=(60, 150), de=(80, 150),
    confidence="medium",
    sources=[_db("steinverlegung", "Steinplatten auf Schotter 60–120 €/m²; Feinsteinzeug-Platten "
                 "45–65; Projekte Wieselburg 100 m² 4.950–8.250, Neufeld 10 m² 900–1.500, Wien "
                 "25 m² 2.250–3.750 €", "m²"),
             _am("Terrasse Platten im Splittbett 80–150 €/m²; Altpflaster aufnehmen 6–20; "
                 "Fugenmörtel 8–20", "m²"),
             _s(_HJ + "terrassenplatten-verlegen-kosten",
                "70–180 €/m²; Platten Beton 15–20, Feinsteinzeug 25–50, Naturstein 30–70; "
                "Stelzlager 10–20; Randsteine in Beton 25–50 €/lfm", "m²", "2022-02-22",
                "unknown", "DE")],
    note_keys=["unterbau_tragfaehig", "gefaelle"],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=25),
        _pick("pv_material", "Platten",
              [("beton", "Betonplatten"), ("feinsteinzeug", "Feinsteinzeug, 2 cm"),
               ("naturstein", "Naturstein"), ("bauseits", "Sind schon da")], "beton",
              material_uplift={"feinsteinzeug": (0.90, 1.50), "naturstein": (1.50, 2.20)},
              material_uplift_ops={"feinsteinzeug": ["platten"], "naturstein": ["platten"]},
              uplift={"naturstein": (0.15, 0.30)}, uplift_ops={"naturstein": ["verlegen"]},
              drops={"bauseits": ["platten"]},
              op_labels={"feinsteinzeug": {"platten": "Feinsteinzeugplatten, 2 cm"},
                         "naturstein": {"platten": "Natursteinplatten"}}),
        _pick("pv_art", "Verlegung",
              [("splitt", "Lose im Splittbett"), ("stelzlager", "Auf Stelzlagern"),
               ("moertel", "Fest im Mörtelbett")], "splitt",
              uplift={"stelzlager": (-0.50, -0.35), "moertel": (0.35, 0.55)},
              uplift_ops={"stelzlager": ["verlegen"], "moertel": ["verlegen"]},
              adds={"stelzlager": ["stelzlager"], "moertel": ["moertel"]},
              note_if={"stelzlager": "platten_stelzlager"}),
        _pick("pv_unterbau", "Untergrund",
              [("neu", "Erde, Unterbau wird hergestellt"), ("vorhanden", "Fester Unterbau ist da")],
              "neu", drops={"vorhanden": ["aushub", "maschine", "unterbau"]}),
        Q("pv_altbelag", "Alten Plattenbelag entfernen", "bool", affects="variant", default=False,
          adds={"True": ["altbelag"]}),
        _num("pv_rand", "Randsteine", "lfm", 0),
        Q("pv_fuge", "Fugen fest verfugen", "bool", affects="variant", default=False,
          adds={"True": ["fuge"]}),
        _leitungen()],
    operations=[
        Op("aushub", "Boden ausheben und abfahren", "m2", (0.0975, 0.1625),
           debris_kg_per_unit=(400, 600), debris_type="aushub"),
        _mat("maschine", "Minibagger und Rüttelplatte", "m2", (2, 4), kind="other"),
        Op("unterbau", "Schotter einbauen und verdichten", "m2", (0.116, 0.194),
           material_per_unit=(12, 22)),
        Op("bettung", "Bettung abziehen", "m2", (0.06, 0.10), material_per_unit=(3, 6)),
        Op("verlegen", "Platten verlegen und schneiden", "m2", (0.35, 0.55)),
        _mat("platten", "Betonplatten", "m2", (15, 20), waste_factor=0.08),
        _mat("stelzlager", "Stelzlager", "m2", (10, 20)),
        _mat("moertel", "Drainagemörtel und Haftschlämme", "m2", (8, 15)),   # est.
        Op("altbelag", "Alte Platten aufnehmen und entsorgen", "m2", (0.12, 0.25),
           debris_kg_per_unit=(90, 150)),
        _mat("rand", "Randsteine in Beton setzen", "lfm", (25, 50), kind="other",
             qty_from="pv_rand"),
        Op("fuge", "Fugen mit Fugenmörtel schließen", "m2", (0.10, 0.20),
           material_per_unit=(3, 8))])

# ── Rasen düngen ─────────────────────────────────────────────────────────
# DE 0.20-0.50 €/m² with fertiliser: clean-invoice.com. Products est.
DUENGEN = _job(
    "rasen_duengen", "Rasen düngen (pro Einsatz)", "m2", rate_trade="garten_pflege",
    setup_hours=(0.4, 0.7), typical_size=(150, 600), de=(0.20, 0.50), confidence="medium",
    sources=[_ci("gartenpflege-kosten", "Rasen düngen inkl. Dünger 0,20–0,50 €/m²", "m²")],
    note_keys=["mindestpauschale", "duengen_waessern"],
    guided_form=[
        Q("flaeche", "Rasenfläche", "number", unit="m2", affects="qty", default=300),
        _pick("rd_duenger", "Dünger",
              [("mineralisch", "Rasendünger"), ("organisch", "Organischer Dünger"),
               ("herbst", "Herbstdünger"), ("bauseits", "Ist vorhanden")], "mineralisch",
              material_uplift={"organisch": (0.15, 0.40)},
              material_uplift_ops={"organisch": ["duengen"]},
              drops={"bauseits": ["duengen"]}, adds={"bauseits": ["streuen"]},
              note_if={"herbst": "duengen_herbst"}),
        Q("rd_nachsaat", "Kahle Stellen nachsäen", "bool", affects="variant", default=False,
          adds={"True": ["nachsaat"]}),
        Q("rd_kalk", "Kalken", "bool", affects="variant", default=False,
          adds={"True": ["kalk"]}, note_if={"True": "duengen_kalk"}),
        Q("rd_rhythmus", "Häufigkeit", "choice", affects="note",
          options=[("einmalig", "Einmalig"), ("zweimal", "Zweimal im Jahr"),
                   ("dreimal", "Dreimal im Jahr")], default="einmalig",
          note_if={"zweimal": "wartungsvertrag", "dreimal": "wartungsvertrag"})],
    operations=[
        Op("duengen", "Rasen düngen", "m2", (0.002, 0.004), material_per_unit=(0.08, 0.18)),
        Op("streuen", "Vorhandenen Dünger ausbringen", "m2", (0.002, 0.004)),
        Op("nachsaat", "Kahle Stellen nachsäen", "m2", (0.0015, 0.0025),
           material_per_unit=(0.10, 0.25)),
        Op("kalk", "Rasenkalk ausbringen", "m2", (0.001, 0.002), material_per_unit=(0.05, 0.12))])

# ── Bewässerung warten ───────────────────────────────────────────────────
# DE: clean-invoice.com "Bewässerung kontrollieren 40-80 €/Einsatz". AT: one
# project only (Eisenstadt, inspection for 200 m² 180-300 €), no range.
BEWAESSERUNG = _job(
    "bewaesserung_wartung", "Gartenbewässerung warten (einwintern, starten)", "Stk",
    rate_trade="garten_pflege", setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    de=(40, 80), confidence="medium",
    sources=[_ci("gartenpflege-kosten", "Bewässerung kontrollieren 40–80 €/Einsatz", "Stk"),
             _db("bewasserungssysteme", "Service-Inspektion Eisenstadt 200 m² 180–300 €; "
                 "Reparatur Krumpendorf 405–675 €", "psch")],
    note_keys=["bewaesserung_teile"],
    guided_form=[
        Q("anzahl", "Anzahl Anlagen", "number", unit="Stk", affects="qty", default=1),
        _pick("bw_anlass", "Anlass",
              [("einwintern", "Im Herbst einwintern"), ("fruehjahr", "Im Frühjahr starten"),
               ("stoerung", "Störung suchen und beheben")], "einwintern",
              drops={"fruehjahr": ["entleeren"], "stoerung": ["entleeren"]},
              adds={"fruehjahr": ["start"], "stoerung": ["stoerung"]}),
        _num("bw_kreise", "Bewässerungskreise", "Stk", 4),
        Q("bw_kompressor", "Mit Druckluft ausblasen", "bool", affects="variant", default=False,
          adds={"True": ["kompressor"]}),
        _pick("bw_steuerung", "Steuerung",
              [("vorhanden", "Funktioniert"), ("einstellen", "Neu einstellen")], "vorhanden",
              adds={"einstellen": ["programm"]})],
    operations=[
        Op("entleeren", "Wasser abstellen, Anlage entleeren", "Stk", (0.6, 1.0)),
        Op("start", "Anlage füllen, Dichtheit prüfen", "Stk", (0.6, 1.1)),
        Op("stoerung", "Störung suchen und beheben, Arbeitszeit", "Stk", (1.5, 2.5)),
        Op("kreise", "Kreise prüfen, Regner einstellen", "Stk", (0.08, 0.15),
           qty_from="each:bw_kreise"),
        _mat("kompressor", "Kompressor, Einsatz", "psch", (15, 30), qty_from="once", kind="other"),
        Op("programm", "Steuergerät programmieren", "Stk", (0.3, 0.5))])

# ── Gartentor ────────────────────────────────────────────────────────────
# AT 1,080-1,800: daibau's single gates with fitting (Penzing 120 cm, Ardagger
# 160 x 180). Two-leaf projects 2,250-4,500, sliding from 2,000 by hand and
# about 3,000 automatic; opener fitting 270-450, repairs 90-300. DE:
# aroundhome gives "ab" prices, no range. The gate material is set so that
# the Austrian complete prices are met (est.).
GARTENTOR = _job(
    "gartentor", "Gartentor setzen, tauschen oder reparieren", "Stk",
    setup_hours=(1.0, 1.8), typical_size=(1, 1), band_basis="total", at=(1080, 1800),
    confidence="medium",
    sources=[_db("gartentor_einfahrtstor", "Wien 120 cm und Ardagger 160×180 je 1.080–1.800 €; "
                 "zweiflügelig Reutte 2.250–3.750, 5 m 2.700–4.500; Schiebetor manuell ab 2.000, "
                 "automatisch ab ca. 3.000; Reparaturen 90–300 €", "Stk"),
             _s("https://www.aroundhome.de/zaun/preise-kosten", "Tore ab: Einzeltor 550/1.400, "
                "Doppeltor 1.000/2.000, Schiebetor 1.400/2.100 € (manuell/elektrisch)", "Stk",
                "2026-01-12", "unknown", "DE")],
    note_keys=["grenzabstand"],
    guided_form=[
        Q("anzahl", "Anzahl Tore", "number", unit="Stk", affects="qty", default=1),
        _pick("gt_art", "Was ist zu tun",
              [("gehtuer", "Gartentür, einflügelig"), ("zweifluegelig", "Tor, zweiflügelig"),
               ("schiebetor", "Schiebetor"), ("nur_antrieb", "Nur Antrieb nachrüsten"),
               ("reparatur", "Tor reparieren")], "gehtuer",
              uplift={"zweifluegelig": (0.90, 1.30), "schiebetor": (0.90, 1.30)},
              uplift_ops={"zweifluegelig": ["fundament", "einbau"],
                          "schiebetor": ["fundament", "einbau"]},
              material_uplift={"zweifluegelig": (1.00, 1.30), "schiebetor": (0.90, 1.20)},
              material_uplift_ops={"zweifluegelig": ["tor"], "schiebetor": ["tor"]},
              op_labels={"zweifluegelig": {"tor": "Gartentor zweiflügelig mit Pfosten"},
                         "schiebetor": {"tor": "Schiebetor mit Laufschiene und Pfosten"}},
              drops={"nur_antrieb": ["fundament", "tor", "einbau"],
                     "reparatur": ["fundament", "tor", "einbau"]},
              adds={"nur_antrieb": ["antrieb"], "reparatur": ["reparatur"]},
              note_if={"nur_antrieb": "tor_antrieb", "reparatur": "tor_ersatzteile"}),
        _pick("gt_material", "Material",
              [("stahl", "Stahl, verzinkt"), ("alu", "Aluminium"), ("holz", "Holz")], "stahl",
              material_uplift={"alu": (0.40, 0.80), "holz": (-0.25, -0.10)},
              material_uplift_ops={"alu": ["tor"], "holz": ["tor"]}),
        Q("gt_bauseits", "Tor ist schon vorhanden", "bool", affects="variant", default=False,
          drops={"True": ["tor"]}),
        Q("gt_alt", "Altes Tor ausbauen", "bool", affects="variant", default=False,
          adds={"True": ["ausbau"]}),
        Q("gt_antrieb", "Mit elektrischem Antrieb", "bool", affects="variant", default=False,
          adds={"True": ["antrieb"]}, note_if={"True": "tor_antrieb"}),
        _leitungen()],
    operations=[
        Op("fundament", "Fundamente graben und betonieren", "Stk", (2.0, 3.5),
           material_per_unit=(30, 60), debris_kg_per_unit=(150, 300), debris_type="aushub"),
        _mat("tor", "Gartentür einflügelig mit Pfosten", "Stk", (650, 1050)),
        Op("einbau", "Tor einhängen und einstellen", "Stk", (1.0, 2.0)),
        Op("ausbau", "Altes Tor ausbauen und entsorgen", "Stk", (1.0, 2.0),
           debris_kg_per_unit=(40, 90)),
        Op("antrieb", "Torantrieb mit Montage", "Stk", (3.0, 5.0), material_per_unit=(400, 900)),
        Op("reparatur", "Tor einstellen, Teile tauschen", "Stk", (1.0, 2.5),
           material_per_unit=(10, 40))])

# ── Sträucher und Stauden ────────────────────────────────────────────────
# DE: clean-invoice.com "Sträucher 20-80 €/Stk" planted. AT: daibau "Sträucher
# pflanzen 16-30 €/Stk", plants not included, so it bands that answer only.
# Plants and soil est.
PFLANZEN = _job(
    "straeucher_pflanzen", "Sträucher oder Stauden pflanzen", "Stk",
    setup_hours=(0.6, 1.0), typical_size=(5, 25), de=(20, 80), confidence="medium",
    band_by_answer={"sp_ware": {"bauseits": {"AT": (16, 30)}}},
    sources=[_ci("garten-anlegen-kosten", "Sträucher gepflanzt 20–80 €/Stk", "Stk"),
             _db("gartnerei", "Sträucher pflanzen 16–30 €/Stk, ohne Pflanzen", "Stk",
                 "2026-05-29")],
    note_keys=["bewaesserung_bauseits"],
    guided_form=[
        Q("anzahl", "Anzahl Pflanzen", "number", unit="Stk", affects="qty", default=10),
        _pick("sp_art", "Was wird gepflanzt",
              [("strauch", "Sträucher"), ("staude", "Stauden und Gräser"),
               ("gross", "Große Solitärsträucher")], "strauch",
              uplift={"staude": (-0.80, -0.70), "gross": (1.00, 1.60)},
              uplift_ops={"staude": ["pflanzen"], "gross": ["pflanzen"]},
              material_uplift={"staude": (-0.75, -0.65), "gross": (2.00, 2.80)},
              material_uplift_ops={"staude": ["ware", "erde"], "gross": ["ware", "erde"]},
              op_labels={"staude": {"ware": "Stauden und Gräser"},
                         "gross": {"ware": "Solitärsträucher"}}),
        _pick("sp_ware", "Pflanzen",
              [("liefern", "Werden mitgeliefert"), ("bauseits", "Sind vorhanden")], "liefern",
              drops={"bauseits": ["ware"]}),
        Q("sp_mulch", "Mit Rindenmulch abdecken", "bool", affects="variant", default=False,
          adds={"True": ["mulch"]}),
        _leitungen()],
    operations=[
        Op("pflanzen", "Pflanzloch ausheben, Pflanze setzen, angießen", "Stk", (0.15, 0.30)),
        _mat("erde", "Pflanzerde und Dünger", "Stk", (1, 3)),
        _mat("ware", "Sträucher", "Stk", (10, 25)),
        Op("mulch", "Rindenmulch aufbringen", "Stk", (0.03, 0.05), material_per_unit=(1, 3))])

# ── Randsteine ───────────────────────────────────────────────────────────
# AT 30-90 €/m: daibau Gartenrandstein, all sizes. DE 25-50: hausjournal, in
# Beton (2022). Removing old ones 15-40 €/m (daibau).
RANDSTEINE = _job(
    "randsteine", "Randsteine oder Rasenkanten setzen", "lfm", segment=S_PFL,
    setup_hours=(0.8, 1.5), typical_size=(10, 40), at=(30, 90), de=(25, 50), confidence="medium",
    sources=[_db("pflasterung", "Gartenrandstein 5×20×100 cm 30–50, 6 cm 35–60, 8 cm 40–75, "
                 "10 cm 50–90 €/m; alte Randsteine entfernen 15–40 €/m", "lfm", "2026-06-29"),
             _s(_HJ + "terrassenplatten-verlegen-kosten", "Randsteine in Beton 25–50 €/lfm",
                "lfm", "2022-02-22", "unknown", "DE")],
    note_keys=[],
    guided_form=[
        Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=20),
        _pick("rs_art", "Art der Kante",
              [("beton", "Randstein aus Beton"), ("granit", "Granitleiste oder Pflasterzeile"),
               ("metall", "Rasenkante aus Metall")], "beton",
              material_uplift={"granit": (0.80, 1.40), "metall": (-0.20, 0.30)},
              material_uplift_ops={"granit": ["setzen"], "metall": ["setzen"]},
              uplift={"granit": (0.15, 0.35), "metall": (-0.55, -0.35)},
              uplift_ops={"granit": ["setzen"], "metall": ["setzen"]},
              op_labels={"granit": {"setzen": "Granitkante in Beton setzen"},
                         "metall": {"setzen": "Rasenkante aus Metall setzen"}}),
        Q("rs_alt", "Alte Randsteine entfernen", "bool", affects="variant", default=False,
          adds={"True": ["entfernen"]}),
        _weg("rs_aushub", "Aushub", drops=["graben"], verbleibt="Verbleibt am Grundstück",
             note_ab="abtransport", note_vb="aushub_verbleibt"),
        _leitungen()],
    operations=[
        Op("graben", "Graben für die Kante ausheben", "lfm", (0.06, 0.12),
           debris_kg_per_unit=(60, 110), debris_type="aushub"),
        Op("setzen", "Randstein in Beton setzen", "lfm", (0.18, 0.32), material_per_unit=(8, 25)),
        _mat("entfernen", "Alte Randsteine ausbauen und entsorgen", "lfm", (15, 40),
             kind="other")])

# ── Pflaster reparieren ──────────────────────────────────────────────────
# AT: daibau Steinbrunn 10 m² 720-1,200, Eichgraben 36 m² 2,700-4,500,
# Bregenz 25 m² 1,012-1,688 = 40-125 €/m². DE: single steps only.
PFLASTER_REP = _job(
    "pflaster_reparatur", "Pflaster oder Platten reparieren", "m2", segment=S_PFL,
    setup_hours=(0.8, 1.5), typical_size=(4, 20), at=(40, 125), confidence="medium",
    sources=[_db("pflasterung", "Gehweg reparieren Steinbrunn 10 m² 720–1.200 €; Steinplatten "
                 "nivellieren Eichgraben 36 m² 2.700–4.500 €", "psch", "2026-06-29"),
             _db("steinverlegung", "Platten erneuern Bregenz 25 m² 1.012,50–1.687,50 €", "psch"),
             _am("Altpflaster aufnehmen 6–20, Bettung 3–12, Pflaster verlegen 25–50 €/m² "
                 "(einzelne Schritte)", "m²")],
    note_keys=["pflaster_ursache"],
    guided_form=[
        Q("flaeche", "Schadhafte Fläche", "number", unit="m2", affects="qty", default=10),
        _pick("pp_schaden", "Schaden",
              [("gesunken", "Abgesunken oder Spurrinnen"), ("wurzeln", "Von Wurzeln angehoben"),
               ("gebrochen", "Steine gebrochen")], "gesunken",
              adds={"wurzeln": ["wurzeln"], "gebrochen": ["steine"]},
              note_if={"wurzeln": "pflaster_wurzeln"}),
        Q("pp_unterbau", "Tragschicht erneuern", "bool", affects="variant", default=False,
          adds={"True": ["unterbau"]}),
        Q("pp_fuge", "Fugen fest verfugen", "bool", affects="variant", default=False,
          adds={"True": ["fuge"]}),
        _leitungen()],
    operations=[
        Op("aufnehmen", "Steine aufnehmen und reinigen", "m2", (0.15, 0.30)),
        Op("bettung", "Bettung ausgleichen und verdichten", "m2", (0.15, 0.25),
           material_per_unit=(3, 12)),
        Op("verlegen", "Steine wieder verlegen und einsanden", "m2", (0.35, 0.60)),
        Op("wurzeln", "Wurzeln kappen und entfernen", "m2", (0.20, 0.40),
           debris_kg_per_unit=(10, 30), debris_type="gruenschnitt"),
        _mat("steine", "Ersatzsteine", "m2", (18, 38), waste_factor=0.05),
        Op("unterbau", "Tragschicht ausheben und neu einbauen", "m2", (0.20, 0.35),
           material_per_unit=(12, 22), debris_kg_per_unit=(300, 500), debris_type="aushub"),
        Op("fuge", "Fugen mit Fugenmörtel schließen", "m2", (0.10, 0.20),
           material_per_unit=(3, 8))])

# ── Zaun reparieren oder entfernen ───────────────────────────────────────
# AT: daibau Empersdorf 5 m 450-750, Nestelbach 8 m 720-1,200 = 90-150 €/m.
# No page prices a removal; that answer is an estimate and says so.
ZAUN_REP = _job(
    "zaun_reparatur", "Zaun reparieren oder entfernen", "lfm",
    setup_hours=(0.8, 1.3), typical_size=(4, 12), at=(80, 150), confidence="medium",
    sources=[_db("holzzaeune", "Zaun reparieren Empersdorf ca. 5 m 450–750 €, Nestelbach 8 m "
                 "720–1.200 €", "psch")],
    note_keys=[],
    guided_form=[
        Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=8),
        _pick("zr_art", "Was ist zu tun",
              [("reparieren", "Zaun reparieren"), ("entfernen", "Zaun abbauen und entsorgen")],
              "reparieren", drops={"entfernen": ["pfosten", "felder"]},
              adds={"entfernen": ["abbau", "fundament_raus"]},
              note_if={"reparieren": "zaun_bestand"}),
        _num("zr_pfosten", "Betroffene Pfosten", "Stk", 3),
        _pick("zr_typ", "Zaunart",
              [("holz", "Holz"), ("metall", "Metall oder Doppelstabmatte"),
               ("maschendraht", "Maschendraht")], "holz",
              material_uplift={"metall": (0.10, 0.40), "maschendraht": (-0.60, -0.40)},
              material_uplift_ops={"metall": ["felder"], "maschendraht": ["felder"]},
              uplift={"maschendraht": (-0.40, -0.25)},
              uplift_ops={"maschendraht": ["felder", "abbau"]}),
        Q("zr_anstrich", "Holz danach streichen", "bool", affects="variant", default=False,
          adds={"True": ["anstrich"]})],
    operations=[
        Op("pfosten", "Pfosten tauschen und neu betonieren", "Stk", (1.2, 1.9),
           material_per_unit=(20, 40), qty_from="zr_pfosten"),
        Op("felder", "Latten oder Zaunfeld erneuern", "lfm", (0.35, 0.65),
           material_per_unit=(18, 35), debris_kg_per_unit=(5, 12)),
        Op("abbau", "Zaun abbauen und entsorgen", "lfm", (0.15, 0.30), debris_kg_per_unit=(8, 20)),
        Op("fundament_raus", "Pfostenfundament ausgraben", "Stk", (0.40, 0.80),
           debris_kg_per_unit=(40, 90), qty_from="zr_pfosten"),
        Op("anstrich", "Holz lasieren, zweimal", "lfm", (0.15, 0.25), material_per_unit=(3, 6))])

# ── Strauch ausgraben ────────────────────────────────────────────────────
# DE 40-180 net: angebots-meister "Strauch roden". No Austrian page.
STRAUCH_RODEN = _job(
    "strauch_roden", "Strauch ausgraben und entsorgen", "Stk",
    setup_hours=(0.6, 1.0), typical_size=(1, 6), de=(40, 180), confidence="medium",
    sources=[_am("Strauch roden 40–180 €/Stk", "Stk")],
    note_keys=["gehoelz_beseitigen"],
    guided_form=[
        Q("anzahl", "Anzahl Sträucher", "number", unit="Stk", affects="qty", default=3),
        _pick("sr_groesse", "Größe",
              [("mittel", "1 bis 2 m"), ("klein", "Bis 1 m"), ("gross", "Über 2 m")], "mittel",
              uplift={"klein": (-0.55, -0.40), "gross": (0.60, 1.00)},
              debris_uplift={"klein": (-0.60, -0.50), "gross": (0.80, 1.20)}),
        _pick("sr_loch", "Loch danach",
              [("fuellen", "Mit Erde auffüllen"), ("offen", "Bleibt offen")], "fuellen",
              drops={"offen": ["loch"]}),
        _weg("sr_weg", drops=["roden"]),
        _leitungen()],
    operations=[
        Op("rueckschnitt", "Strauch zurückschneiden", "Stk", (0.3, 0.6)),
        Op("roden", "Wurzelballen ausgraben und entfernen", "Stk", (0.7, 1.5),
           debris_kg_per_unit=(40, 90), debris_type="gruenschnitt"),
        Op("loch", "Loch mit Erde auffüllen", "Stk", (0.15, 0.25), material_per_unit=(2, 6))])

# ── Baumkontrolle ────────────────────────────────────────────────────────
# One firm's list (garten-kalb.de, net): 70 EUR for the first tree with the
# report, 25 for each further one, travel on top. At the GaLaBau rate of 58
# EUR/h that is 0.77 h for the report and 0.43 h per tree. One firm is no
# range, so neither country has a band.
BAUMKONTROLLE = _job(
    "baumkontrolle", "Baum kontrollieren mit Protokoll", "Stk", segment=S_BAUM,
    setup_hours=(0.3, 0.5), typical_size=(1, 5), sources=[KALB],
    note_keys=["baumkontrolle_umfang"],
    guided_form=[
        Q("anzahl", "Anzahl Bäume", "number", unit="Stk", affects="qty", default=1),
        _pick("bk_hoehe", "Baumhöhe",
              [("bis_15", "Bis 15 m"), ("ueber_15", "Über 15 m")], "bis_15",
              uplift={"ueber_15": (0.20, 0.40)}, uplift_ops={"ueber_15": ["kontrolle"]}),
        Q("bk_anlass", "Anlass", "choice", affects="note",
          options=[("regel", "Regelmäßige Kontrolle"), ("schaden", "Nach Sturm oder Schaden")],
          default="regel", note_if={"schaden": "baumkontrolle_gefahr"}),
        Q("bk_plaketten", "Bäume nummerieren und in einen Plan eintragen", "bool",
          affects="variant", default=False, adds={"True": ["plan"]})],
    operations=[
        Op("kontrolle", "Baum vom Boden aus kontrollieren", "Stk", (0.38, 0.48)),
        Op("protokoll", "Protokoll mit Fotos und Empfehlungen", "psch", (0.65, 0.89),
           qty_from="once", uplift_exempt=True),
        Op("plan", "Bäume nummerieren und einmessen", "Stk", (0.10, 0.20),
           material_per_unit=(1, 2))])

# ── Gartenplanung ────────────────────────────────────────────────────────
# AT 400-1,000 €: daibau 2D plan; 3D 600-1,200. DE: clean-invoice.com "Skizze
# 300-800", "Detailplanung 800-2,500", "3D 500-1,500".
PLANUNG = _job(
    "gartenplanung", "Garten planen (Entwurf und Plan)", "Stk",
    setup_hours=(0.3, 0.6), typical_size=(1, 1), band_basis="total", at=(400, 1000),
    de=(300, 800), confidence="medium",
    sources=[_db("landschaftsarchitektur", "2D-Plan 400–1.000 €, 3D-Plan 600–1.200 €, Planung "
                 "komplett 600–1.500 €", "Stk"),
             _ci("garten-anlegen-kosten", "Skizze 300–800, Detailplanung 800–2.500, 3D "
                 "500–1.500 €", "Stk")],
    note_keys=["planung_umfang"],
    guided_form=[
        Q("anzahl", "Anzahl Pläne", "number", unit="Stk", affects="qty", default=1),
        _pick("pl_groesse", "Gartengröße",
              [("bis_500", "Bis 500 m²"), ("bis_1000", "500 bis 1.000 m²"),
               ("ueber_1000", "Über 1.000 m²")], "bis_500",
              uplift={"bis_1000": (0.20, 0.40), "ueber_1000": (0.60, 1.00)}),
        Q("pl_3d", "3D-Ansicht dazu", "bool", affects="variant", default=False,
          adds={"True": ["ansicht"]}),
        Q("pl_pflanzplan", "Pflanzplan mit Liste", "bool", affects="variant", default=False,
          adds={"True": ["pflanzplan"]}),
        Q("pl_anrechnen", "Planung bei Auftrag anrechnen", "bool", affects="note", default=False,
          note_if={"True": "planung_anrechnung"})],
    operations=[
        Op("termin", "Gespräch und Aufmaß vor Ort", "Stk", (1.5, 3.0)),
        Op("entwurf", "Gartenplan in 2D zeichnen", "Stk", (5.0, 9.0)),
        Op("ansicht", "3D-Ansicht ausarbeiten", "Stk", (4.0, 9.0)),
        Op("pflanzplan", "Pflanzplan mit Stückliste", "Stk", (1.5, 3.0))])

# ── Gelände modellieren ──────────────────────────────────────────────────
# DE 3-18 net: angebots-meister "Planum/Feinplanum". Topsoil 30-70 €/m³ net
# (same page). AT: one project with topsoil only, no range.
GELAENDE = _job(
    "gelaende_modellieren", "Gelände modellieren und Humus verteilen", "m2",
    setup_hours=(1.5, 2.5), typical_size=(50, 300), de=(3, 18), confidence="medium",
    sources=[_am("Planum/Feinplanum 3–18 €/m²; Oberboden (Material) 30–70 €/m³; Oberboden "
                 "liefern und einbauen 6–25 €/m²", "m²"),
             _db("landschaftsbau", "Linz 300 m² fräsen, entsorgen, Humus liefern "
                 "5.400–9.000 €", "psch")],
    note_keys=["boden_tragfaehig_garten"],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=100),
        _pick("gm_neigung", "Gelände",
              [("eben", "Fast eben"), ("haenge", "Hang oder Böschungen")], "eben",
              uplift={"haenge": (0.35, 0.65)}),
        _num("gm_erde", "Humus liefern", "m³", 0),
        _num("gm_abfuhr", "Erde abfahren", "m³", 0),
        Q("gm_fein", "Feinplanum für Rasen", "bool", affects="variant", default=True,
          drops={"False": ["feinplanum"]}),
        _leitungen()],
    operations=[
        Op("lockern", "Boden lockern, Steine und Wurzeln absammeln", "m2", (0.02, 0.04)),
        Op("modellieren", "Erde abtragen und verteilen (Minibagger)", "m2", (0.04, 0.08),
           material_per_unit=(1.5, 3.0)),
        Op("feinplanum", "Feinplanum abziehen", "m2", (0.03, 0.06)),
        Op("humus", "Humus liefern und einbauen", "m³", (0.25, 0.40), material_per_unit=(30, 70),
           qty_from="gm_erde"),
        Op("abfuhr", "Erde laden und abfahren", "m³", (0.15, 0.25),
           debris_kg_per_unit=(1500, 1900), debris_type="aushub", qty_from="gm_abfuhr")])

# ── Natursteinmauer ──────────────────────────────────────────────────────
# DE 300-800 €/m² of wall face: hausjournal (2022). Stone 40-120 €/m²
# (clean-invoice.com, 24.12.2026). No Austrian page with a usable figure.
NATURSTEIN = _job(
    "natursteinmauer", "Natursteinmauer bauen", "m2",
    setup_hours=(2.0, 3.0), typical_size=(5, 20), de=(300, 800), confidence="medium",
    sources=[_s(_HJ + "natursteinmauer-kosten", "Natursteinmauer 300–800 €/m²; Trockenmauer "
                "einseitig 150–400 €/m²; Fundament 70–150 €/lfm", "m²", "2022-11-08", "unknown",
                "DE"),
             _ci("gartenmauer-bauen-kosten", "Sandstein 40–90, Granit 60–120 €/m² Material",
                 "m²", "2026-12-24")],
    note_keys=["unterbau_tragfaehig"],
    guided_form=[
        Q("flaeche", "Mauerfläche (Länge mal Höhe)", "number", unit="m2", affects="qty",
          default=10),
        _pick("nm_bauart", "Bauart",
              [("trocken", "Trockenmauer, ohne Mörtel"), ("gemoertelt", "Gemauert, mit Mörtel")],
              "trocken",
              adds={"gemoertelt": ["moertel"]},
              uplift={"gemoertelt": (0.10, 0.25)}, uplift_ops={"gemoertelt": ["setzen"]},
              material_uplift={"gemoertelt": (0.60, 1.00)},
              material_uplift_ops={"gemoertelt": ["fundament"]},
              op_labels={"gemoertelt": {"fundament": "Betonfundament herstellen"}}),
        _pick("nm_stein", "Stein",
              [("sandstein", "Sandstein oder Kalkstein"), ("granit", "Granit"),
               ("vorhanden", "Steine sind vorhanden")], "sandstein",
              material_uplift={"granit": (0.25, 0.50)},
              material_uplift_ops={"granit": ["steine"]},
              uplift={"granit": (0.10, 0.20)}, uplift_ops={"granit": ["setzen"]},
              drops={"vorhanden": ["steine"]}),
        _pick("nm_funktion", "Funktion",
              [("frei", "Frei stehend oder Beeteinfassung"), ("stuetz", "Hält einen Hang")],
              "frei", adds={"stuetz": ["hinterfuellung"]},
              note_if={"stuetz": "stuetzmauer_statik"}),
        _leitungen()],
    operations=[
        Op("fundament", "Schotterfundament herstellen", "m2", (0.5, 0.8),
           material_per_unit=(20, 40), debris_kg_per_unit=(300, 500), debris_type="aushub"),
        Op("setzen", "Steine behauen und setzen", "m2", (2.4, 4.0)),
        _mat("steine", "Mauersteine", "m2", (50, 100), waste_factor=0.10),
        _mat("moertel", "Mauermörtel", "m2", (8, 15)),
        Op("hinterfuellung", "Drainage und Hinterfüllung", "m2", (0.4, 0.6),
           material_per_unit=(20, 40))])

# ── Garten winterfest machen ─────────────────────────────────────────────
# DE 200-600 €: clean-invoice.com. AT: one project (5 planters, 270-450 €).
WINTERFEST = _job(
    "winterfest", "Garten winterfest machen", "Stk", rate_trade="garten_pflege",
    setup_hours=(0.5, 0.8), typical_size=(1, 1), band_basis="total", de=(200, 600),
    confidence="medium",
    sources=[_ci("gartenpflege-kosten", "Garten winterfest machen 200–600 €", "Stk"),
             _db("gartnerei", "5 Pflanzgefäße einwintern Wien 270–450 €", "psch", "2026-05-29")],
    note_keys=[],
    guided_form=[
        Q("anzahl", "Anzahl Gärten", "number", unit="Stk", affects="qty", default=1),
        _pick("wf_groesse", "Gartengröße",
              [("bis_200", "Bis 200 m²"), ("bis_500", "200 bis 500 m²"),
               ("bis_1000", "500 bis 1.000 m²")], "bis_500",
              uplift={"bis_200": (-0.45, -0.30), "bis_1000": (0.50, 0.90)},
              debris_uplift={"bis_200": (-0.50, -0.35), "bis_1000": (0.50, 1.00)}),
        _num("wf_kuebel", "Kübelpflanzen einpacken", "Stk", 0),
        Q("wf_wasser", "Außenwasserhahn abstellen und entleeren", "bool", affects="variant",
          default=False, adds={"True": ["wasser"]}),
        _weg("wf_gruen", drops=["herbst"])],
    operations=[
        Op("herbst", "Stauden schneiden, Laub räumen, Beete abdecken", "Stk", (4.0, 6.5),
           material_per_unit=(15, 30), debris_kg_per_unit=(120, 280), debris_type="gruenschnitt"),
        Op("kuebel", "Kübelpflanze einpacken und umstellen", "Stk", (0.3, 0.6),
           material_per_unit=(3, 8), qty_from="wf_kuebel"),
        Op("wasser", "Außenwasserhahn abstellen und entleeren", "psch", (0.15, 0.30),
           qty_from="once")])

# ── Grab ─────────────────────────────────────────────────────────────────
# AT: daibau "Grabgestaltung 150-400 €", plants not included; care visit
# Schwanenstadt 54-90. No German page was found.
GRAB = _job(
    "grabpflege", "Grab bepflanzen oder pflegen", "Stk",
    setup_hours=(0.4, 0.6), typical_size=(1, 1), band_basis="total", at=(150, 400),
    confidence="medium",
    band_by_answer={"gp_art": {"pflegen": {"AT": (54, 90)}}},
    sources=[_db("gartnerei", "Grabgestaltung 150–400 € ohne Pflanzen; Grab 3,2 m² Leobersdorf "
                 "270–450 €; Grabpflege Schwanenstadt 54–90 €", "Stk", "2026-05-29")],
    note_keys=["grab_ordnung"],
    guided_form=[
        Q("anzahl", "Anzahl Gräber", "number", unit="Stk", affects="qty", default=1),
        _pick("gp_art", "Was ist zu tun",
              [("bepflanzen", "Neu bepflanzen"), ("pflegen", "Pflegen, je Besuch")],
              "bepflanzen", drops={"pflegen": ["anlegen", "erde", "pflanzen"]},
              adds={"pflegen": ["pflege"]}, note_if={"pflegen": "wartungsvertrag"}),
        _pick("gp_groesse", "Grabgröße",
              [("einzel", "Einzelgrab"), ("doppel", "Doppelgrab"), ("urne", "Urnengrab")],
              "einzel",
              uplift={"doppel": (0.40, 0.70), "urne": (-0.40, -0.25)},
              material_uplift={"doppel": (0.60, 1.00), "urne": (-0.60, -0.45)},
              material_uplift_ops={"doppel": ["erde", "pflanzen"], "urne": ["erde", "pflanzen"]}),
        _pick("gp_pflanzen", "Pflanzen",
              [("liefern", "Werden mitgeliefert"), ("bauseits", "Sind vorhanden")], "liefern",
              drops={"bauseits": ["pflanzen"]}),
        Q("gp_giessen", "Zusätzlich gießen", "bool", affects="variant", default=False,
          adds={"True": ["giessen"]})],
    operations=[
        Op("anlegen", "Grab abräumen, vorbereiten und bepflanzen", "Stk", (1.5, 2.8)),
        _mat("erde", "Graberde", "Stk", (8, 15)),
        _mat("pflanzen", "Pflanzen für das Grab", "Stk", (35, 80)),
        Op("pflege", "Grab jäten, schneiden und säubern", "Stk", (0.5, 0.8)),
        Op("giessen", "Grab gießen", "Stk", (0.10, 0.20))])

# ── Wiese mähen ──────────────────────────────────────────────────────────
# The two pages do not meet: daibau Absdorf 994 m² 270-450 € = 0.27-0.45
# €/m², angebots-meister "Wildwuchs freischneiden 2-10 €/m²". No band.
WIESE = _job(
    "wiese_maehen", "Wiese oder hohes Gras mähen", "m2", rate_trade="garten_pflege",
    setup_hours=(0.5, 0.8), typical_size=(200, 1000),
    sources=[_db("gartnerei", "Leichter Bewuchs, Absdorf 994 m² 270–450 €", "psch", "2026-05-29"),
             _am("Wildwuchs freischneiden und entfernen (leichter Bewuchs, Motorsense) "
                 "2–10 €/m²", "m²")],
    note_keys=["wiese_kontrolle"],
    guided_form=[
        Q("flaeche", "Fläche", "number", unit="m2", affects="qty", default=500),
        _pick("wm_hoehe", "Gras",
              [("knie", "Etwa kniehoch"), ("hoch", "Hüfthoch oder verfilzt")], "knie",
              uplift={"hoch": (0.40, 0.80)}, debris_uplift={"hoch": (0.60, 1.00)}),
        _pick("wm_gelaende", "Gelände",
              [("eben", "Eben"), ("boeschung", "Hang oder Böschung")], "eben",
              uplift={"boeschung": (0.30, 0.60)}),
        _pick("wm_gut", "Mähgut",
              [("abtransport", "Wird abtransportiert"), ("zusammen", "Auf einen Haufen am Grundstück"),
               ("liegen", "Bleibt liegen")], "abtransport",
              drops={"liegen": ["rechen"]}, drops_disposal={"zusammen": ["rechen"]},
              note_if={"abtransport": "gruenschnitt_entsorgung",
                       "zusammen": "gruenschnitt_verbleibt", "liegen": "gruenschnitt_verbleibt"})],
    operations=[
        Op("maehen", "Wiese mähen (Motorsense oder Balkenmäher)", "m2", (0.004, 0.010)),
        Op("rechen", "Mähgut zusammenrechen und aufnehmen", "m2", (0.004, 0.008),
           debris_kg_per_unit=(0.3, 0.8), debris_type="gruenschnitt")])

# ── Teich ────────────────────────────────────────────────────────────────
# AT: daibau Aderklaa 35 m² 315-525, Leibnitz 15 m² 180-300 = 9-20 €/m².
# Liner with fleece as on garten.teich. No German page.
TEICH = _job(
    "teich_pflege", "Gartenteich reinigen oder Folie erneuern", "m2", rate_trade="garten_pflege",
    setup_hours=(0.6, 1.0), typical_size=(10, 40), at=(9, 20), confidence="medium",
    sources=[_db("teiche", "Teich reinigen Aderklaa 35 m² 315–525 €, Leibnitz 15 m² 180–300 €; "
                 "Folientausch Wien 10–13 m² 225–375, 8×10 m 576–960 €", "psch"), DAIBAU_TEICH],
    note_keys=["teich_tiere"],
    guided_form=[
        Q("flaeche", "Wasserfläche", "number", unit="m2", affects="qty", default=20),
        _pick("tp_arbeit", "Was ist zu tun",
              [("reinigen", "Reinigen"), ("folie", "Folie erneuern")], "reinigen",
              adds={"folie": ["folie_raus", "folie_neu"]}),
        Q("tp_filter", "Filter und Pumpe reinigen", "bool", affects="variant", default=True,
          drops={"False": ["filter"]}),
        Q("tp_pflanzen", "Pflanzen auslichten", "bool", affects="variant", default=False,
          adds={"True": ["pflanzen"]}),
        _pick("tp_schlamm", "Schlamm",
              [("wenig", "Wenig"), ("viel", "Viel, jahrelang nicht gereinigt")], "wenig",
              uplift={"viel": (0.60, 1.00)}, uplift_ops={"viel": ["reinigen"]},
              debris_uplift={"viel": (0.80, 1.20)})],
    operations=[
        Op("reinigen", "Teich absaugen, Algen und Schlamm entfernen", "m2", (0.20, 0.38),
           debris_kg_per_unit=(5, 15), debris_type="gruenschnitt"),
        Op("filter", "Filter und Pumpe reinigen", "psch", (0.6, 1.2), qty_from="once"),
        Op("pflanzen", "Wasserpflanzen auslichten", "m2", (0.05, 0.12),
           debris_kg_per_unit=(3, 8), debris_type="gruenschnitt"),
        Op("folie_raus", "Alte Folie ausbauen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(3, 6), rate_trade="galabau"),
        Op("folie_neu", "Schutzvlies und Teichfolie verlegen", "m2", (0.3, 0.5),
           material_per_unit=(14, 22), rate_trade="galabau")])

JOBS = [STUNDE, PLATTEN, DUENGEN, BEWAESSERUNG, GARTENTOR, PFLANZEN, RANDSTEINE, PFLASTER_REP,
        ZAUN_REP, STRAUCH_RODEN, BAUMKONTROLLE, PLANUNG, GELAENDE, NATURSTEIN, WINTERFEST, GRAB,
        WIESE, TEICH]

# No hidden condition uplift was ever in these hours: what slows the work is
# asked in each form. A plan and a cemetery have no access question either.
ACCESS = {j.key: "grundstueck" for j in JOBS}
ACCESS.update({"garten.gartenplanung": "none", "garten.grabpflege": "none",
               "garten.stunde": "none", "garten.bewaesserung_wartung": "none",
               "garten.baumkontrolle": "none"})


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_garten question keys priced by pricing.PRICING: {clash}"
