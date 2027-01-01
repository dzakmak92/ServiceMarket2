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
# market sources (`sources.py`) and given guided forms. Gross figures are converted at
# 20 % (AT) / 19 % (DE); a source that does not state its VAT is treated as
# gross, which is the conservative reading for a consumer guide. What each
# answer costs, and where that comes from, is in `pricing.py` under
# "Fenster & Glaser".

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
      confidence="medium",
      # Holz audit: "Laibungen ... enthalten" stands on the line that does it.
      note_keys=["aufmass_vor_fertigung", "altbauteil_entsorgung", "element_enthalten"],
      operations=[
          Op("ausbau", "Altfenster ausbauen", "Stk", (0.6, 1.2),
             debris_kg_per_unit=(35, 70)),
          Op("element", "Fensterelement (3-fach verglast)", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(250, 550)),
          Op("einbau", "Einbau, Befestigung, Abdichtung (RAL)", "Stk", (1.8, 3.0),
             material_per_unit=(30, 60)),
          Op("laibung", "Laibungen nacharbeiten", "Stk", (0.5, 1.2),
             material_per_unit=(10, 30), tier_min="standard",
             note_keys=["laibung_nacharbeit"]),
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
      confidence="medium",
      note_keys=["aufmass_vor_fertigung", "element_enthalten", "hoehe_hilfsmittel",
                 "foerderung_sonnenschutz_wien"],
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
          # Holz audit: a fixing through insulation needs its own consoles.
          Q("ro_grund", "Befestigungsgrund", "choice", affects="note",
            options=[("massiv", "Massivwand oder Fensterrahmen"),
                     ("wdvs", "Wand mit Wärmedämmung")],
            default="massiv", note_if={"wdvs": "wdvs_konsolen"}),
      ]),
    # Market fit (mon-13 for the montage twin): only the hours change, to two
    # fitters at 2-3 h each, the review's "floor of 2 × 2 h".
    J(key="fenster.markise", trade="fenster", group="Fenster & Türen",
      segment="Sonnenschutz & Markisen",
      label_de="Gelenkarmmarkise liefern und montieren",
      unit="Stk", setup_hours=(1.0, 1.8), typical_size=(1, 2),
      market_band_at=(1400, 3800), market_band_de=(1500, 4000), band_basis="total",
      confidence="low",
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
            default="massiv", note_if={"wdvs": "wdvs_konsolen"}),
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
      confidence="medium",
      note_keys=["aufmass_vor_fertigung", "altbauteil_entsorgung"],
      operations=[
          # Holz audit: a pane is made to measure, so the night call-out
          # closes the opening and the pane goes in on a working day
          # (trustlocal: "zunächst eine provisorische Notverglasung"). Hours
          # and the board are estimates; the pattern is sanitaer.rohrbruch's.
          Op("notverglasung", "Öffnung sichern (Notverglasung)", "Stk", (0.5, 1.0),
             material_per_unit=(15, 40), only_if="notdienst",
             note_keys=["scheibe_werktag"]),
          Op("zweite_anfahrt", "Zweite Anfahrt zum Einbau der Scheibe (Werktag)", "psch",
             (0.5, 0.8), only_if="notdienst", weekday_rate=True, uplift_exempt=True,
             qty_from="once"),
          Op("ausbau", "Altglas ausbauen", "Stk", (0.3, 0.6),
             debris_kg_per_unit=(18, 40), weekday_rate=True),
          Op("scheibe", "Isolierglas nach Maß inkl. Zuschnitt", "Stk", (0.0, 0.0),
             kind="material", material_per_unit=(150, 210)),
          Op("einbau", "Verglasen und verklotzen", "Stk", (0.6, 1.0), weekday_rate=True),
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
      segment="Dachdecker", label_de="Dach umdecken (inkl. Lattung)",
      unit="m2", setup_hours=(3.0, 6.0), typical_size=(80, 250),
      # Review band (jobs.md §1) around the BKI net mean of 130.
      market_band_at=(90, 160), market_band_de=(95, 170), confidence="medium",
      # `abtransport` comes from the Altdeckung answer now: a fibre-cement
      # roof is not carted away by this job. `asbest_vor_1990` spoke of floor
      # adhesive; the fibre-cement answer says what is true of a roof.
      note_keys=["geruest_erforderlich", "witterung"],
      guided_form=GF["dach.ziegel_umdecken"],
      operations=[
          Op("abdecken", "Altdeckung abnehmen", "m2", (0.10, 0.20),
             debris_kg_per_unit=(40, 70)),
          # Roof audit: the old battens come off and go to the wood recycler
          # (5-8 kg/m²; hours are an estimate fitted to 6-12 EUR/m²).
          Op("lattung_alt", "Alte Lattung abnehmen und entsorgen", "m2", (0.08, 0.13),
             debris_kg_per_unit=(5, 8), debris_type="altholz"),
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
          Op("fz_abdecken", "Asbestfreie Faserzementplatten abnehmen", "m2", (0.10, 0.20),
             debris_kg_per_unit=(15, 20), optional=True),
          # bauprofessor.de Dachschalung 24 mm: 0.25 h/m², 37.65-41.66 EUR/m²
          # net; the sealed membrane instead of the plain one is an estimate.
          Op("unterdach", "Vollschalung mit Unterdeckbahn (Unterdach)", "m2", (0.20, 0.30),
             material_per_unit=(14, 24), waste_factor=0.05, optional=True),
      ]),
    J(key="dach.rinne", trade="dach", group="Dacharbeiten",
      segment="Spengler / Klempner", label_de="Dachrinne erneuern", unit="lfm",
      setup_hours=(1.5, 3.0), typical_size=(10, 40),
      # Review band (jobs.md §2): BKI net ≈113 + 14 Abbruch per m of gutter;
      # infina ≈120 EUR/lfm incl. Montage.
      # DE top: BKI gutter 135 + removal 17 + 0.6 m downpipe at 142, gross =
      # 199 net. The DE hours are 20 % up towards the BKI; clean-invoice
      # (25-45 EUR/lfm zinc gutter) pulls the other way, so not further.
      market_band_at=(70, 140), market_band_de=(75, 199), confidence="medium",
      hours_factor={"DE": 1.2},
      note_keys=["geruest_erforderlich", "witterung"],
      guided_form=GF["dach.rinne"],
      operations=[
          Op("demontage", "Altrinne und Fallrohre demontieren", "lfm", (0.10, 0.20),
             debris_kg_per_unit=(2, 5)),
          Op("rinne", "Rinne mit Haken, Stutzen und Endböden", "lfm", (0.0, 0.0),
             kind="material", material_per_unit=(18, 42)),
          Op("montage", "Rinneisen setzen und montieren", "lfm", (0.35, 0.65)),
          # geb-13: the downpipe was folded into the gutter's metre price. Roof
          # audit: its metres are asked (default 15 m for 25 m of gutter;
          # clean-invoice's example has 20 m for 30 m). Hours and material are the review's
          # proposal (0.20-0.35 h, 18-35 EUR/lfm).
          Op("fallrohr", "Fallrohr montieren", "lfm",
             (0.20, 0.35), material_per_unit=(18, 35), qty_from="ri_fallrohr_lfm"),
          Op("standrohr", "Standrohr erneuern und anschließen", "Stk", (1.0, 2.0),
             material_per_unit=(25, 60), qty_from="ri_standrohre"),
      ]),
    J(key="dach.flachdach", trade="dach", group="Dacharbeiten",
      segment="Dachdecker", label_de="Flachdach sanieren (dämmen und abdichten)",
      unit="m2", setup_hours=(2.5, 5.0), typical_size=(50, 200),
      # The default is the complete renewal; infina: mit Dämmung ≈120 EUR/m².
      # Band per the review (REPORT 4.2): mit Dämmung 100-160 EUR/m²; nur
      # Abdichtung 45-80 is reached by the `fd_umfang` answer.
      # DE: greenox-group.de (29.12.2026, VAT not stated) Vollsanierung mit
      # Rückbau 120-240, mit Dämmung 80-200, neue Abdichtung auf Bestand
      # 25-80 EUR/m²; lower ends / 1.19.
      market_band_at=(100, 160), market_band_de=(101, 240), confidence="medium",
      band_by_answer={"fd_umfang": {
          "auf_bestand": {"AT": None, "DE": (67, 200)},
          "nur_abdichtung": {"AT": None, "DE": (21, 80)}}},
      # geb-06: what is removed and carted away depends on the Umfang answer;
      # its notes (`abtransport` / `rueckbau_nicht_enthalten`) come from it.
      note_keys=["gmodg_36_flachdach", "witterung"],
      guided_form=GF["dach.flachdach"],
      # Operations per the review's re-run (jobs.md §3, propose.py).
      operations=[
          Op("rueckbau", "Altabdichtung abtragen und entsorgen", "m2", (0.10, 0.20),
             debris_kg_per_unit=(6, 12), debris_type="baumischabfall"),
          # Estimate, no page: old insulation and vapour barrier.
          Op("altdaemmung", "Altdämmung und Dampfsperre ausbauen und entsorgen", "m2",
             (0.06, 0.12), debris_kg_per_unit=(4, 8), debris_type="baumischabfall"),
          Op("untergrund", "Untergrund vorbereiten (Voranstrich bzw. Trennlage)", "m2",
             (0.06, 0.12),
             material_per_unit=(1.5, 3.0)),
          Op("dampfsperre", "Dampfsperre", "m2", (0.04, 0.08),
             material_per_unit=(5, 9)),
          Op("daemmung", "Gefälledämmung verlegen", "m2", (0.10, 0.18),
             material_per_unit=(22, 40)),
          Op("abdichtung", "Abdichtung mit Bitumenbahnen, zweilagig", "m2", (0.25, 0.45),
             material_per_unit=(14, 28), waste_factor=0.08),
          Op("gully", "Dachgully oder Notüberlauf erneuern", "Stk", (1.0, 2.0),
             material_per_unit=(35, 120), qty_from="fd_gullys"),
          Op("attika", "Attika-Abdeckung aus Blech erneuern", "lfm", (0.20, 0.35),
             material_per_unit=(8, 20), qty_from="fd_attika_lfm"),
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
      # Heizung audit: one price for every appliance, and Austria priced by
      # the hour although each Land sets a maximum tariff. This is the German
      # yearly job now; Austria has `rauchfangkehrer.kehrung_tarif` (the key
      # still resolves for stored quotes there). Per year, VAT not stated, so
      # the lower end / 1.19: meister-job (1.1.2027) gas 60-100, oil 90-150,
      # wood or pellets 150-250; 42watt (22.12.2026) gas 30-70 condensing, 60-120
      # older, single visit 50-100, oil 100-180, stove 80-150, pellets 150-250.
      market_band_at=None, market_band_de=(50, 100), band_basis="total",
      confidence="medium",
      band_by_answer={"ke_feuerstaette": {
          "oel": {"AT": None, "DE": (76, 180)},
          "ofen": {"AT": None, "DE": (67, 150)},
          "holzkessel": {"AT": None, "DE": (126, 250)}}},
      guided_form=[
          Q("ke_feuerstaette", "Feuerstätte", "choice", affects="variant",
            options=[("gas", "Gasheizung"), ("oel", "Ölheizung"),
                     ("ofen", "Kaminofen oder Kachelofen"),
                     ("holzkessel", "Pellet- oder Holzkessel")],
            default="gas", adds={"oel": ["messung_oel"], "ofen": ["kehrung_zwei"],
                                 "holzkessel": ["kehrung_mehr"]})],
      note_keys=["behoerdlich_vorgeschrieben"],
      setup_label_de="Anfahrt",
      # The added hours are fitted to the yearly figures (estimate).
      operations=[
          Op("kehrung", "Kehrung und Abgasmessung", "Stk", (0.4, 0.9)),
          Op("messung_oel", "Mehraufwand Ölheizung: Rußzahl, Ölderivate, Kehrung", "Stk",
             (0.7, 1.1)),
          Op("kehrung_zwei", "Weitere Kehrung im Jahr", "Stk", (0.5, 0.7)),
          Op("kehrung_mehr", "Weitere Kehrungen und Messung am Holzkessel im Jahr", "Stk",
             (1.7, 2.2))]),
]
