"""Wave E P12-data-dach-bau: Dämmung, Keller, Putz, Beton, Abbruch, Asbest,
Steinmetz and the Energieberatung.

New jobs (dach_fassade-04/05, innenausbau-01/03/04/06/07/08/14/18/19,
market_at-05/06/14, market_de-07/14/20, the critic's Kerndämmung and
Asbest jobs) and options on the Maurer and Trockenbau jobs that exist
(innenausbau-09/10).

The conventions are those of `dach_gold.py`: every source was opened by this
package or by the finding's verifier; "gross" pages are converted to net
(`dach_gold.G`); hours are the sourced price over the job's mid rate and
the default condition uplift (1.185 where the job has one; a job without a
condition axis has the same uplift folded into its hours by
`axes.fold_none_axis_uplift`, so the arithmetic is the same); a split
between labour and material that the page does not give is reasoned and
says so. Where no Austrian page was opened the Austrian band is empty.

Rates at the default answers (mid rate x 1.185): Trockenbau AT/DE 59.25;
Maurer AT 63.40, DE 63.99; Abriss AT 53.33, DE 55.10; Gutachter (no axis,
folded) AT 142.20, DE 168.27.

Not built here, with the reason:
  · abriss.gebaeude for a whole house per m³ umbauter Raum (meister-job
    50-120 €/m³): a house is a site-visit job whose price is the disposal
    split by Fraktion; the job below is the garage or outbuilding the page
    prices as a lump sum, which is also what customers search for (DE
    "garage abreißen kosten" 140).
  · trockenbau.dachschraege as its own job (innenausbau-07): the Dachschräge
    is `daemmung.zwischensparren`, which prices the insulation, the
    Dampfbremse and the lining as one m², with an Einblas answer.
  · abriss.estrich Dämmung entfernen, abriss.nichttragende_wand
    Putzstreifen, maurer.wand_mauern Steinart/Türöffnungen
    (innenausbau-12/13/20): no page prices them; the finding's figures are
    assumptions.
"""
from dach_gold import G
from schema import JobType as J, Operation as Op, Question as Q


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


# ── Sources ──────────────────────────────────────────────────────────────

W42_OGD = S("https://42watt.de/magazin/oberste-geschossdecke-daemmen",
            "nicht begehbar 20–35 €/m², Zellulose lose ca. 28; begehbar mit Platten 40–80, "
            "Leiterträger und Zellulose ca. 68; Einblasdämmung Holzbalkendecke 25–50 €/m²; "
            "gedämmte Bodentreppe 300–600 €; Material in Eigenleistung 16–46 €/m²; § 35 GModG",
            "m²", "2026-12", "unknown", "DE")
CO2_OGD = S("https://www.co2online.de/modernisieren-und-bauen/daemmung/daemmung-der-obersten-geschossdecke/",
            "nicht begehbar 20–35, begehbar 40–80, Einblasdämmung 25–50 €/m²",
            "m²", "2025-09-04", "unknown", "DE")
DAIBAU_OGD = S("https://www.daibau.at/baukostenrechner/daemmung_von_dachboeden",
               "Dämmung von Dachböden 40–60 €/m²; EPS 75 mm 30–40, 100 mm 35–45, 150 mm 40–50, "
               "250 mm 50–65 €/m²; Dampfbremse 2–3 €/m²; Mineralwolle 30 cm mit Dampfsperre "
               "40–60 €/m²; Zellulose 60–100 €/m³; Beispiel Wien 100 m² begehbar 4.500–7.500 €",
               "m²", "2026", "unknown", "AT")
MJ_EINBLAS = S("https://meister-job.de/was-kosten-einblasdaemmung/",
               "inkl. MwSt.: Kerndämmung zweischaliges Mauerwerk 28–30 €/m²; oberste Geschossdecke "
               "nicht begehbar 35–37; Dachschräge Dämmsack 35–55; Kellerdecke (Kappendecke) 45; "
               "Sparrendämmung inkl. Platten 60 €/m²; Einrichtung, Anfahrt, Maschine 300–400 € "
               "pauschal; Gerüst zusätzlich 500–1.500 €; Beispiel 140 m² à 30 + 350 = 4.550 € brutto",
               "m²", "2026-09-02", "gross", "DE")
ADAC_KD = S("https://www.adac.de/rund-ums-haus/energie/spartipps/kellerdeckendaemmung/",
            "Fachbetrieb 40–100 €/m²; Material 10–50, Befestigung 5–10, Lohn 20–40 €/m²; "
            "EPS 10–20, XPS 15–25, Mineralwolle 15–35, PUR 30–50, Holzfaser/Kork 30–50 €/m²",
            "m²", "2026-03-25", "unknown", "DE")
W42_ZWISCHEN = S("https://42watt.de/magazin/zwischensparrendaemmung",
                 "Zwischensparrendämmung 60–120 €/m² inkl. Dampfbremse und Innenverkleidung; "
                 "Material Mineralwolle 15–35, Holzfaser 25–45 €/m²; Aufdopplung +30–80 €/m²",
                 "m²", "2026-12-22", "unknown", "DE")
DAIBAU_DACH = S("https://www.daibau.at/baukostenrechner/dachdecker",
                "Dachschrägen dämmen 95–145 €/m²; Mineralwolle Dachgeschoss 21–60 €/m²",
                "m²", "2026-03-12", "unknown", "AT")
SH_DACHAUSBAU = S("https://www.schwaebisch-hall.de/ratgeber/sanieren-und-modernisieren/dach/dachausbau.html",
                  "BKI: Dachschräge Gipskarton einlagig ca. 107 €/m², mit Dämmung ca. 143 €/m² "
                  "(inkl. MwSt.)", "m²", "2026", "gross", "DE")
SH_KELLER = S("https://www.schwaebisch-hall.de/ratgeber/sanieren-und-modernisieren/keller/kellersanierung.html",
              "BKI netto: Horizontalsperre Injektion 265 €/m, Bohrkern 280, Mauersäge 305; "
              "Außenabdichtung Bitumen-Dickbeschichtung mit Dämmung und Noppenbahn 190 €/m², "
              "Bahnen 210, Dichtschlämme 195; Drainage 110 €/m; Sanierputz 85–115 €/m²",
              "m / m²", "2026", "net", "DE")
CI_KELLER = S("https://www.clean-invoice.com/wissen/allgemein/keller-abdichten-kosten",
              "Horizontalsperre 80–150 €/lfm (Bohrungen 15–30, Material 30–60, Arbeit 30–50); "
              "Außenabdichtung 300–600 €/lfm (Aushub 80–150, KMB 60–120, XPS 40–80, Noppenbahn "
              "15–25, Verfüllung 30–60); Innenabdichtung 50–120 €/m² (Altputz 10–20, "
              "Dichtschlämme 20–40, Sanierputz 25–40); Sachverständiger 300–600 €",
              "lfm / m²", "2026-03-20", "unknown", "DE")
CI_ABDICHTUNG = S("https://www.clean-invoice.com/abdichtung/kosten-und-kalkulation-abdichtung",
                  "Kellerabdichtung außen 150–350, innen Injektion 100–250, Horizontalsperre "
                  "80–200 €/lfm; EFH 6.000–14.000 €", "lfm", "2026-02-11", "unknown", "DE")
DAIBAU_FEUCHT = S("https://www.daibau.at/baukostenrechner/feuchtigkeitssanierung",
                  "Injektionsverfahren 30 m 4.500–7.500 € (150–250 €/lfm); Mauersägeverfahren "
                  "2.250–3.750 €; Sockelsanierung 3.150–5.250 €", "lfm", "2026", "unknown", "AT")
DAIBAU_PUTZ = S("https://www.daibau.at/baukostenrechner/putz",
                "Gipsputz 15–35, Lehmputz 35–60, Maschinenputz 24–44, Handputz 35–60, "
                "Kalkzementputz maschinell 15–33, Sanierputz 40–140 €/m²",
                "m²", "2026-08-06", "unknown", "AT")
CI_PUTZ = S("https://www.clean-invoice.com/wissen/allgemein/wand-verputzen-kosten",
            "inkl. MwSt.: Gipsputz 15–26, Kalkzementputz 19–33, Altputz abschlagen innen 5–10 €/m²; "
            "Fassade gesamt 35–60 €/m², Unterputz 15–25, Silikat 18–28, Silikonharz 22–35, "
            "Kunstharz 15–25, Altputz abschlagen außen 12–25 €/m², Sockelputz ca. 25 €/lfm, "
            "Gerüst 8–14 €/m²", "m²", "2026-03-31", "gross", "DE")
DAIBAU_FASSADE = S("https://www.daibau.at/baukostenrechner/fassaden",
                   "Verputzen 100 m² 2.500–6.500 € (25–65 €/m²); Mineralputz 17–27, Silikat 19–31, "
                   "Silikonharz 18–30, Acryl 15–25, Kalkputz 25–45 €/m²; Sockelputz 115–150 €/m²",
                   "m²", "2026-03-12", "unknown", "AT")
CI_KERNBOHRUNG = S("https://www.clean-invoice.com/lexikon/kernbohrung",
                   "20 cm Beton: Ø 100 mm 60–120, Ø 125–150 mm 80–160, Ø 200 mm 100–200 €; "
                   "Stahlbeton +30–50 %, Überkopf +20–40 %; Anfahrt 30–60; Mindestauftrag 100–150 €",
                   "Stk", "2026-03-30", "unknown", "DE")
SANIER_KERNBOHRUNG = S("https://www.sanier.de/ratgeber/wie-viel-kostet-eine-kernbohrung",
                       "je cm Bohrtiefe: Ø 100 mm 1,50–2,20, Ø 150 2,30–2,60, Ø 200 2,30–3,40 €; "
                       "Einrichtung 50–100 €, Anfahrt ab 25 €; Überkopf +75–150 %",
                       "cm", "2026-03-13", "unknown", "DE")
CI_BODENPLATTE = S("https://www.clean-invoice.com/wissen/allgemein/bodenplatte-giessen-kosten",
                   "unbedämmt 70–100, gedämmt 100–170, Thermobodenplatte 130–200 €/m²; "
                   "Bodengutachten 500–1.500 €", "m²", "2026-02", "unknown", "DE")
# Opened 1.1.2027. None of the daibau pages states its VAT.
DAIBAU_BODENPLATTE = S("https://www.daibau.at/baukostenrechner/fundamente_und_bodenplatten",
                       "Stahlbetonplatte 20 cm 125–195 €/m² (Schalung, Bewehrung, Beton); Aushub "
                       "bis 20 cm 15–35, Schotter 50 cm 35–75, Abdichtung 35–85 €/m²; "
                       "Streifenfundament 180–280 €/lfm", "m²", "2026-07-24", "unknown", "AT")
DAIBAU_ABBRUCH = S("https://www.daibau.at/baukostenrechner/abriss_grosserer",
                   "Entkernung 40–90, Haus maschinell mit Entsorgung 170–230, Betonfundament "
                   "60–100, Stahlbeton 80–120, Gartenmauer 25–50 €/m²", "m²", "2027-01", "unknown",
                   "AT")
MJ_ABBRUCH = S("https://meister-job.de/was-kostet-abbrucharbeiten/",
               "Entkernung 25–50 €/m²; Schadstoffzuschlag 30–50 €/m²; Garage Standard "
               "1.500–4.000 € pauschal; Fundament entfernen 70–120 €/m²; Haus 50–120 €/m³; "
               "Gutachten und Abrissplanung zusammen ca. 1.500 €", "m² / psch", "2026-09-02",
               "unknown", "DE")
CI_KERNSANIERUNG = S("https://www.clean-invoice.com/wissen/allgemein/kernsanierung-kosten",
                     "Entkernung inkl. Entsorgung 80–150 €/m² (Kernsanierung)", "m²",
                     "2026-03-16", "unknown", "DE")
RP_ASBEST = S("https://rechner-portal.de/bau-handwerk/beton-mauerwerk/asbest-entsorgen-kosten-rechner",
              "Schutzmaßnahmen 450 €, Baustelleneinrichtung 400 €, Transport 150 €, Verpackung "
              "3–5 €/m², Deponie 180 €/t (inkl. MwSt.)", "psch", "2026-11-23", "gross", "DE")
DGUV_BT40 = S("https://www.dguv.de/medien/ifa/de/pra/asbest/bt_40.pdf",
              "", "", "", "unknown", "DE")
ALLIANZ_GRAB = S("https://www.allianz.de/vorsorge/sterbegeldversicherung/todesfall/bestattungskosten/grabstein-kosten/",
                 "Einzelgrab 1.500–4.000, Doppelgrab 2.500–7.000, Urnengrab 500–2.000 €; Einfassung "
                 "500–1.600; Inschrift 8–55 €/Buchstabe; Aufarbeitung 150–400; Transport 75–300; "
                 "Aufstellen 150–600; Abbau 200–800 + Entsorgung 100–400 €", "Stk", "2026-12-11",
                 "unknown", "DE")
W42_ISFP = S("https://42watt.de/magazin/isfp-kosten",
             "inkl. MwSt.: EFH einfach 650–1.100, Standard 1.100–1.600, komplex 1.600–2.150 €; "
             "MFH 3–6 Wohneinheiten 2.300–4.000 €", "Stk", "2026-12-22", "gross", "DE")
SANIER_WD = S("https://www.sanier.de/innenausbau/wanddurchbruch-kosten",
              "Statiker ab 350 € (tragende Wand)", "psch", "2025-10-27", "net", "DE")
DAIBAU_TB_PLATTEN = S("https://www.daibau.at/baukostenrechner/trockenbau",
                      "Ständerwand ohne Dämmung 40–70, mit Dämmung 45–80 €/m²; Platten: Gipskarton "
                      "ab 3, Feuchtraum ab 6, Gipsfaser 9,50–17, Schallschutz 10–20 €/m²",
                      "m²", "2026", "unknown", "AT")


def _einrichtung_einblas():
    # meister-job: Baustelleneinrichtung, Anfahrt und Maschine 300-400 €
    # pauschal; the example states it gross (350 brutto) → 252.10-336.13 net.
    # Bau audit: the travel is on the job's own setup line, so this line no
    # longer names it a second time.
    return Op("einblas_einrichtung", "Einblasmaschine bereitstellen", "psch",
              (0.0, 0.0), kind="material", material_per_unit=(252.10, 336.13),
              optional=True, qty_from="once")


# ── Oberste Geschossdecke (dach_fassade-04, market_at-14, market_de-07) ──
# 42watt / co2online: nicht begehbar 20-35 €/m² (the default). At 70 m²:
# Einrichten 1.5 h x 50 / 70 = 1.07 + 0.16 h x 59.25 = 9.48 + Mineralwolle
# 17 → 27.55. Begehbar (Platten) 40-80 DE, AT the daibau Wien example
# 4,500-7,500 for 100 m² begehbar.
OGD = J(
    key="daemmung.oberste_geschossdecke", trade="trockenbau",
    group="Trockenbau & Verputzen", segment="Trockenbauer",
    label_de="Oberste Geschossdecke dämmen", unit="m2",
    messy=False, setup_hours=(1.0, 2.0), typical_size=(40, 100),
    market_band_at=None, market_band_de=(20, 35), confidence="medium",
    offer_without_band=["AT"],   # daibau's 40-60 is 30 cm, another build-up
    sources=[W42_OGD, CO2_OGD, DAIBAU_OGD, MJ_EINBLAS],
    note_keys=["gmodg_35_geschossdecke", "foerderung", "estg_35c_daemmwert"],
    band_by_answer={"og_ausfuehrung": {
        "begehbar": {"AT": (45, 75), "DE": (40, 80)},
        "einblasen": {"AT": None, "DE": (25, 50)}}},
    guided_form=[
        Q("og_flaeche", "Deckenfläche", "number", unit="m2", affects="qty", default=70),
        Q("og_ausfuehrung", "Ausführung", "choice", affects="variant",
          options=[("nicht_begehbar", "Dämmmatten, nicht begehbar"),
                   ("begehbar", "Dämmplatten mit begehbarem Belag"),
                   ("einblasen", "Einblasdämmung (Zellulose)")],
          default="nicht_begehbar",
          # Mats do not carry a floor: boards that take the load, same price.
          drops={"einblasen": ["daemmung"], "begehbar": ["daemmung"]},
          adds={"begehbar": ["daemmung_druckfest", "belag"], "einblasen": ["einblasen", "einblas_einrichtung"]}),
        Q("og_bodentreppe", "Bodentreppe gedämmt erneuern", "bool", affects="variant",
          default=False, adds={True: ["bodentreppe"]}),
    ],
    operations=[
        # The material is reasoned inside 42watt's 16-46 €/m² for the
        # material alone: Mineralwolle for U ≤ 0.24, nicht begehbar.
        Op("daemmung", "Dämmmatten mit Dampfbremse verlegen", "m2", (0.12, 0.20),
           material_per_unit=(14, 20)),
        Op("daemmung_druckfest", "Druckfeste Dämmplatten mit Dampfbremse verlegen", "m2",
           (0.12, 0.20), material_per_unit=(14, 20), optional=True),
        # 40-80 (mid 60) against 27.55: Verlegeplatten and laying.
        Op("belag", "Begehbaren Belag (Verlegeplatten) verlegen", "m2", (0.25, 0.35),
           material_per_unit=(12, 18), optional=True),
        # 25-50: Zellulose blown in or on, at the Einrichtung below.
        Op("einblasen", "Zellulose einblasen", "m2", (0.12, 0.18),
           material_per_unit=(12, 18), optional=True),
        _einrichtung_einblas(),
        # 42watt: gedämmte Bodentreppe 300-600 €: 3 h x 59.25 + 270.
        Op("bodentreppe", "Gedämmte Bodentreppe einbauen", "psch", (2.0, 4.0),
           material_per_unit=(200, 340), optional=True, qty_from="once"),
    ],
)

# ── Kellerdecke (dach_fassade-04, innenausbau-15, market_de-07) ─────────
# ADAC: Fachbetrieb 40-100 €/m²; EPS 10-20 (the default), Befestigung 5-10,
# Lohn 20-40. At 60 m²: 0.425 h x 59.25 = 25.18 + 15 + 7.50 + Einrichten
# 1.25 h x 50 / 60 = 1.04 → 48.72. No Austrian page.
KELLERDECKE = J(
    key="daemmung.kellerdecke", trade="trockenbau", group="Trockenbau & Verputzen",
    segment="Trockenbauer", label_de="Kellerdecke dämmen", unit="m2",
    messy=False, setup_hours=(1.0, 1.5), typical_size=(30, 90),
    market_band_at=None, market_band_de=(40, 100), confidence="medium",
    offer_without_band=["AT"], sources=[ADAC_KD],
    note_keys=["foerderung", "estg_35c_daemmwert"],
    guided_form=[
        Q("kd_flaeche", "Deckenfläche", "number", unit="m2", affects="qty", default=60),
        # ADAC material per m², against EPS 10-20, end to end.
        Q("kd_material", "Dämmstoff", "choice", affects="variant",
          options=[("eps", "EPS (Styropor)"), ("xps", "XPS"),
                   ("mineralwolle", "Mineralwolle"), ("pur", "PUR/PIR"),
                   ("holzfaser", "Holzfaser oder Kork")],
          default="eps",
          material_uplift={"xps": (0.25, 0.50), "mineralwolle": (0.50, 0.75),
                           "pur": (1.50, 2.00), "holzfaser": (1.50, 2.00)},
          material_uplift_ops={k: ["platten"] for k in (
              "xps", "mineralwolle", "pur", "holzfaser")}),
        # Reasoned: every pipe, cable run and lamp on the ceiling is cut round
        # board by board (ADAC states the labour range, 20-40 €/m², not why).
        Q("kd_leitungen", "Viele Leitungen oder Lampen an der Decke", "bool",
          affects="variant", default=False,
          uplift={True: (0.15, 0.30)}, uplift_ops={True: ["platten"]}),
    ],
    operations=[
        Op("platten", "Dämmplatten an die Kellerdecke kleben und dübeln", "m2", (0.35, 0.50),
           material_per_unit=(10, 20)),
        Op("befestigung", "Kleber und Dübel", "m2", (0.0, 0.0), kind="material",
           material_per_unit=(5, 10)),
    ],
)

# ── Kerndämmung (critic, meister-job Einblasdämmung) ────────────────────
# meister-job: zweischaliges Mauerwerk 28-30 €/m² brutto; the band is
# stored net (23.53-25.21). At 140 m² (the page's example): 0.14 h x
# 59.25 = 8.30 + Granulat 13.60 + Einrichtung 294.12 / 140 = 2.10 → 24.00.
# Bau audit: that flat rate is the page's whole travel and set-up, so the job
# has no set-up hours beside it.
KERNDAEMMUNG = J(
    key="daemmung.kerndaemmung", trade="trockenbau", group="Trockenbau & Verputzen",
    segment="Trockenbauer", label_de="Kerndämmung einblasen (zweischaliges Mauerwerk)",
    unit="m2", messy=False, setup_hours=(0.0, 0.0), typical_size=(80, 200),
    offer_without_band=["AT"], 
    market_band_at=None, market_band_de=G((28, 30)), band_vat={"DE": "net"},
    confidence="medium", sources=[MJ_EINBLAS],
    note_keys=["kerndaemmung_voraussetzung", "foerderung"],
    guided_form=[
        Q("kdm_flaeche", "Fassadenfläche", "number", unit="m2", affects="qty", default=140),
        # Reasoned: in a Klinker or facing-brick leaf the holes go into the
        # mortar joints and are closed in the joint colour, slower than in
        # render (meister-job prices the rendered case).
        Q("kdm_fassade", "Außenschale", "choice", affects="variant",
          options=[("putz", "Verputzt"), ("klinker", "Klinker oder Sichtmauerwerk")],
          default="putz",
          uplift={"klinker": (0.15, 0.30)}, uplift_ops={"klinker": ["einblasen"]}),
    ],
    operations=[
        Op("einblasen", "Bohrlöcher setzen, Granulat einblasen, Löcher verschließen", "m2",
           (0.12, 0.16), material_per_unit=(12.0, 15.2)),
        Op("einblas_einrichtung", "Einblasmaschine, Anfahrt und Einrichtung", "psch",
           (0.0, 0.0), kind="material", material_per_unit=(252.10, 336.13), qty_from="once"),
    ],
)

# ── Dachschräge: Zwischensparrendämmung von innen (dach_fassade-05,
# innenausbau-07) ───────────────────────────────────────────────────────
# 42watt 60-120 €/m² incl. Dampfbremse and Innenverkleidung (DE); daibau
# Dachschrägen dämmen 95-145 (AT). At 40 m²: (0.325 + 0.125 + 0.575) h x
# 59.25 = 60.73 + material 38.50 + Einrichten (1.4 + 0.6) h x 50 / 40 = 2.50
# → 101.73. Einblasen (Dämmsack behind the lining that stays): meister-job
# 35-55 gross = 29.41-46.22 net.
ZWISCHENSPARREN = J(
    key="daemmung.zwischensparren", trade="trockenbau", group="Trockenbau & Verputzen",
    segment="Trockenbauer",
    label_de="Dachschräge dämmen und verkleiden (Zwischensparren)", unit="m2",
    setup_hours=(1.0, 1.8), typical_size=(20, 60),
    market_band_at=(95, 145), market_band_de=(60, 120), confidence="medium",
    sources=[W42_ZWISCHEN, DAIBAU_DACH, SH_DACHAUSBAU, MJ_EINBLAS],
    note_keys=["gmodg_36_dach_innen", "foerderung"],
    # clean-invoice Kalkulation: Dachschräge verkleiden 55-95 (no VAT stated).
    band_by_answer={"zs_verfahren": {"einblasen": {"AT": None, "DE": (29.41, 46.22)},
                                     "nur_verkleiden": {"AT": None, "DE": (46.22, 95)}}},
    guided_form=[
        Q("zs_flaeche", "Dachschrägenfläche", "number", unit="m2", affects="qty", default=40),
        Q("zs_verfahren", "Verfahren", "choice", affects="variant",
          options=[("matten", "Dämmmatten, Dampfbremse und neue Verkleidung"),
                   ("einblasen", "Einblasen hinter die bestehende Verkleidung"),
                   ("nur_verkleiden", "Nur verkleiden, Dämmung ist schon da")],
          default="matten",
          drops={"einblasen": ["daemmung", "dampfbremse", "verkleidung"],
                 "nur_verkleiden": ["daemmung", "dampfbremse"]},
          adds={"einblasen": ["einblasen", "einblas_einrichtung"]}),
        # 42watt material: Holzfaser 25-45 against Mineralwolle 15-35.
        Q("zs_material", "Dämmstoff", "choice", affects="variant",
          options=[("mineralwolle", "Mineralwolle"), ("holzfaser", "Holzfaser")],
          default="mineralwolle",
          ignored_if={"zs_verfahren": ["einblasen", "nur_verkleiden"]},
          material_uplift={"holzfaser": (0.29, 0.67)},
          material_uplift_ops={"holzfaser": ["daemmung"]}),
        # 42watt: Aufdopplung +30-80 €/m² (0.6 h x 59.25 + 17.50 = 53).
        Q("zs_aufdopplung", "Sparren aufdoppeln (zu geringe Sparrenhöhe)", "bool",
          affects="variant", default=False, adds={True: ["aufdopplung"]},
          ignored_if={"zs_verfahren": ["einblasen", "nur_verkleiden"]}),
        # Estimate, as on trockenbau.decke_abbrechen.
        Q("zs_altverkleidung", "Alte Verkleidung entfernen und entsorgen", "bool",
          affects="variant", default=False, adds={True: ["altverkleidung"]},
          ignored_if={"zs_verfahren": ["einblasen"]},
          note_if={True: "asbest_altbau"}),
    ],
    operations=[
        Op("daemmung", "Dämmmatten zwischen die Sparren klemmen", "m2", (0.25, 0.40),
           material_per_unit=(15, 35)),
        Op("dampfbremse", "Dampfbremse verlegen und luftdicht verkleben", "m2", (0.10, 0.15),
           material_per_unit=(2, 3)),
        Op("verkleidung", "Unterkonstruktion und Gipskarton, gespachtelt Q2", "m2",
           (0.45, 0.70), material_per_unit=(8, 14)),
        Op("einblasen", "Dämmstoff einblasen (Dämmsack-Verfahren)", "m2", (0.20, 0.30),
           material_per_unit=(15, 22), optional=True),
        _einrichtung_einblas(),
        Op("aufdopplung", "Sparren aufdoppeln", "m2", (0.40, 0.80),
           material_per_unit=(10, 25), optional=True),
        Op("altverkleidung", "Alte Verkleidung entfernen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(12, 25), debris_type="baumischabfall", optional=True),
    ],
)

# ── Kellerabdichtung (innenausbau-01, market_at-05, market_de-14) ───────
# Site-visit jobs (export.SITE_VISIT): the cause of the damp decides the
# method. DE bands from clean-invoice's line items; the Austrian page
# (daibau) prices Injektion at 150-250 €/lfm, which the German hours do not
# reach, so AT has no band and the page is listed for the pro.
HORIZONTALSPERRE = J(
    key="maurer.horizontalsperre", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau", label_de="Horizontalsperre (Injektion) gegen aufsteigende Feuchte",
    unit="lfm", setup_hours=(2.0, 4.0), typical_size=(10, 30),
    # clean-invoice 80-150 €/lfm. DE at 20 lfm: Bohrungen 0.35 h x 63.99 =
    # 22.40 + Injektion 0.625 h x 63.99 = 39.99 + 45 + Einrichten 3.6 h x 54
    # / 20 = 9.72 → 117.11.
    market_band_at=None, market_band_de=(80, 150), confidence="low",
    offer_without_band=["AT"],
    sources=[CI_KELLER, CI_ABDICHTUNG, SH_KELLER, DAIBAU_FEUCHT],
    note_keys=["feuchte_ursache"],
    guided_form=[
        Q("hs_laenge", "Wandlänge", "number", unit="lfm", affects="qty", default=20),
        Q("hs_wand", "Mauerwerk", "choice", affects="variant",
          options=[("ziegel", "Ziegel"), ("bruchstein", "Bruchstein oder Mischmauerwerk")],
          default="ziegel", note_if={"bruchstein": "feuchte_mischmauerwerk"}),
        # Reasoned: hole depth and cream both scale with the wall; the
        # clean-invoice line items (Bohrungen 15-30, Material 30-60 €/lfm)
        # are the ordinary wall up to about 38 cm.
        Q("hs_dicke", "Wandstärke", "choice", affects="variant",
          options=[("bis_38", "Bis 38 cm"), ("bis_60", "39 bis 60 cm")],
          default="bis_38",
          uplift={"bis_60": (0.40, 0.60)}, uplift_ops={"bis_60": ["bohrungen", "injektion"]},
          material_uplift={"bis_60": (0.40, 0.60)},
          material_uplift_ops={"bis_60": ["injektion"]}),
    ],
    operations=[
        Op("bohrungen", "Bohrlöcher setzen und ausblasen", "lfm", (0.25, 0.45)),
        Op("injektion", "Injektionscreme einbringen, Bohrlöcher verschließen", "lfm",
           (0.45, 0.80), material_per_unit=(30, 60)),
    ],
)

KELLER_INNEN = J(
    key="maurer.kellerabdichtung_innen", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau", label_de="Kellerwand innen abdichten (Dichtschlämme, Sanierputz)",
    unit="m2", setup_hours=(2.0, 3.0), typical_size=(10, 40),
    # clean-invoice 50-120 €/m² (Altputz 10-20, Dichtschlämme 20-40,
    # Sanierputz 25-40). DE at 25 m²: 14.40 + 3.15 + 17.60 + 11 + 25.60 +
    # 11.50 + Einrichten 3.1 h x 54 / 25 = 6.70 → about 90.
    market_band_at=None, market_band_de=(50, 120), confidence="low",
    offer_without_band=["AT"],
    sources=[CI_KELLER, SH_KELLER],
    note_keys=["feuchte_ursache"],
    guided_form=[
        Q("ki_flaeche", "Wandfläche", "number", unit="m2", affects="qty", default=25),
        Q("ki_altputz", "Alten Putz abschlagen", "bool", affects="variant", default=True,
          drops={False: ["altputz"]}, note_if={True: "abtransport"}),
    ],
    operations=[
        Op("altputz", "Altputz abschlagen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(25, 35)),
        Op("dichtschlaemme", "Mineralische Dichtschlämme zweilagig", "m2", (0.20, 0.35),
           material_per_unit=(8, 14)),
        Op("sanierputz", "Sanierputz auftragen", "m2", (0.30, 0.50),
           material_per_unit=(8, 15)),
    ],
)

_KA_TIEFE = ["aushub", "untergrund", "abdichtung", "xps", "noppenbahn", "verfuellen"]

KELLER_AUSSEN = J(
    key="maurer.kellerabdichtung_aussen", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau",
    label_de="Kellerwand außen abdichten (aufgraben, Bitumendickbeschichtung)", unit="lfm",
    messy=False, setup_hours=(4.0, 8.0), typical_size=(8, 25),
    # clean-invoice 300-600 €/lfm (Aushub 80-150, KMB 60-120, XPS 40-80,
    # Noppenbahn 15-25, Verfüllung 30-60). DE at 16.5 lfm, each line at 63.99
    # plus its material, + Einrichten 6 h x 54 / 16.5 = 19.64 → about 390.
    market_band_at=None, market_band_de=(300, 600), confidence="low",
    offer_without_band=["AT"],
    sources=[CI_KELLER, CI_ABDICHTUNG, SH_KELLER],
    note_keys=["feuchte_ursache", "leitungen_erdreich", "kellergraben_umfang"],
    guided_form=[
        Q("ka_laenge", "Wandlänge", "number", unit="lfm", affects="qty", default=16.5),
        # The page's metre is an ordinary cellar wall; every line goes with the
        # depth, the digging a little faster (estimate). Deeper is a visit.
        Q("ka_tiefe", "Tiefe ab Gelände", "choice", affects="variant",
          options=[("bis_15", "Bis 1,5 m"), ("bis_20", "1,5 bis 2 m"),
                   ("bis_25", "2 bis 2,5 m")],
          default="bis_20",
          uplift={"bis_15": (-0.35, -0.20), "bis_25": (0.25, 0.45)},
          uplift_ops={k: _KA_TIEFE for k in ("bis_15", "bis_25")},
          material_uplift={"bis_15": (-0.35, -0.20), "bis_25": (0.25, 0.45)},
          material_uplift_ops={k: _KA_TIEFE for k in ("bis_15", "bis_25")}),
        Q("ka_daemmung", "Perimeterdämmung (XPS)", "bool", affects="variant", default=True,
          drops={False: ["xps"]}),
        # BKI Drainage 110 €/m net: 0.8 h x 63.99 + 60.
        Q("ka_drainage", "Drainage verlegen", "bool", affects="variant", default=False,
          adds={True: ["drainage"]}),
    ],
    operations=[
        Op("aushub", "Aufgraben bis Fundament (Bagger und Handschachtung)", "lfm",
           (1.5, 2.5), material_per_unit=(20, 40)),
        Op("untergrund", "Wand reinigen, Fehlstellen schließen", "lfm", (0.20, 0.35),
           material_per_unit=(3, 6)),
        Op("abdichtung", "Bitumendickbeschichtung zweilagig", "lfm", (0.50, 0.90),
           material_per_unit=(20, 40)),
        Op("xps", "Perimeterdämmung XPS kleben", "lfm", (0.20, 0.30),
           material_per_unit=(25, 45)),
        Op("noppenbahn", "Noppenbahn als Schutzschicht", "lfm", (0.10, 0.15),
           material_per_unit=(6, 10)),
        Op("verfuellen", "Arbeitsraum verfüllen und verdichten", "lfm", (0.40, 0.80),
           material_per_unit=(5, 15)),
        Op("drainage", "Drainage mit Kiespackung", "lfm", (0.60, 1.00),
           material_per_unit=(40, 80), optional=True),
    ],
)

# ── Innenputz (innenausbau-03, market_at-06) ────────────────────────────
# Gipsputz, maschinell (the default): daibau 15-35 (AT), clean-invoice 15-26
# brutto (DE, stored net: 12.61-21.85). At 50 m²: 0.04 h x
# 59.25 = 2.37 + 1.15 + 0.17 h x 59.25 = 10.07 + 5 + Einrichten 2.35 h x 50
# / 50 = 2.35 → 20.94.
INNENPUTZ = J(
    key="putz.innenputz", trade="trockenbau", group="Trockenbau & Verputzen",
    segment="Trockenbauer", label_de="Wände innen verputzen (Gipsputz)", unit="m2",
    setup_hours=(1.5, 2.0), typical_size=(20, 80),
    market_band_at=(15, 35), market_band_de=G((15, 26)), band_vat={"DE": "net"},
    confidence="medium", sources=[DAIBAU_PUTZ, CI_PUTZ],
    note_keys=["untergrund_tragfaehig"],
    band_by_answer={"ip_putzart": {
        "kalkzement": {"AT": (15, 33), "DE": G((19, 33))},
        "lehm": {"AT": (35, 60), "DE": None}}},
    guided_form=[
        Q("ip_flaeche", "Wandfläche", "number", unit="m2", affects="qty", default=50),
        Q("ip_putzart", "Putz", "choice", affects="variant",
          options=[("gips", "Gipsputz"), ("kalkzement", "Kalkzementputz"),
                   ("lehm", "Lehmputz")],
          default="gips",
          # daibau/clean-invoice per putz against Gips (reasoned split).
          uplift={"kalkzement": (0.05, 0.15), "lehm": (0.80, 1.20)},
          uplift_ops={"kalkzement": ["putz"], "lehm": ["putz"]},
          material_uplift={"kalkzement": (0.15, 0.30), "lehm": (1.50, 2.50)},
          material_uplift_ops={"kalkzement": ["putz"], "lehm": ["putz"]}),
        # clean-invoice: Altputz abschlagen innen 5-10 €/m² brutto.
        Q("ip_altputz", "Alten Putz abschlagen", "bool", affects="variant", default=False,
          adds={True: ["abschlagen"]}),
    ],
    operations=[
        Op("vorbereiten", "Untergrund vorbereiten, Eckschienen setzen", "m2", (0.03, 0.05),
           material_per_unit=(0.8, 1.5)),
        Op("putz", "Putz maschinell auftragen und glätten (ca. 10 mm)", "m2", (0.14, 0.20),
           material_per_unit=(4, 6)),
        Op("abschlagen", "Altputz abschlagen und entsorgen", "m2", (0.08, 0.12),
           debris_kg_per_unit=(20, 30), optional=True),
    ],
)

# ── Fassade verputzen (innenausbau-04) ──────────────────────────────────
# daibau 25-65 €/m² (AT); clean-invoice gesamt 35-60 brutto (DE, stored
# net: 29.41-50.42). At 130 m²: (0.10 + 0.185 + 0.14) h x 63.99 =
# 27.20 + material 11 + Einrichten 2.5 h x 54 / 130 = 1.04 → 39.24.
FASSADENPUTZ = J(
    key="putz.fassade_verputzen", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau", label_de="Fassade neu verputzen (Unter- und Oberputz)",
    unit="m2", messy=False, setup_hours=(2.0, 3.0), typical_size=(60, 200),
    market_band_at=(25, 65), market_band_de=G((35, 60)), band_vat={"DE": "net"},
    confidence="medium", sources=[DAIBAU_FASSADE, CI_PUTZ],
    note_keys=["geruest_falls_noetig", "untergrund_tragfaehig"],
    band_by_answer={"fp_umfang": {"nur_oberputz": {"AT": (17, 31), "DE": G((18, 28))}}},
    guided_form=[
        Q("fp_flaeche", "Fassadenfläche", "number", unit="m2", affects="qty", default=130),
        Q("fp_umfang", "Umfang", "choice", affects="variant",
          options=[("komplett", "Unterputz mit Gewebe und Oberputz"),
                   ("nur_oberputz", "Nur neuer Oberputz auf den Bestand"),
                   ("abschlagen", "Altputz abschlagen, Unter- und Oberputz neu")],
          default="komplett",
          drops={"nur_oberputz": ["unterputz"]}, adds={"abschlagen": ["abschlagen"]}),
        # clean-invoice (gross): Kunstharz 15-25, Silikat 18-28 (the default),
        # Silikonharz 22-35 €/m²: the difference of the mids, net, on the
        # Oberputz material (5.50 mid).
        Q("fp_putzart", "Oberputz", "choice", affects="variant",
          options=[("silikat", "Silikatputz"), ("silikonharz", "Silikonharzputz"),
                   ("kunstharz", "Kunstharzputz")],
          default="silikat",
          material_uplift={"silikonharz": (0.60, 1.00), "kunstharz": (-0.50, -0.35)},
          material_uplift_ops={k: ["oberputz"] for k in ("silikonharz", "kunstharz")}),
        Q("fp_sockel", "Sockelputz", "number", unit="lfm", affects="variant", default=0),
    ],
    operations=[
        Op("vorbereiten", "Untergrund reinigen, grundieren, Haftbrücke", "m2", (0.08, 0.12),
           material_per_unit=(1, 2)),
        Op("unterputz", "Unterputz mit Armierungsgewebe", "m2", (0.15, 0.22),
           material_per_unit=(3, 5)),
        Op("oberputz", "Oberputz auftragen und strukturieren", "m2",
           (0.11, 0.17), material_per_unit=(4, 7)),
        # clean-invoice: abschlagen außen 12-25 €/m² brutto.
        Op("abschlagen", "Altputz abschlagen und entsorgen", "m2", (0.15, 0.30),
           debris_kg_per_unit=(25, 35), optional=True),
        # clean-invoice: Sockelputz about 25 €/lfm brutto (21 net).
        Op("sockel", "Sockelputz mit Sockelabdichtung", "lfm", (0.25, 0.40),
           material_per_unit=(2, 4), qty_from="fp_sockel"),
    ],
)

# ── Kernbohrung (innenausbau-08) ────────────────────────────────────────
# clean-invoice: 20 cm Beton, Ø 100 mm 60-120 € (the default) + Anfahrt 30-60,
# and a Mindestauftrag of 100-150 €. Bau audit: the band is the whole visit,
# 100-180 (Ø 150 110-220, Ø 200 130-260), the lower end / 1.19 because the page
# names no VAT. sanier.de gets 105-169 for the same hole. DE: Einrichten
# 1.2 h x 54 = 64.80 + 0.75 h x 63.99 = 47.99 + 5.50 → 118.29.
KERNBOHRUNG = J(
    key="beton.kernbohrung", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau", label_de="Kernbohrung in Beton", unit="Stk",
    messy=False, setup_hours=(0.9, 1.5), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(84.03, 180), confidence="medium",
    offer_without_band=["AT"], sources=[CI_KERNBOHRUNG, SANIER_KERNBOHRUNG],
    note_keys=["kernbohrung_bewehrung"],
    band_by_answer={"kb_durchmesser": {
        "d150": {"AT": None, "DE": (92.44, 220)},
        "d200": {"AT": None, "DE": (109.24, 260)}}},
    guided_form=[
        Q("kb_durchmesser", "Durchmesser", "choice", affects="variant",
          options=[("d100", "Bis 100 mm"), ("d150", "125 bis 150 mm (z. B. Dunstabzug)"),
                   ("d200", "Bis 200 mm")],
          default="d100",
          uplift={"d150": (0.25, 0.45), "d200": (0.50, 0.80)},
          uplift_ops={"d150": ["bohrung"], "d200": ["bohrung"]}),
        # sanier.de prices the hole per cm of depth; 25 and 35 cm against 20.
        Q("kb_dicke", "Wand- oder Deckenstärke", "choice", affects="variant",
          options=[("bis_20", "Bis 20 cm"), ("bis_30", "20 bis 30 cm"),
                   ("bis_40", "30 bis 40 cm")],
          default="bis_20",
          uplift={"bis_30": (0.25, 0.50), "bis_40": (0.75, 1.00)},
          uplift_ops={"bis_30": ["bohrung"], "bis_40": ["bohrung"]}),
        # clean-invoice: Stahlbeton +30-50 %, Überkopf +20-40 %.
        Q("kb_stahlbeton", "Stahlbeton (bewehrt)", "bool", affects="variant", default=False,
          uplift={True: (0.30, 0.50)}, uplift_ops={True: ["bohrung"]}),
        Q("kb_ueberkopf", "Überkopf (in die Decke)", "bool", affects="variant", default=False,
          uplift={True: (0.20, 0.40)}, uplift_ops={True: ["bohrung"]}),
    ],
    operations=[
        Op("bohrung", "Kernbohrung nass, Bohrkern entfernen", "Stk", (0.60, 0.90),
           material_per_unit=(3, 8)),
    ],
)

# ── Bodenplatte (innenausbau-14) ────────────────────────────────────────
# clean-invoice: a plain slab 70-100 €/m², gedämmt 100-170. Bau audit: the
# page's own lines for 100 m² (Auskofferung 30-50 cm 15-35, Schotter 8-20,
# Abdichtung 3-8, Schalung 4-8, Bewehrung 8-15, Beton 25-40, Pumpe 5-10) add
# up to 68-136 €/m² without insulation, pipes and frost apron; the band is that
# sum, lower end / 1.19. AT: daibau's lines for a house slab start at 175 €/m²
# (20 cm slab 125-195, Aushub 15-35, Schotter 35-75), far above this job, so
# AT shows no range. The split is reasoned.
BODENPLATTE = J(
    key="beton.bodenplatte", trade="maurer", group="Bauen & Renovieren",
    segment="Maurer & Betonbau", label_de="Bodenplatte betonieren (Garage, Gartenhaus)",
    unit="m2", messy=False, setup_hours=(3.0, 5.0), typical_size=(15, 40),
    market_band_at=None, market_band_de=(57.14, 136), confidence="low",
    offer_without_band=["AT"],
    sources=[CI_BODENPLATTE, DAIBAU_BODENPLATTE],
    note_keys=["bodenplatte_baugrund", "bodenplatte_umfang"],
    band_by_answer={"bp_daemmung": {"gedaemmt": {"AT": None, "DE": (84.03, 170)}}},
    guided_form=[
        Q("bp_flaeche", "Fläche", "number", unit="m2", affects="qty", default=27.5),
        Q("bp_daemmung", "Dämmung unter der Platte", "choice", affects="variant",
          options=[("unbedaemmt", "Ohne Dämmung"), ("gedaemmt", "Mit Dämmung (XPS)")],
          default="unbedaemmt", adds={"gedaemmt": ["daemmung"]}),
        # Concrete, steel and formwork go with the thickness (estimate).
        Q("bp_dicke", "Dicke der Platte", "choice", affects="variant",
          options=[("d15", "15 cm"), ("d20", "20 cm"), ("d25", "25 cm")], default="d20",
          uplift={"d15": (-0.15, -0.05), "d25": (0.05, 0.15)},
          uplift_ops={k: ["beton"] for k in ("d15", "d25")},
          material_uplift={"d15": (-0.25, -0.20), "d25": (0.20, 0.25)},
          material_uplift_ops={k: ["beton", "schalung"] for k in ("d15", "d25")}),
        # clean-invoice: Frostschürze 80 cm deep round 100 m² 1,200-2,500 €,
        # so 30-62 €/lfm.
        Q("bp_frost", "Frostschürze rundum", "number", unit="lfm", affects="variant", default=0),
    ],
    operations=[
        # 30-50 cm at about 1.7 t/m³; the page digs that deep.
        Op("aushub", "Boden 30 bis 50 cm ausheben, Planum herstellen", "m2", (0.12, 0.20),
           debris_kg_per_unit=(500, 850), debris_type="aushub"),
        Op("schotter", "Schottertragschicht einbauen und verdichten", "m2", (0.10, 0.15),
           material_per_unit=(4, 8)),
        Op("folie", "Folie als Abdichtung verlegen", "m2", (0.02, 0.04),
           material_per_unit=(1.5, 4)),
        Op("schalung", "Schalung und Bewehrung", "m2", (0.15, 0.25),
           material_per_unit=(6, 10)),
        Op("beton", "Beton C25/30 einbringen und abziehen (ca. 20 cm)", "m2", (0.10, 0.15),
           material_per_unit=(25, 35)),
        Op("daemmung", "Perimeterdämmung XPS unter der Platte", "m2", (0.12, 0.20),
           material_per_unit=(18, 30), optional=True),
        Op("frostschuerze", "Frostschürze ausheben und betonieren", "lfm", (0.30, 0.50),
           material_per_unit=(18, 32), qty_from="bp_frost"),
    ],
)

# ── Entkernung (innenausbau-06) ─────────────────────────────────────────
# meister-job: Entkernung 25-50 €/m². At 100 m²: 0.45 h x 55.10 = 24.80 +
# 40 kg Baumischabfall x 268 €/t = 10.72 + Einrichten 3.6 h x 46.50 / 100 =
# 1.67 → 37.19, in DE the skip on top (economics.CONTAINER: KAEV prices it
# beside the tonne). AT: daibau Entkernung 40-90 €/m² (no VAT stated). With the plaster off to the brick (reasoned) more time and
# more rubble; clean-invoice's 80-150 €/m² is a whole Kernsanierung.
ENTKERNUNG = J(
    key="abriss.entkernung", trade="abriss", group="Abriss & Entsorgung",
    segment="Abrissunternehmen", label_de="Wohnung oder Haus entkernen", unit="m2",
    setup_hours=(2.0, 4.0), typical_size=(50, 150),
    market_band_at=(33.33, 90), market_band_de=(25, 50), confidence="low",
    sources=[MJ_ABBRUCH, CI_KERNSANIERUNG, DAIBAU_ABBRUCH],
    note_keys=["abtransport", "statik_nicht_tragend", "asbest_altbau", "recyclinggips"],
    guided_form=[
        Q("en_flaeche", "Wohnfläche", "number", unit="m2", affects="qty", default=100),
        Q("en_umfang", "Umfang", "choice", affects="variant",
          options=[("ausbau", "Böden, Verkleidungen, Sanitär und Türen"),
                   ("mit_putz", "Zusätzlich Putz und Fliesen bis auf das Mauerwerk")],
          default="ausbau",
          uplift={"mit_putz": (0.40, 0.70)}, debris_uplift={"mit_putz": (0.50, 0.80)}),
    ],
    operations=[
        Op("rueckbau", "Einbauten, Beläge und Verkleidungen ausbauen, sortieren", "m2",
           (0.35, 0.55), debris_kg_per_unit=(30, 50), debris_type="baumischabfall"),
    ],
)

# ── Garage oder Nebengebäude abreißen (innenausbau-19) ──────────────────
# meister-job: Garage Standard 1,500-4,000 € pauschal. Bau audit: priced by
# footprint and kind of building; the default is the page's garage, 18 m² of
# masonry. DE: Einrichten 2.5 h x 46.50 = 116.25 + 11 h x 55.10 = 606.10 + 20 t
# Bauschutt x 105 €/t = 2,100 (+ two skips 324) → 3,146. Every tonnage is an
# estimate: a precast garage has thinner walls, a shed is timber.
GEBAEUDE = J(
    key="abriss.gebaeude", trade="abriss", group="Abriss & Entsorgung",
    segment="Abrissunternehmen", label_de="Garage oder Nebengebäude abreißen", unit="Stk",
    messy=False, setup_hours=(2.0, 3.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(1500, 4000), confidence="low",
    offer_without_band=["AT"],
    sources=[MJ_ABBRUCH],
    note_keys=["abbruch_anzeige", "abtransport", "asbest_altbau"],
    band_by_answer={"ag_bauart": {"holz": {"AT": None, "DE": None},
                                  "fertig": {"AT": None, "DE": None}}},
    guided_form=[
        Q("ag_bauart", "Bauart", "choice", affects="variant",
          options=[("massiv", "Gemauert (Garage, Nebengebäude)"),
                   ("fertig", "Fertiggarage aus Beton"),
                   ("holz", "Gartenhaus oder Schuppen aus Holz")],
          default="massiv",
          drops={"fertig": ["abbruch"], "holz": ["abbruch"]},
          adds={"fertig": ["abbruch_fertig"], "holz": ["abbruch_holz"]}),
        Q("ag_flaeche", "Grundfläche", "number", unit="m2", affects="variant", default=18,
          help_de="Länge mal Breite, außen gemessen. Eine Einzelgarage hat etwa 18 m²."),
        # meister-job: Fundament entfernen 70-120 €/m² (1.25 h x 55.10 +
        # 250 kg Bauschutt).
        Q("ag_fundament", "Fundament oder Bodenplatte entfernen", "number", unit="m2",
          affects="variant", default=0),
        # A choice, so that the asbestos line never comes without its note.
        Q("ag_dach", "Dach", "choice", affects="variant",
          options=[("ohne", "Blech, Ziegel oder Bitumen"),
                   ("asbest", "Alte Wellplatten, Asbest möglich")],
          default="ohne", adds={"asbest": ["asbest_zuschlag"]},
          note_if={"asbest": "asbest_nach_begehung"}),
        # meister-job: Asbestzuschlag 30-50 €/m².
        Q("ag_asbest", "Fläche der Wellplatten", "number", unit="m2",
          affects="variant", default=20, ignored_if={"ag_dach": ["ohne"]},
          help_de="Faserzement-Wellplatten, die bis Ende Oktober 1993 verlegt wurden, können "
                  "Asbest enthalten."),
    ],
    operations=[
        # Per m² of the 18 m² garage: 8-14 h and 15-25 t.
        Op("abbruch", "Gebäude maschinell abbrechen, Material trennen", "m2",
           (0.4444, 0.7778), debris_kg_per_unit=(833.3, 1388.9), qty_from="ag_flaeche"),
        Op("abbruch_fertig", "Fertiggarage maschinell abbrechen, Material trennen", "m2",
           (0.35, 0.60), debris_kg_per_unit=(600, 900), qty_from="ag_flaeche", optional=True),
        Op("abbruch_holz", "Holzgebäude von Hand abbauen, Material trennen", "m2",
           (0.60, 1.10), debris_kg_per_unit=(60, 120), debris_type="altholz_a4",
           qty_from="ag_flaeche", optional=True),
        Op("fundament", "Fundament bzw. Bodenplatte abbrechen", "m2", (1.0, 1.5),
           debris_kg_per_unit=(200, 300), qty_from="ag_fundament"),
        Op("asbest_zuschlag", "Faserzement-Wellplatten emissionsarm abnehmen und verpacken",
           "m2", (0.55, 0.90), debris_kg_per_unit=(15, 15), debris_type="asbestzement",
           qty_from="ag_asbest", optional=True),
    ],
)

# ── Asbest: Probe und Bodensanierung (critic) ───────────────────────────
# DGUV BT 40 (opened by the critic) describes the method, not a price: work
# by a sachkundige Person nach TRGS 519. Neither job has a band; both are
# offered without one, are site-visit jobs and the targets of the asbestos notes (links_gold).
ASBEST_PROBE = J(
    key="asbest.probe_analyse", trade="gutachter", group="Gutachter & Sachverständige",
    segment="Bausachverständiger / Gutachter", label_de="Materialprobe auf Asbest (Probenahme)", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=["AT", "DE"],
    sources=[DGUV_BT40],
    note_keys=["asbest_labor_nach_aufwand"],
    guided_form=[
        Q("ap_material", "Verdachtsmaterial", "choice", affects="variant",
          options=[("boden", "Bodenbelag oder Kleber"),
                   ("bauteil", "Wand, Decke, Rohrisolierung oder Dachplatten")],
          default="boden",
          note_if={"boden": "asbest_probe_boden", "bauteil": "asbest_probe_bauteil"}),
        Q("ap_weitere", "Weitere Proben im selben Termin", "number", unit="Stk",
          affects="variant", default=0),
    ],
    operations=[
        # Reasoned: one visit, sampling and the report (1-2 h with the fold).
        Op("probenahme", "Begehung, Materialprobe entnehmen und ans Labor senden", "Stk",
           (0.85, 1.7)),
        # Estimated: sealing, labelling and a clean tool for each.
        Op("weitere", "Weitere Materialprobe entnehmen", "Stk", (0.2, 0.35),
           qty_from="ap_weitere"),
    ],
)

ASBEST_BODEN = J(
    key="asbest.sanierung_boden", trade="abriss", group="Abriss & Entsorgung",
    segment="Abrissunternehmen",
    label_de="Asbesthaltigen Bodenbelag entfernen", unit="m2",
    messy=False, setup_hours=(2.0, 4.0), typical_size=(10, 50),
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=["AT", "DE"],
    sources=[RP_ASBEST, DGUV_BT40],
    note_keys=["asbest_nach_begehung"],
    guided_form=[
        Q("ab_flaeche", "Bodenfläche", "number", unit="m2", affects="qty", default=25),
        Q("ab_kleber", "Schwarzer Kleber unter dem Belag", "bool", affects="variant",
          default=False, uplift={True: (0.40, 0.80)},
          help_de="Bitumenhaltige Kleber werden zusätzlich abgefräst."),
    ],
    operations=[
        # rechner-portal (gross / 1.19): Schutzmaßnahmen 450 + Einrichtung 400
        # + Transport 150 = 840.34 net.
        Op("einrichtung", "Schwarzbereich, Unterdruckhaltung, Einrichtung und Transport",
           "psch", (0.0, 0.0), kind="material", material_per_unit=(840.34, 840.34),
           qty_from="once"),
        # Reasoned: emission-low removal by hand under TRGS 519.
        Op("rueckbau", "Belag emissionsarm entfernen, Untergrund reinigen", "m2", (0.50, 0.90),
           material_per_unit=(2.52, 4.20), debris_kg_per_unit=(8, 12),
           debris_type="asbestzement"),
    ],
)

# ── Steinmetz: Grabmal (innenausbau-18) ─────────────────────────────────
# Allianz (DE, VAT not stated). Trade maurer, segment Steinmetz, as the
# Fensterbank; no condition or access axis (axes.JOB_AXES), so the default
# uplift is folded into the hours and the sums below are the same.
GRABMAL_NEU = J(
    key="steinmetz.grabmal_neu", trade="maurer", group="Bauen & Renovieren",
    segment="Steinmetz", label_de="Grabstein liefern und aufstellen", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    # Einzelgrab 1,500-4,000 € (the default). DE: 40.50 + Grabstein 2,250 +
    # Aufstellen 5 h x 63.99 = 319.95 + Transport 187.50 → 2,797.95.
    market_band_at=None, market_band_de=(1500, 4000), confidence="medium",
    offer_without_band=["AT"], sources=[ALLIANZ_GRAB],
    note_keys=["grabmal_genehmigung"],
    band_by_answer={"gm_art": {
        "doppel": {"AT": None, "DE": (2500, 7000)},
        "urne": {"AT": None, "DE": (500, 2000)}}},
    guided_form=[
        Q("gm_art", "Grab", "choice", affects="variant",
          options=[("einzel", "Einzelgrab"), ("doppel", "Doppelgrab"), ("urne", "Urnengrab")],
          default="einzel",
          material_uplift={"doppel": (0.70, 1.00), "urne": (-0.75, -0.62)},
          material_uplift_ops={"doppel": ["grabstein"], "urne": ["grabstein"]}),
        Q("gm_buchstaben", "Inschrift (Buchstaben)", "number", unit="Stk", affects="variant",
          default=0),
        Q("gm_einfassung", "Grabeinfassung", "bool", affects="variant", default=False,
          adds={True: ["einfassung"]}),
    ],
    operations=[
        Op("grabstein", "Grabstein aus Naturstein, bearbeitet", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(1500, 3000)),
        Op("aufstellen", "Fundament setzen, Grabstein aufstellen und verdübeln", "Stk",
           (3.0, 7.0)),
        Op("transport", "Transport zum Friedhof", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(75, 300)),
        Op("inschrift", "Inschrift je Buchstabe", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(8, 55), qty_from="gm_buchstaben"),
        Op("einfassung", "Grabeinfassung aus Naturstein", "psch", (0.0, 0.0), kind="material",
           material_per_unit=(500, 1600), optional=True, qty_from="once"),
    ],
)

# Allianz: Inschrift 8-55 €/Buchstabe. DE at 20 letters: Anfahrt 1.5 h x 54
# / 20 = 4.05 + 0.275 h x 63.99 = 17.60 + 4 → 25.65 per letter.
NACHBESCHRIFTUNG = J(
    key="steinmetz.nachbeschriftung", trade="maurer", group="Bauen & Renovieren",
    segment="Steinmetz", label_de="Grabstein nachbeschriften (vor Ort)", unit="Stk",
    messy=False, setup_hours=(1.0, 2.0), typical_size=(10, 30),
    setup_label_de="Anfahrt zum Friedhof und Einrichten",
    market_band_at=None, market_band_de=(8, 55), confidence="medium",
    offer_without_band=["AT"],
    sources=[ALLIANZ_GRAB],
    note_keys=["grabmal_genehmigung"],
    guided_form=[
        Q("nb_buchstaben", "Buchstaben und Zeichen", "number", unit="Stk", affects="qty",
          default=20),
        # Allianz: Aufarbeitung 150-400 €: 4.3 h x 63.99.
        Q("nb_aufarbeitung", "Grabstein reinigen und aufarbeiten", "bool", affects="variant",
          default=False, adds={True: ["aufarbeitung"]}),
    ],
    operations=[
        Op("buchstabe", "Buchstabe einhauen bzw. setzen und ausmalen", "Stk", (0.20, 0.35),
           material_per_unit=(2, 6)),
        Op("aufarbeitung", "Grabstein reinigen, schleifen und Schrift nachziehen", "psch",
           (2.3, 6.3), optional=True, qty_from="once"),
    ],
)

# Allianz: Abbau 200-800 + Entsorgung 100-400 €. DE: 40.50 + 7.5 h x 63.99 =
# 479.93 + 250 → 770.43.
GRABMAL_ABBAU = J(
    key="steinmetz.grabmal_abbau", trade="maurer", group="Bauen & Renovieren",
    segment="Steinmetz", label_de="Grabmal abbauen und entsorgen", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(300, 1200), confidence="medium",
    offer_without_band=["AT"],
    sources=[ALLIANZ_GRAB],
    note_keys=["grabmal_genehmigung"],
    guided_form=[
        Q("ga_einfassung", "Mit Einfassung und Abdeckplatten", "bool", affects="variant",
          default=False, uplift={True: (0.30, 0.60)}),
        # Allianz prices the disposal apart (100-400 €); a stone the family
        # keeps is taken away, not tipped.
        Q("ga_entsorgen", "Stein entsorgen", "bool", affects="variant", default=True,
          drops={False: ["entsorgung"]}),
    ],
    operations=[
        Op("abbau", "Grabmal und Fundament abbauen, abtransportieren", "Stk", (4.0, 11.0)),
        Op("entsorgung", "Entsorgung des Steins", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(100, 400)),
    ],
)

# ── Energieberatung mit iSFP (market_de-20) ─────────────────────────────
# 42watt (inkl. MwSt., DE): EFH Standard 1,100-1,600 € (the default; the
# band stored net, 924.37-1,344.54). DE: Vorbereitung 0.75 h x 142
# = 106.50 + 6.1 h x 1.185 x 142 = 1,026.47 → 1,132.97. The iSFP is a German
# instrument; AT has no band.
ISFP = J(
    key="gutachter.energieberatung_isfp", trade="gutachter",
    group="Gutachter & Sachverständige", segment="Bausachverständiger / Gutachter",
    label_de="Energieberatung mit Sanierungsfahrplan (iSFP)", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=G((1100, 1600)), band_vat={"DE": "net"},
    confidence="medium", sources=[W42_ISFP],
    note_keys=["isfp_foerderung"],
    band_by_answer={"is_objekt": {
        "efh_einfach": {"AT": None, "DE": G((650, 1100))},
        "efh_komplex": {"AT": None, "DE": G((1600, 2150))},
        "mfh_klein": {"AT": None, "DE": G((2300, 4000))}}},
    guided_form=[
        Q("is_objekt", "Gebäude", "choice", affects="variant",
          options=[("efh_einfach", "Ein- oder Zweifamilienhaus, einfach"),
                   ("efh_standard", "Ein- oder Zweifamilienhaus, Standard"),
                   ("efh_komplex", "Ein- oder Zweifamilienhaus, verwinkelt oder groß"),
                   ("mfh_klein", "Mehrfamilienhaus mit 3 bis 6 Wohnungen")],
          default="efh_standard",
          uplift={"efh_einfach": (-0.45, -0.25), "efh_komplex": (0.30, 0.48),
                  "mfh_klein": (1.10, 1.55)}),
    ],
    operations=[
        Op("beratung", "Vor-Ort-Termin, Bestandsaufnahme, Berechnung und Sanierungsfahrplan",
           "Stk", (5.0, 7.2)),
    ],
)

NEW_JOBS = [OGD, KELLERDECKE, KERNDAEMMUNG, ZWISCHENSPARREN, HORIZONTALSPERRE,
            KELLER_INNEN, KELLER_AUSSEN, INNENPUTZ, FASSADENPUTZ, KERNBOHRUNG,
            BODENPLATTE, ENTKERNUNG, GEBAEUDE, ASBEST_PROBE, ASBEST_BODEN,
            GRABMAL_NEU, NACHBESCHRIFTUNG, GRABMAL_ABBAU, ISFP]

# Site-visit jobs (export.SITE_VISIT): what is behind the wall, under the
# floor or in the ground decides the work.
SITE_VISIT = {"maurer.horizontalsperre", "maurer.kellerabdichtung_innen",
              "maurer.kellerabdichtung_aussen", "abriss.entkernung", "abriss.gebaeude",
              "asbest.probe_analyse", "asbest.sanierung_boden", "beton.bodenplatte",
              "daemmung.kerndaemmung"}


# ── Options on the jobs that exist ──────────────────────────────────────

# innenausbau-09: daibau Ständerwand ohne Dämmung 40-70 against mit 45-80
# (the default keeps the insulation); boards per m² and layer: Gipskarton ab
# 3, Feuchtraum ab 6, Gipsfaser 9.50-17, Schallschutz 10-20 — twice that
# difference for a double-boarded wall, as shares of the Beplankung material
# (10.50 mid).
TB_QUESTIONS = [
    Q("tb_daemmung", "Dämmung in der Wand", "bool", affects="variant", default=True,
      drops={False: ["daemmung"]}),
    Q("tb_platte", "Plattenart", "choice", affects="variant",
      options=[("gk", "Gipskarton"), ("feuchtraum", "Gipskarton imprägniert (Feuchtraum)"),
               ("gipsfaser", "Gipsfaser"), ("schallschutz", "Schallschutzplatte")],
      default="gk",
      material_uplift={"feuchtraum": (0.40, 0.70), "gipsfaser": (1.20, 2.60),
                       "schallschutz": (1.30, 3.20)},
      material_uplift_ops={"feuchtraum": ["beplankung"], "gipsfaser": ["beplankung"],
                           "schallschutz": ["beplankung"]}),
]

# innenausbau-10: sanier.de "Statiker ab 350 €" for a load-bearing wall.
# The default (tragend) now prices it; "nichttragend" drops it with the
# shoring. Documented price change (acceptance criterion): +350 € AT and DE.
STATIKER = Op("statiker", "Statiker: Bemessung des Sturzes und Freigabe (Pauschale)", "psch",
              (0.0, 0.0), kind="other", fee_net={"AT": [350, 350], "DE": [350, 350]},
              qty_from="once")


def apply(jobs) -> None:
    """Questions on the Trockenbau jobs that exist (before the answer
    prices). Defaults cost nothing."""
    import pricing
    by = {j.key: j for j in jobs}
    sw = by["trockenbau.staenderwand"]
    assert not {q.key for q in sw.guided_form} & {q.key for q in TB_QUESTIONS}
    sw.guided_form = list(sw.guided_form) + list(TB_QUESTIONS)
    sw.sources = list(sw.sources) + [DAIBAU_TB_PLATTEN]
    md = by["maurer.durchbruch"]
    assert "statiker" not in {o.key for o in md.operations}
    md.operations = list(md.operations) + [STATIKER]
    md.sources = list(md.sources) + [SANIER_WD]
    ours = [q.key for q in TB_QUESTIONS] + [q.key for j in NEW_JOBS for q in j.guided_form]
    clash = sorted(k for k in ours if k in pricing.PRICING)
    assert not clash, f"P12 question keys priced by pricing.PRICING: {clash}"


def apply_after_pricing(jobs) -> None:
    """`maurer.durchbruch/wand` is priced in `pricing.PRICING`, which writes
    the question's drops; the Statiker joins the shoring there, and the
    load-bearing answer's note says the calculation is now in the price.

    Bau audit: a wall that carries nothing needs no steel beam (180-420 €) but
    a small lintel, and the labour share goes on the breaking only."""
    md = next(j for j in jobs if j.key == "maurer.durchbruch")
    wand = next(q for q in md.guided_form if q.key == "wand")
    assert wand.drops.get("nichttragend") == ["statik"], wand.drops
    wand.drops = {**wand.drops, "nichttragend": ["statik", "statiker", "sturz"],
                  # A drywall is cut, not broken.
                  "leicht": ["statik", "statiker", "sturz", "durchbruch", "entsorgung"]}
    wand.adds = {**wand.adds, "nichttragend": ["sturz_klein"], "leicht": ["durchbruch_gk"]}
    wand.uplift_ops = {**wand.uplift_ops, "nichttragend": ["durchbruch"]}
    assert wand.note_if.get("tragend") == "statik_pflicht", wand.note_if
    wand.note_if = {**wand.note_if, "tragend": "statik_enthalten"}
