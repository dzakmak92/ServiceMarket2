"""Catalogue Wave E P07 (data, Boden & Fliesen): the covering priced, the
laying pattern split, Parkett versions, doors, profiles and pipe cut-outs,
Epoxidharzfuge, and the floor jobs the demand asks for that did not exist
(Estrich, Treppe renovieren, Balkonsanierung, Naturstein, Linoleum,
Parkett auffrischen, Sockelleisten).

**Defaults do not move.** Every change to an existing job is an answer that
is not the default: the covering is priced only for "Belag wird beigestellt
= Nein", the new laying patterns, door, profile, cut-out and grout answers
all start at "nothing extra". The German price fit of the existing floor
jobs belongs to package P05; nothing here touches their hours.

**Sources.** Every figure below is from a page opened for this package on
24.12.2026, in the Wave D source form (`url`, `figure`, `unit`, `as_of`,
`vat`, `country`), as the page states it. Where a page gives no VAT basis,
`vat` is "unknown". Answers without a page of their own are reasoned from
the physical work, and the comment says so.

**Keys.** The question keys of the new jobs carry a prefix (`es_`, `tr_`,
`bs_`, `ns_`, `ln_`, `pa_`, `sl_`) so that no bare entry of
`pricing.PRICING` ("untergrund" is the maler table) can price them; `apply`
asserts it. The changes to existing jobs run after `pricing.apply`, so
`pricing.py` cannot overwrite them either.
"""
from dataclasses import replace

from schema import HOURLY, JobType as J, Operation as Op, Question as Q


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


G, S_FL, S_BO = "Boden & Fliesen", "Fliesenleger", "Bodenleger"

# ── Pages opened for this package (24.12.2026) ─────────────────────────
AH_LAMINAT = S("https://www.aroundhome.de/bodenverlegung/laminat-verlegen-kosten/",
               "Laminat verlegen lassen durchschnittlich 30–70 €/m² (Material und Verlegung); "
               "Material NK 21 ca. 5–7, NK 22 5–9, NK 23 7–13, NK 31 12–15, NK 32 15–20, "
               "NK 33 20–30 €/m²; Tür kürzen ca. 30–80 € pro Tür; Profile ca. 5–30 € pro Stück; "
               "Ausschnitte für Heizungsrohre ab 10 € pro Stück; Sockelleisten 8–15 €/lfm, "
               "Montage 5–7 €/lfm",
               "m²", "2026-12-04", "unknown", "DE")
DAIBAU_LAMINAT = S("https://www.daibau.at/baukostenrechner/laminatboden",
                   "Lieferung und Installation von Laminatfußböden, zusammen mit dem Material, "
                   "20–45 €/m²; Sockelleisten montieren 8–16 €/lm",
                   "m²", "2026", "unknown", "AT")
DAIBAU_VINYL = S("https://www.daibau.at/baukostenrechner/vinylbodenbelaege",
                 "Vinylboden inklusive Verlegung 35–95 €/m²; Rollenware 6–32, LVT 14–54, "
                 "SPC 18–58 €/m²",
                 "m²", "2026", "unknown", "AT")
AH_PARKETT = S("https://www.aroundhome.de/bodenverlegung/parkett-verlegen-kosten/",
               "Parkett inkl. Material und Verlegung 55–220 €/m²; Verlegung Mehrschicht 18–40, "
               "Massiv 30–60, Fischgrät 50–80 (verklebt 50–80); Parkettdielen Fichte/Kiefer "
               "20–50, Eiche 40–120 €/m²; vollflächig verklebt 35–60, verschraubt 30–60 €/m²; "
               "50 m² inkl. Material: Klick 2.750–5.500, verklebt 3.500–7.000, genagelt "
               "4.500–8.750 €; Sockelleisten 7–20 €/lfm; Reinigen und Ölen ohne Schleifen "
               "15–30, lackierte Oberfläche pflegen 5–15 €/m²",
               "m²", "2026-12-04", "unknown", "DE")
CI_FLIESEN = S("https://www.clean-invoice.com/wissen/allgemein/fliesen-verlegen-kosten",
               "Material/Gesamt je m²: Keramik 30x30 8–20/43–70, Feinsteinzeug 60x60 10–25/"
               "50–85, XXL 20–50/75–130, Naturstein 30–100/80–180, Mosaik 25–80/85–180; "
               "Aufpreis Halbverband +5–10, Diagonal +10–20, Fischgrät +15–30, Römischer "
               "Verband +20–40 €/m²; Mehrverschnitt gerade 5–10 %, Halbverband 8–12 %, "
               "Diagonal 15–20 %, Fischgrät 20–25 %, Römisch 10–15 %",
               "m²", "2026-02", "unknown", "DE")
SKYLINE = S("https://skylinebau.com/fliesen-verlegen-wien",
            "Richtwerte netto für die Arbeitsleistung: Naturstein (Marmor, Granit, Kalkstein) "
            "110–180 €/m²; Epoxidharzfuge statt Zementfuge +22–45 €; Material Naturstein "
            "60–180 €",
            "m²", "2026-10", "net", "AT")
DAIBAU_ESTRICH = S("https://www.daibau.at/baukostenrechner/estrich",
                   "Zementestrich maschinell 5 cm 18–43 €/m² (4 cm 17–41, 6 cm 19–45, 7 cm "
                   "20–48, 8 cm 21–50, 10 cm 23–55); Fließestrich 35–50 mm 25–55; Fließmittel "
                   "für Fußbodenheizung 3–8; Bewehrungsnetze 6–18 €/m²",
                   "m²", "2026-04-03", "unknown", "AT")
CI_ESTRICH = S("https://www.clean-invoice.com/wissen/allgemein/estrich-verlegen-kosten",
               "Zementestrich (CT) Material 9–15, gesamt 15–25 €/m²; Calciumsulfat (CAF) "
               "12–22/20–35; Schnellzement +3–5 €/m²; Trittschalldämmung 3–8, Wärmedämmung "
               "8–15 €/m²; PE-Folie 0,50–1 €/m²; Randdämmstreifen 1–2 €/lfm",
               "m²", "2026-03-18", "unknown", "DE")
MJ_TREPPE = S("https://meister-job.de/was-kosten-treppe-renovieren/",
              "Schleifen und Lackieren 30–60 € brutto pro Stufe; Renovierungsstufen Laminat/"
              "Vinyl mit einfacher Montage 110–170 €, Massivholz 170–260 € pro Stufe; "
              "Kantenprofile 9–18 €; Beispiel 15 Stufen: Material 90 € und Montage 70 € je "
              "Stufe, netto",
              "Stufe", "2026-09-02", "unknown", "DE")
CI_TREPPE = S("https://www.clean-invoice.com/wissen/allgemein/treppe-renovieren-kosten",
              "Abschleifen 40–70, Grundierung 10–20, Lackieren oder Ölen 20–40 €/Stufe; "
              "Laminat-Stufen 80–150, Vinyl 100–180, Echtholz 200–400 € pro Stufe; "
              "gewendelte Treppen +20–40 %; Demontage Altbelag +200–600 € pauschal",
              "Stufe", "2026-03-03", "unknown", "DE")
CI_BALKON = S("https://www.clean-invoice.com/wissen/allgemein/balkon-sanieren-kosten",
              "inkl. Material, Arbeit und MwSt.: Abdichtung + Belag 150–350 €/m²; Abdichtung "
              "Flüssigkunststoff 125–200, Bitumen 80–130, Dichtschlämme 50–100; Belag "
              "Feinsteinzeug 70–150, WPC 25–50, Beschichtung 80–140 €/m²; Beispiel 8 m²: "
              "Altbelag 300–500, Beton 250–500, Entwässerung 150–350, Wandanschluss 100–200 €",
              "m²", "2026-03-18", "gross", "DE")
MJ_NATURSTEIN = S("https://meister-job.de/was-kosten-natursteinfliesen-verlegen/",
                  "Naturstein verlegen gesamt 103–265 €/m²; Verlegung 40–120 €/m²; Material "
                  "Granit ab 40, Marmor 80–150 €/m²; Kleber und Fuge 8–15 €/m²",
                  "m²", "2026-09-02", "unknown", "DE")
MJ_LINOLEUM = S("https://meister-job.de/was-kosten-linoleum-verlegen/",
                "Linoleum Bahnen Material 16,50–55, Klick 40–80 €/m²; Verlegen Bahnen 10–25, "
                "Klick 11–25 €/m²; Kleber 1,50–2,50 €/m²; Nähte fräsen und verschweißen "
                "1,50–6 €/m²; Sockelleisten Material 6 €/lfm, Montage 5 €/lfm",
                "m²", "2026-09-02", "unknown", "DE")
MJ_PARKETT_OEL = S("https://meister-job.de/was-kosten-parkett-oelen/",
                   "Auffrischung ohne Schliff 7,50–13 €/m²; Öl Material 2,50–3 €/m²; "
                   "Ölauftrag 5–10 €/m²",
                   "m²", "2026-09-02", "unknown", "DE")
DAIBAU_PV = S("https://www.daibau.at/baukostenrechner/parkettverlegung",
              "Sesselleisten verlegen, 50 Laufmeter ca. 450–750 €",
              "lfm", "2026", "unknown", "AT")


AH_TEPPICH = S("https://www.aroundhome.de/bodenverlegung/preise-kosten/",
               "Teppichboden Material ca. 8–60 €/m²; Vinyl: Klebstoffe ca. 3–10 €/m²",
               "m²", "2026-09-29", "unknown", "DE")
MJ_NATURSTEIN_MUSTER = S(
    "https://meister-job.de/was-kosten-natursteinfliesen-verlegen/",
    "Verlegung einfach 40–70 €/m², aufwendige Muster 50–120 €/m²; Beispiel 20 m²: "
    "Verlegung 60, Kleber und Fuge 12 €/m²", "m²", "2026-09-02", "unknown", "DE")
CI_FLIESENLEGER = S("https://www.clean-invoice.com/fliesenleger/kosten-und-kalkulation-fliesenleger",
                    "Naturstein verlegen 60–120 €/m²", "m²", "2026-02-11", "unknown", "DE")
TL_NATURSTEIN = S("https://trustlocal.de/kosten/fliesenleger-kosten/",
                  "Naturstein verlegen 70–100 €/m²", "m²", "2026-11-23", "unknown", "DE")
FB_ESTRICH = S("https://www.fixbuddy.at/ratgeber/was-kostet-estrich-verlegen",
               "Estrich-Beschleuniger 10–22 €/m²; Heizestrich üblicherweise etwa 7 cm",
               "m²", "2026-12", "unknown", "AT")


# ── The covering (calc_tool-04, fliesen_boden-02) ──────────────────────
#
# "Belag wird beigestellt = Nein" used to print "nicht enthalten" and price
# nothing: a laminate quote without the laminate. The answer now adds a
# material line `belag` at the job's default quality, and `belag_qualitaet`
# moves that line (and only that line, `material_uplift_ops`) to the tier
# asked. A tier's range is the source's range over the default tier's
# midpoint, so the line lands at the tier's own midpoint.
# Verschnitt on the covering: clean-invoice, gerade/Kreuzfuge 5-10 % -> 7.5 %.
# The page gives it for tiles; laminate, vinyl and parquet use the same
# figure (reasoned: plank floors cut at the walls the same way).
BELAG_WASTE = 0.075

# job: (label, default tier, {tier: (label, (eur_lo, eur_hi))}, sources,
#       band per country with the covering priced or None)
BELAG = {
    "boden.laminat": ("Laminat liefern", "nk23", {
        "nk21_22": ("NK 21/22, Wohnen leicht", (5, 9)),
        "nk23": ("NK 23, Wohnen stark", (7, 13)),
        "nk31": ("NK 31, Gewerbe leicht", (12, 15)),
        "nk32": ("NK 32, Gewerbe normal", (15, 20)),
        "nk33": ("NK 33, Gewerbe stark", (20, 30))},
        # aroundhome 30-70 incl. Material; daibau "Lieferung und
        # Installation ... zusammen mit dem Material" 20-45.
        [AH_LAMINAT, DAIBAU_LAMINAT], {"AT": (20, 45), "DE": (30, 70)}),
    "boden.vinyl": ("Vinyl liefern", "lvt", {
        "rolle": ("Rollenware", (6, 32)),
        "lvt": ("LVT, Designvinyl", (14, 54)),
        "spc": ("SPC, Rigid-Klick", (18, 58))},
        # daibau "Vinylboden, Preis inklusive Verlegung" 35-95. No German page.
        [DAIBAU_VINYL], {"AT": (35, 95)}),
    "boden.parkett": ("Parkett liefern", "eiche", {
        "nadelholz": ("Fichte oder Kiefer", (20, 50)),
        "eiche": ("Eiche", (40, 120))},
        # aroundhome "inkl. Material und Verlegung" 55-220. No Austrian
        # total incl. material was opened.
        [AH_PARKETT], {"DE": (55, 220)}),
    "fliesen.verlegen_boden": ("Fliesen liefern", "feinsteinzeug", {
        "keramik": ("Keramik, Standardformat", (8, 20)),
        "feinsteinzeug": ("Feinsteinzeug bis 60x60", (10, 25))},
        # clean-invoice Feinsteinzeug 60x60 gesamt 50-85.
        [CI_FLIESEN], {"DE": (50, 85)}),
    "fliesen.verlegen_wand": ("Fliesen liefern", "keramik", {
        "keramik": ("Keramik, Standardformat", (8, 20)),
        "feinsteinzeug": ("Feinsteinzeug", (10, 25))},
        # The page's totals are floor tiles; no band per answer on the wall.
        [CI_FLIESEN], None),
    "fliesen.grossformat": ("Großformatfliesen liefern", "xxl", {
        "xxl": ("Großformat", (20, 50))},
        [CI_FLIESEN], {"DE": (75, 130)}),
    "fliesen.mosaik": ("Mosaik liefern", "mosaik", {
        "mosaik": ("Mosaik auf Matten", (25, 80))},
        [CI_FLIESEN], {"DE": (85, 180)}),
    # Audit 2027: a carpet quote without the carpet. aroundhome, 29.09.2026:
    # Teppichboden ca. 8-60 €/m². One tier; no page gives a total with it.
    "boden.teppich": ("Teppichboden liefern", "standard", {
        "standard": ("Teppichboden", (8, 60))},
        [AH_TEPPICH], None),
}

Q_BELAG_BAUSEITS_PRICED = Q(
    "belag_bauseits", "Belag wird beigestellt", "bool", affects="note", default=True,
    note_if={"True": "belag_beigestellt", "False": "belag_enthalten"},
    adds={"False": ["belag"]})


def _mid(r):
    return (r[0] + r[1]) / 2


def _tier_uplift(rng, base):
    """A tier's range as a share over the default tier's midpoint."""
    m = _mid(base)
    return (round(rng[0] / m - 1, 3), round(rng[1] / m - 1, 3))


def belag_op(label, eur):
    return Op("belag", label, "m2", (0.0, 0.0), kind="material",
              material_per_unit=eur, waste_factor=BELAG_WASTE, optional=True)


def belag_quality(default, tiers):
    """The quality question, or None for a job with one tier."""
    if len(tiers) < 2:
        return None
    base = tiers[default][1]
    mu = {k: _tier_uplift(r, base) for k, (_l, r) in tiers.items() if k != default}
    return Q("belag_qualitaet", "Belagqualität, wenn der Betrieb liefert", "choice",
             affects="variant", options=[(k, lbl) for k, (lbl, _r) in tiers.items()],
             default=default, material_uplift=mu,
             material_uplift_ops={k: ["belag"] for k in mu})


# ── Laying pattern (fliesen_boden-05) ──────────────────────────────────
#
# Tiles: clean-invoice gives the surcharge in EUR/m² and the extra cut per
# pattern. The labour surcharge goes on the laying line alone
# (`uplift_ops`), as the share of that line at the Austrian Fliesen mid
# rate that the EUR figure is; the extra cut goes on the covering line
# alone (`material_uplift_ops`), as the waste over the default 7.5 %. The
# old "Muster, Fischgrät oder Bordüre" stays as "Bordüre oder anderes
# Muster" with its old labour uplift (no page prices a Bordüre), so a
# stored answer still resolves. Checked against skylinebau (AT, net):
# diagonal +15-25 %, Fischgrät +35-60 % on a 55-110 laying price.
TILE_PATTERN = {  # answer: (label, EUR/m² surcharge, waste range)
    "halbverband": ("Halbverband oder Läuferverband", (5, 10), (0.08, 0.12)),
    "diagonal": ("Diagonal", (10, 20), (0.15, 0.20)),
    "fischgraet": ("Fischgrät", (15, 30), (0.20, 0.25)),
    "roemisch": ("Römischer Verband", (20, 40), (0.10, 0.15)),
}
MUSTER_OLD = {"uplift": (0.20, 0.35), "material": (0.10, 0.20)}   # pricing.py, unchanged


def _waste_share(w):
    return (round((1 + w[0]) / (1 + BELAG_WASTE) - 1, 3),
            round((1 + w[1]) / (1 + BELAG_WASTE) - 1, 3))


def tile_pattern_question(job):
    lay = next(o for o in job.operations if o.key == "verlegen")
    eur_per_h = _mid(HOURLY["AT"][job.trade])
    line = _mid(lay.hours_per_unit) * eur_per_h
    up = {k: (round(e[0] / line, 3), round(e[1] / line, 3))
          for k, (_l, e, _w) in TILE_PATTERN.items()}
    mat = {k: _waste_share(w) for k, (_l, _e, w) in TILE_PATTERN.items()}
    up["muster"], mat["muster"] = MUSTER_OLD["uplift"], MUSTER_OLD["material"]
    return Q("verlegeart", "Verlegeart", "choice", affects="variant",
             options=[("gerade", "Gerade / im Verband"),
                      *((k, lbl) for k, (lbl, _e, _w) in TILE_PATTERN.items()),
                      ("muster", "Bordüre oder anderes Muster")],
             default="gerade", uplift=up,
             uplift_ops={k: ["verlegen"] for k in TILE_PATTERN},
             material_uplift=mat, material_uplift_ops={k: ["belag"] for k in mat},
             note_if={k: "verschnitt_muster" for k in [*TILE_PATTERN, "muster"]})


# Laminate: the old answers and labour uplifts stay (no page prices a
# laminate pattern); their material uplift now reaches the covering only,
# not the Trittschall and the Sockelleisten.
def laminat_pattern_question(q):
    return replace(q, material_uplift_ops={k: ["belag"] for k in q.material_uplift})


# Parquet: aroundhome prices Fischgrät laying at 50-80 against Mehrschicht
# 18-40 €/m². Its extra cut as the tiles' (20-25 %). Audit 2027: it was a
# surcharge on the gluing line, and a click or nailed floor has no such line,
# so Fischgrät cost nothing there. It is a line of its own now, whichever way
# the floor is fixed.
def parkett_pattern_question(q):
    up = {"diagonal": q.uplift["diagonal"], "muster": q.uplift["muster"]}
    mat = {"diagonal": q.material_uplift["diagonal"],
           "fischgraet": _waste_share(TILE_PATTERN["fischgraet"][2]),
           "muster": q.material_uplift["muster"]}
    return Q("verlegeart", "Verlegeart", "choice", affects="variant",
             options=[("gerade", "Gerade / im Verband"), ("diagonal", "Diagonal"),
                      ("fischgraet", "Fischgrät"),
                      ("muster", "Bordüre oder anderes Muster")],
             default="gerade", uplift=up, adds={"fischgraet": ["fischgraet"]},
             material_uplift=mat, material_uplift_ops={k: ["belag"] for k in mat},
             note_if={k: "verschnitt_muster" for k in mat})


# ── Parquet versions (fliesen_boden-04) ────────────────────────────────
#
# aroundhome, 50 m² incl. material: Klick 2,750-5,500, verklebt
# 3,500-7,000, genagelt 4,500-8,750 €. Laying alone: vollflächig verklebt
# 35-60, verschraubt 30-60 €/m², so nailing costs the labour of gluing; what
# makes the nailed floor dearer is the solid plank. Audit 2027: it was priced
# WITH the glue and the Spachtel. Nails need neither: they need a wooden
# subfloor, which the note leaves to the customer. The default stays
# "verklebt" (the job was fitted to it, P05 owns that fit). Klick drops the
# gluing for a floating lay (Trittschall 2-5 €/m², aroundhome Laminat page)
# and keeps the Spachtel the job's note promises: about 13 €/m² less, at
# the low end of the page's 15-30.
Q_PK_VERLEGUNG = Q("pk_verlegung", "Verlegung", "choice", affects="variant",
                   options=[("verklebt", "Vollflächig verklebt"),
                            ("klick", "Klick, schwimmend"),
                            ("genagelt", "Genagelt oder geschraubt")],
                   default="verklebt",
                   drops={"klick": ["verkleben"], "genagelt": ["verkleben", "spachteln"]},
                   adds={"klick": ["klick"], "genagelt": ["nageln"]},
                   note_if={"genagelt": "parkett_genagelt"})
OP_PK_KLICK = Op("klick", "Parkett schwimmend verlegen (Klick) mit Trittschall", "m2",
                 (0.12, 0.20), material_per_unit=(2.00, 5.00), optional=True)
OP_PK_NAGELN = Op("nageln", "Parkett auf Holzunterkonstruktion nageln oder schrauben", "m2",
                  (0.30, 0.52), material_per_unit=(1.00, 2.50), optional=True)
OP_PK_FISCHGRAET = Op("fischgraet", "Mehraufwand Fischgrätmuster", "m2", (0.30, 0.50),
                      optional=True)


# ── Doors, profiles, pipe cut-outs (fliesen_boden-03) ──────────────────
#
# aroundhome (Laminat): "Tür kürzen ca. 30 bis 80 Euro pro Tür", "Profile ca.
# 5 bis 30 Euro pro Stück", "Ausschnitte für Heizungsrohre ab 10 Euro pro
# Stück". Door: 0.5-1.2 h lands at about 48 € at the Bodenleger mid rate.
# Profile: the page's material, fitting 0.15-0.30 h (reasoned). Cut-out:
# 0.15-0.25 h, about 11 €.
Q_TUEREN_PRICED = Q("tueren_kuerzen", "Türblätter müssen gekürzt werden", "bool",
                    affects="note", default=False,
                    note_if={"True": "tuerblatt_kuerzen_enthalten"},
                    adds={"True": ["tuerblatt"]})
Q_TUEREN_ANZAHL = Q("tueren_anzahl", "Anzahl Türblätter zum Kürzen", "number", unit="Stk",
                    affects="variant", default=1)
Q_PROFILE = Q("uebergangsprofile", "Übergangsprofile", "number", unit="Stk",
              affects="variant", default=0)
Q_ROHRE = Q("rohrausschnitte", "Ausschnitte für Heizungsrohre", "number", unit="Stk",
            affects="variant", default=0)
OP_TUERBLATT = Op("tuerblatt", "Türblatt kürzen", "Stk", (0.50, 1.20),
                  qty_from="tueren_anzahl", optional=True)
OP_PROFIL = Op("profil", "Übergangsprofil setzen", "Stk", (0.15, 0.30),
               material_per_unit=(5.00, 30.00), qty_from="uebergangsprofile")
OP_ROHR = Op("rohr", "Ausschnitt für Heizungsrohr", "Stk", (0.15, 0.25),
             qty_from="rohrausschnitte")
DOORS = ["fliesen.verlegen_boden", "boden.laminat", "boden.vinyl", "boden.parkett",
         "boden.teppich"]
PIPES = ["boden.laminat", "boden.vinyl", "boden.parkett"]


# ── Epoxidharzfuge (fliesen_boden-14) ──────────────────────────────────
#
# skylinebau (AT, net): "Epoxidharzfuge statt Zementfuge +22–45 €" per m².
# A line of its own: 0.25-0.40 h plus 10-17 €/m² material comes to about
# 33 €/m² at the Fliesen mid rate. No German page prices it; Germany uses
# the same line. Mosaik keeps its own question (pricing.py).
Q_FUGE = Q("fuge", "Fugenmaterial", "choice", affects="variant",
           options=[("zement", "Zementfuge"), ("epoxid", "Epoxidharzfuge")],
           default="zement", adds={"epoxid": ["epoxid"]})
OP_EPOXID = Op("epoxid", "Mehraufwand Epoxidharzfuge", "m2", (0.25, 0.40),
               material_per_unit=(10.00, 17.00), optional=True)
EPOXID = ["fliesen.verlegen_boden", "fliesen.verlegen_wand", "fliesen.grossformat",
          "fliesen.fugen_sanieren"]


# ── Furniture (fliesen_boden-17) ───────────────────────────────────────
#
# No page prices moving furniture for a floor layer (COMMON not_doing: do
# not price it). The answer prints who clears the room. Its own key: the
# maler `moebel` key carries a help line that says the answer is priced.
Q_BO_MOEBEL = Q("bo_moebel", "Möblierung", "choice", affects="note",
                options=[("leer", "Leer"), ("teilweise", "Teilweise möbliert"),
                         ("voll", "Voll möbliert")],
                default="leer", note_if={"teilweise": "moebel_boden", "voll": "moebel_boden"})
MOEBEL = ["boden.laminat", "boden.vinyl", "boden.parkett", "boden.teppich",
          "boden.parkett_schleifen", "fliesen.verlegen_boden"]


# ══ New jobs ═══════════════════════════════════════════════════════════

def _leisten():
    return Op("leisten", "Sockelleisten montieren", "lfm", (0.06, 0.10),
              material_per_unit=(3.00, 6.00), waste_factor=0.08, qty_from="sqrt:4")


def _silikon():
    return Op("silikon", "Silikonfugen an Wand und Einbauten", "lfm", (0.05, 0.10),
              material_per_unit=(0.80, 1.60), waste_factor=0.10, qty_from="sqrt:4")


# fliesen_boden-01 (innenausbau-02, market_at-04). Cement screed, 5 cm,
# machine-laid, on a PE sheet with edge strips: daibau 18-43 (AT), clean-
# invoice CT 15-25 incl. 9-15 material (DE), so the labour is 6-10 €/m².
# Flow screed: clean-invoice CAF material 12-22 against CT 9-15, on the
# screed line alone. Thickness: daibau's EUR steps over 5 cm (6-7 cm about
# +2.5, 8-10 cm about +6.75 €/m²) as a share of the screed material.
# Insulation as material and a light labour line, not daibau's installed
# EPS 35-90 on top of the screed labour (the brief: not stacked).
ESTRICH = J(
    key="estrich.verlegen", trade="boden", group=G, segment="Estrichleger",
    label_de="Estrich verlegen (Zementestrich)", unit="m2",
    setup_hours=(0.8, 1.2), typical_size=(20, 80),
    market_band_at=(18, 43), market_band_de=(15, 25), confidence="medium",
    sources=[DAIBAU_ESTRICH, CI_ESTRICH, FB_ESTRICH],
    note_keys=["restfeuchte_messung"],
    # A pipe needs cover: fixbuddy has a heated screed at about 7 cm.
    note_rules=[{"if": {"es_fbh": [True], "es_dicke": ["bis5"]}, "note": "estrich_fbh_dicke"}],
    guided_form=[
        Q("es_art", "Estrichart", "choice", affects="variant",
          options=[("zement", "Zementestrich (CT)"), ("fliess", "Fließestrich (CAF)")],
          default="zement", note_if={"fliess": "estrich_caf"},
          material_uplift={"fliess": (0.0, 0.833)},
          material_uplift_ops={"fliess": ["estrich"]}),
        Q("es_dicke", "Estrichdicke", "choice", affects="variant",
          options=[("bis5", "Bis 5 cm"), ("d6_7", "6 bis 7 cm"), ("d8_10", "8 bis 10 cm")],
          default="bis5", material_uplift={"d6_7": (0.10, 0.30), "d8_10": (0.40, 0.70)},
          material_uplift_ops={"d6_7": ["estrich"], "d8_10": ["estrich"]}),
        Q("es_daemmung", "Dämmung darunter", "choice", affects="variant",
          options=[("keine", "Keine"), ("trittschall", "Trittschalldämmung"),
                   ("waerme", "Wärmedämmung")],
          default="keine", adds={"trittschall": ["trittschall"], "waerme": ["waerme"]}),
        # Audit 2027: a plasticiser, a quick cement and a mesh belong to a
        # cement screed; a Calciumsulfat-Fließestrich takes none of them.
        Q("es_fbh", "Auf Fußbodenheizung (mit Estrichzusatz)", "bool", affects="variant",
          default=False, adds={"True": ["fliessmittel"]}, ignored_if={"es_art": ["fliess"]}),
        Q("es_schnell", "Schnellestrich", "bool", affects="variant",
          default=False, adds={"True": ["schnell"]}, ignored_if={"es_art": ["fliess"]}),
        Q("es_bewehrung", "Bewehrung einlegen", "bool", affects="variant",
          default=False, adds={"True": ["bewehrung"]}, ignored_if={"es_art": ["fliess"]}),
    ],
    operations=[
        Op("rand", "Randdämmstreifen setzen", "lfm", (0.02, 0.04),
           material_per_unit=(1.00, 2.00), waste_factor=0.05, qty_from="sqrt:4"),
        Op("folie", "PE-Folie auslegen", "m2", (0.01, 0.02),
           material_per_unit=(0.50, 1.00), waste_factor=0.10),
        Op("trittschall", "Trittschalldämmung verlegen", "m2", (0.04, 0.08),
           material_per_unit=(3.00, 8.00), waste_factor=0.05, optional=True),
        Op("waerme", "Wärmedämmung verlegen", "m2", (0.05, 0.10),
           material_per_unit=(8.00, 15.00), waste_factor=0.05, optional=True),
        Op("estrich", "Estrich einbringen und abziehen", "m2", (0.08, 0.13),
           material_per_unit=(9.00, 15.00), waste_factor=0.05),
        Op("fliessmittel", "Estrichzusatz für Fußbodenheizung", "m2", (0.0, 0.0),
           kind="material", material_per_unit=(3.00, 8.00), optional=True),
        # clean-invoice (DE) +3-5; fixbuddy (AT) accelerator 10-22 €/m².
        Op("schnell", "Schnellzement-Zuschlag", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(3.00, 5.00), material_by_country={"AT": (10.00, 22.00)},
           optional=True),
        # daibau 6-18 €/m² for the mesh: 0.05-0.10 h plus 3-9 € material.
        Op("bewehrung", "Bewehrungsmatten einlegen", "m2", (0.05, 0.10),
           material_per_unit=(3.00, 9.00), optional=True),
    ],
)

# fliesen_boden-06 (fenster_tueren-11, market_de-17). Per step. Sanding and
# lacquering: clean-invoice 40-70 + 10-20 + 20-40 €/Stufe (VAT not stated),
# meister-job 30-60 € brutto. The band runs from meister-job's 30 gross
# over 1.19 (25) to clean-invoice's 130 as stated. Overlay steps:
# clean-invoice Laminat 80-150, Vinyl 100-180, meister-job 110-170 with
# fitting, example 90 € material + 70 € Montage netto per step. Solid
# wood: meister-job 170-260, clean-invoice Echtholz 200-400. Germany only:
# no Austrian page.
TREPPE = J(
    key="boden.treppe_renovieren", trade="boden", group=G, segment=S_BO,
    label_de="Holztreppe renovieren", unit="Stufe",
    setup_hours=(1.0, 1.5), typical_size=(10, 18),
    market_band_at=None, market_band_de=(25, 130), confidence="medium",
    sources=[MJ_TREPPE, CI_TREPPE],
    band_by_answer={"tr_methode": {
        "renovierungsstufen": {"DE": (80, 180)},
        "massivholz": {"DE": (170, 400)}}},
    note_keys=["treppe_aufmass", "gelaender_separat"],
    guided_form=[
        Q("tr_stufen", "Anzahl Stufen", "number", unit="Stufe", affects="qty", default=14),
        Q("tr_methode", "Was wird gemacht?", "choice", affects="variant",
          options=[("schleifen", "Abschleifen und neu lackieren oder ölen"),
                   ("renovierungsstufen", "Renovierungsstufen (Laminat oder Vinyl) aufsetzen"),
                   ("massivholz", "Massivholz-Aufsatzstufen")],
          default="schleifen",
          drops={"renovierungsstufen": ["schleifen", "grundieren", "lackieren"],
                 "massivholz": ["schleifen", "grundieren", "lackieren"]},
          adds={"renovierungsstufen": ["aufsatz"], "massivholz": ["massiv"]}),
        # clean-invoice: gewendelte Treppen +20-40 %.
        Q("tr_form", "Treppenform", "choice", affects="variant",
          options=[("gerade", "Gerade"), ("gewendelt", "Gewendelt")],
          default="gerade", uplift={"gewendelt": (0.20, 0.40)}),
        Q("tr_kantenprofil", "Kantenprofile setzen", "bool", affects="variant",
          default=False, adds={"True": ["kantenprofil"]}),
        Q("tr_altbelag", "Alten Belag (Teppich, PVC) entfernen", "bool", affects="variant",
          default=False, adds={"True": ["altbelag"]}),
    ],
    operations=[
        Op("schleifen", "Stufe abschleifen (3 Durchgänge)", "Stufe", (0.40, 0.70)),
        Op("grundieren", "Grundieren", "Stufe", (0.10, 0.20), material_per_unit=(1.00, 2.00)),
        Op("lackieren", "Zweimal lackieren oder ölen", "Stufe", (0.25, 0.40),
           material_per_unit=(3.00, 6.00)),
        # meister-job example: 90 € material and 70 € Montage per step.
        Op("aufsatz", "Renovierungsstufe zuschneiden und aufsetzen", "Stufe", (1.00, 1.50),
           material_per_unit=(80.00, 100.00), optional=True),
        Op("massiv", "Massivholz-Aufsatzstufe zuschneiden und aufsetzen", "Stufe",
           (1.30, 1.90), material_per_unit=(110.00, 160.00), optional=True),
        # meister-job: Kantenprofile 9-18 €.
        Op("kantenprofil", "Kantenprofil setzen", "Stufe", (0.10, 0.20),
           material_per_unit=(9.00, 18.00), optional=True),
        # clean-invoice: Demontage Altbelag +200-600 € pauschal.
        Op("altbelag", "Alten Belag von den Stufen entfernen", "psch", (4.00, 9.00),
           qty_from="once", optional=True),
    ],
)

# fliesen_boden-07 (maler-17, dach_fassade-14, market_de-13). All clean-
# invoice figures are gross ("inkl. Material, Arbeit und MwSt."): the band
# Abdichtung + Belag 150-350 / 1.19 = 126-294 net. The 8 m² example's
# one-off positions (Wandanschluss 100-200, Entwässerung 150-350) are lines
# of their own, once per job. Abdichtung answers on that line alone, from
# the page's installed prices: Dichtschlämme 50-100 (default), Bitumen
# 80-130 (about +40 %), Flüssigkunststoff 125-200 (about +115 %). Germany
# only: no Austrian page.
BALKON = J(
    key="fliesen.balkon_sanierung", trade="fliesen", group=G, segment=S_FL,
    label_de="Balkon sanieren (Abdichtung und Belag)", unit="m2",
    setup_hours=(1.5, 2.5), typical_size=(6, 15),
    market_band_at=None, market_band_de=(126, 294), confidence="medium",
    sources=[CI_BALKON],
    note_keys=["gefaelle", "gelaender_separat", "witterung"],
    guided_form=[
        Q("bs_altbelag", "Alten Belag entfernen", "bool", affects="variant",
          default=True, drops={"False": ["altbelag"]}),
        Q("bs_abdichtung", "Abdichtung", "choice", affects="variant",
          options=[("dichtschlaemme", "Dichtschlämme"), ("bitumen", "Bitumenbahn"),
                   ("fluessig", "Flüssigkunststoff (PU/PMMA)")],
          default="dichtschlaemme",
          uplift={"bitumen": (0.25, 0.55), "fluessig": (0.90, 1.40)},
          material_uplift={"bitumen": (0.25, 0.55), "fluessig": (0.90, 1.40)},
          uplift_ops={"bitumen": ["abdichtung"], "fluessig": ["abdichtung"]},
          material_uplift_ops={"bitumen": ["abdichtung"], "fluessig": ["abdichtung"]}),
        # WPC 25-50, Beschichtung 80-140 against Feinsteinzeug 70-150 (gross).
        Q("bs_belag", "Neuer Belag", "choice", affects="variant",
          options=[("fliesen", "Feinsteinzeug"), ("wpc", "WPC-Klickfliesen"),
                   ("beschichtung", "Flüssigbeschichtung")],
          default="fliesen",
          drops={"wpc": ["fliesen"], "beschichtung": ["fliesen"]},
          adds={"wpc": ["wpc"], "beschichtung": ["beschichtung"]}),
        # Example: Beton 250-500 € on 8 m², about 31-62 €/m² gross.
        Q("bs_beton", "Betonuntergrund ausbessern", "bool", affects="variant",
          default=False, adds={"True": ["beton"]}),
    ],
    operations=[
        # Example: Altbelag 300-500 € on 8 m², about 31-52 €/m² net.
        Op("altbelag", "Alten Belag entfernen und entsorgen", "m2", (0.45, 0.70),
           debris_kg_per_unit=(30, 50)),
        Op("abdichtung", "Abdichtung mit Anschlüssen", "m2", (0.50, 0.80),
           material_per_unit=(15.00, 30.00), waste_factor=0.08),
        Op("fliesen", "Feinsteinzeug frostsicher verlegen inkl. Material", "m2", (0.70, 1.10),
           material_per_unit=(30.00, 45.00), waste_factor=0.08),
        # The page's 25-50 € is for click tiles laid loose, not for boards on
        # a substructure.
        Op("wpc", "WPC-Klickfliesen lose verlegen", "m2", (0.30, 0.50),
           material_per_unit=(10.00, 22.00), waste_factor=0.08, optional=True),
        Op("beschichtung", "Flüssigbeschichtung als Nutzschicht", "m2", (0.60, 1.00),
           material_per_unit=(25.00, 45.00), optional=True),
        Op("beton", "Betonuntergrund ausbessern", "m2", (0.40, 0.80),
           material_per_unit=(8.00, 15.00), optional=True),
        Op("wandanschluss", "Wandanschluss abdichten", "psch", (1.20, 2.40),
           material_per_unit=(20.00, 40.00), qty_from="once"),
        Op("entwaesserung", "Entwässerung, Rinne oder Tropfkante", "psch", (1.50, 3.50),
           material_per_unit=(50.00, 120.00), qty_from="once"),
    ],
)

# fliesen_boden-10. Labour, as the other tile jobs: skylinebau (AT, net)
# Naturstein 110-180 €/m² Arbeitsleistung; meister-job Verlegung 40-120.
# The two bands meet at 110-120, where the lines land. Kleber and Fuge:
# meister-job 8-15 €/m². The stone: clean-invoice 30-100 (default),
# meister-job Marmor 80-150. No page prices an Imprägnierung (a note says
# it is not included) or Schiefer.
NATURSTEIN = J(
    key="fliesen.naturstein", trade="fliesen", group=G, segment=S_FL,
    label_de="Natursteinboden verlegen", unit="m2",
    setup_hours=(1.5, 2.5), typical_size=(8, 30),
    market_band_at=(110, 180), market_band_de=(40, 120), confidence="medium",
    # Audit 2027: Germany opened at the very top of its range. Its pages put
    # the laying at 60-120 and 70-100; 0.75 lands near 90 €/m².
    hours_factor={"DE": 0.75},
    sources=[SKYLINE, MJ_NATURSTEIN, CI_FLIESEN, MJ_NATURSTEIN_MUSTER, CI_FLIESENLEGER,
             TL_NATURSTEIN],
    band_by_answer={"belag_bauseits": {"False": {"DE": (103, 265)}}},
    note_keys=["naturstein_impraegnierung", "untergrund_eben"],
    guided_form=[
        # meister-job: simple 40-70, elaborate patterns 50-120 €/m².
        Q("ns_muster", "Verlegemuster", "choice", affects="variant",
          options=[("gerade", "Gerade oder Bahnen"),
                   ("aufwendig", "Römischer Verband, Diagonal oder Muster")],
          default="gerade", uplift={"aufwendig": (0.30, 0.60)},
          uplift_ops={"aufwendig": ["verlegen"]}, note_if={"aufwendig": "verschnitt_muster"}),
        Q("ns_abdichtung", "Im Bad oder in der Dusche (Abdichtung)", "bool", affects="variant",
          default=False, adds={"True": ["abdichtung"]}),
        replace(Q_BELAG_BAUSEITS_PRICED),
        Q("belag_qualitaet", "Belagqualität, wenn der Betrieb liefert", "choice",
          affects="variant",
          options=[("standard", "Granit, Travertin oder Kalkstein"), ("marmor", "Marmor")],
          default="standard", material_uplift={"marmor": _tier_uplift((80, 150), (30, 100))},
          material_uplift_ops={"marmor": ["belag"]}),
    ],
    operations=[
        Op("grundierung", "Grundierung", "m2", (0.04, 0.06)),
        Op("verlegen", "Naturstein verlegen (Kombiverfahren)", "m2", (0.95, 1.45)),
        Op("verfugen", "Verfugen", "m2", (0.15, 0.25)),
        _silikon(),
        Op("kleber", "Natursteinkleber und Fugenmasse", "m2", (0, 0), kind="material",
           material_per_unit=(8.00, 15.00), waste_factor=0.05),
        Op("abdichtung", "Verbundabdichtung Nassbereich", "m2", (0.30, 0.50),
           material_per_unit=(8.00, 14.00), waste_factor=0.08,
           note_keys=["abdichtung_nassbereich"], optional=True),
        belag_op("Naturstein liefern", (30.00, 100.00)),
    ],
)

# fliesen_boden-11. meister-job: Bahnen verlegen 10-25 €/m², Klick 11-25;
# Kleber 1.50-2.50, Nähte 1.50-6 €/m²; Sockelleisten 6 € material + 5 €
# Montage per lfm (asked, not assumed). Covering: Bahnen 16.50-55, Klick
# 40-80 €/m², the Klick share on the covering line alone. Kork: no page.
# Germany only.
LINOLEUM = J(
    key="boden.linoleum", trade="boden", group=G, segment=S_BO,
    label_de="Linoleum verlegen", unit="m2",
    setup_hours=(1.0, 1.5), typical_size=(15, 50),
    market_band_at=None, market_band_de=(10, 25), confidence="medium",
    sources=[MJ_LINOLEUM],
    note_keys=["raumklima", "untergrund_eben"],
    guided_form=[
        Q("ln_art", "Ausführung", "choice", affects="variant",
          options=[("bahnen", "Bahnenware, verklebt"), ("klick", "Klick-Linoleum")],
          default="bahnen", drops={"klick": ["kleber", "naehte"]},
          material_uplift={"klick": _tier_uplift((40, 80), (16.5, 55))},
          material_uplift_ops={"klick": ["belag"]}),
        Q("ln_leisten", "Sockelleisten montieren", "bool", affects="variant",
          default=False, adds={"True": ["leisten"]}),
        replace(Q_BELAG_BAUSEITS_PRICED),
    ],
    operations=[
        Op("verlegen", "Linoleum zuschneiden und verlegen", "m2", (0.18, 0.28)),
        Op("kleber", "Linoleumkleber", "m2", (0, 0), kind="material",
           material_per_unit=(1.50, 2.50), waste_factor=0.05),
        Op("naehte", "Nähte fräsen und verschweißen", "m2", (0.03, 0.06),
           material_per_unit=(0.50, 1.50)),
        Op("leisten", "Sockelleisten montieren", "lfm", (0.08, 0.10),
           material_per_unit=(5.00, 7.00), waste_factor=0.08, qty_from="sqrt:4",
           optional=True),
        belag_op("Linoleum liefern", (16.50, 55.00)),
    ],
)

# fliesen_boden-12. Refresh without sanding: meister-job 7.50-13 €/m²
# (Öl 2.50-3 €/m²), aroundhome "Reinigen und Ölen ohne Schleifen" 15-30;
# the band spans both. A lacquered floor is cleaned and given a care coat
# instead (aroundhome 5-15). Germany only.
AUFFRISCHEN = J(
    key="boden.parkett_auffrischen", trade="boden", group=G, segment=S_BO,
    label_de="Parkett auffrischen (ohne Schleifen)", unit="m2",
    setup_hours=(0.6, 1.0), typical_size=(20, 60),
    market_band_at=None, market_band_de=(7.5, 30), confidence="high",
    sources=[MJ_PARKETT_OEL, AH_PARKETT],
    note_keys=["trocknung_nutzung"],
    guided_form=[
        Q("pa_oberflaeche", "Oberfläche", "choice", affects="variant",
          options=[("geoelt", "Geölt oder gewachst"), ("lackiert", "Lackiert")],
          default="geoelt", drops={"lackiert": ["oelen"]}, adds={"lackiert": ["pflege"]}),
        replace(Q_BO_MOEBEL),
    ],
    operations=[
        Op("reinigen", "Grundreinigung", "m2", (0.04, 0.07)),
        Op("anschleifen", "Pad-Zwischenschliff", "m2", (0.04, 0.06)),
        Op("oelen", "Pflegeöl auftragen und einpolieren", "m2", (0.06, 0.10),
           material_per_unit=(2.50, 3.00), waste_factor=0.05),
        Op("pflege", "Pflegemittel für Lack auftragen", "m2", (0.04, 0.07),
           material_per_unit=(1.00, 2.00), optional=True),
    ],
)

# fliesen_boden-13. daibau parkettverlegung: Sesselleisten 50 lfm ca.
# 450-750 € (9-15 €/lfm); daibau laminatboden: montieren 8-16 €/lm.
# aroundhome: 8-15 €/lfm material plus 5-7 Montage (13-22). The lines:
# about 14 €/lfm with the strip.
SOCKELLEISTEN = J(
    key="boden.sockelleisten", trade="boden", group=G, segment=S_BO,
    label_de="Sockelleisten montieren (Holz oder MDF)", unit="lfm",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(20, 60),
    market_band_at=(8, 16), market_band_de=(13, 22), confidence="high",
    sources=[DAIBAU_PV, DAIBAU_LAMINAT, AH_LAMINAT],
    guided_form=[
        Q("sl_bauseits", "Leisten werden beigestellt", "bool", affects="variant",
          default=False, drops={"True": ["leiste"]}),
        Q("sl_alt", "Alte Leisten entfernen", "bool", affects="variant",
          default=False, adds={"True": ["demontage"]}),
    ],
    operations=[
        Op("demontage", "Alte Sockelleisten demontieren", "lfm", (0.03, 0.06), optional=True),
        Op("montage", "Sockelleisten zuschneiden und montieren", "lfm", (0.08, 0.12)),
        Op("leiste", "Sockelleiste mit Ecken und Befestigung", "lfm", (0.0, 0.0),
           kind="material", material_per_unit=(6.00, 10.00), waste_factor=0.08),
    ],
)

NEW_JOBS = [ESTRICH, TREPPE, BALKON, NATURSTEIN, LINOLEUM, AUFFRISCHEN, SOCKELLEISTEN]

# For `sources.JOB_SOURCES` (every job needs an entry); the same dicts the
# jobs carry, so `sources.apply` adds nothing twice.
P07_JOB_SOURCES = {j.key: list(j.sources) for j in NEW_JOBS}


def _swap(job, key, new):
    i = next(i for i, q in enumerate(job.guided_form) if q.key == key)
    job.guided_form[i] = replace(new)


def _add_ops(job, ops):
    have = {o.key for o in job.operations}
    assert not have & {o.key for o in ops}, (job.key, have & {o.key for o in ops})
    job.operations = list(job.operations) + [replace(o) for o in ops]


def _add_qs(job, qs, before="belag_bauseits"):
    have = {q.key for q in job.guided_form}
    assert not have & {q.key for q in qs}, (job.key, have & {q.key for q in qs})
    keys = [q.key for q in job.guided_form]
    at = keys.index(before) if before in keys else len(keys)
    job.guided_form = job.guided_form[:at] + [replace(q) for q in qs] + job.guided_form[at:]


def _add_sources(job, srcs):
    seen = {(s.get("url"), s.get("figure")) for s in job.sources if isinstance(s, dict)}
    job.sources = list(job.sources) + [s for s in srcs if (s["url"], s["figure"]) not in seen]


def apply(jobs) -> None:
    """The changes to existing floor jobs. Runs after `pricing.apply`."""
    import pricing
    by = {j.key: j for j in jobs}
    named = set(BELAG) | set(DOORS) | set(PIPES) | set(EPOXID) | set(MOEBEL)
    missing = sorted(named - set(by))
    assert not missing, f"boden_gold names jobs that do not exist: {missing}"

    # calc_tool-04: the covering.
    old_material = {k: [o.key for o in by[k].operations if any(o.material_per_unit)]
                    for k in BELAG}
    for key, (label, default, tiers, srcs, band) in BELAG.items():
        j = by[key]
        _add_ops(j, [belag_op(label, tiers[default][1])])
        _swap(j, "belag_bauseits", Q_BELAG_BAUSEITS_PRICED)
        q = belag_quality(default, tiers)
        if q:
            _add_qs(j, [q], before="__end__")
        if band:
            j.band_by_answer = {**(j.band_by_answer or {}), "belag_bauseits": {"False": band}}
        _add_sources(j, srcs)

    # fliesen_boden-05: the laying pattern.
    for key in ("fliesen.verlegen_boden", "fliesen.verlegen_wand"):
        _swap(by[key], "verlegeart", tile_pattern_question(by[key]))
    lam = by["boden.laminat"]
    _swap(lam, "verlegeart",
          laminat_pattern_question(next(q for q in lam.guided_form if q.key == "verlegeart")))
    pk = by["boden.parkett"]
    _swap(pk, "verlegeart",
          parkett_pattern_question(next(q for q in pk.guided_form if q.key == "verlegeart")))
    pk.band_by_answer = {**(pk.band_by_answer or {}),
                         "verlegeart": {"fischgraet": {"DE": (50, 80)}}}

    # fliesen_boden-04: parquet versions, Massivholzdielen, the label.
    pk.label_de = "Parkett verlegen"
    _add_ops(pk, [OP_PK_KLICK, OP_PK_NAGELN, OP_PK_FISCHGRAET])
    pk.note_rules = [{"if": {"pk_verlegung": ["klick"], "parkettart": ["massiv", "dielen"]},
                      "note": "parkett_klick_massiv"}]
    _add_qs(pk, [Q_PK_VERLEGUNG], before="parkettart")
    # Nails go into wood: there is no screed or old tile to ask about.
    unt = next(q for q in pk.guided_form if q.key == "untergrund")
    _swap(pk, "untergrund", replace(unt, ignored_if={"pk_verlegung": ["genagelt"]}))
    art = next(q for q in pk.guided_form if q.key == "parkettart")
    _swap(pk, "parkettart", replace(
        art, options=[*art.options, ("dielen", "Massivholzdielen, werden geschliffen")],
        adds={**art.adds, "dielen": ["schleifen"]}))

    # fliesen_boden-03: doors, profiles, pipe cut-outs.
    for key in DOORS:
        j = by[key]
        _swap(j, "tueren_kuerzen", Q_TUEREN_PRICED)
        _add_qs(j, [Q_TUEREN_ANZAHL, Q_PROFILE], before="belag_bauseits")
        _add_ops(j, [OP_TUERBLATT, OP_PROFIL])
        _add_sources(j, [AH_LAMINAT])
    for key in PIPES:
        _add_qs(by[key], [Q_ROHRE], before="belag_bauseits")
        _add_ops(by[key], [OP_ROHR])

    # fliesen_boden-14: Epoxidharzfuge.
    for key in EPOXID:
        _add_qs(by[key], [Q_FUGE], before="belag_bauseits")
        _add_ops(by[key], [OP_EPOXID])
        _add_sources(by[key], [SKYLINE])

    # fliesen_boden-17: who clears the room (a note, not a price).
    for key in MOEBEL:
        _add_qs(by[key], [Q_BO_MOEBEL], before="__end__")

    # Audit 2027: an answer about the covering does not make the skirting, the
    # primer or the carpet's strips dearer.
    for job, qk, lab, mat in (
            ("boden.vinyl", "verlegung", ["verlegen"], None),
            ("boden.teppich", "verlegung", ["vorbereiten", "verlegen"],
             ["vorbereiten", "verlegen"]),
            ("boden.belag_entfernen", "belagsart", ["entfernen", "kleberreste"], None),
            ("boden.ausgleich", "hoehe", ["ausgleichen"], ["ausgleichen"])):
        q = next(q for q in by[job].guided_form if q.key == qk)
        q.uplift_ops = {a: list(lab) for a in q.uplift}
        if mat:
            q.material_uplift_ops = {a: list(mat) for a in q.material_uplift}
    # The tiles of a stair, per step: clean-invoice Feinsteinzeug 10-25 €/m²
    # on 0.46 m² (tread 0.30 and riser 0.16 m at 1 m width), with a quarter
    # cut away.
    tr = by["fliesen.treppe"]
    _add_ops(tr, [Op("belag", "Fliesen für die Stufen liefern", "Stufe", (0.0, 0.0),
                     kind="material", material_per_unit=(4.60, 11.50), waste_factor=0.25,
                     optional=True)])
    setz = next(q for q in tr.guided_form if q.key == "setzstufe")
    setz.material_uplift_ops = {a: ["mat", "belag"] for a in setz.material_uplift}
    for q in tr.guided_form:
        if q.material_uplift and not q.material_uplift_ops:
            q.material_uplift_ops = {a: ["mat"] for a in q.material_uplift}
    _swap(tr, "belag_bauseits", Q_BELAG_BAUSEITS_PRICED)
    _add_sources(tr, [CI_FLIESEN])
    # A cove costs more as adhesive and as skirting piece.
    so = next(q for q in by["fliesen.sockelleisten"].guided_form if q.key == "art")
    so.material_uplift_ops = {a: ["mat", "fertigsockel"] for a in so.material_uplift}
    # Glued carpet: clean-invoice 8-20, trustlocal 5-20 plus 4-10 disposal,
    # aroundhome 5-25; the lower end gross.
    by["boden.belag_entfernen"].band_by_answer = {
        "belagsart": {"teppich_geklebt": {"AT": None, "DE": (7.56, 30)}}}

    # A material uplift that reached every material line (Kleber, Fuge,
    # Trittschall ...) before the covering was a line keeps reaching exactly
    # those: "Epoxidharzfuge" must not double the price of the mosaic itself.
    for key, mats in old_material.items():
        for q in by[key].guided_form:
            if q.material_uplift and not q.material_uplift_ops:
                q.material_uplift_ops = {a: list(mats) for a in q.material_uplift}

    # No bare pricing entry may reach a question of a new job.
    ours = {q.key for j in NEW_JOBS for q in j.guided_form}
    clash = sorted(k for k in ours if k in pricing.PRICING)
    assert not clash, f"P07 question keys priced by pricing.PRICING: {clash}"
