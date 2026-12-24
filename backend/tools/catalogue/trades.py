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
SANITAER = [
    JobType(
        key="sanitaer.wc_tauschen", messy=False, trade="sanitaer",
        label_de="WC tauschen (wandhängend)", unit="Stk",
        setup_hours=(0.6, 1.0), typical_size=(1, 1),
        market_band_at=(280, 650), market_band_de=(300, 700),
        band_basis="total", note_keys=["absperrventil", "altgeraet_entsorgung"],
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
            Q_ABSPERR, Q_BAUJAHR],
        operations=[
            Op("demontage", "Altgerät demontieren", "Stk", (0.5, 0.9),
               debris_kg_per_unit=(20, 35)),
            Op("montage", "WC montieren und anschließen", "Stk", (1.3, 2.2)),
            Op("dichtheit", "Dichtheitsprüfung", "Stk", (0.2, 0.4)),
            Op("material", "Kleinmaterial, Dichtungen, Silikon", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(35, 80)),
        ],
    ),
    JobType(
        key="sanitaer.waschtisch", messy=False, trade="sanitaer",
        label_de="Waschtisch mit Armatur tauschen", unit="Stk",
        setup_hours=(0.5, 0.9), typical_size=(1, 1),
        market_band_at=(220, 520), market_band_de=(240, 560),
        band_basis="total", note_keys=["altgeraet_entsorgung"],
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
            Q_ABSPERR, Q_BAUJAHR],
        operations=[
            Op("demontage", "Altgerät demontieren", "Stk", (0.4, 0.7),
               debris_kg_per_unit=(15, 30)),
            Op("montage", "Waschtisch und Armatur montieren", "Stk", (1.0, 1.8)),
            Op("material", "Eckventile, Siphon, Kleinmaterial", "Stk", (0.0, 0.0),
               kind="material", material_per_unit=(45, 95)),
        ],
    ),
    JobType(
        key="sanitaer.therme_tausch", trade="sanitaer",
        label_de="Gastherme tauschen", unit="Stk",
        setup_hours=(1.0, 1.8), typical_size=(1, 1),
        market_band_at=(2600, 4800), market_band_de=(2800, 5200),
        band_basis="total",
        note_keys=["rauchfangkehrer", "gasleitung_normgerecht", "foerderung"],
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
            Op("inbetriebnahme", "Inbetriebnahme und Einregulierung", "Stk", (1.2, 2.0)),
        ],
    ),
    JobType(
        key="sanitaer.rohrbruch", trade="sanitaer",
        label_de="Rohrbruch orten und reparieren", unit="psch",
        setup_hours=(0.8, 1.5), typical_size=(1, 1),
        market_band_at=(350, 1200), market_band_de=(380, 1300),
        band_basis="total", note_keys=["folgeschaeden", "oeffnung_wand"],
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
            Q("wasser_ab", "Wasser ist abgestellt", "bool", affects="note",
              default=False, note_if={"False": "kein_absperrventil"}),
            Q("zeit", "Einsatzzeit", "choice", affects="variant",
              options=[("regulaer", "Werktag 7-17 Uhr"),
                       ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
              default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"}),
            Q("folgeschaden", "Bereits Wasserschaden sichtbar", "bool",
              affects="note", default=True, note_if={"True": "folgeschaeden"}),
            Q_BAUJAHR],
        operations=[
            Op("ortung", "Leckortung", "psch", (1.0, 2.5)),
            Op("oeffnen", "Wand/Boden öffnen", "psch", (1.0, 2.5),
               debris_kg_per_unit=(30, 90)),
            Op("reparatur", "Rohr reparieren, Dichtheitsprüfung", "psch", (1.5, 3.5)),
            Op("material", "Rohrmaterial, Fittings", "psch", (0.0, 0.0),
               kind="material", material_per_unit=(60, 220)),
        ],
    ),
]

# ── Elektrik ──────────────────────────────────────────────────────────
# Sources and the Wave C values: see `elektrik_deep.py` (SOURCES) and the
# comment above each job.
from elektrik_deep import SOURCES as _SRC  # noqa: E402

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
        sources=[_SRC["EK"], _SRC["AG"], _SRC["CI"]],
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
        note_keys=["e_befund"], sources=[_SRC["HJS"], _SRC["EK"]],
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
            # Only with Aufputz or Hohlraum (pricing.py). elek-08 review:
            # Kabelkanal or Rohr about 1.5-4 EUR/lfm.
            Op("kanal", "Kabelkanal bzw. Leerrohr", "lfm", (0.0, 0.0), kind="material",
               material_per_unit=(1.50, 4.00), optional=True),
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
        sources=[_SRC["EK"], _SRC["AG"], _SRC["CI"], _SRC["WF"]],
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
            Q("uess", "Überspannungsschutz einbauen?", "bool", affects="variant",
              default=False),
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
SRC_TB = ["daibau.at/baukostenrechner/trockenbau (18.06.2026, AT, USt nicht angegeben): "
          "Ständerwand 12,5 cm gedämmt 49-75, Doppelständer 63-104 EUR/m2, Abbruch "
          "Trennwand 10-20 EUR/m2",
          "clean-invoice.com/wissen/allgemein/trockenbau-kosten-pro-qm (22.03.2026, DE, "
          "brutto): Wand mit Dämmung 65-95, doppelt +20-30 %, Q3 +8-12, Q4 +15-25 EUR/m2, "
          "Türausschnitt +80-150 EUR"]
SRC_ABBRUCH_WAND = ["schwaebisch-hall.de, BKI-Tabelle (02/2026, DE, USt nicht angegeben): "
                    "nichttragende Innenwand Mauerwerk abbrechen und entsorgen 58, "
                    "Metallständerwand 40 EUR/m2", SRC_TB[0]]
SRC_ESTRICH = ["sanier.de/bodenbelag/estrich/estrich-entfernen-und-entsorgen (21.07.2025, DE): "
               "40 bis 80 EUR/m2 inkl. Entsorgung",
               "clean-invoice.com/gewerke/estrichleger (2025, DE): Estrichdemontage 15-30 EUR/m2"]
TROCKENBAU = [
    JobType(
        key="trockenbau.staenderwand", trade="trockenbau",
        label_de="Ständerwand (doppelt beplankt)", unit="m2",
        setup_hours=(1.0, 1.8), typical_size=(8, 30),
        market_band_at=(45, 85), market_band_de=(45, 90),
        confidence="low", sources=SRC_TB,
        note_keys=["statik_nicht_tragend"],
        guided_form=[
            # inn-13: single boarding is the cheaper wall; the default stays
            # double (clean-invoice: doppelt +20-30 %).
            Q("beplankung", "Beplankung", "choice", affects="variant",
              options=[("doppelt", "Doppelt beplankt"), ("einfach", "Einfach beplankt")],
              default="doppelt"),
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
        confidence="low", sources=SRC_ESTRICH,
        note_keys=["asbest_vor_1990", "staub", "abtransport"],
        guided_form=[
            # inn-11: a bonded screed has to be chiselled off the slab, a
            # floating one lifts off its insulation (review: +50-100 %).
            Q("estrichart", "Estrich", "choice", affects="variant",
              options=[("schwimmend", "Schwimmend, auf Dämmung"),
                       ("verbund", "Verbundestrich, auf Beton")],
              default="schwimmend"),
        ],
        operations=[
            # 5-7 cm cement screed at ~2,000 kg/m3 = 100-140 kg/m2.
            # inn-18: the zero `entsorgung` operation produced no line; the
            # disposal is the debris above.
            Op("abbruch", "Estrich abbrechen", "m2", (0.28, 0.50),
               debris_kg_per_unit=(100, 145)),
        ],
    ),
    JobType(
        key="abriss.nichttragende_wand", trade="abriss",
        label_de="Nichttragende Wand abbrechen", unit="m2",
        setup_hours=(1.2, 2.2), typical_size=(6, 25),
        market_band_at=(30, 70), market_band_de=(30, 75),
        confidence="low", sources=SRC_ABBRUCH_WAND,
        note_keys=["statik_nicht_tragend", "asbest_vor_1990", "staub"],
        guided_form=[
            # inn-10: a plasterboard wall weighs 25-35 kg/m², not 140-175, and
            # comes down in a fraction of the time (BKI 40 vs 58 EUR/m²).
            Q("wandart", "Wandart", "choice", affects="variant",
              options=[("mauerwerk", "Mauerwerk, Ziegel oder Porenbeton"),
                       ("staenderwand", "Gipskarton-Ständerwand")],
              default="mauerwerk"),
        ],
        operations=[
            # 10-12 cm brick/block at ~1,400 kg/m3 = 140-170 kg/m2.
            Op("abbruch", "Wand abbrechen", "m2", (0.35, 0.65),
               debris_kg_per_unit=(140, 175)),
            Op("rueckbau_gk", "Ständerwand rückbauen", "m2", (0.15, 0.25),
               debris_kg_per_unit=(25, 35), debris_type="baumischabfall",
               optional=True),
        ],
    ),
]

ALL = SANITAER + ELEKTRIK + TROCKENBAU + ABRISS
