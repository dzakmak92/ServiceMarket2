"""Elektrik audit (1 January 2027): twelve jobs the trade was missing.

Regie by the hour, earthing, an underground cable, the bathroom fan, a
temporary site supply, garden lighting, the emergency feed-in, the inverter
swap, the grid connection of a PV system, the yearly check of emergency
lights, WLAN access points and the staircase lighting. What was wrong in the
jobs that existed is fixed where it stood (trades.py, elektrik_deep.py,
elektrik_gold.py, extra_forms.py, newbuild.py, solar_gold.py, pricing.py).

**Bands.** Only where a page prices the job in that country. Every page was
opened on 1 January 2027; the figure is what the page states. Where a country
has no page the band stays None, the confidence is "low" and the job names
the country in `offer_without_band`: the card then shows no market range
instead of an invented one.

**Hours and material** without a figure behind them are estimates of this
audit ("est."), or a coefficient another job of the catalogue already carries
(named beside the line). Every one is corrected by the business's own
accepted quotes.

**Keys.** Question keys are prefixed per job and priced inline; alljobs.py
asserts that no key here is priced in `pricing.PRICING`.
"""
from schema import JobType as J, Operation as Op, Question as Q
from elektrik_deep import G, S

# `zeit` is the trade's emergency question; pricing.py has no entry for it.
BOTH = ["AT", "DE"]


def _s(url, figure, unit, as_of, vat, country):
    """One structured source (see sources.py)."""
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


_CI = "https://www.clean-invoice.com/"
ELEKTROKLAR_H = _s("https://elektroklar.at/kosten",
                   "AK Wien (10/2025): Facharbeiter 92,57–158,00 €/h (Ø 120,27), mit Helfer "
                   "149,88–222,00 €/h (Ø 180,16); eigene Stunde 118 €", "h", "2026", "gross", "AT")
MJ_STUNDE = _s("https://meister-job.de/elektriker-job/",
               "Geselle 68–71 €/h, Meister 75–85 €/h, mittlere Betriebe 85–115 €/h netto", "h",
               "2026-09-02", "net", "DE")
DB_ERDUNG = _s("https://www.daibau.at/baukostenrechner/elektroinstallationen",
               "Erdungsanlage 1.500–4.500 €", "psch", "2026-02-04", "unknown", "AT")
EM_ERDER = _s("https://www.elektromax24.de/5-st.-obo-219-20-st-ft-staberder-standard-1-5m-st-ft",
              "5 Staberder OBO 219/20 ST FT, 1,5 m: 70,52 € netto", "Stk", "2027-01", "net", "DE")
MJ_KABEL = _s("https://meister-job.de/was-kosten-stromkabel-verlegen/",
              "Erdkabel im Rasen 15–30 €/lfm, unter Pflaster 30–60 €/lfm", "lfm",
              "2026-10-18", "unknown", "DE")
CI_KABEL = _s(_CI + "lexikon/erdkabelverlegung",
              "Erdkabel 15–40 €/m; 20 m komplett 500–1.200 €; NYY-J 3×1,5 2–4, 3×2,5 3–5, "
              "5×2,5 4–7, 5×6 8–15 €/m; Schutzrohr 2–4 €/m; Anschluss 150–350 €", "lfm",
              "2026-03-30", "unknown", "DE")
AH_LUEFTER = _s("https://www.aroundhome.de/badezimmer/magazin/badluefter/",
                "Badlüfter komplett 150–600 €; Lüfter 30–80 bzw. 80–200 €; Wandrohr 50–100 €",
                "Stk", "2026-06-19", "unknown", "DE")
CI_LUEFTER = _s(_CI + "lexikon/abluftventilator",
                "Abluftventilator gesamt 200–500 €; Standard 20–50 €, Nachlauf 40–80 €, "
                "Feuchtesensor 60–120 €", "Stk", "2026-02-11", "unknown", "DE")
MJ_BAUSTROM = _s("https://meister-job.de/was-kosten-baustrom/",
                 "Aufbau und Anschluss 150–300 €; Miete Verteiler 37–150 €/Monat", "Stk",
                 "2026-10-18", "unknown", "DE")
HJ_BAUSTROM = _s("https://www.hausjournal.net/baustrom-kosten",
                 "Anschluss 250–400 €; Miete 60–120 €/Monat", "Stk", "2023-03-06",
                 "unknown", "DE")
CI_AUSSENLICHT = _s(_CI + "lexikon/aussenbeleuchtung",
                    "Pollerleuchte 50–200 €, Wandleuchte 30–150 €, Bodenstrahler 30–100 €, "
                    "Gartenspot 20–80 €, Trafo 40–80 €", "Stk", "2026-02-11", "unknown", "DE")
DB_LICHT = _s("https://www.daibau.at/baukostenrechner/beleuchtung",
              "Lampenmontage 40–90 €/Stk; 5 Außenleuchten montieren 270–450 €", "Stk", "2027",
              "unknown", "AT")
PI_WR = _s("https://www.photovoltaik.info/wechselrichter-tauschen/",
           "Wechselrichter tauschen 1.300–3.100 €; Gerät 5–10 kWp 1.000–2.500 €, Einbau "
           "300–600 €; Beispiel Hybrid 1.800 + 450 €", "Stk", "2026-05-29", "unknown", "DE")
WF_PV = _s("https://werkflow.at/elektriker-kosten", "PV-Anschluss 900–1.600 €", "psch", "2026",
           "net", "AT")
WKO_NL = _s("https://www.wko.at/arbeitnehmerschutz/pruefungen-fuer-arbeitsstaetten",
            "Sicherheitsbeleuchtung jährlich, längstens in Abständen von 15 Monaten", "Monate",
            "2026-01-01", "unknown", "AT")
HAGER = _s("https://hager.com/at/katalog/produkt/him404-lastumschalter-3p-n-40a",
           "Lastumschalter 3P+N 40 A 345,65 €, 63 A (HIM406) 504,51 € Listenpreis netto",
           "Stk", "2027-01", "net", "AT")
ST_ERDLEITUNG = _s("https://www.solaranlage-tipps.de/pv-kabel-stecker/"
                   "erdungskabel-16mm2-100m-flexibel-gruen-gelb",
                   "Erdungskabel 16 mm² 100 m ab 269 €", "lfm", "2027-01", "unknown", "DE")
CI_TREPPE = _s(_CI + "wissen/allgemein/treppenhaus-renovieren-kosten",
               "LED-Leuchten mit Bewegungsmelder im Treppenhaus 400–800 €; Beispiel drei "
               "Geschosse 600 € netto", "psch", "2026-03-17", "net", "DE")

# ── Regie ────────────────────────────────────────────────────────────────
# One hour ordered is one hour billed, as `maler.regie`. AT 77-132 net: AK
# Wien's Facharbeiter 92.57-158 gross / 1.2. DE 68-115: meister-job.de, net.
# The helper: 180.16 - 120.27 = 59.89 gross = 49.9 net, which is 0.52-0.57 h
# of the Elektriker's own rate.
REGIE = J(
    key="elektrik.regie", trade="elektrik", group=G, segment=S,
    label_de="Elektriker nach Stunden (Regie)", unit="h",
    messy=False, setup_hours=(0.3, 0.6), typical_size=(2, 6),
    market_band_at=(77, 132), market_band_de=(68, 115), confidence="medium",
    emergency_capable=True, sources=[ELEKTROKLAR_H, MJ_STUNDE],
    note_keys=["regie_abrechnung", "e_befund"],
    guided_form=[
        Q("el_stunden", "Geschätzte Arbeitszeit", "number", unit="h", affects="qty", default=2),
        Q("el_personen", "Wer arbeitet?", "choice", affects="variant",
          options=[("einer", "Ein Elektriker"), ("mit_helfer", "Elektriker mit Helfer")],
          default="einer", adds={"mit_helfer": ["helfer"]}),
        Q("el_arbeit", "Art der Arbeit", "choice", affects="note",
          options=[("reparatur", "Reparatur"),
                   ("maengel", "Mängel aus einem Befund beheben"),
                   ("umbau", "Umbau oder Erweiterung"), ("sonstiges", "Sonstiges")],
          default="reparatur", note_if={"maengel": "regie_maengel"}),
        Q("el_material", "Material", "choice", affects="note",
          options=[("betrieb", "Bringt der Betrieb mit, nach Verbrauch"),
                   ("kunde", "Stellt der Auftraggeber")],
          default="betrieb", note_if={"betrieb": "regie_material_elektro",
                                      "kunde": "geraet_bauseits"}),
        Q("zeit", "Einsatzzeit", "choice", affects="variant",
          options=[("regulaer", "Werktag 7-17 Uhr"), ("abend", "Abend/Samstag"),
                   ("nacht_sonntag", "Nacht oder Sonn-/Feiertag")],
          default="regulaer", note_if={"nacht_sonntag": "nacht_zuschlag"}),
    ],
    operations=[
        Op("arbeit", "Elektriker, Arbeitszeit", "h", (1.0, 1.0)),
        Op("helfer", "Helfer, Arbeitszeit", "h", (0.52, 0.57)),
    ],
)

# ── Erdung und Potentialausgleich ────────────────────────────────────────
# daibau.at prices whole earthing systems (1,500-4,500), not this retrofit:
# no band. Every hour est.; the rod from elektromax24 (14.10 net per 1.5 m,
# two per earth, plus head and clamp est.), the conductor 2.69 per m
# (solaranlage-tipps.de, 16 mm²) up to 5.00 (est.).
ERDUNG = J(
    key="elektrik.erdung", trade="elektrik", group=G, segment=S,
    label_de="Erdung und Potentialausgleich nachrüsten (Tiefenerder)", unit="Stk",
    messy=False, setup_hours=(0.6, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[DB_ERDUNG, EM_ERDER, ST_ERDLEITUNG],
    note_keys=["erdung_messung", "leitungen_im_boden", "abschaltung"],
    guided_form=[
        Q("er_anlass", "Anlass", "choice", affects="note",
          options=[("fehlt", "Keine Erdung vorhanden"), ("befund", "Mangel aus einem Befund"),
                   ("pv", "Photovoltaik, Wallbox oder neuer Zählerschrank")],
          default="fehlt",
          note_if={"befund": "erdung_befund"}),
        Q("er_erder", "Anzahl Tiefenerder", "number", unit="Stk", default=2, affects="variant",
          help_de="Je Erder zwei Stäbe zu 1,5 m. Wie viele nötig sind, zeigt die Messung."),
        Q("er_boden", "Boden", "choice", affects="variant",
          options=[("normal", "Erde oder Lehm"), ("steinig", "Steinig"), ("fels", "Fels")],
          default="normal",
          uplift={"steinig": (0.30, 0.60), "fels": (1.00, 2.00)},
          uplift_ops={"steinig": ["erder"], "fels": ["erder"]}, note_if={"fels": "erder_fels"}),
        Q("er_laenge", "Erdungsleitung bis zur Potentialausgleichsschiene", "number",
          unit="lfm", default=8, affects="variant"),
        Q("er_durchbruch", "Wanddurchführung nötig?", "bool", affects="variant", default=True,
          drops={False: ["durchfuehrung"]}, note_if={True: "mauerdurchbruch"}),
        Q("er_anschluesse", "Rohre und Metallteile anschließen", "number", unit="Stk",
          default=4, affects="variant",
          help_de="Wasser, Heizung, Gas, Antenne und andere leitfähige Teile."),
    ],
    operations=[
        Op("erder", "Tiefenerder einschlagen", "Stk", (0.6, 1.2), material_per_unit=(30, 50),
           qty_from="each:er_erder"),
        Op("leitung", "Erdungsleitung verlegen", "lfm", (0.08, 0.15),
           material_per_unit=(2.70, 5.00), waste_factor=0.08, qty_from="each:er_laenge"),
        Op("durchfuehrung", "Wanddurchführung herstellen", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(3, 10)),
        Op("schiene", "Potentialausgleichsschiene setzen und anschließen", "Stk", (0.8, 1.5),
           material_per_unit=(20, 50)),
        Op("anschluss", "Rohr oder Metallteil anschließen", "Stk", (0.25, 0.50),
           material_per_unit=(5, 12), qty_from="each:er_anschluesse"),
        Op("messung", "Erdungswiderstand messen und dokumentieren", "Stk", (0.4, 0.7)),
    ],
)

# ── Erdkabel ─────────────────────────────────────────────────────────────
# DE band 15-60 per lfm: both pages' Rasen and Pflaster ranges. Cable and duct
# prices from clean-invoice; the trench is earth work, so it is priced at the
# garden rate (est. 0.25-0.45 h/lfm for 80 x 30 cm with a small digger).
_EK = ["graben"]
ERDKABEL = J(
    key="elektrik.erdkabel", trade="elektrik", group=G, segment=S,
    label_de="Erdkabel verlegen (Garten, Garage, Gartenhaus)", unit="lfm",
    messy=False, setup_hours=(0.8, 1.4), typical_size=(10, 50),
    market_band_at=None, market_band_de=(15, 60), confidence="low",
    offer_without_band=["AT"], sources=[CI_KABEL, MJ_KABEL],
    note_keys=["leitungen_im_boden", "e_befund"],
    guided_form=[
        Q("ek_laenge", "Länge des Grabens", "number", unit="lfm", default=20, affects="qty"),
        Q("ek_graben", "Wer macht den Graben?", "choice", affects="variant",
          options=[("uns", "Wir, in Rasen oder Erde"),
                   ("pflaster", "Wir, unter Pflaster"),
                   ("bauseits", "Ist bauseits schon offen")],
          default="uns", drops={"bauseits": ["graben"]}, adds={"pflaster": ["pflaster"]},
          note_if={"bauseits": "graben_bauseits", "pflaster": "pflaster_wiederverlegen"}),
        Q("ek_boden", "Boden", "choice", affects="variant",
          options=[("normal", "Erde oder Lehm"), ("steinig", "Steinig oder stark verwurzelt")],
          default="normal", uplift={"steinig": (0.40, 0.80)}, uplift_ops={"steinig": _EK}),
        # NYY-J per metre: 5x2.5 4-7, 3x1.5 2-4, 3x2.5 3-5, 5x6 8-15.
        Q("ek_kabel", "Kabel", "choice", affects="variant",
          options=[("5x2,5", "5×2,5 mm² (Starkstrom, Werkstatt)"),
                   ("3x2,5", "3×2,5 mm² (Steckdosen)"), ("3x1,5", "3×1,5 mm² (Licht)"),
                   ("5x6", "5×6 mm² (Wallbox, Unterverteiler)")],
          default="5x2,5",
          material_uplift={"3x2,5": (-0.29, -0.25), "3x1,5": (-0.50, -0.43),
                           "5x6": (1.00, 1.15)},
          material_uplift_ops={a: ["kabel"] for a in ("3x2,5", "3x1,5", "5x6")},
          op_labels={"3x2,5": {"kabel": "Erdkabel NYY-J 3×2,5 mm² einlegen"},
                     "3x1,5": {"kabel": "Erdkabel NYY-J 3×1,5 mm² einlegen"},
                     "5x6": {"kabel": "Erdkabel NYY-J 5×6 mm² einlegen"}}),
        Q("ek_absicherung", "Neue Absicherung im Verteiler?", "bool", affects="variant",
          default=True, drops={False: ["absicherung"]}),
        Q("ek_fi", "FI-Schutzschalter 30 mA vorhanden?", "bool", affects="variant",
          default=True, adds={False: ["fi"]}),
        Q("ek_durchbruch", "Wanddurchführungen", "number", unit="Stk", default=1,
          affects="variant"),
    ],
    operations=[
        Op("graben", "Graben ausheben und verfüllen", "lfm", (0.25, 0.45), rate_trade="garten"),
        Op("pflaster", "Pflaster aufnehmen und wieder verlegen", "lfm", (0.3, 0.6),
           rate_trade="garten", optional=True),
        Op("sand", "Sandbett und Warnband", "lfm", (0.03, 0.05), material_per_unit=(1.2, 2.5)),
        Op("rohr", "Schutzrohr", "lfm", (0.0, 0.0), kind="material", material_per_unit=(2, 4),
           waste_factor=0.08),
        Op("kabel", "Erdkabel NYY-J 5×2,5 mm² einlegen", "lfm", (0.04, 0.07),
           material_per_unit=(4, 7), waste_factor=0.08),
        Op("durchfuehrung", "Wanddurchführung herstellen und abdichten", "Stk", (0.5, 1.0),
           debris_kg_per_unit=(3, 10), qty_from="ek_durchbruch"),
        Op("absicherung", "Absicherung (LS) im Verteiler", "Stk", (0.5, 1.0),
           material_per_unit=(30, 80), qty_from="once"),
        Op("fi", "FI-Schutzschalter 30 mA ergänzen", "Stk", (0.5, 0.5),
           material_per_unit=(40, 60), qty_from="once", optional=True),
        Op("anschluss", "Beide Enden anschließen und messen", "Stk", (0.8, 1.5),
           material_per_unit=(10, 30), qty_from="once"),
    ],
)

# ── Badlüfter ────────────────────────────────────────────────────────────
# DE band: aroundhome.de complete 150-600. Devices: aroundhome 30-80 simple,
# 80-200 better; wall duct 50-100. Hours est.; cable as `aussensteckdose`.
BADLUEFTER = J(
    key="elektrik.badluefter", trade="elektrik", group=G, segment=S,
    label_de="Badlüfter tauschen oder einbauen", unit="Stk",
    messy=False, setup_hours=(0.4, 0.7), typical_size=(1, 3), band_basis="per_unit",
    market_band_at=None, market_band_de=(150, 600), confidence="low",
    offer_without_band=["AT"], sources=[AH_LUEFTER, CI_LUEFTER],
    note_keys=["e_befund", "luefter_schacht"],
    guided_form=[
        Q("bl_anzahl", "Anzahl Lüfter", "number", unit="Stk", default=1, affects="qty"),
        Q("bl_art", "Einbau", "choice", affects="variant",
          options=[("tausch", "Alten Lüfter tauschen"),
                   ("schacht", "Neu, Anschluss an einen vorhandenen Schacht"),
                   ("wand", "Neu, durch die Außenwand")],
          default="tausch", drops={"schacht": ["ausbau"], "wand": ["ausbau"]},
          adds={"wand": ["kernbohrung", "wandrohr"]}),
        Q("bl_steuerung", "Steuerung", "choice", affects="variant",
          options=[("licht", "Mit dem Licht oder Schalter"),
                   ("sensor", "Nachlauf oder Feuchtesensor")],
          default="licht",
          material_uplift={"sensor": (1.50, 1.67)}, material_uplift_ops={"sensor": ["luefter"]},
          op_labels={"sensor": {"luefter": "Lüfter mit Nachlauf oder Feuchtesensor liefern"}}),
        Q("bl_leitung", "Stromleitung an der Stelle vorhanden?", "bool", affects="variant",
          default=True, adds={False: ["leitung"]}),
        Q("bl_laenge", "Leitungslänge, wenn neu", "number", unit="lfm", default=5,
          affects="variant"),
        Q("bl_liefern", "Lüfter mitliefern?", "bool", affects="variant", default=True,
          drops={False: ["luefter"]}, note_if={False: "geraet_bauseits"}),
    ],
    operations=[
        Op("ausbau", "Alten Lüfter ausbauen", "Stk", (0.15, 0.30)),
        Op("montage", "Lüfter montieren und anschließen", "Stk", (0.4, 0.7),
           material_per_unit=(5, 15)),
        Op("luefter", "Lüfter liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(30, 80)),
        Op("leitung", "Zuleitung verlegen", "lfm", (0.08, 0.15), material_per_unit=(2, 4),
           qty_from="each:bl_laenge", optional=True),
        Op("kernbohrung", "Kernbohrung durch die Außenwand", "Stk", (1.0, 1.5),
           debris_kg_per_unit=(5, 15), optional=True),
        Op("wandrohr", "Wandrohr und Außengitter einsetzen", "Stk", (0.3, 0.5),
           material_per_unit=(50, 100), optional=True),
        Op("test", "Funktion und Luftzug prüfen", "Stk", (0.10, 0.15)),
    ],
)

# ── Baustrom ─────────────────────────────────────────────────────────────
# The pages price parts, not one job: no band. Rent 37-150 a month
# (meister-job), 60-120 (hausjournal): the line runs 37-120. Hours est., set
# so that setting up and taking down land near meister-job's 150-300.
BAUSTROM = J(
    key="elektrik.baustrom", trade="elektrik", group=G, segment=S,
    label_de="Baustrom einrichten (Baustromverteiler)", unit="Stk",
    messy=False, setup_hours=(0.5, 0.9), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[MJ_BAUSTROM, HJ_BAUSTROM],
    note_keys=["baustrom_kosten", "baustrom_dauer"],
    guided_form=[
        Q("bt_monate", "Dauer", "number", unit="Monate", default=6, affects="variant"),
        Q("bt_verteiler", "Baustromverteiler", "choice", affects="variant",
          options=[("miete", "Wird gemietet"), ("bauseits", "Stellt der Auftraggeber")],
          default="miete", drops={"bauseits": ["miete"]}, note_if={"bauseits": "geraet_bauseits"}),
        Q("bt_laenge", "Leitung bis zum Anschlusspunkt", "number", unit="lfm", default=10,
          affects="variant"),
        Q("bt_erder", "Tiefenerder setzen?", "bool", affects="variant", default=True,
          drops={False: ["erder"]}),
        Q("bt_wiederholung", "Wiederholungsprüfungen während der Bauzeit", "number", unit="Stk",
          default=0, affects="variant"),
        Q("bt_abbau", "Abbau am Ende?", "bool", affects="variant", default=True,
          drops={False: ["abbau"]}),
    ],
    operations=[
        Op("anmeldung", "Anmeldung beim Netzbetreiber", "Stk", (0.3, 0.6)),
        Op("aufbau", "Verteiler aufstellen und anschließen", "Stk", (0.8, 1.5),
           material_per_unit=(10, 30)),
        Op("leitung", "Zuleitung auslegen und sichern", "lfm", (0.03, 0.06),
           material_per_unit=(1, 3), qty_from="each:bt_laenge"),
        Op("erder", "Tiefenerder einschlagen und anschließen", "Stk", (0.6, 1.0),
           material_per_unit=(30, 50)),
        Op("pruefung", "Erstprüfung mit Protokoll", "Stk", (0.4, 0.7)),
        Op("miete", "Miete Baustromverteiler", "Monat", (0.0, 0.0), kind="material",
           material_per_unit=(37, 120), qty_from="each:bt_monate"),
        Op("wiederholung", "Wiederholungsprüfung mit Anfahrt", "Stk", (0.7, 1.3),
           qty_from="each:bt_wiederholung"),
        Op("abbau", "Verteiler abbauen und abholen", "Stk", (0.5, 0.9)),
    ],
)

# ── Außen- und Gartenbeleuchtung ─────────────────────────────────────────
# Lamp prices from clean-invoice.com. No page prices one installed garden
# light (daibau: mounting only, 40-90): no band. Hours est.
GARTENLICHT = J(
    key="elektrik.gartenbeleuchtung", trade="elektrik", group=G, segment=S,
    label_de="Garten- und Wegbeleuchtung installieren", unit="Stk",
    messy=False, setup_hours=(0.5, 1.0), typical_size=(3, 12), band_basis="per_unit",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[CI_AUSSENLICHT, DB_LICHT],
    note_keys=["e_befund", "leuchte_aussen"],
    guided_form=[
        Q("gl_anzahl", "Anzahl Leuchten", "number", unit="Stk", default=6, affects="qty"),
        Q("gl_art", "Leuchten", "choice", affects="variant",
          options=[("poller", "Pollerleuchten"), ("boden", "Bodenstrahler"),
                   ("spot", "Gartenspots 12 V mit Trafo"), ("wand", "Wandleuchten"),
                   ("bauseits", "Stellt der Auftraggeber")],
          default="poller",
          drops={a: ["poller"] for a in ("boden", "spot", "wand", "bauseits")},
          adds={"boden": ["boden"], "spot": ["spot", "trafo"], "wand": ["wand"]},
          note_if={"bauseits": "geraet_bauseits"}),
        Q("gl_kabel", "Leitungslänge gesamt", "number", unit="lfm", default=20,
          affects="variant"),
        Q("gl_graben", "Graben für das Erdkabel", "choice", affects="variant",
          options=[("bauseits", "Nicht nötig oder bauseits"), ("uns", "Machen wir")],
          default="bauseits", adds={"uns": ["graben"]},
          note_if={"uns": "leitungen_im_boden", "bauseits": "graben_nicht_enthalten"}),
        Q("gl_steuerung", "Steuerung", "choice", affects="variant",
          options=[("schalter", "Vorhandener Schalter"),
                   ("automatik", "Dämmerungsschalter oder Bewegungsmelder")],
          default="schalter", adds={"automatik": ["steuerung"]}),
    ],
    operations=[
        Op("montage", "Leuchte setzen und anschließen", "Stk", (0.5, 0.9),
           material_per_unit=(5, 18)),
        Op("poller", "Pollerleuchte liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(50, 200)),
        Op("boden", "Bodenstrahler liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(30, 100), optional=True),
        Op("spot", "Gartenspot 12 V liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(20, 80), optional=True),
        Op("wand", "Außen-Wandleuchte liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(30, 150), optional=True),
        Op("trafo", "Trafo setzen und anschließen", "Stk", (0.3, 0.5), material_per_unit=(40, 80),
           qty_from="once", optional=True),
        Op("graben", "Graben ausheben und verfüllen", "lfm", (0.25, 0.45), rate_trade="garten",
           qty_from="gl_kabel", optional=True),
        Op("kabel", "Erdkabel einlegen", "lfm", (0.04, 0.07), material_per_unit=(2, 4),
           waste_factor=0.08, qty_from="gl_kabel"),
        Op("steuerung", "Dämmerungsschalter oder Bewegungsmelder setzen", "Stk", (0.25, 0.50),
           material_per_unit=(15, 50), qty_from="once", optional=True),
        Op("pruefung", "Messung und Funktionsprüfung", "Stk", (0.3, 0.5), qty_from="once"),
    ],
)

# ── Notstrom-Einspeisung ─────────────────────────────────────────────────
# No page prices the job: no band, every hour est. The manual switch is
# Hager's list price (345.65 for 40 A, 504.51 for 63 A, net); the automatic
# one and the inlet are est.
NOTSTROM = J(
    key="elektrik.notstrom", trade="elektrik", group=G, segment=S,
    label_de="Notstrom-Einspeisung mit Umschalter einbauen", unit="Stk",
    messy=False, setup_hours=(0.6, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[HAGER],
    note_keys=["notstrom_trennung", "notstrom_geraet", "abschaltung"],
    guided_form=[
        Q("no_art", "Umschaltung", "choice", affects="variant",
          options=[("hand", "Von Hand"), ("auto", "Automatisch")], default="hand",
          drops={"auto": ["umschalter"]}, adds={"auto": ["automatik"]}),
        Q("no_quelle", "Woher kommt der Strom?", "choice", affects="variant",
          options=[("aggregat", "Notstromaggregat über Einspeisestecker"),
                   ("speicher", "PV-Speicher oder Wechselrichter mit Ersatzstrom")],
          default="aggregat", drops={"speicher": ["stecker"]}),
        Q("no_kreise", "Stromkreise, die weiterlaufen sollen", "number", unit="Stk", default=4,
          affects="variant", help_de="Zum Beispiel Kühlschrank, Heizung, Licht, Router."),
        Q("no_laenge", "Leitungslänge", "number", unit="lfm", default=8, affects="variant"),
        Q("no_platz", "Platz im Verteiler frei?", "bool", affects="variant", default=True,
          adds={False: ["verteiler_erweitern"]}, note_if={False: "unterverteiler_enthalten"}),
        Q("no_erdung", "Erdung für den Notbetrieb vorhanden?", "choice", affects="note",
          options=[("ja", "Ja"), ("nein", "Nein"), ("unbekannt", "Unbekannt")],
          default="unbekannt", note_if={"nein": "notstrom_erdung", "unbekannt": "notstrom_erdung"}),
    ],
    operations=[
        Op("umschalter", "Netzumschalter setzen und verdrahten", "Stk", (2.0, 3.5),
           material_per_unit=(345, 505)),
        Op("automatik", "Automatische Umschalteinrichtung setzen und verdrahten", "Stk",
           (3.0, 5.0), material_per_unit=(600, 1200), optional=True),
        Op("stecker", "Einspeisestecker außen setzen", "Stk", (0.5, 1.0),
           material_per_unit=(40, 100)),
        Op("leitung", "Zuleitung verlegen", "lfm", (0.08, 0.15), material_per_unit=(4, 7),
           qty_from="each:no_laenge"),
        Op("kreise", "Stromkreis auf den Notbetrieb umlegen", "Stk", (0.3, 0.5),
           material_per_unit=(3, 8), qty_from="each:no_kreise"),
        Op("verteiler_erweitern", "Verteiler erweitern (Unterverteiler)", "Stk", (1.5, 3.0),
           material_per_unit=(150, 400), optional=True),
        Op("pruefung", "Messung, Probebetrieb und Einweisung", "Stk", (0.8, 1.5)),
    ],
)

# ── PV-Wechselrichter tauschen ───────────────────────────────────────────
# photovoltaik.info (29.05.2026): 1,300-3,100 complete, device 1,000-2,500,
# labour 300-600. Up to 30 kWp only, so that the German 0 % rate (§ 12 Abs. 3
# UStG: the components a PV system needs, and their installation; dejure.org,
# 1.1.2027) holds for every answer of the form.
WECHSELRICHTER = J(
    key="elektrik.wechselrichter", trade="elektrik", group=G, segment=S,
    label_de="PV-Wechselrichter tauschen (bis 30 kWp)", unit="Stk",
    messy=False, setup_hours=(0.5, 0.9), typical_size=(1, 1), band_basis="total",
    market_band_at=None, market_band_de=(1300, 3100), confidence="low", vat_de="pv_zero",
    offer_without_band=["AT"], sources=[PI_WR],
    note_keys=["wr_passend"],
    guided_form=[
        Q("wr_kwp", "Größe der Anlage", "choice", affects="variant",
          options=[("bis_10", "Bis 10 kWp"), ("10_30", "Über 10 bis 30 kWp")],
          default="bis_10",
          uplift={"10_30": (0.20, 0.40)}, uplift_ops={"10_30": ["ausbau", "montage"]},
          material_uplift={"10_30": (0.40, 0.80)}, material_uplift_ops={"10_30": ["geraet"]},
          note_if={"10_30": "wr_groesse"}),
        Q("wr_typ", "Art", "choice", affects="variant",
          options=[("string", "Ohne Speicher"), ("hybrid", "Hybrid, mit Speicher")],
          default="string", adds={"hybrid": ["speicher"]}),
        Q("wr_grund", "Grund", "choice", affects="note",
          options=[("defekt", "Gerät ist defekt"), ("garantie", "Garantie läuft noch"),
                   ("speicher", "Ein Speicher kommt dazu")],
          default="defekt", note_if={"garantie": "wr_garantie"}),
        Q("wr_liefern", "Gerät mitliefern?", "bool", affects="variant", default=True,
          drops={False: ["geraet"]}, note_if={False: "geraet_bauseits"}),
    ],
    operations=[
        Op("ausbau", "Alten Wechselrichter freischalten und ausbauen", "Stk", (0.6, 1.0)),
        Op("geraet", "Wechselrichter liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(1000, 2500)),
        Op("montage", "Wechselrichter montieren und anschließen", "Stk", (1.5, 2.5),
           material_per_unit=(20, 60)),
        Op("speicher", "Speicher anbinden und einrichten", "Stk", (0.5, 1.0), optional=True),
        Op("inbetriebnahme", "Einstellen, Messung und Inbetriebnahme", "Stk", (0.8, 1.3)),
        Op("meldung", "Änderung beim Netzbetreiber melden", "Stk", (0.3, 0.6)),
    ],
)

# ── PV netzseitig anschließen ────────────────────────────────────────────
# AT band: werkflow.at (2026, net) PV-Anschluss 900-1,600. Hours est., set
# inside it. The control device: ElWG § 76 (BGBl. I 91/2025), from 3.68 kW
# since 1 June 2026, at the operator's cost; its price is not sourced.
PV_ANSCHLUSS = J(
    key="elektrik.pv_anschluss", trade="elektrik", group=G, segment=S,
    label_de="PV-Anlage ans Netz anschließen und anmelden", unit="Stk",
    messy=False, setup_hours=(0.6, 1.0), typical_size=(1, 1), band_basis="total",
    market_band_at=(900, 1600), market_band_de=None, confidence="low",
    offer_without_band=["DE"], sources=[WF_PV],
    note_keys=["pa_umfang", "pa_steuerung_at", "pa_steuer_de", "abschaltung"],
    guided_form=[
        Q("pa_kwp", "Größe der Anlage", "choice", affects="variant",
          options=[("bis_10", "Bis 10 kWp"), ("10_30", "Über 10 bis 30 kWp")],
          default="bis_10",
          uplift={"10_30": (0.20, 0.40)}, uplift_ops={"10_30": ["leitung", "pruefung"]},
          material_uplift={"10_30": (0.50, 1.00)}, material_uplift_ops={"10_30": ["leitung"]}),
        Q("pa_wr", "Wechselrichter", "choice", affects="variant",
          options=[("haengt", "Hängt schon, nur anschließen"),
                   ("montieren", "Auch montieren (Gerät ist da)")],
          default="haengt", adds={"montieren": ["wechselrichter"]}),
        Q("pa_laenge", "Leitung vom Wechselrichter zum Verteiler", "number", unit="lfm",
          default=10, affects="variant"),
        Q("pa_platz", "Platz im Verteiler frei?", "bool", affects="variant", default=True,
          adds={False: ["verteiler_erweitern"]}, note_if={False: "unterverteiler_enthalten"}),
        Q("pa_uess", "Überspannungsschutz einbauen?", "bool", affects="variant", default=True,
          drops={False: ["uess"]}),
        Q("pa_anmeldung", "Anmeldung beim Netzbetreiber übernehmen?", "bool", affects="variant",
          default=True, drops={False: ["anmeldung"]}, note_if={True: "netzanmeldung"}),
        Q("pa_steuerbox", "Steuergerät für den Netzbetreiber anschließen?", "bool",
          affects="variant", default=False, adds={True: ["steuerbox"]},
          note_if={True: "pa_steuerbox_geraet"}),
    ],
    operations=[
        Op("absicherung", "Absicherung und FI im Verteiler", "Stk", (0.5, 1.0),
           material_per_unit=(70, 140)),
        Op("leitung", "Wechselstromleitung verlegen", "lfm", (0.10, 0.18),
           material_per_unit=(4, 7), waste_factor=0.08, qty_from="each:pa_laenge"),
        Op("wechselrichter", "Wechselrichter montieren", "Stk", (1.5, 2.5),
           material_per_unit=(20, 60), optional=True),
        Op("verteiler_erweitern", "Verteiler erweitern (Unterverteiler)", "Stk", (1.5, 3.0),
           material_per_unit=(150, 400), optional=True),
        Op("uess", "Überspannungsschutz Typ 1+2", "Stk", (0.5, 0.5),
           material_per_unit=(120, 300)),
        Op("steuerbox", "Steuergerät anschließen und prüfen", "Stk", (0.5, 1.0), optional=True),
        Op("pruefung", "Messung, Prüfprotokoll und Inbetriebnahme", "Stk", (1.0, 1.8)),
        Op("anmeldung", "Anmeldung und Fertigmeldung beim Netzbetreiber", "Stk", (1.0, 2.0)),
    ],
)

# ── Sicherheits- und Notbeleuchtung ──────────────────────────────────────
# WKO (01.01.2026): yearly, at most 15 months apart. No page prices it: no
# band, hours est.; no battery price could be opened, so the exchange is
# labour and the battery is charged at cost (note).
NOTLICHT = J(
    key="elektrik.notlicht_pruefung", trade="elektrik", group=G, segment=S,
    label_de="Sicherheits- und Notbeleuchtung prüfen", unit="Stk",
    messy=False, setup_hours=(0.4, 0.8), typical_size=(5, 40), band_basis="per_unit",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[WKO_NL],
    note_keys=["notlicht_intervall", "befund_maengel_extra"],
    guided_form=[
        Q("nl_anzahl", "Anzahl Leuchten", "number", unit="Stk", default=10, affects="qty"),
        Q("nl_system", "System", "choice", affects="variant",
          options=[("einzel", "Leuchten mit eigenem Akku"),
                   ("zentral", "Zentrale Batterieanlage")],
          default="einzel", adds={"zentral": ["zentrale"]}),
        Q("nl_dauertest", "Dauertest über die volle Betriebszeit?", "bool", affects="variant",
          default=True, drops={False: ["dauertest"]}),
        Q("nl_akkus", "Akkus tauschen", "number", unit="Stk", default=0, affects="variant",
          help_de="Nur die Arbeitszeit. Die Akkus kommen nach Verbrauch dazu."),
        Q("nl_hoehe", "Leuchten über 3,5 m Höhe?", "bool", affects="note", default=False,
          note_if={True: "arbeitsbuehne"}),
    ],
    operations=[
        Op("leuchte", "Leuchte prüfen", "Stk", (0.05, 0.10)),
        Op("zentrale", "Zentrale Batterieanlage prüfen", "Stk", (0.8, 1.5), qty_from="once",
           optional=True),
        Op("dauertest", "Dauertest begleiten und auswerten", "Stk", (1.0, 1.5),
           qty_from="once"),
        Op("akku", "Akku tauschen (Arbeitszeit)", "Stk", (0.20, 0.35), qty_from="nl_akkus"),
        Op("protokoll", "Prüfprotokoll und Eintrag ins Prüfbuch", "Stk", (0.3, 0.6),
           qty_from="once"),
    ],
)

# ── WLAN ─────────────────────────────────────────────────────────────────
# No usable price for access points was found, so the devices stay with the
# customer and only the work is priced; cable as `datendose`. Hours est.
WLAN = J(
    key="elektrik.wlan", trade="elektrik", group=G, segment=S,
    label_de="WLAN-Access-Points und Heimnetz einrichten", unit="Stk",
    messy=False, setup_hours=(0.3, 0.6), typical_size=(1, 6), band_basis="per_unit",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[],
    note_keys=["geraet_bauseits", "wlan_reichweite"],
    guided_form=[
        Q("ap_anzahl", "Anzahl Access-Points", "number", unit="Stk", default=2, affects="qty"),
        Q("ap_leitung", "Netzwerkleitung vorhanden?", "bool", affects="variant", default=True,
          adds={False: ["leitung"]}),
        Q("ap_laenge", "Leitungslänge je Access-Point, wenn neu", "number", unit="lfm",
          default=12, affects="variant",
          help_de="In Rohren, Schächten oder Hohlräumen. Schlitze sind hier nicht gerechnet."),
        Q("ap_schrank", "Kleinen Netzwerkschrank setzen?", "bool", affects="variant",
          default=False, adds={True: ["schrank"]}),
        Q("ap_einrichtung", "Netz einrichten und einweisen?", "bool", affects="variant",
          default=True, drops={False: ["einrichtung"]}),
    ],
    operations=[
        Op("leitung", "Datenleitung einziehen und auflegen", "lfm", (0.02, 0.04),
           material_per_unit=(1.2, 2.5), qty_from="each:ap_laenge", optional=True),
        Op("montage", "Access-Point montieren und anschließen", "Stk", (0.3, 0.6),
           material_per_unit=(3, 8)),
        Op("schrank", "Netzwerkschrank setzen und verdrahten", "Stk", (1.0, 2.0),
           material_per_unit=(80, 200), qty_from="once", optional=True),
        Op("einrichtung", "WLAN einrichten, Empfang messen und einweisen", "Stk", (0.5, 1.0),
           qty_from="once"),
    ],
)

# ── Treppenhaus auf LED ──────────────────────────────────────────────────
# clean-invoice.com prices whole staircases (400-800), no single light: no
# band. Lamps 30-90 and every hour est.
TREPPENLICHT = J(
    key="elektrik.treppenhauslicht", trade="elektrik", group=G, segment=S,
    label_de="Treppenhausbeleuchtung auf LED umrüsten", unit="Stk",
    messy=False, setup_hours=(0.5, 0.9), typical_size=(3, 20), band_basis="per_unit",
    market_band_at=None, market_band_de=None, confidence="low",
    offer_without_band=BOTH, sources=[CI_TREPPE],
    note_keys=["e_befund", "abschaltung"],
    guided_form=[
        Q("sh_anzahl", "Anzahl Leuchten", "number", unit="Stk", default=6, affects="qty"),
        Q("sh_steuerung", "Steuerung", "choice", affects="variant",
          options=[("bleibt", "Bleibt wie sie ist"), ("automat", "Neuer Treppenlichtautomat"),
                   ("sensor", "Bewegungsmelder in jeder Leuchte")],
          default="bleibt", adds={"automat": ["automat"], "sensor": ["sensor"]}),
        Q("sh_hoehe", "Leuchten über 3 m Höhe?", "bool", affects="note", default=False,
          note_if={True: "arbeitsbuehne"}),
        Q("sh_liefern", "Leuchten mitliefern?", "bool", affects="variant", default=True,
          drops={False: ["leuchte"]}, note_if={False: "geraet_bauseits"}),
        Q("sh_notlicht", "Gibt es dort auch Notleuchten?", "bool", affects="note",
          default=False, note_if={True: "notlicht_getrennt"}),
    ],
    operations=[
        Op("demontage", "Alte Leuchte abnehmen", "Stk", (0.10, 0.20)),
        Op("montage", "LED-Leuchte montieren und anschließen", "Stk", (0.3, 0.5),
           material_per_unit=(3, 8)),
        Op("leuchte", "LED-Leuchte liefern", "Stk", (0.0, 0.0), kind="material",
           material_per_unit=(30, 90)),
        Op("automat", "Treppenlichtautomat setzen", "Stk", (0.3, 0.6),
           material_per_unit=(30, 80), qty_from="once", optional=True),
        Op("sensor", "Bewegungsmelder je Leuchte ergänzen und einstellen", "Stk", (0.05, 0.10),
           material_per_unit=(10, 30), optional=True),
        Op("pruefung", "Messung und Funktionsprüfung", "Stk", (0.3, 0.5), qty_from="once"),
    ],
)

JOBS = [REGIE, ERDUNG, ERDKABEL, BADLUEFTER, BAUSTROM, GARTENLICHT, NOTSTROM, WECHSELRICHTER,
        PV_ANSCHLUSS, NOTLICHT, WLAN, TREPPENLICHT]


def check_keys(priced) -> None:
    """Fails the build when a question of these jobs would pick up a price
    from `pricing.PRICING` that was not meant for it."""
    clash = sorted({q.key for j in JOBS for q in j.guided_form} & set(priced))
    assert not clash, f"audit_elektrik question keys priced by pricing.PRICING: {clash}"
