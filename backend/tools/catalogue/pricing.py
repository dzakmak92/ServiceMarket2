"""What each answer in the guided form costs.

Until now, nothing. The estimator read the quantity, condition, access and the
Notdienst flag; every other question was recorded, printed on the quote as an
assumption, and absent from the number underneath it. Measured on
`maler.innenanstrich`: all five Untergrund options moved the price by exactly
€0 while Zustand moved it by €307. So a painter who answered "Altbau, Leim-
oder Kalkfarbe" — which means washing every wall down to the plaster before a
brush is lifted — was quoted the price for an intact wall, and the quote said
in words that the wall was not intact.

That is the gap this file closes. Each entry says what one answer adds to the
hours, to the material, or to the scope, and `services/estimator.py` reads it.

**How to read a number here.** `("altbau_leimfarbe", (0.35, 0.60))` means that
answer adds 35–60 % to the labour of the whole job, additively, in the same
pool as condition and access — never multiplied, because stacking multipliers
is what produced v0's 5.7x worst case. The two ends are the honest spread, not
a confidence interval.

**Where the numbers come from.** Trade practice and the physical content of
the work: a third coat is roughly half a coat's labour again; a rippled cast
radiator has three times the surface of a flat panel; dry-strippable fleece
wallpaper comes off in sheets and painted-over woodchip does not. They are
reasoned, not sourced from a price radar, and they are deliberately conserv-
ative — the catalogue's `confidence` field already says which *bands* are
corroborated, and none of these uplifts is. A pro who disagrees is right, and
the range is wide enough to say so.

**The default answer is always absent.** Every market band in the catalogue is
validated with no answers given, so an uplift on a default would invalidate the
band it was checked against. `schema.validate_questions` fails the build on it,
which is why several entries below carry a *negative* uplift instead: where the
catalogue's default is the harder case — a hedge cut on both sides, a badly
weathered window, mould over half a square metre — the cheaper answers are the
ones that move.
"""
from dataclasses import replace

# Keyed either by question key, which applies wherever that question appears,
# or by "job.key/question.key" for the one job that needs to differ. Job-
# specific entries win. Each value is a dict of the four fields a Question
# carries: uplift, material_uplift, drops, drops_disposal.

def _u(**kw):
    """One entry, written as uplift=..., material=..., drops=..., no_disposal=..."""
    return {"uplift": kw.get("uplift", {}),
            "material_uplift": kw.get("material", {}),
            "drops": kw.get("drops", {}),
            "drops_disposal": kw.get("no_disposal", {}),
            "uplift_void_if": kw.get("void_if", {}),
            "adds": kw.get("adds", {}),
            # Wave D (gar-12): the share the answer adds to the tonnage.
            "debris_uplift": kw.get("debris", {})}


PRICING: dict[str, dict] = {

    # ══ Maler ═══════════════════════════════════════════════════════════

    # The substrate is the single biggest thing a painter's estimate gets
    # wrong, and it was worth nothing. Leimfarbe is the extreme: it cannot be
    # painted over at all, and the note attached to it already said so.
    "untergrund": _u(
        uplift={"gipskarton_neu": (0.00, 0.05),
                "raufaser": (0.00, 0.03),
                "altbau_leimfarbe": (0.35, 0.60),
                "schadhaft": (0.20, 0.40)},
        material={"gipskarton_neu": (0.05, 0.15),
                  "altbau_leimfarbe": (0.15, 0.30),
                  "schadhaft": (0.10, 0.25)}),

    # Furniture was `affects="note"` and cost nothing. Moving a fully furnished
    # room, covering it and uncovering it daily is the most reliable half-day
    # of unbilled work in the trade.
    #
    # But only in a room the condition answer calls empty. "Renovierung,
    # bewohnt" and "Altbau, bewohnt" already add 30-75 % labour and up to
    # 2,5 h of setup for exactly this — covering, moving, tidying daily — so
    # "Voll möbliert" on top of them counted the same furniture twice.
    "moebel": _u(uplift={"teilweise": (0.06, 0.12), "voll": (0.15, 0.28)},
                 void_if={"condition": ["renovierung_bewohnt", "altbau_bewohnt"]}),

    # Both of these mean an extra coat, and one of them means a different
    # product. The notes promised them; the totals did not contain them.
    "nikotin": _u(uplift={"True": (0.10, 0.18)},
                  material={"True": (0.20, 0.40)}),
    "farbwechsel": _u(uplift={"True": (0.28, 0.40)},
                      material={"True": (0.30, 0.45)}),

    # Reasoned the same way as `maler.fassade/hoehe`, and deliberately on the
    # same ladder: one step of extra height is 8-15 %, two is 18-32 %. Nothing
    # here is sourced from a price book — see the note at the top of this file
    # — and the default, 2,60 m, carries nothing, because an uplift on a
    # default would invalidate the market band it was validated against.
    "raumhoehe": _u(uplift={"bis_3_20": (0.08, 0.15), "ueber_3_20": (0.18, 0.32)}),

    "tapetenart": _u(uplift={"raufaser_mehrfach": (0.30, 0.55),
                             "vlies": (-0.35, -0.20),
                             "papier_alt": (0.45, 0.80)}),
    "ansatz": _u(uplift={"ohne": (-0.08, -0.04), "versetzt": (0.10, 0.18)},
                 material={"ohne": (-0.05, -0.02), "versetzt": (0.10, 0.20)}),
    # The customer is buying the paper. It is the whole material line.
    "material_bauseits": _u(drops={"True": ["mat"]}),

    # Both carry the Grundierung that left the base operations (mal-06):
    # 0.30-0.55 h on 1.65-3.15 h of base work is +17-18 %.
    "altlack": _u(uplift={"abblaetternd": (0.52, 0.78),
                          "furnier_roh": (0.32, 0.48)},
                  material={"furnier_roh": (0.10, 0.20)}),
    # A ribbed radiator has roughly three times the surface of a flat panel and
    # every bit of it is brush work.
    "maler.heizkoerper_lackieren/typ": _u(
        uplift={"rippen": (0.35, 0.60), "guss_alt": (0.50, 0.85)}),
    "maler.holzfenster_streichen/zustand_holz": _u(
        # "gut" is the default and the base since mal-04; the other two are
        # the old spread restated against it. Wave C: plus the Holzgrundierung
        # that left the base operations (0.15-0.35 h on about 1.8 h of base
        # work, +8-20 %), as `altlack` carries it on the door.
        uplift={"verwittert": (0.20, 0.40), "schaeden": (0.50, 0.95)},
        material={"verwittert": (0.10, 0.20), "schaeden": (0.15, 0.30)}),

    # ── Wave C, Maler ──
    # The answers the review asked for (catalogue/maler jobs.md §3, §7, §9-11,
    # §16, §18). Reasoned like the rest of this file unless a source is named.
    # Wohnung komplett derives wall and ceiling area from the floor area at
    # about 3.2x, which holds at 2.5-2.6 m. The review: higher rooms scale
    # the walls by x1.25 / x1.45. Walls are about 45 % of the job's hours and
    # about 70 % of its paint, so +11 % / +20 % labour and +12-20 % / +25-35 %
    # material for the area, plus the height ladder above (+8-15 % / +18-32 %).
    "maler.wohnung_komplett/raumhoehe": _u(
        uplift={"bis_3_20": (0.19, 0.26), "ueber_3_20": (0.38, 0.52)},
        material={"bis_3_20": (0.12, 0.20), "ueber_3_20": (0.25, 0.35)}),
    # Q_UNTERGRUND without "Raufaser, gestrichen" (mal-14).
    "maler.tapezieren/untergrund": _u(
        uplift={"gipskarton_neu": (0.00, 0.05),
                "altbau_leimfarbe": (0.35, 0.60),
                "schadhaft": (0.20, 0.40)},
        material={"gipskarton_neu": (0.05, 0.15),
                  "altbau_leimfarbe": (0.15, 0.30),
                  "schadhaft": (0.10, 0.25)}),
    # Door: one side about 40 % less (jobs.md §9); a panelled or glazed leaf
    # +30-50 % (same).
    "maler.tuer_lackieren/seiten": _u(uplift={"einseitig": (-0.45, -0.35)},
                                      material={"einseitig": (-0.45, -0.35)}),
    "tuerart": _u(uplift={"kassette_glas": (0.30, 0.50)},
                  material={"kassette_glas": (0.10, 0.25)}),
    # Window: two sashes x1.5, Kastenfenster x2.3 (jobs.md §11); one side
    # like the door, the weather side being the heavier half.
    "fenstertyp": _u(uplift={"zweifluegelig": (0.40, 0.60), "kastenfenster": (1.10, 1.50)},
                     material={"zweifluegelig": (0.40, 0.60), "kastenfenster": (1.10, 1.50)}),
    "maler.holzfenster_streichen/seiten": _u(
        uplift={"nur_aussen": (-0.40, -0.30), "nur_innen": (-0.55, -0.45)},
        material={"nur_aussen": (-0.40, -0.30), "nur_innen": (-0.55, -0.45)}),
    # Radiator longer than 1 m: +40-70 % (jobs.md §10).
    "maler.heizkoerper_lackieren/baulaenge": _u(uplift={"ueber_1m": (0.40, 0.70)},
                                              material={"ueber_1m": (0.40, 0.70)}),
    "maler.holzschutz/zustand_holz": _u(
        uplift={"neu": (-0.15, -0.08), "lasiert_intakt": (-0.12, -0.06)}),
    "maler.strukturputz/art": _u(
        uplift={"rollputz": (-0.15, -0.10), "spachtel_dekor": (0.35, 0.65)},
        material={"rollputz": (-0.10, -0.05), "spachtel_dekor": (0.20, 0.45)}),
    "maler.risse_sanieren/art": _u(
        uplift={"setzriss": (0.40, 0.80), "anschlussfuge": (0.10, 0.25)}),
    "untergrund_aussen": _u(
        uplift={"putz_kreidend": (0.15, 0.30), "wdvs_bestand": (0.05, 0.12),
                "sichtbeton": (0.10, 0.25)},
        material={"putz_kreidend": (0.15, 0.30), "sichtbeton": (0.10, 0.20)}),
    "maler.fassade/hoehe": _u(uplift={"bis_4": (0.08, 0.15), "ueber_4": (0.18, 0.32)}),
    # Wave C (mal-10): dust needs no biocide, so "Staub" drops that step and
    # most of the material instead of a blanket labour discount.
    "maler.fassade_reinigen/verschmutzung": _u(
        uplift={"staub": (-0.10, -0.05), "graffiti": (0.40, 0.90)},
        material={"staub": (-0.50, -0.30), "graffiti": (0.50, 1.20)},
        drops={"staub": ["biozid"]}),
    "daemmstoff": _u(uplift={"mineralwolle": (0.10, 0.18), "holzfaser": (0.12, 0.22)},
                     material={"mineralwolle": (0.25, 0.45), "holzfaser": (0.35, 0.70)}),
    "staerke": _u(material={"12": (-0.10, -0.06), "20": (0.12, 0.20)}),
    "untergrund_boden": _u(
        uplift={"beton_neu": (-0.10, -0.05), "estrich": (0.00, 0.08),
                "beschichtet": (0.35, 0.70)}),
    "feuchte": _u(uplift={"True": (0.15, 0.30)}, material={"True": (0.25, 0.50)}),
    # Default is True — the catalogue prices the containment case. Below the
    # threshold there is no Abschottung. Wave C (mal-07): the answer is now
    # derived from the area (`derive`), and "no" drops the step it means
    # rather than discounting every line.
    "umfang_gross": _u(drops={"False": ["abschotten"]},
                       material={"False": (-0.35, -0.20)}),

    # ══ Fliesen und Boden ═══════════════════════════════════════════════

    # fl-07: floorboards price an Entkopplungsmatte as a position of its own
    # (`entkopplung`, `requires`), which is what this +25-45 % / +15-35 %
    # stood in for; kept as well it would count the mat twice.
    "fliesen.verlegen_boden/untergrund": _u(
        uplift={"estrich_neu": (0.00, 0.05), "fliesen_bestand": (0.10, 0.20),
                "unbekannt": (0.05, 0.15)},
        material={"fliesen_bestand": (0.05, 0.15)},
        adds={"holzdielen": ["entkopplung"]}),
    "fliesen.grossformat/untergrund": _u(
        uplift={"estrich_neu": (0.00, 0.05), "fliesen_bestand": (0.10, 0.20),
                "unbekannt": (0.05, 0.15)},
        material={"fliesen_bestand": (0.05, 0.15)},
        adds={"holzdielen": ["entkopplung"]}),
    # The wall, mosaic and wet-area list. Plasterboard in a wet room needs a
    # board change or a full seal, and tiling onto tile needs a bonding primer.
    "fliesen.verlegen_wand/untergrund": _u(
        uplift={"gipskarton": (0.05, 0.15), "fliesen_bestand": (0.12, 0.22),
                "unbekannt": (0.05, 0.15)},
        material={"gipskarton": (0.05, 0.20), "fliesen_bestand": (0.05, 0.15)}),
    "fliesen.mosaik/untergrund": _u(
        uplift={"gipskarton": (0.05, 0.15), "fliesen_bestand": (0.12, 0.22),
                "unbekannt": (0.05, 0.15)},
        material={"gipskarton": (0.05, 0.20), "fliesen_bestand": (0.05, 0.15)}),
    "fliesen.abdichtung/untergrund": _u(
        uplift={"gipskarton": (0.08, 0.18), "fliesen_bestand": (0.10, 0.20),
                "unbekannt": (0.05, 0.15)},
        material={"gipskarton": (0.10, 0.25)}),
    "fliesen.treppe/untergrund": _u(
        uplift={"estrich_stufen": (-0.10, -0.05), "fliesen_bestand": (0.15, 0.30),
                "holz": (0.30, 0.55), "unbekannt": (0.05, 0.15)},
        material={"holz": (0.15, 0.35)}),
    # Boden: the same list, and the same physical reasons.
    "boden.laminat/untergrund": _u(
        uplift={"fliesen_bestand": (0.05, 0.12), "holzdielen": (0.15, 0.30),
                "unbekannt": (0.05, 0.15)}),
    # inn-03: the Spachtel position is what these three answers add.
    "boden.vinyl/untergrund": _u(
        uplift={"fliesen_bestand": (0.08, 0.18), "holzdielen": (0.20, 0.40),
                "unbekannt": (0.05, 0.15)},
        adds={"fliesen_bestand": ["spachteln"], "holzdielen": ["spachteln"],
              "unbekannt": ["spachteln"]}),
    "boden.parkett/untergrund": _u(
        uplift={"fliesen_bestand": (0.10, 0.22), "holzdielen": (0.20, 0.40),
                "unbekannt": (0.05, 0.15)}),
    "boden.teppich/untergrund": _u(
        uplift={"fliesen_bestand": (0.05, 0.12), "holzdielen": (0.12, 0.25),
                "unbekannt": (0.05, 0.15)}),
    "boden.ausgleich/untergrund": _u(
        uplift={"fliesen_bestand": (0.08, 0.18), "holzdielen": (0.20, 0.40),
                "unbekannt": (0.08, 0.20)}),

    # Diagonal and pattern laying: more cuts, more waste. The note already said
    # "Verschnitt ist mit dem angegebenen Prozentsatz kalkuliert. Diagonal- oder
    # Musterverlegung erhöht den Verschnitt" — and then did not increase it.
    "verlegeart": _u(uplift={"diagonal": (0.10, 0.18), "muster": (0.20, 0.35)},
                     material={"diagonal": (0.06, 0.12), "muster": (0.10, 0.20)}),
    # Two different questions share the key `verlegung`. Vinyl defaults to
    # click-fit and teppich to loose-laid, so on both it is gluing that costs.
    "boden.vinyl/verlegung": _u(uplift={"vollflaechig": (0.15, 0.30)},
                                material={"vollflaechig": (0.15, 0.30)}),
    # Carpet defaults to fully bonded, so it is loose-laying that saves.
    "boden.teppich/verlegung": _u(uplift={"lose": (-0.25, -0.15)},
                                  material={"lose": (-0.25, -0.15)}),
    # Small rooms, more cuts around fittings, and outdoors adds frost detailing.
    "raum": _u(uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20),
                       "aussen": (0.12, 0.25)}),
    "format": _u(uplift={"100x100": (0.05, 0.12), "120x240": (0.25, 0.45)},
                 material={"120x240": (0.10, 0.20)}),
    # fl-05: "Dünnbett" removes the mortar-bed position and its debris
    # instead of discounting the Dickbett hours by a percentage.
    "bett": _u(uplift={"dickbett": (0.30, 0.55)}, drops={"duennbett": ["moertelbett"]}),
    "zustand_belag": _u(uplift={"leicht": (-0.18, -0.10), "lack_alt": (0.20, 0.40)}),
    "oberflaeche": _u(uplift={"oel": (0.08, 0.18)}, material={"oel": (0.10, 0.25)}),
    # Default is the thinnest pour, so both other answers add.
    "boden.ausgleich/hoehe": _u(
        uplift={"bis_15": (0.15, 0.30), "ueber_15": (0.40, 0.75)},
        material={"bis_15": (0.35, 0.70), "ueber_15": (0.90, 1.80)}),
    "beanspruchung": _u(uplift={"w1": (-0.15, -0.08), "w3": (0.25, 0.45)},
                        material={"w1": (-0.15, -0.08), "w3": (0.20, 0.40)}),
    # fl-04: "nur Silikon" is `fliesen.silikonfugen`, not an answer here.
    "umfang": _u(uplift={"teilweise": (-0.25, -0.15)}),
    # The riser is a position of its own now (fl-10); no riser drops it.
    "setzstufe": _u(drops={"False": ["setz"]},
                    material={"False": (-0.25, -0.15)}),
    # fl-03: neither Stelzlager nor Splitt has a bonded Abdichtung or a
    # Drainmörtel bed. Pedestal laying is -30-40 % labour (no mortar, no
    # slurry, no grout; review): dropping `abdichten` is about -20 % of the
    # labour, the uplift the rest. 4-5 pedestals per m² keep the +10-25 %.
    "aufbau": _u(uplift={"stelzlager": (-0.20, -0.12), "splitt": (-0.05, 0.00)},
                 material={"stelzlager": (0.10, 0.25)},
                 drops={"stelzlager": ["abdichten", "drainmoertel"],
                        "splitt": ["abdichten", "drainmoertel"]}),
    # ── Wave C, Fliesen und Boden ─────────────────────────────────────
    # A wall job offers no outdoor answer (fl-02); same uplifts otherwise.
    "fliesen.verlegen_wand/raum": _u(uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20)}),
    # fl-01: a bathroom floor adds the Verbundabdichtung (REPORT 4.2);
    # the uplifts are those of the shared `raum` entry.
    "fliesen.verlegen_boden/raum": _u(uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20),
                                              "aussen": (0.12, 0.25)},
                                      adds={"bad": ["abdichtung"]}),
    "fliesen.grossformat/raum": _u(uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20),
                                           "aussen": (0.12, 0.25)},
                                   adds={"bad": ["abdichtung"]}),
    "fliesen.mosaik/raum": _u(uplift={"kueche": (0.05, 0.10), "bad": (0.10, 0.20),
                                      "aussen": (0.12, 0.25)},
                              adds={"bad": ["abdichtung"]}),
    # fl-03: no fall means building one (REPORT 4.2).
    "fliesen.terrasse/gefaelle_vorhanden": _u(adds={"False": ["gefaelle"]}),
    # inn-02: Massivparkett is sanded and sealed after laying.
    "boden.parkett/parkettart": _u(adds={"massiv": ["schleifen"]}),
    "boden.parkett_schleifen/sockelleisten": _u(adds={"True": ["leisten"]}),
    # fl-08: chiselling round heating pipes, by hand and slower (review).
    "fbh_rohre": _u(uplift={"True": (0.15, 0.30)}),
    # fl-04: joint length per m² is about 13 lfm at 15x15 and 5 at 30x60. The
    # review's +60-120 % / -25-35 % on ausfräsen and verfugen, which are
    # about 80 % of this job's labour, applied to all of it.
    "fliesen.fugen_sanieren/fliesenformat": _u(
        uplift={"klein": (0.50, 0.95), "gross": (-0.28, -0.20)}),
    # fl-12: fungicide pre-treatment and drying (review).
    "fliesen.silikonfugen/schimmel": _u(uplift={"True": (0.10, 0.20)},
                                        material={"True": (0.30, 0.30)}),
    # fl-09: a customer's own tile is not charged; a rapid-set adhesive
    # grouts on the day and saves the second visit.
    "ersatz_vorhanden": _u(drops={"True": ["fliese"]}),
    "termine": _u(drops={"schnellkleber": ["zweiter_termin"]}),
    # fl-10: hausjournal 2021 has a curved stair at 3.7x a straight one; the
    # review's spread per shape.
    "treppenform": _u(uplift={"viertel": (0.25, 0.40), "gewendelt": (0.50, 0.90)}),
    # Grossformat on a wall: supports and a Saugheber (review, +20-35 %).
    "fliesen.grossformat/wand_boden": _u(uplift={"wand": (0.20, 0.35)}),
    # Epoxidharzfuge (skylinebau +22-45 EUR/m²): see fliesen.mosaik.
    "fliesen.mosaik/fuge": _u(uplift={"epoxid": (0.25, 0.40)},
                              material={"epoxid": (1.00, 1.50)}),
    # inn-04: restated against click laminate, the default. Kleberreste is a
    # position the glued answers add (`requires` on the operation).
    # Hidden trades (inn-10..13).
    "trockenbau.staenderwand/beplankung": _u(uplift={"einfach": (-0.23, -0.17)},
                                             material={"einfach": (-0.23, -0.17)}),
    "abriss.estrich/estrichart": _u(uplift={"verbund": (0.50, 1.00)}),
    "abriss.nichttragende_wand/wandart": _u(drops={"staenderwand": ["abbruch"]},
                                            adds={"staenderwand": ["rueckbau_gk"]}),
    "trockenbau.staenderwand/qstufe": _u(adds={"q3": ["q3"], "q4": ["q3", "q4"]}),
    # sanier.de 27.10.2025 (netto): nichttragend ab 80, tragend ab 400 EUR/m²
    # labour. No shoring on a non-bearing wall, and less breaking.
    "maurer.durchbruch/wand": _u(uplift={"nichttragend": (-0.45, -0.30)},
                                 drops={"nichttragend": ["statik"]}),
    "boden.belag_entfernen/belagsart": _u(
        uplift={"teppich_geklebt": (0.25, 0.50), "pvc_geklebt": (0.40, 0.80),
                "parkett_geklebt": (1.00, 1.60)},
        adds={"teppich_geklebt": ["kleberreste"], "pvc_geklebt": ["kleberreste"],
              "parkett_geklebt": ["kleberreste"]}),

    # ══ Garten ══════════════════════════════════════════════════════════

    # The note has always read "der Entsorgungsanteil entfällt". Now it does.
    "gruenschnitt": _u(no_disposal={"verbleibt": ["schnittgut", "abrechen",
                                                  "zusammen", "gruenschnitt",
                                                  "haeckseln"]}),
    "aushub_abtransport": _u(no_disposal={"verbleibt": ["aushub"]}),
    # The trunk stays as firewood: the cutting happens, the tip fee does not
    # (S4: keeping the wood lowers the cost; gar-16).
    "garten.baumfaellung/holz": _u(no_disposal={"verbleibt": ["aufarbeiten"]}),

    "garten.hecke_schnitt/hoehe": _u(
        uplift={"bis_150": (-0.20, -0.12), "ueber_250": (0.25, 0.50)}),
    # gar-12 (Wave D): one side of a hedge is half the clippings, so the
    # tonnage halves with it (the labour keeps the reach to the top).
    "seiten": _u(uplift={"einseitig": (-0.35, -0.25)},
                 debris={"einseitig": (-0.50, -0.50)}),
    # gar-06: a fruit tree reachable from the ground at 80-250 EUR, a tree
    # over 10 m at 700-2,000 (daibau gartnerei 29.05.2026). The big tree
    # brings a day of Hubarbeitsbühne (430 EUR net, garten-kalb.de, gar-01);
    # where the crew climbs instead, the pro takes the line out.
    # gar-12 (Wave D): the cuttings follow the crown, so the tonnage moves
    # with the same shares as the hours (gar-06: "debris by size").
    "garten.baumschnitt/groesse": _u(
        uplift={"obstbaum": (-0.50, -0.40), "gross": (1.20, 2.00)},
        adds={"gross": ["buehne"]},
        debris={"obstbaum": (-0.50, -0.40), "gross": (1.20, 2.00)}),
    "garten.baumfaellung/groesse": _u(
        uplift={"bis_8": (-0.30, -0.20), "ueber_15": (0.40, 0.75)},
        adds={"ueber_15": ["buehne"]},
        debris={"bis_8": (-0.30, -0.20), "ueber_15": (0.40, 0.75)}),
    "umfeld": _u(uplift={"frei": (-0.30, -0.20)}),
    "menge": _u(uplift={"leicht": (-0.30, -0.20)}),
    "moos": _u(uplift={"False": (-0.15, -0.08)}),
    "vorbereitung": _u(uplift={"erdplanum": (-0.20, -0.12), "bauland": (0.25, 0.50)}),
    # gar-12 (Wave D): a footpath is dug shallower than a drive, about 0.7x
    # the spoil (the review's factor).
    "belastung": _u(uplift={"fussweg": (-0.20, -0.12), "lkw": (0.30, 0.55)},
                    material={"fussweg": (-0.15, -0.10), "lkw": (0.25, 0.50)},
                    debris={"fussweg": (-0.30, -0.30)}),
    "garten.zaun/hoehe": _u(uplift={"100": (-0.10, -0.06), "200": (0.12, 0.22)},
                            material={"100": (-0.15, -0.10), "200": (0.18, 0.30)}),
    "garten.sichtschutz/hoehe": _u(uplift={"150": (-0.08, -0.04), "200": (0.10, 0.18)},
                                   material={"150": (-0.12, -0.08), "200": (0.12, 0.22)}),
    "garten.hecke_pflanzen/hoehe": _u(
        uplift={"bis_100": (-0.15, -0.10), "ueber_175": (0.20, 0.40)},
        material={"bis_100": (-0.25, -0.15), "ueber_175": (0.35, 0.70)}),
    "tiefe": _u(uplift={"bis_60": (-0.20, -0.12), "ueber_100": (0.30, 0.55)}),
    "funktion": _u(uplift={"stuetz": (0.25, 0.50)}, material={"stuetz": (0.20, 0.40)}),
    "bepflanzung": _u(uplift={"bodendecker": (-0.15, -0.10), "gehoelze": (0.15, 0.30)},
                      material={"bodendecker": (-0.25, -0.15), "gehoelze": (0.30, 0.60)}),
    # Without fleece and mulch the mulch line goes, not 8-20 % of the
    # planting and the substrate (gar-15).
    "vlies": _u(drops={"False": ["mulch"]}),
    # Manual watering needs no controller: the once-per-system line goes
    # (gar-03). "smart" keeps its old reasoned surcharge; no source prices
    # the dearer controller.
    "garten.bewaesserung/steuerung": _u(
        uplift={"manuell": (-0.15, -0.10), "smart": (0.10, 0.20)},
        material={"smart": (0.25, 0.50)},
        drops={"manuell": ["steuerung"]}),
    # 24-hour standby is a monthly fee in the market, not more clearing
    # (daibau winterdienst 2026: Bereitschaft 40-60 EUR/month; gar-04).
    "bereitschaft": _u(uplift={"werktags": (-0.25, -0.15)},
                       adds={"bereitschaft_24": ["bereitschaft"]}),
    "garten.vertikutieren/nachsaat": _u(drops={"False": ["nachsaat"]}),
    # gar-14, daibau gartnerei 29.05.2026 per m incl. plants: Hainbuche
    # 25-75, Zypresse 40-100 (the default), Kirschlorbeer 45-125, Eibe
    # 50-140. The mids differ by -20 / +15 / +25 EUR per m against Zypresse;
    # on 31 EUR of material per m that is these shares of the material.
    "garten.hecke_pflanzen/art": _u(
        material={"hainbuche": (-0.45, -0.30), "kirschlorbeer": (0.30, 0.60),
                  "eibe": (0.60, 1.00)}),
    # gar-08, daibau pflasterung 29.06.2026: old paving out 30-70 EUR/m2,
    # asphalt or concrete 40-140; edging 30-90 EUR/m (already in the default).
    "garten.pflaster/altbelag": _u(adds={"pflaster": ["altpflaster"],
                                         "asphalt_beton": ["altasphalt"]}),
    "garten.pflaster/rand": _u(drops={"vorhanden": ["rand"]}),
    "garten.terrasse_holz/untergrund": _u(drops={"platte": ["unterbau"]}),
    # gar-09, aroundhome Zaun 12.01.2026: manual gates from 550 / 1,000 /
    # 1,400 EUR, once per fence.
    "garten.zaun/tor": _u(adds={"einfluegelig": ["tor_einfluegelig"],
                                "zweifluegelig": ["tor_zweifluegelig"],
                                "schiebetor": ["tor_schiebetor"]}),
    # Wider steps are more concrete and heavier to set. Reasoned from the
    # width alone (S18's example is 80 cm): 150 cm is about 1.5x the
    # material, over 150 about 1.8-2x.
    "garten.treppe_aussen/breite": _u(
        uplift={"bis_150": (0.10, 0.20), "ueber_150": (0.25, 0.40)},
        material={"bis_150": (0.35, 0.55), "ueber_150": (0.70, 1.00)}),
    "streumittel": _u(material={"salz": (-0.15, 0.00)}),
    "garten.terrasse_holz/material": _u(
        material={"laerche": (-0.20, -0.10), "bangkirai": (0.15, 0.40)}),
    "garten.sichtschutz/material": _u(
        uplift={"holz": (-0.05, 0.00), "glas_alu": (0.15, 0.30)},
        material={"holz": (-0.20, -0.10), "glas_alu": (0.40, 0.90)}),
    "garten.treppe_aussen/material": _u(
        uplift={"betonstein": (-0.10, -0.05), "naturstein": (0.20, 0.40)},
        material={"betonstein": (-0.20, -0.10), "naturstein": (0.35, 0.80)}),
    "unterkonstruktion": _u(uplift={"splitt": (0.10, 0.20),
                                    "punktfundamente": (0.25, 0.45)},
                            material={"punktfundamente": (0.10, 0.25)}),
    # gar-12 (Wave D): the spoil follows the pit. Default 6 x 3 to 8 x 4 m at
    # 40-70 t; up to 6 x 3 is about 0.6x of that, over 8 x 4 x 1.5 m (50-65 m³
    # in situ, 100-125 t) about 1.8x — the review's factors.
    "garten.pool/groesse": _u(uplift={"klein": (-0.25, -0.15), "gross": (0.30, 0.55)},
                              material={"klein": (-0.25, -0.15), "gross": (0.35, 0.70)},
                              debris={"klein": (-0.40, -0.40), "gross": (0.80, 0.80)}),
    "technik": _u(uplift={"basis": (-0.15, -0.10), "premium": (0.20, 0.40)},
                  material={"basis": (-0.25, -0.15), "premium": (0.40, 0.80)}),
    # Cutting a lawn every week keeps it short; a fortnightly cut in high
    # season is the harder one, and a one-off on a long lawn harder still.
    "haeufigkeit": _u(uplift={"einmalig": (0.15, 0.30),
                              "woechentlich": (-0.15, -0.08)}),

    # ══ Sanitär ═════════════════════════════════════════════════════════

    # A boiler that has gone more than two years without a service is dirtier
    # inside and more often needs a seal or an electrode. The answer used to
    # attach a note saying so and add nothing; the default ("under two
    # years") stays free, so the band is unaffected. Trade reasoning.
    "sanitaer.therme_wartung/letzte": _u(uplift={"ueber_2j": (0.15, 0.30)},
                                         material={"ueber_2j": (0.15, 0.35)}),

    "montageart": _u(uplift={"stand": (-0.15, -0.08),
                             "umbau_wandhaengend": (0.60, 1.10)},
                     material={"umbau_wandhaengend": (0.50, 1.00)}),
    "spuelkasten": _u(uplift={"unterputz_neu": (0.35, 0.65), "aufputz": (-0.10, -0.05)},
                      material={"unterputz_neu": (0.40, 0.80)}),
    # Wave C (san-02): the basin is a line now, so the cabinet is priced on
    # it — WT 120-450 against a Möbelwaschtisch 350-1,000 (the review,
    # jobs.md), as a share of the job's material (45-95 + 120-450 + 60-250).
    "sanitaer.waschtisch/typ": _u(
        uplift={"moebel": (0.15, 0.30), "aufsatz": (0.10, 0.25)},
        material={"moebel": (0.69, 1.02), "aufsatz": (0.15, 0.35)}),
    "anschluesse": _u(uplift={"versetzen": (0.35, 0.65), "neu": (0.55, 1.00)},
                      material={"versetzen": (0.10, 0.25), "neu": (0.20, 0.45)}),
    # Wave C (san-18): a new flue was +20-45 % on the device and +25-50 % on
    # the hours. reduco 12/2026 prices the Abgasanlage at 600-2,500 (VAT not
    # stated, not re-opened): as a share of the job's material (device
    # 1,800-2,900 + Kondensat 40-120) that is +33-83 %, fitting included.
    "abgas": _u(uplift={"ungeklaert": (0.10, 0.25)},
                material={"neu_erforderlich": (0.33, 0.83)}),
    "standort": _u(uplift={"keller": (0.05, 0.12), "dachboden": (0.12, 0.28)}),
    # Wave C (san-07): a visible leak is neither located nor opened up — the
    # two lines go, instead of a 25-35 % discount on all of them.
    "ort": _u(uplift={"wand": (0.15, 0.30), "boden": (0.30, 0.60)},
              drops={"sichtbar": ["ortung", "oeffnen"]}),
    "absperrventil": _u(uplift={"False": (0.15, 0.35)}),
    "sanitaer.spuelkasten/typ": _u(uplift={"ap": (-0.25, -0.15)}),
    "sanitaer.therme_wartung/typ": _u(uplift={"brennwert": (0.10, 0.20)}),
    "sanitaer.rohrreinigung_waschbecken/art": _u(uplift={"kueche": (0.10, 0.25)}),
    "sanitaer.rohrreinigung_wc/umfang": _u(uplift={"mehrere": (0.45, 0.90)}),
    "sanitaer.dichtheitspruefung/umfang": _u(uplift={"haus": (0.50, 1.00)}),
    "sanitaer.bad_basis/leitungen": _u(uplift={"True": (0.35, 0.70)},
                                       material={"True": (0.20, 0.45)}),
    "fliesen_alt": _u(uplift={"dickbett": (0.15, 0.30), "duennbett": (-0.10, -0.05)}),
    # Default is "nein / unbekannt" — the catalogue prices the case where the
    # floor has to come up. Confirming 12 cm of build-up is the saving.
    "aufbauhoehe": _u(uplift={"ja": (-0.35, -0.20)}, material={"ja": (-0.25, -0.12)}),
    "sanitaer.steigleitung/verlegung": _u(
        uplift={"aufputz": (-0.25, -0.15)}, material={"aufputz": (0.05, 0.15)}),
    "elektrik.steckdose/wand": _u(
        uplift={"beton": (0.25, 0.50), "hohlwand": (-0.15, -0.08)}),
    "sanitaer.duschkabine/wand": _u(uplift={"False": (0.20, 0.45)}),

    # ── Wave C, Sanitär (san-02, san-06, san-09, san-11, san-13) ─────────
    # Who supplies the product: "kunde" removes the product line of the
    # four jobs that carry one.
    "liefert": _u(drops={"kunde": ["keramik", "waschtisch", "armatur", "kabine"]}),
    # No old screen to take out.
    "alt_ausbauen": _u(drops={"False": ["demontage"]}),
    # The device class, on the device line: 80-120 l 400-800, up to 30 l
    # 200-400, 150-200 l 800-1,500 (the review, jobs.md), as a share of the
    # job's material (device + Sicherheitsgruppe 84).
    "sanitaer.boiler/liter": _u(material={"bis_30": (-0.45, -0.41),
                                          "150_200": (0.79, 0.83)}),
    # A Duschrinne instead of a point drain: +250-600 EUR (the review,
    # jobs.md), as a share of the job's material at the default answers.
    "sanitaer.wanne_zu_dusche/ablauf_art": _u(material={"rinne": (0.22, 0.24)}),
    "sanitaer.wanne_zu_dusche/fliesen_folgegewerk": _u(drops={"True": ["fliesen"]}),
    "sanitaer.badewanne_tausch/fliesen": _u(drops={"False": ["beiarbeiten"]}),

    # ══ Elektrik ════════════════════════════════════════════════════════

    "elektrik.steckdose/leitung": _u(uplift={"neue_zuleitung": (0.45, 0.90)},
                                     material={"neue_zuleitung": (0.30, 0.70)}),
    "elektrik.gegensprechanlage/leitung": _u(
        uplift={"nein": (0.35, 0.70)}, material={"nein": (0.25, 0.55)}),
    # elek-08: no chase on the surface or in a cavity, so the two chase
    # positions go (with their rubble) and the Kanal or Leerrohr comes in.
    # The old -20..-35 % on the hours stood in for the chase and kept it on
    # the quote; with the chase removed it would have taken it off twice.
    "elektrik.leitung_verlegen/verlegung": _u(
        drops={"hohlraum": ["schlitz", "verschliessen"],
               "aufputz": ["schlitz", "verschliessen"]},
        adds={"hohlraum": ["kanal"], "aufputz": ["kanal"]}),
    "elektrik.leitung_verlegen/untergrund": _u(
        uplift={"gipskarton": (-0.25, -0.15), "beton": (0.35, 0.70)}),
    "elektrik.wallbox/verlegung": _u(
        uplift={"unterputz": (0.20, 0.40), "erdverlegt": (0.55, 1.10)},
        material={"erdverlegt": (0.25, 0.55)}),
    # Spots are their own job (`elektrik.einbauspots`, elek-13).
    "elektrik.leuchte_montieren/art": _u(
        uplift={"haengeleuchte": (0.10, 0.20)}),
    # REPORT 4.2 / review: a house +90-150 % on the inspection hours.
    # elektroklar.at EFH 590-890 gross (492-742 net) against 329 for a flat.
    "elektrik.e_befund/objekt": _u(uplift={"haus": (0.90, 1.50),
                                           "gewerbe": (0.55, 1.10)}),
    # Labelled Einfach / Standard / Gehoben (elek-05); the keys are the tier
    # names, and the labels used to be one step off.
    "ausstattung": _u(uplift={"basic": (-0.15, -0.08), "premium": (0.35, 0.70)},
                      material={"basic": (-0.20, -0.12), "premium": (0.60, 1.20)}),
    "symptom": _u(uplift={"teilausfall": (0.15, 0.30), "flackern": (0.20, 0.40)}),
    "vernetzt": _u(uplift={"True": (0.10, 0.25)}, material={"True": (0.30, 0.60)}),
    "durchbruch": _u(uplift={"True": (0.20, 0.45)}),
    # The outdoor socket prices its wall penetration as an operation of its
    # own and defaults to needing one, so "no" removes the operation rather
    # than "yes" adding a surcharge on top of it.
    "elektrik.aussensteckdose/durchbruch": _u(drops={"False": ["durchfuehrung"]}),
    "elektrik.wallbox/fi_vorhanden": _u(drops={"True": ["fi"]}),
    # Wave C (elektrik): answers that bring in the position the job depends
    # on, instead of a note saying it is not in the quote (elek-02, elek-07,
    # elek-16, elek-05; values beside the operations in elektrik_deep.py).
    "elektrik.wallbox/verteiler_platz": _u(adds={"False": ["verteiler_erweitern"]}),
    "elektrik.wallbox/liefern": _u(adds={"True": ["geraet"]}),
    "elektrik.aussensteckdose/fi_vorhanden": _u(adds={"False": ["fi"]}),
    "elektrik.herdanschluss/vorhanden": _u(adds={"False": ["zuleitung"]}),
    "elektrik.smarthome/neutral": _u(adds={"nein": ["neutralleiter"]}),
    "elektrik.wohnung_neuinstallation/rueckbau": _u(adds={"True": ["rueckbau"]}),
    "elektrik.verteiler/uess": _u(adds={"True": ["uess"]}),
    "elektrik.einbauspots/ausschnitt": _u(drops={"vorhanden": ["bohrung"]}),
    "elektrik.einbauspots/dimmer": _u(adds={"True": ["dimmer"]}),
    # svc-09: fabric supplied by the customer removes the fabric line.
    "polster.sofa/stoff_bauseits": _u(drops={"True": ["stoff"]}),
    # Measuring time grows with the circuits; the visit, the Sichtprüfung and
    # the Protokoll do not. Roughly 0.1 h per circuit on ~2.2 h of labour at
    # the default (up to 12): ~18 circuits add a quarter to a half, ~30 add
    # most of it again. Trade reasoning, not a price book.
    "elektrik.e_befund/stromkreise": _u(uplift={"13_24": (0.20, 0.40),
                                               "ueber_24": (0.60, 1.00)}),
    # `unbekannt` is the default, so the catalogue already prices the
    # contingency; what moves is finding out it was warranted, or not.
    "altanlage": _u(uplift={"modern": (-0.12, -0.06), "mit_pe": (-0.06, 0.00),
                            "klassisch_null": (0.20, 0.40)}),

    # ══ Reinigung ═══════════════════════════════════════════════════════

    "reinigung.grundreinigung/umfang": _u(
        uplift={"mit_fenster": (0.20, 0.35), "komplett": (0.40, 0.70)},
        material={"komplett": (0.10, 0.25)}),
    "kueche_fett": _u(uplift={"True": (0.12, 0.25)}, material={"True": (0.10, 0.25)}),
    "bad_kalk": _u(uplift={"True": (0.10, 0.20)}, material={"True": (0.10, 0.25)}),
    # svc-08, meister-job.de Fensterreinigung (Stand 2.9.2026): Sprossen
    # about +30 %; Dachfenster 6-15 EUR per window against 2.50-6 for a
    # standard one-sash window (+80-150 %).
    "reinigung.fenster/art": _u(
        uplift={"sprossen": (0.25, 0.35), "dachfenster": (0.80, 1.50),
                "grossflaeche": (0.15, 0.35)}),
    "rahmen": _u(uplift={"False": (-0.25, -0.15)}),
    "bauschluss": _u(uplift={"True": (0.40, 0.80)}, material={"True": (0.30, 0.70)}),
    "geschosse": _u(uplift={"bis_6": (0.35, 0.65), "ueber_6": (0.70, 1.30)}),
    "leistungen": _u(uplift={"komplett": (0.30, 0.60), "aussen": (0.55, 1.00)},
                     material={"komplett": (0.15, 0.35), "aussen": (0.25, 0.55)}),
    "schaedling": _u(
        uplift={"ameisen": (-0.25, -0.15), "wespen": (-0.15, -0.05),
                "nager": (0.10, 0.25), "bettwanzen": (0.50, 0.95)},
        material={"ameisen": (-0.30, -0.20), "nager": (0.10, 0.25),
                  "bettwanzen": (0.40, 0.90)}),
    "befall": _u(uplift={"ein_raum": (-0.35, -0.25), "gebaeude": (0.60, 1.10)},
                 material={"ein_raum": (-0.35, -0.25), "gebaeude": (0.60, 1.10)}),
    "bauphase": _u(uplift={"grob": (-0.30, -0.20), "feinreinigung": (0.25, 0.50)},
                   material={"feinreinigung": (0.15, 0.35)}),
    "estrich_zement": _u(uplift={"False": (-0.15, -0.08)}),
    "fenster_mit": _u(uplift={"False": (-0.20, -0.12)}),
    # Porous surfaces absorb the paint; a sealed one lets it wipe off.
    "reinigung.graffiti/untergrund": _u(
        uplift={"glatt": (-0.40, -0.25), "klinker": (0.35, 0.70), "holz": (0.25, 0.55)},
        material={"glatt": (-0.30, -0.20), "klinker": (0.25, 0.55), "holz": (0.20, 0.45)}),
    "schutz": _u(uplift={"ja": (-0.45, -0.30), "unbekannt": (0.00, 0.10)},
                 material={"ja": (-0.40, -0.25)}),
    "alter": _u(uplift={"frisch": (-0.25, -0.15)}),
    "flecken": _u(uplift={"keine": (-0.20, -0.12), "stark": (0.35, 0.70)},
                  material={"keine": (-0.20, -0.12), "stark": (0.30, 0.60)}),
    "impraegnierung": _u(uplift={"True": (0.15, 0.30)},
                         material={"True": (0.35, 0.70)}),
    "reinigung.tiefgarage/verfahren": _u(
        uplift={"nass": (0.45, 0.85), "hochdruck": (0.90, 1.60)},
        material={"nass": (0.30, 0.70), "hochdruck": (0.60, 1.20)}),
    "oel": _u(uplift={"False": (-0.12, -0.06)}, material={"False": (-0.15, -0.08)}),
    "belegung": _u(uplift={"leer": (-0.20, -0.12), "belegt": (0.30, 0.60)}),
    # More often is cheaper per visit: less has accumulated since the last one.
    "frequenz": _u(uplift={"taeglich": (-0.15, -0.08), "woechentlich": (0.20, 0.40)}),
    "sanitaer_umfang": _u(uplift={"keine": (-0.15, -0.08), "mehrere": (0.25, 0.50)},
                          material={"keine": (-0.20, -0.12), "mehrere": (0.25, 0.50)}),
    "zeitfenster": _u(uplift={"tagsueber": (0.10, 0.20), "nacht": (0.15, 0.35)}),

    # ══ Fenster & Glaser (Wave C: mon-04, mon-06, mon-07) ══════════════
    #
    # Unlike the reasoned uplifts above, these are read off the sources in
    # wide2.py (SRC_FENSTER, SRC_ROLLLADEN, SRC_GLAS); a source without a VAT
    # statement is taken as gross and converted at 20 %. Material uplifts
    # act on all the job's material, so a source's EUR difference is divided
    # by the default material mid: fenster.tausch 465 EUR (element 400 +
    # Einbau 45 + Laibung 20; the Fensterbank is an answer, not a default).

    # daibau.at 2026 project ranges (VAT unstated): Kellerfenster 60x80
    # 405-675 against 1 Fenster 90x120 540-900, -25 % of the window price;
    # three doors 1500x2100/900x2150 1,890-3,150, 630-1,050 each, +17 %.
    # About -224 and +152 EUR of the 896 EUR default, on 465 EUR material.
    "fenster.tausch/groesse": _u(material={"klein": (-0.53, -0.43),
                                           "gross": (0.27, 0.39)}),
    # clean-invoice (Stand 23.12.2026, VAT unstated) per window incl. Ein- und
    # Ausbau, over Kunststoff 600-1,000: Holz 750-1,200 (+150..200), Alu
    # 1,000-1,600 (+400..600), Holz-Alu 1,100-1,700 (+500..700). Net at /1.2
    # and over 465 EUR material. daibau's +30 / +60 / up to +100 % points the
    # same way on the whole window price.
    "fenster.tausch/rahmen": _u(material={"holz": (0.27, 0.36),
                                          "alu": (0.72, 1.08),
                                          "holz_alu": (0.90, 1.25)}),
    # clean-invoice: 3-fach costs 80-150 more per window than 2-fach
    # (67-125 net).
    "fenster.tausch/verglasung": _u(material={"zweifach": (-0.27, -0.14)}),
    # daibau.at 2026: "Tausch Doppelfenster, 1x" 1,080-1,800 against "1
    # Fenster 90x120" 540-900, twice the price. Mid about +800 EUR on 896:
    # labour (two frames out, a deeper Laibung) +150 %, material (a deeper
    # frame or Verbreiterung) +80 %.
    "fenster.tausch/kastenfenster": _u(uplift={"True": (1.20, 1.80)},
                                       material={"True": (0.60, 1.00)}),

    # clean-invoice: Vorbaurollladen 200-500 plus Motor 150-350, so the motor
    # is 41-43 % of a motorised unit; the manual one also loses the hookup.
    "fenster.rolladen/antrieb": _u(material={"gurt": (-0.43, -0.41)},
                                   drops={"gurt": ["elektro"]}),
    # aroundhome 16.05.2025: PVC from 200, Alu from 230 (+15 %).
    "fenster.rolladen/panzer": _u(material={"alu": (0.15, 0.15)}),
    # meister-job 09/2026: Panzer PVC 20-50 EUR/m². A balcony door adds about
    # 0.7 m² of curtain, 14-35 EUR on the 310 EUR element mid.
    "fenster.rolladen/groesse": _u(material={"tuer": (0.05, 0.11)}),

    # The same awning as `montage.markise`, supplied as well as fitted; the
    # answers are priced as there (`breite`, `befestigung`, `motor` below).
    "fenster.markise/bauart": _u(
        uplift={"kassette": (0.15, 0.30), "senkrecht": (-0.15, -0.08)},
        material={"kassette": (0.25, 0.50), "senkrecht": (-0.20, -0.10)}),

    # The generic `befestigung` puts +15-35 % on all material, which on a
    # supplied awning is the awning itself (+565 EUR for WDVS). Here only the
    # hours move; the WDVS consoles have no source yet (mon-13), so they are
    # not priced as a line.
    "fenster.markise/befestigung": _u(uplift={"wdvs": (0.25, 0.50),
                                              "sparren": (0.15, 0.35)}),

    # trustlocal (02.09.2026, net): 2-fach 95-140 EUR/m², 3-fach 140-220, plus
    # 35 Zuschnitt. Against 150-210 for 1.2 m²: 0.5 m² is 82-105 (-50..-45 %),
    # 2.2 m² is 244-343 (+60..+66 %), 3-fach at 1.2 m² is 203-299 (+35..+42 %).
    "glaser.scheibe/groesse": _u(material={"klein": (-0.50, -0.45),
                                           "gross": (0.60, 0.66)}),
    "glaser.scheibe/glasart": _u(material={"dreifach": (0.35, 0.42)}),

    # ══ Montage ═════════════════════════════════════════════════════════

    "form": _u(uplift={"winkel": (0.15, 0.30), "u_form": (0.25, 0.50),
                       "insel": (0.40, 0.80)}),
    "geraete": _u(uplift={"keine": (-0.20, -0.12), "voll": (0.25, 0.50)},
                  material={"keine": (-0.30, -0.20), "voll": (0.10, 0.25)}),
    "arbeitsplatte": _u(uplift={"holz": (0.20, 0.45), "stein": (0.10, 0.30)},
                        material={"holz": (0.10, 0.30)}),
    # mon-12: "Alte Küche muss zuerst raus" now brings in the `abbau`
    # operation (gated in wide3.py) instead of an hours uplift; a kitchen
    # delivered assembled skips the carcass assembly.
    "montage.kueche/lieferzustand": _u(drops={"montiert": ["aufbau"]}),
    "montage.fliegengitter/bauart": _u(
        uplift={"drehrahmen": (0.45, 0.90), "plissee": (0.30, 0.60)},
        material={"drehrahmen": (0.60, 1.20), "plissee": (0.40, 0.85)}),
    "mass": _u(uplift={"sondermass": (0.20, 0.45)},
               material={"sondermass": (0.15, 0.35)}),
    "zarge": _u(uplift={"bestand": (-0.40, -0.28), "neu_stahl": (0.35, 0.70)},
                material={"bestand": (-0.35, -0.22), "neu_stahl": (0.25, 0.55)}),
    "beschlag": _u(uplift={"False": (-0.08, -0.04)},
                   material={"False": (-0.15, -0.10)}),
    "montage.markise/bauart": _u(
        uplift={"kassette": (0.15, 0.30), "senkrecht": (-0.15, -0.08)},
        material={"kassette": (0.25, 0.50), "senkrecht": (-0.20, -0.10)}),
    "breite": _u(uplift={"bis_300": (-0.20, -0.12), "ueber_500": (0.25, 0.50)},
                 material={"bis_300": (-0.20, -0.12), "ueber_500": (0.25, 0.50)}),
    "befestigung": _u(uplift={"wdvs": (0.25, 0.50), "sparren": (0.15, 0.35)},
                      material={"wdvs": (0.15, 0.35)}),
    "motor": _u(uplift={"False": (-0.15, -0.08)}, material={"False": (-0.25, -0.15)},
                drops={"False": ["elektro"]}),
    # mon-16: hours by size on the 1.2-2.5 h mittel base, klein 0.4-0.8 h
    # (clean-invoice Kommode 30-70 gross) and gross 3-5 h.
    "montage.moebel/groesse": _u(
        uplift={"klein": (-0.68, -0.66), "gross": (1.00, 1.50)}),
    "wandbefestigung": _u(uplift={"False": (-0.10, -0.05)}),
    "montage.regal/wand": _u(
        uplift={"hohlwand": (0.10, 0.25), "porenbeton": (0.05, 0.18)},
        material={"hohlwand": (0.20, 0.45), "porenbeton": (0.10, 0.30)}),
    "montage.tv_wandhalterung/wand": _u(
        uplift={"hohlwand": (0.10, 0.25), "porenbeton": (0.05, 0.18)},
        material={"hohlwand": (0.20, 0.45), "porenbeton": (0.10, 0.30)}),
    "traglast": _u(uplift={"leicht": (-0.20, -0.12), "schwer": (0.25, 0.50)},
                   material={"leicht": (-0.20, -0.12), "schwer": (0.30, 0.60)}),
    # A snapped strap is fifteen minutes. A damaged slat curtain is a new one.
    "fehler": _u(
        uplift={"wickler": (0.25, 0.50), "welle": (0.60, 1.20),
                "panzer": (0.80, 1.50), "motor": (0.70, 1.40)},
        # On the 8-20 EUR belt base since mon-16 (was 10-45): the first three
        # keep their old EUR amounts (x1.96); a tubular motor is 90-200 EUR
        # absolute (meister-job 09/2026: Motor 100-160, up to 200).
        material={"wickler": (0.59, 1.37), "welle": (1.57, 3.14),
                  "panzer": (2.36, 4.71), "motor": (9.00, 9.50)}),
    "zugang_kasten": _u(uplift={"aussen": (0.15, 0.35), "zugeputzt": (0.60, 1.20)}),
    "montage.schliesszylinder/art": _u(
        uplift={"sicherheit": (0.05, 0.15), "knauf": (0.00, 0.10),
                "schliessanlage": (0.25, 0.55)},
        material={"sicherheit": (0.60, 1.40), "knauf": (0.20, 0.50),
                  "schliessanlage": (0.80, 1.80)}),
    "mass_bekannt": _u(uplift={"True": (-0.15, -0.08)}),
    "halterung": _u(uplift={"fix": (-0.10, -0.05), "schwenkarm": (0.15, 0.30)},
                    material={"fix": (-0.20, -0.12), "schwenkarm": (0.30, 0.60)}),
    "kabel": _u(uplift={"kanal": (0.15, 0.30), "unterputz": (0.60, 1.20)},
                material={"kanal": (0.20, 0.50), "unterputz": (0.30, 0.70)}),
    # Türöffnung is priced the way AK Wien surveys it (svc-03, mon-05): one
    # price per opening, with the time of day and the lock as surcharges on
    # the whole job, not the Notdienst hourly rate on every hour. AK Wien
    # Handwerkerkosten 2026 (gross, 15 firms), zugefallen: Werktag Ø 133.22,
    # Werktag 22 Uhr Ø 173.66 (+30 %), Sonn-/Feiertag 22 Uhr Ø 192.06 (+44 %);
    # EVVA EPS versperrt Werktag Ø 209.35 (+57 %). The review's whole-job
    # spreads: abend +25-35 %, nacht/So +40-50 %, abgesperrt +50-60 %.
    # These uplifts land on the opening operation only (the setup line takes
    # none), so each is the whole-job percentage times 117.27 / 55.80 =
    # 2.10: the default job is 117.27 EUR AT, of which 55.80 per unit of
    # uplift sits in the opening.
    "schloss": _u(uplift={"abgesperrt": (1.05, 1.26),
                          "sicherheitsschloss": (0.90, 1.80)}),
    "schluessel.tueroeffnung/zeit": _u(uplift={"abend": (0.53, 0.74),
                                               "nacht_sonntag": (0.84, 1.05)}),
    # svc-10: a drilled-out cylinder is replaced (the `zylinder` line).
    "beschaedigung": _u(adds={"False": ["zylinder"]}),

    # ══ Umzug (Wave C, svc-06; sources in wide3.py UMZUG) ════════════════
    #
    # Packing and the Halteverbotszone are lines the answer orders, not
    # surcharges.
    "einpacken": _u(adds={"firma": ["verpacken"]}),
    "halteverbot": _u(adds={"eine": ["halteverbot_1"],
                            "beide": ["halteverbot_1", "halteverbot_2"]}),
    # regionalsuche.at (22.07.2025): +50 EUR per floor, Wien 50-100. At the
    # default 40 m³ the carrying line is about 1,280 EUR AT, so a floor is
    # 4-8 % of it; per answer the mean floors (1.5 / 3.5 / 5.5). Each
    # address is asked on its own, as each is carried on its own.
    "stockwerk_auszug": _u(uplift={"1_2": (0.06, 0.12), "3_4": (0.14, 0.27),
                                   "ab_5": (0.21, 0.43)}),
    "stockwerk_einzug": _u(uplift={"1_2": (0.06, 0.12), "3_4": (0.14, 0.27),
                                   "ab_5": (0.21, 0.43)}),
    # regionalsuche.at: Samstag +25-50 %, Sonntag bis +100 %; meister-job.de
    # (2.9.2026): weekend and holidays +50-100 % on the hourly rate.
    "umzugstag": _u(uplift={"samstag": (0.25, 0.50), "sonntag": (0.50, 1.00)}),

    # ══ The questions the thin templates were missing ═══════════════════
    #
    # See `extra_forms.py`. Priced here with everything else, so a trade's
    # numbers still read down one column.

    # Sanitär
    # Wave C (san-02): the tap is a line now (60-250), so the dearer kinds
    # are priced on it: Thermostat 150-400, Unterputz-Fertigset 250-600 (the
    # review, jobs.md), as a share of the job's material (18-45 + 60-250).
    "sanitaer.armatur/art": _u(
        uplift={"kueche": (0.10, 0.25), "dusche_ap": (0.15, 0.35),
                "dusche_up": (0.80, 1.60), "thermostat": (0.20, 0.45)},
        material={"dusche_up": (1.19, 2.44), "thermostat": (0.51, 1.15)}),
    "wanne_typ": _u(uplift={"acryl": (-0.10, -0.05), "freistehend": (0.25, 0.55)},
                    material={"acryl": (-0.15, -0.08), "freistehend": (0.50, 1.20)}),
    "verkleidung": _u(uplift={"bestand": (-0.25, -0.15), "gemauert": (0.45, 0.90)},
                      material={"bestand": (-0.30, -0.18), "gemauert": (0.35, 0.75)}),
    # Wave C (san-02): the screen is a line now (184-504 net); a walk-in
    # 600-1,500 (the review, jobs.md; read as gross like meister-job's
    # figures, 504-1,261 net) as a share of the job's material.
    "sanitaer.duschkabine/bauart": _u(
        uplift={"eckeinstieg": (0.10, 0.25), "walk_in": (0.15, 0.35),
                "rund": (0.25, 0.55)},
        material={"walk_in": (1.42, 1.63), "rund": (0.30, 0.65)}),
    "glas": _u(uplift={"sondermass": (0.20, 0.45)},
               material={"sondermass": (0.40, 0.90)}),
    "abfluss": _u(uplift={"vorhanden": (-0.25, -0.15), "hebeanlage": (0.60, 1.20)},
                  material={"vorhanden": (-0.20, -0.12), "hebeanlage": (0.90, 1.90)}),
    "sanitaer.waschmaschinenanschluss/montage": _u(
        uplift={"aufputz": (-0.30, -0.20)}),
    # san-14: the sewer test left this job (see sanitaer_deep.py).
    "medium": _u(uplift={"luft": (-0.15, -0.08)}),
    "zugang_kanal": _u(uplift={"wc": (0.15, 0.30), "oeffnen": (0.55, 1.10)}),
    "spuelen": _u(uplift={"True": (0.30, 0.60)}),
    "problem": _u(uplift={"wasseraustritt": (0.15, 0.35),
                          "kein_warmwasser": (0.10, 0.25)}),
    "sanitaer.rohrreinigung_wc/verfahren": _u(
        uplift={"hochdruck": (0.35, 0.70)}, material={"hochdruck": (0.25, 0.55)}),
    "sanitaer.rohrreinigung_waschbecken/verfahren": _u(
        uplift={"spirale": (0.25, 0.50), "hochdruck": (0.55, 1.10)},
        material={"hochdruck": (0.25, 0.55)}),
    "sanitaer.boiler/montage": _u(uplift={"stand": (0.15, 0.35)},
                                  material={"stand": (0.20, 0.50)}),
    "energie": _u(uplift={"indirekt": (0.20, 0.45), "waermepumpe": (0.35, 0.75)},
                  material={"indirekt": (0.15, 0.40), "waermepumpe": (0.90, 1.90)}),
    # Wave C (san-08): spare parts are 25-90 now; a Betätigungsplatte is
    # 40-250 (the review, jobs.md), as a share of that line.
    "defekt": _u(uplift={"spuelventil": (0.10, 0.25), "undicht": (0.15, 0.35),
                         "druckerplatte": (-0.15, -0.08)},
                 material={"druckerplatte": (0.60, 1.78)}),
    "abgasmessung": _u(uplift={"False": (-0.20, -0.12)}),

    # Elektrik
    "geraeteart": _u(uplift={"werkstatt": (0.25, 0.50), "baustelle": (0.35, 0.70)}),
    "protokoll": _u(uplift={"datenbank": (0.15, 0.35)}),
    # elek-16 review: what changes the work is how many connections, not the
    # hob type (a Herd is 400 V either way). A separate hob and oven are the
    # "Anschließen" position twice — and, with no box there, two feeds.
    "elektrik.herdanschluss/geraet": _u(uplift={"getrennt": (1.00, 1.00)},
                                        material={"getrennt": (1.00, 1.00)}),
    "typ_schalter": _u(uplift={"dimmer": (0.10, 0.25), "jalousie": (0.20, 0.45),
                               "bewegungsmelder": (0.15, 0.35)},
                       material={"dimmer": (0.40, 0.90), "jalousie": (0.35, 0.80),
                                 "bewegungsmelder": (0.50, 1.10)}),
    "decke": _u(uplift={"beton": (0.20, 0.45)}),
    "montageort": _u(uplift={"standsaeule": (0.60, 1.20)},
                     material={"standsaeule": (0.70, 1.50)}),
    # elek-08: as on `leitung_verlegen`, the Kanal answers drop the chase and
    # add the Kanal, instead of a discount that kept "Schlitz" on the quote.
    "elektrik.datendose/verlegung": _u(
        drops={"kanal": ["schlitz"], "aufputz": ["schlitz"]},
        adds={"kanal": ["kanal"], "aufputz": ["kanal"]}),
    "patchfeld": _u(uplift={"False": (0.35, 0.70)},
                    material={"False": (0.60, 1.30)}),
    # Retrofitting an RCD is the difference between two hours and half a day.
    # It is its own position now, once per job (elek-06): "Unbekannt" prices
    # it, an existing FI removes it. As a percentage of the whole job it grew
    # with every circuit.
    "elektrik.verteiler_klein/fi": _u(drops={"vorhanden": ["fi"]}),
    # A wired bus is no longer offered on the retrofit (elek-16 review).
    "system": _u(uplift={"wlan": (-0.10, -0.05)}),
    "video": _u(uplift={"video": (0.15, 0.35)}, material={"video": (0.45, 1.00)}),

    # Maler und Fliesen
    # Wave C (mal-15): the fence pointed the wrong way. daibau.at (08.06.2026,
    # VAT not stated): Holzzaun Lasur 7.50-20 EUR/m², Holzfassade 15-30 — a
    # fence costs 33-50 % less per m² (ratio of the ends, 0.50 and 0.67), with
    # the unit now defined as one side's Ansichtsfläche.
    "bauteil": _u(uplift={"zaun": (-0.45, -0.30), "carport": (0.10, 0.25)},
                  material={"zaun": (-0.45, -0.30)}),
    "anstriche": _u(uplift={"einmal": (-0.35, -0.25)},
                    material={"einmal": (-0.40, -0.30)}),
    "maler.fassade_reinigen/verfahren": _u(
        uplift={"hochdruck": (-0.10, -0.05), "heisswasser": (0.25, 0.50)}),
    # Wave C (mal-10): default no. Yes adds the old application hours
    # (0.03-0.055 h/m², about +18-32 % of the base labour) and 1.5-3 EUR/m² of
    # product, which lands at 4-8 EUR/m² all-in (REPORT 4.2; aroundhome
    # 04.08.2026: impregnation 5-20 EUR/m² extra).
    "maler.fassade_reinigen/impraegnierung": _u(
        uplift={"True": (0.18, 0.32)}, material={"True": (1.00, 2.00)}),
    "demontage": _u(uplift={"True": (0.30, 0.60)}),
    "maler.risse_sanieren/breite": _u(
        uplift={"bis_3": (0.25, 0.50), "ueber_3": (0.60, 1.20)},
        material={"bis_3": (0.20, 0.45), "ueber_3": (0.50, 1.10)}),
    # fl-15: a Fertigsockel is a line of its own (3-10 EUR/lfm) that the
    # answer adds; it replaced the +15-40 % on the adhesive that stood for it.
    "fliesen.sockelleisten/art": _u(
        uplift={"fertig": (-0.25, -0.15), "hohlkehle": (0.20, 0.45)},
        material={"hohlkehle": (0.10, 0.30)},
        adds={"fertig": ["fertigsockel"]}),
    "fugenbreite": _u(uplift={"breit": (0.10, 0.25)}),
    "wand_boden": _u(uplift={"wand": (0.15, 0.35), "beides": (0.10, 0.25)}),
}

# Wave E P10-data-elektrik ────────────────────────────────────────────────
# handwerker_klein-10: the battery detector's material is 10-25 now
# (elektrik_deep.py); a Funk-vernetzt detector keeps the old 18-55, which
# is 10-25 x (2.0-2.2). `vernetzt` is asked by `elektrik.rauchmelder` only.
assert "vernetzt" in PRICING
PRICING["vernetzt"] = _u(uplift={"True": (0.10, 0.25)}, material={"True": (1.00, 1.20)})
# elektrik-21: elektroklar.at (2026, inkl. USt) "Waschmaschine oder
# Geschirrspüler elektrisch anschließen 89 €" against "Herd oder Kochfeld
# anschließen 129 €": the connection at 0.69 of the Herd's, -27..-35 %.
PRICING["elektrik.herdanschluss/geraet"]["uplift"]["spueler"] = (-0.35, -0.27)
PRICING["elektrik.herdanschluss/geraet"]["material_uplift"]["spueler"] = (-0.35, -0.27)
# ── end Wave E P10-data-elektrik ──


# Wave E P08-data-sanitaer (sanitaer-01): the Stand-WC to wall-hung
# conversion adds its Vorwand lines (sanitaer_gold_a.WC_VORWAND_OPS, daibau.at
# and clean-invoice figures there) instead of 60-110 % on the hours and
# 50-100 % on all material, which also scaled the ceramic away when the
# customer supplied it. "stand" keeps its discount.
import sanitaer_gold_a as _p08a  # noqa: E402
PRICING["montageart"] = _u(uplift={"stand": (-0.15, -0.08)},
                           adds={"umbau_wandhaengend": list(_p08a.WC_VORWAND_ADDS)})

# ── Wave E P14-data-service ─────────────────────────────────────────────
# Umzug (wide3.py UMZUG): "Über einen Möbellift" on either floor question
# carries no carrying surcharge and orders that address's lift line; "Ich
# packe selbst, Kartons von der Firma" orders the packing-material flat
# rate. Added to the entries above, which keep every answer they priced.
PRICING["stockwerk_auszug"]["adds"] = {"moebellift": ["moebellift_auszug"]}
PRICING["stockwerk_einzug"]["adds"] = {"moebellift": ["moebellift_einzug"]}
PRICING["einpacken"]["adds"] = {**PRICING["einpacken"]["adds"],
                                "selbst_material": ["packmaterial"]}
# ── end Wave E P14-data-service ──


def apply(jobs) -> list:
    """Attach the tables above to the questions they name.

    Returns the entries that matched nothing, so a renamed question cannot
    quietly stop pricing. `alljobs.py` fails the build on a non-empty result:
    the failure mode this guards against is silent — the form goes on asking,
    the estimate goes back to ignoring the answer, and nothing looks broken.
    """
    used: set[str] = set()
    for j in jobs:
        # Each job gets its own copies first. The deep files share Question
        # instances between templates on purpose — `Q_ABTRANSPORT` is one
        # object used by five garden jobs — which is fine while a question is
        # only a label, and wrong the moment it carries a price: writing the
        # green-waste rule for the hedge template would have written it onto
        # the mowing template too, naming an operation mowing has not got.
        j.guided_form = [replace(q) for q in j.guided_form]
        for q in j.guided_form:
            entry = PRICING.get(f"{j.key}/{q.key}")
            if entry is not None:
                used.add(f"{j.key}/{q.key}")
            else:
                entry = PRICING.get(q.key)
                if entry is not None:
                    used.add(q.key)
            if not entry:
                continue
            q.uplift = dict(entry["uplift"])
            q.material_uplift = dict(entry["material_uplift"])
            q.uplift_void_if = {a: list(v) for a, v in entry["uplift_void_if"].items()}
            q.debris_uplift = dict(entry["debris_uplift"])
            # An operation named for one job but absent from another sharing
            # the same question is simply not dropped there — the green-waste
            # entry names five collection operations across five templates.
            ops = {o.key for o in j.operations}
            q.drops = {a: [k for k in v if k in ops]
                       for a, v in entry["drops"].items()}
            q.drops = {a: v for a, v in q.drops.items() if v}
            q.drops_disposal = {a: [k for k in v if k in ops]
                                for a, v in entry["drops_disposal"].items()}
            q.drops_disposal = {a: v for a, v in q.drops_disposal.items() if v}
            # Not filtered by the job's operations like `drops`: an answer
            # that adds an operation the job has not got is a typo, and
            # `validate_questions` fails the build on it. Only a shared entry
            # (a bare question key, used by every job that asks it) is cut
            # down to the operations each job has.
            q.adds = {a: list(v) for a, v in entry["adds"].items()}
            if f"{j.key}/{q.key}" not in PRICING:
                q.adds = {a: [k for k in v if k in ops] for a, v in q.adds.items()}
                q.adds = {a: v for a, v in q.adds.items() if v}
    return sorted(set(PRICING) - used)
