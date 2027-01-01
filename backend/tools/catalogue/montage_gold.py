"""Catalogue Wave E P11 (data: Fenster & Montage): new Montage, Küche and
barrier-free jobs.

Treppenlift, Haltegriffe, Rampe and Türverbreiterung (handwerker_klein-04/
-05/-08/-09, market_at-18, market_de-05, buyer_vu-11), Einbruchschutz
(fenster_tueren-06), Arbeitsplatte and Küchenfronten (fenster_tueren-10/-15;
`montage.*` keys, not `kueche.*`: the Küche trade is hidden), Gardinen and
Katzennetz (handwerker_klein-13/-17), and the Bodentreppe hidden without a
material price (fenster_tueren-19). Every page was opened by the finding's
verifier; the figure is what the page states.

As in `fenster_gold.py`: the default answer costs nothing, answer ranges are
taken from the same page's other variant and scoped to the operation they are
about, a country without a page carries the other's figures with confidence
"low", and question keys are prefixed per job.
"""
from schema import JobType as J, Operation as Op, Question as Q
from fenster_gold import S


_M = dict(group="Montage & Allround", segment="Montageservice & Allroundhandwerker")

# ── Sources (opened by the P11 verifiers, 2026-12) ───────────────────────
ADAC_TL = S("https://www.adac.de/rund-ums-haus/wohnen/barrierefrei/treppenlift/",
            "Gerade Treppe inkl. Montage: Sitzlift 3.500–10.000, Stehlift 4.000–12.000, "
            "Plattformlift 9.000–15.000 €; Wartung 150–300 €/Jahr", "Stk", "2026-10-16",
            "unknown", "DE")
HEROLD_TL = S("https://www.herold.at/blog/treppenlift-kosten",
              "Sitzlift gerade ab 2.000 €, allgemein 2.000–6.000 €; Markenlift gerade "
              "4.500–7.500, kurvig 8.500–14.000 €", "Stk", "2023-06-06", "unknown", "AT")
CI_BAD_BF = S("https://www.clean-invoice.com/wissen/allgemein/barrierefreies-bad-kosten-foerderung",
              "Haltegriff 40 cm Material 30–80 / Montage 80–150; Winkelgriff 50–120 / 100–200; "
              "Stützklappgriff 150–400 / 150–300 €; Türverbreiterung 500–2.000, Beispiel 1.250 €; "
              "Schwelle abbauen 350 €",
              "Stk", "2026-04", "unknown", "DE")
CI_TUER = S("https://www.clean-invoice.com/wissen/allgemein/tuer-einbauen-kosten",
            "Innentür CPL Material 120–250 €, mit Einbau 250–450 € (inkl. MwSt.)",
            "Stk", "2026-12", "gross", "DE")
ADAC_RAMPE = S("https://www.adac.de/rund-ums-haus/wohnen/barrierefrei/rollstuhlrampen/",
               "Mobile Rampen 150–1.500 €; Schwellenrampe aus Gummi unter 100 €; Flach- und "
               "Schienenrampen 100–1.000 €; 6 % Steigung: 36 cm Höhe brauchen 6 m Rampe",
               "Stk", "2026-06-15", "unknown", "DE")
CI_EINBRUCH = S("https://www.clean-invoice.com/wissen/allgemein/einbruchschutz-nachruesten-kosten",
                "Inkl. Einbau: Pilzkopfverriegelung 80–200 € je Fenster, abschließbarer Griff "
                "(RC2-Upgrade) 60–120, Zusatzschloss 150–400, Panzerriegel 300–700 €",
                "Stk", "2026-12-23", "unknown", "DE")
HJ_PILZKOPF = S("https://www.hausjournal.net/pilzkopfverriegelung-nachruesten-kosten",
                "Pilzkopfverriegelung nachrüsten 200–350 € je Flügel; Satz 150–300 €; "
                "1,5–2 Stunden", "Stk", "2022-02-02", "unknown", "DE")
AH_PLATTE = S("https://www.aroundhome.de/kueche/kuechenarbeitsplatten-preise/",
              "Austausch 150–400 €/lfm ohne Platte; Schichtstoff 8–50, Granit ab 200 €/lfm",
              "lfm", "2026-05-04", "unknown", "DE")
MJ_PLATTE = S("https://meister-job.de/was-kosten-arbeitsplatte-einbauen/",
              "Montage 50–150 €/lfm; Schichtstoff 18–46, Massivholz 41–75 €/lfm; Austausch "
              "600–900 €", "lfm", "2026-09-02", "unknown", "DE")
IKEA_AT_PLATTE = S("https://www.ikea.com/at/de/customer-service/services/kitchen-installation/",
                   "Servicepaket Arbeitsplatte Steinkomposit 299 €/lfm", "lfm", "2026-12-24",
                   "unknown", "AT")
LEO_FRONTEN = S("https://leospardo.de/ratgeber/kueche-fronten-kosten/",
                "Je Front: Melamin 50–90, Hochglanz-Folie 80–130, Lack matt 120–200, Furnier "
                "140–250, Massivholz 180–350 €; Montage 300–800 € je Standardküche (15–20 "
                "Fronten); Griffe 3–15 €", "Stk", "2026-12-10", "unknown", "DE")
MJ_GARDINEN = S("https://meister-job.de/was-kosten-gardinen-befestigen/",
                "Gardinen befestigen 40–100 bzw. 50–150 € je Fenster; Vorhangschiene "
                "13,49–16,99 €, dreiläufig 35,99 €; Gardinenstange ab 30 €",
                "Stk", "2026-09-02", "unknown", "DE")
HJ_KATZENNETZ = S("https://www.hausjournal.net/katzennetz-anbringen-lassen-kosten",
                  "200–400 € inkl. Material; Beispiel 9×2,5 m: Anfahrt 65 + Netz 190 + Montage "
                  "280 = 535 €; mit Klemmstangen (WDVS): 85 + 280 + 450 = 815 €",
                  "Stk", "2022-02-05", "unknown", "DE")

_ANZAHL = dict(type="number", unit="Stk", affects="qty", default=1)


# handwerker_klein-04, market_at-18, market_de-05, buyer_vu-11. A lead
# band: the lift is the manufacturer's product, measured on site. ADAC (DE)
# Sitzlift gerade 3,500–10,000 incl. Montage; herold (AT) Sitzlift gerade
# 2,000 up to 7,500 for a branded lift. One page per country, AT "low".
TREPPENLIFT = J(
    key="barrierefrei.treppenlift", trade="montage", **_M,
    label_de="Treppenlift liefern und einbauen", unit="Stk",
    messy=False, setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    market_band_at=(2000, 7500), market_band_de=(3500, 10000), confidence="low",
    sources=[ADAC_TL, HEROLD_TL],
    note_keys=["aufmass_vor_fertigung", "stromanschluss_bauseits",
               "foerderung_barrierefrei", "element_enthalten"],
    guided_form=[
        # ADAC: Stehlift 4,000–12,000, Plattformlift 9,000–15,000 against
        # Sitzlift 3,500–10,000 (mids over the Sitzlift mid).
        Q("tl_art", "Art des Lifts", "choice", affects="variant",
          options=[("sitzlift", "Sitzlift"), ("stehlift", "Stehlift"),
                   ("plattformlift", "Plattformlift für Rollstuhl")],
          default="sitzlift",
          material_uplift={"stehlift": (0.15, 0.22), "plattformlift": (0.70, 0.85)},
          material_uplift_ops={"stehlift": ["lift"], "plattformlift": ["lift"]},
          op_labels={"stehlift": {"lift": "Stehlift mit Fahrschiene, Lieferung"},
                     "plattformlift": {
                         "lift": "Plattformlift für Rollstuhl mit Fahrschiene, Lieferung"}}),
        # herold: kurvig 8,500–14,000 against gerade 4,500–7,500.
        Q("tl_verlauf", "Verlauf der Treppe", "choice", affects="variant",
          options=[("gerade", "Gerade"), ("kurvig", "Mit Kurve oder Podest")],
          default="gerade",
          material_uplift={"kurvig": (0.80, 0.95)},
          material_uplift_ops={"kurvig": ["lift"]}),
    ],
    operations=[
        Op("lift", "Sitzlift mit Fahrschiene, Lieferung", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(4000, 6000)),
        Op("montage", "Fahrschiene montieren, Lift einrichten, Einweisung", "Stk", (6.0, 8.0),
           material_per_unit=(20, 50)),
    ],
)

# handwerker_klein-05. clean-invoice: Haltegriff 40 cm material 30–80,
# Montage 80–150 (the Montage includes the drive for one grab bar).
HALTEGRIFFE = J(
    key="barrierefrei.haltegriffe", trade="montage", **_M,
    label_de="Haltegriffe montieren (Bad und WC)", unit="Stk",
    messy=False, setup_hours=(0.6, 1.0), typical_size=(1, 4),
    market_band_at=(110, 230), market_band_de=(110, 230), confidence="low",
    sources=[CI_BAD_BF],
    note_keys=["foerderung_barrierefrei", "leitungsortung"],
    guided_form=[
        Q("anzahl", "Anzahl Griffe", **_ANZAHL),
        # Winkelgriff 50–120 / 100–200, Stützklappgriff 150–400 / 150–300.
        Q("hg_art", "Art des Griffs", "choice", affects="variant",
          options=[("gerade", "Gerader Haltegriff"), ("winkel", "Winkelgriff"),
                   ("stuetzklapp", "Stützklappgriff am WC")],
          default="gerade",
          material_uplift={"winkel": (0.50, 0.80), "stuetzklapp": (3.50, 4.50)},
          material_uplift_ops={"winkel": ["griff"], "stuetzklapp": ["griff"]},
          uplift={"winkel": (0.25, 0.40), "stuetzklapp": (0.80, 1.10)},
          uplift_ops={"winkel": ["montage"], "stuetzklapp": ["montage"]}),
        Q("hg_wand", "Wand an der Stelle", "choice", affects="note",
          options=[("massiv", "Gemauert oder Beton, gefliest"),
                   ("vorwand", "Vorwand oder Trockenbau")],
          default="massiv", note_if={"vorwand": "untergrund_tragfaehig"}),
    ],
    operations=[
        Op("griff", "Haltegriff 40 cm, Edelstahl oder Kunststoff", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(30, 80)),
        Op("montage", "Position anzeichnen, Fliesen bohren, Griff verschrauben", "Stk",
           (1.0, 1.6), material_per_unit=(3, 8)),
    ],
)

# handwerker_klein-09. ADAC: mobile Rampen 150–1,500 €, Schwellenrampe aus
# Gummi unter 100, Flach- und Schienenrampen 100–1,000. A fixed, built ramp
# is "mittlerer dreistelliger Betrag und mehr" — no figure, so it is not an
# answer here; the length note says why.
RAMPE = J(
    key="barrierefrei.rampe", trade="montage", **_M,
    label_de="Rampe für Rollstuhl oder Rollator liefern und anpassen", unit="Stk",
    messy=False, setup_hours=(0.4, 0.6), typical_size=(1, 1), band_basis="total",
    market_band_at=(150, 1500), market_band_de=(150, 1500), confidence="low",
    sources=[ADAC_RAMPE],
    note_keys=["foerderung_barrierefrei"],
    guided_form=[
        Q("rp_art", "Art der Rampe", "choice", affects="variant",
          options=[("mobil", "Mobile Rampe (Stufe oder Eingang)"),
                   ("schwelle", "Schwellenrampe (Türschwelle)")],
          default="mobil",
          drops={"schwelle": ["rampe"]}, adds={"schwelle": ["schwellenrampe"]},
          uplift={"schwelle": (-0.60, -0.40)},
          uplift_ops={"schwelle": ["anpassen"]}),
        Q("rp_hoehe", "Höhe, die überwunden werden soll", "choice", affects="note",
          options=[("bis_20", "Bis 20 cm"), ("ueber_20", "Mehr als 20 cm")],
          default="bis_20", note_if={"ueber_20": "rampe_steigung"}),
    ],
    operations=[
        Op("rampe", "Rampe aus Aluminium, Lieferung", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(300, 600)),
        # ADAC: "Schwellenrampe aus Gummi unter 100 €"; the lower end is estimated.
        Op("schwellenrampe", "Schwellenrampe aus Gummi, Lieferung", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(40, 100), optional=True),
        Op("anpassen", "Rampe anpassen, sichern und einweisen", "Stk", (0.8, 1.2),
           material_per_unit=(5, 20)),
    ],
)

# handwerker_klein-08. clean-invoice: Türverbreiterung 500–2,000, example
# 1,250 €. The work is the Maurer's: widen the opening in a non-load-
# bearing wall, set a lintel, plaster the reveals; a new door is its own job
# (`montage.innentuer`). A load-bearing wall needs a structural engineer.
TUERVERBREITERUNG = J(
    key="barrierefrei.tuerverbreiterung", trade="maurer",
    group="Bauen & Renovieren", segment="Maurer & Betonbau",
    label_de="Türöffnung verbreitern (barrierefrei)", unit="Stk",
    setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    market_band_at=(500, 2000), market_band_de=(500, 2000), confidence="low",
    sources=[CI_BAD_BF, CI_TUER],
    note_keys=["foerderung_barrierefrei", "staub"],
    guided_form=[
        # Bau audit: shoring and the engineer's flat rate as on
        # maurer.durchbruch; a wider steel lintel (estimate).
        Q("tv_wand", "Ist die Wand tragend?", "choice", affects="variant",
          options=[("nein", "Nein, Zwischenwand"), ("ja", "Ja, tragend"),
                   ("weiss_nicht", "Weiß ich nicht")],
          default="nein", adds={"ja": ["abstuetzung", "statiker", "sturz_stahl"]},
          drops={"ja": ["sturz"]},
          note_if={"nein": "statik_nicht_tragend", "ja": "statik_enthalten",
                   "weiss_nicht": "statik_pflicht"}),
        # clean-invoice: Schwelle abbauen 350 €.
        Q("tv_schwelle", "Türschwelle entfernen", "bool", affects="variant",
          default=False, adds={True: ["schwelle"]}),
        # clean-invoice Tür einbauen: CPL mit Einbau 250–450 € brutto
        # (210–378 net).
        Q("tv_tuer", "Neue Tür mit Zarge einsetzen", "bool", affects="variant",
          default=False, adds={True: ["tuer"]}),
    ],
    operations=[
        Op("abstuetzung", "Abstützung stellen", "Stk", (1.5, 3.0), optional=True),
        Op("statiker", "Statiker: Bemessung des Sturzes und Freigabe (Pauschale)", "psch",
           (0.0, 0.0), kind="other", fee_net={"AT": [350, 350], "DE": [350, 350]},
           optional=True, qty_from="once"),
        Op("sturz_stahl", "Stahlsturz einbauen", "Stk", (2.0, 4.0),
           material_per_unit=(180, 420), optional=True),
        Op("aufweiten", "Öffnung aufweiten, Zarge ausbauen", "Stk", (5.0, 8.0)),
        Op("sturz", "Sturz setzen", "Stk", (1.5, 2.5), material_per_unit=(60, 140)),
        Op("laibung", "Laibungen verputzen", "Stk", (2.0, 3.0), material_per_unit=(30, 60)),
        Op("entsorgung", "Entsorgung Bauschutt", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(40, 90)),
        Op("schwelle", "Schwelle entfernen, Boden angleichen", "Stk", (4.0, 5.0),
           material_per_unit=(40, 80), optional=True),
        Op("tuer", "Innentür CPL mit Zarge einsetzen", "Stk", (1.5, 2.0),
           material_per_unit=(150, 250), optional=True),
    ],
)

# fenster_tueren-06. clean-invoice "Pilzkopfverriegelung 80–200 € je Fenster
# inkl. Einbau"; hausjournal (2022) "200–350 € je Flügel, 1,5–2 h": the band
# spans both. The other answers are clean-invoice's other lines, inkl. Einbau.
EINBRUCHSCHUTZ = J(
    key="montage.einbruchschutz", trade="montage", **_M,
    label_de="Einbruchschutz nachrüsten (Fenster und Türen)", unit="Stk",
    messy=False, setup_hours=(0.4, 0.6), typical_size=(2, 8),
    market_band_at=(80, 350), market_band_de=(80, 350), confidence="low",
    sources=[CI_EINBRUCH, HJ_PILZKOPF],
    guided_form=[
        Q("anzahl", "Anzahl Fenster oder Türen", **dict(_ANZAHL, default=4)),
        # Griff 60–120, Zusatzschloss 150–400, Panzerriegel 300–700 against
        # the Pilzkopf set at about 180 (material ~80, labour ~100).
        Q("eb_massnahme", "Was soll nachgerüstet werden?", "choice", affects="variant",
          options=[("pilzkopf", "Pilzkopfverriegelung am Fenster"),
                   ("griff", "Abschließbarer Fenstergriff"),
                   ("zusatzschloss", "Zusatzschloss an der Tür"),
                   ("panzerriegel", "Panzerriegel an der Tür")],
          default="pilzkopf",
          material_uplift={"griff": (-0.70, -0.55), "zusatzschloss": (0.80, 1.60),
                           "panzerriegel": (2.50, 3.00)},
          material_uplift_ops={"griff": ["satz"], "zusatzschloss": ["satz"],
                               "panzerriegel": ["satz"]},
          uplift={"griff": (-0.55, -0.45), "panzerriegel": (0.80, 1.20)},
          uplift_ops={"griff": ["montage"], "panzerriegel": ["montage"]},
          op_labels={
              "griff": {"satz": "Abschließbarer Fenstergriff",
                        "montage": "Fenstergriff tauschen und prüfen"},
              "zusatzschloss": {"satz": "Zusatzschloss mit Schließblech",
                                "montage": "Zusatzschloss an der Tür montieren"},
              "panzerriegel": {"satz": "Panzerriegel mit Schließkästen",
                               "montage": "Panzerriegel an der Tür montieren und einstellen"}}),
    ],
    operations=[
        Op("satz", "Sicherungsbeschlag (Pilzkopfzapfen, Sicherheitsschließteile)", "Stk",
           (0.0, 0.0), kind="material", material_per_unit=(50, 110)),
        Op("montage", "Beschlag umrüsten, Schließteile setzen, einstellen", "Stk",
           (1.5, 2.0), material_per_unit=(3, 8)),
    ],
)

# fenster_tueren-10. aroundhome "Austausch 150–400 €/lfm ohne Platte" plus
# Schichtstoff 8–50 €/lfm is the band; meister-job (Montage 50–150 €/lfm,
# Schichtstoff 18–46, Massivholz 41–75) prices the material answer. IKEA AT
# prices a Steinkomposit package at 299 €/lfm; stone is cut to a template
# by the fabricator, so it is a note, not an answer. AT "low".
ARBEITSPLATTE = J(
    key="montage.arbeitsplatte_tauschen", trade="montage", **_M,
    label_de="Küchenarbeitsplatte tauschen (inkl. Platte)", unit="lfm",
    setup_hours=(0.5, 1.0), typical_size=(2, 5),
    market_band_at=(150, 450), market_band_de=(150, 450), confidence="low",
    sources=[AH_PLATTE, MJ_PLATTE, IKEA_AT_PLATTE],
    note_keys=["herd_elektrofachkraft", "aufmass_vor_fertigung"],
    guided_form=[
        Q("qty", "Länge der Arbeitsplatte", "number", unit="lfm", affects="qty", default=3),
        # meister-job: Massivholz 41–75 against Schichtstoff 18–46 €/lfm.
        Q("ap_material", "Material der neuen Platte", "choice", affects="variant",
          options=[("schichtstoff", "Schichtstoff"), ("massivholz", "Massivholz")],
          default="schichtstoff",
          material_uplift={"massivholz": (0.90, 1.30)},
          material_uplift_ops={"massivholz": ["platte"]},
          op_labels={"massivholz": {"platte": "Arbeitsplatte Massivholz"}}),
        Q("ap_bauseits", "Die Platte ist schon gekauft", "bool", affects="variant",
          default=False, drops={True: ["platte"]}, note_if={True: "element_bauseits"}),
    ],
    operations=[
        Op("ausbau", "Alte Platte ausbauen", "lfm", (0.5, 0.8), debris_kg_per_unit=(15, 30),
           debris_type="sperrmuell"),
        Op("platte", "Arbeitsplatte Schichtstoff, 38 mm", "lfm", (0.0, 0.0), kind="material",
           material_per_unit=(20, 50)),
        Op("montage", "Zuschneiden, Kanten versiegeln, verschrauben, Wandabschluss", "lfm",
           (1.5, 2.5), material_per_unit=(5, 15)),
        Op("ausschnitte", "Ausschnitte für Spüle und Kochfeld, Geräte wieder einsetzen",
           "psch", (2.0, 3.0), qty_from="once", material_per_unit=(10, 25)),
    ],
)

# fenster_tueren-15. leospardo: Melamin 50–90 € je Front, Montage 300–800 €
# for a standard kitchen of 15–20 fronts (15–53 € a front). The material
# answers are the page's other front prices over the Melamin mid.
KUECHENFRONTEN = J(
    key="montage.kuechenfronten_tauschen", trade="montage", **_M,
    label_de="Küchenfronten tauschen (inkl. Fronten)", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(10, 24),
    market_band_at=(65, 145), market_band_de=(65, 145), confidence="low",
    sources=[LEO_FRONTEN],
    note_keys=["aufmass_vor_fertigung"],
    guided_form=[
        Q("anzahl", "Anzahl Fronten (Türen und Schubladen)", **dict(_ANZAHL, default=16)),
        Q("kf_material", "Ausführung der neuen Fronten", "choice", affects="variant",
          options=[("melamin", "Melamin"), ("folie", "Hochglanz-Folie"),
                   ("lack", "Lack matt"), ("furnier", "Echtholzfurnier"),
                   ("massiv", "Massivholz")],
          default="melamin",
          material_uplift={"folie": (0.40, 0.60), "lack": (1.15, 1.45),
                           "furnier": (1.65, 1.95), "massiv": (2.55, 3.05)},
          material_uplift_ops={"folie": ["front"], "lack": ["front"],
                               "furnier": ["front"], "massiv": ["front"]},
          op_labels={"folie": {"front": "Front nach Maß, Hochglanz-Folie"},
                     "lack": {"front": "Front nach Maß, Lack matt"},
                     "furnier": {"front": "Front nach Maß, Echtholzfurnier"},
                     "massiv": {"front": "Front nach Maß, Massivholz"}}),
        # leospardo: Griffe 3–15 € (Standard).
        Q("kf_griffe", "Neue Griffe", "bool", affects="variant", default=False,
          adds={True: ["griffe"]}),
    ],
    operations=[
        Op("front", "Front nach Maß, Melamin", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(50, 90)),
        Op("montage", "Alte Front abnehmen, neue Front montieren und einstellen", "Stk",
           (0.4, 0.6), material_per_unit=(1, 3),
           # Montage audit: the old fronts leave too, 0.4 m² of chipboard each.
           debris_kg_per_unit=(3, 7), debris_type="sperrmuell"),
        Op("griffe", "Griff bohren und montieren", "Stk", (0.1, 0.15),
           material_per_unit=(3, 15), optional=True),
    ],
)

# handwerker_klein-13. meister-job: 40–100 / 50–150 € je Fenster for the
# fitting; Vorhangschiene 13.49–16.99 (dreiläufig 35.99), Stange ab 30 €.
GARDINEN = J(
    key="montage.gardinen_sonnenschutz", trade="montage", **_M,
    label_de="Gardinenstange oder Vorhangschiene montieren", unit="Stk",
    messy=False, setup_hours=(0.3, 0.5), typical_size=(1, 4),
    market_band_at=(40, 150), market_band_de=(40, 150), confidence="low",
    sources=[MJ_GARDINEN],
    note_keys=["leitungsortung"],
    guided_form=[
        Q("anzahl", "Anzahl Fenster", **_ANZAHL),
        Q("gs_mitliefern", "Stange oder Schiene soll mitgebracht werden", "bool",
          affects="variant", default=False, adds={True: ["stange"]}),
        # The pipes are looked for on a wall as well (Montage audit); drilling
        # overhead into concrete takes longer (estimated).
        Q("gs_decke", "Wo wird montiert?", "choice", affects="variant",
          options=[("wand", "An der Wand"), ("decke", "An der Decke")],
          default="wand", uplift={"decke": (0.10, 0.25)}, uplift_ops={"decke": ["montage"]}),
    ],
    operations=[
        Op("montage", "Anzeichnen, bohren, Träger und Stange oder Schiene montieren", "Stk",
           (0.6, 1.0), material_per_unit=(3, 8)),
        Op("stange", "Gardinenstange oder Vorhangschiene", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(15, 40), optional=True),
    ],
)

# handwerker_klein-17. hausjournal (2022): 200–400 € inkl. Material; the
# 9×2.5 m example (Netz 190, Montage 280) and its WDVS version with
# Klemmstangen (Netz 280, Montage 450) set the two answers. The default is a
# smaller balcony of about 4 m. Old page, one source: "low".
KATZENNETZ = J(
    key="montage.katzennetz", trade="montage", **_M,
    label_de="Katzennetz am Balkon anbringen", unit="Stk",
    messy=False, setup_hours=(0.8, 1.2), typical_size=(1, 1), band_basis="total",
    market_band_at=(200, 400), market_band_de=(200, 400), confidence="low",
    sources=[HJ_KATZENNETZ],
    guided_form=[
        Q("kn_groesse", "Breite des Balkons", "choice", affects="variant",
          options=[("bis_5m", "Bis 5 m"), ("bis_10m", "5 bis 10 m")],
          default="bis_5m",
          material_uplift={"bis_10m": (1.00, 1.60)},
          material_uplift_ops={"bis_10m": ["netz", "befestigung"]},
          uplift={"bis_10m": (0.30, 0.50)},
          uplift_ops={"bis_10m": ["montage"]}),
        # WDVS or a rented flat: no drilling, Klemmstangen (280 / 450 against
        # 190 / 280 in the example).
        Q("kn_klemm", "Fassade gedämmt (WDVS) oder Bohren nicht erlaubt", "bool",
          affects="variant", default=False,
          material_uplift={True: (0.40, 0.55)},
          material_uplift_ops={True: ["netz", "befestigung"]},
          uplift={True: (0.55, 0.65)},
          uplift_ops={True: ["montage"]},
          note_if={True: "katzennetz_klemmstangen"}),
    ],
    operations=[
        Op("netz", "Katzennetz, transparent", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(50, 100)),
        Op("befestigung", "Halter, Spannseil und Befestigungsmaterial", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(30, 60)),
        Op("montage", "Halter setzen, Seil spannen, Netz befestigen", "Stk", (3.0, 4.0)),
    ],
)

# Not built: `tischler.bodentreppe` (fenster_tueren-19). toom.de gives the
# Montage "ab 349 €" inkl. MwSt. only (a lower bound, no upper figure) and
# the Treppe itself is not to be priced (COMMON not_doing); a hidden job
# with a gross-only source and no band fails the band-VAT rule.
JOBS = [TREPPENLIFT, HALTEGRIFFE, RAMPE, TUERVERBREITERUNG, EINBRUCHSCHUTZ, ARBEITSPLATTE,
        KUECHENFRONTEN, GARDINEN, KATZENNETZ]
