"""Boden & Fliesen in depth — 20 job types with guided forms.

Two Gewerbe share one directory group and they are priced apart here:
Fliesenleger (AT 42-62 EUR/h, DE 40-65) and Bodenleger (AT 38-58, DE 36-60).
Bands: Fliesen verlegen 35-60 EUR/m2, Großformat 55-100, Laminat verlegen
15-30, Parkett verklebt 30-60, Abschleifen 25-50.
(fixbuddy.at, daibau.at, fliesenlegung.de, my-hammer.at)

Three modelling decisions worth stating.

**The covering is not in the price.** Every published Verlegepreis in both
markets is labour plus Verlegematerial — Kleber, Fuge, Trittschall — and the
tiles or planks are chosen and often bought by the customer. So material here
is the consumables, the band is the Verlegepreis, and a note says so. Folding
in a guessed 30 EUR/m2 for tiles would double the quote and put every entry
outside its own band.

**Stairs are priced per step within a staircase, not per call-out.** Priced as a `total`
band it would validate at one step, which is a call-out price and roughly
double the per-step rate anyone quotes for a run of fourteen. It is per_unit
with a typical run of 3 to 16. Replacing a few broken tiles genuinely is a
call-out, and that one stays `total`.

**The substrate decides the job.** Screed moisture, an old adhesive bed,
underfloor heating and build-up height each change the work before anything is
laid, and three of the four are invisible from a photograph. They are the
questions, and eight of these job types need a site visit because of them.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q


def _noting(q, **note_if):
    """The same question with other notes on some answers.

    For jobs whose operations already contain what the shared note says is
    missing — a Spachtel position, an Abdichtung — so the question can keep
    its options and prices while the quote stops contradicting itself.
    """
    merged = {**q.note_if, **note_if}
    return replace(q, note_if={k: v for k, v in merged.items() if v})

G = "Boden & Fliesen"
S_FL, S_BO = "Fliesenleger", "Bodenleger"

# ── Sources (Wave C, fl-14, inn-09) ──────────────────────────────────────
#
# Until Wave C every Fliesen job cited the same three URLs and none of them
# served a figure: fixbuddy.at/was-kostet-fliesen-verlegen and daibau.at/
# baukostenrechner/fliesenlegerarbeiten answer 404, fliesenlegung.de is an
# affiliate page. The Boden jobs cited daibau.at/baukostenrechner/bodenbelaege,
# an index page with no price on it, and my-hammer.at, which answers 403. The
# pages in `sources.py` are the ones the catalogue review (catalogue/fliesen/
# jobs.md, catalogue/innenausbau/jobs.md) actually opened; each entry says
# what the page states, when, and whether it is net or gross.

# The single most valuable question in the group: it decides whether anything
# has to happen before the first plank or tile goes down.
Q_UNTERGRUND = Q("untergrund", "Untergrund", "choice", affects="variant",
                 options=[("estrich_neu", "Estrich, neu"),
                          ("estrich_alt", "Estrich, alt aber eben"),
                          ("fliesen_bestand", "Bestehende Fliesen"),
                          ("holzdielen", "Holzdielen"),
                          ("unbekannt", "Unbekannt")],
                 default="estrich_alt",
                 note_if={"estrich_neu": "restfeuchte_messung",
                          "fliesen_bestand": "aufbauhoehe",
                          "holzdielen": "untergrund_eben",
                          "unbekannt": "untergrund_eben"})
# A wall is not a floor, and neither is a staircase. `Q_UNTERGRUND` above lists
# floor build-ups — screed, floorboards — and it had been handed to the wall,
# mosaic, waterproofing and stair templates as well, so a tiler being asked
# what the *wall* was made of could choose "Estrich, neu" or "Holzdielen" and
# nothing else.
Q_UNTERGRUND_WAND = Q("untergrund", "Untergrund", "choice", affects="variant",
                      options=[("putz", "Putz oder Mauerwerk, tragfähig"),
                               ("gipskarton", "Gipskarton oder Gipsfaser"),
                               ("estrich", "Estrich oder Betonboden"),
                               ("fliesen_bestand", "Bestehende Fliesen"),
                               ("unbekannt", "Unbekannt")],
                      default="putz",
                      note_if={"gipskarton": "untergrund_tragfaehig",
                               "fliesen_bestand": "aufbauhoehe",
                               "unbekannt": "untergrund_tragfaehig"})
# Audit 2027: the job that lays wall tiles offered a screed as its substrate.
Q_UNTERGRUND_NUR_WAND = replace(
    Q_UNTERGRUND_WAND, options=[o for o in Q_UNTERGRUND_WAND.options if o[0] != "estrich"])
Q_UNTERGRUND_TREPPE = Q("untergrund", "Untergrund der Stufen", "choice",
                        affects="variant",
                        options=[("beton", "Betontreppe, roh"),
                                 ("estrich_stufen", "Stufen bereits ausgeglichen"),
                                 ("fliesen_bestand", "Bestehende Fliesen"),
                                 ("holz", "Holztreppe"),
                                 ("unbekannt", "Unbekannt")],
                        default="beton",
                        note_if={"fliesen_bestand": "aufbauhoehe",
                                 "holz": "untergrund_eben",
                                 "unbekannt": "untergrund_eben"})
# For the jobs that price a Spachtel- or Nivellier-position of their own:
# "Ausgleichsarbeiten sind nicht enthalten" sat directly under that line.
Q_UNTERGRUND_GESPACHTELT = _noting(Q_UNTERGRUND, holzdielen="ausgleich_teilweise",
                                   unbekannt="ausgleich_teilweise")
# Tiles on floorboards get an Entkopplungsmatte of their own (fl-07), so the
# floorboard answer no longer says "Ausgleich nicht enthalten" — it is the
# substrate work that answer now prices.
Q_UNTERGRUND_FLIESE = _noting(Q_UNTERGRUND, holzdielen="entkopplung_enthalten")
Q_UNTERGRUND_FLIESE_GESPACHTELT = _noting(Q_UNTERGRUND_GESPACHTELT,
                                          holzdielen="entkopplung_enthalten")
# Vinyl spachtelt only where the answer says the floor needs it (inn-03): the
# default "alt aber eben" carries no Spachtel position and says so; the three
# answers that price one say that only smaller unevenness is in it.
Q_UNTERGRUND_VINYL = _noting(Q_UNTERGRUND, estrich_alt="untergrund_eben",
                             fliesen_bestand="ausgleich_teilweise",
                             holzdielen="ausgleich_teilweise",
                             unbekannt="ausgleich_teilweise")
# The levelling job itself is the Ausgleich; it cannot exclude itself.
Q_UNTERGRUND_AUSGLEICH = _noting(Q_UNTERGRUND, holzdielen=None, unbekannt=None)
Q_FBH = Q("fussbodenheizung", "Fußbodenheizung vorhanden", "bool", affects="note",
          default=False, note_if={"True": "fbh_aufheizprotokoll"})
# Taking tiles off a heated floor is not laying onto one (fl-08): the
# Aufheizprotokoll is a laying document. What a heated floor changes here is
# the chiselling — slower, by hand, round the pipes — and that is priced.
Q_FBH_ABBRUCH = Q("fbh_rohre", "Fußbodenheizung im Boden", "bool", affects="variant",
                  default=False, note_if={"True": "fbh_rohre_schonend"})
# The removal jobs attach the asbestos note unless the building is newer than
# the country's limit (estimator.ASBEST_UNLESS_NEWER, ASBEST_JAHR_DE; fl-08).
Q_BAUJAHR = Q("baujahr", "Baujahr", "number", unit="Jahr", affects="note",
              help_de="In älteren Gebäuden kann der Kleber Asbest enthalten (Österreich: vor 1990, "
                      "Deutschland: Baubeginn bis Oktober 1993).")
# inn-16: sanding meets old varnish, not floor adhesive. The asbestos help
# line promised a note this job never prints; the lead note is what it gets.
Q_BAUJAHR_LACK = replace(Q_BAUJAHR,
                         help_de="Vor 1960 kann alter Lack Blei enthalten — dann kommt ein Hinweis ins Angebot.")
Q_VERLEGEART = Q("verlegeart", "Verlegeart", "choice", affects="variant",
                 options=[("gerade", "Gerade / im Verband"),
                          ("diagonal", "Diagonal"),
                          ("muster", "Muster, Fischgrät oder Bordüre")],
                 default="gerade",
                 note_if={"diagonal": "verschnitt_muster",
                          "muster": "verschnitt_muster"})
# fl-01 (Wave C): a bathroom floor now prices the Verbundabdichtung
# (operation `abdichtung`, which the answer adds: `adds`), and the operation
# carries the "ist enthalten" note, so the answer itself attaches none.
Q_RAUM = Q("raum", "Raum", "choice", affects="variant",
           options=[("wohnraum", "Wohnraum"), ("kueche", "Küche"),
                    ("bad", "Bad oder Dusche"), ("aussen", "Außenbereich")],
           default="wohnraum",
           note_if={"aussen": "frostsicher_aussen"})
# Audit 2027: "outdoors" on the indoor floor job laid a terrace without fall,
# sealing or drainage; `fliesen.terrasse` is the job for that.
Q_RAUM_BODEN = replace(Q_RAUM, options=[o for o in Q_RAUM.options if o[0] != "aussen"],
                       note_if={})
# The wall job asks how much of the wall is sealed instead (fl-02), and a wall
# job has no frost-proof outdoor build-up to offer.
Q_RAUM_WAND = Q("raum", "Raum", "choice", affects="variant",
                options=[("wohnraum", "Wohnraum"), ("kueche", "Küche"),
                         ("bad", "Bad oder Dusche")],
                default="wohnraum")
# Regrouting and resealing touch neither the Abdichtung nor a frost-proof
# build-up, so in those jobs the room only moves the hours.
Q_RAUM_FUGEN = _noting(Q_RAUM, aussen=None)
Q_TUEREN = Q("tueren_kuerzen", "Türblätter müssen gekürzt werden", "bool",
             affects="note", default=False, note_if={"True": "tuerblatt_kuerzen"})
# calc-09/E15: both answers used to print the same note, so the question
# changed nothing. Now it says who supplies the covering.
Q_BELAG_BAUSEITS = Q("belag_bauseits", "Belag wird beigestellt", "bool",
                     affects="note", default=True,
                     note_if={"True": "belag_beigestellt",
                              "False": "belag_nicht_enthalten"})

# Silikon per lfm (fl-06): the joint along the walls and round fittings is a
# position of its own in every published Angebot (skylinebau 8-18 EUR/lfm,
# clean-invoice 5-17 EUR/lfm), not part of a per-m² grouting line. Its length
# is the room's edge, 4 x sqrt(area) for a square room (`qty_from`); the pro
# corrects it on the line. Hours and material are those of
# `fliesen.silikonfugen` without taking the old joint out.
def _silikon():
    return Op("silikon", "Silikonfugen an Wand und Einbauten", "lfm", (0.05, 0.10),
              material_per_unit=(0.80, 1.60), waste_factor=0.10, qty_from="sqrt:4")


# Verbundabdichtung in the bathroom (fl-01/fl-02, REPORT 4.2): 0.30-0.50 h/m²
# plus 8-14 EUR/m². Material: PCI Lastogum 1.1-1.2 kg/m² for two coats at
# 57.95-75.55 EUR per 8 kg (testsieger price snapshot 27.07.2026, brutto) is
# 8-11 EUR/m², plus Dichtband. Lands at 25-45 EUR/m²: skylinebau 38-55 netto,
# trustlocal 20-40, clean-invoice 15-25.
def _abdichtung(hours=(0.30, 0.50), material=(8.00, 14.00), **kw):
    return Op("abdichtung", "Verbundabdichtung Nassbereich", "m2", hours,
              material_per_unit=material, waste_factor=0.08,
              note_keys=["abdichtung_nassbereich"], **kw)


# Entkopplungsmatte on floorboards (fl-07, REPORT 4.2): 0.10-0.15 h/m² plus
# 12-20 EUR/m². skylinebau prices the mat at 18-38 EUR/m² laid; this lands at
# about 26 at the default condition.
def _entkopplung():
    return Op("entkopplung", "Entkopplungsmatte verlegen", "m2", (0.10, 0.15),
              material_per_unit=(12.00, 20.00), waste_factor=0.05, optional=True)


# Sockelleisten per lfm (inn-06, REPORT 4.2): 0.06-0.10 h/lfm and 3-6 EUR/lfm,
# on 4 x sqrt(area). Sources disagree on fitting: daibau.at parkett gives
# Bodenleisten Montage 2.40-3.60 EUR/lfm, daibau.at laminatboden 8-16 EUR/lfm
# with the strip, aroundhome 5-7 EUR/lfm fitting plus 8-15 material. This
# lands at about 8 EUR/lfm with the strip.
def _leisten():
    return Op("leisten", "Sockelleisten montieren", "lfm", (0.06, 0.10),
              material_per_unit=(3.00, 6.00), waste_factor=0.08, qty_from="sqrt:4")


BODEN_DEEP = [
    # ── Fliesen: Abbruch ──────────────────────────────────────────────
    # inn-18: the `entsorgung` operations at 0 h, 0 EUR, 0 kg never produced a
    # line and a pro's rate for them did nothing; the disposal comes from the
    # debris on the removal operation. Removed.
    J(key="fliesen.entfernen_duennbett", trade="fliesen", group=G, segment=S_FL,
      label_de="Fliesen entfernen (Dünnbett)", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(6, 30),
      # Audit 2027: fixbuddy 25-42, skylinebau 18-32 and 22-48 net.
      market_band_at=(18, 42), market_band_de=(15, 32),
      confidence="medium",
      note_keys=["staub"],
      guided_form=[Q_BAUJAHR, Q_FBH_ABBRUCH],
      operations=[
          Op("abschlagen", "Fliesen abschlagen", "m2", (0.16, 0.27),
             debris_kg_per_unit=(20, 26)),
          Op("kleberreste", "Kleberreste abschleifen", "m2", (0.06, 0.11))]),

    # fl-05: the bed answer drives the work. "Dünnbett" drops the mortar-bed
    # position and its debris, so the job prices what `entfernen_duennbett`
    # prices for the same floor; "Dickbett" carries the +30-55 % it always
    # did; only "unbekannt" still says the bed may cost more. Band floor 35
    # (hausjournal 64 EUR/m² for a 15 m² Mörtelbett; skylinebau 22-48 netto
    # for both kinds).
    J(key="fliesen.entfernen_dickbett", trade="fliesen", group=G, segment=S_FL,
      label_de="Fliesen entfernen (Dickbett, Altbau)", unit="m2",
      setup_hours=(1.2, 2.2), typical_size=(6, 25),
      market_band_at=(35, 55), market_band_de=(35, 58),
      confidence="medium",
      note_keys=["staub"],
      guided_form=[
          Q("bett", "Verlegeart des Bestands", "choice", affects="variant",
            options=[("duennbett", "Dünnbett, Kleber sichtbar"),
                     ("dickbett", "Dickbett, Mörtelbett 15-40 mm"),
                     ("unbekannt", "Unbekannt")],
            default="unbekannt", note_if={"unbekannt": "dickbett_staerke",
                                          "dickbett": "dickbett_staerke"},
            help_de="An einer Fliesenkante ablesbar: dünner Kleber oder mehrere Zentimeter Mörtel."),
          Q_BAUJAHR, Q_FBH_ABBRUCH],
      operations=[
          # The tile and its adhesive: the same coefficients as the Dünnbett job.
          Op("abschlagen", "Fliesen abschlagen", "m2", (0.16, 0.27),
             debris_kg_per_unit=(20, 26)),
          # 15-40 mm cement bed. Breaker work, not chisel work. Together with
          # the line above this is the 0.34-0.58 h/m² and 45-75 kg/m² the job
          # always priced.
          Op("moertelbett", "Mörtelbett abstemmen", "m2", (0.18, 0.31),
             debris_kg_per_unit=(25, 49)),
          Op("untergrund", "Untergrund nacharbeiten", "m2", (0.08, 0.16))]),

    # ── Fliesen: Verlegen ─────────────────────────────────────────────
    J(key="fliesen.verlegen_boden", trade="fliesen", group=G, segment=S_FL,
      label_de="Bodenfliesen verlegen", unit="m2",
      setup_hours=(1.2, 2.0), typical_size=(8, 40),
      market_band_at=(35, 60), market_band_de=(35, 65),
      # fl-14: "high" rested on three sources that serve no figure.
      confidence="medium",
      note_keys=["untergrund_eben"],
      guided_form=[Q_UNTERGRUND_FLIESE, Q_VERLEGEART, Q_RAUM_BODEN, Q_FBH, Q_TUEREN,
                   Q_BELAG_BAUSEITS],
      operations=[
          Op("grundierung", "Grundierung", "m2", (0.03, 0.05)),
          Op("verlegen", "Fliesen verlegen", "m2", (0.35, 0.55)),
          # Grouting alone: fixbuddy Verfugen 8-15 EUR/m².
          Op("verfugen", "Verfugen", "m2", (0.10, 0.18)),
          _silikon(),
          Op("kleber", "Kleber und Fugenmasse", "m2", (0, 0), kind="material",
             material_per_unit=(4.50, 8.00), waste_factor=0.05),
          _abdichtung(optional=True),
          _entkopplung()]),

    # fl-02: the whole-wall Verbundabdichtung was priced on every wall,
    # kitchen splashback included. It is now the area the customer gives
    # ("davon abzudichten"), 0 by default: 0.25-0.40 h/m² plus 8-12 EUR/m²
    # (REPORT 4.2). Without it the default is the toom figure, 52.94 net.
    # fl-06: Kantenprofil and Bohrungen are positions of their own, sized by
    # their own answers; labour only, from skylinebau (8-22 EUR/lfm,
    # 12-35 EUR/Stk) at the Fliesen mid rate.
    J(key="fliesen.verlegen_wand", trade="fliesen", group=G, segment=S_FL,
      label_de="Wandfliesen verlegen", unit="m2",
      setup_hours=(1.2, 2.0), typical_size=(8, 30),
      market_band_at=(40, 70), market_band_de=(40, 75),
      confidence="medium",
      note_keys=[],
      note_rules=[{"if": {"raum": ["bad"], "abdichtung_m2": [0]},
                   "note": "abdichtung_wand_fehlt"}],
      guided_form=[Q_UNTERGRUND_NUR_WAND, Q_VERLEGEART, Q_RAUM_WAND,
                   Q("abdichtung_m2", "Davon abzudichten (Spritzwasserbereich)", "number",
                     unit="m2", affects="variant", default=0),
                   Q("kantenprofil_lfm", "Kantenprofile an Außenecken", "number",
                     unit="lfm", affects="variant", default=0),
                   Q("bohrungen", "Bohrungen und Ausschnitte", "number",
                     unit="Stk", affects="variant", default=0),
                   Q_BELAG_BAUSEITS],
      operations=[
          Op("verlegen", "Wandfliesen verlegen", "m2", (0.40, 0.62)),
          Op("verfugen", "Verfugen", "m2", (0.10, 0.18)),
          _silikon(),
          Op("kleber", "Kleber und Fugenmasse", "m2", (0, 0), kind="material",
             material_per_unit=(4.50, 8.00), waste_factor=0.05),
          _abdichtung(hours=(0.25, 0.40), material=(8.00, 12.00),
                      qty_from="abdichtung_m2"),
          Op("kantenprofil", "Kantenprofil setzen", "lfm", (0.13, 0.36),
             qty_from="kantenprofil_lfm"),
          Op("bohrungen", "Bohrung oder Ausschnitt", "Stk", (0.20, 0.55),
             qty_from="bohrungen")]),

    J(key="fliesen.grossformat", hours_factor={"DE": 0.82},  # DE fitted to German sources, see de_bands.py
      trade="fliesen", group=G, segment=S_FL,
      label_de="Großformatfliesen verlegen (ab 60x120)", unit="m2",
      setup_hours=(1.5, 2.5), typical_size=(10, 45),
      market_band_at=(55, 100), market_band_de=(55, 110),
      confidence="medium",
      # Two people, a levelling system and the buttering-floating method. It is
      # the same trade doing a materially different job, and quoting it at the
      # 30x60 rate is how a tiler loses a day.
      note_keys=["ausgleich_teilweise", "grossformat_zweiter_mann"],
      note_rules=[{"if": {"wand_boden": ["wand"], "raum_wand": ["bad"],
                          "abdichtung_wand_m2": [0]}, "note": "abdichtung_wand_fehlt"}],
      guided_form=[
          Q("format", "Format", "choice", affects="variant",
            options=[("60x120", "60 x 120"), ("100x100", "100 x 100"),
                     ("120x240", "120 x 240 oder größer")],
            default="60x120", note_if={"120x240": "grossformat_xxl"}),
          # A wall in large format needs supports and a Saugheber at height.
          Q("wand_boden", "Fläche", "choice", affects="variant",
            options=[("boden", "Boden"), ("wand", "Wand")], default="boden"),
          # Audit 2027: a wall has no floorboards under it, and only the part
          # that gets wet is sealed. The floor keeps its whole area.
          replace(Q_UNTERGRUND_FLIESE_GESPACHTELT, ignored_if={"wand_boden": ["wand"]}),
          replace(Q_RAUM, ignored_if={"wand_boden": ["wand"]}),
          Q("raum_wand", "Raum (Wand)", "choice", affects="variant",
            options=list(Q_RAUM_WAND.options), default="wohnraum",
            uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20)},
            ignored_if={"wand_boden": ["boden"]}),
          Q("abdichtung_wand_m2", "Davon abzudichten (Spritzwasserbereich)", "number",
            unit="m2", affects="variant", default=0, ignored_if={"wand_boden": ["boden"]}),
          replace(Q_FBH, ignored_if={"wand_boden": ["wand"]}), Q_BELAG_BAUSEITS],
      operations=[
          Op("nivellieren", "Untergrund prüfen und nivellieren", "m2", (0.10, 0.18),
             material_per_unit=(2.00, 4.50)),
          Op("grundierung", "Grundierung", "m2", (0.03, 0.05)),
          Op("verlegen", "Verlegen im Kombiverfahren mit Nivelliersystem", "m2",
             (0.55, 0.90)),
          Op("verfugen", "Verfugen", "m2", (0.10, 0.18)),
          _silikon(),
          Op("kleber", "Fließbettkleber, Fuge, Nivellierkeile", "m2", (0, 0),
             kind="material", material_per_unit=(7.00, 12.00), waste_factor=0.08),
          _abdichtung(optional=True),
          replace(_abdichtung(hours=(0.25, 0.40), material=(8.00, 12.00),
                              qty_from="abdichtung_wand_m2"),
                  key="abdichtung_wand", label_de="Verbundabdichtung Spritzwasserbereich"),
          _entkopplung()]),

    J(key="fliesen.mosaik", hours_factor={"DE": 0.78},  # DE fitted to German sources, see de_bands.py
      trade="fliesen", group=G, segment=S_FL,
      label_de="Mosaik verlegen", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(2, 12),
      market_band_at=(70, 140), market_band_de=(70, 150),
      confidence="low",
      note_keys=[],
      guided_form=[Q_UNTERGRUND_WAND, Q_RAUM,
                   # Epoxy grout, common in shower mosaics: skylinebau +22-45
                   # EUR/m². A line of its own (audit 2027): as a share of
                   # all labour and adhesive it came to more than the page's
                   # top. Mosaic has the most joint per m², so it sits near 45.
                   Q("fuge", "Fugenmaterial", "choice", affects="variant",
                     options=[("zement", "Zementfuge"), ("epoxid", "Epoxidharzfuge")],
                     default="zement", adds={"epoxid": ["epoxid"]}),
                   Q_BELAG_BAUSEITS],
      operations=[
          Op("grundierung", "Grundierung", "m2", (0.04, 0.07)),
          # Net-mounted sheets, not loose tesserae — the coefficient for
          # individual pieces put this 4 percent over its own band ceiling.
          Op("verlegen", "Mosaik ansetzen und verlegen", "m2", (0.90, 1.60)),
          # Far more joint per m2 than any other format, and it is the part
          # that takes the time rather than the placing. Mosaic is often a
          # niche or a strip, so its silicone stays in this line rather than
          # on a room-edge estimate.
          Op("verfugen", "Verfugen und Silikon", "m2", (0.22, 0.40)),
          Op("kleber", "Kleber und Fugenmasse", "m2", (0, 0), kind="material",
             material_per_unit=(6.00, 12.00), waste_factor=0.08),
          Op("epoxid", "Mehraufwand Epoxidharzfuge", "m2", (0.32, 0.48),
             material_per_unit=(14.00, 22.00), optional=True),
          _abdichtung(optional=True)]),

    # fl-10: shape is the biggest driver (hausjournal 2021: a curved stair cost
    # 3.7x a straight one), and the default was priced as the hard case. Base
    # 0.80-1.40 h per step all-in for a straight stair (review); trustlocal
    # Treppe 90-150 EUR/m², about 45-80 EUR/Stufe. Riser as its own position.
    # confidence stays "low": the stair figures were not re-opened.
    #
    # Audit 2027: the band took trustlocal's 90-150 EUR per m² as a price per
    # step. A step is about 0.5 m²: 38-75 EUR in Germany, where the job now
    # lands at about 66. No Austrian page was opened, so Austria shows no range.
    J(key="fliesen.treppe", trade="fliesen", group=G, segment=S_FL,
      hours_factor={"DE": 0.72},
      label_de="Treppe fliesen", unit="Stufe",
      setup_hours=(1.0, 1.8), typical_size=(3, 16),
      # per_unit, not total. Priced as a total band it would validate at one
      # step — a call-out price, roughly double the per-step rate anyone quotes
      # for a run of fourteen.
      market_band_at=None, market_band_de=(37.8, 75), offer_without_band=["AT"],
      confidence="low",
      note_keys=["treppe_aufmass"],
      guided_form=[
          Q("stufen", "Anzahl Stufen", "number", unit="Stufe", affects="qty", default=14),
          Q("treppenform", "Treppenform", "choice", affects="variant",
            options=[("gerade", "Gerade"), ("viertel", "Viertelgewendelt"),
                     ("gewendelt", "Halb- oder ganz gewendelt")],
            default="gerade"),
          Q("setzstufe", "Mit Setzstufe", "bool", affects="variant", default=True),
          Q_UNTERGRUND_TREPPE, Q_BELAG_BAUSEITS],
      operations=[
          Op("tritt", "Trittstufe zuschneiden und setzen", "Stufe", (0.45, 0.80)),
          Op("setz", "Setzstufe zuschneiden und setzen", "Stufe", (0.20, 0.35)),
          Op("verfugen", "Verfugen und Silikon", "Stufe", (0.15, 0.25)),
          Op("mat", "Kleber, Fuge, Kantenprofil", "Stufe", (0, 0), kind="material",
             material_per_unit=(8.00, 18.00), waste_factor=0.08)]),

    # fl-03: the bonded bed: Drainmörtel at a 4-5 cm bed is 64-80 kg/m² (Sopro
    # 16 kg/m² per cm); at Baumit 12.65 / PCI 19.85 EUR per 25 kg (brutto) that
    # is 27-53 EUR/m² net retail, 11-27 here at trade prices. No fall: a
    # Gefälleestrich at 0.25-0.40 h/m² plus 8-14 EUR/m² (review).
    #
    # Audit 2027. Pedestals and a chippings bed are built without mortar, slurry
    # or grout, so each answer now drops those lines and brings its own:
    #   Stelzlager: skylinebau 85-150 EUR/m² net (Wien), lands near 95.
    #   Splittbett: no page; 0.20-0.35 h and 6-12 EUR/m² are an estimate.
    # fixbuddy's terrace (40-130 EUR/m² without tiles) leaves the sealing out.
    # It was promised here by a note and not priced. It is asked now, and
    # priced at the coefficients of the balcony job (clean-invoice).
    J(key="fliesen.terrasse", trade="fliesen", group=G, segment=S_FL,
      label_de="Terrasse fliesen (frostsicher)", unit="m2",
      setup_hours=(2.0, 3.5), typical_size=(10, 35),
      market_band_at=(40, 130), market_band_de=None, offer_without_band=["DE"],
      band_by_answer={"aufbau": {"stelzlager": {"AT": (85, 150), "DE": None}}},
      confidence="low",
      note_keys=["witterung"],
      note_rules=[{"if": {"aufbau": ["stelzlager"]}, "note": "stelzlager_gefaelle"}],
      guided_form=[
          Q("aufbau", "Aufbau", "choice", affects="variant",
            options=[("drainmoertel", "Drainmörtel, gebunden"),
                     ("stelzlager", "Stelzlager, lose"),
                     ("splitt", "Splittbett")],
            default="drainmoertel",
            drops={"stelzlager": ["verlegen", "verfugen", "mat", "drainmoertel", "abdichten"],
                   "splitt": ["verfugen", "mat", "drainmoertel", "abdichten"]},
            adds={"stelzlager": ["stelzlager"], "splitt": ["splittbett"]}),
          Q("te_abdichtung", "Abdichtung unter dem Belag", "choice", affects="variant",
            options=[("vorhanden", "Vorhanden oder nicht nötig (Terrasse am Erdreich)"),
                     ("neu", "Neu herstellen")],
            default="vorhanden", adds={"neu": ["abdichtung_neu"]},
            note_if={"vorhanden": "terrasse_abdichtung_bestand",
                     "neu": "terrasse_abdichtung"}),
          # "Gefälle vorausgesetzt" only when the customer says there is one;
          # "nein" prices the Gefälleestrich instead of assuming it. Pedestals
          # are levelled by their own height; the fall is in the layer below.
          Q("gefaelle_vorhanden", "Gefälle vorhanden", "bool", affects="variant",
            default=True, note_if={"True": "gefaelle"},
            ignored_if={"aufbau": ["stelzlager"]}),
          # No `Q_UNTERGRUND` here. `aufbau` above already asks what the
          # terrace is built on.
          Q_BELAG_BAUSEITS],
      operations=[
          Op("pruefen", "Untergrund und Gefälle prüfen", "m2", (0.08, 0.15)),
          Op("gefaelle", "Gefälleestrich herstellen", "m2", (0.25, 0.40),
             material_per_unit=(8.00, 14.00), waste_factor=0.08, optional=True),
          Op("abdichtung_neu", "Abdichtung mit Anschlüssen herstellen", "m2", (0.50, 0.80),
             material_per_unit=(15.00, 30.00), waste_factor=0.08, optional=True),
          Op("abdichten", "Drainagematte verlegen", "m2", (0.06, 0.12),
             material_per_unit=(5.00, 10.00), waste_factor=0.05),
          Op("stelzlager", "Stelzlager setzen, Platten verlegen und ausrichten", "m2",
             (0.85, 1.35), material_per_unit=(12.00, 24.00), optional=True),
          Op("splittbett", "Splittbett herstellen und abziehen", "m2", (0.20, 0.35),
             material_per_unit=(6.00, 12.00), waste_factor=0.05, optional=True),
          Op("verlegen", "Frostsicher verlegen", "m2", (0.45, 0.75)),
          Op("verfugen", "Verfugen, Randfugen elastisch", "m2", (0.12, 0.22)),
          Op("drainmoertel", "Drainmörtel, Bettung 4-5 cm", "m2", (0, 0), kind="material",
             material_per_unit=(11.00, 27.00), waste_factor=0.08),
          Op("mat", "Fuge und Haftschlämme", "m2", (0, 0), kind="material",
             material_per_unit=(9.00, 18.00), waste_factor=0.08)]),

    # ── Fliesen: Reparatur und Wartung ────────────────────────────────
    # fl-11: the class codes were DIN 18534's (W1-I to W3-I) on Austrian
    # quotes too, where ÖNORM B 3407 counts W1-W6 and a tiled level shower is
    # W4 (fliesenverband.at Technische Auskunft Verbundabdichtung, 2017). The
    # answers now name the use, and the note names each country's norm.
    # Dichtband per lfm along the joints: 2.5 x sqrt(area) (review), at the
    # same money as before at the typical 11 m² (skylinebau 12-28 EUR/lfm).
    J(key="fliesen.abdichtung", trade="fliesen", group=G, segment=S_FL,
      label_de="Verbundabdichtung Nassbereich", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(4, 18),
      market_band_at=(22, 45), market_band_de=(22, 48),
      confidence="medium",
      # ÖNORM B 3407 / DIN 18534. The one line a bathroom quote cannot omit
      # and the one most often left out to win the job.
      note_keys=["abdichtung_nassbereich", "belag_folgt"],
      guided_form=[
          Q("beanspruchung", "Beanspruchungsklasse", "choice", affects="variant",
            options=[("w1", "Wand im Spritzwasserbereich"),
                     ("w2", "Bodengleiche Dusche"),
                     ("w3", "Öffentlich, gewerblich oder Dampfbad")],
            default="w2"),
          Q_UNTERGRUND_WAND],
      operations=[
          Op("vorbereiten", "Untergrund vorbereiten und grundieren", "m2", (0.05, 0.09)),
          Op("dichtband", "Dichtbänder, Ecken und Manschetten", "lfm", (0.10, 0.20),
             material_per_unit=(3.30, 6.60), qty_from="sqrt:2.5"),
          Op("abdichten", "Abdichtung, zwei Lagen", "m2", (0.15, 0.28)),
          Op("mat", "Abdichtungsmasse und Grundierung", "m2", (0, 0), kind="material",
             material_per_unit=(4.00, 8.00), waste_factor=0.08)]),

    # fl-04: joint length per m² is the driver (about 13 lfm/m² at 15x15,
    # 5 at 30x60), so the format is asked; "nur Silikon" is a different job
    # (`fliesen.silikonfugen`, per lfm) and is no longer an answer here.
    # Band AT 25-60 (skylinebau 25-55), DE 30-70 (meister-job 30-116).
    # Audit 2027: meister-job's 10 m² example is 45 to cut out, 13 to grout and
    # 1.80 for material, net, so the German hours are 1.3 times as long.
    J(key="fliesen.fugen_sanieren", trade="fliesen", group=G, segment=S_FL,
      hours_factor={"DE": 1.30},
      label_de="Fugen erneuern", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(4, 20),
      market_band_at=(25, 60), market_band_de=(30, 70),
      confidence="low",
      note_keys=["staub", "fugenfarbe_abweichung"],
      guided_form=[
          Q("umfang", "Umfang", "choice", affects="variant",
            options=[("teilweise", "Schadhafte Fugen"),
                     ("komplett", "Alle Fugen ausfräsen")],
            default="komplett"),
          Q("fliesenformat", "Fliesenformat", "choice", affects="variant",
            options=[("klein", "Klein, bis 15 x 15"),
                     ("mittel", "Mittel, 20 x 20 bis 30 x 30"),
                     ("gross", "Groß, ab 30 x 60")],
            default="mittel"),
          Q_RAUM_FUGEN],
      operations=[
          Op("ausfraesen", "Fugen ausfräsen", "m2", (0.15, 0.30),
             debris_kg_per_unit=(1.5, 3.5)),
          Op("reinigen", "Reinigen und entstauben", "m2", (0.06, 0.12)),
          Op("verfugen", "Neu verfugen", "m2", (0.10, 0.18)),
          Op("mat", "Fugenmasse und Silikon", "m2", (0, 0), kind="material",
             material_per_unit=(2.00, 4.00), waste_factor=0.08)]),

    # fl-12: 4 lfm came to 86 EUR net, under the 120-250 EUR (brutto)
    # Mindestpauschale meister-job reports. Setup 0.75-0.95 h puts 4 lfm at
    # about 102 net = 121 brutto, inside it, and keeps 12 lfm at about
    # 17.9 EUR/lfm, inside skylinebau's 8-18 netto. (The review's 0.8-1.0 h
    # lands 12 lfm at 18.2, over the AT ceiling.) Mould now costs:
    # fungicide pre-treatment +10-20 % labour, +30 % material (review).
    J(key="fliesen.silikonfugen", trade="fliesen", group=G, segment=S_FL,
      messy=False,
      label_de="Silikonfugen erneuern", unit="lfm",
      setup_hours=(0.75, 0.95), typical_size=(4, 20),
      market_band_at=(8, 18), market_band_de=(8, 20),
      confidence="medium",
      # The recurring maintenance job of the trade: a wet-room silicone joint
      # is a wear part with a 3-5 year life, not a defect.
      note_keys=["silikon_wartungsfuge"],
      guided_form=[
          Q("laenge", "Fugenlänge", "number", unit="lfm", affects="qty", default=8),
          Q("schimmel", "Schimmel in der Fuge", "bool", affects="variant",
            default=False, note_if={"True": "schimmel_ursache_extra"}),
          Q_RAUM_FUGEN],
      operations=[
          Op("entfernen", "Altfuge entfernen", "lfm", (0.06, 0.12)),
          Op("reinigen", "Reinigen und entfetten", "lfm", (0.03, 0.06)),
          Op("ziehen", "Neue Silikonfuge ziehen", "lfm", (0.05, 0.10)),
          Op("mat", "Sanitärsilikon und Vorlegeband", "lfm", (0, 0), kind="material",
             material_per_unit=(0.80, 1.60), waste_factor=0.10)]),

    # fl-09: the tile is a line of its own that "Ersatzfliesen vorhanden"
    # drops; 0.5 h of the per-tile time is getting the tools out, so it sits
    # in setup and each further tile costs 0.4-0.8 h; the adhesive has to set
    # before grouting, so a second visit is priced unless a rapid-set
    # adhesive does it in one (review). herold.at: 100-200 EUR in total.
    J(key="fliesen.einzelne_ersetzen", trade="fliesen", group=G, segment=S_FL,
      messy=False,
      label_de="Einzelne Fliesen ersetzen", unit="Stk",
      setup_hours=(0.9, 1.2), typical_size=(1, 4), band_basis="total",
      # Genuinely a call-out: one to four tiles, where the travel and setup are
      # most of the price. This is the case a `total` band describes correctly.
      market_band_at=(60, 180), market_band_de=(60, 190),
      confidence="low",
      note_keys=[],
      guided_form=[
          Q("anzahl", "Anzahl Fliesen", "number", unit="Stk", affects="qty", default=1),
          Q("ersatz_vorhanden", "Ersatzfliesen vorhanden", "bool", affects="variant",
            default=False, note_if={"False": "fliesen_ersatz_farbton"}),
          Q("termine", "Verfugen", "choice", affects="variant",
            options=[("zweiter_termin", "Am zweiten Termin"),
                     ("schnellkleber", "Am selben Tag, mit Schnellkleber")],
            default="zweiter_termin"),
          Q_BAUJAHR],
      operations=[
          Op("entfernen", "Fliese und Kleberbett entfernen", "Stk", (0.15, 0.30),
             debris_kg_per_unit=(3, 6)),
          Op("untergrund", "Untergrund vorbereiten", "Stk", (0.10, 0.20)),
          Op("setzen", "Neue Fliese setzen und verfugen", "Stk", (0.15, 0.30)),
          Op("zweiter_termin", "Zweiter Termin zum Verfugen", "psch", (0.5, 0.8),
             qty_from="once"),
          Op("fliese", "Ersatzfliese", "Stk", (0, 0), kind="material",
             material_per_unit=(6.00, 20.00), waste_factor=0.10),
          Op("mat", "Kleber und Fuge", "Stk", (0, 0), kind="material",
             material_per_unit=(2.00, 4.00), waste_factor=0.10)]),

    # fl-15: 0.07-0.12 h/lfm for skirting cut from the tile (review), and a
    # Fertigsockel the pro supplies is a priced line. DE band 7-16 (review);
    # AT 9-20 (fixbuddy 8-15, skylinebau 14-32 netto).
    J(key="fliesen.sockelleisten", trade="fliesen", group=G, segment=S_FL,
      label_de="Fliesensockel setzen", unit="lfm",
      setup_hours=(0.6, 1.2), typical_size=(8, 40),
      market_band_at=(9, 20), market_band_de=(7, 16),
      confidence="low",
      note_keys=[],
      guided_form=[
          Q("laenge", "Länge", "number", unit="lfm", affects="qty", default=20),
          replace(Q_BELAG_BAUSEITS, adds={"False": ["fertigsockel"]},
                  note_if={"True": "belag_beigestellt", "False": "belag_enthalten"})],
      operations=[
          Op("zuschnitt", "Zuschnitt und Ansetzen", "lfm", (0.07, 0.12)),
          Op("verfugen", "Verfugen und Silikon", "lfm", (0.04, 0.08)),
          # 3-10 EUR/lfm (review), added when the firm supplies it. Audit 2027:
          # the answer "Fertigsockel" used to add it even when the customer
          # had it already, and a firm supplying cut skirting got no line.
          Op("fertigsockel", "Sockelfliesen bzw. Fertigsockel liefern", "lfm", (0, 0), kind="material",
             material_per_unit=(3.00, 10.00), waste_factor=0.08, optional=True),
          Op("mat", "Kleber, Fuge, Silikon", "lfm", (0, 0), kind="material",
             material_per_unit=(1.20, 2.50), waste_factor=0.08)]),

    # ── Boden ─────────────────────────────────────────────────────────
    # inn-04: the form changed nothing. Click laminate (the default) now has
    # no Kleberreste position, and the glued coverings add it and their time:
    # hausjournal gives loose 2-5, glued 10-15, Kleberreste 5-15 and disposal
    # 3-9 EUR/m². The review's relative spread (laminate -20-35 % against
    # carpet, PVC +10-25 %, glued parquet +60-100 %) is restated against
    # laminate as the base. Leisten per lfm (inn-06).
    J(key="boden.belag_entfernen", trade="boden", group=G, segment=S_BO,
      label_de="Alten Bodenbelag entfernen", unit="m2",
      setup_hours=(0.6, 1.2), typical_size=(15, 60),
      market_band_at=(6, 16), market_band_de=(6, 18),
      confidence="medium",
      note_keys=["staub"],
      guided_form=[
          Q("belagsart", "Bisheriger Belag", "choice", affects="variant",
            options=[("laminat_klick", "Laminat, schwimmend"),
                     ("teppich_geklebt", "Teppich, geklebt"),
                     ("pvc_geklebt", "PVC oder Linoleum, geklebt"),
                     ("parkett_geklebt", "Parkett, geklebt")],
            default="laminat_klick"),
          Q_BAUJAHR],
      operations=[
          Op("entfernen", "Belag aufnehmen", "m2", (0.04, 0.10),
             debris_kg_per_unit=(3, 8), debris_type="sperrmuell"),
          Op("kleberreste", "Kleberreste entfernen", "m2", (0.04, 0.09), optional=True),
          Op("leisten", "Sockelleisten demontieren", "lfm", (0.03, 0.07),
             qty_from="sqrt:4")]),

    # inn-17: "bis 5 mm" was timed at the 5-10 mm level. 0.06-0.12 h/m²
    # gives about 19 EUR/m² (daibau: 3 mm 10-20, 5-10 mm 20-36 incl.
    # material); the material checks out (Baumit Nivello Quattro 25 kg
    # 19.79 EUR brutto, hornbach.at).
    J(key="boden.ausgleich", trade="boden", group=G, segment=S_BO,
      label_de="Untergrund spachteln und ausgleichen", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(15, 60),
      market_band_at=(12, 28), market_band_de=(12, 30),
      confidence="medium",
      note_keys=["ausgleich_trocknung"],
      guided_form=[
          Q("hoehe", "Ausgleichshöhe", "choice", affects="variant",
            options=[("bis_5", "Bis 5 mm"), ("bis_15", "5 bis 15 mm"),
                     ("ueber_15", "Über 15 mm")],
            default="bis_5", note_if={"ueber_15": "aufbauhoehe"}),
          Q_UNTERGRUND_AUSGLEICH, Q_FBH],
      operations=[
          Op("grundierung", "Grundierung", "m2", (0.03, 0.06),
             material_per_unit=(1.00, 2.00)),
          Op("ausgleichen", "Ausgleichsmasse auftragen", "m2", (0.06, 0.12),
             material_per_unit=(5.00, 11.00), waste_factor=0.08)]),

    J(key="boden.laminat", trade="boden", group=G, segment=S_BO,
      label_de="Laminat verlegen", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(15, 60),
      market_band_at=(15, 30), market_band_de=(15, 32),
      confidence="medium",
      note_keys=["untergrund_eben", "dehnungsfuge"],
      guided_form=[Q_UNTERGRUND, Q_VERLEGEART, Q_FBH, Q_TUEREN,
                   Q_BELAG_BAUSEITS],
      operations=[
          Op("unterlage", "Trittschalldämmung verlegen", "m2", (0.03, 0.06),
             material_per_unit=(2.00, 4.00)),
          Op("verlegen", "Laminat verlegen", "m2", (0.14, 0.24)),
          _leisten()]),

    # inn-03: the Spachtel position was priced on every floor while the
    # default substrate is "alt aber eben". It is priced only for the answers
    # that need it; Klick-Vinyl lands near 23 EUR/m² (daibau Wien 10.80-18
    # laying, aroundhome Klick 12-25, plus Sockelleisten).
    J(key="boden.vinyl", trade="boden", group=G, segment=S_BO,
      label_de="Vinyl oder Designbelag verlegen", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(15, 55),
      market_band_at=(18, 38), market_band_de=(18, 40),
      confidence="medium",
      note_keys=["raumklima"],
      guided_form=[
          Q("verlegung", "Verlegung", "choice", affects="variant",
            options=[("klick", "Klick, schwimmend"),
                     ("vollflaechig", "Vollflächig verklebt")],
            default="klick", note_if={"vollflaechig": "kleber_aushaerten"},
            adds={"vollflaechig": ["kleber"]}),
          Q_UNTERGRUND_VINYL, Q_FBH, Q_TUEREN, Q_BELAG_BAUSEITS],
      operations=[
          Op("spachteln", "Untergrund spachteln", "m2", (0.08, 0.14),
             material_per_unit=(2.00, 3.50), optional=True),
          Op("verlegen", "Belag verlegen", "m2", (0.16, 0.28)),
          # Audit 2027: gluing bought no glue, it made the skirting dearer.
          # aroundhome, Vinyl: "Klebstoffe ca. 3-10" EUR/m².
          Op("kleber", "Vinylkleber", "m2", (0, 0), kind="material",
             material_per_unit=(3.00, 10.00), waste_factor=0.05, optional=True),
          _leisten()]),

    # inn-02: sanding and sealing were always priced (tier "standard"), which
    # is wrong for Fertigparkett, the usual install; the only way out was the
    # Basic tier switch. The parquet type is asked instead: Massivparkett
    # adds Schleifen und Versiegeln at 0.25-0.40 h/m² (REPORT 4.2). The
    # default with Sockelleisten lands inside daibau's 30-45 EUR/m² incl.
    # Leisten (parkettverlegung); aroundhome verklebt 25-50.
    J(key="boden.parkett", trade="boden", group=G, segment=S_BO,
      label_de="Parkett verlegen (verklebt)", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(15, 60),
      market_band_at=(30, 60), market_band_de=(32, 65),
      confidence="medium",
      note_keys=["raumklima"],
      guided_form=[
          Q("parkettart", "Parkettart", "choice", affects="variant",
            options=[("fertig", "Fertigparkett, oberflächenfertig"),
                     ("massiv", "Massiv- oder Stabparkett, wird geschliffen")],
            default="fertig"),
          Q_UNTERGRUND_GESPACHTELT, Q_VERLEGEART, Q_FBH, Q_TUEREN,
          Q_BELAG_BAUSEITS],
      operations=[
          Op("spachteln", "Untergrund spachteln", "m2", (0.08, 0.14),
             material_per_unit=(2.00, 3.50), note_keys=["ausgleich_teilweise"]),
          Op("verkleben", "Parkett vollflächig verkleben", "m2", (0.28, 0.45),
             material_per_unit=(4.00, 7.00)),
          Op("schleifen", "Schleifen und versiegeln", "m2", (0.25, 0.40),
             material_per_unit=(2.50, 4.50), optional=True),
          _leisten()]),

    # inn-05: 0.45-0.80 h/m² put the default at 45 EUR/m². Trimmed to the
    # review's 0.30-0.54 h/m² and 5-9 EUR/m² material, about 35 EUR/m²
    # (daibau: 25-35 for 3x Lack, 28-38 for 4x wasserbasiert, AT projects
    # 27-52.5). Taking the skirting off and back on is asked, not assumed.
    J(key="boden.parkett_schleifen", trade="boden", group=G, segment=S_BO,
      label_de="Parkett oder Dielen abschleifen und versiegeln", unit="m2",
      setup_hours=(1.5, 2.5), typical_size=(15, 60),
      market_band_at=(25, 50), market_band_de=(25, 55),
      confidence="medium",
      note_keys=["staub", "trocknung_nutzung", "schleifen_restdicke"],
      guided_form=[
          Q("zustand_belag", "Zustand", "choice", affects="variant",
            options=[("leicht", "Leichte Gebrauchsspuren"),
                     ("stark", "Stark abgenutzt, tiefe Kratzer"),
                     ("lack_alt", "Alter Lack, mehrlagig")],
            default="stark"),
          Q("oberflaeche", "Neue Oberfläche", "choice", affects="variant",
            options=[("versiegelung", "Versiegelung"), ("oel", "Öl oder Hartwachs")],
            default="versiegelung", note_if={"oel": "oel_nachpflege"},
            # Audit 2027: oil replaces the lacquer, it is not a surcharge on
            # the sanding. aroundhome: sanding with lacquer 25-55, with oil
            # the same 25-55 EUR/m².
            drops={"oel": ["versiegeln"]}, adds={"oel": ["oelen"]}),
          Q("sockelleisten", "Sockelleisten ab- und wieder anbauen", "bool",
            affects="variant", default=False),
          Q_BAUJAHR_LACK],
      operations=[
          Op("vorbereiten", "Nägel versenken, Fugen kitten", "m2", (0.04, 0.08)),
          Op("grobschliff", "Grobschliff", "m2", (0.08, 0.14),
             debris_kg_per_unit=(0.5, 1.2)),
          Op("feinschliff", "Fein- und Zwischenschliff", "m2", (0.08, 0.14)),
          Op("versiegeln", "Dreimal versiegeln", "m2", (0.10, 0.18),
             material_per_unit=(5.00, 9.00), waste_factor=0.08),
          Op("oelen", "Ölen bzw. Hartwachs auftragen und einpolieren", "m2", (0.10, 0.18),
             material_per_unit=(5.00, 9.00), waste_factor=0.08, optional=True),
          # Off and on again: demontieren 0.03-0.07 (belag_entfernen) plus
          # montieren 0.06-0.10 h/lfm (laminat).
          Op("leisten", "Sockelleisten ab- und wieder anbauen", "lfm", (0.09, 0.17),
             qty_from="sqrt:4", optional=True)]),

    J(key="boden.teppich", trade="boden", group=G, segment=S_BO,
      label_de="Teppichboden verlegen", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(15, 60),
      market_band_at=(14, 32), market_band_de=(14, 35),
      confidence="low",
      note_keys=["untergrund_eben"],
      guided_form=[
          Q("verlegung", "Verlegung", "choice", affects="variant",
            options=[("lose", "Lose verlegt"), ("geklebt", "Vollflächig geklebt")],
            default="geklebt"),
          Q_UNTERGRUND, Q_TUEREN, Q_BELAG_BAUSEITS],
      operations=[
          Op("vorbereiten", "Untergrund reinigen und grundieren", "m2", (0.05, 0.10),
             material_per_unit=(0.80, 1.60)),
          Op("verlegen", "Teppich zuschneiden und verlegen", "m2", (0.14, 0.26),
             material_per_unit=(2.50, 5.00)),
          _leisten()]),
]
