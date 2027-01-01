"""Wave E P06 — Maler & Gerüst: the scaffold priced, paint systems, colours,
façade repairs, more counts on the whole flat, Holzschutz versions, and four
new jobs (Treppenhaus, Metall lackieren, Dachuntersicht, Mikrozement).

Four hooks, called from `alljobs.py` in this order:

  · `NEW_JOBS` — appended to the job list before the axes are assigned;
  · `apply_forms(jobs)` — before `pricing.apply`: operations and questions
    on the existing Maler jobs;
  · `apply_priced(jobs)` — after `pricing.apply`: what needs the answer
    tables `pricing.py` writes (scopes, a new Untergrund answer, the
    Terrassendielen answer on Holzschutz);
  · `apply_bands(jobs)` — after `de_bands.apply`: the façade bands now that
    the scaffold is in the price, the bands per answer, and the German fit
    of `geruest.standard`.

Pages opened for this package (24.12.2026). VAT as the page states it.

  · meister-job.de "Was kostet ein Baugerüst" (Stand 2.9.2026, worked
    example net): Standard-Fassadengerüst 5-9 €/m² incl. Auf-/Abbau and four
    weeks; mit Schutzplane/Netz 8-12; Verlängerung 0.40-1.40 €/m² per week;
    "Mindestpreis ... beginnt oft bei etwa 1.200 Euro"; example 200 m² at
    8.50 €/m² = 1,700 net.
  · aroundhome.de/fassadenanstrich/preise-kosten (aktualisiert 04.08.2026,
    VAT not stated): Fassade streichen inkl. Gerüst 31-72 €/m²; Gerüst
    8-16 €/m²; Fassadenfarbe material Dispersion 3-8, Silikonharz 8-15,
    Silikat 10-18 €/m²; kleine Risse spachteln 3-8 €/m² (Zusatz);
    Putzabplatzungen ausbessern 15-30 €/m²; großflächige Putzerneuerung
    25-60 €/m².
  · daibau.at/baukostenrechner/maler (aktualisiert 08.06.2026, VAT not
    stated): weiß 2 Anstriche Halbdispersion 5.20-8, Pastell 6-9, intensive
    Farben 6.40-9.50 €/m² (each incl. material); Latexfarben 8-15 €/m² incl.
    Arbeit, material 3-6; Bandagieren und Verspachteln der Plattenstöße
    3.80-8; Entfernen des Altanstrichs 1.90-5; Lackieren von Metallelementen
    (Acryl, incl. Grundierung) 26.30-45; Metallzaun 19.50-35; hölzerner
    Dachvorsprung Lasur 21.80-38; Dachvorsprung Fassadenfarbe ohne
    Maurergerüst 18.70-33; Betonflächen streichen Dispersion 2x 9-20 €/m².
  · clean-invoice.com/wissen/allgemein/wohnung-streichen-kosten (März 2026;
    the page says both "inkl. MwSt." and "Nettopreise", so unknown): Wände
    2x weiß 7-15 €/m², farbig 2x bunt 11-20, Latex 12-22, Silikat 13-24;
    "Premium- und Spezialfarben kosten das 2-3-fache"; Tür + Zarge lackieren
    130-250 €/Stk, Fensterrahmen 25-80, Heizkörper 60-120; 80 m² komplett
    (+ Türen) 2,800-4,800.
  · clean-invoice.com/wissen/allgemein/treppenhaus-renovieren-kosten
    (aktualisiert März 2026, tables VAT not stated): Wände 5-20 €/m²
    Wandfläche, Decke 10-18; Rechenbeispiel "Handlauf aufarbeiten (15 lfd.
    m) 15 × 35 €" in a sum stated net.
  · herold.at/blog/maler-kosten-preise (16.01.2023, VAT not stated): Maler
    8-16 €/m² Fläche, Farbe "nicht inbegriffen". General, not Stiegenhaus.
  · hausjournal.net/garagentor-streichen-kosten (Update 2022, VAT not
    stated): Metall 50-90 €/m² (garage door); Materialkosten "bis zu 12 EUR
    pro m²", Grundierung 3-5 €/m² on top.
  · clean-invoice.com/lexikon/oberflaechenbehandlung-holz (Stand 16.02.2026,
    VAT not stated): Lasur Dünnschicht 2-5 €/m², Dickschicht 3-6, Hartöl
    3-8, Schleifen maschinell 3 Gänge 10-20; intervals Dünnschicht alle 2-4
    Jahre, Dickschicht 4-6, Öl außen 1-2 Jahre.
  · hausjournal.net/holz-lasieren (30.04.2022): Dünnschichtlasur "etwa alle
    drei Jahre erneuert".
  · aroundhome.de/maler/preise-kosten (30.07.2026; material only):
    Raufaser 0.50-2 €/m², Raufaservlies 1-4, Glasfaser 2-6, Standard-Vlies
    5-15, Muster 10-40, Design-/Fototapete 25-80.
  · clean-invoice.com/lexikon/mikrozement (Stand 16.02.2026, VAT not
    stated): Material 30-60 €/m², Verarbeitung 80-150, Gesamt 110-210.

Not done here, and why, is in the package report: a per-country answer
uplift (the engine has none; `farbton` spans both countries' figures), the
DE Gerüst Mindestpreis inside a Maler quote (the Mindesteinsatz is counted
per job rate trade), Einstreuung on floor coatings, a price for Stuck, the
Treppenauge or heavy rust on metal (no source: notes only).
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q
from maler_deep import (G, S, Q_GERUEST, Q_UNTERGRUND,
                        AUFMASS_HELP)


# ══ Gerüst as operations (maler-01, dach_fassade-02) ══════════════════════
#
# The scaffold was a note ("Gerüst erforderlich, nicht enthalten") on every
# façade, so the 1,600-3,200 EUR scaffold of a house never reached a quote.
# These are the `geruest.standard` lines (wide1.py) inside the job that
# needs them, priced at the Gerüstbau rate (`rate_trade`) and `uplift_exempt`:
# a chalky render or a fourth storey makes the painting slower, not the
# scaffold (its area is already the façade's). Hours as geruest.standard;
# the transport is that job's setup (4-7 h), once per quote. At 190 m² DE
# this is 8.82 EUR/m² net (meister-job 5-9 incl. four weeks; aroundhome
# 8-16), AT 8.68.
#
# `geruest_ops` is the helper for other packages (P12: Dach, PV): pass the
# number question that sizes the scaffold as `qty_from` when it is not the
# job's own quantity, `optional=True` for an "Auf Wunsch" offer.
GERUEST_OP_KEYS = ["geruest_transport", "geruest_aufbau", "geruest_miete", "geruest_abbau"]


def geruest_ops(qty_from: str = "", optional: bool = False) -> list:
    """Fresh scaffold operations (one list per job: operations are mutated
    later by the fold and the economics pass)."""
    kw = dict(rate_trade="geruest", uplift_exempt=True, optional=optional)
    return [
        Op("geruest_transport", "Gerüst An- und Abtransport", "psch", (4.0, 7.0),
           qty_from="once", **kw),
        Op("geruest_aufbau", "Fassadengerüst aufbauen", "m2", (0.05, 0.08),
           qty_from=qty_from, **kw),
        Op("geruest_miete", "Gerüstmiete 4 Wochen", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(1.50, 3.00), qty_from=qty_from, uplift_exempt=True,
           optional=optional),
        Op("geruest_abbau", "Fassadengerüst abbauen", "m2", (0.03, 0.05),
           qty_from=qty_from, **kw),
    ]


def geruest_question() -> Q:
    """The Gerüst question of a job that opens on "Wird benötigt" with the
    scaffold in its default price: "bauseits" and "Leiter reicht" drop the
    lines, and each answer prints what is (not) in the price."""
    return replace(Q_GERUEST, affects="variant",
                   note_if={"noetig": "geruest_enthalten",
                            "bauseits": "geruest_nicht_enthalten",
                            "nicht_noetig": "leiter_grenze"},
                   drops={"bauseits": list(GERUEST_OP_KEYS),
                          "nicht_noetig": list(GERUEST_OP_KEYS)})


# meister-job.de (above): mit Netz 8-12 against 5-9, +3 EUR/m² on a rent line
# of 2.25 EUR/m² (mid) = +133 %; Verlängerung 0.40-1.40 EUR/m² per week. The
# same tables as geruest.standard (gebaeude_forms.py), scoped to the rent.
def geruest_extras() -> list:
    return [
        Q("gr_netz", "Gerüst mit Netz oder Plane", "bool", affects="variant", default=False,
          material_uplift={"True": (1.33, 1.33)},
          material_uplift_ops={"True": ["geruest_miete"]}),
        Q("gr_standzeit", "Standzeit des Gerüsts", "choice", affects="variant",
          options=[("w4", "4 Wochen (im Preis)"), ("w6", "6 Wochen"),
                   ("w8", "8 Wochen"), ("w12", "12 Wochen")],
          default="w4",
          material_uplift={"w6": (0.36, 1.24), "w8": (0.71, 2.49), "w12": (1.42, 4.98)},
          material_uplift_ops={a: ["geruest_miete"] for a in ("w6", "w8", "w12")},
          op_labels={f"w{n}": {"geruest_miete": f"Gerüstmiete {n} Wochen"}
                     for n in (6, 8, 12)}),
    ]


# ══ Interior paint (maler-05, -06, -16, -21) ══════════════════════════════
#
# Paint system, scoped to the paint line. Latex: daibau material 3-6 EUR/m²
# against the 1.10-1.90 of Dispersion two coats (2.73x / 3.16x). Silikat:
# clean-invoice prices it 13-24 against Latex 12-22 (x1.08 / x1.09) on the
# same page, so the Latex material times that. Premium: clean-invoice "2-3-
# fache" of the paint. Silikat needs a mineral substrate: a note.
Q_FARBSYSTEM = Q("farbsystem", "Farbsystem", "choice", affects="variant",
                 options=[("dispersion", "Dispersionsfarbe (Standard)"),
                          ("latex", "Latexfarbe, abwaschbar"),
                          ("silikat", "Silikatfarbe, mineralisch"),
                          ("premium", "Premium- oder Designfarbe")],
                 default="dispersion",
                 material_uplift={"latex": (1.70, 2.15), "silikat": (1.95, 2.45),
                                  "premium": (1.00, 2.00)},
                 note_if={"silikat": "silikat_untergrund"},
                 # The line names the paint that is priced.
                 op_labels={"latex": {"farbe": "Latexfarbe, abwaschbar"},
                            "silikat": {"farbe": "Silikatfarbe, mineralisch"},
                            "premium": {"farbe": "Premium- oder Designfarbe"}})
# Colour. AT (daibau, each incl. material): Pastell 6-9 (mit Grundierung
# 6.80-14) against weiß 5.20-8 (6-13) = +8-15 %; intensiv 6.40-9.50
# (7.10-14.50) = +12-23 %. DE
# (clean-invoice) 2x bunt 11-20 against 7-15 = +33-57 %. The engine has no
# per-country answer uplift, so each range spans both countries' figures:
# Pastell from AT's low end to DE's, intensiv likewise. On labour and paint.
FARBTON_UPLIFT = {"pastell": (0.08, 0.33), "intensiv": (0.12, 0.57)}
Q_FARBTON = Q("farbton", "Farbton", "choice", affects="variant",
              options=[("weiss", "Weiß"), ("pastell", "Pastellfarbe"),
                       ("intensiv", "Kräftige, intensive Farbe")],
              default="weiss", uplift=dict(FARBTON_UPLIFT),
              material_uplift=dict(FARBTON_UPLIFT),
              help_de="Kräftige Farbtöne decken schlechter und brauchen oft einen "
                      "Zwischenanstrich.")
Q_STUCK = Q("stuck", "Stuck an Decke oder Wand", "bool", affects="note", default=False,
            note_if={"True": "stuck_besichtigung"})

# maler-16: raw plasterboard joints (Q2) before the paint. daibau
# "Bandagieren und Verspachteln der Plattenstöße" 3.80-8 EUR/m²; at the AT
# maler mid rate with the default condition (62 x 1.185 = 73.5 EUR/h) that
# is 0.05-0.10 h/m². Band and filler 0.30-0.60 EUR/m² (reasoned). On the
# whole flat priced per m² Wohnfläche, x3.2 for wall and ceiling area
# (maler_deep.py, the comment on Wohnung komplett).
GK_ROH = ("gipskarton_roh", "Gipskarton roh, Fugen noch offen")


def _q2_op(factor=1.0):
    return Op("q2_fugen", "Plattenstöße bandagieren und spachteln (Q2)", "m2",
              (round(0.05 * factor, 3), round(0.10 * factor, 3)),
              material_per_unit=(round(0.30 * factor, 2), round(0.60 * factor, 2)),
              waste_factor=0.10)


# ══ Wohnung komplett: doors, radiators, window frames (maler-09) ══════════
#
# Per piece, from the parts the catalogue already prices on their own jobs
# (maler.tuer_lackieren 1.25-2.30 h + 9-22 EUR, maler.heizkoerper_lackieren
# 0.58-1.05 h + 7-16 EUR); a window frame inside only 0.30-0.70 h + 3-8 EUR
# (reasoned). At the DE rate with the default condition: door 135, radiator
# 67, frame 40 EUR, inside clean-invoice's 130-250 / 60-120 / 25-80.
WOHNUNG_COUNTS = [
    ("tueren_anzahl", "Innentüren mit Zarge lackieren", "tueren",
     "Innentüren mit Zarge lackieren", (1.25, 2.30), (9.0, 22.0)),
    ("heizkoerper_anzahl", "Heizkörper lackieren", "heizkoerper",
     "Heizkörper lackieren", (0.58, 1.05), (7.0, 16.0)),
    ("fenster_anzahl", "Fensterrahmen innen streichen", "fensterrahmen",
     "Fensterrahmen innen streichen", (0.30, 0.70), (3.0, 8.0)),
]
WOHNUNG_WALL_OPS = ["abdecken", "waende", "decken", "ausbessern"]


# ══ Façade: paint system and damage (maler-07, -08) ═══════════════════════
#
# aroundhome: Dispersion 3-8, Silikonharz 8-15, Silikat 10-18 EUR/m²
# material. Read end to end (8/3, 15/8; 10/3, 18/8): +88-167 % and
# +125-233 % on the paint line; at the mid this prices 11.0 and 13.5 EUR/m²
# against the page's 11.5 and 14.
Q_FASSADENFARBE = Q("fassadenfarbe_system", "Fassadenfarbe", "choice", affects="variant",
                    options=[("dispersion", "Dispersions- oder Acrylfarbe"),
                             ("silikonharz", "Silikonharzfarbe"),
                             ("silikat", "Silikatfarbe")],
                    default="dispersion",
                    material_uplift={"silikonharz": (0.88, 1.67), "silikat": (1.25, 2.33)},
                    material_uplift_ops={"silikonharz": ["fassadenfarbe"],
                                         "silikat": ["fassadenfarbe"]},
                    op_labels={"silikonharz": {"fassadenfarbe": "Silikonharzfarbe"},
                               "silikat": {"fassadenfarbe": "Silikatfarbe"}},
                    note_if={"silikat": "silikat_untergrund"})
# aroundhome: kleine Risse spachteln 3-8 EUR/m² (on the façade, "Zusatz");
# at the DE mid rate with the default condition (67 EUR/h) 0.04-0.09 h/m²
# plus filler. Putzabplatzungen 15-30 EUR/m² of damaged area: 0.18-0.35 h
# plus 2-4 EUR/m² render. Großflächig (25-60, a re-render): after a visit.
Q_SCHAEDEN_AUSSEN = Q("schaeden_aussen", "Schäden an der Fassade", "choice", affects="variant",
                      options=[("keine", "Keine nennenswerten"),
                               ("haarrisse", "Haarrisse"),
                               ("abplatzungen", "Einzelne Putzabplatzungen"),
                               ("grossflaechig", "Großflächige Putzschäden")],
                      default="keine",
                      adds={"haarrisse": ["risse_fuellen"],
                            "abplatzungen": ["putz_ausbessern"]},
                      note_if={"keine": "fassade_ausbessern",
                               "haarrisse": "fassade_risse_enthalten",
                               "abplatzungen": "fassade_ausbesserung_enthalten",
                               "grossflaechig": "fassade_putz_besichtigung"})
Q_SCHADFLAECHE = Q("schadflaeche", "Fläche der Abplatzungen", "number", unit="m2",
                   affects="variant", default=5,
                   help_de="Nur bei einzelnen Putzabplatzungen: die Fläche, die neu "
                           "verputzt werden muss.")
FASSADE_REPAIR_OPS = [
    Op("risse_fuellen", "Haarrisse füllen und überarbeiten", "m2", (0.04, 0.09),
       material_per_unit=(0.30, 0.80), waste_factor=0.10),
    Op("putz_ausbessern", "Putzabplatzungen ausbessern", "m2", (0.18, 0.35),
       material_per_unit=(2.00, 4.00), waste_factor=0.10, qty_from="schadflaeche"),
]


# ══ Tapete (maler-15) ═════════════════════════════════════════════════════
#
# aroundhome material only. On "Raufaser tapezieren" the paper is part of a
# 2.40-4.20 EUR/m² line with paste and paint: Raufaservlies adds 0.50-2
# (1-4 against 0.50-2), Glasfaser 1.50-4, read against the line's ends.
# On the Design job the 11-26 EUR/m² line sits between Vlies and Muster:
# uni Vlies 5-15 (5/11 and 15/26 of the line), Design/Foto 25-80 (25/11
# and 80/26).
Q_TAPETE_RAUFASER = Q("tapete_typ", "Tapete", "choice", affects="variant",
                      options=[("raufaser", "Raufaser"),
                               ("raufaser_vlies", "Raufaser-Vlies"),
                               ("glasfaser", "Glasfasertapete")],
                      default="raufaser",
                      material_uplift={"raufaser_vlies": (0.20, 0.48),
                                       "glasfaser": (0.62, 0.95)},
                      op_labels={
                          "raufaser_vlies": {"tapezieren": "Raufaser-Vlies ansetzen und tapezieren",
                                             "mat": "Raufaser-Vlies, Kleister und Farbe"},
                          "glasfaser": {"tapezieren": "Glasfasertapete ansetzen und tapezieren",
                                        "mat": "Glasfasertapete, Kleber und Farbe"}})
Q_TAPETE_DESIGN = Q("tapete_typ", "Tapete", "choice", affects="variant",
                    options=[("vlies_uni", "Vliestapete uni"),
                             ("muster", "Vlies- oder Mustertapete"),
                             ("design_foto", "Design- oder Fototapete")],
                    default="muster",
                    material_uplift={"vlies_uni": (-0.55, -0.42),
                                     "design_foto": (1.27, 2.08)})


# ══ Holzschutz (maler-12, -13, garten-14) ═════════════════════════════════
#
# clean-invoice: Dickschichtlasur 3-6 against Dünnschicht 2-5 EUR/m²
# material (+20-50 %, read end to end). Alter Dickschicht- oder Lackanstrich:
# daibau "Entfernen des Altanstrichs" 1.90-5 EUR/m², at 73.5 EUR/h 0.03-0.07
# h/m². Terrassendielen: sanded by machine (clean-invoice 10-20 EUR/m², at
# the DE mid rate with the default condition 0.15-0.30 h) and oiled twice
# with Hartöl (3-8 EUR/m² material; the oiling hours reasoned like the
# Lasur's); the Lasur lines and the hand preparation drop.
Q_HS_SYSTEM = Q("hs_system", "Anstrichsystem", "choice", affects="variant",
                options=[("lasur", "Lasur (Dünnschicht)"),
                         ("deckend", "Dickschichtlasur oder deckend"),
                         ("dickschicht_entfernen", "Alter Dickschicht- oder Lackanstrich muss herunter")],
                default="lasur",
                material_uplift={"deckend": (0.20, 0.50)},
                material_uplift_ops={"deckend": ["mat"]},
                adds={"dickschicht_entfernen": ["altanstrich_entfernen"]},
                op_labels={"deckend": {"mat": "Dickschichtlasur oder deckende Holzfarbe"}},
                help_de="Für Fassade, Zaun und Carport. Terrassendielen werden immer "
                        "geschliffen und geölt; dort bitte „Lasur“ stehen lassen.")
HOLZ_OPS = [
    Op("altanstrich_entfernen", "Alten Anstrich abschleifen bzw. abbeizen", "m2", (0.03, 0.07)),
    Op("dielen_schleifen", "Terrassendielen maschinell schleifen", "m2", (0.15, 0.30)),
    Op("oelen", "Zweimal Hartöl auftragen", "m2", (0.06, 0.12)),
    Op("oel_mat", "Terrassen- bzw. Hartöl", "m2", (0, 0), kind="material",
       material_per_unit=(3.00, 8.00), waste_factor=0.10),
]
TERRASSE = ("terrassendielen", "Terrassendielen aus Holz (nicht WPC)")


# ══ Bodenbeschichtung (maler-14) ══════════════════════════════════════════
#
# daibau: "Betonflächen streichen, Dispersion (2 Anstriche)" 9-20 EUR/m².
# No Epoxid primer and no grinding: a swept and washed floor and two coats.
# Hours of the two remaining steps cut to a third, the paint to a fifth of
# the 2K system; lands at 15 EUR/m² AT at the app-open size. Quartz or chip
# broadcast is not offered: no source.
Q_BB_SYSTEM = Q("bb_system", "Beschichtung", "choice", affects="variant",
                options=[("epoxid", "2K-Epoxid-Beschichtung"),
                         ("betonfarbe", "Betonfarbe, zwei Anstriche")],
                default="epoxid",
                uplift={"betonfarbe": (-0.70, -0.62)},
                uplift_ops={"betonfarbe": ["reinigen", "beschichten"]},
                material_uplift={"betonfarbe": (-0.82, -0.78)},
                material_uplift_ops={"betonfarbe": ["mat"]},
                drops={"betonfarbe": ["grundieren", "schleifen"]},
                adds={"betonfarbe": ["reinigen"]})
BB_OPS = [Op("reinigen", "Boden reinigen und entfetten", "m2", (0.06, 0.10))]


# ══ New jobs ══════════════════════════════════════════════════════════════

NEW_JOBS = [
    # maler-03. A Hausverwaltung job: walls and soffits of a stairwell in an
    # occupied building, with the Handlauf and the flat doors on the stair
    # side as counts. DE band clean-invoice 5-20 EUR/m² Wandfläche; AT the
    # general HEROLD 8-16 (paint excluded on that page; not stairwell-
    # specific, which is why the job says "medium" at most).
    J(key="maler.treppenhaus", trade="maler", group=G, segment=S,
      label_de="Treppenhaus streichen", unit="m2",
      setup_hours=(2.0, 4.0), typical_size=(60, 300),
      market_band_at=(8, 16), market_band_de=(5, 20),
      confidence="medium",
      note_keys=["trocknung_nutzung", "treppenhaus_nutzung"],
      guided_form=[
          Q("th_flaeche", "Wand- und Deckenfläche", "number", unit="m2", affects="qty",
            default=180, help_de="Wände und Untersichten aller Geschosse zusammen. "
                                 + AUFMASS_HELP),
          replace(Q_UNTERGRUND),
          replace(Q_FARBSYSTEM),
          # No source prices the stair well's height: the answer prints the
          # fall-protection note and the pro prices the access on site.
          Q("th_treppenauge", "Hohe Wände über dem Treppenauge", "bool", affects="note",
            default=False, note_if={"True": "hoehenarbeit_sicherung"}),
          Q("th_handlauf", "Handlauf aufarbeiten", "number", unit="lfm",
            affects="variant", default=0),
          Q("th_tueren", "Wohnungstüren treppenhausseitig lackieren", "number", unit="Stk",
            affects="variant", default=0),
          Q("th_sockel", "Sockelstreifen in Latex", "number", unit="m2",
            affects="variant", default=0,
            help_de="Abwaschbarer Sockel entlang der Stufen, Fläche in m²."),
      ],
      operations=[
          # The Innenanstrich hours (walls 0.055-0.085 h/m², ceilings
          # 0.070-0.110) a little up for steps, landings and soffits over the
          # stair; at the app-open size AT 13.33 and DE 12.29 EUR/m².
          Op("abdecken", "Stufen, Podeste und Geländer abdecken", "m2", (0.035, 0.060)),
          Op("anstrich2", "Wände und Untersichten, zwei Anstriche", "m2", (0.075, 0.115)),
          Op("farbe", "Dispersionsfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(1.10, 1.90), waste_factor=0.08),
          # clean-invoice: Handlauf aufarbeiten 35 EUR/lfm net. At the DE mid
          # rate with the default condition (67 EUR/h): 0.38-0.55 h + 2-4 EUR.
          Op("handlauf", "Handlauf schleifen und lackieren", "lfm", (0.38, 0.55),
             material_per_unit=(2.00, 4.00), waste_factor=0.10, qty_from="th_handlauf"),
          # maler.tuer_lackieren one side: 1.25-2.30 h and 9-22 EUR x 0.6
          # (its "einseitig" answer is -35-45 %).
          Op("tueren", "Wohnungstür außen lackieren", "Stk", (0.75, 1.38),
             material_per_unit=(5.40, 13.20), waste_factor=0.10, qty_from="th_tueren"),
          # daibau Latexfarben material 3-6 EUR/m²; the hours reasoned (an
          # extra cut-in line and a harder roll).
          Op("sockel_latex", "Sockelstreifen Latexfarbe", "m2", (0.09, 0.14),
             material_per_unit=(3.00, 6.00), waste_factor=0.08, qty_from="th_sockel"),
      ],),

    # maler-04. daibau AT 26.30-45 EUR/m² incl. Grundierung; hausjournal's
    # 50-90 is a garage door in DE (2022), cited, not used as the band: DE
    # has no band. Material: lacquer up to 12 EUR/m², primer 3-5 (hausjournal).
    J(key="maler.metall_lackieren", trade="maler", group=G, segment=S,
      label_de="Metall lackieren (Geländer, Zaun, Tor)", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(10, 50),
      market_band_at=(26.3, 45), market_band_de=None,
      confidence="medium",
      note_keys=["witterung"],
      guided_form=[
          Q("ml_flaeche", "Fläche", "number", unit="m2", affects="qty", default=30,
            help_de="Ansichtsfläche einer Seite: Länge × Höhe."),
          # daibau: Metallzaun 19.50-35 against Metallelemente 26.30-45
          # (x0.74 / x0.78).
          Q("ml_bauteil", "Bauteil", "choice", affects="variant",
            options=[("gelaender", "Geländer, Gitter oder Tor"),
                     ("zaun", "Metallzaun (Stab- oder Gitterzaun)")],
            default="gelaender",
            uplift={"zaun": (-0.26, -0.22)}, material_uplift={"zaun": (-0.26, -0.22)},
            material_uplift_ops={"zaun": ["grundierung", "mat"]}),
          # Loose old paint comes off by hand and is a line: daibau
          # "Entfernen des Altanstrichs" 1.90-5 EUR/m² = 0.03-0.07 h at 73.5
          # EUR/h (as on Holzschutz). No source prices derusting to bare
          # metal: a note, priced after a visit.
          Q("ml_zustand", "Zustand", "choice", affects="variant",
            options=[("leicht", "Leichter Flugrost, Altlack fest"),
                     ("stark", "Stark verrostet oder Lack blättert")],
            default="leicht", note_if={"stark": "metall_rost"},
            adds={"stark": ["altlack_entfernen"]}),
      ],
      operations=[
          Op("abdecken", "Umgebung abdecken und abkleben", "m2", (0.02, 0.04)),
          Op("altlack_entfernen", "Losen Altlack und Rost abstoßen", "m2", (0.03, 0.07)),
          Op("entrosten", "Entrosten und anschleifen", "m2", (0.06, 0.12)),
          Op("grundierung", "Rostschutzgrundierung", "m2", (0.04, 0.08),
             material_per_unit=(3.00, 5.00), waste_factor=0.10),
          Op("lackieren", "Zweimal lackieren", "m2", (0.08, 0.16)),
          Op("mat", "Metallschutzlack", "m2", (0, 0), kind="material",
             material_per_unit=(4.00, 10.00), waste_factor=0.10),
      ],),

    # maler-11. daibau AT: Holz Lasur 21.80-38 (the default), Fassadenfarbe
    # ohne Gerüst 18.70-33 (band per answer). DE: no source, no band. The
    # scaffold, where one is needed, is sized by its own area.
    J(key="maler.dachuntersicht", trade="maler", group=G, segment=S,
      label_de="Dachuntersicht streichen", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(10, 60),
      market_band_at=(21.8, 38), market_band_de=None,
      confidence="medium",
      note_keys=["witterung"],
      guided_form=[
          Q("du_flaeche", "Fläche der Untersicht", "number", unit="m2", affects="qty",
            default=35),
          Q("du_material", "Untersicht", "choice", affects="variant",
            options=[("holz_lasur", "Holzschalung, lasiert"),
                     ("putz_beton", "Verputzt oder Beton, Fassadenfarbe")],
            default="holz_lasur", note_if={"holz_lasur": "holzschutz_intervall"},
            # daibau midpoints 25.85 against 29.90: x0.86.
            uplift={"putz_beton": (-0.16, -0.12)},
            material_uplift={"putz_beton": (-0.16, -0.12)},
            material_uplift_ops={"putz_beton": ["mat"]}),
          replace(Q_GERUEST, affects="variant", default="nicht_noetig",
                  note_if={"noetig": "geruest_enthalten",
                           "bauseits": "geruest_nicht_enthalten",
                           "nicht_noetig": "leiter_grenze"},
                  adds={"noetig": list(GERUEST_OP_KEYS)}),
          Q("geruest_flaeche", "Gerüstfläche", "number", unit="m2", affects="variant",
            default=60, help_de="Nur wenn ein Gerüst benötigt wird: Länge × Höhe "
                                "der eingerüsteten Fassade."),
      ],
      operations=[
          # Overhead work: the hours of the Holzschutz job's preparation
          # and coats, raised for working over head, fitted inside daibau's
          # 21.80-38 (29.43 AT at the app-open size). Material: Lasur 2-5
          # EUR/m² (clean-invoice, Dünnschicht) for two coats with waste.
          Op("abdecken", "Fassade und Boden abdecken", "m2", (0.03, 0.05)),
          Op("vorbereiten", "Reinigen und anschleifen", "m2", (0.06, 0.12)),
          Op("anstrich2", "Zwei Anstriche über Kopf", "m2", (0.12, 0.20)),
          Op("mat", "Holzlasur bzw. Fassadenfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(2.50, 5.50), waste_factor=0.10),
          *geruest_ops(qty_from="geruest_flaeche"),
      ],),

    # DEMAND.md: Mikrozement, fugenlose Wand- und Bodenbeschichtung. One
    # DE page with figures (clean-invoice, 110-210 EUR/m² incl. material);
    # AT none, so no AT band. Hours: the page's Verarbeitung 80-150 EUR/m²
    # at the DE mid rate with the default condition is 1.2-2.2 h; the steps
    # below sum to 1.15-1.80.
    J(key="maler.mikrozement", trade="maler", group=G, segment=S,
      label_de="Mikrozement (fugenlose Wand- oder Bodenbeschichtung)", unit="m2",
      setup_hours=(2.0, 4.0), typical_size=(8, 40),
      market_band_at=None, market_band_de=(110, 210),
      confidence="medium",
      note_keys=["untergrund_tragfaehig", "trocknung_nutzung", "musteranstrich"],
      guided_form=[
          Q("mz_flaeche", "Fläche", "number", unit="m2", affects="qty", default=24),
          Q("mz_bereich", "Bereich", "choice", affects="note",
            options=[("boden", "Boden"), ("wand", "Wand"),
                     ("nassbereich", "Bad oder Dusche (Nassbereich)")],
            default="boden", note_if={"nassbereich": "abdichtung_nicht_enthalten"}),
          Q("mz_untergrund", "Untergrund", "choice", affects="note",
            options=[("estrich_putz", "Estrich, Beton oder Putz"),
                     ("fliesen", "Alte Fliesen, fest"),
                     ("gipskarton", "Gipskarton")],
            default="estrich_putz", note_if={"fliesen": "mikrozement_fliesen"}),
      ],
      operations=[
          Op("grundierung", "Grundierung und Haftbrücke", "m2", (0.05, 0.10)),
          Op("armierung", "Armierungsgewebe einbetten", "m2", (0.15, 0.25)),
          Op("mikrozement", "Mikrozement in 2-3 Lagen mit Zwischenschliff", "m2", (0.80, 1.20)),
          Op("versiegelung", "Versiegelung, zwei Gänge", "m2", (0.15, 0.25)),
          Op("mat", "Grundierung, Mikrozement und Versiegelung", "m2", (0, 0),
             kind="material", material_per_unit=(30.00, 60.00), waste_factor=0.10),
      ],),
]


def _job(by_key, key):
    j = by_key.get(key)
    assert j is not None, f"maler_gold: no job {key}"
    return j


def _q(job, key):
    q = next((x for x in job.guided_form if x.key == key), None)
    assert q is not None, f"maler_gold: {job.key} asks no {key}"
    return q


def apply_forms(jobs) -> None:
    """Operations and questions on the existing Maler jobs (before
    `pricing.apply`, which copies every question per job)."""
    by_key = {j.key: j for j in jobs}

    # maler-01: the scaffold in the price on the two façade jobs that open
    # on "Wird benötigt"; on Fassade reinigen (often from a lift or the
    # ground) an "Auf Wunsch" offer, removed by the answers without one.
    for key in ("maler.fassade", "maler.wdvs"):
        j = _job(by_key, key)
        j.operations = list(j.operations) + geruest_ops()
        j.guided_form = [geruest_question() if q.key == "geruest" else q
                         for q in j.guided_form] + geruest_extras()
    j = _job(by_key, "maler.fassade_reinigen")
    j.operations = list(j.operations) + geruest_ops(optional=True)
    j.guided_form = [replace(q, affects="variant",
                             note_if={**q.note_if, "nicht_noetig": "leiter_grenze"},
                             drops={"bauseits": list(GERUEST_OP_KEYS),
                                    "nicht_noetig": list(GERUEST_OP_KEYS)})
                     if q.key == "geruest" else q for q in j.guided_form]

    # maler-07, -08: façade paint and damage. The fixed "Ausbesserungen
    # nicht enthalten" note becomes the default answer's note.
    j = _job(by_key, "maler.fassade")
    j.note_keys = [n for n in j.note_keys if n != "fassade_ausbessern"]
    j.operations = list(j.operations) + [replace(o) for o in FASSADE_REPAIR_OPS]
    # The storey answer printed "Gerüst nicht im Angebot enthalten" over a
    # priced scaffold; the Gerüst answer says what is in the price now.
    j.guided_form = [replace(q, note_if={}) if q.key == "hoehe" else q
                     for q in j.guided_form]
    j.guided_form += [replace(Q_FASSADENFARBE), replace(Q_SCHAEDEN_AUSSEN),
                      replace(Q_SCHADFLAECHE)]

    # maler-05, -06, -21 on the three interior paint jobs.
    for key in ("maler.innenanstrich", "maler.decke", "maler.wohnung_komplett"):
        j = _job(by_key, key)
        j.guided_form = list(j.guided_form) + [replace(Q_FARBSYSTEM), replace(Q_FARBTON),
                                               replace(Q_STUCK)]
    # maler-16: the Q2 line the new Untergrund answer adds (apply_priced).
    for key, factor in (("maler.innenanstrich", 1.0), ("maler.decke", 1.0),
                        ("maler.wohnung_komplett", 3.2), ("maler.treppenhaus", 1.0)):
        j = _job(by_key, key)
        j.operations = list(j.operations) + [_q2_op(factor)]

    # maler-09: counts on the whole flat.
    j = _job(by_key, "maler.wohnung_komplett")
    for qk, qlabel, ok, olabel, hours, mat in WOHNUNG_COUNTS:
        j.guided_form.append(Q(qk, qlabel, "number", unit="Stk", affects="variant", default=0))
        j.operations.append(Op(ok, olabel, "Stk", hours, material_per_unit=mat,
                               waste_factor=0.10, qty_from=qk))

    # maler-15
    _job(by_key, "maler.tapezieren").guided_form.append(replace(Q_TAPETE_RAUFASER))
    _job(by_key, "maler.designtapete").guided_form.append(replace(Q_TAPETE_DESIGN))

    # maler-12, -13
    j = _job(by_key, "maler.holzschutz")
    j.operations = list(j.operations) + [replace(o) for o in HOLZ_OPS]
    j.guided_form = list(j.guided_form) + [replace(Q_HS_SYSTEM)]

    # maler-14
    j = _job(by_key, "maler.bodenbeschichtung")
    j.operations = list(j.operations) + [replace(o) for o in BB_OPS]
    j.guided_form = list(j.guided_form) + [replace(Q_BB_SYSTEM)]


def apply_priced(jobs) -> None:
    """What needs the answer tables of `pricing.apply` in place."""
    by_key = {j.key: j for j in jobs}

    # maler-16: "Gipskarton roh" adds the Q2 joints. Written here because
    # the shared `untergrund` entry of pricing.py sets every job's `adds`.
    for key in ("maler.innenanstrich", "maler.decke", "maler.wohnung_komplett",
                "maler.treppenhaus"):
        q = _q(_job(by_key, key), "untergrund")
        q.options = list(q.options) + [GK_ROH]
        q.adds = {**q.adds, GK_ROH[0]: ["q2_fugen"]}

    # Paint-only scopes where a job now has more than one material line: the
    # substrate, nicotine, colour change, height and furniture answers price
    # the walls and their paint, not a door, a radiator or a Q2 joint.
    # Before this package each of these jobs had a single material line and
    # the wall operations only, so every state priced before is unchanged.
    walls = {"maler.innenanstrich": ["abdecken", "anstrich2"],
             "maler.decke": ["abdecken", "anstrich2"],
             "maler.wohnung_komplett": WOHNUNG_WALL_OPS,
             "maler.treppenhaus": ["abdecken", "anstrich2"]}
    for key, wall_ops in walls.items():
        j = _job(by_key, key)
        for q in j.guided_form:
            if q.key in ("untergrund", "nikotin", "farbwechsel", "raumhoehe", "moebel",
                         "farbsystem", "farbton"):
                if q.uplift:
                    q.uplift_ops = {a: list(wall_ops) for a, r in q.uplift.items() if r}
                if q.material_uplift:
                    q.material_uplift_ops = {a: ["farbe"] for a, r in q.material_uplift.items()
                                             if r}

    # The façade jobs' material answers price their own product, not the
    # scaffold rent or the repair render (harness: material uplift scoped).
    j = _job(by_key, "maler.fassade")
    q = _q(j, "untergrund_aussen")
    q.material_uplift_ops = {a: ["abdecken", "fassadenfarbe"] for a in q.material_uplift}
    j = _job(by_key, "maler.fassade_reinigen")
    # Dirt scales the cleaner, not the film over the windows.
    q = _q(j, "verschmutzung")
    q.material_uplift_ops = {a: ["mat"] for a in q.material_uplift}
    j = _job(by_key, "maler.wdvs")
    for qk in ("daemmstoff", "staerke"):
        q = _q(j, qk)
        q.material_uplift_ops = {a: ["mat"] for a in q.material_uplift}

    # garten-14: Terrassendielen on Holzschutz. The shared `bauteil` entry
    # of pricing.py writes this question's tables, so the answer is added
    # here. The Lasur lines and the hand preparation make way for sanding
    # and oil; the fence and carport answers scale the Lasur material only.
    j = _job(by_key, "maler.holzschutz")
    q = _q(j, "bauteil")
    q.options = list(q.options) + [TERRASSE]
    q.drops = {**q.drops, TERRASSE[0]: ["vorbereiten", "lasieren", "mat"]}
    q.adds = {**q.adds, TERRASSE[0]: ["dielen_schleifen", "oelen", "oel_mat"]}
    q.note_if = {**q.note_if, TERRASSE[0]: "oel_intervall"}
    q.material_uplift_ops = {a: ["mat"] for a in q.material_uplift}
    q.help_de = (q.help_de + " Terrassendielen: die begehbare Fläche.").strip()
    q = _q(j, "anstriche")
    q.material_uplift_ops = {a: ["mat", "oel_mat"] for a in q.material_uplift}


def apply_bands(jobs) -> None:
    """Bands once the scaffold is in the façade price, the bands per
    answer and the DE fit of geruest.standard (after de_bands)."""
    by_key = {j.key: j for j in jobs}
    j = _job(by_key, "maler.fassade")
    # With the scaffold. AT daibau "Fassade streichen ... inkl.
    # Fassadengerüst" 18-44 EUR/m² (the band the job carried before it was
    # stated net of the scaffold). DE: aroundhome 31-72 incl. Gerüst and
    # clean-invoice 30-55 incl. Gerüst (both in sources.py), read together.
    # Without it (bauseits, Leiter), the bands the job had until now.
    old_at, old_de = j.market_band_at, j.market_band_de
    j.market_band_at, j.market_band_de = (18, 44), (30, 72)
    j.band_by_answer = {**(j.band_by_answer or {}), "geruest": {
        "bauseits": {"AT": tuple(old_at), "DE": tuple(old_de)},
        "nicht_noetig": {"AT": tuple(old_at), "DE": tuple(old_de)}}}
    # WDVS: the published 120-220 / 150-200 EUR/m² include the scaffold, and
    # the job's 105-160 / 110-170 (sources.py, de_bands.py) hold with it;
    # bauseits keeps the same band.
    j = _job(by_key, "maler.wdvs")
    j.band_by_answer = {**(j.band_by_answer or {}), "geruest": {
        "bauseits": {"AT": tuple(j.market_band_at), "DE": tuple(j.market_band_de)}}}
    # Betonfarbe on the floor coating: daibau 9-20 EUR/m² (AT; DE none).
    j = _job(by_key, "maler.bodenbeschichtung")
    j.band_by_answer = {**(j.band_by_answer or {}), "bb_system": {
        "betonfarbe": {"AT": (9, 20), "DE": None}}}
    # geb-14 / maler-01: the stand-alone scaffold in Germany. meister-job.de
    # (Stand 2.9.2026) works the example "200 m² × 8,50 €/m² = 1.700 €"
    # net, inside its 5-9 EUR/m² incl. four weeks; the job opened at 9.76
    # (190 m²). A DE hours factor of 0.85 on the build-up, strike and
    # transport hours lands it at 8.56 at 200 m² and 8.63 at 190; the rent
    # line and Austria are unchanged.
    j = _job(by_key, "geruest.standard")
    assert not j.hours_factor, "geruest.standard already carries an hours factor"
    j.hours_factor = {"DE": 0.85}
    # Metallzaun: daibau 19.50-35 (AT).
    j = _job(by_key, "maler.metall_lackieren")
    j.band_by_answer = {"ml_bauteil": {"zaun": {"AT": (19.5, 35), "DE": None}}}
    # Dachuntersicht in Fassadenfarbe: daibau 18.70-33 (AT).
    j = _job(by_key, "maler.dachuntersicht")
    j.band_by_answer = {"du_material": {"putz_beton": {"AT": (18.7, 33), "DE": None}}}
