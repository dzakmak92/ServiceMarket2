from schema import JobType as J, Operation as Op, Question as Q
from gebaeude_forms import GEBAEUDE_FORMS as GF

# ══ Garten & Außenbereich (454) ═══════════════════════════════════════
GARTEN = [
    J(key="garten.rasen_neu", trade="garten", group="Garten & Außenbereich",
      segment="Garten- & Landschaftsbau", label_de="Rasen neu anlegen (Saat)",
      unit="m2", setup_hours=(1.5, 3.0), typical_size=(80, 400),
      market_band_at=(8, 20), market_band_de=(8, 22), confidence="medium",
      note_keys=["bewaesserung_bauseits", "witterung"],
      operations=[
          Op("fraesen", "Boden fräsen und planieren", "m2", (0.020, 0.040)),
          Op("substrat", "Rasentragschicht", "m2", (0.010, 0.025),
             material_per_unit=(2.20, 4.50)),
          Op("saat", "Saat ausbringen und walzen", "m2", (0.008, 0.018),
             material_per_unit=(0.60, 1.40)),
      ]),
    J(key="garten.rollrasen", trade="garten", group="Garten & Außenbereich",
      segment="Garten- & Landschaftsbau", label_de="Rollrasen verlegen", unit="m2",
      setup_hours=(1.5, 3.0), typical_size=(60, 300),
      market_band_at=(14, 30), market_band_de=(15, 32), confidence="medium",
      note_keys=["bewaesserung_bauseits"],
      operations=[
          Op("vorbereitung", "Boden vorbereiten", "m2", (0.025, 0.045),
             material_per_unit=(2.00, 4.00)),
          Op("verlegen", "Rollrasen verlegen", "m2", (0.030, 0.055),
             material_per_unit=(6.00, 11.00), waste_factor=0.05),
      ]),
    J(key="garten.pflaster", trade="garten", group="Garten & Außenbereich",
      segment="Pflaster- & Straßenbau", label_de="Pflasterung (Betonstein)", unit="m2",
      setup_hours=(2.0, 4.0), typical_size=(25, 150),
      market_band_at=(60, 130), market_band_de=(60, 140), confidence="medium",
      note_keys=["unterbau_tragfaehig", "entwaesserung", "abtransport"],
      operations=[
          Op("aushub", "Aushub und Abtransport (Minibagger)", "m2", (0.09, 0.17),
             debris_kg_per_unit=(500, 750), debris_type="aushub"),
          Op("unterbau", "Frostschutz und Tragschicht", "m2", (0.11, 0.20),
             material_per_unit=(12, 22)),
          Op("bettung", "Splittbettung", "m2", (0.05, 0.11),
             material_per_unit=(3, 6)),
          Op("pflastern", "Pflaster verlegen und rütteln", "m2", (0.28, 0.52),
             material_per_unit=(18, 38), waste_factor=0.05),
      ]),
    J(key="garten.hecke_schnitt", messy=False, trade="garten", group="Garten & Außenbereich",
      segment="Garten- & Landschaftsbau", label_de="Hecke schneiden", unit="lfm",
      setup_hours=(0.5, 1.0), typical_size=(15, 80),
      market_band_at=(4, 12), market_band_de=(4, 13), confidence="medium",
      note_keys=["vogelschutz_zeitraum", "abtransport"],
      operations=[
          Op("schnitt", "Hecke schneiden", "lfm", (0.05, 0.11)),
          Op("gruenschnitt", "Grünschnitt entsorgen", "lfm", (0.02, 0.05),
             debris_kg_per_unit=(3, 9), debris_type="gruenschnitt"),
      ]),
    J(key="garten.zaun", trade="garten", group="Garten & Außenbereich",
      segment="Garten- & Landschaftsbau", label_de="Zaun setzen (Doppelstabmatte)",
      unit="lfm", setup_hours=(1.5, 2.5), typical_size=(20, 100),
      market_band_at=(45, 100), market_band_de=(48, 105), confidence="medium",
      note_keys=["grenzabstand", "leitungen_im_boden"],
      operations=[
          Op("fundamente", "Pfosten setzen und betonieren", "lfm", (0.30, 0.55),
             material_per_unit=(8, 16)),
          Op("matten", "Matten montieren", "lfm", (0.20, 0.40),
             material_per_unit=(22, 45)),
      ]),
    J(key="garten.pool", trade="garten", group="Garten & Außenbereich",
      segment="Poolbau", label_de="Pool einbauen (GFK-Becken, Standard)", unit="Stk",
      setup_hours=(4.0, 8.0), typical_size=(1, 1),
      market_band_at=(18000, 45000), market_band_de=(19000, 48000),
      band_basis="total", confidence="low",
      note_keys=["pool_untergrund", "genehmigung_bau", "leitungen_im_boden"],
      operations=[
          Op("aushub", "Aushub und Abtransport", "Stk", (14, 26),
             debris_kg_per_unit=(40000, 70000)),
          Op("becken", "Becken inkl. Technik", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(11000, 26000)),
          Op("einbau", "Einbau, Verrohrung, Technikraum", "Stk", (45, 90)),
          Op("umgebung", "Randgestaltung", "Stk", (12, 26),
             material_per_unit=(1200, 3500)),
      ]),
]

# ══ Fenster & Türen (287) ═════════════════════════════════════════════
#
# Wave C (mon-03, mon-04, mon-06, mon-07, mon-17): re-coefficiented to the
# market sources below and given guided forms. Gross figures are converted at
# 20 % (AT) / 19 % (DE); a source that does not state its VAT is treated as
# gross, which is the conservative reading for a consumer guide. What each
# answer costs, and where that comes from, is in `pricing.py` under
# "Fenster & Glaser".
SRC_FENSTER = [
    "daibau.at/baukostenrechner/fenster (2026, MwSt. nicht angegeben): "
    "Kunststoff 200-350 EUR/m²; Holz +30 %, Holz-Alu +60 %, Alu bis +100 %; "
    "1 Fenster 90x120 540-900, Kellerfenster 60x80 405-675, 10 Fenster "
    "Feldkirch 5.400-9.000",
    "clean-invoice.com/wissen/allgemein/fenster-austauschen-kosten (Stand "
    "23.12.2026, MwSt. nicht angegeben): Kunststoff 3-fach 600-1.000 je "
    "Fenster inkl. Aus- und Einbau; 3-fach +80-150 gegenüber 2-fach; "
    "Fensterbank innen und außen 40-100",
    "Saarland Energieberatung, Fachinformation Fenstertausch (09/2025, brutto): "
    "2-fach Kunststoff 400-700, 3-fach 600-1.000 inkl. Einbau",
    "aroundhome.de Fenster austauschen (29.09.2025, brutto): Element 270-630, "
    "Einbau 100-200, Demontage 50-100, Entsorgung 20-30",
]
SRC_ROLLLADEN = [
    "aroundhome.de Aufsatzrollladen (16.05.2025, brutto): Nachrüstung 250-650 je "
    "einfachem Fenster inkl. Montage; elektrisch ab 350 (PVC) bzw. 630; PVC ab "
    "200, Alu ab 230; Aufsatzkasten nur mit Fenstertausch, Nachrüstung als "
    "Vorbaurollladen",
    "clean-invoice.com/wissen/allgemein/fenster-austauschen-kosten (Stand "
    "23.12.2026, MwSt. nicht angegeben): Vorbaurollladen 200-500, Rollladenmotor "
    "150-350",
    "meister-job Rollladen reparieren (09/2026, MyHammer-Daten, brutto): Panzer "
    "PVC 20-50 EUR/m², Alu 40-80 EUR/m²",
]
SRC_MARKISE = [
    "meister-job Markise anbringen (09/2026, brutto): Montage 300-800 pauschal; "
    "Elektriker-Anschluss ca. 125; Gelenkarm Material 300-1.800, Fachhandel ab "
    "ca. 1.540; Kassette 700-4.500",
    "toom Gelenkarm-Markise montieren (2026, brutto): ab 349 bis 300x200, ohne "
    "Anfahrt und ohne Motor",
]
SRC_GLAS = [
    "trustlocal.de Glaser-Kosten (aktualisiert 02.09.2026, netto): Glaser 45-75 "
    "EUR/h; 2-fach Isolierglas 95-140 EUR/m², 3-fach 140-220; Standardfenster "
    "80x120 175-360; Beispiel 1,2 m² 2-fach 314 netto (Glas 144, Zuschnitt 35, "
    "1,5 h x 60, Anfahrt 25, Entsorgung 20)",
    "AK Wien, Erhebung Handwerkerkosten 2026 (brutto): Glaser Facharbeiter Ø "
    "106,09 EUR/h (84-143,40), um 20 Uhr Ø 166,24",
]

FENSTER = [
    # 0.6-1.2 h Ausbau, 1.8-3.0 h Einbau, 0.5-1.2 h Laibung and an element of
    # 250-550 (3-fach) are the review's figures (mon-03); the Fensterbank,
    # on request, is clean-invoice's 40-100 per window (innen + außen) at
    # net. Default AT about 896 EUR net per window at 1 piece, inside the
    # review's target 800-950 and band 450-950.
    J(key="fenster.tausch", trade="fenster", group="Fenster & Türen",
      segment="Türen- & Fensterbau", label_de="Fenster tauschen (Kunststoff, 2-flg)",
      unit="Stk", setup_hours=(1.0, 2.0), typical_size=(1, 8),
      market_band_at=(450, 950), market_band_de=(450, 950), band_basis="total",
      confidence="medium", sources=SRC_FENSTER,
      note_keys=["aufmass_vor_fertigung", "laibung_nacharbeit",
                 "altbauteil_entsorgung", "element_enthalten"],
      operations=[
          Op("ausbau", "Altfenster ausbauen", "Stk", (0.6, 1.2),
             debris_kg_per_unit=(35, 70)),
          Op("element", "Fensterelement (3-fach verglast)", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(250, 550)),
          Op("einbau", "Einbau, Befestigung, Abdichtung (RAL)", "Stk", (1.8, 3.0),
             material_per_unit=(30, 60)),
          Op("laibung", "Laibungen nacharbeiten", "Stk", (0.5, 1.2),
             material_per_unit=(10, 30), tier_min="standard"),
          # Priced only on "Ja" (the question's `adds`): clean-invoice lists
          # it beside the window price, not in it.
          Op("fensterbank", "Fensterbank innen und außen", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(33, 84), optional=True),
      ],
      guided_form=[
          Q("anzahl", "Anzahl Fenster", "number", unit="Stk", affects="qty", default=1),
          Q("groesse", "Fenstergröße", "choice", affects="variant",
            options=[("klein", "Klein, bis ca. 1 m² (z. B. Keller- oder Badfenster)"),
                     ("standard", "Standard, ca. 1,2 × 1,3 m"),
                     ("gross", "Groß oder Balkontür, über 2 m²")],
            default="standard"),
          Q("rahmen", "Rahmenmaterial", "choice", affects="variant",
            options=[("kunststoff", "Kunststoff"), ("holz", "Holz"),
                     ("holz_alu", "Holz-Alu"), ("alu", "Aluminium")],
            default="kunststoff"),
          Q("verglasung", "Verglasung", "choice", affects="variant",
            options=[("dreifach", "3-fach (Standard bei neuen Fenstern)"),
                     ("zweifach", "2-fach")],
            default="dreifach"),
          Q("fensterbank", "Neue Fensterbänke innen und außen", "bool",
            affects="variant", default=False, adds={True: ["fensterbank"]}),
          Q("kastenfenster", "Altes Kastenfenster (zwei Flügelebenen)", "bool",
            affects="variant", default=False),
      ]),
    # Renamed from "Aufsatz" (mon-06): an Aufsatzkasten goes in with a new
    # window; on an existing one the retrofit is a Vorbaurollladen. Element
    # 200-420, Montage 1.2-2.0 h, Motor 0.4-0.8 h are the review's figures.
    # The segment keeps its spelling "Rolladenbau": it is the key the
    # business_directory uses (prospect_categories.OSM_SEGMENT), not a label.
    # Band: aroundhome electric from 350 gross (292 net) to clean-invoice
    # Vorbaurollladen 500 + Motor 350 (714 net).
    J(key="fenster.rolladen", trade="fenster", group="Fenster & Türen",
      segment="Rolladenbau",
      label_de="Vorbaurollladen (Rollbalken) nachrüsten, elektrisch",
      unit="Stk", setup_hours=(0.8, 1.5), typical_size=(1, 6),
      market_band_at=(290, 720), market_band_de=(290, 720), band_basis="total",
      confidence="medium", sources=SRC_ROLLLADEN,
      note_keys=["aufmass_vor_fertigung", "element_enthalten"],
      operations=[
          Op("element", "Vorbaurollladen (Kasten, Panzer, Antrieb)", "Stk",
             (0.0, 0.0), kind="material", material_per_unit=(200, 420)),
          Op("montage", "Führungsschienen und Kasten montieren", "Stk", (1.2, 2.0)),
          Op("elektro", "Motor anschließen und Endlagen einstellen", "Stk", (0.4, 0.8)),
      ],
      guided_form=[
          Q("anzahl", "Anzahl Rollläden", "number", unit="Stk", affects="qty", default=1),
          Q("antrieb", "Antrieb", "choice", affects="variant",
            options=[("motor", "Elektrisch mit Motor"),
                     ("gurt", "Gurt oder Kurbel, ohne Motor")],
            default="motor", note_if={"motor": "elektro_festanschluss"}),
          Q("panzer", "Panzer", "choice", affects="variant",
            options=[("kunststoff", "Kunststoff"), ("alu", "Aluminium")],
            default="kunststoff"),
          Q("groesse", "Öffnung", "choice", affects="variant",
            options=[("fenster", "Fenster bis ca. 1,6 m²"),
                     ("tuer", "Balkon- oder Terrassentür")],
            default="fenster"),
      ]),
    # Market fit (mon-13 for the montage twin): only the hours change, to two
    # fitters at 2-3 h each, the review's "floor of 2 × 2 h".
    J(key="fenster.markise", trade="fenster", group="Fenster & Türen",
      segment="Sonnenschutz & Markisen",
      label_de="Gelenkarmmarkise liefern und montieren",
      unit="Stk", setup_hours=(1.0, 1.8), typical_size=(1, 2),
      market_band_at=(1400, 3800), market_band_de=(1500, 4000), band_basis="total",
      confidence="low", sources=SRC_MARKISE,
      note_keys=["untergrund_tragfaehig", "windklasse", "element_enthalten"],
      operations=[
          Op("markise", "Markise in der gewählten Ausführung", "Stk", (0.0, 0.0), kind="material",
             material_per_unit=(900, 2600)),
          Op("montage", "Konsolen setzen und montieren (zwei Monteure)", "Stk",
             (4.0, 6.0)),
          Op("elektro", "Motor anschließen und einstellen", "Stk", (0.6, 1.2)),
      ],
      guided_form=[
          Q("anzahl", "Anzahl Markisen", "number", unit="Stk", affects="qty", default=1),
          Q("bauart", "Bauart", "choice", affects="variant",
            options=[("gelenkarm", "Gelenkarmmarkise"),
                     ("kassette", "Kassettenmarkise"),
                     ("senkrecht", "Senkrecht- oder Fallarmmarkise")],
            default="gelenkarm"),
          Q("breite", "Breite", "choice", affects="variant",
            options=[("bis_300", "Bis 3 m"), ("bis_500", "3 bis 5 m"),
                     ("ueber_500", "Über 5 m")],
            default="bis_500"),
          Q("befestigung", "Befestigungsgrund", "choice", affects="variant",
            options=[("massiv", "Massivwand"),
                     ("wdvs", "Wand mit Wärmedämmung"),
                     ("sparren", "Dachsparren oder Balkonplatte")],
            default="massiv"),
          Q("motor", "Mit Motor und Funk", "bool", affects="variant", default=True,
            note_if={True: "elektro_festanschluss"}),
      ]),
    # mon-07: the Glaser rate (economics.RATE_TRADE, AK Wien 2026), no
    # protection setup for a pane swap, and a Notdienst call-out, because
    # Glasbruch is the classic one. Setup 0.5-0.8, Ausbau 0.3-0.6, Einbau
    # 0.6-1.0 h; glass for 1.2 m² 2-fach from trustlocal: 95-140 EUR/m² + 35
    # Zuschnitt = 149-203. Default AT about 342 EUR net (target 330-380),
    # DE about 311 (trustlocal's example 314).
    J(key="glaser.scheibe", trade="fenster", group="Fenster & Türen",
      segment="Glaser", label_de="Isolierglasscheibe tauschen", unit="Stk",
      setup_hours=(0.5, 0.8), typical_size=(1, 4), messy=False,
      emergency_capable=True,
      market_band_at=(260, 700), market_band_de=(175, 360), band_basis="total",
      confidence="medium", sources=SRC_GLAS,
      note_keys=["aufmass_vor_fertigung", "altbauteil_entsorgung"],
      operations=[
          Op("ausbau", "Altglas ausbauen", "Stk", (0.3, 0.6),
             debris_kg_per_unit=(18, 40)),
          Op("scheibe", "Isolierglas nach Maß inkl. Zuschnitt", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(150, 210)),
          Op("einbau", "Verglasen und verklotzen", "Stk", (0.6, 1.0)),
      ],
      guided_form=[
          Q("anzahl", "Anzahl Scheiben", "number", unit="Stk", affects="qty", default=1),
          Q("groesse", "Scheibengröße", "choice", affects="variant",
            options=[("klein", "Bis ca. 0,6 m²"), ("mittel", "Ca. 1,2 m²"),
                     ("gross", "Über 2 m²")],
            default="mittel"),
          Q("glasart", "Glasaufbau", "choice", affects="variant",
            options=[("zweifach", "2-fach Isolierglas"),
                     ("dreifach", "3-fach Isolierglas")],
            default="zweifach"),
      ]),
]

# ══ Dacharbeiten (285) ════════════════════════════════════════════════
#
# Wave C (geb-01, -06, -07, -12, -13, -17). Sources, opened by the catalogue
# review (catalogue/gebaeude/jobs.md) and cited per figure:
#  · BKI Q3/2026 via schwaebisch-hall.de "Dachsanierung Kosten" (gross, DE):
#    Abbruch 57 + Lattung 26 + Unterspann 14 + Falzziegel 58 = 155 EUR/m²
#    gross ≈ 130 net; Entwässerung horizontal 135, vertikal 125, Abbruch
#    17 EUR/m gross.
#  · infina.at "Dachsanierung Kosten" (06.08.2026, AT, VAT not stated): neu
#    eindecken ca. 130 EUR/m²; Dachrinne 10 m inkl. Montage ab ca. 1,200 EUR;
#    Flachdach-Abdichtung ca. 60, mit Dämmung ca. 120 EUR/m².
DACH = [
    J(key="dach.ziegel_umdecken", trade="dach", group="Dacharbeiten",
      segment="Dachdecker", label_de="Dach umdecken (Ziegel, inkl. Lattung)",
      unit="m2", setup_hours=(3.0, 6.0), typical_size=(80, 250),
      # Review band (jobs.md §1) around the BKI net mean of 130.
      market_band_at=(90, 160), market_band_de=(95, 170), confidence="medium",
      sources=["BKI Q3/2026 via schwaebisch-hall.de/ratgeber/…/dachsanierung-kosten.html: "
               "Abbruch 57 + Lattung 26 + Unterspann 14 + Falzziegel 58 = 155 EUR/m² gross "
               "(≈130 net), DE",
               "infina.at/ratgeber/dachsanierung-kosten (06.08.2026): Dach neu eindecken "
               "ca. 130 EUR/m², AT, VAT not stated"],
      # `abtransport` comes from the Altdeckung answer now: a fibre-cement
      # roof is not carted away by this job. `asbest_vor_1990` spoke of floor
      # adhesive; the fibre-cement answer says what is true of a roof.
      note_keys=["geruest_erforderlich", "witterung"],
      guided_form=GF["dach.ziegel_umdecken"],
      operations=[
          Op("abdecken", "Altdeckung abnehmen", "m2", (0.10, 0.20),
             debris_kg_per_unit=(40, 70)),
          Op("lattung", "Konterlattung und Lattung", "m2", (0.12, 0.22),
             material_per_unit=(6, 12)),
          Op("unterspann", "Unterspannbahn", "m2", (0.05, 0.10),
             material_per_unit=(2.50, 5.00)),
          Op("eindecken", "Neu eindecken", "m2", (0.28, 0.50),
             material_per_unit=(22, 45), waste_factor=0.06),
          # geb-12: First, Grat and Ortgang are lfm items that every roofer
          # prices and the job had none of. The form has one quantity, so
          # they are carried per m² of roof (a gable roof of 165 m² has
          # roughly 25-35 m of ridge and verge). Reasoned, not sourced; it
          # closes part of the gap to the BKI net mean of 130 EUR/m².
          Op("first_ortgang", "First, Grat und Ortgang (anteilig je m²)", "m2",
             (0.04, 0.08), material_per_unit=(3, 6)),
      ]),
    J(key="dach.rinne", trade="dach", group="Dacharbeiten",
      segment="Spengler / Klempner", label_de="Dachrinne erneuern", unit="lfm",
      setup_hours=(1.5, 3.0), typical_size=(10, 40),
      # Review band (jobs.md §2): BKI net ≈113 + 14 Abbruch per m of gutter;
      # infina ≈120 EUR/lfm incl. Montage.
      market_band_at=(70, 140), market_band_de=(75, 150), confidence="medium",
      sources=["BKI Q3/2026 via schwaebisch-hall.de: Entwässerung horizontal 135, vertikal "
               "125, Abbruch 17 EUR/m gross, DE",
               "infina.at/ratgeber/dachsanierung-kosten (06.08.2026): Dachrinne 10 m inkl. "
               "Montage ab ca. 1.200 EUR, AT"],
      note_keys=["geruest_erforderlich", "witterung"],
      guided_form=GF["dach.rinne"],
      operations=[
          Op("demontage", "Altrinne und Fallrohre demontieren", "lfm", (0.10, 0.20),
             debris_kg_per_unit=(2, 5)),
          Op("rinne", "Rinne mit Haken, Stutzen und Endböden", "lfm", (0.0, 0.0),
             kind="material", material_per_unit=(18, 42)),
          Op("montage", "Rinneisen setzen und montieren", "lfm", (0.35, 0.65)),
          # geb-13: the downpipe was folded into the gutter's metre price. A
          # house has about one metre of downpipe per metre of gutter (two
          # pipes of 5-7 m per 10-12 m of gutter, jobs.md §2), so it is
          # priced per metre of gutter; the pro corrects the quantity on the
          # card where it differs. Hours and material are the review's
          # proposal (0.20-0.35 h, 18-35 EUR/lfm).
          Op("fallrohr", "Fallrohr montieren (etwa 1 m je m Rinne)", "lfm",
             (0.20, 0.35), material_per_unit=(18, 35)),
      ]),
    J(key="dach.flachdach", trade="dach", group="Dacharbeiten",
      segment="Dachdecker", label_de="Flachdach sanieren (Bitumen 2-lagig)",
      unit="m2", setup_hours=(2.5, 5.0), typical_size=(50, 200),
      # The default is the complete renewal; infina: mit Dämmung ≈120 EUR/m².
      # Band per the review (REPORT 4.2): mit Dämmung 100-160 EUR/m²; nur
      # Abdichtung 45-80 is reached by the `fd_umfang` answer.
      market_band_at=(100, 160), market_band_de=(100, 160), confidence="medium",
      sources=["infina.at/ratgeber/dachsanierung-kosten (06.08.2026): Flachdach-Abdichtung "
               "ca. 60 EUR/m², mit Dämmung ca. 120 EUR/m², AT, VAT not stated"],
      # geb-06: what is removed and carted away depends on the Umfang answer;
      # its notes (`abtransport` / `rueckbau_nicht_enthalten`) come from it.
      note_keys=["gefaelle", "witterung"],
      guided_form=GF["dach.flachdach"],
      # Operations per the review's re-run (jobs.md §3, propose.py).
      operations=[
          Op("rueckbau", "Altabdichtung abtragen und entsorgen", "m2", (0.10, 0.20),
             debris_kg_per_unit=(6, 12), debris_type="baumischabfall"),
          Op("untergrund", "Untergrund vorbereiten, Voranstrich", "m2", (0.06, 0.12),
             material_per_unit=(1.5, 3.0)),
          Op("dampfsperre", "Dampfsperre", "m2", (0.04, 0.08),
             material_per_unit=(5, 9)),
          Op("daemmung", "Gefälledämmung verlegen", "m2", (0.10, 0.18),
             material_per_unit=(22, 40)),
          Op("abdichtung", "Zweilagige Abdichtung", "m2", (0.25, 0.45),
             material_per_unit=(14, 28), waste_factor=0.08),
      ]),
    # geb-07, cov-04: chimney sweeping is a regulated trade (in AT a
    # Rauchfangkehrer with Land maximum tariffs, in DE the Schornsteinfeger),
    # not roofing. It leaves the Dach picker for a hidden trade of its own,
    # priced at the Wien tariff's hourly rates with the Mindestjahrestarif as
    # its minimum (schema.py). The key stays so stored quotes still resolve.
    J(key="dach.kaminkehren", messy=False, trade="rauchfangkehrer",
      # Group and segment are the business directory's, where the sweeps
      # are filed under Dacharbeiten; only the trade (picker, rate) moves.
      group="Dacharbeiten", segment="Schornsteinfeger",
      label_de="Kaminkehrung und Messung", unit="Stk",
      setup_hours=(0.2, 0.4), typical_size=(1, 1),
      # 42watt.de "Schornsteinfeger Kosten" (22.12.2026, DE, yearly, private
      # i.e. gross): Gas-Brennwert 30-70, Öl 100-180, Kaminofen 80-150 EUR.
      market_band_at=(45, 120), market_band_de=(50, 130), band_basis="total",
      confidence="medium",
      sources=["Kehrtarif Wien 2026, LGBl. für Wien Nr. 66/2025 (ris.bka.gv.at): "
               "Mindestjahrestarif 79.77 EUR incl. USt; Meister 16.49, Geselle 12.91 EUR "
               "je ¼ h incl. USt, AT (Wien)",
               "42watt.de/magazin/schornsteinfeger-kosten (22.12.2026): Gas-Brennwert 30-70, "
               "Öl 100-180, Kaminofen 80-150 EUR/Jahr, DE"],
      note_keys=["behoerdlich_vorgeschrieben"],
      setup_label_de="Anfahrt",
      operations=[Op("kehrung", "Kehrung und Abgasmessung", "Stk", (0.4, 0.9))]),
]
