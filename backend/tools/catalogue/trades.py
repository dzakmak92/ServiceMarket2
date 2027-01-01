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
from sanitaer_deep import Q_LIEFERT  # noqa: E402

SANITAER = [
    JobType(
        key="sanitaer.wc_tauschen", messy=False, trade="sanitaer",
        label_de="WC tauschen (wandhängend)", unit="Stk",
        # san-08: 2.8-5.4 h for a ceramic swap on an existing Vorwand was
        # about twice the work (meister-job 09/2026: Montage 70-150 EUR,
        # Demontage 40-50 EUR gross). Hours as the review proposed.
        setup_hours=(0.5, 0.8), typical_size=(1, 1),
        # DE: meister-job 09/2026, the sum of its parts — Montage 70-150 +
        # Demontage/Entsorgung 40-50 + Wand-WC 100-800 = 210-1,000 gross =
        # 176-840 net. That is this job's scope: a ceramic onto a Vorwand
        # that is already there.
        # AT (Wave C merge review): infina.at 04/2026 gives "WC 600-2,700
        # incl. installation" in a Badsanierung guide, where the WC comes
        # with its Vorwand and concealed cistern. That scope is not this
        # job's — clean-invoice 04/2026 prices the Vorwandelement on top of
        # a swap (material 200-400 + Einbau 300-600) — so its top end is
        # not a swap. The band keeps infina's 600 floor (the one AT figure)
        # and ends at aroundhome 02/2026's wall-hung WC including fitting,
        # 1,800 gross = 1,513 net: the same scope without the Vorwand.
        market_band_at=(600, 1513), market_band_de=(176, 840),
        band_basis="total", note_keys=["altgeraet_entsorgung"],
        confidence="medium",
        guided_form=[
            Q("anzahl", "Anzahl WCs", "number", unit="Stk", affects="qty", default=1),
            Q("montageart", "Montageart", "choice", affects="variant",
              options=[("wandhaengend_bestand", "Wandhängend, Vorwand vorhanden"),
                       ("stand", "Stand-WC gegen Stand-WC"),
                       ("umbau_wandhaengend", "Stand-WC auf wandhängend umbauen")],
              default="wandhaengend_bestand",
              uplift={"stand": (-0.15, -0.08)},
              adds={"umbau_wandhaengend": ["vorwandelement", "betaetigungsplatte",
                                           "vorwand_montage", "anschluss_umbau"]},
              note_if={"umbau_wandhaengend": "vorwand_erforderlich"}),
            # Audit: a new concealed cistern is the three lines daibau prices
            # (sanitaer_gold_a.WC_VORWAND_OPS), not 35-65 % on everything. The
            # conversion brings its own, so the question is void there.
            Q("spuelkasten", "Spülkasten", "choice", affects="variant",
              options=[("unterputz_bleibt", "Unterputz, bleibt"),
                       ("unterputz_neu", "Unterputz, wird getauscht"),
                       ("aufputz", "Aufputz, bleibt")],
              default="unterputz_bleibt",
              adds={"unterputz_neu": ["vorwandelement", "betaetigungsplatte",
                                      "vorwand_montage"]},
              ignored_if={"montageart": ["umbau_wandhaengend"]},
              note_if={"unterputz_neu": "vorwand_tausch"}),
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
        confidence="medium",
        guided_form=[
            Q("anzahl", "Anzahl Waschtische", "number", unit="Stk", affects="qty",
              default=1),
            Q("typ", "Ausführung", "choice", affects="variant",
              options=[("standard", "Standard-Waschtisch"),
                       ("moebel", "Möbelwaschtisch mit Unterschrank"),
                       ("aufsatz", "Aufsatzbecken")],
              default="standard",
              # A Möbelwaschtisch is 350-1,000 against 120-450 (the review,
              # jobs.md); audit: on the basin, not on the tap and the valves.
              uplift={"moebel": (0.15, 0.30), "aufsatz": (0.10, 0.25)},
              material_uplift={"moebel": (1.22, 1.53), "aufsatz": (0.27, 0.63)},
              uplift_ops={"moebel": ["montage"], "aufsatz": ["montage"]},
              material_uplift_ops={"moebel": ["waschtisch"], "aufsatz": ["waschtisch"]}),
            Q("anschluesse", "Anschlüsse", "choice", affects="variant",
              options=[("passend", "Vorhanden und passend"),
                       ("versetzen", "Müssen versetzt werden"),
                       ("neu", "Neu herzustellen")],
              default="passend",
              # Audit: lines instead of 35-100 % on the whole job.
              adds={"versetzen": ["anschluss_versetzen"], "neu": ["anschluss_neu"]},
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
            # daibau 03/2026: moving a water or waste pipe by up to 2 m incl.
            # chasing and debris 600-1,200 EUR (AT).
            Op("anschluss_versetzen", "Wasser- und Abwasseranschluss versetzen (bis 2 m), "
               "Wand öffnen und schließen", "Stk", (4.5, 9.0), material_per_unit=(40, 90),
               optional=True),
            # listando 08/2026: a new concealed connection 600-1,000 EUR (DE).
            Op("anschluss_neu", "Wasser- und Abwasseranschluss neu herstellen, Wand öffnen "
               "und schließen", "Stk", (4.5, 8.5), material_per_unit=(60, 130), optional=True),
        ],
        # The swap plus that line, in the country whose page prices it.
        band_by_answer={"anschluesse": {"versetzen": {"AT": (750, 2250), "DE": None},
                                        "neu": {"AT": None, "DE": (1000, 1800)}}},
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
        band_basis="total", confidence="low",
        # san-18: the hydraulic balancing is not part of a 1:1 swap here;
        # say so rather than price an unverified figure.
        note_keys=["rauchfangkehrer", "foerderung", "hydraulischer_abgleich",
                   "gas_gmodg_de"],
        guided_form=[
            Q("abgas", "Abgasführung", "choice", affects="variant",
              options=[("bestand_nutzbar", "Bestand weiter nutzbar"),
                       ("neu_erforderlich", "Neu erforderlich"),
                       ("ungeklaert", "Noch zu klären")],
              default="bestand_nutzbar",
              # Audit: a new flue is a line (reduco 12/2026: 600-2,500), it
              # does not make the boiler dearer.
              uplift={"ungeklaert": (0.10, 0.25)}, uplift_ops={"ungeklaert": ["montage"]},
              adds={"neu_erforderlich": ["abgasanlage"]},
              note_if={"bestand_nutzbar": "gasleitung_normgerecht",
                       "neu_erforderlich": "gasleitung_ohne_abgas",
                       "ungeklaert": "abgas_ungeklaert"}),
            Q("standort", "Standort", "choice", affects="variant",
              options=[("bad_kueche", "Bad oder Küche"), ("keller", "Keller"),
                       ("dachboden", "Dachboden")],
              default="bad_kueche")],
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
            Op("abgasanlage", "Abgasanlage erneuern bzw. Rauchfang sanieren", "Stk", (0.0, 0.0),
               kind="other", material_per_unit=(600, 2500), optional=True),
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
        # The note about the wall rides on the opening line: a visible leak drops it.
        band_basis="total", note_keys=["folgeschaeden"],
        confidence="medium",
        # The one job in this file that is sold at night. Notdienst is a
        # different service at a different rate, not a surcharge on this one.
        emergency_capable=True,
        guided_form=[
            Q("ort", "Vermutete Schadensstelle", "choice", affects="variant",
              options=[("sichtbar", "Sichtbar zugänglich"),
                       ("wand", "In der Wand"), ("boden", "Im Boden oder Estrich"),
                       ("unbekannt", "Unbekannt")],
              default="unbekannt",
              note_if={"boden": "leck_ort_unbekannt", "unbekannt": "leck_ort_unbekannt"}),
            # san-07: "nicht abgestellt" printed the note about a missing
            # valve, which says something else.
            Q("wasser_ab", "Wasser ist abgestellt", "bool", affects="note",
              default=False, note_if={"False": "wasser_nicht_abgestellt"}),
            Q("zeit", "Einsatzzeit", "choice", affects="variant",
              options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                       ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
              default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"}),
            Q("folgeschaden", "Bereits Wasserschaden sichtbar", "bool",
              affects="note", default=True, note_if={"True": "wasserschaden_trocknung"}),
            Q_BAUJAHR],
        # san-07: out of hours a Meister makes safe — shuts off, secures,
        # fits a temporary seal — and repairs on the next working day. The
        # make-safe is the Notdienst position; locating, opening and the
        # repair keep the weekday rate (`weekday_rate`), so a night call no
        # longer bills the whole repair at twice the rate.
        operations=[
            Op("absichern", "Absichern und Provisorium (Notdienst)", "psch", (1.0, 2.0),
               only_if="notdienst", note_keys=["reparatur_werktag"]),
            # Audit: the repair on the next working day is a second trip.
            Op("zweite_anfahrt", "Zweite Anfahrt zur Reparatur (Werktag)", "psch", (0.5, 0.8),
               only_if="notdienst", weekday_rate=True, uplift_exempt=True),
            Op("ortung", "Leckortung", "psch", (1.0, 2.5), weekday_rate=True),
            Op("oeffnen", "Wand/Boden öffnen", "psch", (1.0, 2.5),
               debris_kg_per_unit=(30, 90), weekday_rate=True,
               # daibau's Rohrbruch covers opening the wall, not closing it.
               note_keys=["oeffnung_ohne_schliessen"]),
            Op("reparatur", "Rohr reparieren, Dichtheitsprüfung", "psch", (1.5, 3.5),
               weekday_rate=True),
            Op("material", "Rohrmaterial, Fittings", "psch", (0.0, 0.0),
               kind="material", material_per_unit=(60, 220)),
        ],
    ),
]

# ── Elektrik ──────────────────────────────────────────────────────────
# Sources: `sources.py` (the figures of elektrik_deep's old SOURCES table);
# the Wave C values: the comment above each job.

ELEKTRIK = [
    JobType(
        key="elektrik.steckdose", trade="elektrik",
        label_de="Steckdose setzen (Unterputz, Bestand)", unit="Stk",
        # elek-13: a socket from an existing box is not a renovation. With the
        # default "Renovierung, leer" it carried 0.4-0.8 h of Schutzmaßnahmen
        # and opened at 165 EUR against elektroklar.at 2026 Steckdose 89 +
        # Anfahrt 69 gross = 132 net. The setup is the Anfahrt and the dust
        # sheet: 0.5-0.8 h, as the review proposed for a small condition add.
        messy=False, setup_hours=(0.5, 0.8), typical_size=(1, 6),
        # Per piece (E5): elek-13 band AT 60-140, DE 55-130 per Stk, from
        # elektroklar.at (89 / weitere 59 gross + Anfahrt), auftragsglueck.de
        # (50-80 gross, 100-150 with Leitung) and clean-invoice (80-150).
        market_band_at=(60, 140), market_band_de=(55, 130),
        band_basis="per_unit", note_keys=["e_befund", "altbau_leitungen"],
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
              # Elektrik audit (1 January 2027): the feed is its own four
              # lines at the metres below, not a 45-90 % surcharge.
              adds={"neue_zuleitung": ["schlitz", "verlegen", "verschliessen", "kabel"]},
              note_if={"neue_zuleitung": "neue_zuleitung_enthalten"}),
            Q("sd_laenge", "Leitungslänge je Steckdose, wenn neu", "number", unit="lfm",
              default=4, affects="variant",
              help_de="Von der nächsten abzweigbaren Dose oder vom Verteiler bis zur neuen "
                      "Steckdose."),
            # Baujahr attaches the asbestos note (estimator.ASBEST_BY_JOB): a
            # Hinweis, not a price.
            Q_ALTANLAGE, Q_BAUJAHR],
        operations=[
            # elek-13: one socket priced 165 EUR, six 611; elektroklar.at 2026
            # Steckdose 89, weitere 59 EUR gross. Hours as the review proposed.
            Op("dose", "Dose setzen (Dosenfräse)", "Stk", (0.22, 0.38),
               debris_kg_per_unit=(2, 6)),
            Op("anschluss", "Verdrahten und anschließen", "Stk", (0.10, 0.18)),
            Op("material", "Dose, Einsatz, Abdeckung", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(12, 35)),
            # Elektrik audit: the new feed at `geraete_zuleitung`'s own
            # coefficients per lfm. One socket with 4 m is about 230 EUR net;
            # elektroklar.at (2026, gross): "Steckdose neu setzen inkl. neuer
            # Leitung (Unterputz) 140 bis 220" + Anfahrt 69 = 174-241 net. The
            # few kg of rubble are in the setup (economics.FOLD_DISPOSAL).
            Op("schlitz", "Schlitz fräsen", "lfm", (0.06, 0.11),
               qty_from="each:sd_laenge", optional=True),
            Op("verlegen", "Leitung verlegen", "lfm", (0.035, 0.065),
               qty_from="each:sd_laenge", optional=True),
            Op("verschliessen", "Schlitz verschließen", "lfm", (0.05, 0.09),
               material_per_unit=(1.20, 2.50), qty_from="each:sd_laenge", optional=True),
            Op("kabel", "Kabel NYM", "lfm", (0.0, 0.0), kind="material",
               material_per_unit=(1.80, 3.50), waste_factor=0.08,
               qty_from="each:sd_laenge", optional=True),
        ],
    ),
    JobType(
        key="elektrik.leitung_verlegen", trade="elektrik",
        label_de="Leitung verlegen (Unterputz)", unit="lfm",
        setup_hours=(0.8, 1.4), typical_size=(10, 60),
        # hausjournal.net (22.02.2022) UP 48.20 EUR/lfm incl. Anfahrt and Dose
        # over 3.5 m, AP 27.38 EUR/lfm over 4 m; no 2025/26 per-lfm source
        # (elek-08 review). Band unchanged.
        market_band_at=(15, 35), market_band_de=(16, 38),
        note_keys=["e_befund", "maler_putz_nicht_enthalten"],
        guided_form=[
            Q("laenge", "Leitungslänge", "number", unit="lfm", affects="qty",
              default=25),
            # elek-08: on the surface or in a cavity nobody cuts a chase, so
            # those answers drop the two chase positions (and their rubble)
            # and add the Kabelkanal or Leerrohr the run is laid in. They used
            # to cut 15-35 % off the hours and leave "Schlitz fräsen",
            # "Schlitz verschließen" and the Bauschutt line on the quote. The
            # dust note belongs to the chase, so it is printed with it.
            Q("verlegung", "Verlegung", "choice", affects="variant",
              options=[("unterputz", "Unterputz, Schlitz fräsen"),
                       ("hohlraum", "Im Hohlraum oder Kabelkanal"),
                       ("aufputz", "Aufputz")],
              default="unterputz", note_if={"unterputz": "staub"}),
            Q("untergrund", "Wandaufbau", "choice", affects="variant",
              options=[("gipskarton", "Gipskarton"), ("ziegel", "Ziegel"),
                       ("beton", "Beton")],
              # Elektrik audit: the wall slows the chase, not a cable on the
              # surface. The ranges are unchanged, scoped to the two chase
              # lines; the dust note comes with the chase (`verlegung`).
              default="ziegel",
              uplift={"gipskarton": (-0.25, -0.15), "beton": (0.35, 0.70)},
              uplift_ops={"gipskarton": ["schlitz", "verschliessen"],
                          "beton": ["schlitz", "verschliessen"]}),
            # Elektrik audit: holes are counted and priced, not 20-45 % of
            # the whole run.
            Q("lv_durchbrueche", "Wand- und Deckendurchführungen", "number", unit="Stk",
              affects="variant", default=0),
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
            # Only with Aufputz or Hohlraum (pricing.py). elek-08 review:
            # Kabelkanal or Rohr about 1.5-4 EUR/lfm.
            Op("kanal", "Kabelkanal bzw. Leerrohr", "lfm", (0.0, 0.0), kind="material",
               material_per_unit=(1.50, 4.00), optional=True),
            # As `aussensteckdose.durchfuehrung`.
            Op("durchfuehrung", "Wand- oder Deckendurchführung herstellen", "Stk", (0.5, 1.0),
               debris_kg_per_unit=(3, 10), qty_from="lv_durchbrueche"),
        ],
    ),
    JobType(
        key="elektrik.verteiler", trade="elektrik",
        label_de="Verteiler erneuern (Wohnung)", unit="Stk",
        setup_hours=(1.0, 1.8), typical_size=(1, 1),
        # elek-07 / int-11. AT: elektroklar.at 2026 Sicherungskasten Wohnung
        # komplett 1,290-2,490 gross = 1,075-2,075 net, inside the band kept
        # here. DE: the review's 750-1,900 net (auftragsglueck.de 800-2,000
        # gross, 2,500 with FI/ÜSS; clean-invoice 24 TE 1,000-1,800).
        market_band_at=(900, 2200), market_band_de=(750, 1900),
        band_basis="total", note_keys=["e_befund", "abschaltung"],
        guided_form=[
            # The circuits were a note and moved nothing: 6 and 36 circuits
            # both cost 1,732 EUR (elek-07). Now they are the quantity of the
            # per-circuit position. A new board always gets its FI, so the
            # "FI vorhanden" question and its "wird gesondert angeboten" note
            # are gone (they contradicted the FI in the material line), and so
            # are the room-in-the-board question (it is a new board) and the
            # build year (it attached nothing to this job).
            Q("stromkreise", "Anzahl Stromkreise", "number", unit="Stk",
              affects="variant", default=12,
              help_de="Je Stromkreis ein Leitungsschutzschalter, verdrahtet und beschriftet."),
            # Optional ÜSS (elek-07 review: 0.5 h, 120-250 EUR).
            # Elektrik audit: without it the German quote says what the rule is.
            Q("uess", "Überspannungsschutz einbauen?", "bool", affects="variant",
              default=False, note_if={False: "uess_de"}),
            Q_ALTANLAGE],
        operations=[
            Op("demontage", "Altverteiler demontieren", "Stk", (1.0, 1.8),
               debris_kg_per_unit=(8, 18)),
            # elek-07 review: base 2.5-4 h + 150-300 EUR (housing, FI, rails,
            # terminals), plus 0.3-0.5 h and 15-30 EUR per circuit. Replaces
            # one 5-9 h, 320-780 EUR position that ignored the circuit count.
            Op("montage", "Verteiler setzen, FI-Schutzschalter und Klemmen", "Stk", (2.5, 4.0),
               material_per_unit=(150, 300)),
            Op("stromkreis", "Leitungsschutzschalter je Stromkreis, verdrahten", "Stk",
               (0.3, 0.5), material_per_unit=(15, 30), qty_from="each:stromkreise"),
            Op("uess", "Überspannungsschutz Typ 1+2", "Stk", (0.5, 0.5),
               material_per_unit=(120, 250), optional=True),
            Op("pruefung", "Prüfung und Protokoll", "Stk", (1.0, 2.0)),
        ],
    ),
]

# ── Trockenbau & Abriss ───────────────────────────────────────────────
# Wave C (inn-09..13, inn-18). These trades are not offered in the app yet
# (estimator.OFFERED_TRADES); the forms are here so that they are not empty
# when they are. Sources as the review opened them (catalogue/innenausbau).
TROCKENBAU = [
    JobType(
        key="trockenbau.staenderwand", trade="trockenbau",
        label_de="Ständerwand (Gipskarton)", unit="m2",
        setup_hours=(1.0, 1.8), typical_size=(8, 30),
        market_band_at=(45, 85), market_band_de=(45, 90),
        confidence="low",
        note_keys=["statik_nicht_tragend"],
        guided_form=[
            # inn-13: single boarding is the cheaper wall; the default stays
            # double (clean-invoice: doppelt +20-30 %).
            Q("beplankung", "Beplankung", "choice", affects="variant",
              options=[("doppelt", "Doppelt beplankt"), ("einfach", "Einfach beplankt")],
              default="doppelt", op_labels={"einfach": {"beplankung": "Einfach beplanken"}}),
            # Q3 +8-12, Q4 +15-25 EUR/m² brutto (clean-invoice) as extra
            # Spachtel hours at the Trockenbau rate.
            Q("qstufe", "Oberflächengüte", "choice", affects="variant",
              options=[("q2", "Q2, für Fliesen oder Raufaser"),
                       ("q3", "Q3, für glatte Anstriche"),
                       ("q4", "Q4, für Streiflicht und Glanz")],
              default="q2"),
            Q("tueroeffnungen", "Türöffnungen", "number", unit="Stk",
              affects="variant", default=0),
        ],
        operations=[
            Op("staender", "Ständerwerk stellen", "m2", (0.20, 0.35),
               material_per_unit=(6.00, 10.00)),
            Op("daemmung", "Dämmung einlegen", "m2", (0.06, 0.12),
               material_per_unit=(3.50, 6.50)),
            Op("beplankung", "Doppelt beplanken", "m2", (0.24, 0.38),
               material_per_unit=(8.00, 13.00), waste_factor=0.08),
            Op("spachteln", "Spachteln Q2", "m2", (0.10, 0.17),
               material_per_unit=(1.20, 2.20)),
            Op("q3", "Zusatzspachtelung Q3", "m2", (0.12, 0.18), optional=True),
            Op("q4", "Vollflächig spachteln Q4", "m2", (0.12, 0.25),
               material_per_unit=(1.00, 2.00), optional=True),
            # +80-150 EUR brutto (clean-invoice) = 67-126 net, as hours.
            Op("tueroeffnung", "Türöffnung mit UA-Profil", "Stk", (1.4, 2.4),
               qty_from="tueroeffnungen"),
        ],
    ),
]
ABRISS = [
    JobType(
        key="abriss.estrich", trade="abriss",
        label_de="Estrich entfernen", unit="m2",
        setup_hours=(1.5, 2.5), typical_size=(15, 60),
        market_band_at=(20, 45), market_band_de=(20, 48),
        confidence="low",
        note_keys=["asbest_altbau", "staub", "abtransport"],
        guided_form=[
            # inn-11: a bonded screed has to be chiselled off the slab, a
            # floating one lifts off its insulation (review: +50-100 %).
            Q("estrichart", "Estrich", "choice", affects="variant",
              options=[("schwimmend", "Schwimmend, auf Dämmung"),
                       ("verbund", "Verbundestrich, auf Beton")],
              default="schwimmend"),
            # Bau audit: Austria keeps this screed apart (Recyclinggips-VO).
            Q("ae_material", "Estrichmaterial", "choice", affects="note",
              options=[("zement", "Zementestrich"),
                       ("calciumsulfat", "Calciumsulfatestrich (Anhydrit)")],
              default="zement", note_if={"calciumsulfat": "recyclinggips"}),
            Q("ae_daemmung", "Alte Dämmung darunter entfernen", "bool", affects="variant",
              default=False, adds={True: ["daemmung_alt"]}),
        ],
        operations=[
            # 5-7 cm cement screed at ~2,000 kg/m3 = 100-140 kg/m2.
            # inn-18: the zero `entsorgung` operation produced no line; the
            # disposal is the debris above.
            Op("abbruch", "Estrich abbrechen", "m2", (0.28, 0.50),
               debris_kg_per_unit=(100, 145)),
            # Bau audit: estimate.
            Op("daemmung_alt", "Alte Dämmung aufnehmen und entsorgen", "m2", (0.04, 0.08),
               debris_kg_per_unit=(1, 3), debris_type="baumischabfall", optional=True),
        ],
    ),
    JobType(
        key="abriss.nichttragende_wand", trade="abriss",
        label_de="Nichttragende Wand abbrechen", unit="m2",
        setup_hours=(1.2, 2.2), typical_size=(6, 25),
        market_band_at=(30, 70), market_band_de=(30, 75),
        confidence="low",
        note_keys=["statik_nicht_tragend", "asbest_altbau", "staub"],
        guided_form=[
            # inn-10: a plasterboard wall weighs 25-35 kg/m², not 140-175, and
            # comes down in a fraction of the time (BKI 40 vs 58 EUR/m²).
            Q("wandart", "Wandart", "choice", affects="variant",
              options=[("mauerwerk", "Mauerwerk, Ziegel oder Porenbeton"),
                       ("staenderwand", "Gipskarton-Ständerwand")],
              default="mauerwerk", note_if={"staenderwand": "recyclinggips"}),
        ],
        operations=[
            # 10-12 cm brick/block at ~1,400 kg/m3 = 140-170 kg/m2.
            Op("abbruch", "Wand abbrechen", "m2", (0.35, 0.65),
               debris_kg_per_unit=(140, 175)),
            Op("rueckbau_gk", "Ständerwand rückbauen", "m2", (0.15, 0.25),
               debris_kg_per_unit=(25, 35), debris_type="baumischabfall",
               optional=True),
            # Bau audit: the strip the wall leaves on floor, walls and ceiling
            # (estimate).
            Op("streifen", "Streifen an Wand, Boden und Decke schließen", "lfm",
               (0.25, 0.45), material_per_unit=(3, 7), qty_from="an_streifen"),
        ],
    ),
]

ALL = SANITAER + ELEKTRIK + TROCKENBAU + ABRISS
