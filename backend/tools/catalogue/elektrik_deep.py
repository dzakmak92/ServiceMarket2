"""Elektrik in depth — job types with guided forms.

Every job carries a note about the E-Befund. Electrical work in existing
fabric touches a legally significant document, and a quote that is silent
about it leaves the pro carrying a risk they did not price.

Catalogue Wave C (elektrik). Coefficients re-set from the catalogue review
(catalogue/elektrik/jobs.md, REPORT 4.2) at the Wave B rates, AT 68-115 and
DE 62-112 EUR/h net. Gross sources are converted at 20 % (AT) and 19 % (DE).
The sources below were opened by the review (dates as read); the figure each
job is calibrated on is in the comment above it. fixbuddy.at/was-kostet-
elektriker (404 in Dec 2026) and daibau.at (404) are no longer cited
(elek-18).
"""
from schema import JobType as J, Operation as Op, Question as Q

G, S = "Elektrik", "Elektriker"

SOURCES = {
    # Wien, one firm's fixed-price list, incl. 20 % USt: Std 118, Anfahrt 69,
    # Steckdose 89 (weitere 59), Leuchte 69 (weitere 49), LED-Spot 39,
    # Dimmer/BWM 99, Herd 129, E-Befund 249/329/429 (EFH 590-890),
    # Sicherungsautomat 79, FI nachrüsten 189, Verteiler teilweise 490-890,
    # Sicherungskasten Wohnung 1,290-2,490, Wallbox 990-1,490, UP-Neuinstallation
    # 120-180 EUR/m².
    "EK": "elektroklar.at/kosten (Preise 2026, inkl. 20 % USt, Wien)",
    # Elektriker Facharbeiter 92.78-158.00 gross, Ø 121.76 (101.47 net);
    # Anfahrt eigener Bezirk Ø 78.37 gross (65.31 net).
    "AKW": "wien.arbeiterkammer.at Handwerkerkosten 2026 (Erhebung 10/2026, inkl. MwSt)",
    # E-Befund 269 gross for up to 4 Endstromkreise, +19.90 per further one.
    "EZ": "elektro-zentrum.at/e-befunde (2026, inkl. 20 % USt)",
    # E-Check / Überprüfung 150-300 EUR pauschal netto; Elektriker 68-115 net.
    "WF": "werkflow.at/elektriker-kosten (2026, netto)",
    # Installation EFH 500-3,000; <5 m 500-800; 10-20 m 800-1,500; old board
    # or >30 m 1,500-3,000+; device 300-2,000 (VAT not stated).
    "ADAC": "adac.de wallbox-kosten (18.11.2026)",
    # NYM-J 5x6 mm² 6.99 EUR/m incl. 19 % = 5.87 net.
    "ES": "elektrikshop.de/nym-j-5x6.html (2026, inkl. 19 % MwSt)",
    # Altbau incl. Rückbau 60-150 EUR/m², Neubau 50-100 (VAT not stated).
    "ENBW": "enbw.com Ratgeber Elektrik im Haus erneuern (11.02.2026)",
    # UV 12 TE incl. Montage 500-900, 24 TE 1,000-1,800; Steckdose UP 80-150.
    "CI": "clean-invoice.com/wissen/allgemein/elektroinstallation-kosten (2026)",
    # Per device: 10 Geräte 6-8, 100 Geräte 3-5, 500+ 2-4 EUR.
    "CIP": "clean-invoice.com/elektropruefung/kosten-und-kalkulation-elektropruefung (11.02.2026)",
    # Incl. MwSt: Steckdose 50-80 (100-150 with Leitung), Schalter 40-70,
    # Deckenlampe 60-120, Einbauleuchte 100-200, Herd 80-150, FI 150-300,
    # Sicherungskasten 800-2,000, Wallbox 500-1,500, Smart Home 300-800.
    "AG": "auftragsglueck.de/ratgeber/elektriker-kosten (12/2026, inkl. MwSt)",
    # NRW vendor: Rauchmelder ab 209, LAN ab 119/Dose, Herd 169, Smart Home ab
    # 669, Gegensprechanlage ab 339/399 (VAT not stated).
    "AB": "alboush-elektro.de/preise (2026)",
    # Innung coupon, brutto: E-Check ≤3 Räume 80, ≤6 Räume/EFH 150; 20
    # ortsveränderliche Geräte 65; Montage Rauchmelder 65.
    "LPZ": "Leipziger Stadtwerke / Elektro-Innung Gutschein EV44 2026 (brutto)",
    # EFH 300-1,000; MFH 4 WE without camera from 500 (VAT not stated).
    "HJT": "hausjournal.net/tuersprechanlage-preise (09.11.2022)",
    # UP 48.20 EUR/lfm incl. Anfahrt and Dose; AP 27.38 EUR/lfm.
    "HJS": "hausjournal.net/steckdosen-verlegen-kosten (22.02.2022)",
}
_S = SOURCES

Q_BAUJAHR = Q("baujahr", "Baujahr", "number", unit="Jahr", affects="note",
              help_de="Vor 1965: oft ohne Schutzleiter. Vor 1990: kein FI.")
Q_ALTANLAGE = Q("altanlage", "Zustand der Bestandsanlage", "choice", affects="note",
                options=[("modern", "Modern, mit FI"),
                         ("mit_pe", "Älter, aber mit Schutzleiter"),
                         ("klassisch_null", "Klassische Nullung / kein PE"),
                         ("unbekannt", "Unbekannt")],
                default="unbekannt",
                note_if={"klassisch_null": "klassische_nullung",
                         "unbekannt": "altanlage_unbekannt"})
# Raumhöhe: a Hinweis, not a price. The note says the platform is not in the
# quote; how much slower the work is from one is not sourced.
# Its own key (was the shared `hoehe`), so its help line can say it is a
# Hinweis: the shared one reads "Eingerechnet" for the trades that price it.
Q_HOEHE = Q("deckenhoehe", "Raumhöhe über 3 m?", "bool", affects="note",
            default=False, note_if={True: "arbeitsbuehne"})

ELEKTRIK_DEEP = [
    # ── Störung und Notdienst ─────────────────────────────────────────
    J(key="elektrik.stoerungssuche", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Störungssuche und Behebung", unit="Stk",
      setup_hours=(0.5, 0.9), typical_size=(1, 1),
      market_band_at=(140, 380), market_band_de=(150, 400), band_basis="total",
      confidence="medium", emergency_capable=True,
      sources=[_S["AKW"], _S["EK"], _S["AB"]],
      note_keys=["e_befund", "folgearbeiten_nach_aufwand"],
      guided_form=[
          Q("symptom", "Symptom", "choice", affects="variant",
            options=[("fi_faellt", "FI fällt"), ("kein_strom", "Kein Strom in einem Raum"),
                     ("teilausfall", "Teilausfall"), ("flackern", "Flackern")],
            default="fi_faellt"),
          Q("zeit", "Einsatzzeit", "choice", affects="variant",
            options=[("regulaer", "Werktag"), ("nacht_sonntag", "Nacht/Sonntag")],
            default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"}),
          Q_ALTANLAGE],
      # No "Anfahrt" operation (elek-15): the setup line is the Anfahrt,
      # 0.5-0.9 h at the Elektrik rate ≈ 64 EUR AT, against AK Wien 2026
      # Elektriker Anfahrt eigener Bezirk Ø 78.37 gross = 65.31 net.
      operations=[Op("messung", "Messtechnische Eingrenzung", "Stk", (0.6, 1.2)),
                  Op("behebung", "Behebung im Rahmen der Erstmaßnahme", "Stk", (0.4, 0.85),
                     material_per_unit=(15, 60))]),

    # ── Prüfung — the recurring, legally mandated revenue ─────────────
    # Wohnung: elektroklar.at 249/329/429 gross by size (207/274/357 net);
    # elektro-zentrum.at 269 gross for ≤4 circuits + 19.90 per further one
    # (12 circuits 357 net). Confidence down from "high" (elek-18): the
    # sources are one Vienna firm each, and the DE figures (Leipzig Innung
    # 80-150 gross) are far below the AT ones.
    J(key="elektrik.e_befund", trade="elektrik", group=G, segment=S, messy=False,
      label_de="E-Befund / Anlagenüberprüfung", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      market_band_at=(150, 350), market_band_de=(160, 380), band_basis="total",
      confidence="medium", sources=[_S["EZ"], _S["EK"], _S["WF"], _S["LPZ"]],
      note_keys=["befund_maengel_extra", "befund_intervall"],
      guided_form=[
          Q("objekt", "Objekt", "choice", affects="variant",
            options=[("wohnung", "Wohnung"), ("haus", "Einfamilienhaus"),
                     ("gewerbe", "Gewerbeobjekt")], default="wohnung"),
          # One Befund covers one installation. The circuit count used to be the
          # job's quantity, so the opening state (12 circuits) priced twelve
          # complete inspections — Sichtprüfung and Protokoll included — at
          # 1,269-4,686 EUR against a 150-350 EUR band. The circuits make the
          # measuring take longer; they do not multiply the visit. So they are
          # a band of the installation's size and move the hours only.
          Q("stromkreise", "Anzahl Stromkreise", "choice", affects="variant",
            options=[("bis_12", "Bis 12"), ("13_24", "13 bis 24"),
                     ("ueber_24", "Mehr als 24")],
            default="bis_12"),
          Q("anlass", "Anlass", "choice", affects="note",
            options=[("verkauf", "Verkauf/Vermietung"), ("periodisch", "Periodisch"),
                     ("schaden", "Nach Schaden")],
            default="periodisch", note_if={"verkauf": "befund_uebergabe"})],
      operations=[Op("sichtpruefung", "Sichtprüfung", "Stk", (0.4, 0.8)),
                  Op("messung", "Messungen nach ÖVE/ÖNORM E 8001 bzw. DIN VDE 0100-600",
                     "Stk", (0.8, 1.4)),
                  Op("protokoll", "Befund und Protokoll", "Stk", (0.3, 0.6))]),

    # elek-09: 13-17 EUR per device against clean-invoice.com (11.02.2026)
    # 6-8 EUR at 10 devices, 3-5 at 100; Leipzig Innung 2026 20 devices 65
    # gross. Hours as the review proposed: 2-4 min per office device with a
    # PC-supported tester, setup 0.4-0.7 h incl. Anfahrt. Band per device 4-12
    # (REPORT 4.2). No AT source; DE figures used for both.
    J(key="elektrik.geraetepruefung", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Prüfung ortsveränderlicher Geräte", unit="Stk",
      setup_hours=(0.4, 0.7), typical_size=(10, 60),
      market_band_at=(4, 12), market_band_de=(4, 12), confidence="medium",
      sources=[_S["CIP"], _S["LPZ"]], note_keys=["befund_intervall", "pruefplakette"],
      guided_form=[Q("anzahl", "Anzahl Geräte", "number", unit="Stk", default=25,
                     affects="qty")],
      operations=[Op("pruefung", "Prüfung und Kennzeichnung", "Stk", (0.03, 0.06)),
                  Op("protokoll", "Prüfprotokoll", "Stk", (0.005, 0.01))]),

    # ── Kleininstallation ─────────────────────────────────────────────
    # Per piece (E5): band AT 45-120, DE 40-110 (review), elektroklar.at
    # Steckdose/Schalter tauschen 69 gross + Anfahrt 69; auftragsglueck.de
    # Schalter 40-70 gross + Anfahrt 20-50.
    J(key="elektrik.schalter_tauschen", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Schalter oder Steckdose tauschen", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 8),
      market_band_at=(45, 120), market_band_de=(40, 110), band_basis="per_unit",
      confidence="medium", sources=[_S["EK"], _S["AG"]], note_keys=["e_befund"],
      guided_form=[Q("anzahl", "Anzahl", "number", unit="Stk", default=1, affects="qty"),
                   Q_ALTANLAGE],
      operations=[Op("tausch", "Einsatz tauschen und prüfen", "Stk", (0.25, 0.45)),
                  Op("material", "Einsatz und Abdeckung", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(9, 28))]),

    # elek-13 review: 0.4-0.9 h is right for the first fitting, a further one
    # in the same visit takes 0.3-0.5 h. So 0.3-0.5 h per Leuchte and the
    # first one's extra 0.1-0.4 h in the setup. elektroklar.at: Leuchte 69,
    # weitere 49, Anfahrt 69 gross → 1 = 115 net, 6 = 319 net. Einbauspots
    # are their own job now (`elektrik.einbauspots`); "+35-70 % on all hours"
    # made six spots 681 EUR against 252 at elektroklar.
    J(key="elektrik.leuchte_montieren", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Leuchte montieren", unit="Stk",
      setup_hours=(0.4, 1.0), typical_size=(1, 6),
      market_band_at=(55, 160), market_band_de=(58, 170), band_basis="per_unit",
      confidence="medium", sources=[_S["EK"], _S["AG"]],
      note_keys=["untergrund_tragfaehig", "leuchte_bauseits"],
      guided_form=[Q("art", "Art", "choice", affects="variant",
                     options=[("deckenleuchte", "Deckenleuchte"),
                              ("haengeleuchte", "Hängeleuchte")], default="deckenleuchte"),
                   Q("anzahl", "Anzahl", "number", unit="Stk", default=1, affects="qty"),
                   Q_HOEHE],
      operations=[Op("montage", "Montieren und anschließen", "Stk", (0.3, 0.5)),
                  Op("material", "Kleinmaterial", "Stk", (0.0, 0.0), kind="material",
                     material_per_unit=(5, 18))]),

    # New in Wave C (elek-13, REPORT 4.2 "new job einbauspots"). Review: per
    # spot 0.2-0.35 h and 3-8 EUR Kleinmaterial, incl. the Bohrung — split
    # here so an existing cut-out can drop it. elektroklar.at: LED-Spot 39
    # gross = 32.50 net each, Anfahrt 69 gross = 57.50 net once: six spots
    # 252.50 net. Band per spot 32-90 net: 32.50 for a further spot, 90 for one
    # spot with the Anfahrt. auftragsglueck.de's 100-200 gross per
    # Einbauleuchte includes the fitting, so there is no DE labour-only figure
    # and DE takes the AT band (stated, not sourced).
    J(key="elektrik.einbauspots", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Einbauspots setzen (Decke)", unit="Stk",
      setup_hours=(0.4, 0.7), typical_size=(2, 12),
      market_band_at=(32, 90), market_band_de=(32, 90), band_basis="per_unit",
      confidence="low", sources=[_S["EK"], _S["AG"]],
      note_keys=["e_befund", "leuchte_bauseits"],
      guided_form=[
          Q("anzahl", "Anzahl Spots", "number", unit="Stk", default=6, affects="qty"),
          Q("ausschnitt", "Deckenausschnitte", "choice", affects="variant",
            options=[("neu", "Neu bohren (Gipskarton oder Holz)"),
                     ("vorhanden", "Vorhanden, Spots werden getauscht")],
            default="neu"),
          Q("dimmer", "Dimmer setzen?", "bool", affects="variant", default=False),
          Q_HOEHE],
      operations=[Op("bohrung", "Deckenausschnitt bohren (Dosensäge)", "Stk", (0.05, 0.10)),
                  Op("montage", "Spot einsetzen, verdrahten und anschließen", "Stk",
                     (0.15, 0.25), material_per_unit=(3, 8)),
                  # Priced from this catalogue's own switch swap: the
                  # `schalter_tauschen` hours (0.25-0.45 h) and its material
                  # 9-28 EUR times the Dimmer surcharge (+40-90 %). elektroklar
                  # prices a Dimmer 30 EUR gross above a switch.
                  Op("dimmer", "Dimmer setzen", "Stk", (0.25, 0.45),
                     material_per_unit=(12.6, 53.2), qty_from="once", optional=True)]),

    # Per piece (E5). The AT legal note is in export.py (elek-12).
    J(key="elektrik.rauchmelder", trade="elektrik", group=G, segment=S, messy=False,
      label_de="Rauchwarnmelder montieren", unit="Stk",
      setup_hours=(0.18, 0.32), typical_size=(2, 8),
      market_band_at=(35, 95), market_band_de=(38, 100), band_basis="per_unit",
      confidence="medium", sources=[_S["LPZ"], _S["AB"]], note_keys=["rauchmelder_pflicht"],
      guided_form=[Q("anzahl", "Anzahl Räume", "number", unit="Stk", default=3,
                     affects="qty"),
                   Q("vernetzt", "Funkvernetzt?", "bool", affects="variant",
                     default=False)],
      operations=[Op("montage", "Montage und Funktionstest", "Stk", (0.14, 0.26)),
                  Op("melder", "Rauchwarnmelder", "Stk", (0.0, 0.0), kind="material",
                     material_per_unit=(18, 55))]),

    # elek-03 / calc-10. The distance to the board was recorded and priced
    # nothing; it is now the metres of the Zuleitung, 0.08-0.15 h and 2-4 EUR
    # per lfm (review), which at the default 6 m is the old flat 0.55-1.0 h
    # and 15-40 EUR. A missing 30 mA FI is the review's +0.5 h and 40-60 EUR,
    # once per job. No 2025/26 source for an outdoor socket; elektroklar.at
    # Steckdose with new UP-Leitung 117-183 net + Anfahrt + Durchbruch gives
    # about 225-340 net, and the default lands above that (stated).
    J(key="elektrik.aussensteckdose", trade="elektrik", group=G, segment=S,
      label_de="Außensteckdose setzen (IP44)", unit="Stk",
      setup_hours=(0.4, 0.8), typical_size=(1, 3),
      market_band_at=(180, 450), market_band_de=(190, 480), band_basis="total",
      confidence="low", sources=[_S["EK"], _S["HJS"]], note_keys=["e_befund"],
      # The penetration is its own operation (`durchfuehrung`), so answering
      # "no" removes that operation; it used to carry a 20-45 % uplift on the
      # default answer instead, which priced the hole twice and left it in
      # the quote when there was none to make.
      guided_form=[Q("durchbruch", "Wanddurchführung nötig?", "bool",
                     affects="variant", default=True,
                     note_if={True: "mauerdurchbruch"}),
                   Q("entfernung", "Leitungslänge je Steckdose", "number", unit="lfm",
                     default=6, affects="variant",
                     help_de="Vom Verteiler oder der nächsten abzweigbaren Dose."),
                   Q("fi_vorhanden", "FI-Schutzschalter 30 mA vorhanden?", "bool",
                     affects="variant", default=True)],
      operations=[Op("durchfuehrung", "Wanddurchführung herstellen", "Stk", (0.5, 1.0),
                     debris_kg_per_unit=(3, 10)),
                  Op("leitung", "Zuleitung verlegen", "lfm", (0.08, 0.15),
                     material_per_unit=(2, 4), qty_from="each:entfernung"),
                  Op("dose", "Dose setzen und anschließen", "Stk", (0.4, 0.8),
                     material_per_unit=(22, 55)),
                  Op("fi", "FI-Schutzschalter 30 mA ergänzen", "Stk", (0.5, 0.5),
                     material_per_unit=(40, 60), qty_from="once", optional=True)]),

    # elek-16: "keine Dose vorhanden" printed "nicht im Angebot enthalten" and
    # priced the same 154 EUR. It now adds the review's Zuleitung position
    # (1.5-3 h, 60-150 EUR incl. LS 3-polig). Default 165 net at elektroklar
    # (Herd 129 + Anfahrt 69 gross); auftragsglueck 80-150 gross; alboush 169.
    J(key="elektrik.herdanschluss", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Herd- oder Kochfeldanschluss", unit="Stk",
      setup_hours=(0.3, 0.6), typical_size=(1, 1),
      market_band_at=(90, 260), market_band_de=(95, 280), band_basis="total",
      confidence="medium", sources=[_S["EK"], _S["AG"], _S["AB"]],
      note_keys=["e_befund", "anschluss_konzessioniert"],
      guided_form=[Q("vorhanden", "Herdanschlussdose vorhanden?", "bool",
                     affects="variant", default=True,
                     note_if={False: "neue_zuleitung_enthalten"})],
      operations=[Op("anschluss", "Anschließen und prüfen", "Stk", (0.6, 1.2),
                     material_per_unit=(12, 35)),
                  Op("zuleitung", "Zuleitung 5×2,5 mm² mit LS 3-polig vom Verteiler", "Stk",
                     (1.5, 3.0), material_per_unit=(60, 150), optional=True)]),

    # calc-10 / elek-08. The cable length per socket priced nothing and the
    # Kanal answers kept the chase. Review: Leitung 0.04-0.08 h/lfm
    # Unterputz, 0.02-0.04 in a Kanal, 1.2-2.5 EUR/lfm; Dose 0.3-0.45 h and
    # 15-35 EUR; Messung 0.1-0.2 h. Split into laying (0.02-0.04) and the
    # chase (0.02-0.04), which Kanal and Aufputz drop and replace with the
    # Kabelkanal (1.5-4 EUR/lfm, as on `leitung_verlegen`). Per Dose (E5).
    # alboush ab 119 per Dose; clean-invoice 4 × CAT7 = 450 (VAT not stated).
    J(key="elektrik.datendose", trade="elektrik", group=G, segment=S,
      label_de="Netzwerkdose setzen (Cat 6a)", unit="Stk",
      setup_hours=(0.3, 0.55), typical_size=(1, 8),
      market_band_at=(120, 320), market_band_de=(130, 340), band_basis="per_unit",
      confidence="low", sources=[_S["AB"], _S["CI"]], note_keys=["messprotokoll_netzwerk"],
      guided_form=[Q("anzahl", "Anzahl Dosen", "number", unit="Stk", default=2,
                     affects="qty"),
                   Q("laenge", "Durchschnittliche Leitungslänge", "number", unit="lfm",
                     default=12, affects="variant",
                     help_de="Je Dose, vom Verteiler oder Patchfeld bis zur Dose.")],
      operations=[Op("schlitz", "Schlitz fräsen und schließen", "lfm", (0.02, 0.04),
                     qty_from="each:laenge"),
                  Op("leitung", "Datenleitung verlegen", "lfm", (0.02, 0.04),
                     material_per_unit=(1.2, 2.5), qty_from="each:laenge"),
                  Op("kanal", "Kabelkanal bzw. Leerrohr", "lfm", (0.0, 0.0), kind="material",
                     material_per_unit=(1.50, 4.00), qty_from="each:laenge", optional=True),
                  Op("dose", "Dose setzen und auflegen", "Stk", (0.30, 0.45),
                     material_per_unit=(15, 35)),
                  Op("messung", "Messung und Protokoll", "Stk", (0.1, 0.2))]),

    # ── Wallbox und E-Mobilität — the growth segment ──────────────────
    # elek-02. Length, FI and board space were dead. Review: base 1.5-2.5 h
    # plus Zuleitung per lfm (Aufputz 0.12-0.2 h/lfm, 7-9 EUR/lfm net incl.
    # Befestigung; NYM-J 5x6 is 5.87 EUR/m net at elektrikshop.de 2026). No
    # room in the board adds 1.5-3 h and 150-400 EUR. The device is supplied
    # or priced (450-900 EUR net, review; ADAC device 300-2,000). Calibrated
    # on ADAC (18.11.2026): <5 m 500-800, 10-20 m 800-1,500, >30 m 1,500-3,000+;
    # elektroklar 11 kW ohne Gerät 990-1,490 gross = 825-1,242 net.
    # Confidence "medium", not "high" (int-07, elek-18).
    J(key="elektrik.wallbox", trade="elektrik", group=G, segment=S,
      label_de="Wallbox installieren (11 kW)", unit="Stk",
      setup_hours=(0.6, 1.2), typical_size=(1, 1),
      market_band_at=(500, 1500), market_band_de=(550, 1600), band_basis="total",
      confidence="medium", sources=[_S["ADAC"], _S["EK"], _S["ES"]],
      note_keys=["netzbetreiber_meldung", "foerderung", "lastmanagement"],
      guided_form=[
          Q("entfernung", "Entfernung Verteiler zur Wallbox", "number", unit="lfm",
            default=10, affects="variant",
            help_de="Der größte Kostentreiber. Über 20 m wird die Zuleitung teuer."),
          Q("verlegung", "Verlegeart", "choice", affects="variant",
            options=[("aufputz", "Aufputz / Kabelkanal"), ("unterputz", "Unterputz"),
                     ("erdverlegt", "Erdverlegt (Garage separat)")],
            default="aufputz", note_if={"erdverlegt": "erdarbeiten_extra"}),
          Q("verteiler_platz", "Platz im Verteiler frei?", "bool", affects="variant",
            default=True),
          # The FI is its own position now and an existing one removes it
          # (elek-02): the total used to carry 120-280 EUR of FI material
          # whatever the answer, under a note saying it was billed separately.
          Q("fi_vorhanden", "FI Typ A/B vorhanden?", "bool", affects="variant",
            default=False, note_if={False: "fi_typ_b"}),
          Q("liefern", "Wallbox mitliefern?", "bool", affects="variant",
            default=False, note_if={False: "wallbox_bauseits"})],
      operations=[Op("zuleitung", "Zuleitung 5×6 mm² verlegen", "lfm", (0.12, 0.20),
                     material_per_unit=(7, 9), qty_from="each:entfernung"),
                  # Split from one "Absicherung und FI" line with 0.8-1.6 h and
                  # 120-280 EUR, unchanged in sum when the FI is needed.
                  Op("absicherung", "Absicherung (LS) im Verteiler", "Stk", (0.5, 1.0),
                     material_per_unit=(30, 80)),
                  Op("fi", "FI-Schutzschalter Typ A EV bzw. Typ B", "Stk", (0.3, 0.6),
                     material_per_unit=(90, 200)),
                  Op("verteiler_erweitern", "Verteiler erweitern (Unterverteiler)", "Stk",
                     (1.5, 3.0), material_per_unit=(150, 400), optional=True),
                  Op("montage", "Wallbox montieren und anschließen", "Stk", (1.5, 2.5)),
                  Op("geraet", "Wallbox (Gerät) 11 kW liefern", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(450, 900), optional=True),
                  Op("inbetriebnahme", "Inbetriebnahme, Messung, Anmeldung", "Stk",
                     (0.8, 1.5))]),

    # ── Verteiler und Sanierung ──────────────────────────────────────
    # elek-06. Every new circuit carried FI-level time and material (0.8-1.6
    # h, 45-130 EUR), and the FI answer was a percentage of the whole job, so
    # four circuits with an FI retrofit came to 1,770 EUR. Review: base
    # 0.5-1.0 h (setup), Prüfung per job 0.4-0.7 h, FI per job 1.0-1.5 h and
    # 45-110 EUR (dropped when one is there), 0.3-0.5 h and 8-25 EUR per
    # circuit. elektroklar.at 2026 (gross): Sicherungsautomat 79, FI
    # nachrüsten 189, Verteiler teilweise erneuern (≤12 TE) 490-890 =
    # 408-742 net. The job is one extension; the circuits are a number on it.
    J(key="elektrik.verteiler_klein", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Verteiler erweitern (einzelne Stromkreise)", unit="Stk",
      setup_hours=(0.5, 1.0), typical_size=(1, 1),
      market_band_at=(220, 650), market_band_de=(240, 700), band_basis="total",
      confidence="medium", sources=[_S["EK"], _S["AG"]], note_keys=["abschaltung", "e_befund"],
      guided_form=[Q("stromkreise", "Neue Stromkreise", "number", unit="Stk",
                     default=2, affects="variant"),
                   Q("platz", "Platz im Verteiler?", "bool", affects="note",
                     default=True, note_if={False: "verteiler_erweiterung"})],
      operations=[Op("fi", "FI-Schutzschalter nachrüsten", "Stk", (1.0, 1.5),
                     material_per_unit=(45, 110)),
                  Op("montage", "Leitungsschutzschalter setzen und verdrahten", "Stk",
                     (0.3, 0.5), material_per_unit=(8, 25), qty_from="each:stromkreise"),
                  Op("pruefung", "Prüfung und Beschriftung", "Stk", (0.4, 0.7))]),

    # elek-05. Labour x0.75 since Wave B. Wave C: the option labels were one
    # step off (the default read "Gehoben"); ÜSS once per job (review:
    # 150-300 EUR); the old installation's Rückbau only when asked (review
    # 0.08-0.15 h/m²; EnBW 02/2026 Altbau incl. Rückbau 60-150 EUR/m²).
    # elektroklar 2026 UP-Neuinstallation 120-180 EUR/m² gross = 100-150 net.
    J(key="elektrik.wohnung_neuinstallation", trade="elektrik", group=G, segment=S,
      label_de="Elektroinstallation Wohnung komplett", unit="m2",
      setup_hours=(3.0, 6.0), typical_size=(50, 120),
      market_band_at=(85, 180), market_band_de=(90, 190), confidence="medium",
      # No `e_befund` ("Elektrobefund … nicht enthalten"): the job ends with
      # its own "Messung, Befund, Übergabe" position.
      sources=[_S["EK"], _S["ENBW"], _S["CI"], _S["AG"]],
      note_keys=["staub", "koordination_gewerke", "abschaltung"],
      guided_form=[
          Q("wohnflaeche", "Wohnfläche", "number", unit="m2", default=75, affects="qty"),
          Q_BAUJAHR, Q_ALTANLAGE,
          Q("ausstattung", "Ausstattungsgrad", "choice", affects="variant",
            options=[("basic", "Einfach"), ("standard", "Standard"),
                     ("premium", "Gehoben / Smart Home")], default="standard"),
          Q("rueckbau", "Altinstallation zurückbauen?", "bool", affects="variant",
            default=False)],
      # elek-05: labour x0.75, giving about 120-130 EUR/m² (elektroklar 2026:
      # 120-180 EUR/m² gross; EnBW 02/2026 Altbau 60-150). At the sourced AT
      # Elektrik rate (68-115) the old hours priced 184 EUR/m² against 85-180.
      operations=[Op("rueckbau", "Altinstallation stilllegen und zurückbauen", "m2",
                     (0.08, 0.15), optional=True),
                  Op("schlitze", "Schlitze und Dosen", "m2", (0.165, 0.30),
                     debris_kg_per_unit=(6, 14)),
                  Op("leitungen", "Leitungen verlegen", "m2", (0.15, 0.27),
                     material_per_unit=(7, 15)),
                  Op("verteiler", "Verteiler neu", "m2", (0.045, 0.09),
                     material_per_unit=(6, 14)),
                  Op("uess", "Überspannungsschutz Typ 1+2", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(150, 300), qty_from="once"),
                  Op("geraete", "Schalter, Steckdosen, Auslässe", "m2", (0.105, 0.195),
                     material_per_unit=(9, 22)),
                  Op("verschliessen", "Schlitze verschließen", "m2", (0.105, 0.195),
                     material_per_unit=(2, 5)),
                  Op("pruefung", "Messung, Befund, Übergabe", "m2", (0.04, 0.075))]),

    # elek-16. "Kein Neutralleiter" printed "Mehraufwand nach Aufwand" and
    # priced the same; it now adds 0.3-0.6 h per Punkt (review). The
    # gateway is one per job (review: 0.5-1 h, 80-250 EUR); it was missing.
    # A wired bus is a new installation, not a retrofit, so it is no longer
    # offered here (review). No per-Punkt market figure was found: confidence
    # stays "low"; auftragsglueck Basisinstallation 300-800 gross, alboush ab
    # 669. Per Punkt (E5).
    J(key="elektrik.smarthome", trade="elektrik", group=G, segment=S, messy=False,
      label_de="Smart-Home-Nachrüstung (Schalter/Jalousie)", unit="Stk",
      setup_hours=(0.5, 1.0), typical_size=(3, 15),
      market_band_at=(110, 300), market_band_de=(120, 320), band_basis="per_unit",
      confidence="low", sources=[_S["AG"], _S["AB"]], note_keys=["system_bindung"],
      guided_form=[Q("anzahl", "Anzahl Punkte", "number", unit="Stk", default=6,
                     affects="qty"),
                   Q("neutral", "Neutralleiter in der Dose vorhanden?", "choice",
                     affects="variant",
                     options=[("ja", "Ja"), ("nein", "Nein"), ("unbekannt", "Unbekannt")],
                     default="unbekannt",
                     note_if={"unbekannt": "neutralleiter_noetig"})],
      operations=[Op("gateway", "Zentrale bzw. Gateway einrichten", "Stk", (0.5, 1.0),
                     material_per_unit=(80, 250), qty_from="once"),
                  Op("montage", "Aktoren setzen und einlernen", "Stk", (0.38, 0.75)),
                  Op("neutralleiter", "Neutralleiter zur Schalterdose ergänzen", "Stk",
                     (0.3, 0.6), optional=True),
                  Op("material", "Aktor und Bedienteil", "Stk", (0.0, 0.0),
                     kind="material", material_per_unit=(55, 150)),
                  Op("konfiguration", "System konfigurieren", "Stk", (0.2, 0.5))]),

    # elek-10. The parties were the job's quantity, so a six-party video
    # system priced six outdoor stations, six removals and six setups (7,799
    # EUR). Now: one outdoor station, one removal and one commissioning per
    # job, one indoor station per party (review: Außenstation 1.0-2.0 h and
    # 150-600 EUR, Demontage 0.5-1.0 h, Inbetriebnahme 0.5-1.0 h, Innenstation
    # 0.4-0.8 h and 60-250 EUR audio). Not a renovation: no Schutzmaßnahmen
    # setup. The review's provisional EFH target (audio 450-650, video
    # 800-1,200 net) is not reached at these hours and materials; see the
    # Wave C report. hausjournal.net (2022): EFH 300-1,000.
    J(key="elektrik.gegensprechanlage", trade="elektrik", group=G, segment=S,
      messy=False, label_de="Gegensprech-/Videoanlage tauschen", unit="Stk",
      setup_hours=(0.8, 1.5), typical_size=(1, 1),
      market_band_at=(450, 1400), market_band_de=(480, 1500), band_basis="total",
      confidence="low", sources=[_S["HJT"], _S["AB"]], note_keys=["bestandsleitung_nutzbar"],
      guided_form=[Q("parteien", "Anzahl Parteien", "number", unit="Stk", default=1,
                     affects="variant",
                     help_de="Je Partei eine Innenstation; die Außenstation ist eine."),
                   Q("leitung", "Bestandsleitung nutzbar?", "choice", affects="note",
                     options=[("ja", "Ja"), ("nein", "Nein"), ("unbekannt", "Unbekannt")],
                     default="unbekannt", note_if={"nein": "neue_leitung_noetig",
                                                   "unbekannt": "bestandsleitung_nutzbar"})],
      operations=[Op("demontage", "Altanlage demontieren", "Stk", (0.5, 1.0),
                     debris_kg_per_unit=(3, 8), debris_type="metall"),
                  Op("aussenstation", "Außenstation setzen und anschließen", "Stk",
                     (1.0, 2.0), material_per_unit=(150, 600)),
                  Op("innenstation", "Innenstation je Partei", "Stk", (0.4, 0.8),
                     material_per_unit=(60, 250), qty_from="each:parteien"),
                  Op("inbetriebnahme", "Inbetriebnahme und Funktionsprüfung", "Stk",
                     (0.5, 1.0))]),
]
