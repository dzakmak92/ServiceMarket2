"""Dach, Gerüst and Metallbau audit (1 January 2027): jobs the three trades
were missing.

**Pages.** The German pages were opened on 1 January 2027. daibau.at
refuses automatic readers, so its figures were not checked here: they come from
the market study handed to this audit, are marked as such in the source text,
and no band rests on them. Where such a figure is the only one, it only guided
the estimate. A page that does not state its VAT gives the lower end divided
by 1.19 and the upper end as it stands.

**No band.** Where no page prices the job in a country the band is None and
the country is in `offer_without_band`: the card shows no market range.

**Hours.** No page states a working time except bauprofessor.de (named at the
line). Every other hour range is an estimate of this audit, fitted to the band
where there is one, and so is material without a page. The jobs are "low" for
that reason. A business corrects them through its own accepted quotes.

**Rates.** DE mid rates: Dach 60, Metallbau 70, Gerüst 49 EUR/h.

**Keys.** Question keys are prefixed per job and priced inline.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op
from sanitaer_gold_b import S as _s
from audit_sanitaer import _mat, _menge, _num, _pick, _yes, _zeit
from dach_gold import ASBEST_OPS, VORDACH, _schneefang_op

TRADES = {"metallbau": ("Bauen & Renovieren", "Metallbau"),
          "geruest": ("Bauen & Renovieren", "Gerüstbau"),
          "dach": ("Dacharbeiten", "Dachdecker")}
SPENGLER = "Spengler / Klempner"
BOTH = ("AT", "DE")


def _job(trade, key, label, unit, **kw):
    kw.setdefault("messy", False)
    kw.setdefault("setup_hours", (0.0, 0.0))
    kw.setdefault("confidence", "low")
    kw.setdefault("typical_size", (1, 1))
    if unit in ("Stk", "psch"):
        kw.setdefault("band_basis", "total")
    at, de = kw.pop("at", None), kw.pop("de", None)
    offer = kw.pop("offer", BOTH)
    group, seg = TRADES[trade]
    return J(key=f"{trade}.{key}", trade=trade, group=group, segment=kw.pop("segment", seg),
             label_de=label, unit=unit, market_band_at=at, market_band_de=de,
             offer_without_band=[c for c, b in (("AT", at), ("DE", de))
                                 if b is None and c in offer], **kw)


# ── Pages ────────────────────────────────────────────────────────────────
_CI_M = "https://www.clean-invoice.com/metallbau/kosten-und-kalkulation-metallbau"
_CI_K = "https://www.clean-invoice.com/klempner-spengler/kosten-und-kalkulation-klempner-spengler"
_TL = "https://trustlocal.de/kosten/metallbauer-kosten/"
_MJ_G = "https://meister-job.de/was-kosten-baugeruest-mieten/"
_MJ_D = "https://meister-job.de/was-kosten-dachschaden-reparieren/"
_DB = "https://www.daibau.at/baukostenrechner/"
_BP = "https://www.bauprofessor.de/"


def _ci(fig, unit="Stk"):
    return _s(_CI_M, fig, unit, "2026-02-11", "unknown", "DE")


def _sp(fig, unit):
    return _s(_CI_K, fig, unit, "2026-02-11", "unknown", "DE")


def _tl(fig, unit="Stk"):
    return _s(_TL, fig, unit, "2026-12-31", "unknown", "DE")


def _db(page, fig, unit="Stk"):
    return _s(_DB + page, fig, unit, "2027-01", "unknown", "AT")


def _bp(page, fig, unit):
    return _s(_BP + page, fig, unit, "2027-01", "net", "DE")


# ── Shared questions ─────────────────────────────────────────────────────
def _metall(key, ops, **labour):
    """Steel, aluminium +30 % (clean-invoice), stainless (estimate)."""
    return _pick(key, "Material", [("stahl", "Stahl, feuerverzinkt"),
                                   ("alu", "Aluminium, beschichtet"),
                                   ("edelstahl", "Edelstahl")], "stahl",
                 material_uplift={"alu": (0.25, 0.35), "edelstahl": (0.80, 1.20)},
                 material_uplift_ops={k: list(ops) for k in ("alu", "edelstahl")}, **labour)


def _blech(key, ops):
    """clean-invoice against zinc: Kupfer +100-150 %, Edelstahl +60 %, Alu +20 %."""
    return _pick(key, "Material", [("zink", "Titanzink"), ("alu", "Aluminium, farbbeschichtet"),
                                   ("kupfer", "Kupfer"), ("edelstahl", "Edelstahl")], "zink",
                 material_uplift={"alu": (0.10, 0.30), "kupfer": (1.00, 1.50),
                                  "edelstahl": (0.50, 0.70)},
                 material_uplift_ops={k: list(ops) for k in ("alu", "kupfer", "edelstahl")})


def _wand(key, ops):
    """Fixing: through an insulated façade it takes longer anchors (est.)."""
    return _pick(key, "Wand", [("massiv", "Beton oder Ziegel"),
                               ("wdvs", "Gedämmte Fassade (Vollwärmeschutz)")], "massiv",
                 uplift={"wdvs": (0.30, 0.50)}, uplift_ops={"wdvs": list(ops)},
                 material_uplift={"wdvs": (0.10, 0.20)},
                 material_uplift_ops={"wdvs": list(ops)})


def _lift_op():
    # meister-job.de Dachrinnenreinigung: about 250 EUR, as on rinne_reinigen.
    return Op("hubsteiger", "Hubsteiger mit Bedienung", "psch", (0.0, 0.0), kind="other",
              fee_net={"AT": [250, 250], "DE": [250, 250]}, optional=True, qty_from="once")


def _zugang(key):
    return _pick(key, "Wie ist die Stelle erreichbar?",
                 [("leiter", "Vom Boden oder von der Leiter"),
                  ("hubsteiger", "Nur mit Hubsteiger"), ("geruest", "Nur über ein Gerüst")],
                 "leiter", adds={"hubsteiger": ["hubsteiger"]},
                 note_if={"geruest": "geruest_erforderlich"})


def _statik_op():
    # trustlocal.de: Statiker 500-1,500 EUR.
    return Op("statik", "Statische Berechnung", "psch", (0.0, 0.0), kind="other",
              fee_net={"AT": [500, 1500], "DE": [500, 1500]}, optional=True, qty_from="once")


def _statik_q(key):
    return _pick(key, "Statik", [("bauseits", "Liegt vor oder kommt vom Kunden"),
                                 ("wir", "Beauftragen wir")], "bauseits",
                 adds={"wir": ["statik"]}, note_if={"bauseits": "statik_pflicht"})


def _antrieb_ops(qty_from=""):
    # aroundhome.de (23.08.2024): drive 500-1,000, installation 200-1,000 EUR.
    return [Op("antrieb", "Torantrieb liefern und montieren", "Stk", (3.0, 5.0),
               material_per_unit=(500, 1000), qty_from=qty_from),
            Op("einlernen", "Lichtschranke anschließen, einlernen, Schließkräfte messen", "Stk",
               (1.5, 2.5), qty_from=qty_from)]


# ══ Metallbau ═════════════════════════════════════════════════════════════

# Default: a two-wing yard gate. DE clean-invoice 2,500-8,000, AT the study's
# 5 m gate 2,700-4,500. 210 + (19 + 6.5) h x 70 + 1,450 = 3,445 EUR.
TOR = _job(
    "metallbau", "tor", "Gartentor oder Einfahrtstor nach Maß fertigen und montieren", "Stk",
    setup_hours=(2.0, 4.0), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    de=(2101, 8000),
    sources=[_ci("Hoftor oder Einfahrtstor 2.500–8.000 € komplett"),
             _tl("automatisches Einfahrtstor 3.000–8.000 € mit Montage"),
             _db("gartentor_einfahrtstor", "Gartentor je nach Beispiel 1.080–1.800 (120 bis 250 cm breit) "
                 "oder 1.800–3.000 (120 x 100 cm), zweiflügelig 5 m 2.700–4.500, Schiebetor "
                 "ab 2.000 €")],
    note_keys=["aufmass_vor_fertigung"],
    band_by_answer={"to_art": {"gehtuer": {"AT": None, "DE": None},
                               "schiebetor": {"AT": None, "DE": (2101, 8000)}}},
    guided_form=[
        _pick("to_art", "Tor", [("zweifluegelig", "Einfahrtstor, zwei Flügel"),
                                ("einfluegelig", "Einfahrtstor, ein Flügel"),
                                ("schiebetor", "Schiebetor"), ("gehtuer", "Gartentür")],
              "zweifluegelig",
              uplift={"einfluegelig": (-0.30, -0.15), "schiebetor": (0.10, 0.20),
                      "gehtuer": (-0.60, -0.45)},
              uplift_ops={k: ["fertigung", "montage"]
                          for k in ("einfluegelig", "schiebetor", "gehtuer")},
              material_uplift={"einfluegelig": (-0.35, -0.20), "schiebetor": (0.30, 0.60),
                               "gehtuer": (-0.75, -0.60)},
              material_uplift_ops={k: ["fertigung"]
                                   for k in ("einfluegelig", "schiebetor", "gehtuer")}),
        _pick("to_breite", "Breite der Einfahrt",
              [("bis3", "Bis 3 m"), ("bis4", "3 bis 4 m"), ("ueber4", "Über 4 m")], "bis4",
              ignored_if={"to_art": ["gehtuer"]},
              uplift={"bis3": (-0.15, -0.05), "ueber4": (0.10, 0.20)},
              uplift_ops={k: ["fertigung"] for k in ("bis3", "ueber4")},
              material_uplift={"bis3": (-0.20, -0.10), "ueber4": (0.20, 0.35)},
              material_uplift_ops={k: ["fertigung"] for k in ("bis3", "ueber4")}),
        _metall("to_material", ["fertigung"]),
        _pick("to_fuellung", "Füllung", [("staebe", "Stäbe oder Gitter"),
                                         ("blech", "Blickdicht mit Blech")], "staebe",
              uplift={"blech": (0.05, 0.15)}, uplift_ops={"blech": ["fertigung"]},
              material_uplift={"blech": (0.15, 0.30)},
              material_uplift_ops={"blech": ["fertigung"]}),
        _pick("to_fundament", "Pfosten und Fundament",
              [("vorhanden", "Vorhanden oder bauseits"), ("pfosten", "Neue Pfostenfundamente"),
               ("schiene", "Neu, mit Laufschiene für ein Schiebetor")], "vorhanden",
              note_if={"vorhanden": "fundament_bauseits", "pfosten": "leitungen_erdreich",
                       "schiene": "leitungen_erdreich"},
              adds={"pfosten": ["fund_pfosten"], "schiene": ["fund_schiene"]}),
        _yes("to_antrieb", "Torantrieb gleich mit einbauen", "antrieb", "einlernen",
             note_if={"True": "stromanschluss_bauseits"}),
        _yes("to_altes", "Altes Tor abbauen und entsorgen", "altes_tor")],
    operations=[
        Op("altes_tor", "Altes Tor abbauen und entsorgen", "Stk", (1.0, 2.0),
           debris_kg_per_unit=(40, 150), debris_type="metall"),
        Op("fund_pfosten", "Pfostenfundamente herstellen", "Stk", (4.0, 6.0),
           material_per_unit=(80, 200)),
        Op("fund_schiene", "Fundament mit Laufschiene herstellen", "Stk", (6.0, 10.0),
           material_per_unit=(150, 350)),
        Op("fertigung", "Tor in der Werkstatt fertigen", "Stk", (14.0, 24.0),
           material_per_unit=(900, 2000), uplift_exempt=True, offsite=True, answers_apply=True),
        Op("montage", "Tor montieren und einstellen", "Stk", (5.0, 8.0)),
        *_antrieb_ops()])

# DE: drive 500-1,000 + installation 200-1,000 = 700-2,000 (page of 2024).
TORANTRIEB = _job(
    "metallbau", "torantrieb", "Torantrieb nachrüsten", "Stk",
    setup_hours=(0.7, 1.2), setup_label_de="Anfahrt und Prüfung des Tors", de=(588, 2000),
    sources=[_s("https://www.aroundhome.de/garage/garagentore/toroeffner-torantriebe/",
                "Antrieb 500–1.000 €, Einbau 200–1.000 €, mit Kabel bis ca. 2.500 €", "Stk",
                "2024-08-23", "unknown", "DE")],
    guided_form=[
        _pick("ta_tor", "Tor", [("ein", "Drehtor, ein Flügel"), ("zwei", "Drehtor, zwei Flügel"),
                                ("schiebe", "Schiebetor")], "ein",
              uplift={"zwei": (0.30, 0.45)}, uplift_ops={"zwei": ["antrieb"]},
              material_uplift={"zwei": (0.50, 0.80), "schiebe": (0.05, 0.20)},
              material_uplift_ops={k: ["antrieb"] for k in ("zwei", "schiebe")}),
        _pick("ta_strom", "Strom am Tor", [("vorhanden", "Vorhanden"),
                                          ("neu", "Zuleitung muss verlegt werden")], "vorhanden",
              note_if={"vorhanden": "stromanschluss_bauseits", "neu": "zuleitung_elektriker"},
              adds={"neu": ["zuleitung"]}),
        _num("ta_sender", "Weitere Handsender", "Stk", 0),
        _yes("ta_taster", "Codetaster oder Schlüsselschalter", "taster"),
        _yes("ta_altes", "Alten Antrieb ausbauen und entsorgen", "alter_antrieb")],
    operations=[
        Op("alter_antrieb", "Alten Antrieb ausbauen und entsorgen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(8, 20), debris_type="metall"),
        *_antrieb_ops(),
        # aroundhome names about 1,000 EUR with chasing; electrician's rate.
        Op("zuleitung", "Stromzuleitung zum Tor verlegen", "psch", (7.0, 11.0),
           material_per_unit=(100, 200), rate_trade="elektrik", qty_from="once"),
        _mat("sender", "Handsender", "Stk", (25, 50), qty_from="ta_sender"),
        Op("taster", "Codetaster oder Schlüsselschalter montieren", "Stk", (0.7, 1.2),
           material_per_unit=(50, 140))])

# DE trustlocal: repairing a railing 100-300. AT: a gate that does not close
# 90-150, a yard gate 180-300 (daibau).
REPARATUR = _job(
    "metallbau", "reparatur", "Tor, Tür oder Geländer reparieren, Schweißen vor Ort", "Stk",
    setup_hours=(0.5, 1.0), setup_label_de="Anfahrt und Befund", emergency_capable=True,
    de=(84, 300), sources=[
        _tl("Geländer reparieren 100–300 € mit Material; Anfahrt 30–60; Notdienst +50–75 %"),
        _db("gartentor_einfahrtstor", "Gartentor schließt nicht 90–150, Einfahrtstor 180–300, "
            "Torantrieb reparieren 225–375 €")],
    band_by_answer={"rp_art": {"tor": {"AT": None, "DE": None},
                               "schweissen": {"AT": None, "DE": None},
                               "antrieb": {"AT": None, "DE": None}}},
    guided_form=[
        _pick("rp_art", "Was ist kaputt?",
              [("gelaender", "Geländer oder Gitter locker"),
               ("tor", "Tor oder Tür schließt nicht (Band, Schloss)"),
               ("schweissen", "Riss oder Bruch, muss geschweißt werden"),
               ("antrieb", "Torantrieb gestört")], "gelaender",
              adds={"tor": ["einstellen"], "schweissen": ["schweissen"], "antrieb": ["fehler"]},
              drops={k: ["befestigen"] for k in ("tor", "schweissen", "antrieb")},
              note_if={"antrieb": "ersatzteile_extra", "schweissen": "schweissen_brandschutz"}),
        _pick("rp_flaeche", "Oberfläche danach", [("keine", "Nicht nötig"),
                                                 ("zink", "Zinkspray"), ("lack", "Lackieren")],
              "keine", adds={"zink": ["zinkspray"], "lack": ["lackieren"]}),
        _yes("rp_werkstatt", "Teil in die Werkstatt mitnehmen und zurückbringen", "werkstatt"),
        _zeit()],
    operations=[
        Op("befestigen", "Geländer oder Gitter neu befestigen", "Stk", (0.7, 1.5),
           material_per_unit=(15, 50)),
        Op("einstellen", "Tor einstellen, Band oder Schloss tauschen", "Stk", (0.7, 1.5),
           material_per_unit=(15, 80)),
        Op("schweissen", "Schweißen vor Ort mit Brandwache", "Stk", (1.5, 3.0),
           material_per_unit=(15, 50)),
        Op("fehler", "Fehler am Torantrieb suchen und beheben", "Stk", (1.5, 3.0),
           material_per_unit=(5, 20)),
        Op("zinkspray", "Schadstelle mit Zinkspray schützen", "Stk", (0.2, 0.4),
           material_per_unit=(8, 15)),
        Op("lackieren", "Schadstelle schleifen und lackieren", "Stk", (0.5, 1.0),
           material_per_unit=(10, 25)),
        Op("werkstatt", "Ausbau, Transport und Wiedereinbau", "Stk", (1.5, 2.5))])

# AT study: 1.5 m² 180-300, 95 x 80 cm 486-810 EUR for one grille. DE: the
# page prices the grille, not the fitting.
FENSTERGITTER = _job(
    "metallbau", "fenstergitter", "Fenstergitter fertigen und montieren", "Stk",
    setup_hours=(1.5, 2.5), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    typical_size=(1, 3), band_basis="per_unit", 
    sources=[_db("fenstergitter_schmiedeeisen_zaun", "Gitter 1,5 m² 180–300, 95 x 80 cm 486–810, "
                 "6 Kellerfenster 720–1.200 €"),
             _s("https://www.aroundhome.de/fenster/zubehoer/fenstergitter/", "Gitter ohne "
                "Montage: Standard ab 100, verzinkt ca. 230, geschmiedet ca. 260, Edelstahl "
                "ca. 280 €", "Stk", "2025-08-14", "unknown", "DE")],
    band_by_answer={"fg_art": {"fertig": {"AT": None, "DE": None},
                               "edelstahl": {"AT": None, "DE": None},
                               "schmiede": {"AT": None, "DE": None}}},
    note_keys=["fenstergitter_fluchtweg"],
    guided_form=[
        _menge("fg_anzahl", "Anzahl der Gitter", "Stk", 2),
        _pick("fg_art", "Ausführung", [("stahl", "Stahl, feuerverzinkt, nach Maß"),
                                       ("schmiede", "Geschmiedet"), ("edelstahl", "Edelstahl"),
                                       ("fertig", "Fertiggitter aus dem Handel")], "stahl",
              uplift={"schmiede": (0.40, 0.70), "edelstahl": (0.20, 0.40)},
              uplift_ops={k: ["fertigung"] for k in ("schmiede", "edelstahl")},
              material_uplift={"schmiede": (0.20, 0.40), "edelstahl": (0.80, 1.20)},
              material_uplift_ops={k: ["fertigung"] for k in ("schmiede", "edelstahl")},
              drops={"fertig": ["fertigung"]}, adds={"fertig": ["fertiggitter"]}),
        _pick("fg_groesse", "Größe", [("klein", "Kellerfenster"), ("normal", "Etwa 1 m²"),
                                      ("gross", "Größer als 1,5 m²")], "normal",
              ignored_if={"fg_art": ["fertig"]},
              uplift={"klein": (-0.35, -0.20), "gross": (0.20, 0.40)},
              uplift_ops={k: ["fertigung"] for k in ("klein", "gross")},
              material_uplift={"klein": (-0.45, -0.30), "gross": (0.40, 0.70)},
              material_uplift_ops={k: ["fertigung"] for k in ("klein", "gross")}),
        _wand("fg_wand", ["montage"]),
        _yes("fg_oeffnen", "Gitter soll sich öffnen lassen", "oeffenbar"),
        _zugang("fg_zugang")],
    operations=[
        Op("fertigung", "Gitter nach Maß fertigen", "Stk", (1.5, 3.0),
           material_per_unit=(60, 130), uplift_exempt=True, offsite=True, answers_apply=True),
        _mat("fertiggitter", "Fertiggitter", "Stk", (100, 230)),
        Op("montage", "Bohren, verankern und gegen Abschrauben sichern", "Stk", (0.7, 1.3),
           material_per_unit=(8, 20)),
        Op("oeffenbar", "Bänder und Schloss einbauen", "Stk", (1.5, 2.5),
           material_per_unit=(40, 90)),
        _lift_op()])

# bauprofessor.de (net): fitting a wooden handrail 0.24-0.25 h/m; the metal
# one is taken as the same work. Tube 62-68 EUR/m fitted (daibau).
HANDLAUF = _job(
    "metallbau", "handlauf", "Handlauf fertigen und montieren", "lfm",
    setup_hours=(1.5, 2.5), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    typical_size=(2, 6),
    sources=[_bp("handlauf/", "Handlauf Holz 84,45–93,99 €/m; 0,24 h/m", "lfm"),
             _db("edelstahlzaeune", "Edelstahlrohr 42 mm mit Montage 62–68 €/m", "lfm")],
    guided_form=[
        _menge("ha_laenge", "Länge", "lfm", 4),
        _pick("ha_material", "Material", [("edelstahl", "Edelstahl"),
                                          ("stahl", "Stahl, feuerverzinkt"),
                                          ("holz", "Holz auf Edelstahlhaltern")], "edelstahl",
              material_uplift={"stahl": (-0.30, -0.15), "holz": (-0.10, 0.10)},
              material_uplift_ops={k: ["zuschnitt"] for k in ("stahl", "holz")}),
        _num("ha_boegen", "Knicke oder Bögen", "Stk", 0),
        _wand("ha_wand", ["montage"]),
        _yes("ha_altes", "Alten Handlauf abnehmen und entsorgen", "alter_handlauf")],
    operations=[
        Op("alter_handlauf", "Alten Handlauf abnehmen und entsorgen", "lfm", (0.1, 0.2),
           debris_kg_per_unit=(2, 5), debris_type="metall"),
        Op("zuschnitt", "Handlauf ablängen, schweißen und schleifen", "lfm", (0.3, 0.6),
           material_per_unit=(25, 45), waste_factor=0.08, uplift_exempt=True, offsite=True),
        Op("bogen", "Knick oder Bogen herstellen", "Stk", (0.4, 0.8),
           material_per_unit=(12, 30), qty_from="ha_boegen", offsite=True),
        Op("montage", "Halter setzen und Handlauf montieren", "lfm", (0.24, 0.30),
           material_per_unit=(8, 15))])

# bauprofessor.de (net): straight, 16 steps, 1 m wide 5,460-6,070 EUR and
# 18.40 h. The bought-in stair is the price less those hours: derived.
STAHLTREPPE = _job(
    "metallbau", "stahltreppe", "Stahltreppe liefern und montieren", "Stk",
    setup_hours=(2.0, 4.0), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    de=(3361, 12000),
    sources=[_bp("stahltreppe/", "gerade, 16 Stufen, 1 m breit 5.460,52–6.070,25 €; 18,40 h",
                 "Stk"),
             _ci("Stahltreppe innen 4.000–12.000 € komplett"),
             _tl("einfache Außentreppe 1.500–3.000, Spindeltreppe 3.000–6.000 € je Geschoss"),
             _db("metalltreppen", "Wendeltreppe je Geschoss 3.000–6.000 € mit Montage")],
    note_keys=["aufmass_vor_fertigung"],
    band_by_answer={"sp_art": {"spindel": {"AT": None, "DE": (2521, 6000)},
                               "aussen_klein": {"AT": None, "DE": (1261, 3000)}}},
    guided_form=[
        _pick("sp_art", "Treppe", [("gerade", "Gerade, ein Geschoss"),
                                   ("podest", "Mit Podest oder Viertelwendung"),
                                   ("spindel", "Spindeltreppe, ein Geschoss"),
                                   ("aussen_klein", "Kleine Außentreppe, bis 8 Stufen")],
              "gerade",
              uplift={"podest": (0.15, 0.35), "spindel": (-0.10, 0.15),
                      "aussen_klein": (-0.55, -0.35)},
              uplift_ops={k: ["montage"] for k in ("podest", "spindel", "aussen_klein")},
              material_uplift={"podest": (0.20, 0.40), "spindel": (-0.35, -0.15),
                               "aussen_klein": (-0.75, -0.65)},
              material_uplift_ops={k: ["treppe"] for k in ("podest", "spindel", "aussen_klein")}),
        _pick("sp_stufen", "Stufen", [("blech", "Tränenblech"), ("gitter", "Gitterrost"),
                                      ("holz", "Holz")], "blech",
              material_uplift={"gitter": (-0.10, 0.0), "holz": (0.10, 0.30)},
              material_uplift_ops={k: ["treppe"] for k in ("gitter", "holz")}),
        _num("sp_gelaender", "Geländer an der Treppe", "lfm", 0),
        _num("sp_fundamente", "Punktfundamente im Freien", "Stk", 0),
        _yes("sp_alte", "Alte Stahltreppe abbauen und entsorgen", "alte_treppe"),
        _statik_q("sp_statik")],
    operations=[
        Op("alte_treppe", "Alte Stahltreppe abbauen und entsorgen", "Stk", (4.0, 8.0),
           debris_kg_per_unit=(200, 400), debris_type="metall"),
        Op("fundament", "Punktfundament herstellen", "Stk", (2.0, 3.0),
           material_per_unit=(40, 90), qty_from="sp_fundamente"),
        _mat("treppe", "Stahltreppe, vorgefertigt", "Stk", (4000, 4800)),
        Op("montage", "Treppe aufstellen, ausrichten und befestigen", "Stk", (16.0, 21.0),
           sourced_hours=True),
        # Lines of metallbau.gelaender, on the slope.
        Op("gel_fertigung", "Treppengeländer in der Werkstatt fertigen", "lfm", (0.65, 1.3),
           material_per_unit=(70, 160), qty_from="sp_gelaender", offsite=True),
        Op("gelaender", "Treppengeländer montieren", "lfm", (0.65, 1.3),
           qty_from="sp_gelaender"),
        _statik_op()])

# A galvanised double-bar fence is garten.zaun's work (its hours and material);
# the gate is a job of its own. AT study 60-120 EUR/m for 1 m height.
ZAUN = _job(
    "metallbau", "zaun", "Metallzaun liefern und montieren", "lfm",
    setup_hours=(1.5, 2.5), setup_label_de="Anfahrt, Ausmessen und Abstecken",
    typical_size=(10, 40), 
    sources=[_db("metallzaun_und_metallgelander", "Stahlzaun 1 m hoch mit Montage 60–120, "
                 "geschmiedet 100–200 €/m", "lfm"),
             _tl("Schmiedeeisen-Zaun 150–250 €/m mit Montage", "lfm")],
    note_keys=["grenzabstand", "leitungen_im_boden"],
    band_by_answer={"mz_art": {"stab": {"AT": None, "DE": None},
                               "schmiede": {"AT": None, "DE": (126, 250)},
                               "alu": {"AT": None, "DE": None}}},
    guided_form=[
        _menge("mz_laenge", "Länge", "lfm", 25),
        _pick("mz_art", "Zaun", [("matte", "Doppelstabmatten"), ("stab", "Stabzaun aus Stahl"),
                                 ("schmiede", "Schmiedeeisen"), ("alu", "Aluminium")], "matte",
              adds={"stab": ["stabfelder"], "schmiede": ["schmiede_fertigung", "schmiedefelder"],
                    "alu": ["alufelder"]},
              drops={k: ["matten"] for k in ("stab", "schmiede", "alu")}),
        _pick("mz_hoehe", "Höhe", [("h100", "Bis 1 m"), ("h140", "1 bis 1,5 m"),
                                   ("h180", "Über 1,5 m")], "h140",
              material_uplift={"h100": (-0.15, -0.10), "h180": (0.18, 0.30)},
              material_uplift_ops={k: ["matten", "stabfelder", "schmiede_fertigung", "alufelder"]
                                   for k in ("h100", "h180")}),
        _pick("mz_pfosten", "Pfosten", [("beton", "In Beton setzen"),
                                        ("platte", "Auf eine Mauer schrauben")], "beton",
              drops={"platte": ["pfosten"]}, adds={"platte": ["fussplatten"]}),
        _pick("mz_gelaende", "Gelände", [("eben", "Eben"), ("hang", "Hang oder Stufen")], "eben",
              uplift={"hang": (0.15, 0.30)},
              uplift_ops={"hang": ["pfosten", "fussplatten", "matten", "stabfelder",
                                   "schmiede_fertigung", "schmiedefelder", "alufelder"]}),
        _num("mz_alt", "Alten Zaun abbauen und entsorgen", "lfm", 0)],
    operations=[
        Op("alter_zaun", "Alten Zaun abbauen und entsorgen", "lfm", (0.15, 0.30),
           debris_kg_per_unit=(5, 15), debris_type="metall", qty_from="mz_alt"),
        Op("pfosten", "Pfosten setzen und betonieren", "lfm", (0.32, 0.53),
           material_per_unit=(8, 16)),
        Op("fussplatten", "Pfosten mit Fußplatte auf die Mauer schrauben", "lfm", (0.14, 0.22),
           material_per_unit=(10, 20)),
        Op("matten", "Doppelstabmatten montieren", "lfm", (0.23, 0.38),
           material_per_unit=(18, 36)),
        Op("stabfelder", "Stabzaunfelder montieren", "lfm", (0.35, 0.60),
           material_per_unit=(45, 90), waste_factor=0.05),
        Op("schmiede_fertigung", "Geschmiedete Felder in der Werkstatt fertigen", "lfm",
           (0.45, 0.90), material_per_unit=(35, 70), waste_factor=0.05, offsite=True),
        # As the steel panels: the fitting is the same work.
        Op("schmiedefelder", "Geschmiedete Felder montieren", "lfm", (0.35, 0.60)),
        Op("alufelder", "Alufelder montieren", "lfm", (0.35, 0.60),
           material_per_unit=(90, 200), waste_factor=0.05)])

# No page prices it with fitting (sanier.de calls its 800 EUR an example).
FRANZ_BALKON = _job(
    "metallbau", "franz_balkon", "Französischen Balkon fertigen und montieren", "Stk",
    setup_hours=(1.5, 2.5), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    typical_size=(1, 1), band_basis="per_unit",
    note_keys=["aufmass_vor_fertigung", "absturzsicherung_norm"],
    guided_form=[
        _menge("fb_anzahl", "Anzahl der Fenster", "Stk", 1),
        _pick("fb_art", "Ausführung", [("stahl", "Stahl, feuerverzinkt"),
                                       ("edelstahl", "Edelstahl"), ("glas", "Glas")], "stahl",
              uplift={"edelstahl": (0.20, 0.40), "glas": (-0.50, -0.30)},
              uplift_ops={k: ["fertigung"] for k in ("edelstahl", "glas")},
              material_uplift={"edelstahl": (0.80, 1.20), "glas": (1.00, 1.60)},
              material_uplift_ops={k: ["fertigung"] for k in ("edelstahl", "glas")}),
        _pick("fb_breite", "Breite", [("bis120", "Bis 1,2 m"), ("bis200", "1,2 bis 2 m"),
                                      ("ueber200", "Über 2 m")], "bis120",
              uplift={"bis200": (0.10, 0.25), "ueber200": (0.30, 0.50)},
              uplift_ops={k: ["fertigung"] for k in ("bis200", "ueber200")},
              material_uplift={"bis200": (0.30, 0.50), "ueber200": (0.70, 1.00)},
              material_uplift_ops={k: ["fertigung"] for k in ("bis200", "ueber200")}),
        _wand("fb_wand", ["montage"]),
        _zugang("fb_zugang")],
    operations=[
        Op("fertigung", "Brüstungsgeländer in der Werkstatt fertigen", "Stk", (2.5, 4.5),
           material_per_unit=(140, 300), uplift_exempt=True, offsite=True, answers_apply=True),
        Op("montage", "Geländer zu zweit montieren und verankern", "Stk", (1.5, 3.0),
           material_per_unit=(15, 35)),
        _lift_op()])

# DE clean-invoice 3,000-8,000; AT five balconies of 4 x 8 m 40,500-67,500: another
# size, so no evidence for this one.
# 315 + 26 h x 70 + 2,900 + floor 650 + railing 1,690 = about 7,400 EUR.
BALKON = _job(
    "metallbau", "balkon", "Stahlbalkon anbauen", "Stk",
    setup_hours=(3.0, 6.0), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    de=(2521, 8000),
    sources=[_ci("Stahlbalkon 3.000–8.000 € komplett"),
             _s("https://www.sanier.de/balkon/kostenrechner-balkon-nachruesten",
                "Beispiel 11.350 €: Konstruktion 4.950, Montage und Fundament 3.700, Planung "
                "1.300, Tür 800, Geländer 600", "Stk", "2026-04-08", "unknown", "DE"),
             _db("metallkonstruktionen", "fünf Anbaubalkone zu je 4 x 8 m 40.500–67.500 €")],
    note_keys=["ueberdachung_genehmigung", "absturzsicherung_norm"],
    guided_form=[
        _num("bl_flaeche", "Bodenfläche je Balkon", "m2", 6),
        _num("bl_gelaender", "Geländer je Balkon", "lfm", 7),
        _pick("bl_bauart", "Bauart", [("vorstell", "Auf eigenen Stützen"),
                                      ("angehaengt", "An der Wand befestigt")], "vorstell",
              material_uplift={"angehaengt": (-0.20, -0.05)},
              material_uplift_ops={"angehaengt": ["konstruktion"]},
              uplift={"angehaengt": (0.0, 0.20)}, uplift_ops={"angehaengt": ["montage"]}),
        _pick("bl_boden", "Boden", [("holz", "Holzdielen"), ("gitter", "Gitterrost"),
                                    ("platten", "Platten")], "holz",
              material_uplift={"gitter": (-0.20, 0.0), "platten": (0.0, 0.25)},
              material_uplift_ops={k: ["boden"] for k in ("gitter", "platten")}),
        _pick("bl_fuellung", "Füllung im Geländer", [("staebe", "Stäbe"), ("glas", "Glas")],
              "staebe", material_uplift={"glas": (1.20, 2.00)},
              material_uplift_ops={"glas": ["gel_fertigung"]}),
        _num("bl_fundamente", "Neue Punktfundamente", "Stk", 0),
        _statik_q("bl_statik")],
    operations=[
        Op("fundament", "Punktfundament herstellen", "Stk", (2.0, 3.0),
           material_per_unit=(40, 90), qty_from="bl_fundamente"),
        _mat("konstruktion", "Balkonkonstruktion aus Stahl, feuerverzinkt", "Stk", (2200, 3600)),
        Op("montage", "Balkon aufstellen und verankern", "Stk", (20.0, 32.0)),
        Op("boden", "Balkonboden verlegen", "m2", (0.5, 0.9), material_per_unit=(40, 80),
           waste_factor=0.05, qty_from="each:bl_flaeche"),
        Op("gel_fertigung", "Balkongeländer in der Werkstatt fertigen", "lfm", (0.6, 1.2),
           material_per_unit=(70, 160), qty_from="each:bl_gelaender", offsite=True),
        Op("gelaender", "Balkongeländer montieren", "lfm", (0.6, 1.2),
           qty_from="each:bl_gelaender"),
        _statik_op()])

GLASGELAENDER = _job(
    "metallbau", "glasgelaender", "Ganzglasgeländer montieren", "lfm",
    setup_hours=(2.0, 4.0), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    typical_size=(2, 10), 
    sources=[_db("glasgelaender", "Ganzglasgeländer 410–660, Standard ohne Einbau 120–280 €/m; "
                 "15 m 5.400–9.000 €", "lfm")],
    note_keys=["aufmass_vor_fertigung", "absturzsicherung_norm"],
    guided_form=[
        _menge("gg_laenge", "Länge", "lfm", 6),
        _pick("gg_ort", "Wo?", [("balkon", "Balkon oder Terrasse"), ("treppe", "Treppe")],
              "balkon", uplift={"treppe": (0.30, 0.50)},
              uplift_ops={"treppe": ["profil", "glas"]},
              material_uplift={"treppe": (0.10, 0.25)}, material_uplift_ops={"treppe": ["glas"]}),
        _pick("gg_montage", "Befestigung", [("aufsatz", "Von oben aufgesetzt"),
                                           ("stirn", "Seitlich an der Deckenstirn")], "aufsatz",
              uplift={"stirn": (0.10, 0.25)}, uplift_ops={"stirn": ["profil"]}),
        _pick("gg_glas", "Glas", [("klar", "Klar"), ("matt", "Matt")], "klar",
              material_uplift={"matt": (0.05, 0.15)}, material_uplift_ops={"matt": ["glas"]}),
        _num("gg_ecken", "Ecken", "Stk", 0),
        _yes("gg_handlauf", "Handlauf auf dem Glas", "handlauf")],
    operations=[
        Op("profil", "Bodenprofil ausrichten und verankern", "lfm", (0.5, 0.9),
           material_per_unit=(70, 110)),
        Op("glas", "Glasscheiben einsetzen und abdichten", "lfm", (0.4, 0.8),
           material_per_unit=(170, 270)),
        Op("ecke", "Ecke ausbilden", "Stk", (0.4, 0.6), material_per_unit=(15, 35),
           qty_from="gg_ecken"),
        Op("handlauf", "Handlauf aufsetzen", "lfm", (0.2, 0.3), material_per_unit=(30, 60))])

# DE trustlocal 80-250 EUR/m fitted, steel 2.30-4.50 EUR/kg: about 30 kg/m.
STAHLTRAEGER = _job(
    "metallbau", "stahltraeger", "Stahlträger liefern und einbauen", "lfm",
    setup_hours=(1.5, 3.0), setup_label_de="Anfahrt, Aufmaß vor Ort und Einrichten",
    typical_size=(1, 7), de=(67, 250),
    sources=[_tl("Stahlträger mit Lieferung und Einbau 80–250 €/m; verzinkt 2,30–4,50 €/kg; "
                 "Statiker 500–1.500 €", "lfm"),
             _db("metallkonstruktionen", "verzinkte Profile mit Montage 3–6 €/kg", "kg")],
    guided_form=[
        _menge("sr_laenge", "Länge aller Träger zusammen", "lfm", 4),
        _pick("sr_profil", "Profil laut Statik", [("leicht", "Leicht, bis 20 kg je Meter"),
                                                  ("mittel", "Mittel, etwa 30 kg je Meter"),
                                                  ("schwer", "Schwer, etwa 50 kg je Meter")],
              "mittel", uplift={"leicht": (-0.15, -0.05), "schwer": (0.30, 0.60)},
              uplift_ops={k: ["zuschnitt", "einbau"] for k in ("leicht", "schwer")},
              material_uplift={"leicht": (-0.40, -0.30), "schwer": (0.60, 0.75)},
              material_uplift_ops={k: ["zuschnitt"] for k in ("leicht", "schwer")}),
        _num("sr_stuetzen", "Öffnungen, die wir abstützen", "Stk", 0,
             help_de="0, wenn die Abstützung bauseits steht."),
        _pick("sr_brandschutz", "Brandschutz", [("keiner", "Nicht nötig oder bauseits"),
                                               ("anstrich", "Brandschutzanstrich"),
                                               ("platten", "Verkleidung mit Platten")], "keiner",
              adds={"anstrich": ["bs_anstrich"], "platten": ["bs_platten"]}),
        _statik_q("sr_statik")],
    operations=[
        Op("stuetzen", "Decke abstützen und Stützen wieder abbauen", "Stk", (3.0, 5.0),
           material_per_unit=(40, 100), qty_from="sr_stuetzen"),
        Op("zuschnitt", "Träger zuschneiden, bohren und liefern", "lfm", (0.3, 0.6),
           material_per_unit=(69, 135), uplift_exempt=True, offsite=True, answers_apply=True),
        Op("einbau", "Träger einheben und unterfüttern", "lfm", (0.6, 1.2),
           material_per_unit=(3, 8)),
        Op("bs_anstrich", "Brandschutzanstrich auftragen", "lfm", (0.15, 0.30),
           material_per_unit=(8, 18)),
        Op("bs_platten", "Träger mit Brandschutzplatten verkleiden", "lfm", (0.4, 0.7),
           material_per_unit=(15, 30)),
        _statik_op()])

# The same customer job as vordach.montage: its lines, questions and band, at
# the locksmith's own rate like his other jobs. Made to measure is his addition (clean-invoice 1,500-5,000 for Stahl/Glas).
_VO_LINES = [replace(o) for o in VORDACH.operations]
VORDACH_METALL = _job(
    "metallbau", "vordach", "Vordach liefern und montieren", "Stk",
    setup_hours=VORDACH.setup_hours, de=VORDACH.market_band_de,
    confidence="medium", sources=[*VORDACH.sources,
                                  _ci("Vordach Stahl/Glas 1.500–5.000 € komplett")],
    note_keys=["element_enthalten"],
    band_by_answer={**VORDACH.band_by_answer,
                    "vo_mass": {"True": {"AT": None, "DE": (1261, 5000)}}},
    # Scoped to the canopy's own lines; the shop's hours are not its glass.
    guided_form=[*[replace(q, uplift_ops={a: ["montage"] for a in q.uplift},
                           material_uplift_ops={a: ["vordach"] for a in q.material_uplift})
                   for q in VORDACH.guided_form],
                 _yes("vo_mass", "Anfertigung nach Maß in der Werkstatt", "fertigung")],
    operations=[*_VO_LINES,
                Op("fertigung", "Tragkonstruktion nach Maß fertigen", "Stk", (6.0, 12.0),
                   material_per_unit=(150, 400), uplift_exempt=True, offsite=True)])


# ══ Gerüst ════════════════════════════════════════════════════════════════

_MJ_GERUEST = ("Dachfanggerüst 7–14 €/m² mit vier Wochen; Dachfangnetz ca. 15 €/m; weitere Woche "
               "0,40–1,40 €/m²; Rollgerüst 115–210 € je Woche ohne Aufbau; Konsolen 7–9 €/m; "
               "Mindestpreis ca. 1.200 €")


def _mj(unit):
    return _s(_MJ_G, _MJ_GERUEST, unit, "2026-09-02", "net", "DE")


# geruest.standard's lines (same hours, same condition axis, same German
# factor) plus the catching layer: bauprofessor.de 0.11 h per metre.
DACHFANG = _job(
    "geruest", "dachfang", "Dachfanggerüst stellen (mit vier Wochen Standzeit)", "m2",
    setup_hours=(4.0, 7.0), setup_label_de="Transport und Anfahrt", typical_size=(60, 240),
    de=(7, 14), confidence="medium", hours_factor={"DE": 0.85},
    sources=[_mj("m2"),
             _bp("dachfanggeruest/", "Fanglage mit Netz 5,03–5,46 €/m; 0,11 h/m", "lfm")],
    note_keys=["standzeit", "geruest_oeffentlich"],
    guided_form=[
        _menge("gd_flaeche", "Gerüstfläche", "m2", 150),
        _num("gd_traufe", "Länge der Dachkanten mit Fangschutz", "lfm", 20),
        _num("gd_wochen", "Weitere Wochen nach den ersten vier", "Woche", 0),
        _yes("gd_netz", "Staubschutznetz", "staubnetz"),
        _num("gd_konsolen", "Konsolen zur Verbreiterung", "lfm", 0)],
    operations=[
        Op("aufbau", "Gerüst aufbauen", "m2", (0.05, 0.08)),
        Op("fanglage", "Fanglage mit Netz ein- und ausbauen", "lfm", (0.16, 0.19),
           material_per_unit=(15, 15), qty_from="gd_traufe"),
        _mat("miete", "Gerüstmiete 4 Wochen", "m2", (1.50, 3.00), uplift_exempt=True),
        Op("abbau", "Gerüst abbauen", "m2", (0.03, 0.05)),
        _mat("staubnetz", "Staubschutznetz", "m2", (4, 4)),
        _mat("verlaengerung", "Verlängerung der Standzeit (je m² und Woche)", "m2",
             (0.40, 1.40), qty_from="each:gd_wochen"),
        _mat("konsolen", "Konsolen zur Verbreiterung", "lfm", (7, 9), qty_from="gd_konsolen")])

# The German minimum of 1,200 EUR for the trade is what is sold here. No
# page prices the work itself; Austria has no minimum with a source.
KLEIN = _job(
    "geruest", "klein", "Kleines Gerüst stellen (Kamin, Giebel, Eingang)", "Stk",
    setup_hours=(3.0, 5.0), setup_label_de="Transport und Anfahrt",
    note_keys=["standzeit", "geruest_oeffentlich"],
    guided_form=[
        _pick("gk_zweck", "Wofür?", [("giebel", "Eine Giebelseite"),
                                     ("kamin", "Kamin über dem Dach"),
                                     ("eingang", "Eingang, Gaube oder Stiege außen")], "giebel",
              uplift={"kamin": (0.20, 0.40), "eingang": (-0.35, -0.20)},
              uplift_ops={k: ["aufbau", "abbau"] for k in ("kamin", "eingang")}),
        _pick("gk_hoehe", "Höhe", [("bis6", "Bis 6 m"), ("bis9", "6 bis 9 m"),
                                   ("ueber9", "Über 9 m")], "bis9",
              uplift={"bis6": (-0.30, -0.15), "ueber9": (0.20, 0.40)},
              uplift_ops={k: ["aufbau", "abbau"] for k in ("bis6", "ueber9")}),
        _pick("gk_boden", "Boden", [("eben", "Eben und fest"), ("hang", "Hang oder weich")],
              "eben", uplift={"hang": (0.10, 0.25)}, uplift_ops={"hang": ["aufbau"]}),
        _num("gk_wochen", "Weitere Wochen nach den ersten vier", "Woche", 0)],
    operations=[
        Op("aufbau", "Gerüst aufbauen", "Stk", (4.0, 8.0)),
        _mat("miete", "Gerüstmiete 4 Wochen", "Stk", (60, 120), uplift_exempt=True),
        Op("abbau", "Gerüst abbauen", "Stk", (2.0, 5.0)),
        _mat("verlaengerung", "Verlängerung der Standzeit (je Woche)", "Stk", (15, 40),
             qty_from="each:gk_wochen")])

# bauprofessor.de: building up 0.10 h/m³, 4.44-4.82 EUR/m³ without rent and
# dismantling; so no band for the whole job.
RAUM = _job(
    "geruest", "raum", "Innengerüst oder Raumgerüst stellen", "m3",
    setup_hours=(3.0, 5.0), setup_label_de="Transport und Anfahrt", typical_size=(40, 120),
    sources=[_bp("arbeitsgeruest/", "flächenorientiertes Gerüst aufbauen 4,44–4,82 €/m³; "
                 "0,10 h/m³", "m3")],
    note_keys=["standzeit"],
    guided_form=[
        _menge("gi_volumen", "Rauminhalt (Länge x Breite x Höhe)", "m3", 80),
        _pick("gi_ort", "Ort", [("halle", "Halle oder großer Raum"),
                                ("stiege", "Stiegenhaus oder enger Schacht")], "halle",
              uplift={"stiege": (0.50, 1.00)}, uplift_ops={"stiege": ["aufbau", "abbau"]}),
        _num("gi_lagen", "Zusätzliche Arbeitsebenen", "m2", 0),
        _yes("gi_schutz", "Boden unter dem Gerüst schützen", "bodenschutz"),
        _num("gi_wochen", "Weitere Wochen nach den ersten vier", "Woche", 0)],
    operations=[
        Op("bodenschutz", "Boden mit Platten und Vlies schützen", "psch", (0.5, 1.0),
           material_per_unit=(20, 50), qty_from="once"),
        Op("aufbau", "Raumgerüst aufbauen", "m3", (0.09, 0.11), sourced_hours=True),
        Op("lagen", "Arbeitsebene einbauen", "m2", (0.05, 0.08), material_per_unit=(1, 2),
           qty_from="gi_lagen"),
        _mat("miete", "Gerüstmiete 4 Wochen", "m3", (0.60, 1.40), uplift_exempt=True),
        Op("abbau", "Raumgerüst abbauen", "m3", (0.05, 0.07)),
        _mat("verlaengerung", "Verlängerung der Standzeit (je m³ und Woche)", "m3",
             (0.15, 0.35), qty_from="each:gi_wochen")])

# DE meister-job: 115-210 EUR a week without assembly. A hire, not a crew's
# day: the trade's minimum does not apply.
FAHRGERUEST = _job(
    "geruest", "fahrgeruest", "Fahrgerüst vermieten (Rollgerüst)", "Woche",
    typical_size=(1, 1), de=(115, 210), confidence="medium", no_min_callout=True,
    sources=[_mj("Woche")],
    guided_form=[
        _menge("gf_wochen", "Mietdauer", "Woche", 1),
        _pick("gf_hoehe", "Arbeitshöhe", [("bis6", "Bis 6 m"), ("ueber6", "Über 6 m")], "bis6",
              material_uplift={"ueber6": (0.15, 0.30)},
              material_uplift_ops={"ueber6": ["miete"]}),
        _yes("gf_lieferung", "Liefern und wieder abholen", "lieferung"),
        _yes("gf_aufbau", "Auf- und Abbau durch uns", "aufbau", "protokoll")],
    operations=[
        _mat("miete", "Miete Fahrgerüst (je Woche)", "Woche", (115, 210)),
        Op("lieferung", "Lieferung und Abholung", "psch", (2.0, 4.0), kind="travel",
           qty_from="once"),
        Op("aufbau", "Fahrgerüst auf- und abbauen", "psch", (1.7, 4.0), qty_from="once"),
        Op("protokoll", "Prüfprotokoll ausstellen", "psch", (0.2, 0.2), qty_from="once")])

# bauprofessor.de: assembly 0.27 h/m, 12.75-13.87 EUR/m. Rent has no page.
SCHUTZDACH = _job(
    "geruest", "schutzdach", "Schutzdach oder Fußgängertunnel am Gerüst", "lfm",
    setup_hours=(1.0, 2.0), setup_label_de="Transport und Anfahrt", typical_size=(2, 10),
    no_min_callout=True,
    sources=[_bp("schutzdach/", "Schutzdach 1,5 m breit aufbauen 12,75–13,87 €/m; 0,27 h/m",
                 "lfm")],
    note_keys=["standzeit", "geruest_oeffentlich"],
    guided_form=[
        _menge("gs_laenge", "Länge", "lfm", 6),
        _pick("gs_art", "Art", [("dach", "Schutzdach, 1,5 m breit"),
                                ("tunnel", "Fußgängertunnel")], "dach",
              uplift={"tunnel": (1.00, 1.80)}, uplift_ops={"tunnel": ["aufbau", "abbau"]},
              material_uplift={"tunnel": (0.80, 1.40)},
              material_uplift_ops={"tunnel": ["miete"]}),
        _yes("gs_licht", "Beleuchtung", "licht"),
        _num("gs_wochen", "Weitere Wochen nach den ersten vier", "Woche", 0)],
    operations=[
        Op("aufbau", "Schutzdach aufbauen", "lfm", (0.25, 0.29), sourced_hours=True),
        _mat("miete", "Miete Schutzdach 4 Wochen", "lfm", (6, 12)),
        Op("abbau", "Schutzdach abbauen", "lfm", (0.12, 0.18)),
        Op("licht", "Beleuchtung montieren", "lfm", (0.05, 0.10), material_per_unit=(5, 12)),
        _mat("verlaengerung", "Verlängerung der Standzeit (je Meter und Woche)", "lfm",
             (1.5, 3.0), qty_from="each:gs_wochen")])

# Four more weeks: DE 0.40-1.40 x 4, AT study 0.50-2.50 x 4 (lower / 1.2).
VERLAENGERUNG = _job(
    "geruest", "verlaengerung", "Standzeit des Gerüsts verlängern", "m2",
    typical_size=(80, 300), de=(1.60, 5.60),
    no_min_callout=True,
    sources=[_mj("m2"),
             _s("https://www.sanier.de/geruestbau/preise-und-kosten",
                "ab der 5. Woche 1 €/m² und Woche", "m2", "2025-10-27", "unknown", "DE"),
             _db("gerueste", "Gerüstverleih je Woche 0,50–2,50 €/m²", "m2")],
    guided_form=[
        _menge("gv_flaeche", "Gerüstfläche", "m2", 190),
        _num("gv_wochen", "Weitere Wochen", "Woche", 4),
        _num("gv_kontrolle", "Kontrollen mit Protokoll (etwa nach Sturm)", "Stk", 0)],
    operations=[
        _mat("verlaengerung", "Verlängerung der Standzeit (je m² und Woche)", "m2",
             (0.40, 1.40), qty_from="each:gv_wochen"),
        Op("kontrolle", "Gerüst kontrollieren und Protokoll ausstellen", "Stk", (1.0, 2.0),
           qty_from="gv_kontrolle")])

UMBAU = _job(
    "geruest", "umbau", "Gerüst umbauen oder umsetzen (nach Stunden)", "h",
    setup_hours=(1.0, 2.0), setup_label_de="Anfahrt", typical_size=(4, 12),
    no_min_callout=True, sources=[], note_keys=["regie_abrechnung"],
    guided_form=[
        _menge("gu_stunden", "Arbeitsstunden aller Personen zusammen", "h", 8),
        _pick("gu_arbeit", "Was ist zu tun?",
              [("lage", "Eine Lage umsetzen"), ("konsolen", "Konsolen ein- oder ausbauen"),
               ("anker", "Anker versetzen"), ("oeffnung", "Öffnung für Lift oder Kran")],
              "lage", note_if={"oeffnung": "geruest_umbau_nachweis"}, op_labels={
                  "konsolen": {"arbeit": "Konsolen ein- oder ausbauen, Arbeitszeit je Person"},
                  "anker": {"arbeit": "Anker versetzen, Arbeitszeit je Person"},
                  "oeffnung": {"arbeit": "Öffnung im Gerüst herstellen, Arbeitszeit je Person"}}),
        _num("gu_konsolen", "Neue Konsolen", "lfm", 0)],
    operations=[
        Op("arbeit", "Eine Lage umsetzen, Arbeitszeit je Person", "h", (1.0, 1.0)),
        _mat("konsolen", "Konsolen zur Verbreiterung", "lfm", (7, 9), qty_from="gu_konsolen")])


# ══ Dach ══════════════════════════════════════════════════════════════════

# DE clean-invoice: Kaminverkleidung 500-1,500, a connection alone 150-400.
# 72 + 60 + 174 + 65 (flashing) = 371; with the head and cap about 920.
KAMIN = _job(
    "dach", "kamin_verblechen", "Kamin verblechen (Einfassung und Kaminkopf)", "Stk",
    segment=SPENGLER, setup_hours=(0.8, 1.6), de=(420, 1500),
    setup_label_de="Anfahrt, Dachzugang und Sicherung",
    sources=[_sp("Kaminverkleidung 500–1.500 € pauschal; Anschluss an Kamin oder Dachfenster "
                 "150–400 €", "Stk"),
             _db("spengler", "Kaminverkleidung 160–240 €/Stk, zwei Kamine ummanteln 360–600 €")],
    note_keys=["geruest_falls_noetig"],
    band_by_answer={"kv_umfang": {"einfassung": {"AT": None, "DE": (126, 400)},
                                  "kopf": {"AT": None, "DE": None}}},
    guided_form=[
        _pick("kv_umfang", "Umfang", [("beides", "Einfassung am Dach und Kaminkopf"),
                                      ("einfassung", "Nur die Einfassung am Dach"),
                                      ("kopf", "Nur den Kaminkopf verkleiden")], "beides",
              drops={"einfassung": ["kopf", "abdeckung"],
                     "kopf": ["alte_einfassung", "einfassung"]}),
        _pick("kv_groesse", "Größe des Kamins", [("klein", "Ein Zug, bis etwa 50 x 50 cm"),
                                                 ("gross", "Mehrere Züge oder hoch über Dach")],
              "klein", uplift={"gross": (0.25, 0.50)},
              uplift_ops={"gross": ["alte_einfassung", "einfassung", "kopf", "abdeckung"]},
              material_uplift={"gross": (0.40, 0.80)},
              material_uplift_ops={"gross": ["einfassung", "kopf", "abdeckung"]}),
        _blech("kv_material", ["einfassung", "kopf", "abdeckung"]),
        _yes("kv_kopf_schaden", "Kaminkopf ist brüchig, vorher ausmörteln", "moertel")],
    operations=[
        Op("alte_einfassung", "Alte Einfassung ausbauen, Ziegel aufnehmen", "Stk", (0.7, 1.3),
           debris_kg_per_unit=(5, 12), debris_type="metall"),
        Op("moertel", "Kaminkopf ausmörteln", "Stk", (2.0, 4.0), material_per_unit=(20, 50)),
        Op("einfassung", "Einfassung zuschneiden, kanten und eindichten", "Stk", (2.0, 3.8),
           material_per_unit=(40, 75), waste_factor=0.15),
        Op("kopf", "Kaminkopf mit Blech verkleiden", "Stk", (3.0, 6.0),
           material_per_unit=(80, 170), waste_factor=0.15),
        Op("abdeckung", "Abdeckplatte aufsetzen", "Stk", (0.7, 1.5), material_per_unit=(35, 80))])

# DE clean-invoice Stehfalz Zink 60-100, Kupfer 100-160; AT Doppelfalz on
# boarding 80-150 (daibau). bauprofessor: boarding 24 mm 0.25 h/m², 37.65-41.66.
BLECHDACH = _job(
    "dach", "blechdach", "Blechdach eindecken", "m2", segment=SPENGLER,
    setup_hours=(3.0, 5.0), typical_size=(60, 220), de=(50, 100),
    setup_label_de="Baustelle einrichten und Aufmaß",
    sources=[_sp("Stehfalz Zink 60–100, Kupfer 100–160 €/m² mit Arbeit", "m2"),
             _db("blechdach", "Doppelfalz auf Schalung mit Rinne 80–150, Trapezblech 10–25, "
                 "Sandwich 35–70 €/m²", "m2"),
             _bp("dachschalung/", "Dachschalung 24 mm 37,65–41,66 €/m²; 0,25 h/m²", "m2")],
    note_keys=["geruest_erforderlich", "gmodg_36_daemmpflicht", "witterung"],
    band_by_answer={"bd_system": {k: {"AT": None, "DE": None}
                                  for k in ("blechziegel", "trapez", "sandwich")},
                    "bd_metall": {"kupfer": {"AT": None, "DE": (84, 160)}}},
    guided_form=[
        _menge("bd_flaeche", "Dachfläche", "m2", 140),
        _pick("bd_system", "System", [("stehfalz", "Stehfalz"),
                                      ("blechziegel", "Dachplatten in Ziegelform"),
                                      ("trapez", "Trapezblech"),
                                      ("sandwich", "Gedämmte Sandwichpaneele")], "stehfalz",
              adds={"blechziegel": ["blechziegel"], "trapez": ["trapez"],
                    "sandwich": ["sandwich"]},
              drops={k: ["stehfalz"] for k in ("blechziegel", "trapez", "sandwich")}),
        _pick("bd_metall", "Metall für den Stehfalz",
              [("zink", "Titanzink"), ("alu", "Aluminium, farbbeschichtet"),
               ("kupfer", "Kupfer")], "zink",
              ignored_if={"bd_system": ["blechziegel", "trapez", "sandwich"]},
              material_uplift={"alu": (0.10, 0.30), "kupfer": (1.00, 1.50)},
              material_uplift_ops={k: ["stehfalz"] for k in ("alu", "kupfer")}),
        _pick("bd_alt", "Alte Deckung", [
            ("keine", "Keine oder schon entfernt"), ("ziegel", "Ziegel oder Betonstein"),
            ("faserzement", "Faserzementplatten (Eternit), vor 1994 verlegt oder Baujahr "
                            "unbekannt")], "keine",
              adds={"ziegel": ["abdecken", "lattung_alt"],
                    "faserzement": ["asbest_rueckbau", "asbest_einrichtung", "lattung_alt"]},
              note_if={"ziegel": "abtransport", "faserzement": "faserzement_altdeckung"}),
        _yes("bd_schalung", "Neue Vollschalung", "schalung"),
        _pick("bd_form", "Dachform", [("einfach", "Satteldach oder Pultdach"),
                                      ("walm", "Walmdach, Gauben oder Kehlen")], "einfach",
              uplift={"walm": (0.10, 0.25)},
              uplift_ops={"walm": ["abdecken", "lattung_alt", "schalung", "stehfalz",
                                   "blechziegel", "trapez", "sandwich", "raender"]}),
        _num("bd_schneefang", "Schneefanggitter", "lfm", 0)],
    operations=[
        Op("abdecken", "Altdeckung abnehmen", "m2", (0.10, 0.20), debris_kg_per_unit=(40, 70)),
        *[replace(o) for o in ASBEST_OPS],
        Op("lattung_alt", "Alte Lattung abnehmen und entsorgen", "m2", (0.08, 0.13),
           debris_kg_per_unit=(5, 8), debris_type="altholz"),
        Op("schalung", "Vollschalung 24 mm verlegen", "m2", (0.23, 0.27),
           material_per_unit=(19, 26), waste_factor=0.05, sourced_hours=True),
        Op("trennlage", "Trennlage verlegen", "m2", (0.03, 0.05), material_per_unit=(3, 6)),
        Op("stehfalz", "Stehfalzdeckung herstellen", "m2", (0.45, 0.85),
           material_per_unit=(25, 45), waste_factor=0.10),
        Op("blechziegel", "Dachplatten verlegen", "m2", (0.30, 0.50),
           material_per_unit=(15, 40), waste_factor=0.10),
        Op("trapez", "Trapezblech verlegen", "m2", (0.15, 0.30), material_per_unit=(10, 30),
           waste_factor=0.08),
        Op("sandwich", "Sandwichpaneele verlegen", "m2", (0.20, 0.40),
           material_per_unit=(25, 50), waste_factor=0.08),
        Op("raender", "First-, Trauf- und Ortgangbleche (anteilig je m²)", "m2", (0.04, 0.08),
           material_per_unit=(3, 6)),
        _schneefang_op("bd_schneefang")])

# DE greenox 300-1,000 for a spot repair; AT study 180-300 for a few m².
FLACHDACH_REP = _job(
    "dach", "flachdach_reparatur", "Flachdach reparieren", "Stk", emergency_capable=True,
    setup_hours=(0.7, 1.3), setup_label_de="Anfahrt, Dachzugang und Brandschutz",
    de=(252, 1000),
    sources=[_s("https://greenox-group.de/flachdach-abdichten/", "punktuelle Reparatur "
                "300–1.000 €; neue Abdichtung auf Bestand 25–80 €/m²", "psch", "2026-12-29",
                "unknown", "DE"),
             _db("dachabdichtungen", "Ausbesserung einige m² 180–300, Stoß zur Hauswand 10 m "
                 "540–900 €")],
    note_keys=["folgeschaeden_dach", "flachdach_reparatur_wetter"],
    band_by_answer={"fr_art": {"blase": {"AT": None, "DE": None},
                               "anschluss": {"AT": None, "DE": (252, 1000)},
                               "gully": {"AT": None, "DE": (252, 1000)}}},
    guided_form=[
        _pick("fr_art", "Schaden", [("unbekannt", "Es tropft, Stelle noch unbekannt"),
                                    ("blase", "Blase oder Riss, Stelle sichtbar"),
                                    ("anschluss", "Anschluss an der Wand undicht"),
                                    ("gully", "Dachgully oder Entlüftung undicht")],
              "unbekannt",
              drops={"blase": ["suche"], "anschluss": ["suche", "flicken"],
                     "gully": ["suche", "flicken"]},
              adds={"anschluss": ["wandanschluss"], "gully": ["gully"]}),
        _num("fr_meter", "Länge des Wandanschlusses", "lfm", 4,
             ignored_if={"fr_art": ["unbekannt", "blase", "gully"]}),
        _pick("fr_belag", "Abdichtung", [("bitumen", "Bitumen"), ("folie", "Folie"),
                                         ("unbekannt", "Weiß ich nicht")], "bitumen",
              material_uplift={"folie": (0.20, 0.40)},
              material_uplift_ops={"folie": ["flicken", "wandanschluss"]}),
        _num("fr_flaeche", "Zusätzlich neu abzudichtende Fläche", "m2", 0),
        _num("fr_kies", "Kies oder Begrünung abräumen und zurücklegen", "m2", 0),
        _yes("fr_plane", "Schadstelle sofort mit Plane abdecken", "notabdichtung"),
        _zeit()],
    operations=[
        Op("kies", "Kies oder Substrat abräumen und zurücklegen", "m2", (0.2, 0.4),
           qty_from="fr_kies"),
        Op("suche", "Undichte Stelle suchen", "Stk", (1.0, 2.0)),
        Op("flicken", "Schadstelle öffnen, trocknen und abdichten", "Stk", (1.5, 3.0),
           material_per_unit=(30, 90)),
        Op("wandanschluss", "Wandanschluss neu abdichten", "lfm", (0.5, 0.9),
           material_per_unit=(10, 25), qty_from="fr_meter"),
        Op("gully", "Dachgully oder Entlüftung neu eindichten", "Stk", (2.0, 3.5),
           material_per_unit=(40, 130)),
        # dach.flachdach's sealing layer.
        Op("teilflaeche", "Teilfläche neu abdichten", "m2", (0.25, 0.45),
           material_per_unit=(14, 28), waste_factor=0.08, qty_from="fr_flaeche"),
        Op("notabdichtung", "Notabdichtung mit Plane", "Stk", (1.0, 2.0),
           material_per_unit=(20, 50))])

# DE Mauerabdeckung 20-40 (clean-invoice), AT Verblechungen 35-45 EUR/m.
VERBLECHUNG = _job(
    "dach", "verblechung", "Blechabdeckung montieren (Mauer, Attika, Ortgang, Kehle)", "lfm",
    segment=SPENGLER, setup_hours=(1.5, 3.0), typical_size=(8, 32), de=(17, 40),
    setup_label_de="Anfahrt, Aufmaß und Kanten in der Werkstatt",
    sources=[_sp("Mauerabdeckung 20–40 €/m mit Arbeit", "lfm"),
             _db("dachdeckerei", "Verblechungen 35–45 €/m", "lfm"),
             _db("spengler", "Brustblech 19–25, Ortgang 13–18, Wandanschluss 13–19 €/m", "lfm")],
    note_keys=["geruest_falls_noetig"],
    band_by_answer={"bv_teil": {k: {"AT": None, "DE": None}
                                for k in ("ortgang", "wandanschluss", "kehle")}},
    guided_form=[
        _menge("bv_laenge", "Länge", "lfm", 20),
        _pick("bv_teil", "Bauteil", [("mauer", "Mauer oder Attika"),
                                     ("ortgang", "Ortgang oder Brustblech"),
                                     ("wandanschluss", "Wandanschluss"),
                                     ("kehle", "Dachkehle, Ziegel aufnehmen und zurücklegen")],
              "mauer",
              uplift={"ortgang": (-0.20, -0.05), "wandanschluss": (0.10, 0.30)},
              uplift_ops={k: ["blech"] for k in ("ortgang", "wandanschluss")},
              material_uplift={"ortgang": (-0.35, -0.15)},
              material_uplift_ops={"ortgang": ["blech"]},
              drops={"kehle": ["blech"]}, adds={"kehle": ["kehle"]}),
        _pick("bv_breite", "Zuschnitt", [("bis33", "Bis 33 cm"), ("bis50", "33 bis 50 cm"),
                                         ("ueber50", "Über 50 cm")], "bis50",
              material_uplift={"bis33": (-0.30, -0.15), "ueber50": (0.30, 0.60)},
              material_uplift_ops={k: ["blech", "kehle"] for k in ("bis33", "ueber50")}),
        _blech("bv_material", ["blech", "kehle"]),
        _num("bv_ecken", "Ecken", "Stk", 0),
        _yes("bv_altes", "Altes Blech abnehmen und entsorgen", "altes_blech")],
    operations=[
        Op("altes_blech", "Altes Blech abnehmen und entsorgen", "lfm", (0.08, 0.15),
           debris_kg_per_unit=(2, 4), debris_type="metall"),
        Op("blech", "Haftstreifen und Blech montieren", "lfm", (0.18, 0.32),
           material_per_unit=(7, 15), waste_factor=0.10),
        Op("kehle", "Ziegel aufnehmen, Kehlblech montieren, Ziegel zurücklegen", "lfm",
           (0.40, 0.90), material_per_unit=(9, 20), waste_factor=0.10),
        Op("ecke", "Ecke löten oder falzen", "Stk", (0.3, 0.5), material_per_unit=(3, 8),
           qty_from="bv_ecken")])

# DE meister-job: Dachrinnenreparatur 150-600 flat; AT study 90-225.
RINNE_REP = _job(
    "dach", "rinne_reparatur", "Dachrinne reparieren", "Stk", segment=SPENGLER,
    setup_hours=(0.8, 1.4), setup_label_de="Anfahrt und Leiter stellen",
    de=(126, 600),
    sources=[_s(_MJ_D, "Dachrinne reparieren 150–600 € pauschal", "psch", "2026-09-02",
                "unknown", "DE"),
             _db("dachrinnen", "Reparatur 90–150, Loch 135–225, undicht 135–225 €")],
    band_by_answer={"rx_art": {"stueck": {"AT": None, "DE": (126, 600)}}},
    guided_form=[
        _menge("rx_stellen", "Anzahl der Schadstellen", "Stk", 1),
        _pick("rx_art", "Schaden", [("naht", "Naht undicht oder Loch"),
                                    ("haengt", "Rinne hängt durch"),
                                    ("fallrohr", "Fallrohr lose oder gebrochen"),
                                    ("stueck", "Ein Stück Rinne ist zerstört")], "naht",
              drops={k: ["dichten"] for k in ("haengt", "fallrohr", "stueck")},
              adds={"haengt": ["haken"], "fallrohr": ["fallrohr"], "stueck": ["stueck"]}),
        _num("rx_haken", "Rinnenhaken zum Richten oder Tauschen", "Stk", 3,
             ignored_if={"rx_art": ["naht", "fallrohr", "stueck"]}),
        _num("rx_meter", "Länge des neuen Rinnenstücks", "lfm", 2,
             ignored_if={"rx_art": ["naht", "haengt", "fallrohr"]}),
        _pick("rx_material", "Material", [("zink", "Titanzink oder Aluminium"),
                                          ("kupfer", "Kupfer"), ("kunststoff", "Kunststoff")],
              "zink", material_uplift={"kupfer": (1.00, 1.50), "kunststoff": (-0.35, -0.20)},
              material_uplift_ops={k: ["dichten", "haken", "fallrohr", "stueck"]
                                   for k in ("kupfer", "kunststoff")}),
        _num("rx_reinigen", "Rinne gleich mit reinigen", "lfm", 0),
        _zugang("rx_zugang")],
    operations=[
        Op("dichten", "Naht oder Loch löten bzw. abdichten", "Stk", (0.8, 1.6),
           material_per_unit=(8, 20)),
        Op("haken", "Rinnenhaken richten oder tauschen", "Stk", (0.30, 0.55),
           material_per_unit=(5, 12), qty_from="rx_haken"),
        Op("fallrohr", "Fallrohr befestigen oder Stück ersetzen", "Stk", (0.8, 1.4),
           material_per_unit=(10, 30)),
        Op("stueck", "Rinnenstück ersetzen", "lfm", (0.6, 1.0), material_per_unit=(18, 42),
           qty_from="rx_meter"),
        # dach.rinne_reinigen's line.
        Op("reinigen", "Rinne reinigen, Laub und Schlamm entsorgen", "lfm", (0.05, 0.08),
           qty_from="rx_reinigen"),
        _lift_op()])

# DE clean-invoice Dachstuhl 50-150; AT study Satteldach 65-120, Walmdach
# 120-160 EUR/m². Hours and wood are estimates.
DACHSTUHL = _job(
    "dach", "dachstuhl", "Dachstuhl erneuern oder verstärken", "m2",
    setup_hours=(6.0, 12.0), setup_label_de="Baustelle einrichten und Aufmaß",
    typical_size=(60, 200), de=(42, 150),
    sources=[_s("https://www.clean-invoice.com/wissen/allgemein/dachsanierung-kosten",
                "Dachstuhl erneuern 50–150 €/m²", "m2", "2026-03-16", "unknown", "DE"),
             _db("zimmerei", "Dachstuhl Satteldach 65–120, Walmdach 120–160 €/m²", "m2"),
             _s("https://www.schwaebisch-hall.de/kosten-und-kredit/kosten-sanieren-renovieren/"
                "dachsanierung-kosten.html", "BKI Q3/2026: Dachstuhl abbrechen 69 €/m²", "m2",
                "2026-09", "gross", "DE")],
    note_keys=["geruest_erforderlich", "ueberdachung_genehmigung"],
    band_by_answer={"ds_umfang": {"sparren": {"AT": None, "DE": None},
                                  "aufdoppeln": {"AT": None, "DE": None}},
                    "ds_form": {"walm": {"AT": None, "DE": (42, 150)}}},
    guided_form=[
        _menge("ds_flaeche", "Dachfläche", "m2", 130),
        _pick("ds_umfang", "Umfang", [("neu", "Ganzer Dachstuhl neu"),
                                      ("aufdoppeln", "Alle Sparren verstärken (aufdoppeln)"),
                                      ("sparren", "Einzelne Sparren oder Pfetten tauschen")],
              "neu", drops={"aufdoppeln": ["abbund"], "sparren": ["abbund"]},
              adds={"aufdoppeln": ["aufdoppeln"], "sparren": ["sparren"]}),
        _num("ds_sparren", "Anzahl der Sparren oder Pfetten", "Stk", 3,
             ignored_if={"ds_umfang": ["neu", "aufdoppeln"]}),
        _pick("ds_form", "Dachform", [("sattel", "Satteldach oder Pultdach"),
                                      ("walm", "Walmdach oder mit Gauben")], "sattel",
              ignored_if={"ds_umfang": ["sparren"]},
              uplift={"walm": (0.20, 0.40)}, uplift_ops={"walm": ["abbund", "aufdoppeln"]},
              material_uplift={"walm": (0.10, 0.20)},
              material_uplift_ops={"walm": ["abbund", "aufdoppeln"]}),
        _num("ds_abbruch", "Alten Dachstuhl abbrechen und entsorgen", "m2", 0),
        _num("ds_schalung", "Vollschalung", "m2", 0),
        _yes("ds_kran", "Kran für das Aufstellen", "kran"),
        _statik_q("ds_statik")],
    operations=[
        Op("abbruch", "Dachstuhl abbrechen und entsorgen", "m2", (0.30, 0.50),
           debris_kg_per_unit=(25, 40), debris_type="altholz_a4", qty_from="ds_abbruch"),
        Op("abbund", "Dachstuhl abbinden und aufstellen", "m2", (0.45, 0.85),
           material_per_unit=(20, 36), waste_factor=0.10),
        Op("aufdoppeln", "Sparren aufdoppeln", "m2", (0.20, 0.40), material_per_unit=(8, 16),
           waste_factor=0.10),
        Op("sparren", "Sparren oder Pfette tauschen", "Stk", (4.0, 8.0),
           material_per_unit=(40, 120), qty_from="ds_sparren"),
        Op("schalung", "Vollschalung 24 mm verlegen", "m2", (0.23, 0.27),
           material_per_unit=(19, 26), waste_factor=0.05, qty_from="ds_schalung"),
        # clean-invoice.com Dachgaube: crane 200-500 EUR.
        Op("kran", "Kran mit Fahrer", "psch", (0.0, 0.0), kind="other",
           fee_net={"AT": [200, 500], "DE": [200, 500]}, qty_from="once"),
        _statik_op()])

NOTABDECKUNG = _job(
    "dach", "notabdeckung", "Dach nach Sturm oder Hagel notdürftig abdecken", "m2",
    emergency_capable=True, setup_hours=(1.0, 2.0), typical_size=(5, 35),
    setup_label_de="Anfahrt und Dachzugang sichern",
    note_keys=["dach_nur_sicherung", "folgeschaeden_dach"],
    guided_form=[
        _menge("nt_flaeche", "Offene Dachfläche", "m2", 20),
        _yes("nt_fotos", "Fotos und kurzer Bericht für die Versicherung", "fotos"),
        _yes("nt_abnehmen", "Plane später wieder abnehmen", "abnehmen"),
        _zugang("nt_zugang"), _zeit()],
    operations=[
        Op("sichern", "Lose Teile entfernen und sichern", "psch", (1.0, 2.0), qty_from="once"),
        Op("plane", "Plane auflegen und mit Latten befestigen", "m2", (0.10, 0.20),
           material_per_unit=(3, 6), waste_factor=0.10),
        Op("fotos", "Schaden fotografieren und beschreiben", "psch", (0.3, 0.5),
           qty_from="once"),
        Op("abnehmen", "Plane wieder abnehmen", "m2", (0.04, 0.06), weekday_rate=True),
        _lift_op()])

# AT study: taking down 36 modules 1,350-2,250 = 38-63 EUR each. The
# electrician's lines carry the electrician's rate.
PV_AB_AUF = _job(
    "dach", "pv_ab_auf", "PV-Module für Dacharbeiten abbauen und wieder montieren", "Stk",
    setup_hours=(1.0, 2.0), typical_size=(8, 32), band_basis="per_unit",
    sources=[_db("dachdeckerei", "36 Module abbauen 1.350–2.250 €")],
    note_keys=["pv_umbau_zustand", "geruest_falls_noetig"],
    band_by_answer={"pa_umfang": {"ab": {"AT": None, "DE": None}}},
    guided_form=[
        _menge("pa_module", "Anzahl der Module", "Stk", 20),
        _pick("pa_umfang", "Umfang", [("beides", "Abbauen und wieder montieren"),
                                      ("ab", "Nur abbauen und lagern")], "beides",
              drops={"ab": ["auf", "start"]}),
        _pick("pa_elektriker", "Elektriker", [("wir", "Über uns"),
                                              ("kunde", "Vom Kunden beauftragt")], "wir",
              drops={"kunde": ["trennen", "start"]},
              note_if={"kunde": "pv_elektriker_bauseits"}),
        _num("pa_haken", "Neue Dachhaken", "Stk", 0)],
    operations=[
        Op("trennen", "Anlage freischalten und trennen", "psch", (1.0, 2.0), qty_from="once",
           rate_trade="elektrik"),
        Op("ab", "Module und Schienen abbauen und lagern", "Stk", (0.35, 0.60)),
        Op("haken", "Dachhaken liefern und setzen", "Stk", (0.15, 0.25),
           material_per_unit=(8, 18), qty_from="pa_haken"),
        Op("auf", "Schienen und Module wieder montieren", "Stk", (0.40, 0.70),
           material_per_unit=(3, 8)),
        Op("start", "Messung und Wiederinbetriebnahme", "psch", (2.0, 4.0), qty_from="once",
           rate_trade="elektrik")])

WINDBRETT = _job(
    "dach", "windbrett", "Windbretter oder Stirnbretter erneuern", "lfm",
    setup_hours=(1.0, 2.0), typical_size=(8, 32), 
    sources=[_db("dachdeckerei", "Windbretter 22,50–36 €/m", "lfm")],
    note_keys=["geruest_falls_noetig"],
    band_by_answer={"wb_material": {"faserzement": {"AT": None, "DE": None},
                                    "blech": {"AT": None, "DE": None}}},
    guided_form=[
        _menge("wb_laenge", "Länge", "lfm", 20),
        _pick("wb_material", "Material", [("holz", "Holz"), ("faserzement", "Faserzement"),
                                          ("blech", "Holz, mit Blech verkleidet")], "holz",
              material_uplift={"faserzement": (0.50, 0.90)},
              material_uplift_ops={"faserzement": ["brett"]}, adds={"blech": ["verkleidung"]}),
        _yes("wb_altes", "Altes Brett abnehmen und entsorgen", "altes_brett"),
        _num("wb_untersicht", "Dachuntersicht neu verschalen", "m2", 0),
        _yes("wb_streichen", "Brett vorher streichen", "streichen")],
    operations=[
        Op("altes_brett", "Altes Brett abnehmen und entsorgen", "lfm", (0.10, 0.20),
           debris_kg_per_unit=(3, 6), debris_type="altholz"),
        Op("streichen", "Brett zweimal streichen", "lfm", (0.10, 0.20),
           material_per_unit=(1, 3)),
        Op("brett", "Brett zuschneiden und montieren", "lfm", (0.15, 0.25),
           material_per_unit=(5, 10), waste_factor=0.10),
        # dach.verblechung's line.
        Op("verkleidung", "Blechverkleidung montieren", "lfm", (0.18, 0.32),
           material_per_unit=(7, 15), waste_factor=0.10),
        Op("untersicht", "Dachuntersicht mit Holz verschalen", "m2", (0.5, 0.9),
           material_per_unit=(18, 35), waste_factor=0.10, qty_from="wb_untersicht")])

JOBS = [TOR, TORANTRIEB, REPARATUR, FENSTERGITTER, HANDLAUF, STAHLTREPPE, ZAUN, FRANZ_BALKON,
        BALKON, GLASGELAENDER, STAHLTRAEGER, VORDACH_METALL,
        DACHFANG, KLEIN, RAUM, FAHRGERUEST, SCHUTZDACH, VERLAENGERUNG, UMBAU,
        KAMIN, BLECHDACH, FLACHDACH_REP, VERBLECHUNG, RINNE_REP, DACHSTUHL, NOTABDECKUNG,
        PV_AB_AUF, WINDBRETT]
# Shared tables must not be shared objects: the merge edits jobs in place.
# A line that only an answer adds is optional.
for _j in JOBS:
    _added = {k for q in _j.guided_form for v in q.adds.values() for k in v}
    _j.operations = [replace(o, optional=o.optional or o.key in _added) for o in _j.operations]
    _j.guided_form = [replace(q) for q in _j.guided_form]
    _j.note_keys = list(_j.note_keys)

SITE_VISIT = {"metallbau.stahltreppe", "metallbau.balkon", "metallbau.stahltraeger",
              "metallbau.tor", "metallbau.glasgelaender", "dach.dachstuhl", "dach.blechdach"}

# (condition, access) per job. Nothing here had a hidden condition uplift but
# the catching scaffold, which is geruest.standard with a layer more.
AXES = {j.key: ("none", "none") for j in JOBS}
AXES.update({"geruest.dachfang": ("umfeld", "none")})
AXES.update({k: ("none", "grundstueck") for k in ("metallbau.tor", "metallbau.zaun",
                                                  "metallbau.balkon")})
AXES.update({k: ("none", "gebaeude") for k in (
    "metallbau.handlauf", "metallbau.stahltreppe", "metallbau.glasgelaender",
    "metallbau.stahltraeger")})
AXES.update({k: ("none", "dach") for k in (
    "dach.kamin_verblechen", "dach.blechdach", "dach.verblechung", "dach.dachstuhl",
    "dach.pv_ab_auf")})
AXES["dach.flachdach_reparatur"] = ("none", "flachdach")
# vordach.montage's own axes, so the price is the same.
AXES["metallbau.vordach"] = ("umfeld", "hoehe")
WITH_HIDDEN_UPLIFT = {"geruest.dachfang", "metallbau.vordach"}


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    shared = {q.key for q in VORDACH.guided_form}
    clash = sorted(({q.key for j in JOBS for q in j.guided_form} - shared) & set(priced))
    assert not clash, f"audit_dach question keys priced by pricing.PRICING: {clash}"
