"""Maler in depth — 19 job types with guided forms.

Bands from AT/DE price radars: Malerstunde AT 38-55, DE 35-60. Innenanstrich
7-15 EUR/m2 all-in, Tapezieren 8-16, Fassade 18-44 *inklusive Gerüst*,
WDVS 120-220 ebenfalls inklusive Gerüst.
(fixbuddy.at, daibau.at, profirechner.de, handwerksratgeber.de)

Three things learned writing this trade.

**Published Maler bands include the scaffolding.** The v1 catalogue took the
18-44 EUR/m2 Fassade band at face value while pricing the job explicitly
without Gerüst, and carried a permanent validation failure because of it. That
was never a coefficient error — the estimate was right and the band was
measuring something else. The Gerüst entry in this same catalogue is 6-14
EUR/m2, so the bands for the two facade jobs are stated net of it and the note
that says scaffolding is excluded is now consistent with the number.

**The substrate is the whole job.** A painter quoting per m2 of wall is
quoting the coat; what varies by a factor of four is what has to happen before
it — nothing on new plasterboard, a full strip and wash on five layers of
painted-over woodchip. So `untergrund` is a question on every surface job and
it is the one that moves the number most.

**A colour change is not free.** Dark to light is three coats, not two, and it
is the single most common source of an argument on site. It is asked, it is
priced, and it produces a note.
"""
from dataclasses import replace

from schema import JobType as J, Operation as Op, Question as Q

G, S = "Maler & Tapezierer", "Maler & Lackierer"

# The question that moves the number most on every surface job.
Q_UNTERGRUND = Q("untergrund", "Untergrund", "choice", affects="variant",
                 options=[("gipskarton_neu", "Gipskarton, neu gespachtelt"),
                          ("putz_gestrichen", "Verputzt, gestrichen, intakt"),
                          ("raufaser", "Raufaser, gestrichen"),
                          ("altbau_leimfarbe", "Altbau, Leim- oder Kalkfarbe"),
                          ("schadhaft", "Rissig oder abblätternd")],
                 default="putz_gestrichen",
                 # "schadhaft" carries a 20-40 % uplift for the repair, so it
                 # attaches the note that says the repair is priced, not the
                 # one that says damaged substrate is excluded (mal-03).
                 note_if={"altbau_leimfarbe": "leimfarbe_altanstrich",
                          "schadhaft": "untergrund_ausbessern"},
                 help_de="Was schon an der Wand ist, entscheidet über den Aufwand davor.")
Q_FARBWECHSEL = Q("farbwechsel", "Deutlicher Farbwechsel", "bool", affects="variant",
                  default=False, note_if={"True": "deckkraft_farbwechsel"},
                  help_de="Dunkel auf hell braucht einen dritten Anstrich")
Q_MOEBEL = Q("moebel", "Möblierung", "choice", affects="note",
             options=[("leer", "Leer"), ("teilweise", "Teilweise geräumt"),
                      ("voll", "Voll möbliert")],
             default="leer",
             # "Voll" and "teilweise" price the moving and covering, so they
             # may not print that the customer does it.
             note_if={"leer": "moebel_bauseits", "voll": "moebel_verruecken",
                      "teilweise": "moebel_verruecken"})
Q_NIKOTIN = Q("nikotin", "Nikotin- oder Wasserflecken", "bool", affects="variant",
              default=False, note_if={"True": "nikotin_sperrgrund"})
Q_BAUJAHR = Q("baujahr", "Baujahr", "number", unit="Jahr", affects="note",
              help_de="Vor 1960 kann der Altanstrich Blei enthalten.")
Q_GERUEST = Q("geruest", "Gerüst", "choice", affects="note",
              options=[("bauseits", "Wird bauseits gestellt"),
                       ("noetig", "Wird benötigt"),
                       ("nicht_noetig", "Nicht nötig, Leiter reicht")],
              default="noetig",
              # One note per answer (mal-02). "Wird benötigt" printed "wird
              # bauseits beigestellt", so a customer who had just asked for a
              # scaffold read that they were to supply it themselves.
              note_if={"noetig": "geruest_erforderlich",
                       "bauseits": "geruest_nicht_enthalten"})
# Windows are painted from inside or from a ladder; a scaffold is the
# exception, so the window job does not open on "Wird benötigt".
Q_GERUEST_FENSTER = replace(Q_GERUEST, default="nicht_noetig")

# Wave C (mal-12): room height was asked only on Tapete entfernen, so a 3,50 m
# Altbau ceiling in Vienna or Munich was priced like a 2,50 m one on every
# other interior job. Same ladder as Tapete entfernen (pricing.py
# `raumhoehe`); Wohnung komplett has its own entry, because there the height
# also scales the wall area it derives from the floor area.
Q_RAUMHOEHE = Q("raumhoehe", "Raumhöhe", "choice", affects="variant",
                options=[("bis_2_60", "Bis 2,60 m"), ("bis_3_20", "Bis 3,20 m"),
                         ("ueber_3_20", "Über 3,20 m")],
                default="bis_2_60", note_if={"ueber_3_20": "hoehenarbeit_sicherung"})

# Wave C (mal-14): new Raufaser is not hung over old Raufaser — the old paper
# comes off first, which is its own job (`maler.tapete_entfernen`). The option
# "Raufaser, gestrichen" therefore does not belong on the papering job.
Q_UNTERGRUND_TAPEZIEREN = replace(
    Q_UNTERGRUND,
    options=[o for o in Q_UNTERGRUND.options if o[0] != "raufaser"],
    help_de="Alte Tapete muss vorher herunter – dafür gibt es die eigene "
            "Position „Tapete entfernen“.")

# Wave C (mal-17, calculator study): floor area typed into this field quoted
# only about 38 % of the walls. The field says what it measures. The opening
# rules themselves (what is deducted, from which size) are NOT stated: the
# thresholds could not be confirmed against the standards, which are not
# public (DIN 18363 for DE; ÖNORM B 2230-1, edition 2024-11-15, for AT —
# title per din.de/austrian-standards.at, checked 24.12.2026).
AUFMASS_HELP = ("Wandfläche, nicht Bodenfläche: Raumumfang × Raumhöhe. Wie "
                "Fenster und Türen gezählt werden, regeln DIN 18363 (DE) bzw. "
                "ÖNORM B 2230-1 (AT) oder Ihr Vertrag.")

DECKE_HELP = "Länge × Breite des Raums. Dachschrägen zählen extra dazu."

# On a filling job "schadhaft" prices the repair (`untergrund_ausbessern`), so
# the note that excludes cracked and loose substrate belongs to the sound
# answers only; it used to be fixed and contradicted the priced answer.
Q_UNTERGRUND_SPACHTELN = replace(
    Q_UNTERGRUND,
    note_if={**Q_UNTERGRUND.note_if,
             **{a: "untergrund_tragfaehig"
                for a in ("gipskarton_neu", "putz_gestrichen", "raufaser")}})

Q_SCHIMMEL_FLAECHE = Q("flaeche", "Befallene Fläche", "number", unit="m2",
                       affects="qty", default=4,
                       help_de="Unter etwa 0,5 m² oberflächlichem Befall entfallen "
                               "Abschottung und Fachfirmen-Hinweis.")
Q_SCHIMMEL_URSACHE = Q("ursache", "Ursache", "choice", affects="note",
                       options=[("kondensat", "Kondensat / Lüftungsverhalten"),
                                ("wasserschaden", "Wasserschaden"),
                                ("waermebruecke", "Wärmebrücke"),
                                ("unbekannt", "Unbekannt")],
                       default="unbekannt",
                       note_if={"unbekannt": "schimmel_ursache_extra",
                                "wasserschaden": "wasserschaden_trocknung"})
# Derived from the area, never asked (`derive`): the estimator sets it to
# area >= 0.5 m², and the survey does not show it.
Q_SCHIMMEL_GROSS = Q("umfang_gross", "Mehr als 0,5 m² befallen", "bool", affects="note",
                     default=True, note_if={"True": "schimmel_grossflaechig"},
                     derive={"qty_at_least": 0.5})

MALER_DEEP = [
    # ── Innen: Flächen ────────────────────────────────────────────────
    J(key="maler.innenanstrich", trade="maler", group=G, segment=S,
      label_de="Innenanstrich Wände, 2 Anstriche", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(25, 90),
      market_band_at=(7, 15), market_band_de=(7, 20),
      confidence="high",
      note_keys=["trocknung_nutzung"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=55, help_de=AUFMASS_HELP),
          Q_UNTERGRUND, Q_FARBWECHSEL, Q_NIKOTIN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          Op("abdecken", "Abdecken und Abkleben", "m2", (0.030, 0.050)),
          Op("anstrich2", "Wandanstrich, zwei Anstriche", "m2", (0.055, 0.085)),
          Op("farbe", "Dispersionsfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(1.10, 1.90), waste_factor=0.08)]),

    J(key="maler.decke", trade="maler", group=G, segment=S,
      label_de="Deckenanstrich, 2 Anstriche", unit="m2",
      setup_hours=(0.6, 1.2), typical_size=(12, 40),
      market_band_at=(9, 18), market_band_de=(9, 22),
      confidence="medium",
      note_keys=["trocknung_nutzung"],
      guided_form=[
          Q("deckenflaeche", "Deckenfläche", "number", unit="m2", affects="qty",
            default=26, help_de=DECKE_HELP),
          Q_UNTERGRUND, Q_NIKOTIN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          Op("abdecken", "Abdecken", "m2", (0.030, 0.050)),
          # Overhead work is slower than a wall and the reason ceilings carry
          # a surcharge in every price list.
          Op("anstrich2", "Deckenanstrich, zwei Anstriche", "m2", (0.070, 0.110)),
          Op("farbe", "Deckenfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(1.10, 1.80), waste_factor=0.08)]),

    J(key="maler.wohnung_komplett", trade="maler", group=G, segment=S,
      label_de="Wohnung komplett streichen", unit="m2",
      # Priced per m2 Wohnfläche, which is the number a customer knows. Wall
      # plus ceiling area runs roughly 3.2x the floor area in a normal flat,
      # and asking a customer to measure their walls is how a lead is lost.
      setup_hours=(2.5, 4.5), typical_size=(45, 110),
      market_band_at=(20, 42), market_band_de=(20, 46),
      confidence="medium",
      note_keys=["trocknung_nutzung", "musteranstrich"],
      guided_form=[
          Q("wohnflaeche", "Wohnfläche", "number", unit="m2", affects="qty",
            default=70, help_de="Wand- und Deckenfläche werden daraus gerechnet"),
          Q_UNTERGRUND, Q_FARBWECHSEL, Q_NIKOTIN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          Op("abdecken", "Abdecken und Abkleben", "m2", (0.075, 0.125)),
          Op("waende", "Wände, zwei Anstriche", "m2", (0.130, 0.200)),
          Op("decken", "Decken, zwei Anstriche", "m2", (0.070, 0.110)),
          Op("ausbessern", "Kleinausbesserungen", "m2", (0.020, 0.055)),
          Op("farbe", "Dispersionsfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(3.30, 5.80), waste_factor=0.08)]),

    J(key="maler.spachteln_q3", trade="maler", group=G, segment=S,
      label_de="Spachteln Q3 (glatt, streiffrei)", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(25, 90),
      market_band_at=(12, 25), market_band_de=(12, 28),
      confidence="high",
      note_keys=["staub", "anstrich_nach_spachteln"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=57.5, help_de=AUFMASS_HELP),
          Q_UNTERGRUND_SPACHTELN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          # Wave C (mal-09): wet, dusty work that no operation covered. 0.02-
          # 0.04 h/m² as the review proposes (catalogue/maler jobs.md §4).
          Op("abdecken", "Abdecken und Abkleben", "m2", (0.020, 0.040)),
          Op("grundierung", "Grundierung", "m2", (0.020, 0.035)),
          Op("spachtel_arbeit", "Flächenspachtelung Q3", "m2", (0.110, 0.180)),
          Op("schleifen", "Schleifen und entstauben", "m2", (0.035, 0.060)),
          Op("spachtel_mat", "Spachtelmasse und Grundierung", "m2", (0, 0),
             kind="material", material_per_unit=(1.40, 2.60), waste_factor=0.10)]),

    J(key="maler.spachteln_q4", trade="maler", group=G, segment=S,
      label_de="Spachteln Q4 (streiflichttauglich)", unit="m2",
      setup_hours=(1.0, 1.8), typical_size=(20, 70),
      market_band_at=(20, 42), market_band_de=(20, 46),
      confidence="medium",
      # Q4 is the level customers ask for by name after seeing one bad wall in
      # raking light, and the level most often quoted at Q3 prices.
      note_keys=["staub", "trocknung_nutzung", "anstrich_nach_spachteln"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=45, help_de=AUFMASS_HELP),
          Q_UNTERGRUND_SPACHTELN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          # Wave C (mal-09, jobs.md §5): Abdecken, and the Streiflicht check
          # with its touch-up pass that makes a wall Q4 rather than Q3. Hours
          # as proposed by the review; DE then lands at the low end of
          # hausjournal's Q4 35-50 EUR/m² (2021/22, labour).
          Op("abdecken", "Abdecken und Abkleben", "m2", (0.020, 0.040)),
          Op("grundierung", "Grundierung", "m2", (0.020, 0.035)),
          Op("q3", "Grundspachtelung", "m2", (0.110, 0.180)),
          Op("q4", "Feinspachtelung vollflächig", "m2", (0.090, 0.150)),
          Op("schleifen", "Schleifen und entstauben", "m2", (0.055, 0.090)),
          Op("nacharbeit", "Streiflichtkontrolle und Nacharbeit", "m2", (0.030, 0.060)),
          Op("mat", "Spachtelmasse, Fein- und Grundierung", "m2", (0, 0),
             kind="material", material_per_unit=(2.40, 4.20), waste_factor=0.10)]),

    # ── Innen: Tapete ─────────────────────────────────────────────────
    J(key="maler.tapete_entfernen", trade="maler", group=G, segment=S,
      label_de="Tapete entfernen", unit="m2",
      setup_hours=(0.6, 1.2), typical_size=(20, 70),
      market_band_at=(5, 12), market_band_de=(5, 14),
      confidence="medium",
      # Wave C (mal-09): the wall always needs filling after the paper comes
      # off, and nothing said whether that was in the price. It is not.
      # No Abdecken operation either: at the sourced AT rate the job already
      # sits at 11.2 EUR/m² against daibau.at's 6-12, and 0.02-0.04 h/m² more
      # would put it at about 13.4. The floor protection is the setup line's
      # "Schutzmaßnahmen" (renovierung_leer adds 0.4-0.8 h for it).
      note_keys=["altbau_untergrund", "staub", "nachspachteln_nicht_enthalten"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=45, help_de=AUFMASS_HELP),
          Q("tapetenart", "Art der Tapete", "choice", affects="variant",
            options=[("raufaser_1x", "Raufaser, einmal gestrichen"),
                     ("raufaser_mehrfach", "Raufaser, mehrfach überstrichen"),
                     ("vlies", "Vlies, trocken abziehbar"),
                     ("papier_alt", "Alte Papiertapete, mehrlagig")],
            default="raufaser_1x",
            note_if={"raufaser_mehrfach": "untergrund_tragfaehig",
                     "papier_alt": "altbau_untergrund"}),
          # Stripping is done standing up, and only up to about 2,20 m of it.
          # Above that the top band comes off a hop-up or a trestle that has to
          # be moved along every wall, which slows the whole wall rather than
          # just its top — and in an Altbau at 3,50 m it is a rolling tower,
          # plus the time to put it up and take it down again.
          Q("raumhoehe", "Raumhöhe", "choice", affects="variant",
            options=[("bis_2_60", "Bis 2,60 m"), ("bis_3_20", "Bis 3,20 m"),
                     ("ueber_3_20", "Über 3,20 m")],
            default="bis_2_60", note_if={"ueber_3_20": "hoehenarbeit_sicherung"}),
          Q_MOEBEL],
      operations=[
          # Raufaser peels; woodchip painted over five times does not.
          # Wave B re-fit (rates-07): the hours were fitted at a Maler rate
          # of 38-55 EUR/h; at the sourced 52-72 they priced 14.49 EUR/m²
          # against the 5-12 band. Cut by a quarter, as rates-07 estimates.
          Op("loesen", "Tapete lösen und abziehen", "m2", (0.053, 0.120),
             debris_kg_per_unit=(0.4, 1.2), debris_type="sperrmuell"),
          Op("reste", "Kleisterreste waschen", "m2", (0.022, 0.045))]),

    J(key="maler.tapezieren", trade="maler", group=G, segment=S,
      label_de="Raufaser tapezieren und streichen", unit="m2",
      setup_hours=(0.8, 1.5), typical_size=(25, 90),
      market_band_at=(11, 22), market_band_de=(11, 25),
      confidence="medium",
      note_keys=["untergrund_eben", "trocknung_nutzung"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=57.5, help_de=AUFMASS_HELP),
          Q_UNTERGRUND_TAPEZIEREN, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          # Wave B re-fit (rates-07): fitted at a Maler rate of 38-55 EUR/h;
          # at the sourced 52-72 it priced 23.11 EUR/m² against 11-22. -10 %.
          Op("vorbereiten", "Untergrund vorbereiten und grundieren", "m2", (0.027, 0.050)),
          Op("tapezieren", "Raufaser ansetzen und tapezieren", "m2", (0.080, 0.135)),
          Op("anstrich2", "Zwei Anstriche", "m2", (0.050, 0.076)),
          Op("mat", "Raufaser, Kleister und Farbe", "m2", (0, 0), kind="material",
             material_per_unit=(2.40, 4.20), waste_factor=0.12)]),

    J(key="maler.designtapete", trade="maler", group=G, segment=S,
      label_de="Vlies- oder Designtapete verlegen", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(10, 35),
      market_band_at=(22, 55), market_band_de=(22, 60),
      confidence="medium",
      # Patterned wallpaper is the one Maler job where material dominates and
      # where Verschnitt is a real number rather than a rounding allowance.
      note_keys=["untergrund_eben", "tapete_bauseits_moeglich"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=22.5, help_de=AUFMASS_HELP),
          Q("ansatz", "Musteransatz", "choice", affects="variant",
            options=[("ohne", "Kein Ansatz / uni"), ("gerade", "Gerader Ansatz"),
                     ("versetzt", "Versetzter Ansatz")],
            default="gerade", note_if={"versetzt": "verschnitt_muster"}),
          Q("material_bauseits", "Tapete wird beigestellt", "bool", affects="variant",
            default=False, note_if={"True": "tapete_bauseits_moeglich"}),
          Q_UNTERGRUND, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          Op("vorbereiten", "Untergrund vorbereiten und grundieren", "m2", (0.035, 0.065)),
          Op("verlegen", "Tapete ansetzen und verlegen", "m2", (0.130, 0.250)),
          Op("mat", "Vlies- bzw. Designtapete", "m2", (0, 0), kind="material",
             material_per_unit=(11.00, 26.00), waste_factor=0.15)]),

    # ── Innen: Lack ───────────────────────────────────────────────────
    J(key="maler.tuer_lackieren", trade="maler", group=G, segment=S,
      label_de="Innentür lackieren (Blatt und Zarge)", unit="Stk",
      # Wave C (E5, jrn-04): the band is per door and is checked per door, at
      # the middle of the typical size, so two doors on the form are not
      # compared against the price of one. Was band_basis="total".
      setup_hours=(0.5, 1.0), typical_size=(1, 6),
      market_band_at=(120, 260), market_band_de=(125, 290),
      confidence="medium",
      note_keys=["lack_demontage", "trocknung_nutzung"],
      guided_form=[
          Q("anzahl", "Anzahl Türen", "number", unit="Stk", affects="qty", default=1),
          Q("altlack", "Bestehender Lack", "choice", affects="variant",
            options=[("intakt", "Intakt, nur anschleifen"),
                     ("abblaetternd", "Abblätternd"),
                     ("furnier_roh", "Furnier oder roh")],
            default="intakt", note_if={"abblaetternd": "altanstrich_entfernen"},
            # The primer is priced in these two answers only (mal-06).
            op_labels={a: {"mat": "Grundierung, Lack und Verbrauchsmaterial"}
                       for a in ("abblaetternd", "furnier_roh")}),
          # Wave C (jobs.md §9): one side or both, and a panelled or glazed
          # leaf, are what a painter asks first. Priced in pricing.py.
          Q("seiten", "Seiten", "choice", affects="variant",
            options=[("beidseitig", "Beidseitig"), ("einseitig", "Einseitig")],
            default="beidseitig"),
          Q("tuerart", "Türblatt", "choice", affects="variant",
            options=[("glatt", "Glattes Türblatt"),
                     ("kassette_glas", "Kassetten- oder Glasausschnitt")],
            default="glatt"),
          Q_BAUJAHR],
      operations=[
          # mal-06 and the Wave B re-fit: at the sourced Maler rates one door
          # priced 295 EUR AT against 120-260 and 257 EUR DE against
          # aroundhome's 170-250 incl. frame. Cut by about a sixth.
          Op("demontage", "Beschläge demontieren und montieren", "Stk", (0.20, 0.35)),
          Op("schleifen", "Schleifen und entstauben", "Stk", (0.35, 0.60)),
          # No primer on an intact lacquer: it is sanded and recoated (mal-06).
          # The Grundierung is priced in the "abblätternd" and "Furnier oder
          # roh" answers instead (pricing.py `altlack`).
          Op("lackieren", "Zweimal lackieren mit Zwischenschliff", "Stk", (0.70, 1.35)),
          Op("mat", "Lack und Verbrauchsmaterial", "Stk", (0, 0), kind="material",
             material_per_unit=(9.00, 22.00), waste_factor=0.10)]),

    J(key="maler.heizkoerper_lackieren", trade="maler", group=G, segment=S,
      messy=False,
      label_de="Heizkörper lackieren", unit="Stk",
      # Wave C: per radiator, checked at 3 (E5). Bands from the sources:
      # daibau.at (08.06.2026) Heizkörper 54-105 EUR/Stk; aroundhome.de
      # (30.07.2026) Flachheizkörper 40-85 EUR (VAT not stated in either).
      setup_hours=(0.4, 0.8), typical_size=(1, 5),
      market_band_at=(54, 105), market_band_de=(40, 85),
      confidence="medium",
      note_keys=["heizkoerper_kalt", "trocknung_nutzung"],
      guided_form=[
          Q("anzahl", "Anzahl Heizkörper", "number", unit="Stk", affects="qty", default=1),
          Q("typ", "Bauart", "choice", affects="variant",
            options=[("flach", "Flachheizkörper"), ("rippen", "Rippenheizkörper"),
                     ("guss_alt", "Alter Gussradiator")],
            default="flach"),
          # Wave C (jobs.md §10): a 2 m Typ 33 and a 40 cm bathroom radiator
          # were priced alike.
          Q("baulaenge", "Baulänge", "choice", affects="variant",
            options=[("bis_1m", "Bis 1 m lang"), ("ueber_1m", "Über 1 m lang")],
            default="bis_1m",
            help_de="Ab 1 m Länge ist deutlich mehr Fläche zu lackieren.")],
      operations=[
          # mal-05: 1.0-2.0 h per flat panel against a market of 40-105 EUR
          # (aroundhome 07/2026 40-85; daibau.at 2026 54-105 per radiator).
          # Wave C: at the sourced Maler rate the Wave B hours still gave
          # 123 EUR AT for one panel. Cut to 0.58-1.05 h, inside the review's
          # "realistic 0.6-1.2 h for a standard Flachheizkörper" (jobs.md §10).
          Op("abdecken", "Abdecken und Abkleben", "Stk", (0.08, 0.15)),
          Op("schleifen", "Entrosten und anschleifen", "Stk", (0.15, 0.30)),
          Op("lackieren", "Heizkörperlack, zwei Aufträge", "Stk", (0.35, 0.60)),
          Op("mat", "Heizkörperlack und Verbrauchsmaterial", "Stk", (0, 0), kind="material",
             material_per_unit=(7.00, 16.00), waste_factor=0.10)]),

    J(key="maler.holzfenster_streichen", trade="maler", group=G, segment=S,
      label_de="Holzfenster streichen", unit="Stk",
      # Wave C: per window, checked at 4.5 (E5); the form's two windows were
      # compared against a one-window band and showed "über dem Band" on
      # every untouched form (jrn-04). Band per REPORT 4.2 (mal-04):
      # aroundhome 30.07.2026 (innen 60-100) and 16.09.2026 (60-160 per
      # window); hausjournal 14.07.2024 60-150; VAT not stated.
      setup_hours=(0.6, 1.2), typical_size=(1, 8),
      market_band_at=(70, 180), market_band_de=(70, 190),
      confidence="medium",
      # The job tapes the fittings, it takes nothing off (its first line).
      note_keys=["witterung", "holzschutz_intervall", "fenster_abkleben"],
      guided_form=[
          # Wave C: opens on 4, the middle of the typical size where the band
          # is checked. At 2 windows the setup is shared by two and one
          # window costs about 200 EUR AT, over the 70-180 band; said in the
          # report rather than hidden.
          Q("anzahl", "Anzahl Fenster", "number", unit="Stk", affects="qty", default=4),
          Q("zustand_holz", "Zustand des Holzes", "choice", affects="variant",
            options=[("gut", "Gut, nur anschleifen"),
                     ("verwittert", "Verwittert, Altanstrich lose"),
                     ("schaeden", "Holzschäden sichtbar")],
            # mal-04: a window repainted on schedule is the common case;
            # "verwittert" was the default and the zero-uplift base.
            default="gut",
            note_if={"schaeden": "untergrund_tragfaehig"},
            op_labels={a: {"mat": "Grundierung, Lack und Dichtstoff"}
                       for a in ("verwittert", "schaeden")}),
          # Wave C (jobs.md §11): one Stk covered everything from a WC window
          # to a four-sash Kastenfenster, inside and out alike.
          Q("fenstertyp", "Fenstertyp", "choice", affects="variant",
            options=[("einfluegelig", "Einflügelig, Standardgröße"),
                     ("zweifluegelig", "Zweiflügelig"),
                     ("kastenfenster", "Kastenfenster (Altbau)")],
            default="einfluegelig"),
          Q("seiten", "Seiten", "choice", affects="variant",
            options=[("beidseitig", "Beidseitig"), ("nur_aussen", "Nur außen"),
                     ("nur_innen", "Nur innen")],
            default="beidseitig"),
          Q_BAUJAHR, Q_GERUEST_FENSTER],
      operations=[
          # mal-04: 285 EUR per window against 60-160 (aroundhome 30.07.2026
          # inside only 60-100; aroundhome 16.09.2026 60-160 per window).
          # Beschläge and glass are taped, not taken off.
          Op("demontage", "Beschläge und Glas abkleben", "Stk", (0.15, 0.30)),
          Op("vorbereiten", "Altanstrich anschleifen, lose Teile entfernen", "Stk", (0.40, 0.90)),
          # Wave C: no primer coat on a sound finish that is only sanded and
          # recoated, as on the door (mal-06). The Grundierung of bare spots
          # is priced in "verwittert" and "Holzschäden" (pricing.py); at the
          # sourced rate it put 4.5 windows at 195 EUR each against 70-180.
          Op("lackieren", "Zweimal Wetterschutzlack", "Stk", (0.60, 1.20)),
          Op("mat", "Lack, Dichtstoff und Verbrauchsmaterial", "Stk", (0, 0), kind="material",
             material_per_unit=(14.00, 32.00), waste_factor=0.10)]),

    # ── Innen: Sanierung ──────────────────────────────────────────────
    # Wave C (mal-07): one job removed the plaster and then painted the bare
    # masonry — no re-plastering step — and priced it at 58 EUR/m², about
    # half of what a Fachfirma charges. Split in two:
    #  · surface treatment, where the mould sits on the paint film, band
    #    30-70 EUR/m² as the finding proposes;
    #  · plaster replacement, with a re-plastering operation, band 110-170:
    #    aroundhome.de/maler/was-kostet-eine-schimmelsanierung (04.12.2026,
    #    VAT not stated) 120-160 EUR/m², Putz entfernen und entsorgen alone
    #    80-100 EUR/m²; regionalsuche.at (Stand 2026) 120-160 EUR/m².
    # `umfang_gross` is no longer an answer: it is derived from the area.
    # A 0.4 m² job carried the critical "ab etwa 0,5 m²" note whenever the
    # form posted its default. UBA, "Häufige Fragen bei Schimmelbefall"
    # (umweltbundesamt.de, read 24.12.2026): "kleineren Schimmelbefall (z.B.
    # < 0,5 m² und nur oberflächlicher Befall) selbst beseitigen";
    # "Größerer Schimmelbefall sollte immer von einer fachkundigen Firma
    # saniert werden".
    J(key="maler.schimmelsanierung", trade="maler", group=G, segment=S,
      label_de="Schimmelsanierung oberflächlich", unit="m2",
      setup_hours=(1.2, 2.5), typical_size=(2, 15),
      # No page prices the surface treatment alone: 120-160 EUR/m² (both
      # sources) is a professional removal. The band is the review's
      # estimate, so the card says "Richtwert, bitte prüfen".
      market_band_at=(30, 70), market_band_de=(30, 70),
      confidence="low",
      # The note that matters more than the price: treating the surface
      # without fixing the cause guarantees a callback, and the callback will
      # be blamed on the paint.
      note_keys=["schimmel_ursache_extra", "schimmel_nur_oberflaeche",
                 "raumklima", "staub"],
      guided_form=[Q_SCHIMMEL_FLAECHE, Q_SCHIMMEL_URSACHE, Q_SCHIMMEL_GROSS, Q_MOEBEL],
      operations=[
          Op("abschotten", "Arbeitsbereich abschotten", "m2", (0.060, 0.120)),
          # The old step was "Putz bzw. Anstrich entfernen" at 0.15-0.32 h;
          # the plaster half of it moved to `maler.schimmel_putz`.
          Op("abtragen", "Befallenen Anstrich abtragen", "m2", (0.050, 0.120),
             debris_kg_per_unit=(0.5, 1.5)),
          Op("behandeln", "Desinfektion und Trocknung prüfen", "m2", (0.080, 0.160)),
          Op("aufbauen", "Sperrgrund und Neuanstrich", "m2", (0.110, 0.200)),
          Op("mat", "Schimmelentferner, Sperrgrund, Farbe", "m2", (0, 0), kind="material",
             material_per_unit=(6.00, 14.00), waste_factor=0.10)]),

    J(key="maler.schimmel_putz", trade="maler", group=G, segment=S,
      label_de="Schimmelsanierung mit Putzerneuerung", unit="m2",
      setup_hours=(1.2, 2.5), typical_size=(2, 15),
      # The pages price the removal; aroundhome says new plaster and paint
      # are not necessarily in its 120-160, and that its part prices may
      # not be added up. So the scope here is not theirs: "low".
      market_band_at=(110, 170), market_band_de=(110, 170),
      confidence="low",
      note_keys=["schimmel_ursache_extra", "raumklima", "staub", "trocknung_nutzung"],
      guided_form=[Q_SCHIMMEL_FLAECHE, Q_SCHIMMEL_URSACHE, Q_SCHIMMEL_GROSS, Q_MOEBEL],
      operations=[
          Op("abschotten", "Arbeitsbereich abschotten", "m2", (0.060, 0.120)),
          # Chiselling plaster off under containment and bagging it. Above
          # the old 0.15-0.32 h for paint-or-plaster: aroundhome prices this
          # step alone at 80-100 EUR/m², which at 45-72 EUR/h is over an hour
          # per m²; 0.30-0.55 h stays well under it. Debris: 1-1.5 cm of lime
          # or gypsum plaster.
          Op("entfernen", "Befallenen Putz abschlagen und entsorgen", "m2", (0.300, 0.550),
             debris_kg_per_unit=(12.0, 25.0)),
          Op("behandeln", "Desinfektion und Trocknung prüfen", "m2", (0.080, 0.160)),
          # REPORT 4.2 (mal-07): 0.25-0.45 h/m² plus 8-15 EUR/m² Sanier- or
          # Kalkputz.
          Op("verputzen", "Sanier- bzw. Kalkputz auftragen", "m2", (0.250, 0.450),
             material_per_unit=(8.00, 15.00), waste_factor=0.10),
          Op("aufbauen", "Grundierung und Neuanstrich", "m2", (0.110, 0.200)),
          Op("mat", "Schimmelentferner, Grundierung, Farbe", "m2", (0, 0), kind="material",
             material_per_unit=(6.00, 14.00), waste_factor=0.10)]),

    J(key="maler.strukturputz", trade="maler", group=G, segment=S,
      label_de="Struktur- oder Dekorputz innen", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(12, 45),
      # DE band: trustlocal.de Reibeputz 10-25 EUR/m² (the default answer).
      # AT: no AT source found; the old band is kept.
      market_band_at=(22, 48), market_band_de=(10, 25),
      confidence="low",
      note_keys=["untergrund_eben", "musteranstrich", "trocknung_nutzung"],
      guided_form=[
          Q("wandflaeche", "Wandfläche (nicht Bodenfläche)", "number", unit="m2",
            affects="qty", default=28.5, help_de=AUFMASS_HELP),
          Q("art", "Art", "choice", affects="variant",
            options=[("rollputz", "Rollputz"), ("reibeputz", "Reibeputz"),
                     ("spachtel_dekor", "Dekorspachtel / Beton-Optik")],
            default="reibeputz",
            note_if={"spachtel_dekor": "musteranstrich"}),
          Q_UNTERGRUND, Q_MOEBEL, Q_RAUMHOEHE],
      operations=[
          Op("grundieren", "Haftgrund", "m2", (0.025, 0.045)),
          # Wave C (mal-16): Reibeputz priced 26.7 EUR/m² against trustlocal.de
          # (11.12.2026, VAT not stated) Reibeputz 10-25, Dekorputz 25-50.
          # Hours and material as the review proposes; the material figure is
          # the analyst's estimate (2.5-3.5 kg/m² plus primer), not a shop
          # price. No Abdecken operation (mal-09): 0.03-0.05 h/m² more puts DE
          # at about 27 EUR/m², above the 25 the source gives; masking is the
          # setup line's "Schutzmaßnahmen".
          Op("auftragen", "Putz auftragen und strukturieren", "m2", (0.120, 0.240)),
          Op("mat", "Putz und Haftgrund", "m2", (0, 0), kind="material",
             material_per_unit=(3.50, 8.00), waste_factor=0.12)]),

    J(key="maler.risse_sanieren", trade="maler", group=G, segment=S,
      messy=False,
      label_de="Risse sanieren", unit="lfm",
      setup_hours=(0.6, 1.2), typical_size=(3, 25),
      market_band_at=(9, 28), market_band_de=(9, 30),
      confidence="low",
      # Not `untergrund_tragfaehig`: "Risse … sind nicht enthalten" on the
      # job whose operations are opening and filling the cracks.
      # Wave C (mal-09): a filled crack stays a visible stripe until the wall
      # is repainted, and nothing said the repaint is not in the price.
      # A hairline crack is not a structural question: only "Setzriss"
      # prints a cause note.
      note_keys=["anstrich_nach_rissen"],
      guided_form=[
          Q("laenge", "Risslänge gesamt", "number", unit="lfm", affects="qty", default=8),
          Q("art", "Art des Risses", "choice", affects="variant",
            options=[("haarriss", "Haarriss im Putz"),
                     ("setzriss", "Setzriss, durchgehend"),
                     ("anschlussfuge", "Anschlussfuge Wand/Decke")],
            default="haarriss",
            note_if={"setzriss": "setzriss_ursache"})],
      operations=[
          # Wave B re-fit (rates-07): 30.86 EUR/lfm AT at the sourced Maler
          # rate against 9-28 at the check size, and 30.32 at the 8 lfm the
          # form opens on. -22 %.
          Op("oeffnen", "Riss öffnen und entstauben", "lfm", (0.045, 0.105),
             debris_kg_per_unit=(0.3, 0.9)),
          Op("verfuellen", "Armieren und verspachteln", "lfm", (0.065, 0.150)),
          Op("schleifen", "Schleifen und ausbessern", "lfm", (0.035, 0.085)),
          Op("mat", "Armierband, Spachtel, Grundierung", "lfm", (0, 0), kind="material",
             material_per_unit=(1.20, 3.00), waste_factor=0.10)]),

    # ── Außen ─────────────────────────────────────────────────────────
    J(key="maler.fassade", trade="maler", group=G, segment=S,
      label_de="Fassadenanstrich", unit="m2",
      setup_hours=(3.0, 6.0),      # Gerüst koordinieren, absichern
      typical_size=(80, 300),
      # Net of scaffolding. Published bands (AT 18-44, DE 20-48) include the
      # Gerüst; this job explicitly does not, and geruest.standard in this same
      # catalogue is 6-14 EUR/m2. Quoting the estimate against a band that
      # measures a different scope was the catalogue's one standing validation
      # failure, and it was the band that was wrong, not the coefficients.
      market_band_at=(12, 34), market_band_de=(13, 38),
      confidence="medium",
      note_keys=["witterung", "fassade_haftung", "fassade_ausbessern"],
      guided_form=[
          Q("untergrund_aussen", "Untergrund", "choice", affects="variant",
            options=[("putz_intakt", "Putz, intakt gestrichen"),
                     ("putz_kreidend", "Putz, kreidend"),
                     ("wdvs_bestand", "Bestehendes WDVS"),
                     ("sichtbeton", "Sichtbeton")],
            default="putz_intakt",
            note_if={"putz_kreidend": "fassade_haftung"}),
          Q("hoehe", "Gebäudehöhe", "choice", affects="variant",
            options=[("bis_2", "Bis 2 Geschosse"), ("bis_4", "3 bis 4 Geschosse"),
                     ("ueber_4", "Mehr als 4 Geschosse")],
            default="bis_2", note_if={"ueber_4": "hoehenarbeit_sicherung"}),
          Q_GERUEST],
      operations=[
          # Wave C (mal-09): windows, doors, sills and the ground are always
          # covered on a facade; 0.03-0.06 h/m² plus 0.30-0.50 EUR/m² film and
          # tape as the finding proposes. Patching render is not priced; the
          # note `fassade_ausbessern` says so.
          Op("abdecken", "Fenster, Türen und Boden abdecken", "m2", (0.030, 0.060),
             material_per_unit=(0.30, 0.50)),
          Op("reinigen", "Fassade reinigen", "m2", (0.035, 0.070)),
          Op("grundierung", "Tiefengrund", "m2", (0.025, 0.045)),
          Op("anstrich2", "Fassadenanstrich, zwei Anstriche", "m2", (0.090, 0.150)),
          Op("fassadenfarbe", "Fassadenfarbe", "m2", (0, 0), kind="material",
             material_per_unit=(3.20, 6.50), waste_factor=0.10)]),

    J(key="maler.fassade_reinigen", trade="maler", group=G, segment=S,
      messy=False,
      label_de="Fassade reinigen", unit="m2",
      setup_hours=(1.5, 3.0), typical_size=(60, 250),
      # Wave C (mal-10): DE band per aroundhome.de/fassadenanstrich/preise-
      # kosten (04.08.2026, VAT not stated): cleaning as a stand-alone job
      # 8-25 EUR/m², impregnation 5-20 extra. AT: no source; kept.
      market_band_at=(7, 18), market_band_de=(10, 25),
      confidence="low",
      note_keys=["witterung"],
      guided_form=[
          Q("verschmutzung", "Verschmutzung", "choice", affects="variant",
            options=[("staub", "Staub und Flugschmutz"),
                     ("algen", "Algen und Grünbelag"),
                     ("graffiti", "Graffiti")],
            default="algen", note_if={"graffiti": "regie_abrechnung"},
            op_labels={"staub": {"mat": "Reiniger"},
                       "graffiti": {"biozid": "Graffiti-Entferner auftragen und einwirken lassen",
                                    "mat": "Reiniger und Graffiti-Entferner"}}),
          Q_GERUEST],
      operations=[
          # Wave C (mal-10). Algae — the default — take a biocide with a dwell
          # time, not a hydrophobing coat: that suits clinker, exposed concrete
          # or stone, not a painted render. Impregnation is now an answer
          # (default no; 4-8 EUR/m² when chosen, REPORT 4.2). Reinigen 0.06-
          # 0.11 h/m² and the biocide material 0.50-1.50 EUR/m² as the review
          # proposes (jobs.md §16); Abdecken as on the painted facade (mal-09).
          Op("abdecken", "Fenster, Türen und Boden abdecken", "m2", (0.030, 0.060),
             material_per_unit=(0.30, 0.50)),
          Op("reinigen", "Reinigen, Niederdruck", "m2", (0.060, 0.110)),
          Op("biozid", "Algen- und Biozidbehandlung", "m2", (0.030, 0.055)),
          # aroundhome (04.08.2026): Imprägnierung 5-20 EUR/m² extra. Hours
          # and product as pricing.py had them as a percentage (1.5-3 EUR/m²).
          Op("impraegnieren", "Imprägnierung auftragen", "m2", (0.030, 0.055),
             material_per_unit=(1.50, 3.00), waste_factor=0.08),
          Op("mat", "Reiniger und Algizid", "m2", (0, 0), kind="material",
             material_per_unit=(0.50, 1.50), waste_factor=0.08)]),

    J(key="maler.wdvs", trade="maler", group=G, segment=S,
      label_de="Wärmedämmverbundsystem (WDVS)", unit="m2",
      setup_hours=(6.0, 12.0), typical_size=(90, 320),
      # Also net of scaffolding, for the same reason as maler.fassade.
      # Published 120-220 (AT) / 130-250 (DE) include Gerüst.
      # Wave C (jobs.md §17): top narrowed. energiesparhaus.at forum 85452
      # (05/2026, gross, NÖ/Stmk) about 140 EUR/m² incl. Gerüst, so about
      # 100-110 net without it; verbraucherzentrale.de (28.09.2026) 150-200
      # incl. Gerüst, about 110-160 net of VAT and Gerüst.
      market_band_at=(105, 160), market_band_de=(110, 170),
      confidence="low",
      note_keys=["witterung", "wdvs_details",
                 "foerderung"],
      guided_form=[
          Q("hoehe", "Gebäudehöhe", "choice", affects="variant",
            options=[("bis_2", "Bis 2 Geschosse"), ("bis_4", "3 bis 4 Geschosse"),
                     ("ueber_4", "Mehr als 4 Geschosse")],
            default="bis_2"),
          Q("daemmstoff", "Dämmstoff", "choice", affects="variant",
            options=[("eps", "EPS"), ("mineralwolle", "Mineralwolle"),
                     ("holzfaser", "Holzfaser")],
            default="eps"),
          Q("staerke", "Dämmstärke", "choice", affects="variant",
            options=[("12", "12 cm"), ("16", "16 cm"), ("20", "20 cm")],
            default="16"),
          Q_GERUEST],
      operations=[
          Op("vorbereiten", "Untergrund prüfen und vorbereiten", "m2", (0.050, 0.100)),
          Op("kleben", "Dämmplatten kleben und dübeln", "m2", (0.220, 0.380)),
          Op("armieren", "Armierungsschicht mit Gewebe", "m2", (0.180, 0.300)),
          Op("oberputz", "Grundierung und Oberputz", "m2", (0.140, 0.240)),
          Op("details", "Sockel, Laibungen und Anschlüsse", "m2", (0.070, 0.150)),
          Op("mat", "Dämmung, Kleber, Gewebe, Putz", "m2", (0, 0), kind="material",
             material_per_unit=(38.00, 72.00), waste_factor=0.10)]),

    J(key="maler.holzschutz", trade="maler", group=G, segment=S,
      label_de="Holzfassade oder Zaun lasieren", unit="m2",
      setup_hours=(1.0, 2.0), typical_size=(20, 120),
      market_band_at=(13, 32), market_band_de=(13, 34),
      confidence="low",
      # The interval is per Bauteil (extra_forms.py): a decking board is
      # oiled every one to two years, a glazed façade is not.
      note_keys=["witterung"],
      guided_form=[
          Q("zustand_holz", "Zustand", "choice", affects="variant",
            options=[("neu", "Neu, unbehandelt"),
                     ("lasiert_intakt", "Lasiert, intakt"),
                     ("vergraut", "Vergraut oder abblätternd")],
            default="vergraut",
            # The preparation is priced, so the note says so.
            note_if={"vergraut": "holz_vorbereitung"})],
      operations=[
          Op("vorbereiten", "Reinigen, schleifen, entgrauen", "m2", (0.060, 0.130)),
          Op("lasieren", "Zweimal streichen", "m2", (0.070, 0.130)),
          Op("mat", "Holzschutzlasur", "m2", (0, 0), kind="material",
             material_per_unit=(2.20, 5.00), waste_factor=0.10)]),

    J(key="maler.bodenbeschichtung", trade="maler", group=G, segment=S,
      label_de="Bodenbeschichtung Garage oder Keller", unit="m2",
      setup_hours=(1.5, 3.0), typical_size=(15, 60),
      market_band_at=(30, 70), market_band_de=(30, 75),
      confidence="low",
      note_keys=["trocknung_nutzung", "raumklima"],
      guided_form=[
          Q("untergrund_boden", "Untergrund", "choice", affects="variant",
            options=[("beton_neu", "Beton, neu"), ("beton_alt", "Beton, alt"),
                     ("estrich", "Estrich"), ("beschichtet", "Bereits beschichtet")],
            default="beton_alt"),
          # The surcharge was spread over every line and the note was the
          # plumber's. Now a line of its own (audit_maler.py) and a floor note.
          Q("feuchte", "Aufsteigende Feuchte bekannt", "bool", affects="variant",
            default=False, adds={"True": ["feuchtesperre"]},
            note_if={"False": "boden_trocken", "True": "boden_feuchte"})],
      operations=[
          Op("schleifen", "Schleifen und entstauben", "m2", (0.060, 0.120),
             debris_kg_per_unit=(0.5, 1.5)),
          Op("grundieren", "Epoxid-Grundierung", "m2", (0.040, 0.080)),
          # One more coat of Epoxid primer. The money is what the old
          # percentage came to (about 11 EUR/m²); no source, an estimate.
          Op("feuchtesperre", "Feuchtigkeitssperre (Epoxidgrund, zusätzlicher Auftrag)", "m2",
             (0.030, 0.070), material_per_unit=(4.00, 10.00), waste_factor=0.10),
          Op("beschichten", "Beschichtung auftragen", "m2", (0.060, 0.120)),
          Op("mat", "Grundierung und Beschichtung", "m2", (0, 0), kind="material",
             material_per_unit=(13.00, 26.00), waste_factor=0.10)]),
]
