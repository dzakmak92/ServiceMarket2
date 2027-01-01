"""Catalogue Wave E P08-data-sanitaer, part B: water and waste water, and the
service visits they come with.

Hebeanlage (sanitaer-06), Rückstausicherung (sanitaer-07), Enthärtungsanlage
(sanitaer-17), Legionellenprüfung (sanitaer-08), Leckortung (critic: split
from the Rohrbruch), Durchlauferhitzer (elektrik-06), and the Wartung that
follows the first three (`recur.INSTALL_SERVICE`).

**Sources.** Every source is a structured dict (`url`, `figure`, `unit`,
`as_of`, `vat`, `country`), and every page was opened for this package on
24.12.2026; the figure is what the page states. Where a page gives no VAT
basis, `vat` is "unknown" and the figure is used as stated.

**Countries.** A band is set only for a country a page prices. Most pages
here are German, so most jobs carry a DE band only and are not offered in
Austria (`estimator.jobs` leaves out a job with no band in the country);
the report names each. Leckortung has an Austrian figure (daibau.at).

**Answers.** The bands are checked at the default answers, so the default
costs nothing (`schema.validate_questions`). Other answers are priced from
the figures of the same pages and checked against their own band
(`band_by_answer`) where the page gives one; hours the pages do not state are
reasoned from the work and say so.

**Keys.** Question keys are prefixed per job so no bare `pricing.PRICING`
entry (`liefert`, `art`, ...) can price them by accident; `check_keys`
asserts it.
"""
from schema import JobType as J, Operation as Op, Question as Q

G, SEG = "Sanitär", "Sanitär- / Klempner"


def S(url, figure, unit, as_of, vat, country):
    """One structured source (Wave D contract)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


# ── Pages opened for this package (24.12.2026) ───────────────────────────
HJ_HEBE = S("https://www.hausjournal.net/hebeanlage-kosten",
            "Hebeanlage im Schnitt 300–4.500 €; Grauwasser klein 300–500 €; Schwarzwasser "
            "klein bis mittel 1.500–3.000 €; Einbau (nicht steckerfertig) 500–1.000 €; "
            "Pumpenschacht 500–2.000 €; Wartung 100–200 € je Termin",
            "Stk", "2022-02-10", "unknown", "DE")
HJ_HEBE_WARTUNG = S("https://www.hausjournal.net/hebeanlage-wartung",
                    "Wartung nach DIN EN 12056-4: Einfamilienhaus jährlich, Mehrfamilienhaus "
                    "alle sechs Monate, Gewerbe vierteljährlich (keine Preise)",
                    "Monate", "2024-09-23", "unknown", "DE")
HJ_RUECKSTAU = S("https://www.hausjournal.net/rueckstauklappe-abwasser-kosten",
                 "Rückstausicherung im Schnitt 2.000–6.000 €; einfachere elektrische "
                 "1.500–2.000 €, aufwendigere 2.000–4.000 €; Nachrüstung im Altbau zusätzlich "
                 "1.500–3.000 € Einbau; Inspektion 50–200 €",
                 "Stk", "2022-11-01", "unknown", "DE")
HJ_KELLERABLAUF = S("https://www.hausjournal.net/kellerablauf-rueckstauklappe-nachruesten",
                    "Einfache Rückstauklappe ab 95 €, Material 95–200 €; weiteres Material "
                    "50–100 €; Fachbetrieb Arbeitslohn 500–800 €; Budget gesamt 1.500–2.500 €",
                    "Stk", "2024-08-18", "unknown", "DE")
ERFT_RUECKSTAU = S("https://www.erftverband.de/wp-content/uploads/2021/12/rueckstauhandbuch-nov-2021-web.pdf",
                   "Rückstausicherung regelmäßig warten und reinigen: nach DIN EN 13564 "
                   "zweimal pro Jahr",
                   "Monate", "2020-11", "unknown", "DE")
CI_ENTH = S("https://www.clean-invoice.com/lexikon/enthartungsanlage",
            "Gerät Einfamilienhaus 1.200–3.000 €; Installation 300–600 €; Wartung 100–200 € "
            "alle 1–2 Jahre; Regeneriersalz 30–80 € im Jahr",
            "Stk", "2026-03-30", "unknown", "DE")
TUEV_LEGIO = S("https://www.tuev-nord.de/de/themen/hygiene/trinkwasserhygiene-pflicht-pruefung-und-legionellen/",
               "ca. 80–150 € je Probenahmestelle inkl. Analyse; typischerweise 150–600 € bei "
               "Wohngebäuden; Großanlage ab 400 l Speicher oder über 3 l Leitungsinhalt; "
               "Wohngebäude mindestens alle drei Jahre, gewerblich mindestens jährlich",
               "Stk", "2026-12", "unknown", "DE")
EE_LEGIO = S("https://www.ee-experten.com/tga-planung/trinkwasseranalyse/vermieter-hausverwaltungen.html",
             "Objekt- und Anfahrtspauschale 110 €, je Entnahmestelle 49 €; 4 Stellen 306 €, "
             "6 Stellen 404 € netto; Gefährdungsanalyse nach § 51 TrinkwV 700–1.600 € netto",
             "Stk", "2026-11", "net", "DE")
DAIBAU_KL = S("https://www.daibau.at/baukostenrechner/klempner",
              "Leckortung mit Wärmebildkamera ab etwa 150 €; Rohrbruch 250–2.150 €; "
              "Klempner 50–100 €/h",
              "Stk", "2026-03-26", "unknown", "AT")
CI_WS = S("https://www.clean-invoice.com/wissen/allgemein/wasserschaden-kosten",
          "Leckortung nicht-invasiv (Thermografie, Tracergas, Feuchtemessung) 200–600 €",
          "Stk", "2026-03-19", "unknown", "DE")
CI_DLE = S("https://www.clean-invoice.com/lexikon/durchlauferhitzer",
           "Klein-Durchlauferhitzer 110–210 €, Kompakt 11 kW 150–300 €, Komfort 18–27 kW "
           "200–510 €; Installation 200–500 €; Elektriker (Drehstrom) 100–300 €; gesamt "
           "400–1.010 €",
           "Stk", "2026-12-25", "unknown", "DE")


def _letzte(key):
    """When the plant was last serviced. The allowance for a long gap is the
    one `pricing.py` gives the Thermenwartung (sanitaer.therme_wartung/letzte),
    reasoned from the work: more cleaning and more small parts."""
    return Q(key, "Letzte Wartung", "choice", affects="variant",
             options=[("unter_2j", "Vor unter 2 Jahren"),
                      ("ueber_2j", "Vor über 2 Jahren / unbekannt")],
             default="unter_2j", note_if={"ueber_2j": "wartungsstau"},
             uplift={"ueber_2j": (0.15, 0.30)}, material_uplift={"ueber_2j": (0.15, 0.35)})


# ── Hebeanlage ───────────────────────────────────────────────────────────
HEBEANLAGE = J(
    key="sanitaer.hebeanlage", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Hebeanlage einbauen oder tauschen", unit="Stk",
    setup_hours=(1.0, 1.5), typical_size=(1, 1), band_basis="total",
    # Default: a Fäkalienhebeanlage (Schwarzwasser) set up inside the
    # basement. hausjournal: device 1,500-3,000 + Einbau 500-1,000. DE only:
    # no Austrian page opened prices one.
    market_band_de=(2000, 4000), confidence="low",
    sources=[HJ_HEBE, HJ_HEBE_WARTUNG],
    note_keys=["hebeanlage_wartung", "stromanschluss_bauseits"],
    guided_form=[
        # hausjournal: Grauwasser (no toilet) small 300-500 against
        # Schwarzwasser 1,500-3,000; the Einbau stays.
        Q("hb_typ", "Art der Anlage", "choice", affects="variant",
          options=[("faekalien", "Fäkalienhebeanlage (mit WC-Anschluss)"),
                   ("schmutzwasser", "Schmutzwasser ohne Fäkalien (Waschmaschine, Dusche)")],
          default="faekalien",
          material_uplift={"schmutzwasser": (-0.87, -0.78)},
          material_uplift_ops={"schmutzwasser": ["geraet"]}),
        # hausjournal: Pumpenschacht 500-2,000 €.
        Q("hb_schacht", "Pumpenschacht außen neu setzen", "bool", affects="variant",
          default=False, adds={True: ["schacht"]}, note_if={True: "erdarbeiten_bauseits"}),
        # Not priced by the page: taking out and carting away an old unit,
        # reasoned from the work (drain, disconnect, carry out).
        Q("hb_alt", "Alte Anlage ausbauen", "bool", affects="variant",
          default=False, adds={True: ["ausbau", "entsorgung"]}),
    ],
    band_by_answer={"hb_typ": {"schmutzwasser": {"DE": (800, 1500)}},
                    "hb_schacht": {True: {"DE": (2500, 6000)}}},
    operations=[
        Op("ausbau", "Alte Anlage entleeren, abklemmen und ausbauen", "Stk", (1.5, 3.0),
           optional=True),
        Op("entsorgung", "Entsorgung Altanlage", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(30, 80), optional=True),
        Op("geraet", "Hebeanlage", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(1500, 3000)),
        # hausjournal Einbau 500-1,000 € = about 5.5-11 h at the DE rate:
        # setting, Zulauf, Druckleitung mit Rückstauschleife, Entlüftung über Dach.
        Op("einbau", "Einbau, Druckleitung mit Rückstauschleife, Entlüftung, Probelauf",
           "Stk", (5.5, 11.0), material_per_unit=(50, 150)),
        Op("schacht", "Pumpenschacht liefern und setzen", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(500, 2000), optional=True),
    ],
)

HEBEANLAGE_WARTUNG = J(
    key="sanitaer.hebeanlage_wartung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Hebeanlage warten", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    # hausjournal: Wartung 100-200 € je Termin. DE only.
    market_band_de=(100, 200), confidence="low",
    sources=[HJ_HEBE, HJ_HEBE_WARTUNG],
    note_keys=[],
    guided_form=[
        Q("hw_objekt", "Gebäude", "choice", affects="note",
          options=[("efh", "Einfamilienhaus"), ("mfh", "Mehrfamilienhaus"),
                   ("gewerbe", "Gewerbe")],
          default="efh", note_if={"mfh": "hebeanlage_intervall",
                                  "gewerbe": "hebeanlage_intervall"}),
        _letzte("hw_letzte"),
    ],
    operations=[
        Op("wartung", "Sichtprüfung, Reinigung, Funktions- und Alarmprüfung, Protokoll",
           "Stk", (0.8, 1.4), material_per_unit=(10, 30)),
    ],
)

# ── Rückstausicherung ────────────────────────────────────────────────────
RUECKSTAU = J(
    key="sanitaer.rueckstausicherung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Rückstauklappe einbauen (Rückstausicherung)", unit="Stk",
    setup_hours=(0.8, 1.2), typical_size=(1, 1), band_basis="total",
    # Default: a mechanical Rückstauverschluss retrofitted in the existing
    # Kellerablauf. hausjournal (2024): Material 95-200 + 50-100, Arbeitslohn
    # 500-800 (= 645-1,100), Budget gesamt 1,500-2,500 — the band spans both.
    market_band_de=(650, 2500), confidence="low",
    sources=[HJ_KELLERABLAUF, HJ_RUECKSTAU, ERFT_RUECKSTAU],
    note_keys=["rueckstau_wartung"],
    guided_form=[
        # hausjournal (2022): elektrische Rückstausicherung 1,500-2,000
        # (einfach) to 2,000-4,000 (aufwendig) — for fäkalienhaltiges
        # Abwasser; the device replaces the mechanical flap and needs power.
        Q("rs_art", "Art der Sicherung", "choice", affects="variant",
          options=[("mechanisch", "Mechanische Rückstauklappe im Kellerablauf"),
                   ("elektrisch", "Elektrische Rückstausicherung (auch für WC-Abwasser)")],
          default="mechanisch",
          drops={"elektrisch": ["klappe"]}, adds={"elektrisch": ["geraet_elektrisch"]},
          note_if={"elektrisch": "stromanschluss_bauseits"}),
        # hausjournal (2022): Nachrüstung im Altbau zusätzlich 1,500-3,000 €
        # Einbau — the floor slab opened to reach the Grundleitung.
        Q("rs_boden", "Einbau in die Grundleitung, Boden muss geöffnet werden", "bool",
          affects="variant", default=False, adds={True: ["boden"]},
          note_if={True: "rueckstau_boden"}),
    ],
    band_by_answer={"rs_art": {"elektrisch": {"DE": (1500, 4000)}},
                    "rs_boden": {True: {"DE": (2000, 6000)}}},
    operations=[
        Op("klappe", "Rückstauverschluss (mechanisch)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(95, 200)),
        Op("geraet_elektrisch", "Elektrische Rückstausicherung mit Steuerung", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(1000, 2000), optional=True),
        # hausjournal Arbeitslohn 500-800 € = about 5.5-8.7 h at the DE rate.
        Op("einbau", "Einbau, Anpassung der Leitung, Dichtheits- und Funktionsprobe", "Stk",
           (5.5, 8.7), material_per_unit=(50, 100)),
        # 1,500-3,000 € extra, at the DE rate about 14-26 h with Material.
        Op("boden", "Boden öffnen, Grundleitung freilegen und wieder schließen", "Stk",
           (14.0, 26.0), material_per_unit=(100, 300), optional=True),
    ],
)

RUECKSTAU_WARTUNG = J(
    key="sanitaer.rueckstau_wartung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Rückstausicherung warten", unit="Stk",
    setup_hours=(0.2, 0.4), typical_size=(1, 1), band_basis="total",
    # hausjournal (2022): Inspektion 50-200 €. DE only.
    market_band_de=(50, 200), confidence="low",
    sources=[HJ_RUECKSTAU, ERFT_RUECKSTAU],
    note_keys=["rueckstau_intervall"],
    guided_form=[_letzte("rw_letzte")],
    operations=[
        Op("wartung", "Reinigung, Prüfung der Verschlüsse und des Notverschlusses, Protokoll",
           "Stk", (0.5, 1.0), material_per_unit=(5, 20)),
    ],
)

# ── Enthärtungsanlage ────────────────────────────────────────────────────
ENTHAERTUNG = J(
    key="sanitaer.enthaertung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Enthärtungsanlage einbauen", unit="Stk",
    setup_hours=(0.5, 1.0), typical_size=(1, 1), band_basis="total",
    # clean-invoice (DE): Gerät Einfamilienhaus 1,200-3,000 + Installation
    # 300-600 = 1,500-3,600. DE only.
    market_band_de=(1500, 3600), confidence="medium",
    sources=[CI_ENTH],
    note_keys=["salz_betrieb"],
    guided_form=[
        Q("en_liefert", "Wer liefert die Anlage?", "choice", affects="variant",
          options=[("installateur", "Installateur liefert"), ("kunde", "Kunde stellt bei")],
          default="installateur", drops={"kunde": ["geraet"]},
          note_if={"kunde": "produkt_bauseits"}),
    ],
    # clean-invoice: Installation 300-600 € when only the fitting is bought.
    band_by_answer={"en_liefert": {"kunde": {"DE": (300, 600)}}},
    operations=[
        Op("geraet", "Enthärtungsanlage (Einfamilienhaus)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(1200, 3000)),
        # 300-600 € = about 3.3-6.5 h at the DE rate: Bypass, Filter,
        # Spülwasseranschluss, Inbetriebnahme and Einstellen der Resthärte.
        Op("einbau", "Einbau mit Bypass, Spülwasseranschluss, Inbetriebnahme", "Stk",
           (3.0, 5.6), material_per_unit=(20, 60)),
    ],
)

ENTHAERTUNG_WARTUNG = J(
    key="sanitaer.enthaertung_wartung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Enthärtungsanlage warten", unit="Stk",
    setup_hours=(0.3, 0.5), typical_size=(1, 1), band_basis="total",
    # clean-invoice: Wartung 100-200 € alle 1-2 Jahre. DE only.
    market_band_de=(100, 200), confidence="medium",
    sources=[CI_ENTH],
    note_keys=["salz_betrieb"],
    guided_form=[_letzte("ew_letzte")],
    operations=[
        Op("wartung", "Wartung: Reinigung, Prüfung der Resthärte, Desinfektion, Protokoll",
           "Stk", (0.8, 1.3), material_per_unit=(10, 30)),
    ],
)

# ── Legionellenprüfung ───────────────────────────────────────────────────
LEGIONELLEN = J(
    key="sanitaer.legionellenpruefung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Legionellenprüfung (Trinkwasseruntersuchung)", unit="Stk",
    # The quantity is the number of sampling points; the band is per point at
    # the four the app opens with. ee-experten: 110 € Objekt- und
    # Anfahrtspauschale + 49 € per point, 4 points 306 € (76.50 per point),
    # 6 points 404 € (67.33) net; TÜV NORD 80-150 € per point incl. analysis.
    # DE only: the Trinkwasserverordnung is German law.
    setup_hours=(0.0, 0.0), typical_size=(2, 6), band_basis="per_unit",
    market_band_de=(65, 150), confidence="medium",
    sources=[TUEV_LEGIO, EE_LEGIO],
    note_keys=["legionellen_pflicht", "legionellen_stelle"],
    guided_form=[
        Q("lg_stellen", "Anzahl Probenahmestellen", "number", unit="Stk", affects="qty",
          default=4, help_de="Am Speicheraustritt, an der Zirkulation und an entfernten "
                             "Entnahmestellen in jedem Strang."),
        Q("lg_objekt", "Nutzung des Gebäudes", "choice", affects="note",
          options=[("wohnen", "Vermietetes Wohngebäude"),
                   ("gewerbe", "Gewerblich oder öffentlich genutzt")],
          default="wohnen", note_if={"gewerbe": "legionellen_gewerbe"}),
        # ee-experten: Gefährdungsanalyse nach § 51 TrinkwV 700-1,600 € net,
        # only once the technical measure value is exceeded.
        Q("lg_befund", "Maßnahmenwert überschritten, Risikoabschätzung nötig", "bool",
          affects="variant", default=False, adds={True: ["gefaehrdung"]}),
    ],
    # Per point at four: (4 x 65 + 700) / 4 = 240 to (4 x 150 + 1,600) / 4 = 550.
    band_by_answer={"lg_befund": {True: {"DE": (240, 550)}}},
    operations=[
        # ee-experten: Objekt- und Anfahrtspauschale 110 € net.
        Op("anfahrt", "Objekt- und Anfahrtspauschale", "psch", (0.0, 0.0), kind="travel",
           material_per_unit=(90, 130), qty_from="once"),
        # ee-experten 49 € net per point; TÜV NORD 80-150 € incl. analysis.
        # Sampling time plus the accredited laboratory's analysis.
        Op("probe", "Probenahme nach DIN EN ISO 19458 mit Laboranalyse", "Stk", (0.25, 0.45),
           material_per_unit=(30, 70)),
        Op("gefaehrdung", "Risikoabschätzung nach § 51 TrinkwV (früher Gefährdungsanalyse)", "psch", (0.0, 0.0),
           kind="material", material_per_unit=(700, 1600), optional=True, qty_from="once"),
    ],
)

# ── Leckortung (critic: its own job, no longer a line of the Rohrbruch) ──
LECKORTUNG = J(
    key="sanitaer.leckortung", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Leckortung (Wärmebild, Tracergas, Akustik)", unit="Stk",
    setup_hours=(0.4, 0.6), typical_size=(1, 1), band_basis="total",
    # Per Einsatz. AT: daibau "ab etwa 150 €" with a Wärmebildkamera, no top
    # figure — the top is the German page's; DE: clean-invoice 200-600 €
    # non-invasive (Thermografie, Tracergas, Feuchtemessung).
    market_band_at=(150, 600), market_band_de=(200, 600), confidence="low",
    sources=[DAIBAU_KL, CI_WS],
    note_keys=["leckortung_oeffnen"],
    guided_form=[
        # The pages price the three methods in one range; tracer gas takes
        # longer (fill, wait, sniff the line) and uses the gas, reasoned
        # from the work. Akustik is the default effort.
        Q("lo_verfahren", "Verfahren", "choice", affects="variant",
          options=[("waermebild", "Wärmebildkamera"), ("tracergas", "Tracergas"),
                   ("akustik", "Akustische Ortung (Geräusch)")],
          default="waermebild",
          uplift={"tracergas": (0.20, 0.40)},
          material_uplift={"tracergas": (0.40, 0.80)}, material_uplift_ops={"tracergas": ["geraete"]},
          help_de="Welches Verfahren passt, entscheidet der Fachbetrieb vor Ort."),
        # The written report the insurer asks for: photos, readings, cause.
        Q("lo_bericht", "Schriftlicher Bericht für die Versicherung", "bool", affects="variant",
          default=False, adds={True: ["bericht"]}),
    ],
    operations=[
        Op("ortung", "Leckortung mit Messgerät, Eingrenzen und Markieren der Stelle", "Stk",
           (1.5, 3.0)),
        Op("geraete", "Messtechnik (Gerätepauschale)", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(40, 120)),
        Op("bericht", "Bericht mit Fotos und Messwerten für die Versicherung", "Stk", (0.5, 1.0),
           optional=True, uplift_exempt=True),
    ],
)

# ── Durchlauferhitzer (elektrik-06) ──────────────────────────────────────
DURCHLAUFERHITZER = J(
    key="sanitaer.durchlauferhitzer", trade="sanitaer", group=G, segment=SEG, messy=False,
    label_de="Durchlauferhitzer tauschen", unit="Stk",
    setup_hours=(0.4, 0.6), typical_size=(1, 1), band_basis="total",
    # Default: a 21-27 kW Komfort unit swapped where one hangs today.
    # clean-invoice (25.12.2026): 200-510 + Installation 200-500, gesamt
    # 400-1,010. DE only.
    market_band_de=(400, 1010), confidence="medium",
    sources=[CI_DLE],
    note_keys=["altgeraet_entsorgung"],
    guided_form=[
        Q("dh_leistung", "Gerät", "choice", affects="variant",
          options=[("klein", "Klein-Durchlauferhitzer (Waschbecken)"),
                   ("kompakt", "Kompakt, etwa 11 kW"),
                   ("komfort", "Komfort, 18 bis 27 kW (Dusche, Bad)")],
          default="komfort",
          # clean-invoice: 110-210 and 150-300 against 200-510 €.
          material_uplift={"klein": (-0.59, -0.45), "kompakt": (-0.41, -0.25)},
          material_uplift_ops={"klein": ["geraet"], "kompakt": ["geraet"]}),
        Q("dh_liefert", "Wer liefert das Gerät?", "choice", affects="variant",
          options=[("installateur", "Installateur liefert"), ("kunde", "Kunde stellt bei")],
          default="installateur", drops={"kunde": ["geraet"]},
          note_if={"kunde": "produkt_bauseits"}),
        # clean-invoice: Elektriker (Drehstrom) 100-300 € where no
        # Durchlauferhitzer was connected before.
        Q("dh_neu", "Neuer Starkstromanschluss nötig (bisher kein Durchlauferhitzer)", "bool",
          affects="variant", default=False, adds={True: ["zuleitung"]},
          # The small one runs on a 230-V socket (same page).
          ignored_if={"dh_leistung": ["klein"]}, note_if={True: "dh_netzbetreiber"}),
    ],
    band_by_answer={"dh_leistung": {"klein": {"DE": (310, 710)}, "kompakt": {"DE": (350, 800)}},
                    "dh_liefert": {"kunde": {"DE": (200, 500)}}},
    operations=[
        # Installation 200-500 € = about 2.2-5.5 h with the old unit out.
        Op("demontage", "Altgerät abklemmen und abbauen", "Stk", (0.5, 0.8)),
        Op("entsorgung", "Entsorgung Altgerät", "Stk", (0.0, 0.0), kind="disposal",
           material_per_unit=(10, 25)),
        Op("geraet", "Elektronischer Durchlauferhitzer", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(200, 510)),
        Op("montage", "Montage, Wasser- und Elektroanschluss, Inbetriebnahme", "Stk",
           (1.6, 3.4), material_per_unit=(10, 30)),
        Op("zuleitung", "Drehstrom-Zuleitung und Absicherung (Elektriker)", "Stk", (1.0, 2.5),
           material_per_unit=(20, 60), rate_trade="elektrik", optional=True),
    ],
)

JOBS = [HEBEANLAGE, HEBEANLAGE_WARTUNG, RUECKSTAU, RUECKSTAU_WARTUNG, ENTHAERTUNG,
        ENTHAERTUNG_WARTUNG, LEGIONELLEN, LECKORTUNG, DURCHLAUFERHITZER]


def check_keys(jobs) -> None:
    """No bare `pricing.PRICING` entry may reach a question of this module."""
    import pricing
    ours = [q.key for j in jobs for q in j.guided_form]
    clash = sorted(k for k in ours if k in pricing.PRICING)
    assert not clash, f"Wave E P08 question keys priced by pricing.PRICING: {clash}"
