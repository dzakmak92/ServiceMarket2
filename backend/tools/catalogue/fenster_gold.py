"""Catalogue Wave E P11 (data: Fenster & Montage): new Fenster jobs.

Raffstore, Hebeschiebetür, Fensterwartung, Rollladenmotor, Garagentor-
Service, Sicherheitstür and Markisentuch, from the findings of the P11
package (fenster_tueren-02/-03/-04/-05/-08/-09/-14, market_at-02,
handwerker_klein-12). Every page below was opened by the finding's verifier;
the figure is what the page states, not what the catalogue made of it.

**Bands.** Where only one country has a page, the other country carries the
same figures and the job says so with confidence "low". A page that gives no
VAT basis says "unknown" and its figures are used as stated, like the rest of
the Fenster family.

**Answers.** The default answer costs nothing (the band is checked there).
An answer's range is derived from the same page where it states the other
variant's price, and is scoped (`material_uplift_ops` / `uplift_ops`) to the
operation it is about, so a dearer motor does not make the disposal dearer.

**Keys.** Question keys are prefixed per job, so no bare `pricing.PRICING`
entry ("groesse", "breite", "motor" ...) can attach a price by accident;
`check_keys` asserts it.
"""
from schema import JobType as J, Operation as Op, Question as Q


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


_G = dict(group="Fenster & Türen", segment="Türen- & Fensterbau")

# ── Sources (opened by the P11 verifiers, 2026-12) ───────────────────────
CI_RAFF = S("https://www.clean-invoice.com/lexikon/raffstore",
            "Raffstore je Fenster inkl. Montage: Kurbel 400–700, Motor 600–1.100, Motor mit "
            "Sensor 800–1.400, Smart-Home 900–1.500 €; größere Fenster +30–60 %; Standard 120×140 cm",
            "Stk", "2026-02-23", "unknown", "DE")
MJ_RAFF = S("https://meister-job.de/was-kosten-aussenjalousie-anbringen/",
            "Beispiel 2 m²: Material inkl. Motor ca. 800, Montage ca. 300, Elektroanschluss ca. 150, "
            "gesamt 1.250 €; je Fenster 200–1.500 €", "Stk", "2026-09-02", "unknown", "DE")
DAIBAU_RAFF = S("https://www.daibau.at/baukostenrechner/auserjalousien",
                "Außenraffstores 250–1.000 €/Stk; Raffstore komplett vormontiert inkl. Motor "
                "400–1.050 €/Stk; Raffstores inkl. Motorbedienung 350–750 €/Stk; Rollladenmotor "
                "nachrüsten 110–150 €/Stk (Montage und MwSt. nicht angegeben)",
                "Stk", "2026", "unknown", "AT")
AH_HST = S("https://www.aroundhome.de/fenster/modelle/hebeschiebetueren/",
           "2-flügelig 3.000×2.400 mm inkl. Einbau 4.100–10.500 €: Kunststoff ab 4.100, Aluminium "
           "ab 4.700, Holz ab 6.200, Holz-Alu ab 10.500; 4 m Kunststoff ab ca. 4.900; Einbau "
           "800–1.200; elektrischer Antrieb ca. 2.500 €", "Stk", "2025-08-15", "unknown", "DE")
AH_WARTUNG = S("https://www.aroundhome.de/fenster/pflege-wartung/",
               "Fensterwartung durch den Fachbetrieb 40–80 € je Fenster, alle 1–2 Jahre",
               "Stk", "2025-08-27", "unknown", "DE")
CI_FENSTERBAU = S("https://www.clean-invoice.com/fensterbau/kosten-und-kalkulation-fensterbau",
                  "Fenster einstellen 30–60 €/Element; Beschlag austauschen 50–120 €/Element; "
                  "Anfahrt 30–60 € netto", "Stk", "2026-07-14", "net", "DE")
MJ_DICHTUNG = S("https://meister-job.de/was-kosten-fensterdichtungen-erneuern/",
                "Dichtungen erneuern 80–250 € je Fenster; EPDM-Dichtung 3–10 €/lfm",
                "Stk", "2026-09-02", "unknown", "DE")
HJ_EINSTELLEN = S("https://hausjournal.net/fenster-einstellen-kosten",
                  "Fenster einstellen 10–30 € je Flügel; 4–6 Flügel je Stunde",
                  "Stk", "2022-02-18", "unknown", "DE")
CI_ROLL = S("https://www.clean-invoice.com/wissen/allgemein/rolllaeden-nachruesten-kosten",
            "Motorisierung: elektrischer Gurtwickler 100–250, Rohrmotor nachrüsten 200–500, mit "
            "Elektriker 350–700, Funksteuerung 150–300, Zeitschaltuhr 30–80 €",
            "Stk", "2026-02", "gross", "DE")
CI_GT_WARTUNG = S("https://www.clean-invoice.com/wissen/allgemein/garagentor-wartung-pflege",
                  "Wartung 80–150 €; Sicherheitsprüfung 50–100 €; Wartungsvertrag 60–100 €/Jahr; "
                  "Torsionsfedern beidseitig 250–500 € (einseitig 150–300); Zugfedern 100–200; "
                  "Antrieb tauschen 400–900; Dichtungen 100–200 €", "Stk", "2026-03-17",
                  "unknown", "DE")
GW_SICHERHEIT = S("https://www.ganz-wien.at/firmensuche/bauen-wohnen/einbruchschutz/"
                  "sicherheitstueren-wien.html",
                  "Sicherheitstür WK3 einflügelig ca. 3.000 €; Altbau-Doppelflügeltür ca. 6.000 €",
                  "Stk", "2026", "unknown", "AT")
HEROLD_SICHERHEIT = S("https://www.herold.at/blog/sicherheitstueren",
                      "Sicherheitstür WK3 im Schnitt ca. 2.500 €, WK4 bis 4.000 €",
                      "Stk", "2021-06-14", "unknown", "AT")
MJ_MARKISE = S("https://meister-job.de/was-kosten-markise-neu-bespannen/",
               "Neu bespannen 300–1.500 €; Tuch Standard 35–65 €/m², Premium 60–80 €/m²; Montage "
               "pauschal 100–150 €; Anfahrt 50–80 €; Kleinteile 10–80 €; Beispiel 5×3 m 1.180 € "
               "brutto", "Stk", "2026-09-02", "unknown", "DE")

_ANZAHL = dict(type="number", unit="Stk", affects="qty", default=1)


# fenster_tueren-03, market_at-02, bundles_upsell-10. A Vorbau-Raffstore on
# an existing window, with motor: the default is clean-invoice's "Motor
# 600–1.100" and meister-job's 1,250 example (material ~800, Montage ~300,
# Elektro ~150). daibau.at (AT) prices the product alone, "vormontiert inkl.
# Motor 400–1.050 €/Stk", without Montage: it backs the AT figure but does not
# set a band, so AT carries the German band ("low").
RAFFSTORE = J(
    key="fenster.raffstore", trade="fenster", **_G,
    label_de="Raffstore (Außenjalousie) nachrüsten, elektrisch", unit="Stk",
    setup_hours=(0.8, 1.4), typical_size=(1, 4),
    market_band_at=(600, 1400), market_band_de=(600, 1400), confidence="low",
    sources=[CI_RAFF, MJ_RAFF, DAIBAU_RAFF],
    note_keys=["aufmass_vor_fertigung", "elektro_festanschluss", "element_enthalten",
               "hoehe_hilfsmittel", "foerderung_sonnenschutz_wien", "foerderung_sonnenschutz_de"],
    guided_form=[
        Q("anzahl", "Anzahl Fenster", **_ANZAHL),
        # clean-invoice: Kurbel 400–700 / Motor 600–1.100 / Sensor 800–1.400 /
        # Smart 900–1.500. The difference of the mids put on the element.
        Q("rs_antrieb", "Bedienung", "choice", affects="variant",
          options=[("motor", "Motor mit Schalter"), ("kurbel", "Handkurbel"),
                   ("sensor", "Motor mit Wind- und Sonnensensor"),
                   ("smart", "Motor mit Smart-Home-Steuerung")],
          default="motor",
          material_uplift={"kurbel": (-0.45, -0.35), "sensor": (0.30, 0.42),
                           "smart": (0.45, 0.55)},
          material_uplift_ops={"kurbel": ["element"], "sensor": ["element"],
                               "smart": ["element"]},
          drops={"kurbel": ["elektro"]}),
        # clean-invoice: "größere Fenster +30–60 %" over the 120×140 standard.
        Q("rs_groesse", "Fenstergröße", "choice", affects="variant",
          options=[("standard", "Bis etwa 120 × 140 cm"),
                   ("gross", "Größer, z. B. Terrassentür")],
          default="standard",
          material_uplift={"gross": (0.30, 0.60)},
          material_uplift_ops={"gross": ["element"]}),
        # Holz audit: a fixing through insulation needs its own consoles.
        Q("rs_grund", "Befestigungsgrund", "choice", affects="note",
          options=[("massiv", "Massivwand oder Fensterrahmen"),
                   ("wdvs", "Wand mit Wärmedämmung")],
          default="massiv", note_if={"wdvs": "wdvs_konsolen"}),
    ],
    operations=[
        Op("element", "Raffstore mit Kasten, Führungsschienen und Motor", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(550, 850)),
        # meister-job: Montage ca. 300 € for the 2 m² example.
        Op("montage", "Konsolen und Führungsschienen setzen, Behang montieren", "Stk",
           (2.4, 3.4), material_per_unit=(15, 35)),
        # meister-job: Elektroanschluss ca. 150 € (to an existing supply).
        Op("elektro", "Motor anschließen und Endlagen einstellen", "Stk", (0.8, 1.2)),
    ],
)

# fenster_tueren-02. aroundhome's 2-flügelig 3,000×2,400 mm figure is the
# default (Kunststoff "ab 4.100" incl. Einbau 800–1.200). The material
# answers carry the page's "ab" figures less the Einbau mid (1,000) over the
# element mid (3,100): Alu 3,700 (+0.19), Holz 5,200 (+0.68), Holz-Alu 9,500
# (+2.06); the 4 m door 3,900 (+0.26). No Austrian page: AT "low".
HEBESCHIEBETUER = J(
    key="fenster.hebeschiebetuer", trade="fenster", **_G,
    label_de="Hebeschiebetür einbauen (2-flügelig, inkl. Element)", unit="Stk",
    setup_hours=(1.0, 2.0), typical_size=(1, 1), band_basis="total",
    market_band_at=(4100, 10500), market_band_de=(4100, 10500), confidence="low",
    sources=[AH_HST],
    note_keys=["aufmass_vor_fertigung", "element_enthalten", "laibung_extra"],
    guided_form=[
        Q("hs_material", "Rahmenmaterial", "choice", affects="variant",
          options=[("kunststoff", "Kunststoff"), ("alu", "Aluminium"), ("holz", "Holz"),
                   ("holz_alu", "Holz-Aluminium")],
          default="kunststoff",
          material_uplift={"alu": (0.17, 0.21), "holz": (0.64, 0.72),
                           "holz_alu": (2.00, 2.12)},
          material_uplift_ops={"alu": ["element"], "holz": ["element"],
                               "holz_alu": ["element"]}),
        Q("hs_breite", "Breite der Tür", "choice", affects="variant",
          options=[("bis_3m", "Bis 3 m"), ("bis_4m", "Bis 4 m")],
          default="bis_3m",
          material_uplift={"bis_4m": (0.24, 0.28)},
          material_uplift_ops={"bis_4m": ["element"]}),
        # aroundhome: "elektrischer Antrieb ca. 2.500 €".
        Q("hs_antrieb", "Elektrischer Antrieb", "bool", affects="variant",
          default=False, adds={True: ["antrieb"]},
          note_if={True: "elektro_festanschluss"}),
        Q("hs_alttuer", "Alte Terrassentür ausbauen und entsorgen", "bool", affects="variant",
          default=True, drops={False: ["ausbau", "entsorgung"]},
          note_if={True: "altbauteil_entsorgung"}),
    ],
    operations=[
        Op("ausbau", "Alte Terrassentür ausbauen", "Stk", (2.0, 3.0),
           # Holz audit: no tonnage here, `entsorgung` is the disposal.
           debris_kg_per_unit=(0, 0)),
        Op("entsorgung", "Entsorgung Alttür", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(30, 60)),
        Op("element", "Hebeschiebetür Kunststoff, 2-flügelig, 3-fach verglast", "Stk",
           (0.0, 0.0), kind="material", material_per_unit=(2700, 3500)),
        # Einbau 800–1.200 € on the page: two fitters most of a day.
        Op("einbau", "Setzen, Schwelle einbauen, abdichten (RAL), einstellen", "Stk",
           (11.0, 15.0), material_per_unit=(60, 120)),
        Op("antrieb", "Elektrischer Antrieb", "Stk", (1.5, 2.5),
           material_per_unit=(2300, 2700), optional=True),
    ],
)

# fenster_tueren-05 and handwerker_klein-12 (one job, not a montage twin).
# clean-invoice "Fenster einstellen 30–60 €/Element", aroundhome "40–80 €
# je Fenster". The PDF price list in the finding names no company or
# country, so it was not used. No Austrian page: AT "low".
WARTUNG = J(
    key="fenster.wartung", trade="fenster", **_G,
    label_de="Fenster warten und einstellen (Fensterservice)", unit="Stk",
    messy=False, setup_hours=(0.5, 0.8), typical_size=(4, 12),
    market_band_at=(30, 80), market_band_de=(30, 80), confidence="low",
    sources=[CI_FENSTERBAU, AH_WARTUNG, HJ_EINSTELLEN, MJ_DICHTUNG],
    guided_form=[
        Q("anzahl", "Anzahl Fenster und Fenstertüren", **dict(_ANZAHL, default=8)),
        # meister-job: Dichtungen erneuern 80–250 € je Fenster.
        # Holz audit: a number. "Yes" used to put new seals on every window.
        Q("fw_dichtung", "Fenster mit neuen Dichtungen", "number", unit="Stk",
          affects="variant", default=0),
        # clean-invoice: Beschlag austauschen 50–120 €/Element.
        Q("fw_beschlag", "Fenster mit neuen Beschlagteilen (z. B. Griff, Schere, Ecklager)",
          "number", unit="Stk", affects="variant", default=0),
    ],
    operations=[
        # hausjournal: 4–6 Flügel/h for the adjustment alone; with checking,
        # cleaning and lubricating the hardware about half an hour a window.
        Op("wartung", "Beschläge prüfen, schmieren und einstellen", "Stk", (0.4, 0.6),
           material_per_unit=(2, 5)),
        Op("dichtung", "Dichtungen tauschen", "Stk", (0.8, 1.5),
           material_per_unit=(15, 50), qty_from="fw_dichtung"),
        Op("beschlag", "Beschlagteile tauschen", "Stk", (0.5, 0.8),
           material_per_unit=(25, 60), qty_from="fw_beschlag"),
    ],
)

# fenster_tueren-08. clean-invoice "Rohrmotor nachrüsten 200–500 €" to an
# existing supply at the window; daibau.at (AT) "Rollladenmotor nachrüsten
# 110–150 €/Stk" without Montage backs the AT figure, not the band ("low").
ROLLLADEN_MOTOR = J(
    key="fenster.rollladen_motorisieren", trade="fenster", **_G,
    label_de="Rollladen auf Motor umrüsten", unit="Stk",
    messy=False, setup_hours=(0.5, 0.8), typical_size=(1, 4),
    # Holz audit: the page says "Inkl. MwSt.", so 200-500 is 168-420 net.
    market_band_at=(167, 417), market_band_de=(168, 420), confidence="low",
    sources=[CI_ROLL, DAIBAU_RAFF],
    note_keys=["elektro_festanschluss"],
    guided_form=[
        Q("anzahl", "Anzahl Rollläden", **_ANZAHL),
        # clean-invoice: Gurtwickler elektrisch 100–250 against Rohrmotor
        # 200–500: about half, in the part and in the time.
        Q("rm_art", "Umrüstung", "choice", affects="variant",
          options=[("rohrmotor", "Rohrmotor in der Welle"),
                   ("gurtwickler", "Elektrischer Gurtwickler")],
          default="rohrmotor",
          op_labels={"gurtwickler": {"motor": "Elektrischer Gurtwickler",
                                     "montage": "Gurtwickler tauschen und einstellen"}},
          material_uplift={"gurtwickler": (-0.50, -0.30)},
          material_uplift_ops={"gurtwickler": ["motor"]},
          uplift={"gurtwickler": (-0.60, -0.45)},
          uplift_ops={"gurtwickler": ["montage"]}),
        # clean-invoice: Funksteuerung 150–300, Zeitschaltuhr 30–80 €.
        Q("rm_steuerung", "Steuerung", "choice", affects="variant",
          options=[("schalter", "Schalter"), ("funk", "Funk mit Handsender"),
                   ("zeitschaltuhr", "Zeitschaltuhr")],
          default="schalter",
          adds={"funk": ["funk"], "zeitschaltuhr": ["zeitschaltuhr"]}),
        # clean-invoice: "mit Elektriker 350–700 €" — a new supply is the
        # electrician's work, not priced here.
        Q("rm_strom", "Steckdose oder Stromanschluss am Fenster vorhanden", "bool",
          affects="note", default=True, note_if={False: "neue_zuleitung_noetig"}),
    ],
    operations=[
        Op("motor", "Rohrmotor mit Adapter und Lager", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(120, 220)),
        Op("montage", "Kasten öffnen, Motor einbauen, Endlagen einstellen", "Stk", (1.5, 2.5),
           material_per_unit=(5, 15)),
        Op("funk", "Funkempfänger und Handsender", "Stk", (0.3, 0.5),
           material_per_unit=(100, 200), optional=True),
        Op("zeitschaltuhr", "Zeitschaltuhr", "Stk", (0.2, 0.4),
           material_per_unit=(25, 60), optional=True),
    ],
)

# fenster_tueren-09. clean-invoice Wartung 80–150 €. The Wave D
# garagentor.tausch Demontage (1.8–3.0 h) was rechecked against this
# finding's "Demontage 30–60 min": the Wave D page prices "Demontage altes
# Tor 100–250 € netto", which 1.8–3.0 h at the Fenster rate matches, so the
# hours stay (the shorter figure is for the leaf without the frame).
GARAGENTOR_SERVICE = J(
    key="garagentor.service", trade="fenster", **_G,
    label_de="Garagentor warten und einstellen", unit="Stk",
    messy=False, setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    market_band_at=(80, 150), market_band_de=(80, 150), confidence="low",
    sources=[CI_GT_WARTUNG],
    guided_form=[
        Q("gs_pruefung", "Sicherheitsprüfung mit Protokoll", "bool", affects="variant",
          default=False, adds={True: ["pruefung"]}),
        Q("gs_reparatur", "Bekannter Mangel", "choice", affects="variant",
          options=[("keiner", "Kein bekannter Mangel"),
                   ("federn", "Feder gebrochen (Torsionsfedern tauschen)"),
                   ("dichtungen", "Dichtungen undicht"),
                   ("antrieb", "Antrieb defekt (tauschen)")],
          default="keiner",
          adds={"federn": ["federn"], "dichtungen": ["dichtungen"], "antrieb": ["antrieb"]}),
    ],
    operations=[
        Op("wartung", "Tor prüfen, schmieren, Federspannung und Antrieb einstellen", "Stk",
           (1.0, 1.4), material_per_unit=(10, 20)),
        Op("pruefung", "Sicherheitsprüfung und Prüfprotokoll", "Stk", (0.8, 1.2),
           optional=True),
        # Torsionsfedern beidseitig 250–500 €.
        Op("federn", "Torsionsfedern beidseitig tauschen", "Stk", (1.5, 2.5),
           material_per_unit=(120, 220), optional=True),
        # Dichtungen 100–200 €.
        Op("dichtungen", "Dichtungen tauschen", "Stk", (0.8, 1.2),
           material_per_unit=(50, 100), optional=True),
        # Antrieb tauschen 400–900 €.
        Op("antrieb", "Antrieb tauschen und einlernen", "Stk", (1.5, 2.5),
           material_per_unit=(300, 600), optional=True),
    ],
)

# fenster_tueren-04. Austrian pages only (ganz-wien ~3,000 WK3, herold Ø
# ~2,500 WK3, WK4 up to 4,000); DE carries the same figures. "low" in both.
# Holz audit: no Förderung note any more. LGBl. für Wien 56/2025 took the
# security door out of § 18 SanDekVO from 1 January 2026.
SICHERHEITSTUER = J(
    key="fenster.sicherheitstuer", trade="fenster", **_G,
    label_de="Sicherheitstür einbauen (Wohnungseingangstür, WK3)", unit="Stk",
    setup_hours=(0.6, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=(2500, 3000), market_band_de=(2500, 3000), confidence="low",
    sources=[GW_SICHERHEIT, HEROLD_SICHERHEIT],
    note_keys=["aufmass_vor_fertigung", "element_enthalten", "altbauteil_entsorgung"],
    guided_form=[
        # herold: WK3 Ø 2,500, WK4 up to 4,000.
        Q("st_klasse", "Widerstandsklasse", "choice", affects="variant",
          options=[("wk3", "WK3 / RC3"), ("wk4", "WK4 / RC4")],
          default="wk3",
          material_uplift={"wk4": (0.35, 0.60)},
          material_uplift_ops={"wk4": ["tuer"]}),
        # ganz-wien: Altbau-Doppelflügeltür ca. 6,000 against ca. 3,000.
        Q("st_altbau", "Zweiflügelige Altbautür", "bool", affects="variant",
          default=False,
          material_uplift={True: (1.30, 1.70)},
          material_uplift_ops={True: ["tuer"]},
          uplift={True: (0.40, 0.80)},
          uplift_ops={True: ["einbau"]}),
    ],
    operations=[
        Op("ausbau", "Alte Tür samt Zarge ausbauen", "Stk", (1.5, 2.5),
           # Holz audit: no tonnage here, `entsorgung` is the disposal.
           debris_kg_per_unit=(0, 0)),
        Op("entsorgung", "Entsorgung Alttür", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(20, 40)),
        Op("tuer", "Sicherheitstür WK3 mit Stahlzarge, Beschlag und Zylinder", "Stk",
           (0.0, 0.0), kind="material", material_per_unit=(1900, 2300)),
        Op("einbau", "Zarge verankern, Tür einhängen, einstellen", "Stk", (3.5, 5.0),
           material_per_unit=(30, 60)),
    ],
)

# fenster_tueren-14. meister-job: Tuch 35–65 €/m², Montage pauschal 100–150,
# Anfahrt 50–80. The default is a 4–5 m awning, about 12 m² of cloth.
MARKISE_BESPANNEN = J(
    key="fenster.markise_bespannen", trade="fenster", **_G,
    label_de="Markise neu bespannen (Tuch tauschen)", unit="Stk",
    messy=False, setup_hours=(0.8, 1.2), typical_size=(1, 1), band_basis="total",
    market_band_at=(300, 1500), market_band_de=(300, 1500), confidence="low",
    sources=[MJ_MARKISE],
    guided_form=[
        Q("mb_groesse", "Breite der Markise", "choice", affects="variant",
          options=[("klein", "Bis 3 m"), ("mittel", "3 bis 5 m"), ("gross", "Über 5 m")],
          default="mittel",
          material_uplift={"klein": (-0.50, -0.40), "gross": (0.40, 0.60)},
          material_uplift_ops={"klein": ["tuch"], "gross": ["tuch"]}),
        # meister-job: Premium 60–80 against Standard 35–65 €/m².
        Q("mb_tuch", "Tuchqualität", "choice", affects="variant",
          options=[("standard", "Standard (Acryl)"), ("premium", "Premium")],
          default="standard",
          material_uplift={"premium": (0.25, 0.55)},
          material_uplift_ops={"premium": ["tuch"]}),
    ],
    operations=[
        Op("tuch", "Markisentuch nach Maß (ca. 12 m²)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(420, 780)),
        Op("montage", "Altes Tuch abnehmen, neues Tuch einziehen, einstellen", "Stk",
           (1.6, 2.4), material_per_unit=(10, 40)),
    ],
)

JOBS = [RAFFSTORE, HEBESCHIEBETUER, WARTUNG, ROLLLADEN_MOTOR, GARAGENTOR_SERVICE,
        SICHERHEITSTUER, MARKISE_BESPANNEN]

# Holz audit: outside blinds are fitted from a ladder, like the awning; a
# garage door stands at ground level.
AXES = {"fenster.raffstore": ("umfeld", "hoehe"),
        "fenster.markise_bespannen": ("umfeld", "hoehe"),
        "garagentor.service": ("gebaeude", "none")}


# ── The existing Fenster and door jobs (fenster_tueren-01/-12/-16) ───────
#
# P03 gave answers a scope (`material_uplift_ops`); these are the Fenster
# family's. An answer about the window, the pane, the door or the gate is
# about that product line: "Aluminium" no longer makes the Entsorgung or the
# fixing material 1.7x dearer. Only the answer ranges already set move; the
# default answer carries none, so no default price moves.
SCOPES = {
    "fenster.tausch": {"groesse": ["element", "fensterbank"], "rahmen": ["element"],
                       "verglasung": ["element"], "kastenfenster": ["element"]},
    "glaser.scheibe": {"glasart": ["scheibe"], "groesse": ["scheibe"]},
    "haustuer.tausch": {"ht_material": ["tuer"]},
    "garagentor.tausch": {"gt_bauart": ["tor"]},
    "dachfenster.einbau": {"df_groesse": ["fenster"]},
    "tischler.innentuer": {"ti_ausfuehrung": ["tuerblatt"], "ti_mass": ["tuerblatt"]},
    "montage.innentuer": {"zarge": ["einbau"], "mass": ["einbau"], "beschlag": ["einbau"]},
}

# New answers on existing questions, from pages the verifiers opened.
#  · tischler.innentuer (fenster_tueren-12), clean-invoice "Tür einbauen"
#    (2026-12, inkl. MwSt.), Material: CPL 120–250, Massiv 350–800, Glas ESG
#    300–700, Schallschutz 350–900 €. The difference of the mids over the
#    CPL mid (185 gross, 155 net) put on the material mid (267 net, Holz
#    audit): Massiv +1.23, Glas +0.99, Schallschutz +1.38, each ±0.1.
#  · glaser.scheibe (fenster_tueren-16), trustlocal Glaser (2026-09-02):
#    VSG 55–320 €/m² against 2-fach Isolierglas 95–140 €/m² (mids 187.5 and
#    117.5): +0.60, ±0.2 for the page's wide range.
CI_TUER = S("https://www.clean-invoice.com/wissen/allgemein/tuer-einbauen-kosten",
            "Innentür Material: CPL 120–250, Massivholz 350–800, Glas (ESG) 300–700, "
            "Schallschutz 350–900 € (inkl. MwSt.)", "Stk", "2026-12", "gross", "DE")
TL_VSG = S("https://trustlocal.de/kosten/glaser-kosten/",
           "Verbundsicherheitsglas (VSG) 55–320 €/m²; 2-fach Isolierglas 95–140 €/m²",
           "m²", "2026-09-02", "net", "DE")
EXTRA_OPTIONS = {
    ("tischler.innentuer", "ti_ausfuehrung"): (
        [("massiv", "Massivholz"), ("glas", "Ganzglastür (ESG)"),
         ("schall", "Schallschutztür")],
        {"massiv": (1.13, 1.33), "glas": (0.89, 1.09), "schall": (1.28, 1.48)},
        CI_TUER),
    ("glaser.scheibe", "glasart"): (
        [("vsg_isolier", "Isolierglas mit Verbundsicherheitsglas (VSG)"),
         # Holz audit: clean-invoice Einfachverglasung 25–40 €/m² plus the
         # same 35 € Zuschnitt: 65–83 € against 150–210 for 1.2 m².
         ("einfach", "Einfachglas (altes Fenster oder Kastenfenster)")],
        {"vsg_isolier": (0.40, 0.80), "einfach": (-0.62, -0.52)},
        TL_VSG),
}


# Holz audit: the same for labour. A large pane takes longer to take out and
# to set; the drive and the emergency boarding do not.
LABOUR_SCOPES = {"glaser.scheibe": {"groesse": ["ausbau", "einbau"]}}


def apply_existing(jobs) -> None:
    """Scopes and new answers on the existing jobs above. After
    `pricing.apply`, which writes the answer ranges these scope."""
    by = {j.key: j for j in jobs}
    for (key, qkey), (options, mat, src) in EXTRA_OPTIONS.items():
        q = next(x for x in by[key].guided_form if x.key == qkey)
        have = {v for v, _ in q.options}
        assert not have & {v for v, _ in options}, (key, qkey)
        q.options = list(q.options) + list(options)
        q.material_uplift = {**q.material_uplift, **mat}
        by[key].sources = list(by[key].sources) + [src]
    for key, table in SCOPES.items():
        ops = {o.key for o in by[key].operations}
        for qkey, scope in table.items():
            q = next(x for x in by[key].guided_form if x.key == qkey)
            assert q.material_uplift and set(scope) <= ops, (key, qkey)
            q.material_uplift_ops = {a: list(scope) for a in q.material_uplift}
    for key, table in LABOUR_SCOPES.items():
        ops = {o.key for o in by[key].operations}
        for qkey, scope in table.items():
            q = next(x for x in by[key].guided_form if x.key == qkey)
            assert q.uplift and set(scope) <= ops, (key, qkey)
            q.uplift_ops = {a: list(scope) for a in q.uplift}
