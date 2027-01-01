"""Fliesen and Boden audit (1 January 2027): jobs the two trades were missing.

**Pages.** Every page named in a source below was opened on 1 January 2027.
Bands are net: a page that prints gross prices is divided by 1.19 (DE). Where
a page does not say, the lower end is read as gross and the upper end as it
stands. A price on a page sets the band of that page's country only; the other
country shows no range. A page that only says "from" gives no range.

**Hours.** No page states a working time. Every hour range is an estimate of
this audit, fitted to the band where there is one, and so is a material price
without a page. Those jobs are "low".

**Rates.** Mid rates EUR/h: Fliesen 52 (AT) and 52.5 (DE), Boden 48 in both.

**Keys.** Question keys are prefixed per job and priced inline; `belag_bauseits`
is the shared one. Everything that belongs to these jobs (notes, buyer words,
aliases, links) stands at the end and is picked up by the shared tables.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op
from audit_bau import TROCKENESTRICH
from audit_sanitaer import _menge, _num, _pick, _yes
from boden_gold import (Q_BELAG_BAUSEITS_PRICED, _tier_uplift, _leisten, belag_op)
from sanitaer_gold_b import S as _s

TRADES = {"fliesen": ("Boden & Fliesen", "Fliesenleger"),
          "boden": ("Boden & Fliesen", "Bodenleger")}


def _job(trade, key, label, unit, segment=None, **kw):
    kw.setdefault("setup_hours", (0.8, 1.4))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if kw["typical_size"] == (1, 1):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    group, seg = TRADES[trade]
    return J(key=key if "." in key else f"{trade}.{key}", trade=trade, group=group,
             segment=segment or seg, label_de=label, unit=unit, market_band_at=at,
             market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de)) if b is None], **kw)


# ── Pages ────────────────────────────────────────────────────────────────
def _ci(page, fig, unit="m²", as_of="2026-02-11", vat="unknown"):
    return _s("https://www.clean-invoice.com/" + page, fig, unit, as_of, vat, "DE")


def _mj(page, fig, unit="m²", vat="unknown"):
    return _s(f"https://meister-job.de/{page}/", fig, unit, "2026-09-02", vat, "DE")


def _sky(page, fig, unit="m²"):
    return _s("https://www.skylinebau.com/" + page, fig, unit, "2026-10", "net", "AT")


def _dus(page, fig, unit):
    return _s(f"https://duesseldorfer-bodenleger.de/{page}/", fig, unit, "2027-01", "gross", "DE")


_AH_BODEN = "https://www.aroundhome.de/bodenverlegung/preise-kosten/"
_CI_DUSCHE = _ci("wissen/allgemein/bodengleiche-dusche-kosten",
                 "Gefälle-Estrich oder Duschelement 200–500 €, Abdichtung 200–400 €, Fliesen mit "
                 "Verlegung (4–6 m²) 400–800 €, Silikon und Abschluss 80–150 €", "psch", "2026-03")
_SKY_DUSCHE = _sky("en/bathroom-renovation-vienna/",
                   "Bodengleiche Dusche 1.400–3.200 € (Ablauf, Gefälle, Abdichtung, Rinne); "
                   "Verbundabdichtung 38–55 €/m²", "psch")


# ══ Fliesen ═══════════════════════════════════════════════════════════════

# The tiler's share of a level shower: the fall, the sealing, the tiles. The
# drain, the channel and the pipe are the plumber's (note). The German range is
# the sum of the page's four tiler positions, tiles included, so it stands on
# the answer "the firm supplies the tiles": 880-1,850 EUR, the lower end / 1.19.
# The Viennese figure contains the drain and the channel: a check from above.
# Sealing and laying use the hours of `verlegen_boden` and `verlegen_wand`,
# with a third more on the floor for the small area cut to a fall.
DUSCHE = _job(
    "fliesen", "dusche_bodengleich", "Bodengleiche Dusche fliesen (Gefälle, Abdichtung, Fliesen)",
    "Stk", setup_hours=(1.2, 2.0),
    sources=[_CI_DUSCHE, _SKY_DUSCHE],
    band_by_answer={"belag_bauseits": {"False": {"AT": None, "DE": (739.5, 1850)}}},
    note_keys=["dusche_ablauf", "dusche_aufbauhoehe"],
    guided_form=[
        _menge("du_anzahl", "Anzahl Duschen", "Stk", 1),
        _num("du_boden", "Bodenfläche der Dusche", "m2", 1.5),
        _num("du_wand", "Wandfläche in der Dusche", "m2", 4.5),
        _pick("du_gefaelle", "Gefälle zum Ablauf", [
            ("estrich", "Gefälleestrich herstellen"),
            ("element", "Duschelement mit Gefälle einbauen"),
            ("vorhanden", "Gefälle ist schon vorhanden")], "estrich",
            drops={"element": ["gefaelle"], "vorhanden": ["gefaelle"]},
            adds={"element": ["element"]}),
        # A point drain falls from four sides; the channel from one.
        _pick("du_ablauf", "Ablauf", [
            ("rinne", "Duschrinne (Gefälle in eine Richtung)"),
            ("punkt", "Punktablauf (Gefälle von vier Seiten)")], "rinne",
            uplift={"punkt": (0.15, 0.30)}, uplift_ops={"punkt": ["gefaelle", "boden"]}),
        _pick("du_fliese", "Fliesen am Duschboden", [
            ("format", "Bis 60 x 60 cm"), ("mosaik", "Mosaik")], "format",
            uplift={"mosaik": (0.15, 0.35)}, uplift_ops={"mosaik": ["boden"]},
            material_uplift={"mosaik": (1.40, 2.60)},
            material_uplift_ops={"mosaik": ["belag_boden"]}),
        _num("du_nischen", "Nischen in der Wand", "Stk", 0),
        _num("du_silikon", "Länge der Silikonfugen", "lfm", 8),
        replace(Q_BELAG_BAUSEITS_PRICED, adds={"False": ["belag", "belag_boden"]}),
    ],
    operations=[
        # 200-500 EUR: 3-5.5 h and a few bags of screed for about 1.5 m².
        Op("gefaelle", "Gefälleestrich in der Dusche herstellen", "Stk", (3.0, 5.5),
           material_per_unit=(20, 60)),
        Op("element", "Duschelement mit Gefälle liefern und einbauen", "Stk", (1.2, 2.2),
           material_per_unit=(100, 280)),
        Op("ablauf", "Ablauf oder Rinne in die Abdichtung einbinden", "Stk", (1.0, 2.0),
           material_per_unit=(15, 30)),
        Op("abdichtung", "Verbundabdichtung Duschboden", "m2", (0.30, 0.50),
           material_per_unit=(8, 14), waste_factor=0.10, qty_from="du_boden",
           note_keys=["abdichtung_nassbereich"]),
        Op("abdichtung_wand", "Verbundabdichtung Duschwand", "m2", (0.25, 0.40),
           material_per_unit=(8, 12), waste_factor=0.08, qty_from="du_wand"),
        Op("boden", "Duschboden fliesen und verfugen", "m2", (0.95, 1.60),
           material_per_unit=(4.5, 8), waste_factor=0.10, qty_from="du_boden"),
        Op("wand", "Duschwand fliesen und verfugen", "m2", (0.50, 0.80),
           material_per_unit=(4.5, 8), waste_factor=0.05, qty_from="du_wand"),
        Op("nische", "Nische abdichten und fliesen", "Stk", (1.0, 1.8),
           material_per_unit=(10, 25), qty_from="du_nischen"),
        Op("silikon", "Silikonfugen ziehen", "lfm", (0.05, 0.10),
           material_per_unit=(0.8, 1.6), waste_factor=0.10, qty_from="du_silikon"),
        # clean-invoice Feinsteinzeug 10-25 EUR/m².
        Op("belag", "Wandfliesen liefern", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(10, 25), waste_factor=0.10, qty_from="du_wand"),
        Op("belag_boden", "Bodenfliesen liefern", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(10, 25), waste_factor=0.18, qty_from="du_boden"),
    ],
)

# steinrein.com, both countries: the same firm's "from" prices, so no range.
# 16 and 26.90 EUR gross (AT) are 13.33 and 22.42 net, 15 and 25 (DE) 12.61
# and 21.01; the lines land above both. Terrazzo ground, filled and sealed:
# skylinebau 90-220 EUR/m² net.
STEIN_SCHLEIFEN = _job(
    "fliesen", "stein_schleifen", "Steinboden schleifen und polieren", "m2",
    setup_hours=(1.5, 2.5), typical_size=(15, 45),
    sources=[_s("https://www.steinrein.com/at/preisliste/",
                "Microschliff ab 16, Schleifverfahren ab 26,90 €/m² inkl. USt.", "m²",
                "2026-11-10", "gross", "AT"),
             _s("https://www.steinrein.com/kosten/steinbodensanierung/",
                "Microschliff ab 15, Planschliff ab 25 €/m² inkl. MwSt.", "m²", "2026-12-29",
                "gross", "DE"),
             _sky("en/floor-renovation-vienna/",
                  "Terrazzo schleifen, füllen und versiegeln 90–220 €/m²")],
    band_by_answer={"ss_stein": {"terrazzo": {"AT": (90, 220), "DE": None}}},
    note_keys=["stein_probeflaeche"],
    guided_form=[
        _menge("ss_flaeche", "Bodenfläche", "m2", 30),
        _pick("ss_stein", "Steinart", [
            ("marmor", "Marmor, Kalkstein oder Solnhofer"), ("granit", "Granit oder Gneis"),
            ("terrazzo", "Terrazzo")], "marmor",
            uplift={"granit": (0.50, 1.00), "terrazzo": (1.00, 1.80)},
            uplift_ops={"granit": ["schleifen", "micro"], "terrazzo": ["schleifen", "micro"]},
            adds={"terrazzo": ["fuellen", "impraegnieren"]}),
        _pick("ss_umfang", "Umfang", [
            ("schliff", "Schleifen in mehreren Gängen (Kratzer, Kanten)"),
            ("micro", "Nur auffrischen (Microschliff)")], "schliff",
            drops={"micro": ["schleifen"]}, adds={"micro": ["micro"]}),
        _yes("ss_politur", "Auf Glanz polieren", "politur"),
        _yes("ss_loecher", "Löcher und Risse füllen", "fuellen"),
        _yes("ss_schutz", "Imprägnieren oder versiegeln", "impraegnieren"),
    ],
    operations=[
        Op("schleifen", "Steinboden schleifen (mehrere Körnungen)", "m2", (0.35, 0.60),
           material_per_unit=(3, 6)),
        Op("micro", "Microschliff", "m2", (0.18, 0.32), material_per_unit=(1.5, 3)),
        Op("fuellen", "Löcher und Risse mit Steinkitt füllen", "m2", (0.15, 0.35),
           material_per_unit=(3, 8)),
        Op("politur", "Polieren", "m2", (0.15, 0.30), material_per_unit=(2, 4)),
        Op("impraegnieren", "Imprägnieren oder versiegeln", "m2", (0.05, 0.10),
           material_per_unit=(2, 5), waste_factor=0.05),
    ],
)


# ══ Boden und Estrich ═════════════════════════════════════════════════════

# The same work as trockenbau.trockenestrich: same form, hours and material,
# at the floor layer's own rate. The ranges are that job's.
TROCKEN = _job(
    "boden", "estrich.trocken", "Trockenestrich verlegen", "m2", segment="Estrichleger",
    setup_hours=TROCKENESTRICH.setup_hours, typical_size=TROCKENESTRICH.typical_size,
    at=TROCKENESTRICH.market_band_at, de=TROCKENESTRICH.market_band_de, messy=False,
    sources=[dict(s) for s in TROCKENESTRICH.sources] + [
        _ci("lexikon/trockenestrich", "Trockenestrich gesamt 30–60 €/m²: Platten 12–25, "
            "Schüttung 5–12, Trittschall 3–8, Verlegung 15–25"),
        _sky("en/screed-laying-vienna/", "Trockenestrich Gipsfaser 60–95 €/m², "
             "Ausgleichsschüttung 12–28 €/m²")],
    note_keys=list(TROCKENESTRICH.note_keys),
    guided_form=[replace(q) for q in TROCKENESTRICH.guided_form],
    operations=[replace(o) for o in TROCKENESTRICH.operations])

# AT 20-50 EUR/m² net to repair or grind a screed (skylinebau). DE: preparing
# the floor, "spachteln, schleifen oder alte Kleberreste entfernen" 10-25.
# Cracks and hollow patches have no page: estimates.
ESTRICH_SANIEREN = _job(
    "boden", "estrich.sanieren", "Estrich schleifen und ausbessern", "m2",
    segment="Estrichleger", setup_hours=(0.8, 1.4), typical_size=(15, 45),
    at=(20, 50), de=(8.4, 25),
    sources=[_sky("en/floor-renovation-vienna/", "Estrich ausbessern oder schleifen 20–50 €/m²"),
             _mj("was-kosten-estrich-verlegen", "Boden spachteln, schleifen oder alte Kleberreste "
                 "entfernen 10–25 €/m²")],
    hours_factor={"DE": 0.80},
    note_keys=["staub", "estrich_zustand"],
    guided_form=[
        _menge("ea_flaeche", "Bodenfläche", "m2", 30),
        _pick("ea_oberflaeche", "Was liegt auf dem Estrich?", [
            ("sauber", "Nichts, nur Staub und Unebenheiten"), ("kleber", "Alte Kleberreste"),
            ("anstrich", "Alter Anstrich oder Beschichtung")], "sauber",
            uplift={"kleber": (0.40, 0.80), "anstrich": (0.30, 0.60)},
            uplift_ops={"kleber": ["schleifen"], "anstrich": ["schleifen"]},
            note_if={"kleber": "asbest_altbau", "anstrich": "asbest_altbau"}),
        _num("ea_risse", "Risse schließen, Länge", "lfm", 0),
        _num("ea_hohl", "Hohle oder lose Stellen erneuern", "m2", 0),
    ],
    operations=[
        Op("schleifen", "Estrich schleifen und absaugen", "m2", (0.22, 0.38),
           material_per_unit=(1, 2.5), debris_kg_per_unit=(1, 3)),
        Op("grundieren", "Grundieren", "m2", (0.03, 0.06), material_per_unit=(1, 2)),
        Op("riss", "Riss aufschneiden, verdübeln und mit Harz schließen", "lfm", (0.25, 0.45),
           material_per_unit=(3, 6), qty_from="ea_risse"),
        Op("hohl", "Lose Stelle ausbrechen und neu schließen", "m2", (0.80, 1.40),
           material_per_unit=(10, 20), debris_kg_per_unit=(60, 100), qty_from="ea_hohl"),
    ],
)

# A patch of staves taken out and glued back, sanded and sealed on the spot:
# 150-400 EUR each, gross. skylinebau's 35-90 EUR is for a single stave within
# a bigger job, another unit, so Austria has no range. Scratches: 20-100 EUR.
PARKETT_REPARIEREN = _job(
    "boden", "parkett_reparieren", "Parkett reparieren (einzelne Stellen)", "Stk",
    setup_hours=(0.5, 0.9), de=(126.05, 336.13), messy=False,
    sources=[_dus("parkett-reparieren", "Eine Stelle 150–400 € mit Ausbau, Ersatzholz, "
                  "Einkleben, Anschleifen und Oberfläche (inkl. MwSt.)", "Stk"),
             _mj("was-kosten-parkett-reparieren", "Kratzer füllen 20–100 €; Stundensatz 40–60 €",
                 "Stk", "net"),
             _sky("wohnungsinstandsetzung-wien/", "Parkett ausbessern, einzelne Stäbe tauschen "
                  "35–90 €/Stk", "Stk")],
    band_by_answer={"pr_art": {"kratzer": {"AT": None, "DE": (20, 100)}}},
    guided_form=[
        _menge("pr_stellen", "Anzahl der Stellen", "Stk", 1),
        _pick("pr_art", "Was ist zu tun?", [
            ("tauschen", "Beschädigte Stäbe austauschen"),
            ("lose", "Lose Stäbe neu verkleben"),
            ("kratzer", "Kratzer oder Dellen füllen")], "tauschen",
            drops={"lose": ["tauschen", "holz"], "kratzer": ["tauschen", "holz"]},
            adds={"lose": ["lose"], "kratzer": ["kratzer"]}),
        _pick("pr_holz", "Ersatzstäbe", [
            ("betrieb", "Besorgt der Betrieb"), ("vorhanden", "Sind vorhanden")], "betrieb",
            drops={"vorhanden": ["holz"]}, ignored_if={"pr_art": ["lose", "kratzer"]}),
        _yes("pr_nass", "Der Boden war nass", note_if={"True": "parkett_nass"}),
    ],
    operations=[
        Op("tauschen", "Stäbe ausbauen, neu einkleben, anschleifen und versiegeln", "Stk",
           (1.8, 3.2), material_per_unit=(6, 14), debris_kg_per_unit=(1, 3),
           note_keys=["parkett_farbton"]),
        Op("holz", "Ersatzstäbe im passenden Holz", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(10, 30)),
        Op("lose", "Lose Stäbe aufnehmen, reinigen und neu verkleben", "Stk", (1.6, 2.8),
           material_per_unit=(5, 12)),
        Op("kratzer", "Kratzer und Dellen mit Hartwachs füllen", "Stk", (0.4, 0.8),
           material_per_unit=(4, 10)),
    ],
)

# One test with its report: 90-180 EUR net in Vienna. fixbuddy.at (12.2026):
# no proven Austrian average; many floor layers measure before their own job.
BELEGREIFE = _job(
    "boden", "belegreife", "Restfeuchte im Estrich messen (CM-Messung)", "Stk",
    setup_hours=(0.5, 0.9), at=(90, 180), messy=False,
    sources=[_sky("en/screed-laying-vienna/", "CM-Messung der Restfeuchte mit Protokoll "
                  "90–180 €", "Stk")],
    note_keys=["belegreife_grenzwert", "belegreife_messstelle"],
    guided_form=[
        _menge("cm_stellen", "Anzahl der Messstellen", "Stk", 1),
        _pick("cm_estrich", "Estrichart", [
            ("zement", "Zementestrich"), ("caf", "Calciumsulfatestrich (Fließestrich)"),
            ("unbekannt", "Unbekannt")], "zement", affects="note",
            note_if={"caf": "belegreife_caf"}),
        _yes("cm_fbh", "Mit Fußbodenheizung", note_if={"True": "belegreife_fbh"}),
    ],
    operations=[
        Op("messen", "Probe entnehmen, CM-Messung, Loch schließen", "Stk", (0.8, 1.3),
           material_per_unit=(5, 10)),
        Op("protokoll", "Messprotokoll schreiben", "psch", (0.3, 0.5), qty_from="once"),
    ],
)

# 45-120 EUR per door net (skylinebau), 30-80 (aroundhome). The edge line has
# no page.
TUEREN = _job(
    "boden", "tueren_kuerzen", "Türblätter kürzen", "Stk", setup_hours=(0.4, 0.7),
    typical_size=(1, 5), at=(45, 120), de=(25.21, 80), messy=False, confidence="medium",
    sources=[_sky("en/floor-renovation-vienna/", "Türen kürzen 45–120 €/Stk", "Stk"),
             _s("https://www.aroundhome.de/bodenverlegung/laminat-verlegen-kosten/",
                "Tür kürzen ca. 30–80 € pro Tür", "Stk", "2026-12-04", "unknown", "DE")],
    note_keys=["tueren_brandschutz"],
    guided_form=[
        _menge("tk_anzahl", "Anzahl der Türblätter", "Stk", 3),
        _pick("tk_tuer", "Türblatt", [
            ("leicht", "Normale Zimmertür"), ("massiv", "Vollholz oder schwere Tür")], "leicht",
            uplift={"massiv": (0.20, 0.40)}, uplift_ops={"massiv": ["kuerzen"]}),
        _yes("tk_kante", "Schnittkante grundieren und lackieren", "kante"),
    ],
    operations=[
        Op("kuerzen", "Türblatt aushängen, kürzen und einhängen", "Stk", (0.60, 1.10)),
        Op("kante", "Schnittkante grundieren und lackieren", "Stk", (0.20, 0.35),
           material_per_unit=(2, 5)),
    ],
)

# Laying: AT 22-45 net (skylinebau), DE 15-35 (aroundhome) and 10-20 (clean-
# invoice). Glue 3-5, two coats of PU lacquer 5-10 EUR/m² (clean-invoice). The
# cork: 20-55 (aroundhome), 25-50 click and 30-60 glued (clean-invoice).
KORK = _job(
    "boden", "kork", "Korkboden verlegen", "m2", setup_hours=(0.8, 1.5),
    typical_size=(15, 45), at=(22, 45), de=(8.4, 35), messy=False, confidence="medium",
    hours_factor={"DE": 0.80},
    sources=[_sky("en/floor-renovation-vienna/", "Kork: Material 35–90, Verlegung 22–45 €/m²"),
             _s(_AH_BODEN, "Kork verlegen ca. 15–35 €/m², Material 20–55 €/m²", "m²",
                "2026-09-29", "unknown", "DE"),
             _ci("lexikon/korkboden", "Kork-Klickboden 25–50, Korkparkett verklebt 30–60 €/m²; "
                 "Verlegung 10–20, Kleber 3–5, Versiegelung (2 Schichten) 5–10 €/m²")],
    note_keys=["raumklima", "untergrund_eben"],
    guided_form=[
        _menge("ko_flaeche", "Bodenfläche", "m2", 30),
        _pick("ko_art", "Ausführung", [
            ("klick", "Kork-Klickboden, schwimmend"),
            ("geklebt", "Korkparkett, vollflächig verklebt")], "klick",
            uplift={"geklebt": (0.20, 0.40)}, uplift_ops={"geklebt": ["verlegen"]},
            adds={"geklebt": ["kleber", "versiegeln"]},
            material_uplift={"geklebt": _tier_uplift((30, 60), (25, 50))},
            material_uplift_ops={"geklebt": ["belag"]}),
        _yes("ko_fbh", "Fußbodenheizung vorhanden", note_if={"True": "kork_fbh"}),
        _yes("ko_leisten", "Sockelleisten montieren", "leisten"),
        replace(Q_BELAG_BAUSEITS_PRICED),
    ],
    operations=[
        Op("verlegen", "Kork zuschneiden und verlegen", "m2", (0.34, 0.54)),
        Op("kleber", "Korkkleber", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(3, 5), waste_factor=0.05),
        Op("versiegeln", "Korkboden zweimal versiegeln", "m2", (0.07, 0.12),
           material_per_unit=(3, 5), waste_factor=0.05),
        replace(_leisten(), optional=True),
        belag_op("Kork liefern", (25, 50)),
    ],
)

# meister-job, all net: resin and stones 25-45 indoors and 45-60 outdoors,
# primer 5, work 40-120 EUR/m²; its example is 130 EUR/m² plus 150 for the
# journey. The range is the sum of those positions. Steps: clean-invoice gives
# 70-110 EUR/m² for a staircase; per step this is an estimate.
STEINTEPPICH = _job(
    "boden", "steinteppich", "Steinteppich verlegen (mit Material)", "m2",
    setup_hours=(1.5, 2.5), typical_size=(10, 40), de=(70, 170),
    sources=[_mj("was-kosten-steinteppich-verlegen", "Material innen 25–45, außen 45–60, "
                 "Grundierung 5, Arbeit 40–120 €/m²; gesamt ab 100; Beispiel 20 m²: 2.750 € "
                 "inkl. 150 € Anfahrt (netto)", vat="net"),
             _ci("wissen/allgemein/treppenhaus-renovieren-kosten",
                 "Steinteppich auf Stufen 70–110 €/m² inkl. Verlegung", as_of="2026-03")],
    note_keys=["steinteppich_trocknung", "steinteppich_untergrund"],
    guided_form=[
        _menge("st_flaeche", "Fläche", "m2", 25),
        _pick("st_ort", "Wo?", [("innen", "Innen"), ("aussen", "Balkon oder Terrasse")], "innen",
              material_uplift={"aussen": (0.29, 0.71)},
              material_uplift_ops={"aussen": ["steinteppich"]},
              note_if={"aussen": "steinteppich_aussen"}),
        _pick("st_untergrund", "Untergrund", [
            ("estrich", "Estrich oder Beton"), ("fliesen", "Alte Fliesen")], "estrich",
            adds={"fliesen": ["fliesen_anschleifen"]}),
        _yes("st_poren", "Poren verschließen (leichter zu reinigen)", "poren"),
        _num("st_profile", "Abschlussprofile", "lfm", 0),
        _num("st_stufen", "Zusätzlich Treppenstufen", "Stk", 0),
    ],
    operations=[
        Op("fliesen_anschleifen", "Alte Fliesen anschleifen, Fugen füllen", "m2", (0.12, 0.22),
           material_per_unit=(2, 4)),
        Op("grundierung", "Grundierung auftragen", "m2", (0.05, 0.08),
           material_per_unit=(4, 6)),
        Op("steinteppich", "Kies mit Harz mischen, auftragen und glätten", "m2", (1.10, 1.80),
           material_per_unit=(25, 45), waste_factor=0.05),
        Op("poren", "Porenverschluss auftragen", "m2", (0.08, 0.15), material_per_unit=(8, 15)),
        Op("profil", "Abschlussprofil setzen", "lfm", (0.10, 0.20),
           material_per_unit=(6, 14), waste_factor=0.08, qty_from="st_profile"),
        Op("stufe", "Stufe mit Steinteppich belegen", "Stk", (0.90, 1.40),
           material_per_unit=(14, 26), qty_from="st_stufen"),
    ],
)

# 50-100 EUR a step, work only, gross; the page's example takes 70.
TREPPE_TEPPICH = _job(
    "boden", "treppe_teppich", "Treppe mit Teppich belegen", "Stufe", setup_hours=(0.8, 1.4),
    typical_size=(10, 18), de=(42.02, 84.03), messy=False,
    sources=[_dus("bodenleger-meerbusch", "Teppich auf der Treppe 50–100 € Arbeit je Stufe ohne "
                  "Material (inkl. MwSt.); alten Teppich entfernen 4–10 €/m²", "Stufe"),
             _s(_AH_BODEN, "Teppichboden Material ca. 8–60 €/m²", "m²", "2026-09-29", "unknown",
                "DE")],
    note_keys=["treppe_aufmass"],
    guided_form=[
        _menge("tt_stufen", "Anzahl Stufen", "Stufe", 14),
        # As on boden.treppe_renovieren.
        _pick("tt_form", "Treppenform", [("gerade", "Gerade"), ("gewendelt", "Gewendelt")],
              "gerade", uplift={"gewendelt": (0.20, 0.40)},
              uplift_ops={"gewendelt": ["belegen"]}),
        _yes("tt_alt", "Alten Teppich entfernen", "alt"),
        _yes("tt_winkel", "Stufenwinkel an den Kanten", "winkel"),
        replace(Q_BELAG_BAUSEITS_PRICED),
    ],
    operations=[
        Op("alt", "Alten Teppich und Kleberreste von der Stufe entfernen", "Stufe", (0.15, 0.30),
           debris_kg_per_unit=(1, 2.5), debris_type="sperrmuell"),
        Op("belegen", "Teppich zuschneiden, um die Stufe führen und verkleben", "Stufe",
           (0.85, 1.35), material_per_unit=(2, 4)),
        Op("winkel", "Stufenwinkel montieren", "Stufe", (0.08, 0.15), material_per_unit=(4, 10)),
        # About half a square metre per step at 8-60 EUR/m².
        Op("belag", "Teppich für die Stufen liefern", "Stufe", (0.0, 0.0), kind="material",
           material_per_unit=(4, 30), waste_factor=0.15),
    ],
)


def _regie(trade, label, pfx, de, sources):
    """As the Bau audit's Regie jobs: an hour ordered is an hour billed."""
    return _job(
        trade, "regie", label, "h", setup_hours=(0.3, 0.6), typical_size=(2, 8), de=de,
        confidence="medium", messy=False, sources=sources, note_keys=["regie_abrechnung"],
        guided_form=[
            _menge(pfx + "_stunden", "Geschätzte Arbeitszeit", "h", 5),
            _pick(pfx + "_personen", "Wer arbeitet?", [
                ("einer", "Ein Facharbeiter"), ("mit_helfer", "Facharbeiter mit Helfer")],
                "einer", adds={"mit_helfer": ["helfer"]}),
            _pick(pfx + "_material", "Material", [
                ("betrieb", "Bringt der Betrieb mit, nach Verbrauch"),
                ("kunde", "Stellt der Auftraggeber")], "betrieb", affects="note",
                note_if={"betrieb": "regie_material_bau", "kunde": "material_beigestellt_bau"}),
        ],
        operations=[Op("arbeit", "Facharbeiter, Arbeitszeit", "h", (1.0, 1.0)),
                    Op("helfer", "Helfer, Arbeitszeit", "h", (0.83, 0.83))])


FL_REGIE = _regie("fliesen", "Fliesenarbeiten nach Stunden (Regie)", "fr", (40, 85), [
    _ci("fliesenleger/kosten-und-kalkulation-fliesenleger", "Stundensatz 45–70 € netto", "h",
        vat="net"),
    _s("https://trustlocal.de/kosten/fliesenleger-kosten/", "Geselle 40–50, Meister 50–70 €/h",
       "h", "2026-12", "unknown", "DE"),
    _mj("was-kosten-fliesen-reparieren", "Fliesenleger 55–85 €/h netto", "h", "net")])
BO_REGIE = _regie("boden", "Bodenlegerarbeiten nach Stunden (Regie)", "bo", (40, 80), [
    _ci("bodenleger/kosten-und-kalkulation-bodenleger", "Stundensatz 40–60 € netto", "h",
        vat="net"),
    _s("https://trustlocal.de/kosten/bodenleger-kosten/", "Bodenleger 45–80 €/h", "h", "2026-12",
       "unknown", "DE"),
    _s(_AH_BODEN, "Bodenleger 45–65 €/h", "h", "2026-09-29", "unknown", "DE")])


JOBS = [DUSCHE, STEIN_SCHLEIFEN, FL_REGIE,
        TROCKEN, ESTRICH_SANIEREN, PARKETT_REPARIEREN, BELEGREIFE, TUEREN, KORK, STEINTEPPICH,
        TREPPE_TEPPICH, BO_REGIE]

# A line that an answer adds is off until it is asked for.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

# The build-up under a shower and the state of a stone floor are not visible
# on a photograph.
SITE_VISIT = {DUSCHE.key, STEIN_SCHLEIFEN.key}

# (condition, access) per job; none of them had a hidden condition uplift.
AXES = {j.key: ("none", "gebaeude") for j in JOBS}


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_fliesenboden question keys priced by pricing.PRICING: {clash}"


# ══ Words and links of these jobs ═════════════════════════════════════════

NOTES = {
  "dusche_ablauf": {"severity": "high", "de": "Ablauf oder Rinne und die Abflussleitung liefert und setzt der Installateur; sie sind nicht enthalten. Sie müssen vor dem Gefälle fertig sein."},
  "dusche_aufbauhoehe": {"severity": "high", "de": "Für Ablauf, Gefälle und Fliesen wird genug Aufbauhöhe im Boden vorausgesetzt. Ausstemmen oder ein Podest sind nicht enthalten."},
  "stein_probeflaeche": {"severity": "medium", "de": "Wie weit Kratzer, Flecken und matte Stellen verschwinden, zeigt erst eine Probefläche."},
  "estrich_zustand": {"severity": "medium", "de": "Feuchte Stellen und breite Risse im Estrich werden vor der Arbeit geprüft und gesondert angeboten."},
  "parkett_farbton": {"severity": "low", "de": "Neues Holz und neue Oberfläche unterscheiden sich im Farbton vom gealterten Boden. Mit der Zeit gleicht sich das an."},
  "parkett_nass": {"severity": "high", "de": "Vor der Reparatur müssen die Ursache der Nässe behoben und der Boden trocken sein. Trocknung und Messung sind nicht enthalten."},
  "belegreife_grenzwert": {"severity": "medium", "de": "Zementestrich gilt bis 2,0 CM-% als belegreif, mit Fußbodenheizung bis 1,8 CM-%.",
                           "de_country": {"AT": "Die Messwerte werden nach den Grenzwerten der ÖNORM B 5236 beurteilt."}},
  # DIN 18560-1 (baulinks.de, 1.1.2027): 0.5 CM-% with and without heating.
  "belegreife_caf": {"severity": "medium", "de": "Calciumsulfatestrich gilt nach DIN 18560-1 bis 0,5 CM-% als belegreif.",
                     "de_country": {"AT": "Für Calciumsulfatestrich gilt ein eigener Grenzwert, nicht der von Zementestrich."}},
  "belegreife_messstelle": {"severity": "low", "de": "Das Ergebnis gilt für die Messstelle und den Tag der Messung. Ist der Estrich noch zu feucht, wird später neu gemessen."},
  "belegreife_fbh": {"severity": "high", "de": "Gemessen wird nur an gekennzeichneten Messstellen, damit keine Heizleitung getroffen wird. Das Aufheizen muss abgeschlossen sein."},
  "tueren_brandschutz": {"severity": "high", "de": "Brandschutz-, Rauchschutz- und Wohnungseingangstüren werden nicht gekürzt."},
  "kork_fbh": {"severity": "medium", "de": "Auf einer Fußbodenheizung eignet sich nur dünner, verklebter Kork. Die Oberfläche darf höchstens 27 °C warm werden."},
  "steinteppich_trocknung": {"severity": "medium", "de": "Das Harz muss aushärten. Bis dahin darf der Boden nicht betreten oder belastet werden; die Zeiten stehen im Datenblatt des Herstellers."},
  "steinteppich_untergrund": {"severity": "medium", "de": "Der Untergrund muss trocken, tragfähig und frei von Rissen sein."},
  "steinteppich_aussen": {"severity": "high", "de": "Auf Balkon und Terrasse müssen Abdichtung und Gefälle vorhanden sein; sie sind nicht enthalten."},
}


def claims(claim, n) -> dict:
    """`note_claims.NOTE_CLAIMS` for the notes above."""
    return {
        "dusche_ablauf": claim(forbids=r"Ablauf liefern|Rinne liefern|Abflussleitung"),
        "dusche_aufbauhoehe": claim(forbids=r"[Aa]usstemmen|Podest"),
        "stein_probeflaeche": n("what the result depends on"),
        "estrich_zustand": n("damp and wide cracks are looked at first"),
        "parkett_farbton": n("how the repair looks"),
        "parkett_nass": claim(forbids=r"[Tt]rocknung|Messung"),
        "belegreife_grenzwert": n("the limit the result is read against"),
        "belegreife_caf": n("the limit the result is read against"),
        "belegreife_messstelle": n("what the result stands for"),
        "belegreife_fbh": n("where the sample may be taken"),
        "tueren_brandschutz": n("doors this job leaves alone"),
        "kork_fbh": n("what suits a heated floor"),
        "steinteppich_trocknung": n("when the floor may be used"),
        "steinteppich_untergrund": n("what must be there"),
        "steinteppich_aussen": claim(forbids=r"[Aa]bdicht|[Gg]efälle"),
    }


BUYER_NOTES = {
    "dusche_ablauf": ("exkl", "Ablauf, Rinne und Abflussrohr macht der Installateur; das ist nicht im Preis."),
    "dusche_aufbauhoehe": ("risiko", "Ist der Boden zu dünn für das Gefälle, kommen Kosten für den Umbau dazu."),
    "parkett_nass": ("vorbereitung", "Bitte zuerst das Leck beheben und den Boden trocknen lassen."),
    "belegreife_fbh": ("vorbereitung", "Bitte nennen Sie uns die Messstellen im Estrich und schließen Sie das Aufheizen vorher ab."),
    "tueren_brandschutz": ("exkl", "Brandschutz- und Wohnungseingangstüren kürzen wir nicht."),
    "steinteppich_aussen": ("exkl", "Abdichtung und Gefälle auf Balkon oder Terrasse sind nicht im Preis."),
    "steinteppich_trocknung": ("vorbereitung", "Der Boden ist danach einige Tage nicht benutzbar."),
}
NOTE_TARGETS = {"steinteppich_aussen": "fliesen.balkon_sanierung",
                "dusche_ablauf": "sanitaer.wanne_zu_dusche"}

# § 35a: the catalogue's default, "handwerker", is right for all of them; the
# measurement is classed as the other inspection jobs are. Nothing to declare.
TAX_35A = {}

CROSS_SELL = {
    "fliesen.dusche_bodengleich": [
        ("fliesen.verlegen_boden", "Den Rest des Badbodens gleich mit fliesen."),
        ("fliesen.silikonfugen", "Alte Silikonfugen im Bad gleich erneuern.")],
    "fliesen.stein_schleifen": [
        ("fliesen.silikonfugen", "Die Randfugen nach dem Schleifen erneuern.")],
    "estrich.trocken": [
        ("boden.tueren_kuerzen", "Der Boden wird höher: Türen gleich kürzen lassen.")],
    "estrich.sanieren": [
        ("boden.ausgleich", "Danach den Boden eben ausgleichen.")],
    "estrich.verlegen": [
        ("boden.belegreife", "Vor dem neuen Belag die Restfeuchte messen lassen.")],
    "boden.parkett_reparieren": [
        ("boden.parkett_schleifen", "Danach den ganzen Raum schleifen, dann fällt die Stelle nicht auf.")],
    "boden.kork": [
        ("boden.tueren_kuerzen", "Der Boden wird höher: Türen gleich kürzen lassen.")],
    "boden.treppe_teppich": [
        ("boden.teppich", "Den Flur im selben Teppich belegen.")],
}


def _o(*keys):
    return [(k, None) for k in keys]


_Q_M2 = "Wie viele Quadratmeter Boden sind es ungefähr?"
_Q_TILES = "Besorgen Sie die Fliesen selbst?"
BUYER_QUESTIONS = {
    "fliesen.dusche_bodengleich": [
        ("du_boden", "Wie groß ist die Dusche (m²)?", None),
        ("du_wand", "Wie viele Quadratmeter Wand sollen gefliest werden?", None),
        ("du_ablauf", "Welcher Ablauf ist geplant?", _o("rinne", "punkt")),
        ("belag_bauseits", _Q_TILES, None)],
    "fliesen.stein_schleifen": [
        ("ss_flaeche", _Q_M2, None),
        ("ss_stein", "Welcher Stein ist es?", _o("marmor", "granit", "terrazzo")),
        ("ss_umfang", "Wie stark ist der Boden beschädigt?",
         [("schliff", "Tiefe Kratzer oder Kanten"), ("micro", "Nur matt und stumpf")])],
    "fliesen.regie": [
        ("fr_stunden", "Wie viele Stunden ungefähr?", None),
        ("fr_material", "Wer besorgt das Material?", _o("betrieb", "kunde"))],
    "estrich.trocken": [
        ("te_flaeche", _Q_M2, None),
        ("te_schuettung", "Wie uneben ist der Boden?",
         [("keine", "Eben"), ("bis3", "Bis 3 cm"), ("bis6", None), ("ueber6", None)]),
        ("te_untergrund", "Liegt darunter Beton oder Holz?", _o("beton", "holz"))],
    "estrich.sanieren": [
        ("ea_flaeche", _Q_M2, None),
        ("ea_oberflaeche", "Was liegt noch auf dem Estrich?", _o("sauber", "kleber", "anstrich")),
        ("ea_risse", "Wie viele Meter Risse sind es?", None)],
    "boden.parkett_reparieren": [
        ("pr_stellen", "Wie viele Stellen sind beschädigt?", None),
        ("pr_art", "Was ist kaputt?",
         [("tauschen", "Flecken, Brandloch oder tiefe Kerben"), ("lose", "Stäbe sind lose"),
          ("kratzer", "Kratzer oder Dellen")]),
        ("pr_nass", "War der Boden nass?", None)],
    "boden.belegreife": [
        ("cm_stellen", "An wie vielen Stellen soll gemessen werden?", None),
        ("cm_fbh", "Gibt es eine Fußbodenheizung?", None)],
    "boden.tueren_kuerzen": [
        ("tk_anzahl", "Wie viele Türen sind es?", None),
        ("tk_tuer", "Was für Türen sind es?", _o("leicht", "massiv"))],
    "boden.kork": [
        ("ko_flaeche", _Q_M2, None),
        ("ko_art", "Klick oder verklebt?", _o("klick", "geklebt")),
        ("belag_bauseits", "Besorgen Sie den Bodenbelag oder die Fliesen selbst?", None)],
    "boden.steinteppich": [
        ("st_flaeche", "Wie viele Quadratmeter sind es ungefähr?", None),
        ("st_ort", "Ist es innen oder außen?", _o("innen", "aussen")),
        ("st_untergrund", "Was liegt jetzt dort?", _o("estrich", "fliesen")),
        ("st_stufen", "Wie viele Stufen sollen dazu?", None)],
    "boden.treppe_teppich": [
        ("tt_stufen", "Wie viele Stufen hat die Treppe?", None),
        ("tt_form", "Ist die Treppe gerade oder gewendelt?", _o("gerade", "gewendelt")),
        ("tt_alt", "Liegt noch alter Teppich darauf?", None)],
    "boden.regie": [
        ("bo_stunden", "Wie viele Stunden ungefähr?", None),
        ("bo_material", "Wer besorgt das Material?", _o("betrieb", "kunde"))],
    # The older jobs of the trade had no lead form.
    "fliesen.entfernen_duennbett": [
        ("qty", "Wie viele Quadratmeter Fliesen sollen weg?", None),
        ("baujahr", "Wann wurde das Haus gebaut?", None),
        ("fbh_rohre", "Gibt es eine Fußbodenheizung?", None)],
    "fliesen.entfernen_dickbett": [
        ("qty", "Wie viele Quadratmeter Fliesen sollen weg?", None),
        ("bett", "Wie sind die Fliesen verlegt?", _o("duennbett", "dickbett", "unbekannt")),
        ("baujahr", "Wann wurde das Haus gebaut?", None)],
    "fliesen.grossformat": [
        ("qty", "Wie viele Quadratmeter sind es ungefähr?", None),
        ("format", "Wie groß sind die Fliesen?", _o("60x120", "100x100", "120x240")),
        ("wand_boden", "Boden oder Wand?", _o("boden", "wand")),
        ("belag_bauseits", _Q_TILES, None)],
    "fliesen.mosaik": [
        ("qty", "Wie viele Quadratmeter sind es ungefähr?", None),
        ("raum", "In welchem Raum?", _o("wohnraum", "kueche", "bad", "aussen")),
        ("belag_bauseits", _Q_TILES, None)],
    "fliesen.treppe": [
        ("stufen", "Wie viele Stufen hat die Treppe?", None),
        ("treppenform", "Welche Form hat die Treppe?", _o("gerade", "viertel", "gewendelt")),
        ("belag_bauseits", _Q_TILES, None)],
    "fliesen.terrasse": [
        ("qty", "Wie groß ist die Terrasse (m²)?", None),
        ("aufbau", "Wie sollen die Platten liegen?", _o("drainmoertel", "stelzlager", "splitt")),
        ("te_abdichtung", "Braucht es eine neue Abdichtung?",
         [("vorhanden", "Nein, vorhanden oder nicht nötig"), ("neu", "Ja")])],
    "fliesen.abdichtung": [
        ("qty", "Wie viele Quadratmeter sollen abgedichtet werden?", None),
        ("beanspruchung", "Was soll abgedichtet werden?", _o("w1", "w2", "w3"))],
    "fliesen.fugen_sanieren": [
        ("qty", "Wie viele Quadratmeter Fliesen sind es?", None),
        ("umfang", "Wie viele Fugen sind kaputt?", _o("teilweise", "komplett")),
        ("fliesenformat", "Wie groß sind die Fliesen?", _o("klein", "mittel", "gross"))],
    "fliesen.einzelne_ersetzen": [
        ("anzahl", "Wie viele Fliesen sind kaputt?", None),
        ("ersatz_vorhanden", "Haben Sie Ersatzfliesen?", None)],
    "fliesen.sockelleisten": [
        ("laenge", "Wie viele Meter Sockel sind es?", None),
        ("belag_bauseits", _Q_TILES, None)],
    "boden.belag_entfernen": [
        ("qty", _Q_M2, None),
        ("belagsart", "Was liegt jetzt am Boden?",
         _o("laminat_klick", "teppich_geklebt", "pvc_geklebt", "parkett_geklebt")),
        ("baujahr", "Wann wurde das Haus gebaut?", None)],
    "boden.ausgleich": [
        ("qty", _Q_M2, None),
        ("hoehe", "Wie viel muss ausgeglichen werden?", _o("bis_5", "bis_15", "ueber_15"))],
    "boden.parkett": [
        ("qty", _Q_M2, None),
        ("parkettart", "Welches Parkett soll es sein?", _o("fertig", "massiv", "dielen")),
        ("verlegeart", "Welches Muster?", _o("gerade", "diagonal", "fischgraet", "muster")),
        ("belag_bauseits", "Besorgen Sie den Bodenbelag oder die Fliesen selbst?", None)],
    "boden.teppich": [
        ("qty", _Q_M2, None),
        ("verlegung", "Lose oder verklebt?", _o("lose", "geklebt")),
        ("belag_bauseits", "Besorgen Sie den Bodenbelag oder die Fliesen selbst?", None)],
}

_FLOOR = "Den Boden, ganzer Raum"
_DETAIL = "Schäden aus der Nähe (Risse, Flecken, abblätternde Farbe)"
_TREPPE = ["Die ganze Treppe von unten", "Eine Stufe aus der Nähe"]
_BAD = "Das ganze Bad, von der Tür aus fotografiert"
PHOTO_REQUESTS = {
    "fliesen.dusche_bodengleich": [_BAD, "Den Boden an der Stelle der Dusche"],
    "fliesen.stein_schleifen": [_FLOOR, "Kratzer und Flecken aus der Nähe"],
    "fliesen.regie": ["Die Stelle, an der gearbeitet wird"],
    "estrich.trocken": [_FLOOR],
    "estrich.sanieren": [_FLOOR, _DETAIL],
    "boden.parkett_reparieren": [_FLOOR, "Jede beschädigte Stelle aus der Nähe"],
    "boden.belegreife": [_FLOOR],
    "boden.tueren_kuerzen": ["Die Tür mit dem Spalt am Boden"],
    "boden.kork": [_FLOOR, "Türschwellen und Übergänge zu anderen Räumen"],
    "boden.steinteppich": ["Die ganze Fläche"],
    "boden.treppe_teppich": _TREPPE,
    "boden.regie": ["Die Stelle, an der gearbeitet wird"],
    "fliesen.entfernen_duennbett": [_BAD, "Eine Fliesenkante aus der Nähe"],
    "fliesen.entfernen_dickbett": [_BAD, "Eine Fliesenkante aus der Nähe"],
    "fliesen.grossformat": ["Die ganze Fläche"],
    "fliesen.mosaik": ["Die ganze Fläche"],
    "fliesen.treppe": _TREPPE,
    "fliesen.terrasse": ["Die ganze Terrasse", "Den Übergang zur Terrassentür"],
    "fliesen.abdichtung": [_BAD],
    "fliesen.fugen_sanieren": ["Die Fugen aus der Nähe", _BAD],
    "fliesen.einzelne_ersetzen": ["Die kaputte Fliese mit den Fliesen daneben"],
    "fliesen.sockelleisten": [_FLOOR, "Eine Ecke am Boden"],
    "boden.belag_entfernen": [_FLOOR],
    "boden.ausgleich": [_FLOOR, "Unebene Stellen aus der Nähe"],
    "boden.parkett": [_FLOOR, "Türschwellen und Übergänge zu anderen Räumen"],
    "boden.teppich": [_FLOOR, "Türschwellen und Übergänge zu anderen Räumen"],
}

ALIASES = {
    "fliesen.dusche_bodengleich": {
        "both": ["bodengleiche Dusche", "ebenerdige Dusche", "Dusche fliesen", "Walk-in-Dusche",
                 "begehbare Dusche"],
        "AT": ["bodenebene Dusche"], "DE": ["barrierefreie Dusche fliesen"]},
    "fliesen.stein_schleifen": {
        "both": ["Marmor schleifen", "Steinboden polieren", "Terrazzo schleifen",
                 "Granitboden schleifen", "Naturstein polieren"],
        "AT": ["Steinboden abschleifen"], "DE": ["Natursteinsanierung"]},
    "fliesen.regie": {"both": ["Fliesenleger nach Stunden", "Fliesenleger Stundensatz"],
                      "AT": ["Fliesenleger Regiestunden"], "DE": ["Fliesenleger Stundenlohn"]},
    "estrich.trocken": {"both": ["Trockenestrich", "Estrichplatten verlegen", "Fertigteilestrich"],
                        "AT": ["Trockenestrich Holzdecke"], "DE": ["Trockenunterboden"]},
    "estrich.sanieren": {"both": ["Estrich schleifen", "Riss im Estrich", "Estrich ausbessern",
                                  "Kleberreste abschleifen"],
                         "AT": ["Estrich reparieren"], "DE": ["Estrichrisse verharzen"]},
    "boden.parkett_reparieren": {
        "both": ["Parkett reparieren", "Parkett Wasserschaden", "Kratzer im Parkett",
                 "lose Parkettstäbe"],
        "AT": ["Parkett ausbessern"], "DE": ["Parkettreparatur"]},
    "boden.belegreife": {"both": ["CM-Messung", "Restfeuchte messen", "Belegreife prüfen",
                                  "Estrich Feuchte messen"],
                         "AT": ["Estrich Restfeuchte"], "DE": ["Estrichfeuchtemessung"]},
    "boden.tueren_kuerzen": {"both": ["Tür kürzen", "Türen kürzen", "Türblatt kürzen"],
                             "AT": ["Tür abschneiden"], "DE": ["Zimmertür kürzen"]},
    "boden.kork": {"both": ["Korkboden", "Kork verlegen", "Korkparkett"],
                   "AT": ["Korkfußboden"], "DE": ["Klickkork"]},
    "boden.steinteppich": {"both": ["Steinteppich", "Kieselboden", "Natursteinteppich"],
                           "AT": ["Steinteppich Stiege"], "DE": ["Steinteppich Treppe"]},
    "boden.treppe_teppich": {"both": ["Teppich auf Treppe", "Treppe Teppich verlegen",
                                      "Treppenteppich"],
                             "AT": ["Stiege mit Teppich", "Stiegenteppich"],
                             "DE": ["Stufen mit Teppich belegen"]},
    "boden.regie": {"both": ["Bodenleger nach Stunden", "Bodenleger Stundensatz"],
                    "AT": ["Bodenleger Regiestunden"], "DE": ["Bodenleger Stundenlohn"]},
}
LABELS = {
    ("boden.kork", "op:leisten"): {"AT": "Sesselleisten montieren"},
}
