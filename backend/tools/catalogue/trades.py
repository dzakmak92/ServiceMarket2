from schema import JobType, Operation as Op, Question as Q

# Shared answers, same vocabulary as the deep trade files.
Q_BAUJAHR = Q("baujahr", "Baujahr", "number", unit="Jahr", affects="note")
Q_ABSPERR = Q("absperrventil", "Absperrventil vorhanden und dicht", "bool",
              affects="note", default=True, note_if={"False": "kein_absperrventil"})
Q_ALTANLAGE = Q("altanlage", "Zustand der Bestandsanlage", "choice", affects="note",
                options=[("modern", "Modern, mit FI"),
                         ("mit_pe", "Älter, aber mit Schutzleiter"),
                         ("klassisch_null", "Klassische Nullung / kein PE"),
                         ("unbekannt", "Unbekannt")],
                default="unbekannt",
                note_if={"klassisch_null": "klassische_nullung",
                         "unbekannt": "altanlage_unbekannt"})

# Boden & Fliesen moved to boden_deep.py when the group was deepened from six
# job types to twenty — the six here were reproduced there with guided forms,
# so leaving them would have duplicated every key.
#
# The Sanitär and Elektrik lists below are different: sanitaer_deep.py and
# elektrik_deep.py *add* to them rather than replace them. These seven job
# types were the odd ones out in two otherwise-deep trades — a Wärmepumpe had
# a survey and a Gastherme did not — so they carry guided forms too now. The
# remaining trades have none by design: they are wide coverage, not depth.

# ── Sanitär ───────────────────────────────────────────────────────────
# Bands here are per PIECE (unit Stk), so band_basis is the whole job.
#
# Wave C (san-02): the four "tauschen/montieren" jobs priced labour and
# Kleinmaterial only, while their labels — and every price a customer
# compares them with — include the WC, the basin, the tap or the screen. Each
# now carries the product as its own material line, and `liefert` ("Wer
# liefert?", priced in pricing.py) removes it when the customer supplies it.
# The product ranges are the review's (finding san-02), inside the cited
# market figures; they are estimates, not a price list.
from sanitaer_deep import (SRC_AROUNDHOME, SRC_INFINA, SRC_DAIBAU,  # noqa: E402
                           SRC_REDUCO, SRC_BOSCH, SRC_CI_GAESTE_WC, SRC_MJ_WC,
                           SRC_CI_LECK, Q_LIEFERT)

SANITAER = [
    JobType(
        key="sanitaer.wc_tauschen", messy=False, trade="sanitaer",
        label_de="WC tauschen (wandhängend)", unit="Stk",
        # san-08: 2.8-5.4 h for a ceramic swap on an existing Vorwand was
        # about twice the work (meister-job 09/2026: Montage 70-150 EUR,
        # Demontage 40-50 EUR gross). Hours as the review proposed.
        setup_hours=(0.5, 0.8), typical_size=(1, 1),
        # AT: infina.at 04/2026 WC 600-2,700 incl. installation (VAT not
        # stated). DE: meister-job 09/2026, the sum of its parts — Montage
        # 70-150 + Demontage/Entsorgung 40-50 + Wand-WC 100-800 = 210-1,000
        # gross = 176-840 net.
        market_band_at=(600, 2700), market_band_de=(176, 840),
        band_basis="total", note_keys=["absperrventil", "altgeraet_entsorgung"],
        confidence="medium", sources=[SRC_INFINA, SRC_MJ_WC, SRC_AROUNDHOME],
        guided_form=[
            Q("anzahl", "Anzahl WCs", "number", unit="Stk", affects="qty", default=1),
            Q("montageart", "Montageart", "choice", affects="variant",
              options=[("wandhaengend_bestand", "Wandhängend, Vorwand vorhanden"),
                       ("stand", "Stand-WC gegen Stand-WC"),
                       ("umbau_wandhaengend", "Stand-WC auf wandhängend umbauen")],
              default="wandhaengend_bestand",
              note_if={"umbau_wandhaengend": "vorwand_erforderlich"}),
            Q("spuelkasten", "Spülkasten", "choice", affects="variant",
              options=[("unterputz_bleibt", "Unterputz, bleibt"),
                       ("unterputz_neu", "Unterputz, wird getauscht"),
                       ("aufputz", "Aufputz")],
              default="unterputz_bleibt",
              note_if={"unterputz_neu": "oeffnung_wand"}),
            Q_LIEFERT,
            Q_ABSPERR, Q_BAUJAHR],
        operations=[
            Op("demontage", "Altgerät demontieren", "Stk", (0.3, 0.6),
               debris_kg_per_unit=(20, 35)),
            Op("montage", "WC montieren und anschließen", "Stk", (0.8, 1.5)),
            Op("dichtheit", "Dichtheitsprüfung", "Stk", (0.1, 0.2)),
            Op("material", "Kleinmaterial, Dichtungen, Silikon", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(35, 80)),
            # Inside meister-job's Wand-WC 100-800 gross (84-672 net).
            Op("keramik", "WC-Keramik inkl. WC-Sitz", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(180, 450)),
        ],
    ),
    JobType(
        key="sanitaer.waschtisch", messy=False, trade="sanitaer",
        label_de="Waschtisch mit Armatur tauschen", unit="Stk",
        setup_hours=(0.5, 0.9), typical_size=(1, 1),
        # AT: daibau 03/2026 Waschbecken-Montage 150-1,050 (VAT not stated).
        # DE: clean-invoice 04/2026 Waschbecken und Armatur 400-800 (VAT not
        # stated).
        market_band_at=(150, 1050), market_band_de=(400, 800),
        band_basis="total", note_keys=["altgeraet_entsorgung"],
        confidence="medium", sources=[SRC_DAIBAU, SRC_CI_GAESTE_WC, SRC_AROUNDHOME],
        guided_form=[
            Q("anzahl", "Anzahl Waschtische", "number", unit="Stk", affects="qty",
              default=1),
            Q("typ", "Ausführung", "choice", affects="variant",
              options=[("standard", "Standard-Waschtisch"),
                       ("moebel", "Möbelwaschtisch mit Unterschrank"),
                       ("aufsatz", "Aufsatzbecken")],
              default="standard"),
            Q("anschluesse", "Anschlüsse", "choice", affects="variant",
              options=[("passend", "Vorhanden und passend"),
                       ("versetzen", "Müssen versetzt werden"),
                       ("neu", "Neu herzustellen")],
              default="passend",
              note_if={"versetzen": "oeffnung_wand", "neu": "oeffnung_wand"}),
            Q_LIEFERT,
            Q_ABSPERR, Q_BAUJAHR],
        operations=[
            Op("demontage", "Altgerät demontieren", "Stk", (0.4, 0.7),
               debris_kg_per_unit=(15, 30)),
            Op("montage", "Waschtisch und Armatur montieren", "Stk", (1.0, 1.8)),
            Op("material", "Eckventile, Siphon, Kleinmaterial", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(45, 95)),
            Op("waschtisch", "Waschtisch inkl. Befestigung", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(120, 450)),
            # aroundhome: Waschtischarmatur 250-600 gross including fitting.
            Op("armatur", "Waschtischarmatur", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(60, 250)),
        ],
    ),
    JobType(
        key="sanitaer.therme_tausch", trade="sanitaer",
        label_de="Gastherme tauschen", unit="Stk",
        setup_hours=(1.0, 1.8), typical_size=(1, 1),
        # DE: reduco 12/2026 Gasetagenheizung 1:1 3,500-5,000 (VAT not
        # stated, not re-opened). AT: no source for a like-for-like swap
        # without a new flue — Bosch AT gives 4,800-12,000 with Abgas and a
        # 3,500-6,000 device, above this job's device line — so the AT band is
        # the old, unsourced one (confidence low).
        market_band_at=(2600, 4800), market_band_de=(3500, 5000),
        band_basis="total", confidence="low", sources=[SRC_REDUCO, SRC_BOSCH],
        # san-18: the hydraulic balancing is not part of a 1:1 swap here;
        # say so rather than price an unverified figure.
        note_keys=["rauchfangkehrer", "gasleitung_normgerecht", "foerderung",
                   "hydraulischer_abgleich"],
        guided_form=[
            Q("abgas", "Abgasführung", "choice", affects="variant",
              options=[("bestand_nutzbar", "Bestand weiter nutzbar"),
                       ("neu_erforderlich", "Neu erforderlich"),
                       ("ungeklaert", "Noch zu klären")],
              default="bestand_nutzbar",
              note_if={"neu_erforderlich": "rauchfangkehrer",
                       "ungeklaert": "rauchfangkehrer"}),
            Q("standort", "Standort", "choice", affects="variant",
              options=[("bad_kueche", "Bad oder Küche"), ("keller", "Keller"),
                       ("dachboden", "Dachboden")],
              default="bad_kueche"),
            Q("baujahr_anlage", "Baujahr der Altanlage", "number", unit="Jahr",
              affects="note",
              help_de="Über 20 Jahre: Ersatzteile oft nicht mehr verfügbar"),
            Q("umstellung", "Wechsel des Energieträgers geplant", "bool",
              affects="note", default=False, note_if={"True": "foerderung"})],
        operations=[
            Op("demontage", "Altgerät demontieren, Anlage entleeren", "Stk", (1.5, 2.5),
               debris_kg_per_unit=(35, 60)),
            Op("geraet", "Gastherme inkl. Montagezubehör", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(1800, 2900)),
            Op("montage", "Montage, Anschluss Gas/Wasser/Strom", "Stk", (4.5, 7.0)),
            # san-18: a condensing boiler needs its condensate drained and
            # neutralised; the review's figure (catalogue/sanitaer/jobs.md).
            Op("kondensat", "Kondensatanschluss und Neutralisation", "Stk", (0.5, 1.0),
               material_per_unit=(40, 120)),
            Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (1.2, 2.0)),
        ],
    ),
    JobType(
        key="sanitaer.rohrbruch", trade="sanitaer",
        label_de="Rohrbruch orten und reparieren", unit="psch",
        setup_hours=(0.8, 1.5), typical_size=(1, 1),
        # AT: daibau 03/2026 Rohrbruch 250-2,150 (VAT not stated). DE:
        # clean-invoice 03/2026 Leckortung 200-600 plus a repair in wall or
        # floor 500-2,000 = 700-2,600 (not re-opened; the default prices both).
        market_band_at=(250, 2150), market_band_de=(700, 2600),
        # `oeffnung_wand` rides on the opening line: a visible leak drops it.
        band_basis="total", note_keys=["folgeschaeden"],
        confidence="medium", sources=[SRC_DAIBAU, SRC_CI_LECK],
        # The one job in this file that is sold at night. Notdienst is a
        # different service at a different rate, not a surcharge on this one.
        emergency_capable=True,
        guided_form=[
            Q("ort", "Vermutete Schadensstelle", "choice", affects="variant",
              options=[("sichtbar", "Sichtbar zugänglich"),
                       ("wand", "In der Wand"), ("boden", "Im Boden oder Estrich"),
                       ("unbekannt", "Unbekannt")],
              default="unbekannt",
              note_if={"boden": "leitungsortung", "unbekannt": "leitungsortung"}),
            # san-07: "nicht abgestellt" printed the note about a missing
            # valve, which says something else.
            Q("wasser_ab", "Wasser ist abgestellt", "bool", affects="note",
              default=False, note_if={"False": "wasser_nicht_abgestellt"}),
            Q("zeit", "Einsatzzeit", "choice", affects="variant",
              options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                       ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
              default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"}),
            Q("folgeschaden", "Bereits Wasserschaden sichtbar", "bool",
              affects="note", default=True, note_if={"True": "folgeschaeden"}),
            Q_BAUJAHR],
        # san-07: out of hours a Meister makes safe — shuts off, secures,
        # fits a temporary seal — and repairs on the next working day. The
        # make-safe is the Notdienst position; locating, opening and the
        # repair keep the weekday rate (`weekday_rate`), so a night call no
        # longer bills the whole repair at twice the rate.
        operations=[
            Op("absichern", "Absichern und Provisorium (Notdienst)", "psch", (1.0, 2.0),
               only_if="notdienst", note_keys=["reparatur_werktag"]),
            Op("ortung", "Leckortung", "psch", (1.0, 2.5), weekday_rate=True),
            Op("oeffnen", "Wand/Boden öffnen", "psch", (1.0, 2.5),
               debris_kg_per_unit=(30, 90), weekday_rate=True,
               note_keys=["oeffnung_wand"]),
            Op("reparatur", "Rohr reparieren, Dichtheitsprüfung", "psch", (1.5, 3.5),
               weekday_rate=True),
            Op("material", "Rohrmaterial, Fittings", "psch", (0.0, 0.0),
               kind="material", material_per_unit=(60, 220)),
        ],
    ),
]

# ── Elektrik ──────────────────────────────────────────────────────────
ELEKTRIK = [
    JobType(
        key="elektrik.steckdose", trade="elektrik",
        label_de="Steckdose setzen (Unterputz, Bestand)", unit="Stk",
        setup_hours=(0.2, 0.35), typical_size=(1, 6),
        market_band_at=(70, 180), market_band_de=(75, 190),
        band_basis="total", note_keys=["e_befund", "altbau_leitungen"],
        guided_form=[
            Q("anzahl", "Anzahl Steckdosen", "number", unit="Stk", affects="qty",
              default=1),
            Q("wand", "Wandaufbau", "choice", affects="variant",
              options=[("hohlwand", "Gipskarton / Hohlwand"),
                       ("ziegel", "Ziegel oder Putz"), ("beton", "Beton")],
              default="ziegel", note_if={"beton": "staub"}),
            Q("leitung", "Zuleitung", "choice", affects="variant",
              options=[("vorhanden", "Vorhanden, abzweigbar"),
                       ("neue_zuleitung", "Neue Zuleitung erforderlich")],
              default="vorhanden",
              # The answer carries a 45-90 % uplift for that feed, so the
              # note says it is priced rather than "nicht im Angebot enthalten".
              note_if={"neue_zuleitung": "neue_zuleitung_enthalten"}),
            Q_ALTANLAGE, Q_BAUJAHR],
        operations=[
            # elek-13: one socket priced 165 EUR, six 611; elektroklar.at 2026
            # Steckdose 89, weitere 59 EUR gross. Hours as the review proposed.
            Op("dose", "Dose setzen (Dosenfräse)", "Stk", (0.22, 0.38),
               debris_kg_per_unit=(2, 6)),
            Op("anschluss", "Verdrahten und anschließen", "Stk", (0.10, 0.18)),
            Op("material", "Dose, Einsatz, Abdeckung", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(12, 35)),
        ],
    ),
    JobType(
        key="elektrik.leitung_verlegen", trade="elektrik",
        label_de="Leitung verlegen (Unterputz)", unit="lfm",
        setup_hours=(0.8, 1.4), typical_size=(10, 60),
        market_band_at=(15, 35), market_band_de=(16, 38),
        note_keys=["e_befund", "staub"],
        guided_form=[
            Q("laenge", "Leitungslänge", "number", unit="lfm", affects="qty",
              default=25),
            Q("verlegung", "Verlegung", "choice", affects="variant",
              options=[("unterputz", "Unterputz, Schlitz fräsen"),
                       ("hohlraum", "Im Hohlraum oder Kabelkanal"),
                       ("aufputz", "Aufputz")],
              default="unterputz", note_if={"unterputz": "staub"}),
            Q("untergrund", "Wandaufbau", "choice", affects="variant",
              options=[("gipskarton", "Gipskarton"), ("ziegel", "Ziegel"),
                       ("beton", "Beton")],
              default="ziegel", note_if={"beton": "staub"}),
            Q("durchbruch", "Wand- oder Deckendurchbrüche nötig", "bool",
              affects="note", default=False, note_if={"True": "mauerdurchbruch"}),
            Q_ALTANLAGE],
        operations=[
            # Mauernutfräse, 3-5 lfm/h. The first pass assumed hand chiselling
            # and produced 42 EUR/lfm against a 15-35 market band.
            Op("schlitz", "Schlitz fräsen", "lfm", (0.06, 0.11),
               debris_kg_per_unit=(3, 8)),
            Op("verlegen", "Leitung verlegen", "lfm", (0.035, 0.065)),
            Op("verschliessen", "Schlitz verschließen", "lfm", (0.05, 0.09),
               material_per_unit=(1.20, 2.50)),
            Op("kabel", "Kabel NYM", "lfm", (0.0, 0.0), kind="material",
               material_per_unit=(1.80, 3.50), waste_factor=0.08),
        ],
    ),
    JobType(
        key="elektrik.verteiler", trade="elektrik",
        label_de="Verteiler erneuern (Wohnung)", unit="Stk",
        setup_hours=(1.0, 1.8), typical_size=(1, 1),
        market_band_at=(900, 2200), market_band_de=(950, 2400),
        band_basis="total", note_keys=["e_befund", "abschaltung"],
        guided_form=[
            Q("stromkreise", "Anzahl Stromkreise", "number", unit="Stk",
              affects="note", default=12),
            Q("fi_vorhanden", "FI-Schutzschalter vorhanden", "bool", affects="note",
              default=False, note_if={"False": "fi_nachruesten"}),
            Q("platz", "Platz im Verteilerfeld ausreichend", "bool", affects="note",
              default=True, note_if={"False": "verteiler_erweiterung"}),
            Q_ALTANLAGE, Q_BAUJAHR],
        operations=[
            Op("demontage", "Altverteiler demontieren", "Stk", (1.0, 1.8),
               debris_kg_per_unit=(8, 18)),
            Op("montage", "Verteiler montieren und verdrahten", "Stk", (5.0, 9.0)),
            Op("pruefung", "Prüfung und Protokoll", "Stk", (1.0, 2.0)),
            Op("material", "Verteiler, LS-Schalter, FI", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(320, 780)),
        ],
    ),
]

# ── Trockenbau & Abriss ───────────────────────────────────────────────
TROCKENBAU = [
    JobType(
        key="trockenbau.staenderwand", trade="trockenbau",
        label_de="Ständerwand (doppelt beplankt)", unit="m2",
        setup_hours=(1.0, 1.8), typical_size=(8, 30),
        market_band_at=(45, 85), market_band_de=(45, 90),
        note_keys=["statik_nicht_tragend"],
        operations=[
            Op("staender", "Ständerwerk stellen", "m2", (0.20, 0.35),
               material_per_unit=(6.00, 10.00)),
            Op("daemmung", "Dämmung einlegen", "m2", (0.06, 0.12),
               material_per_unit=(3.50, 6.50)),
            Op("beplankung", "Doppelt beplanken", "m2", (0.24, 0.38),
               material_per_unit=(8.00, 13.00), waste_factor=0.08),
            Op("spachteln", "Spachteln Q2", "m2", (0.10, 0.17),
               material_per_unit=(1.20, 2.20)),
        ],
    ),
]
ABRISS = [
    JobType(
        key="abriss.estrich", trade="abriss",
        label_de="Estrich entfernen", unit="m2",
        setup_hours=(1.5, 2.5), typical_size=(15, 60),
        market_band_at=(20, 45), market_band_de=(20, 48),
        note_keys=["asbest_vor_1990", "staub", "abtransport"],
        operations=[
            # 5-7 cm cement screed at ~2,000 kg/m3 = 100-140 kg/m2.
            Op("abbruch", "Estrich abbrechen", "m2", (0.28, 0.50),
               debris_kg_per_unit=(100, 145)),
            Op("entsorgung", "Entsorgung Bauschutt", "m2", (0.0, 0.0), kind="disposal"),
        ],
    ),
    JobType(
        key="abriss.nichttragende_wand", trade="abriss",
        label_de="Nichttragende Wand abbrechen", unit="m2",
        setup_hours=(1.2, 2.2), typical_size=(6, 25),
        market_band_at=(30, 70), market_band_de=(30, 75),
        note_keys=["statik_nicht_tragend", "asbest_vor_1990", "staub"],
        operations=[
            # 10-12 cm brick/block at ~1,400 kg/m3 = 140-170 kg/m2.
            Op("abbruch", "Wand abbrechen", "m2", (0.35, 0.65),
               debris_kg_per_unit=(140, 175)),
            Op("entsorgung", "Entsorgung Bauschutt", "m2", (0.0, 0.0), kind="disposal"),
        ],
    ),
]

ALL = SANITAER + ELEKTRIK + TROCKENBAU + ABRISS
