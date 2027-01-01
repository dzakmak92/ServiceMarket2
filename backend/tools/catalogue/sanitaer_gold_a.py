"""Catalogue Wave E P08-data-sanitaer, part A: bathroom objects and the small
Austrian Installateur jobs.

The Vorwand on the WC swap (sanitaer-01), the small jobs the Austrian price
radar lists one by one (sanitaer-15: Eckventil, Siphon, undichte Armatur,
Bidet), the kitchen sink and tap (sanitaer-16), a shower tray swap
(sanitaer-11) and the Gäste-WC (sanitaer-04).

Sources, countries, answers and keys follow the rules in the docstring of
`sanitaer_gold_b.py`: structured dicts from pages opened 24.12.2026, a band
only where a page prices the country, the default answer costs nothing, and
question keys prefixed per job.
"""
from schema import JobType as J, Operation as Op, Question as Q
from sanitaer_gold_b import S

G, SEG = "Sanitär", "Sanitär- / Klempner"

# ── Pages opened for this package (24.12.2026) ───────────────────────────
DAIBAU_KL = S("https://www.daibau.at/baukostenrechner/klempner",
              "Eckventil austauschen 70–210 €/kpl; Siphon austauschen 80–240 €/kpl; undichte "
              "Armatur reparieren 80–300 €/kpl; Bidet montieren/austauschen 320–790 €/kpl; "
              "Küchenspüle und Armatur montieren/austauschen 290–1.020 €/kpl; Vorwand: "
              "Lieferung UP-Spülkasten mit Vorwandelement 150–330, Lieferung "
              "Betätigungsplatte 30–180, Montage 180–390, gesamt 360–900 €/kpl",
              "Stk", "2026-03-26", "unknown", "AT")
DAIBAU_BAD = S("https://www.daibau.at/baukostenrechner/badsanierung",
               "Duschtasse komplett 300–1.500 € (Lieferung 95–730, Montage 150–600); Badewanne "
               "oder Duschtasse entfernen 100–160 €",
               "Stk", "2025-11-28", "unknown", "AT")
SH_BKI = S("https://www.schwaebisch-hall.de/gut-zu-wissen/modernisieren/badsanierung-kosten.html",
           "BKI (Stand 3. Quartal 2026, netto): Duschwanne 80x80 komplett ca. 1.495 €/Stk, "
           "Duschwanne abbrechen ca. 125 €/Stk; Rechner (Stand 9/2025): Duschwanne 910 € "
           "+ 200 € Arbeitslohn",
           "Stk", "2025-09-04", "net", "DE")
CI_GWC = S("https://www.clean-invoice.com/wissen/allgemein/gaeste-wc-renovieren-kosten",
           "Gäste-WC Teilsanierung 2.500–5.000 €, Komplettsanierung 4.000–8.000 €; Stand-WC "
           "Mittelklasse 300–600, Waschbecken mit Unterschrank 500–1.000, Armatur 100–300 €; "
           "Vorwandelement Material 200–400, Einbau 300–600 €; neue Fliesen (2,5 m²) "
           "1.000–1.800, alte Fliesen entfernen 300–500 €; Elektro 150–500, Maler 50–150 €; "
           "Umbau Stand- auf Wand-WC gesamt 1.000–2.000 €",
           "Stk", "2026-04-07", "unknown", "DE")


# ── sanitaer-01: the Vorwand on a Stand-WC to wall-hung conversion ───────
#
# Before, "Stand-WC auf wandhängend umbauen" was 60-110 % on the hours and
# 50-100 % on the material of a ceramic swap, so the Vorwand disappeared with
# the ceramic when the customer supplied the WC (the material uplift scaled
# the ceramic line it was carried on). Now it is the lines themselves, from
# daibau's Vorwand row (AT): Lieferung UP-Spülkasten mit Vorwandelement
# 150-330, Betätigungsplatte 30-180, Montage 180-390 (= 1.8-3.9 h at the AT
# rate). clean-invoice (DE) prices the moving of the connections on top
# ("Umbau Stand- auf Wand-WC" 300-500 inside its 1,000-2,000 total), about
# 2.0-3.5 h with fittings. `trades.py` adds them by answer.
WC_VORWAND_OPS = [
    Op("vorwandelement", "Vorwandelement mit Unterputz-Spülkasten", "Stk", (0.0, 0.0),
       kind="material", material_per_unit=(150, 330), optional=True),
    Op("betaetigungsplatte", "Betätigungsplatte", "Stk", (0.0, 0.0), kind="material",
       material_per_unit=(30, 180), optional=True),
    Op("vorwand_montage", "Vorwandelement setzen, befestigen und anschließen", "Stk",
       (1.8, 3.9), optional=True),
    Op("anschluss_umbau", "Abwasser- und Wasseranschluss vom Boden in die Wand umlegen", "Stk",
       (2.0, 3.5), material_per_unit=(30, 80), optional=True),
]
# The band of the converted WC. AT: the swap band plus daibau's Vorwand
# 360-900 = 960-2,413. DE: clean-invoice "Umbau Stand- auf Wand-WC" in total
# 1,000-2,000 (VAT not stated).
# A new concealed cistern (audit): AT the same sum; DE the swap 176-840 plus
# clean-invoice's Vorwandelement 200-400 and Einbau 300-600 = 676-1,840.
WC_UMBAU_BAND = {"montageart": {"umbau_wandhaengend": {"AT": (960, 2413), "DE": (1000, 2000)}},
                 "spuelkasten": {"unterputz_neu": {"AT": (960, 2413), "DE": (676, 1840)}}}


# ── sanitaer-15: the small Austrian jobs ─────────────────────────────────
ECKVENTIL = J(
    key="sanitaer.eckventil", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Eckventil tauschen", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    # daibau: Eckventil austauschen 70-210 €/kpl. AT only.
    market_band_at=(70, 210), confidence="medium",
    sources=[DAIBAU_KL],
    note_keys=[],
    guided_form=[
        Q("ev_absperr", "Funktionierendes Absperrventil vor dem Eckventil?", "bool",
          affects="note", default=True, note_if={False: "kein_absperrventil"}),
    ],
    operations=[
        Op("tausch", "Wasser absperren, Eckventil tauschen, Dichtheit prüfen", "Stk", (0.4, 0.7)),
        Op("ventil", "Eckventil mit Anschlussschlauch", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(15, 40)),
    ],
)

SIPHON = J(
    key="sanitaer.siphon", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Siphon tauschen", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    # daibau: Siphon austauschen 80-240 €/kpl. AT only.
    market_band_at=(80, 240), confidence="medium",
    sources=[DAIBAU_KL],
    note_keys=[],
    guided_form=[],
    operations=[
        Op("tausch", "Alten Siphon abbauen, neuen montieren, Dichtheit prüfen", "Stk", (0.5, 0.9)),
        Op("siphon", "Siphon mit Dichtungen", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(15, 50)),
    ],
)

ARMATUR_REPARATUR = J(
    key="sanitaer.armatur_reparatur", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Undichte Armatur reparieren", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    # daibau: Undichte Armatur reparieren 80-300 €/kpl. AT only.
    market_band_at=(80, 300), confidence="medium",
    sources=[DAIBAU_KL],
    note_keys=["armatur_reparatur_tausch"],
    guided_form=[],
    operations=[
        Op("reparatur", "Armatur zerlegen, Kartusche bzw. Oberteil und Dichtungen tauschen",
           "Stk", (0.6, 1.2)),
        Op("teile", "Kartusche, Oberteil oder Dichtungen", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(15, 60)),
    ],
)

BIDET = J(
    key="sanitaer.bidet", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Bidet montieren oder tauschen", unit="Stk",
    setup_hours=(0.5, 0.8), typical_size=(1, 1), band_basis="total",
    # daibau: Bidet montieren/austauschen 320-790 €/kpl (the page's text
    # says 320-750). AT only.
    market_band_at=(320, 790), confidence="medium",
    sources=[DAIBAU_KL],
    note_keys=[],
    guided_form=[
        Q("bi_art", "Tausch oder neu?", "choice", affects="variant",
          options=[("tausch", "Altes Bidet wird getauscht"),
                   ("neu", "Neues Bidet, Anschlüsse sind da")],
          default="tausch", drops={"neu": ["demontage"]},
          note_if={"tausch": "altgeraet_entsorgung"}),
        Q("bi_liefert", "Wer liefert Bidet und Armatur?", "choice", affects="variant",
          options=[("installateur", "Installateur liefert"), ("kunde", "Kunde stellt bei")],
          default="installateur", drops={"kunde": ["keramik", "armatur"]},
          note_if={"kunde": "produkt_bauseits"}),
    ],
    operations=[
        Op("demontage", "Altes Bidet demontieren", "Stk", (0.3, 0.6),
           debris_kg_per_unit=(15, 25)),
        Op("keramik", "Bidet-Keramik", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(120, 300)),
        # daibau: Lieferung 150-430 including the tap.
        Op("armatur", "Bidetarmatur", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(30, 130)),
        Op("montage", "Bidet montieren, Armatur und Ablauf anschließen", "Stk", (1.2, 2.0),
           material_per_unit=(20, 50)),
    ],
)

# ── sanitaer-16: kitchen sink and tap ────────────────────────────────────
KUECHENANSCHLUSS = J(
    key="sanitaer.kuechenanschluss", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Küchenspüle und Armatur anschließen", unit="Stk",
    setup_hours=(0.5, 0.8), typical_size=(1, 1), band_basis="total",
    # daibau: Küchenspüle und Armatur montieren/austauschen 290-1,020 €/kpl.
    # Default: sink and tap supplied by the installer. AT only.
    market_band_at=(290, 1020), confidence="medium",
    sources=[DAIBAU_KL],
    note_keys=["altgeraet_entsorgung", "kueche_ausschnitt"],
    guided_form=[
        Q("ka_liefert", "Wer liefert Spüle und Armatur?", "choice", affects="variant",
          options=[("installateur", "Installateur liefert"), ("kunde", "Kunde stellt bei")],
          default="installateur", drops={"kunde": ["spuele", "armatur"]},
          note_if={"kunde": "produkt_bauseits"}),
    ],
    operations=[
        Op("demontage", "Alte Spüle und Armatur abbauen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(8, 15)),
        Op("spuele", "Einbauspüle", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(100, 300)),
        Op("armatur", "Küchenarmatur", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(60, 250)),
        Op("montage", "Spüle einsetzen, Armatur, Eckventile und Siphon anschließen", "Stk",
           (2.0, 3.5), material_per_unit=(20, 50)),
    ],
)

# ── sanitaer-11: shower tray swap ────────────────────────────────────────
DUSCHWANNE = J(
    key="sanitaer.duschwanne_tausch", trade="sanitaer", group=G, segment=SEG,
    label_de="Duschwanne tauschen", unit="Stk",
    setup_hours=(0.8, 1.2), typical_size=(1, 1), band_basis="total",
    # AT: daibau Badsanierung — Duschtasse entfernen 100-160 + Duschtasse
    # komplett 300-1,500 = 400-1,660. DE: BKI 3. Quartal 2026 (net) Duschwanne
    # 80x80 komplett ca. 1,495 + abbrechen ca. 125 = 1,620; Schwäbisch Hall's
    # calculator 910 + 200 = 1,110 (VAT not stated). The band spans both.
    market_band_at=(400, 1660), market_band_de=(1100, 1650), confidence="medium",
    sources=[DAIBAU_BAD, SH_BKI],
    note_keys=["altgeraet_entsorgung", "duschwanne_fliesen"],
    guided_form=[
        Q("dw_liefert", "Wer liefert die Duschwanne?", "choice", affects="variant",
          options=[("installateur", "Installateur liefert"), ("kunde", "Kunde stellt bei")],
          default="installateur", drops={"kunde": ["wanne"]},
          note_if={"kunde": "produkt_bauseits"}),
    ],
    operations=[
        Op("demontage", "Alte Duschwanne ausbauen", "Stk", (1.5, 2.5),
           debris_kg_per_unit=(30, 60)),
        Op("wanne", "Duschwanne (Stahl-Email oder Acryl, Standardmaß)", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(150, 500)),
        Op("einbau", "Duschwanne setzen, Ablauf anschließen, Randabdichtung, Silikonfuge",
           "Stk", (3.0, 5.0), material_per_unit=(60, 140)),
    ],
)

# ── sanitaer-04: Gäste-WC ────────────────────────────────────────────────
GAESTE_WC = J(
    key="sanitaer.gaeste_wc", trade="sanitaer", group=G, segment=SEG,
    label_de="Gäste-WC sanieren", unit="Stk",
    setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    # Default: a Teilsanierung — new WC, Handwaschbecken with Unterschrank,
    # tap, and the wall tiles in the splash area. clean-invoice (DE):
    # Teilsanierung 2,500-5,000. DE only.
    market_band_de=(2500, 5000), confidence="low",
    sources=[CI_GWC],
    note_keys=["altgeraet_entsorgung", "gaeste_wc_umfang"],
    guided_form=[
        # clean-invoice: Komplettsanierung 4,000-8,000 — Vorwand (Material
        # 200-400, Einbau 300-600), alte Fliesen entfernen 300-500, Wand und
        # Boden neu, Elektro 150-500, Maler 50-150.
        Q("gw_umfang", "Umfang", "choice", affects="variant",
          options=[("teil", "Teilsanierung: WC, Waschbecken, Armatur, Fliesen im Spritzbereich"),
                   ("komplett", "Komplettsanierung mit Vorwand, Fliesen an Wand und Boden")],
          default="teil",
          drops={"komplett": ["fliesen_teil"]},
          adds={"komplett": ["fliesen_abbruch", "fliesen_komplett", "vorwand", "elektro",
                             "maler"]}),
    ],
    band_by_answer={"gw_umfang": {"komplett": {"DE": (4000, 8000)}}},
    operations=[
        Op("demontage", "WC, Waschbecken und Armatur demontieren", "Stk", (1.5, 2.5),
           debris_kg_per_unit=(40, 70)),
        # clean-invoice Mittelklasse: Stand-WC 300-600, Waschbecken mit
        # Unterschrank 500-1,000, Armatur 100-300.
        Op("wc", "WC-Keramik mit Sitz (Mittelklasse)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(300, 600)),
        Op("wc_montage", "WC montieren und anschließen", "Stk", (1.0, 1.8),
           material_per_unit=(20, 50)),
        Op("waschtisch", "Handwaschbecken mit Unterschrank (Mittelklasse)", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(500, 1000)),
        Op("armatur", "Waschtischarmatur (Mittelklasse)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(100, 300)),
        Op("waschtisch_montage", "Waschbecken und Armatur montieren und anschließen", "Stk",
           (1.2, 2.0), material_per_unit=(20, 50)),
        # clean-invoice: neue Fliesen (2,5 m²) 1,000-1,800.
        Op("fliesen_teil", "Wandfliesen im Spritzbereich erneuern (bis 2,5 m²)", "Stk",
           (10.0, 16.0), material_per_unit=(150, 300), rate_trade="fliesen"),
        Op("fliesen_abbruch", "Alte Wand- und Bodenfliesen entfernen", "Stk", (4.0, 7.0),
           debris_kg_per_unit=(150, 250), rate_trade="fliesen", optional=True),
        Op("fliesen_komplett", "Wand- und Bodenfliesen neu verlegen, Abdichtung im Spritzbereich",
           "Stk", (22.0, 34.0), material_per_unit=(400, 800), rate_trade="fliesen",
           optional=True),
        Op("vorwand", "Vorwandelement mit Unterputz-Spülkasten setzen", "Stk", (3.3, 6.5),
           material_per_unit=(200, 400), optional=True),
        Op("elektro", "Licht und Steckdose erneuern (Elektriker)", "Stk", (1.5, 4.0),
           material_per_unit=(30, 80), rate_trade="elektrik", optional=True),
        Op("maler", "Decke und Wandflächen streichen", "Stk", (0.8, 2.0),
           material_per_unit=(15, 40), rate_trade="maler", optional=True),
    ],
)

JOBS = [ECKVENTIL, SIPHON, ARMATUR_REPARATUR, BIDET, KUECHENANSCHLUSS, DUSCHWANNE, GAESTE_WC]
# Not slowed by an occupied flat (axes.py, Wave E P08 block).
SERVICE = ("sanitaer.eckventil", "sanitaer.siphon", "sanitaer.armatur_reparatur")


def apply(jobs) -> None:
    """The Vorwand lines and the converted WC's band on the existing WC swap.
    The answers that add the lines are on the questions (trades.py)."""
    by = {j.key: j for j in jobs}
    wc = by["sanitaer.wc_tauschen"]
    have = {o.key for o in wc.operations}
    assert not have & {o.key for o in WC_VORWAND_OPS}
    wc.operations = list(wc.operations) + [Op(**o.__dict__) for o in WC_VORWAND_OPS]
    assert not wc.band_by_answer
    wc.band_by_answer = {k: {a: dict(b) for a, b in v.items()} for k, v in WC_UMBAU_BAND.items()}
    wc.sources = list(wc.sources) + [DAIBAU_KL, CI_GWC]
