"""Catalogue Wave D: new high-demand jobs, and the forms that let five hidden
trades go on the picker (Trockenbau, Maurer, Abriss, Tischler, Umzug) and give
Polster its second driver (cov-01, inn-01, svc-17, mon-10).

**Sources.** Every source below is a dict in the shared Wave D form
(`url`, `figure`, `unit`, `as_of`, `vat`, `country`) and was opened for this
wave; the figure is what the page states, not what the catalogue made of it.
Where a page gives no VAT basis, `vat` says "unknown" and the band is used as
stated. Where only one country has a source, the other country's band is the
same figures and the job says so in `confidence` ("low").

**Answer prices.** The bands are checked at the default answers, so the
default costs nothing (`schema.validate_questions`). The other answers are
priced from the figures of the same pages where they give one (a second
Zählerplatz, Q3/Q4, a Seitenteil, an Antrieb, Sektional against Schwingtor)
and are otherwise reasoned from the physical work, like the rest of
`pricing.py`; each says which.

**Keys.** The question keys here are prefixed per job so that no bare entry
in `pricing.PRICING` (`"mass"`, `"demontage"`, `"breite"` ...) can attach a
price to them by accident; `apply` asserts it.

Not built: a Terrassendach/Carport job. No page opened for this wave prices
the Montage of a kit apart from the supply (OBI AT gives "ab 7.600 € inkl.
Montage" for a polycarbonate roof, nothing for "Bausatz bauseits"), so there
is nothing to set the hours or the two answers from.
"""
from schema import JobType as J, Operation as Op, Question as Q


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


# ── Sources opened for this wave (24.12.2026) ───────────────────────────
DAIBAU_TB = S("https://www.daibau.at/baukostenrechner/trockenbau",
              "Abgehängte Decke 42–95 €/m² (Abhängehöhe bis 12,5 cm 42–76, bis 100 cm "
              "60–95); Wandverkleidung Gipskarton einlagig 49,5–71,5, zweilagig 58,5–82,5, "
              "wasserfest einlagig 51–74 €/m²; Dämmung einbringen 6–10 €/m²; massive Wand "
              "120–200 €/m²; Trockenbauer 45–85 €/h",
              "m²", "2026-06-18", "unknown", "AT")
CI_TB_KALK = S("https://www.clean-invoice.com/trockenbau/kosten-und-kalkulation-trockenbau",
               "Vorsatzschale (Dämmung) 40–70 €/m²; Decke abhängen (Gipskarton) 50–90 €/m²; "
               "Stundensatz 40–60 € netto",
               "m²", "2026-02-11", "unknown", "DE")
CI_TB_QM = S("https://www.clean-invoice.com/wissen/allgemein/trockenbau-kosten-pro-qm",
             "Abgehängte Decke Standard 50–70 €/m² (30–120) inkl. MwSt.; nur Arbeit "
             "25–40 €/m²; Q3 +8–12, Q4 +15–25 €/m²; Dämmung +6–50 €/m²",
             "m²", "2026-03-22", "gross", "DE")
DAIBAU_DF = S("https://www.daibau.at/baukostenrechner/dachfenster",
              "Austausch 1 Fenster 900–1.500 € (Projektbeispiele); Eindeckrahmen 90–250 €/Stk "
              "(78x118 110–210); Kunststoff 55x78 170–500, 78x118 250–650, 114x140 "
              "610–950 €/Stk; elektrischer Antrieb 350–900 €/Stk",
              "Stk", "2026", "unknown", "AT")
CI_DF = S("https://www.clean-invoice.com/wissen/allgemein/dachfenster-einbauen-kosten",
          "1:1-Austausch 800–1.500 € je Fenster, gesamt inkl. Einbau 1.000–2.700; Fenster "
          "300–1.500, Eindeckrahmen 50–150, Einbau Dachdecker 300–600, Dämmung und "
          "Dampfbremse 150–250, Innenverkleidung 200–400; neue Öffnung: Sparren auswechseln "
          "300–800, Statik 200–500 €",
          "Stk", "2026-12-23", "unknown", "DE")
AH_HT = S("https://www.aroundhome.de/haustuer/preise-kosten/",
          "Tür ohne Montage: Kunststoff 1.300–3.500, Aluminium 2.000–6.500, Holz 2.500–6.000 €; "
          "Montage 300–700; Ausbau und Entsorgung 100–400; Seitenteil/Oberlicht 800–2.000; "
          "elektronisches Schloss/Türöffner 150–800; Fingerprint/Motorschloss 900–1.500 €",
          "Stk", "2026-08-14", "unknown", "DE")
CI_GT = S("https://www.clean-invoice.com/wissen/allgemein/garagentor-einbauen-lassen",
          "Sektionaltor Standard: Tor 800–1.500, Montage 500–800, 3–5 Std.; Schwingtor: Tor "
          "500–1.000, Montage 300–500, 2–3 Std.; Rolltor: Tor 1.000–2.000, Montage 400–700, "
          "3–4 Std.; Antrieb nachrüsten inkl. Montage 200–400 netto; Demontage altes Tor "
          "100–250, Entsorgung 50–150 netto; Sektionaltor gedämmt mit Antrieb: Tor "
          "1.200–2.500, Montage 600–1.000. Alle Preise netto",
          "Stk", "2026-08-17", "net", "DE")
CI_ZS = S("https://www.clean-invoice.com/lexikon/zaehlerschrank",
          "EFH (1 Zähler): Material 400–800, Montage/Arbeitszeit 800–1.500, gesamt "
          "1.500–2.500 €; MFH (4 Zähler): Material 1.000–2.000, Arbeitszeit 1.500–3.000 €",
          "Stk", "2026-02-11", "unknown", "DE")
CI_ENT = S("https://www.clean-invoice.com/entruempelung/kosten-und-kalkulation-entruempelung",
           "leicht gefüllt 20, vollgestellt 40–50, Messie 60–100 €/m² Wohnfläche; +5–10 % je "
           "Stockwerk ohne Lift; Wertanrechnung −10–30 %; Endreinigung (Beispiel 75 m²) 200 €; "
           "Sperrmüll-Container 5 m³ 250–400 €; Stundensatz 30–50 € netto",
           "m²", "2026-02-11", "unknown", "DE")
MJ_PB = S("https://meister-job.de/was-kosten-wand-aus-porenbeton/",
          "Innenwand Porenbeton 55–75 €/m² Material und Arbeit, ohne Putz; Material "
          "11,5 cm ca. 25,10 €/m², 24–25 cm 29,60–43,51 €/m²; Maurer 45–65 €/h",
          "m²", "2026-09-02", "unknown", "DE")


# ── New jobs ─────────────────────────────────────────────────────────────

DACHFENSTER = J(
    key="dachfenster.einbau", trade="dach", group="Dacharbeiten", segment="Dachdecker",
    label_de="Dachfenster tauschen oder einbauen", unit="Stk",
    # Typical size one window (was (1, 4)): the band is the price of one
    # window swapped ("total"), and the harness holds a total band to (1, 1)
    # (int-04, Wave D merge). The app opens on one window either way.
    setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    # Default: one window swapped 1:1 in the old opening, Eindeckrahmen
    # included (it comes with every new window). AT 900-1,500 (daibau,
    # Austausch 1 Fenster), DE 800-1,500 (clean-invoice, 1:1-Austausch).
    market_band_at=(900, 1500), market_band_de=(800, 1500), confidence="medium",
    sources=[DAIBAU_DF, CI_DF],
    note_keys=["element_enthalten"],
    guided_form=[
        Q("df_art", "Art", "choice", affects="variant",
          options=[("tausch", "Tausch im bestehenden Ausschnitt"),
                   ("neu", "Neueinbau, neue Öffnung im Dach")],
          default="tausch",
          note_if={"tausch": "altbauteil_entsorgung", "neu": "statik_pflicht"},
          # clean-invoice: a new opening adds Sparren auswechseln 300-800 €
          # and the inside lining (Dämmung, Dampfbremse, Verkleidung);
          # nothing comes out.
          drops={"neu": ["ausbau", "entsorgung"]},
          adds={"neu": ["oeffnung", "innenfutter"]}),
        # daibau Kunststoff 55x78 170-500, 78x118 250-650 (the default),
        # 114x140 610-950; Eindeckrahmen 90-170 / 110-210 / 140-250. As
        # shares of the job's material (window + frame).
        Q("df_groesse", "Größe", "choice", affects="variant",
          options=[("klein", "Klein, etwa 55 x 78 cm"),
                   ("standard", "Standard, etwa 78 x 118 cm"),
                   ("gross", "Groß, etwa 114 x 140 cm")],
          default="standard",
          material_uplift={"klein": (-0.35, -0.20), "gross": (0.50, 0.80)}),
        # clean-invoice: Dämmung und Dampfbremse 150-250, Innenverkleidung
        # 200-400 € — when the old lining does not survive the swap.
        Q("df_innen", "Innenverkleidung", "choice", affects="variant",
          options=[("bleibt", "Bleibt, wird angeschlossen"),
                   ("neu", "Wird erneuert (Dämmung, Dampfbremse, Verkleidung)")],
          default="bleibt", adds={"neu": ["innenfutter"]}),
        # daibau: elektrischer Antrieb 350-900 €/Stk.
        Q("df_antrieb", "Elektrischer Antrieb", "bool", affects="variant",
          default=False, adds={True: ["antrieb"]},
          note_if={True: "stromanschluss_bauseits"}),
    ],
    operations=[
        Op("ausbau", "Altes Dachfenster ausbauen", "Stk", (1.0, 1.6)),
        Op("entsorgung", "Entsorgung Altfenster", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(15, 40)),
        Op("fenster", "Dachfenster mit Eindeckrahmen", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(500, 900)),
        # clean-invoice: Einbau by the roofer 300-600 € = about 5-9 h at the
        # Dach rate; the roof side and the inner connection.
        Op("einbau", "Einsetzen, Eindeckrahmen, Anschluss Dampfbremse", "Stk", (3.4, 5.5),
           material_per_unit=(20, 45)),
        Op("oeffnung", "Dachöffnung herstellen, Sparren auswechseln", "Stk", (4.0, 8.0),
           material_per_unit=(60, 150), optional=True),
        Op("innenfutter", "Dämmung, Dampfbremse und Innenfutter", "Stk", (2.5, 4.0),
           material_per_unit=(150, 300), optional=True),
        Op("antrieb", "Elektrischer Antrieb", "Stk", (0.5, 1.0),
           material_per_unit=(350, 900), optional=True),
    ],
)

HAUSTUER = J(
    key="haustuer.tausch", trade="fenster", group="Fenster & Türen", segment="Türen- & Fensterbau",
    label_de="Haustür tauschen (Kunststoff, inkl. Tür)", unit="Stk",
    setup_hours=(0.8, 1.4), typical_size=(1, 1), band_basis="total",
    # aroundhome 14.08.2026 (DE): Kunststoff 1,300-3,500 + Montage 300-700 +
    # Ausbau und Entsorgung 100-400 = 1,700-4,600. No Austrian page opened
    # prices a Haustür, so AT carries the German figures and the job is "low".
    market_band_at=(1700, 4600), market_band_de=(1700, 4600), confidence="low",
    sources=[AH_HT],
    note_keys=["element_enthalten", "altbauteil_entsorgung", "aufmass_vor_fertigung",
               "laibung_extra"],
    guided_form=[
        # aroundhome door prices: Aluminium 2,000-6,500 and Holz 2,500-6,000
        # against Kunststoff 1,300-3,500 — about +55-90 % on the door.
        Q("ht_material", "Material", "choice", affects="variant",
          options=[("kunststoff", "Kunststoff"), ("aluminium", "Aluminium"),
                   ("holz", "Holz")],
          default="kunststoff",
          material_uplift={"aluminium": (0.50, 0.90), "holz": (0.55, 0.85)}),
        # aroundhome: Seitenteil/Oberlicht 800-2,000 €, plus its fitting.
        Q("ht_seitenteil", "Seitenteil oder Oberlicht", "bool", affects="variant",
          default=False, adds={True: ["seitenteil"]}),
        # aroundhome: elektronisches Schloss/Türöffner 150-800, Fingerprint
        # or Motorschloss 900-1,500 €.
        Q("ht_schloss", "Schloss", "choice", affects="variant",
          options=[("standard", "Mehrfachverriegelung mit Zylinder"),
                   ("elektronisch", "Elektronisches Schloss oder Türöffner"),
                   ("fingerprint", "Fingerprint oder Motorschloss")],
          default="standard",
          adds={"elektronisch": ["e_schloss"], "fingerprint": ["fp_schloss"]},
          note_if={"elektronisch": "stromanschluss_bauseits",
                   "fingerprint": "stromanschluss_bauseits"}),
        # No page opened prices the class of a house door on its own.
        Q("ht_klasse", "Einbruchschutz", "choice", affects="note",
          options=[("standard", "Ohne besondere Anforderung"), ("rc2", "RC2"),
                   ("rc3", "RC3")],
          default="standard", note_if={"rc2": "tuer_rc_aufpreis", "rc3": "tuer_rc_aufpreis"}),
    ],
    operations=[
        # aroundhome: Ausbau und Entsorgung 100-400 €.
        Op("ausbau", "Alte Haustür samt Zarge ausbauen", "Stk", (1.5, 3.0)),
        Op("entsorgung", "Entsorgung Alttür", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(15, 40)),
        Op("tuer", "Haustür Kunststoff mit Zarge und Beschlag", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(1300, 3500)),
        # aroundhome: Montage 300-700 € — setting, anchoring, sealing.
        Op("einbau", "Setzen, verankern, abdichten", "Stk", (4.0, 7.0),
           material_per_unit=(40, 90)),
        Op("seitenteil", "Seitenteil oder Oberlicht", "Stk", (1.5, 3.0),
           material_per_unit=(800, 2000), optional=True),
        Op("e_schloss", "Elektronisches Schloss", "Stk", (1.0, 2.0),
           material_per_unit=(150, 800), optional=True),
        Op("fp_schloss", "Fingerprint- oder Motorschloss", "Stk", (1.0, 2.0),
           material_per_unit=(900, 1500), optional=True),
    ],
)

GARAGENTOR = J(
    key="garagentor.tausch", trade="fenster", group="Fenster & Türen", segment="Türen- & Fensterbau",
    label_de="Garagentor tauschen (Sektionaltor, inkl. Tor)", unit="Stk",
    messy=False, setup_hours=(0.8, 1.4), typical_size=(1, 1), band_basis="total",
    # clean-invoice 17.08.2026 (DE): Sektionaltor 800-1,500 + Montage 500-800
    # + Demontage 100-250 + Entsorgung 50-150 = 1,450-2,700. AT carries the
    # German figures (herold.at's 2020 list was not used: six years old).
    market_band_at=(1450, 2700), market_band_de=(1450, 2700), confidence="low",
    sources=[CI_GT],
    note_keys=["element_enthalten", "aufmass_vor_fertigung"],
    guided_form=[
        # clean-invoice: Schwingtor 500-1,000 + 2-3 h against Sektionaltor
        # 800-1,500 + 3-5 h; Rolltor 1,000-2,000 + 3-4 h.
        Q("gt_bauart", "Torart", "choice", affects="variant",
          options=[("sektional", "Sektionaltor"), ("schwing", "Schwingtor"),
                   ("roll", "Rolltor")],
          default="sektional",
          uplift={"schwing": (-0.45, -0.35), "roll": (-0.15, -0.05)},
          material_uplift={"schwing": (-0.40, -0.30), "roll": (0.25, 0.35)}),
        # clean-invoice: gedämmtes Sektionaltor mit Antrieb 1,200-2,500. Less
        # the drive below (150-280) that is 1,050-2,220, mid 1,635 against 1,150.
        Q("gt_daemmung", "Gedämmtes Tor", "bool", affects="variant", default=False,
          material_uplift={True: (0.35, 0.50)}, material_uplift_ops={True: ["tor"]},
          ignored_if={"gt_bauart": ["schwing", "roll"]}),
        # No page prices the width step by step.
        Q("gt_breite", "Breite der Öffnung", "choice", affects="note",
          options=[("bis_3m", "Bis 3 m"), ("ueber_3m", "Über 3 m (Doppelgarage)")],
          default="bis_3m", note_if={"ueber_3m": "tor_breite_aufmass"}),
        # clean-invoice: Antrieb nachrüsten inkl. Montage 200-400 € netto.
        Q("gt_antrieb", "Elektrischer Antrieb", "bool", affects="variant",
          default=False, adds={True: ["antrieb"]},
          note_if={True: "stromanschluss_bauseits"}),
        Q("gt_alttor", "Altes Tor ausbauen und entsorgen", "bool", affects="variant",
          default=True, drops={False: ["demontage", "entsorgung"]},
          note_if={True: "altbauteil_entsorgung"}),
    ],
    operations=[
        # Demontage 100-250 € netto at the Fenster rate.
        Op("demontage", "Altes Tor demontieren", "Stk", (1.8, 3.0)),
        Op("entsorgung", "Entsorgung Alttor", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(50, 150)),
        Op("tor", "Sektionaltor mit Zarge und Beschlag", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(800, 1500)),
        # Montage 500-800 €, 3-5 h on site for two fitters.
        Op("montage", "Tor montieren und einstellen (zwei Monteure)", "Stk", (6.0, 9.0),
           material_per_unit=(20, 50)),
        Op("antrieb", "Antrieb montieren und einstellen", "Stk", (1.0, 1.5),
           material_per_unit=(150, 280), optional=True),
    ],
)

TB_DECKE = J(
    key="trockenbau.decke_abhaengen", trade="trockenbau",
    group="Trockenbau & Verputzen", segment="Trockenbauer",
    label_de="Decke abhängen (Gipskarton)", unit="m2",
    setup_hours=(1.0, 1.8), typical_size=(10, 40),
    # AT 42-76: daibau, Abhängehöhe bis 12.5 cm (the default). DE 50-90:
    # clean-invoice Kalkulation (Decke abhängen, Gipskarton); the same site's
    # 2026 article gives 50-70 gross for a standard ceiling.
    market_band_at=(42, 76), market_band_de=(50, 90), confidence="medium",
    sources=[DAIBAU_TB, CI_TB_KALK, CI_TB_QM],
    guided_form=[
        # daibau: bis 100 cm 60-95 against bis 12.5 cm 42-76 €/m² — longer
        # hangers, a level line set lower, more profile.
        Q("tbd_hoehe", "Abhängehöhe", "choice", affects="variant",
          options=[("direkt", "Bis 12,5 cm, Direktabhänger"),
                   ("abgehaengt", "Bis 100 cm, Noniusabhänger")],
          default="direkt",
          uplift={"abgehaengt": (0.20, 0.35)},
          uplift_ops={"abgehaengt": ["unterkonstruktion", "beplankung", "spachteln",
                                     "daemmung", "q3", "q4"]},
          material_uplift={"abgehaengt": (0.25, 0.45)},
          material_uplift_ops={"abgehaengt": ["unterkonstruktion", "beplankung", "spachteln",
                                              "daemmung", "q4"]}),
        # daibau: Dämmung einbringen 6-10 €/m² (labour); material as on the
        # Ständerwand.
        Q("tbd_daemmung", "Dämmung einlegen", "bool", affects="variant",
          default=False, adds={True: ["daemmung"]}),
        # clean-invoice: Q3 +8-12, Q4 +15-25 €/m².
        Q("tbd_qstufe", "Oberflächengüte", "choice", affects="variant",
          options=[("q2", "Q2, für Raufaser oder Strukturputz"),
                   ("q3", "Q3, für glatte Anstriche"),
                   ("q4", "Q4, für Streiflicht und Glanz")],
          default="q2", adds={"q3": ["q3"], "q4": ["q3", "q4"]}),
        # clean-invoice (gross): Gipskarton 3-5, Feuchtraum 6-9 €/m².
        Q("tbd_platte", "Plattenart", "choice", affects="variant",
          options=[("gk", "Gipskarton"), ("feuchtraum", "Gipskarton imprägniert (Feuchtraum)")],
          default="gk", material_uplift={"feuchtraum": (0.40, 0.70)},
          material_uplift_ops={"feuchtraum": ["beplankung"]}),
        Q("tbd_spots", "Ausschnitte für Spots oder Lampen", "number", unit="Stk",
          affects="variant", default=0),
        # clean-invoice: Revisionsklappe +30-80 € gross.
        Q("tbd_revision", "Revisionsklappen", "number", unit="Stk", affects="variant",
          default=0),
        Q("tbd_altdecke", "Alte Deckenverkleidung vorher abbrechen", "bool", affects="variant",
          default=False, adds={True: ["altdecke"]}, note_if={True: "asbest_altbau"}),
    ],
    operations=[
        Op("altdecke", "Alte Deckenverkleidung abbrechen und entsorgen", "m2", (0.18, 0.30),
           debris_kg_per_unit=(12, 22), debris_type="baumischabfall", optional=True),
        Op("spots", "Ausschnitt für Spot oder Lampe", "Stk", (0.10, 0.20),
           qty_from="tbd_spots"),
        Op("revision", "Revisionsklappe einbauen", "Stk", (0.25, 0.50),
           material_per_unit=(12, 30), qty_from="tbd_revision"),
        Op("unterkonstruktion", "Unterkonstruktion mit Abhängern", "m2", (0.20, 0.30),
           material_per_unit=(5.0, 8.0)),
        Op("beplankung", "Gipskarton beplanken (Decke)", "m2", (0.20, 0.30),
           material_per_unit=(4.0, 7.0), waste_factor=0.10),
        Op("spachteln", "Spachteln Q2", "m2", (0.12, 0.18),
           material_per_unit=(1.2, 2.2)),
        Op("daemmung", "Dämmung einlegen", "m2", (0.08, 0.14),
           material_per_unit=(3.5, 6.5), optional=True),
        Op("q3", "Zusatzspachtelung Q3", "m2", (0.14, 0.20), optional=True),
        Op("q4", "Vollflächig spachteln Q4", "m2", (0.14, 0.28),
           material_per_unit=(1.0, 2.0), optional=True),
    ],
)

TB_VORSATZ = J(
    key="trockenbau.vorsatzschale", trade="trockenbau",
    group="Trockenbau & Verputzen", segment="Trockenbauer",
    label_de="Vorsatzschale (Gipskarton, gedämmt)", unit="m2",
    setup_hours=(1.0, 1.8), typical_size=(8, 30),
    # AT 49.5-71.5: daibau Wandverkleidung Gipskarton einlagig. DE 40-70:
    # clean-invoice Vorsatzschale (Dämmung).
    market_band_at=(49.5, 71.5), market_band_de=(40, 70), confidence="medium",
    sources=[DAIBAU_TB, CI_TB_KALK],
    guided_form=[
        Q("tbv_daemmung", "Dämmung", "bool", affects="variant",
          default=True, drops={False: ["daemmung"]}),
        # daibau: zweilagig 58.5-82.5 against einlagig 49.5-71.5 €/m².
        Q("tbv_lagen", "Beplankung", "choice", affects="variant",
          options=[("einlagig", "Einlagig"), ("zweilagig", "Zweilagig")],
          default="einlagig", adds={"zweilagig": ["beplankung2"]}),
        # daibau: wasserfest einlagig 51-74 against 49.5-71.5 €/m² — the
        # impregnated board, on the material.
        Q("tbv_feuchtraum", "Feuchtraum (imprägnierte Platten)", "bool", affects="variant",
          default=False, material_uplift={True: (0.08, 0.15)}),
        Q("tbv_qstufe", "Oberflächengüte", "choice", affects="variant",
          options=[("q2", "Q2, für Fliesen oder Raufaser"),
                   ("q3", "Q3, für glatte Anstriche"),
                   ("q4", "Q4, für Streiflicht und Glanz")],
          default="q2", adds={"q3": ["q3"], "q4": ["q3", "q4"]}),
    ],
    operations=[
        Op("unterkonstruktion", "Unterkonstruktion (CW/UW-Profile)", "m2", (0.17, 0.27),
           material_per_unit=(4.0, 7.0)),
        Op("daemmung", "Dämmung einlegen", "m2", (0.06, 0.12),
           material_per_unit=(3.5, 6.5)),
        Op("beplankung", "Gipskarton beplanken", "m2", (0.14, 0.22),
           material_per_unit=(3.5, 6.0), waste_factor=0.08),
        Op("beplankung2", "Zweite Lage beplanken", "m2", (0.10, 0.16),
           material_per_unit=(3.5, 6.0), waste_factor=0.08, optional=True),
        Op("spachteln", "Spachteln Q2", "m2", (0.10, 0.16),
           material_per_unit=(1.2, 2.2)),
        Op("q3", "Zusatzspachtelung Q3", "m2", (0.12, 0.18), optional=True),
        Op("q4", "Vollflächig spachteln Q4", "m2", (0.12, 0.25),
           material_per_unit=(1.0, 2.0), optional=True),
    ],
)

ZAEHLERSCHRANK = J(
    key="elektrik.zaehlerschrank", trade="elektrik", group="Elektrik", segment="Elektriker",
    label_de="Zählerschrank erneuern (Einfamilienhaus)", unit="Stk",
    messy=False, setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    # DE only: clean-invoice, EFH with one meter 1,500-2,500 €. The Austrian
    # Zählerplatz follows the Netzbetreiber's own rules and no Austrian page
    # was found, so the AT band is empty and the job prices no AT band check.
    market_band_at=None, market_band_de=(1500, 2500), confidence="low",
    sources=[CI_ZS],
    note_keys=["abschaltung", "netzanmeldung", "altanlage_unbekannt"],
    guided_form=[
        # clean-invoice: 4 meters 1,000-2,000 material and 1,500-3,000 labour
        # against 1 meter 400-800 and 800-1,500 — per extra Zählerplatz about
        # 200-400 € material and 230-500 € labour.
        Q("zs_zusatz", "Weitere Zählerplätze", "number", unit="Stk",
          affects="variant", default=0),
        # As on `elektrik.verteiler` (elek-07 review: 0.5 h, 120-250 €).
        # Elektrik audit: in the price by default. DEHN DS273 (11/2021),
        # question 21: a new or renewed Zählerplatz gets one (Germany, the
        # only country this job has a band in).
        Q("zs_uess", "Überspannungsschutz einbauen?", "bool", affects="variant",
          default=True, drops={False: ["uess"]}, note_if={False: "uess_de"}),
    ],
    operations=[
        Op("demontage", "Alten Zählerschrank demontieren", "Stk", (1.5, 2.5),
           debris_kg_per_unit=(15, 30), debris_type="metall"),
        Op("schrank", "Zählerschrank mit Zählerplatz und Verteilerfeld", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(400, 800)),
        Op("montage", "Setzen, Hauptleitungen und Stromkreise umklemmen", "Stk", (6.0, 9.0),
           material_per_unit=(40, 100)),
        Op("pruefung", "Prüfung, Protokoll und Anmeldung beim Netzbetreiber", "Stk", (1.0, 2.0)),
        Op("zusatz", "Weiterer Zählerplatz", "Stk", (3.0, 5.0),
           material_per_unit=(200, 400), qty_from="each:zs_zusatz"),
        Op("uess", "Überspannungsschutz Typ 1+2", "Stk", (0.5, 0.5),
           material_per_unit=(120, 250)),
    ],
)

NEW_JOBS = [DACHFENSTER, HAUSTUER, GARAGENTOR, TB_DECKE, TB_VORSATZ, ZAEHLERSCHRANK]


# ── Forms for the trades that go on the picker (inn-01, svc-17, mon-10) ──
#
# Appended to what the job already asks. Reasoned unless a figure is named.
FORMS: dict[str, list] = {
    # Thickness is the tonnage and the breaking time: 5-7 cm cement screed is
    # 100-145 kg/m² (the default), 3-5 cm about two thirds, 8-10 cm about
    # 1.5x. Under-floor heating pipes are taken out by hand round the loops.
    "abriss.estrich": [
        Q("ae_dicke", "Estrichdicke", "choice", affects="variant",
          options=[("duenn", "Bis 5 cm"), ("normal", "5 bis 8 cm"),
                   ("dick", "Über 8 cm")],
          default="normal",
          uplift={"duenn": (-0.25, -0.15), "dick": (0.25, 0.45)},
          debris_uplift={"duenn": (-0.35, -0.25), "dick": (0.30, 0.50)}),
        Q("ae_fbh", "Fußbodenheizung im Estrich", "bool", affects="variant",
          default=False, uplift={True: (0.20, 0.40)}),
    ],
    # A 24 cm wall is twice the brick of the 10-12 cm default (140-175
    # kg/m²) and noticeably more breaking; a plasterboard wall (`wandart`)
    # takes its own operation.
    "abriss.nichttragende_wand": [
        Q("an_dicke", "Wanddicke", "choice", affects="variant",
          options=[("bis_12", "Bis 12 cm"), ("bis_25", "12 bis 25 cm")],
          default="bis_12",
          ignored_if={"wandart": ["staenderwand"]},
          uplift={"bis_25": (0.50, 0.90)}, uplift_ops={"bis_25": ["abbruch"]},
          debris_uplift={"bis_25": (0.80, 1.10)}),
        # A stud wall is not measured in thickness but in layers of board
        # (estimate: a second layer is about 20 kg/m² more on both sides).
        Q("an_lagen", "Beplankung der Ständerwand", "choice", affects="variant",
          options=[("einfach", "Einfach beplankt"), ("doppelt", "Doppelt beplankt")],
          default="einfach", ignored_if={"wandart": ["mauerwerk"]},
          uplift={"doppelt": (0.25, 0.45)}, uplift_ops={"doppelt": ["rueckbau_gk"]},
          debris_uplift={"doppelt": (0.60, 0.80)}),
        Q("an_streifen", "Streifen an Wand, Boden und Decke schließen", "number", unit="lfm",
          affects="variant", default=0),
    ],
    # Bau audit: clean-invoice Wanddurchbruch, a beam of about 3 m (HEB 200)
    # fitted 850-1,400 €, a load-bearing wall with a 2.5 m opening all in
    # 3,100-5,000 €; sanier.de, concrete at least +80 €, disposal at least
    # 100 €/m². The wall's share of the breaking time is an estimate.
    # A wide opening (up to 2.5 m) is a longer lintel, more breaking and
    # more rubble than a door opening; sanier.de prices the labour per m².
    "maurer.durchbruch": [
        Q("md_breite", "Breite der Öffnung", "choice", affects="variant",
          options=[("tuer", "Türbreite, bis 1 m"), ("breit", "Breit, bis 2,5 m"),
                   ("sehr_breit", "Sehr breit, 2,5 bis 4 m")],
          default="tuer",
          uplift={"breit": (0.50, 0.90), "sehr_breit": (0.80, 1.20)},
          uplift_ops={k: ["statik", "durchbruch", "sturz", "sturz_klein", "durchbruch_gk",
                          "laibung"] for k in ("breit", "sehr_breit")},
          material_uplift={"breit": (0.90, 1.60), "sehr_breit": (1.60, 2.60)},
          material_uplift_ops={k: ["sturz", "sturz_klein", "durchbruch_gk", "laibung",
                                   "entsorgung"] for k in ("breit", "sehr_breit")},
          op_labels={"sehr_breit": {"sturz": "Stahlträger (HEB) einbauen"}}),
        Q("md_wandart", "Wandmaterial", "choice", affects="variant",
          options=[("ziegel", "Ziegel oder Porenbeton"), ("beton", "Beton")],
          default="ziegel", uplift={"beton": (0.60, 1.00)},
          uplift_ops={"beton": ["durchbruch"]}, ignored_if={"wand": ["leicht"]}),
        Q("md_dicke", "Wandstärke", "choice", affects="variant",
          options=[("bis_25", "Bis 25 cm"), ("bis_40", "25 bis 40 cm"),
                   ("bis_60", "40 bis 60 cm")],
          default="bis_25", ignored_if={"wand": ["leicht"]},
          uplift={"bis_40": (0.30, 0.50), "bis_60": (0.70, 1.10)},
          uplift_ops={k: ["durchbruch", "laibung"] for k in ("bis_40", "bis_60")},
          material_uplift={"bis_40": (0.50, 0.70), "bis_60": (1.10, 1.50)},
          material_uplift_ops={k: ["entsorgung", "sturz", "sturz_klein"]
                               for k in ("bis_40", "bis_60")}),
    ],
    # meister-job: 11.5 cm Porenbeton about 25.10 €/m² of material, 24-25 cm
    # 29.60-43.51 €/m².
    "maurer.wand_mauern": [
        Q("mw_dicke", "Wanddicke", "choice", affects="variant",
          options=[("d115", "11,5 cm"), ("d175", "17,5 cm"), ("d240", "24 cm")],
          default="d115",
          uplift={"d175": (0.10, 0.20), "d240": (0.20, 0.35)},
          uplift_ops={k: ["mauern"] for k in ("d175", "d240")},
          material_uplift={"d175": (0.10, 0.25), "d240": (0.25, 0.60)},
          material_uplift_ops={k: ["mauern"] for k in ("d175", "d240")}),
        # clean-invoice, material of a 24 cm wall: Ytong 28-42, Kalksandstein
        # 22-34 €/m²; wall complete Porenbeton 55-90, KS 60-100, Poroton
        # 70-120, so the heavier brick is the slower one.
        Q("mw_stein", "Stein", "choice", affects="variant",
          options=[("porenbeton", "Porenbeton"), ("ks", "Kalksandstein"),
                   ("ziegel", "Ziegel")],
          default="porenbeton",
          uplift={"ks": (0.15, 0.30), "ziegel": (0.15, 0.30)},
          uplift_ops={k: ["mauern"] for k in ("ks", "ziegel")},
          material_uplift={"ks": (-0.25, -0.15), "ziegel": (0.10, 0.30)},
          material_uplift_ops={k: ["mauern"] for k in ("ks", "ziegel")}),
        # clean-invoice: Sturz +30-60 €/lfm.
        Q("mw_tueren", "Türöffnungen mit Sturz", "number", unit="Stk",
          affects="variant", default=0),
        Q("mw_putz", "Verputzen", "choice", affects="variant",
          options=[("beidseitig", "Beidseitig verputzen"),
                   ("ohne", "Ohne Putz, Folgegewerk")],
          default="beidseitig", drops={"ohne": ["verputzen"]}),
    ],
    # A bank that stays in (new building) has nothing to break out; a deeper
    # bank is more stone.
    "steinmetz.fensterbank": [
        Q("sf_alt", "Alte Fensterbank ausbauen", "bool", affects="variant",
          default=True, drops={False: ["demontage"]}),
        Q("sf_tiefe", "Tiefe", "choice", affects="variant",
          options=[("bis_25", "Bis 25 cm"), ("ueber_25", "Über 25 cm")],
          default="bis_25", material_uplift={"ueber_25": (0.30, 0.60)},
          uplift={"ueber_25": (0.05, 0.15)}),
    ],
    # clean-invoice (Entrümpelung, 11.02.2026): usable furniture and
    # appliances reduce the price by 10-30 % (of the whole price: 28-80 % of the
    # clearing line, the only one the answer may move; Montage audit); an Endreinigung (example
    # 75 m²) 200 €. How full the flat is is the `fuellgrad` axis, the floor
    # is `ue_stock` (wide3.py).
    "umzug.entruempelung": [
        Q("ue_wert", "Verwertbare Möbel und Geräte", "choice", affects="variant",
          options=[("keine", "Keine nennenswerten"),
                   ("einige", "Einige, werden angerechnet")],
          default="keine", uplift={"einige": (-0.80, -0.28)},
          uplift_ops={"einige": ["raeumen"]},
          op_labels={"einige": {
              "raeumen": "Räumen und tragen, abzüglich Wertanrechnung"}}),
        Q("ue_besenrein", "Besenreine Übergabe", "bool", affects="variant",
          default=False, adds={True: ["besenrein"]}),
    ],
    # The default is the 3-Sitzer (the job's sources: hausjournal,
    # meister-job); a 2-Sitzer is about a third less fabric and work, a corner
    # sofa about half again (reasoned).
    "polster.sofa": [
        Q("ps_groesse", "Größe", "choice", affects="variant",
          options=[("zwei", "2-Sitzer"), ("drei", "3-Sitzer"),
                   ("ecke", "Ecksofa oder Wohnlandschaft")],
          default="drei",
          uplift={"zwei": (-0.30, -0.20), "ecke": (0.40, 0.70)},
          material_uplift={"zwei": (-0.30, -0.20), "ecke": (0.40, 0.70)},
          material_uplift_ops={a: ["stoff", "polstermaterial"] for a in ("zwei", "ecke")}),
    ],
    # The job's own source, clean-invoice (Tür einbauen, 02/2026): CPL
    # komplett 250-450, furniert 400-700 € — on the leaf and frame about
    # +45-70 %. Weißlack and the Sondermaß (as `pricing.PRICING["mass"]`) are
    # reasoned.
    "tischler.innentuer": [
        Q("ti_ausfuehrung", "Ausführung", "choice", affects="variant",
          options=[("cpl", "CPL oder Dekor"), ("furniert", "Echtholz furniert"),
                   ("lack", "Weißlack")],
          default="cpl",
          # Holz audit: the page's leaf prices (gross) CPL 120-250, furniert
          # 250-500: the difference of the mids, net, over 267 € of material.
          material_uplift={"furniert": (0.50, 0.70), "lack": (0.20, 0.40)}),
        Q("ti_mass", "Maße", "choice", affects="variant",
          options=[("standard", "Standardmaß"),
                   ("sondermass", "Sondermaß oder Altbauöffnung")],
          default="standard",
          uplift={"sondermass": (0.20, 0.45)},
          material_uplift={"sondermass": (0.15, 0.35)}),
        Q("ti_alttuer", "Alte Tür und Zarge ausbauen und entsorgen", "bool",
          affects="variant", default=True, drops={False: ["demontage", "entsorgung"]},
          note_if={True: "altbauteil_entsorgung"}),
    ],
    # The job's own source, clean-invoice (Einbauschrank, 02/2026): Basic
    # 500-1,000, Standard 1,000-1,800, Premium 1,800-3,000 €/lfm. A
    # Dachschräge is cut to the slope on every carcass (reasoned).
    "tischler.einbauschrank": [
        Q("te_ausfuehrung", "Ausführung", "choice", affects="variant",
          options=[("basic", "Basic: Melaminplatte, Einlegeböden, Drehtüren"),
                   ("standard", "Standard: MDF lackiert, Schubladen"),
                   ("premium", "Premium: Massivholz oder Furnier")],
          default="standard",
          # Holz audit: the page's mids are 750 / 1,400 / 2,400 €/lfm, 0.54 and
          # 1.71 of Standard. The workshop follows the answer now.
          uplift={"basic": (-0.45, -0.35), "premium": (0.55, 0.75)},
          uplift_ops={a: ["fertigung", "montage"] for a in ("basic", "premium")},
          material_uplift={"basic": (-0.55, -0.45), "premium": (0.70, 0.95)},
          material_uplift_ops={a: ["korpus"] for a in ("basic", "premium")}),
        Q("te_schraege", "Dachschräge", "bool", affects="variant",
          default=False, uplift={True: (0.20, 0.40)},
          uplift_ops={True: ["fertigung", "montage"]},
          material_uplift={True: (0.10, 0.20)}, material_uplift_ops={True: ["korpus"]}),
        Q("te_schiebe", "Schiebetüren statt Drehtüren", "number", unit="Stk",
          affects="variant", default=0),
        Q("te_laden", "Zusätzliche Schubladen", "number", unit="Stk", affects="variant",
          default=0),
        Q("te_led", "LED-Leuchten im Schrank", "number", unit="Stk", affects="variant",
          default=0),
    ],
}

# Operations the new answers add to existing jobs. Optional: off unless the
# answer is given, so no default price moves.
EXTRA_OPS: dict[str, list] = {
    # clean-invoice: Endreinigung 200 € in the example; 4-6 h at the Umzug
    # rate.
    "umzug.entruempelung": [
        Op("besenrein", "Besenreine Übergabe", "psch", (4.0, 6.0), optional=True,
           qty_from="once"),
    ],
}

# Sources added to existing jobs (the form above rests on them).
EXTRA_SOURCES: dict[str, list] = {
    "trockenbau.staenderwand": [DAIBAU_TB, CI_TB_QM],
    "umzug.entruempelung": [CI_ENT],
    # The DE band (55-115 incl. plaster both sides) is unchanged: meister-job
    # 55-75, clean-invoice Porenbeton 55-90 €/m² for the wall without plaster.
    # Bau audit: the Austrian pages say 120-200 and 150-220 €/m² (daibau), far
    # above what this job prices, so AT shows no range.
    "maurer.wand_mauern": [MJ_PB, DAIBAU_TB],
}

# mon-10: one job per real service. The folded jobs stay in the file and
# resolve by key (a saved quote may cite them); they leave the picker.
SUPERSEDED = {
    # A Regiestunde of furniture assembly is `montage.stunde`, an hourly job
    # with its own sources and form; Kaufmöbel per piece are `montage.moebel`.
    "tischler.moebelmontage": "montage.stunde",
    # Both "Küche montieren (Möbel bauseits)": `montage.kueche` has the
    # form (shape, appliances, worktop, flat-pack) and since Wave C prices
    # the old kitchen's tear-out from `kueche.demontage` (`altkueche`).
    "kueche.montage": "montage.kueche",
    "kueche.demontage": "montage.kueche",
}


# `maurer.wand_mauern` claimed "medium" with no source. The two opened now
# disagree with each other and only bracket the band, so "low".
CONFIDENCE = {"maurer.wand_mauern": "low"}


def apply(jobs) -> None:
    """Attach the forms, operations, sources and supersessions above."""
    import pricing
    by = {j.key: j for j in jobs}
    named = (set(FORMS) | set(EXTRA_OPS) | set(EXTRA_SOURCES) | set(SUPERSEDED)
             | set(CONFIDENCE))
    missing = sorted(named - set(by))
    assert not missing, f"newbuild names jobs that do not exist: {missing}"
    for key, ops in EXTRA_OPS.items():
        have = {o.key for o in by[key].operations}
        assert not have & {o.key for o in ops}, key
        by[key].operations = list(by[key].operations) + list(ops)
    for key, qs in FORMS.items():
        have = {q.key for q in by[key].guided_form}
        assert not have & {q.key for q in qs}, key
        by[key].guided_form = list(by[key].guided_form) + list(qs)
    for key, src in EXTRA_SOURCES.items():
        by[key].sources = list(by[key].sources) + list(src)
    for key, conf in CONFIDENCE.items():
        by[key].confidence = conf
    for key, to in SUPERSEDED.items():
        assert to in by, to
        by[key].hidden = True
        by[key].superseded_by = to
    # No bare pricing entry may reach a Wave D question (see the docstring).
    ours = [q.key for qs in FORMS.values() for q in qs]
    ours += [q.key for j in NEW_JOBS for q in j.guided_form]
    clash = sorted(k for k in ours if k in pricing.PRICING)
    assert not clash, f"Wave D question keys priced by pricing.PRICING: {clash}"
