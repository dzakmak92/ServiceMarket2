"""Wave E P09b: Solar, Solarthermie, PV service and dezentrale Lüftung.

Findings elektrik-01 (+ dach_fassade-03, market_at-07, market_de-02),
elektrik-20 (+ dach_fassade-09, service-05, market_de-16, bundles_upsell-09),
heizung-13 and heizung-14. The Klima half of the package (heizung-11,
heizung-12, buyer_vu-17) edits `heizung_klima.py` in place.

Every page below was opened for this change (24.12.2026). The structured
sources are in `sources.py` (block "Wave E P09b"); the figures are repeated
here only where a band or an hour is derived from them.

**How a band is set when the page does not say net or gross** (as in
`heizung_klima.py`): the lower end reads the figure as gross (÷ 1.19 DE,
÷ 1.20 AT), the upper end as net, so either reading lies inside it.

**PV and VAT.** In Germany the supply and installation of a PV system and of
"Speicher, die dazu dienen, den mit Solarmodulen erzeugten Strom zu
speichern" are taxed at 0 % (§ 12 Abs. 3 Nr. 1 and Nr. 4 UStG, wording read
on dejure.org/gesetze/UStG/12.html, 24.12.2026), so a German price for a
battery is the same net and gross and the battery job carries `vat_de =
"pv_zero"` like `solar.pv_dach`. The estimator compares the job's quantity
with 30: for the battery that is kWh, not kWp, so a battery over 30 kWh gets
the "bitte prüfen" note and the standard rate, which is the safe side. In
Austria the 0 % rate ended early: "seit dem 01.04.2025 fällt beim Kauf und
bei der Installation einer PV-Anlage für Privatpersonen in der Regel wieder
20 % Umsatzsteuer an" (infina.at, 19.02.2026). No AT change is needed: an AT
quote already carries the standard rate.

**Austria.** No Austrian page prices a battery per kWh, a PV cleaning or a PV
check, so those three jobs have no AT band and are not offered in Austria
(`estimator.jobs(country=...)`, as for the German Zählerschrank). Solarthermie
has one Austrian page (herold.at, last updated 03.08.2021); its band is set
from it and the job says the date.

Hours are fitted so that the default answers land inside the bands at the
catalogue's own rates (solar AT 55-85 / DE 55-90, heizung AT 77-125 / DE
68-112, elektrik AT 68-115 / DE 62-112). "Reasoned" marks an hour or a
material figure that no page prices; the line total around it is sourced.

Question keys carry a job prefix (sp_, pr_, pc_, st_) so no generic entry in
`pricing.py` can overwrite them.
"""
from schema import JobType as J, Operation as Op, Question as Q

G_SOLAR, S_SOLAR = "Erneuerbare Energien", "Solarteur"
G_HZ = "Heizung"


# ══ PV-Batteriespeicher nachrüsten (elektrik-01) ══════════════════════════
#
# Band DE 400-650 EUR per kWh: ADAC "PV-Stromspeicher" (03.12.2026) prices the
# complete package "mit Wechselrichter, Elektriker" at "400 bis 650 Euro pro
# kWh"; 42watt.de "PV-Speicher nachrüsten" (23.12.2026) quotes the
# Verbraucherzentrale's 300-700 EUR per kWh for storage from 5 kWh (Stand
# 02.07.2026). VAT: 0 % in DE (above), so the figures are net. Checked at the
# app-open 10 kWh (typical 5-15), i.e. 4,000-6,500 EUR for 10 kWh, which is
# also ADAC's "5–10-kWh-Speicher ... inklusive Montage meist zwischen 2500 und
# 6500 Euro". Default DE ≈ 5,850 EUR (585 EUR/kWh).
#
# The lines:
#  · speicher: ADAC "Mit 300 bis 420 Euro pro Kilowattstunde (kWh)" for the
#    hardware alone; the module hours per kWh are reasoned.
#  · wechselrichter: ADAC 10 kWh "zwischen 3100 und 4200 Euro" device only,
#    "inkl. Wechselrichter zwischen 4000 und 5200 Euro"; 5 kWh 1,500-2,500 vs
#    2,500-3,500. The inverter is therefore about 900-1,000 EUR. Dropped when
#    a storage-ready hybrid inverter is already there.
#  · montage + setup + inbetriebnahme: ADAC "Montage- und Installationskosten"
#    "ungefähr 1000 bis 3000 Euro" (EFH); 42watt repeats it. ≈ 11.5 h and
#    150-350 EUR of cable and protection devices (reasoned) ≈ 1,080 EUR DE.
#  · umbau_eigenverbrauch: 42watt (Verbraucherzentrale) "Umbau auf
#    Eigenverbrauch ... ab 200 Euro, mit neuem Zählerschrank bis etwa 2.000
#    Euro"; the 200 is the line (2.75 h at the DE solar mid rate), the
#    Zählerschrank is its own job (cross-sell, links_gold).
#  · Not- und Ersatzstrom: ADAC gives no price ("Wirtschaftlich sinnvoll wäre
#    das aber voraussichtlich nicht"), so the answer prints a note only.
SPEICHER = J(
    key="solar.speicher_nachruesten", trade="solar", group=G_SOLAR, segment=S_SOLAR,
    label_de="PV-Batteriespeicher nachrüsten", unit="kWh", messy=False,
    vat_de="pv_zero",
    setup_hours=(2.0, 3.0), typical_size=(5, 15),
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(400, 650), band_basis="per_unit",
    confidence="medium",
    note_keys=["speicher_zaehlerschrank", "netzbetreiber_entgelte_speicher"],
    guided_form=[
        Q("sp_wr", "Wechselrichter für den Speicher", "choice", affects="variant",
          options=[("neu", "Neuer Batterie- oder Hybridwechselrichter"),
                   ("vorhanden", "Speicherfähiger Hybridwechselrichter ist vorhanden")],
          default="neu", drops={"vorhanden": ["wechselrichter"]}),
        # § 12 Abs. 3 UStG counts the PV system's kWp, not the battery's kWh;
        # a battery added later to an existing system is covered too (LfSt
        # Bayern, "Hilfe zu Photovoltaikanlagen", Juni 2025, 3.2 and 9.3).
        Q("sp_ueber_30kwp", "Die PV-Anlage hat mehr als 30 kWp", "bool", affects="note",
          default=False, derive={"pv_over_limit": True}),
        Q("sp_volleinspeiser", "Anlage speist bisher voll ein (Umbau auf Eigenverbrauch)",
          "bool", affects="variant", default=False,
          adds={"True": ["umbau_eigenverbrauch"]}),
        Q("sp_notstrom", "Not- oder Ersatzstrom gewünscht", "choice", affects="note",
          options=[("ohne", "Nein"),
                   ("notstrom", "Notstrom-Steckdose am Speicher"),
                   ("ersatzstrom", "Ersatzstrom für das ganze Haus")],
          default="ohne",
          note_if={"notstrom": "speicher_notstrom_gesondert",
                   "ersatzstrom": "speicher_notstrom_gesondert"}),
    ],
    operations=[
        Op("speicher", "Batteriespeicher (Batteriemodule und Batteriemanagement)", "kWh",
           (0.15, 0.25), material_per_unit=(300, 420)),
        Op("wechselrichter", "Batterie- bzw. Hybridwechselrichter", "psch", (0.0, 0.0),
           kind="material", material_per_unit=(900, 1000), qty_from="once"),
        Op("montage", "Speicher aufstellen, AC-/DC-Anschluss, Leitungen und Schutzorgane",
           "psch", (6.0, 10.0), material_per_unit=(150, 350), qty_from="once"),
        Op("inbetriebnahme", "Inbetriebnahme, Energiemanagement einrichten, Einweisung",
           "psch", (1.5, 2.5), qty_from="once"),
        Op("umbau_eigenverbrauch", "Umbau von Volleinspeisung auf Eigenverbrauch",
           "psch", (2.5, 3.0), qty_from="once"),
    ],
)


# ══ PV-Anlage reinigen (elektrik-20, service-05) ══════════════════════════
#
# 42watt.de "PV reinigen" (23.12.2026), table "Marktpreise PV-Reinigung
# Deutschland 2026": "Pro kWp installierter Leistung 10–30 €",
# "10-kWp-Eigenheimanlage komplett 100–300 €, Mittelwert 150 €",
# "Mindestauftragswert (An- und Abfahrt) häufig 200–500 €, auch für kleine
# Anlagen"; VAT not stated. The band per kWp at the app-open 10 kWp: the low
# end is 10 / 1.19 = 8.40, the high end the Mindestauftragswert's top spread
# over 10 kWp, 500 / 10 = 50 (a small system is cleaned at the minimum).
# Default DE ≈ 245 EUR (24.5 EUR/kWp). The condition axis is the cleaning
# trade's `verschmutzung` (how dirty), the access axis the roof's.
#
# Optional positions (not in the band; the pro ticks them):
#  · taubenschutz: priwatt.de "Taubenschutz PV-Anlage" (updated 19.11.2026,
#    a seller's blog, VAT not stated) EFH "Basis-Gittersystem | 400-600 € |
#    300-500 € | 700-1.100 €" (Material | Montage | Gesamt): Montage 300-500
#    at the DE solar mid rate 72.50 is 4.1-6.9 h.
#  · thermografie: 42watt "Drohnen-Inspektion oder ein Thermografie-Check
#    kosten meist 50 bis 150 Euro extra": 0.7-2.0 h at 72.50.
#
# Interval (recur.py): 42watt "Schrägdach ... 20° oder steiler: Praxiswert:
# alle 3 bis 6 Jahre", "Flachdach unter 15°: alle 1 bis 3 Jahre", "Nähe
# Industrie, Hauptstraße, Bahnlinie: alle 1 bis 2 Jahre". The shorter end
# is the suggestion; the pro changes it.
PV_REINIGUNG = J(
    key="solar.pv_reinigung", trade="solar", group=G_SOLAR, segment=S_SOLAR,
    label_de="PV-Anlage reinigen", unit="kWp", messy=False,
    setup_hours=(1.0, 2.0), typical_size=(5, 15),
    setup_label_de="Anfahrt, Sicherung und Aufbau der Reinigungsanlage",
    offer_without_band=["AT"],
    market_band_at=None, market_band_de=(8.40, 50), band_basis="per_unit",
    confidence="medium",
    note_keys=["pv_reinigung_ohne_chemie"],
    guided_form=[
        Q("pr_lage", "Dach und Umgebung", "choice", affects="note",
          options=[("schraeg", "Schrägdach ab 20°, Wohngebiet"),
                   ("flach", "Flachdach oder flach geneigt (unter 15°)"),
                   ("belastet", "Nähe Industrie, Hauptstraße, Bahn oder Landwirtschaft")],
          default="schraeg",
          note_if={"schraeg": "pv_reinigung_intervall_schraeg",
                   "flach": "pv_reinigung_intervall_flach",
                   "belastet": "pv_reinigung_intervall_belastet"}),
        # Heizung audit: the roof axis ("vom Gerüst aus begehbar") does not
        # fit a job done with a pole from the ground. Shares are estimates.
        Q("pr_zugang", "Wie kommt man an die Module?", "choice", affects="variant",
          options=[("stange", "Mit der Stange vom Boden, Balkon oder Flachdach"),
                   ("dach", "Nur auf dem Dach, mit Seilsicherung"),
                   ("buehne", "Nur mit Hubarbeitsbühne")],
          default="stange", uplift={"dach": (0.25, 0.50), "buehne": (0.10, 0.25)},
          uplift_ops={"dach": ["reinigung"], "buehne": ["reinigung"]},
          note_if={"buehne": "pv_reinigung_buehne"}),
    ],
    operations=[
        Op("reinigung", "Module mit Reinstwasser und weicher Bürste reinigen", "kWp",
           (0.10, 0.16), material_per_unit=(0.5, 1.0)),
        Op("taubenschutz", "Taubenschutz-Gitter rund um das Modulfeld montieren", "psch",
           (4.1, 6.9), material_per_unit=(400, 600), optional=True, uplift_exempt=True,
           qty_from="once"),
        Op("thermografie", "Thermografie- bzw. Drohnencheck der Module", "psch",
           (0.7, 2.0), optional=True, uplift_exempt=True, qty_from="once"),
    ],
)


# ══ PV-Anlagencheck (elektrik-20, market_de-16, bundles_upsell-09) ════════
#
# Band DE 210-300 EUR per check: 42watt.de "PV-Speicher nachrüsten"
# (23.12.2026) quotes the Verbraucherzentrale Anlagencheck, "eine
# Sicherheits- und Leistungsprüfung für rund 250 bis 300 Euro" (0 % context,
# but a check is not a supply under § 12 Abs. 3 UStG, so the VAT is read as
# unknown: 250 / 1.19 = 210 to 300). grünes.haus "Wartung PV-Anlage"
# (07/05/2026, VAT not stated): "100 bis 300 € pro Jahr", "etwa 20 bis 25 €
# pro kWp", "die Reinigung der Solarmodule nicht inkludiert". Default DE
# ≈ 240 EUR. The electrician's job, so it is offered now while the solar
# trade is not.
#
# Interval (recur.py): grünes.haus "Alle zwei bis vier Jahre sollten Sie einen
# Solarteur zur Prüfung nach DIN EN 62446-1 VDE beauftragen"; 24 months is
# the suggestion.
PV_CHECK = J(
    key="elektrik.pv_check", trade="elektrik", group="Elektrik", segment="Elektriker",
    # Elektrik audit: one system, one price, so no "Anzahl" that changes
    # nothing (unit psch); the size is asked instead.
    label_de="PV-Anlage prüfen (Anlagencheck)", unit="psch", messy=False,
    setup_hours=(0.5, 0.8), typical_size=(1, 1),
    market_band_at=None, market_band_de=(210, 300), band_basis="total",
    confidence="medium",
    note_keys=["pv_check_reparatur_gesondert"],
    guided_form=[
        Q("pc_anlass", "Anlass der Prüfung", "choice", affects="note",
          options=[("regelmaessig", "Regelmäßige Prüfung"),
                   ("ertrag", "Die Anlage bringt weniger Ertrag"),
                   ("sturm", "Nach Sturm, Hagel oder Schnee")],
          default="regelmaessig",
          note_if={"ertrag": "pv_check_ertrag", "sturm": "pv_check_ertrag"}),
        # Elektrik audit: every string is measured. grünes.haus (2026): 100-300
        # EUR a year, and 20-25 EUR per kWp; the shares are an estimate.
        Q("pc_kwp", "Größe der Anlage", "choice", affects="variant",
          options=[("bis_10", "Bis 10 kWp"), ("10_30", "Über 10 bis 30 kWp"),
                   ("ueber_30", "Über 30 kWp")],
          default="bis_10", uplift={"10_30": (0.50, 0.90), "ueber_30": (1.20, 2.00)},
          uplift_ops={"10_30": ["pruefung"], "ueber_30": ["pruefung"]},
          note_if={"ueber_30": "pv_check_gross"}),
        # Reasoned: reading the battery's log and testing its protection
        # devices is a short extra step.
        Q("pc_speicher", "Batteriespeicher mitprüfen", "bool", affects="variant",
          default=False, adds={"True": ["speicher"]}),
    ],
    operations=[
        Op("pruefung", "Sicht- und Funktionsprüfung, Isolations- und Strangmessung nach DIN EN 62446-1",
           "psch", (1.4, 1.8), qty_from="once"),
        Op("protokoll", "Prüfprotokoll mit Messwerten", "psch", (0.4, 0.6), qty_from="once"),
        Op("speicher", "Batteriespeicher und Schutzeinrichtungen prüfen", "psch",
           (0.4, 0.6), qty_from="once"),
    ],
)


# ══ Solarthermie (heizung-13) ═════════════════════════════════════════════
#
# DE: ADAC "Solarthermie: Kosten, Nutzen und Förderung 2026" (22.07.2026,
# VAT not stated): "3000 bis 6000 Euro für die Warmwasseraufbereitung",
# "7000 bis 10.000 Euro für die Heizungsunterstützung", "sowohl für Warmwasser
# als auch für Heizung kostet 7000 bis 17.000 Euro"; Flachkollektoren "250
# bis 600 Euro" and Röhrenkollektoren "350 bis 800 Euro" per m²; "Circa 30 bis
# 50 Prozent teurer als Flachkollektoren"; sizing "etwa 1,5 Quadratmetern mit
# Flachkollektoren" per person for hot water, "3 Quadratmeter" with heating
# support. Schwäbisch Hall "Kosten Solarthermie" (17.08.2026, VAT not stated,
# "eigene Recherche"): Warmwasser 4,000-6,000, Heizungsunterstützung
# 8,000-12,000 "inklusive Einbau", the same per-m² figures.
#   Band DE Warmwasser 2,521-6,000 (3,000 / 1.19 to 6,000); with heating
#   support (`band_by_answer`) 5,882-12,000 (7,000 / 1.19 to SH's 12,000).
# AT: herold.at "Solarthermie" (last updated 03.08.2021, VAT not stated):
#   "zwischen 5.000 € und 7.000 €" Warmwasser EFH, "Zwischen 9.000 € und
#   12.000 € Gesamtkosten" with heating support, Flachkollektoren "ab ca. 250
#   bis 300 Euro pro m²". Band AT 4,167-7,000 and 7,500-12,000. The page is
#   five years old: bitte prüfen with a current Austrian figure.
# Default (6 m² Flachkollektor, Warmwasser, 4 Personen) DE ≈ 5,330, AT
# ≈ 5,540; with heating support DE ≈ 10,500, AT ≈ 10,850.
#
# Heizung audit: a bivalent solar tank was priced at 600-1,000 EUR while the
# plain tank of `heizung.waermepumpe` is 1,500-2,500. Tanks up by 800, the
# collectors down by 125 per m² (250-350, the lower half of ADAC's 250-600 and
# herold's "ca. 250 bis 300"), so the sourced totals stay.
# The lines: kollektoren per m² at the sourced collector price; speicher,
# leitungen and inbetriebnahme are reasoned hours and material inside the
# sourced system totals. Heizungsunterstützung adds the same collector area
# again (ADAC: 3 instead of 1.5 m² per person) and swaps the solar tank for
# a Kombi-/Pufferspeicher (ADAC "zwischen 750 und 1500 Liter") with its
# integration into the heating (reasoned).
SOLARTHERMIE = J(
    key="heizung.solarthermie", trade="heizung", group=G_HZ, segment="Heizungsinstallateur",
    label_de="Solarthermie-Anlage einbauen", unit="Stk", messy=False,
    setup_hours=(1.5, 2.5), typical_size=(1, 1),
    market_band_at=(4167, 7000), market_band_de=(2521, 6000), band_basis="total",
    band_by_answer={"st_zweck": {"heizung": {"AT": (7500, 12000), "DE": (5882, 12000)}}},
    # Heizung audit: the only Austrian page is from 2021 and no second one
    # was found, so the figures are weak evidence.
    confidence="low",
    note_keys=["solarthermie_heizung_bestand", "statik_dach", "geruest_erforderlich",
               "foerderung"],
    guided_form=[
        Q("st_zweck", "Wofür soll die Anlage arbeiten?", "choice", affects="variant",
          options=[("warmwasser", "Nur Warmwasser"),
                   ("heizung", "Warmwasser und Heizungsunterstützung")],
          default="warmwasser",
          adds={"heizung": ["kollektoren_heizung", "kombispeicher", "einbindung"]},
          drops={"heizung": ["speicher"]}),
        # ADAC: 1.5 m² Flachkollektor (1 m² Röhre) per person for hot water;
        # with heating support the same area again (`kollektoren_heizung`).
        Q("st_m2", "Kollektorfläche für das Warmwasser", "number",
          unit="m2", affects="variant", default=6,
          help_de="Richtwert je Person: 1,5 m² Flachkollektor oder 1 m² Vakuumröhren."),
        Q("st_kollektor", "Kollektorart", "choice", affects="variant",
          options=[("flach", "Flachkollektor"), ("roehre", "Vakuumröhrenkollektor")],
          default="flach",
          material_uplift={"roehre": (0.30, 0.50)},
          material_uplift_ops={"roehre": ["kollektoren", "kollektoren_heizung"]}),
    ],
    operations=[
        Op("kollektoren", "Kollektoren auf dem Dach montieren", "m2", (0.5, 0.9),
           material_per_unit=(250, 350), qty_from="st_m2"),
        Op("kollektoren_heizung", "Zusätzliche Kollektorfläche für die Heizungsunterstützung",
           "m2", (0.5, 0.9), material_per_unit=(250, 350), qty_from="st_m2"),
        Op("speicher", "Solarspeicher (bivalent) mit Solarstation und Regelung", "Stk",
           (3.0, 5.0), material_per_unit=(1300, 1900), qty_from="once"),
        Op("kombispeicher", "Kombi- bzw. Pufferspeicher mit Solarstation und Regelung", "Stk",
           (5.0, 7.0), material_per_unit=(2200, 3400), qty_from="once"),
        Op("leitungen", "Solarleitungen gedämmt vom Dach zum Speicher, Dachdurchführung",
           "psch", (3.0, 5.0), material_per_unit=(150, 300), qty_from="once"),
        Op("einbindung", "Einbindung in die Heizung und Regelung", "psch", (4.0, 6.0),
           material_per_unit=(150, 300), qty_from="once"),
        Op("inbetriebnahme", "Befüllen mit Solarflüssigkeit, Entlüften, Inbetriebnahme",
           "psch", (1.5, 2.5), material_per_unit=(40, 80), qty_from="once"),
    ],
)


# ══ Dezentrale Lüftung (heizung-14) — hidden ══════════════════════════════
#
# Not on the picker: the two pages that price it disagree with themselves.
# co2online "Kontrollierte Wohnraumlüftung" (23.07.2026, VAT not stated) gives
# a whole EFH, "2.500 bis 6.800 € inkl. Einbau" in its table (Quelle Luftbude
# GmbH, Juli 2024) and "ca. 2.500–7.000 € (inkl. Einbau)" in its text, with no
# count of devices. Schwäbisch Hall "Kosten Lüftungsanlage" (BKI, "Netto",
# "Stand: 3. Quartal 2026" against an article date of 26.06.2025) gives a
# dezentrales Abluftgerät "ca. 495 €" (Altbau) and a Gerät mit
# Wärmerückgewinnung "ca. 4.300 €" (Altbau), while its own summary says "ab
# 1.400 €" per device. No band can be read from that, so the job ships hidden
# with no band (COMMON not_doing) and confidence low. The lines are reasoned.
LUEFTUNG_DEZENTRAL = J(
    key="lueftung.dezentral", trade="heizung", group=G_HZ, segment="Lüftungstechnik",
    label_de="Dezentrale Wohnraumlüftung einbauen", unit="Stk", messy=True,
    setup_hours=(1.0, 2.0), typical_size=(2, 8),
    market_band_at=None, market_band_de=None, band_basis="per_unit",
    confidence="low", hidden=True,
    note_keys=["lueftung_elektro_bauseits"],
    operations=[
        Op("kernbohrung", "Kernbohrung durch die Außenwand", "Stk", (1.0, 1.5),
           material_per_unit=(10, 20), debris_kg_per_unit=(10, 25)),
        Op("geraet", "Lüftungsgerät mit Wärmerückgewinnung", "Stk", (0.0, 0.0),
           kind="material", material_per_unit=(400, 900)),
        Op("montage", "Gerät einsetzen, abdichten, Innenblende und Außenhaube montieren",
           "Stk", (1.0, 1.5), material_per_unit=(15, 30)),
    ],
)


NEW_JOBS = [SPEICHER, PV_REINIGUNG, PV_CHECK, SOLARTHERMIE, LUEFTUNG_DEZENTRAL]
