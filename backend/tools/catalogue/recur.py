"""Wave D, upsell and recurring (E24, E25): optional positions and recurrence.

Two kinds of revenue the catalogue promised in its notes and never priced.

**Optional positions (E24, cov-07).** A note that says an item "wird gesondert
angeboten" is a sale the pro could make on the same visit, and nothing on the
card or the quote offered it. Each item below is an `optional=True` operation
on its parent job: no question adds it, so the estimator keeps it out of the
price and returns it as an optional line (`optional_lines`), unticked. The pro
ticks it on the card and it reaches the quote as an "Auf Wunsch zusätzlich
beauftragbar" position (quote_pdf), outside the total until the customer
picks it. The market bands are untouched: the harness (`engine.py`) and the
estimator both skip an optional operation that no answer adds.

Hours only from a source. Each source gives a price for the whole item, not
hours, so the hours are that price divided by the middle of the job's own
catalogue rate in the source's country; the line then prices the sourced
figure at that rate. The items are `uplift_exempt`: the source price is
all-in, and an occupied flat does not make a stump or a pump calculation
dearer. They carry no debris: the sourced price includes disposal where
there is any.

Not priced, no source (the note keeps saying "gesondert angeboten"):
  · maler.wohnung_komplett / maler.strukturputz — Musteranstrich
  · garten.drainage — Sickerschacht
  · elektrik.verteiler_klein — Verteilererweiterung
  · heizung.waermepumpe — Öltank entleeren und entsorgen
Already priced in Wave C, so nothing to add: Isoliergrund and 3. Anstrich
(maler, answer uplifts), Gartentor (garten.zaun `tor_*`), FI nachrüsten
(elektrik.verteiler_klein `fi`), Hubarbeitsbühne (garten.baum*).

**Recurrence (E25, cov-09, gar-21).** Which jobs are maintenance that comes
back, and how often. Read by `/recurring/suggest` to pre-fill a
Wartungsvertrag after the quote is accepted. The cadence is a suggestion the
pro edits in the form; `basis_de` says what it rests on. Not added, for want
of a job: Dachrinnenreinigung (cov-09). Klima-Wartung came with the
Heizung/Klima branch and its ADAC source (merge).
"""
from schema import Operation as Op

# ── E24: optional positions ─────────────────────────────────────────────

# daibau.at/baukostenrechner/hochbau, "Richtpreise: Baumfällung (2026)",
# opened 24.12.2026: "Baumstumpf entfernen" 120-200 EUR/Stk incl. disposal
# (Wurzelstock fräsen 1-3 EUR/cm), VAT not stated, AT. At the galabau AT mid
# rate (45-62 -> 53.50 EUR/h): 120/53.5 = 2.24 h, 200/53.5 = 3.74 h. No DE
# source; DE prices the same hours at its own galabau rate.
SRC_STUBBEN = {"url": "https://www.daibau.at/baukostenrechner/hochbau",
               "figure": "Baumstumpf entfernen 120-200 €/Stk (Wurzelstock fräsen 1-3 €/cm)",
               "unit": "Stk", "as_of": "2026", "vat": "unknown", "country": "AT"}

# clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten (Stand
# April 2026, opened 24.12.2026): hydraulischer Abgleich Verfahren B
# (raumweise, mit Heizlastberechnung) 500-1,200 EUR for an EFH, "inkl. MwSt.",
# DE -> 420-1,008 net. At the DE sanitaer/heizung mid rate (about 90 EUR/h):
# 4.6-11.0 h. No AT source; AT prices the same hours at its own rate.
SRC_ABGLEICH = {"url": "https://clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten",
                "figure": "hydraulischer Abgleich Verfahren B 500-1.200 € (EFH)",
                "unit": "psch", "as_of": "2026-04", "vat": "gross", "country": "DE"}


def _abgleich():
    return Op("hydraulischer_abgleich",
              "Hydraulischer Abgleich (Verfahren B, raumweise)", "psch",
              (4.6, 11.0), optional=True, uplift_exempt=True, qty_from="once")


OPTIONAL_OPS = {
    "garten.baumfaellung": [
        Op("wurzelstock", "Wurzelstock fräsen bzw. entfernen", "Stk", (2.2, 3.7),
           optional=True, uplift_exempt=True, sourced_hours=True)],
    "sanitaer.therme_tausch": [_abgleich()],
    "heizung.heizkoerper": [_abgleich()],
}
OPTIONAL_SOURCES = {
    "garten.baumfaellung": SRC_STUBBEN,
    "sanitaer.therme_tausch": SRC_ABGLEICH,
    "heizung.heizkoerper": SRC_ABGLEICH,
}

# ── E25: recurrence ─────────────────────────────────────────────────────
#
# cadence: a recurring_contracts.cadence (migration 084 adds yearly and
# every_n_months). cadence_from: {question: {answer: cadence or None}}, where
# the job asks how often (None = a one-off, no offer). price_from_quote: the
# quoted price is the price of each visit (a Wartung), not of a one-off
# installation whose follow-up is a different, unpriced visit.
RECURRENCE = {
    "sanitaer.therme_wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "follow_ups": ["dach.kaminkehren"],
        # The job's own label says "jährlich"; Brötje Preisübersicht Wartung
        # 04/2026 prices the Gas-Heiztherme "im Wartungsvertrag" per year.
        "basis_de": "Thermenwartung jährlich (Wartungsvertrag laut Herstellerpreisliste)"},
    "dach.kaminkehren": {
        "cadence": "yearly", "price_from_quote": True,
        # Kehrtarif Wien 2026: "Mindestjahrestarif"; 42watt.de (22.12.2026)
        # states the DE costs per year. Kehrintervalle can be shorter by the
        # Kehrordnung; the pro changes the cadence.
        "basis_de": "Jahrestarif (Kehrtarif Wien 2026; DE: Kosten je Jahr)"},
    "garten.rasenmaehen": {
        "cadence": "fortnightly", "price_from_quote": True,
        "cadence_from": {"haeufigkeit": {"einmalig": None, "14_taegig": "fortnightly",
                                         "woechentlich": "weekly"}},
        "basis_de": "Häufigkeit laut Angebot; Saison April bis Oktober (Vorschlag, bitte anpassen)",
        # A mowing contract offered in December started in January. The
        # months are a default for the pro to change, not a sourced fact;
        # 14 fortnightly visits from 1 April end on 30 September.
        "season_months": [4, 10],
        # gar-21: one sourced season example, shown as such and nothing more.
        # lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich (07.12.2026,
        # via the garten review): 400 m² lawn, 14 visits a season, about
        # 630 EUR (VAT not stated). The months follow from 14 visits
        # fortnightly; billing per month is how the review's sources sell it.
        "season": {"visits": 14, "billing": "monthly",
                   "example_de": "Beispiel lokali.at (07.12.2026): 400 m² Rasen, "
                                 "14 Einsätze je Saison, rund 630 € (USt. nicht angegeben)",
                   "source": {"url": "https://lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich",
                              "figure": "400 m², 14 Einsätze, ca. 630 € je Saison",
                              "unit": "Saison", "as_of": "2026-12-07", "vat": "unknown",
                              "country": "AT"}}},
    "garten.winterdienst": {
        # Triggered by snow, not by the calendar (recurring.py): no dates.
        # daibau.at/baukostenrechner/winterdienst (2026, via the garten
        # review): "Privat Saison Nov-März ca. 30-80 €/Monat".
        "cadence": "on_demand", "price_from_quote": False, "billing": "monthly",
        "season_months": [11, 3],
        "basis_de": "Saison November bis März, monatlich verrechnet (daibau.at 2026)"},
    "reinigung.hausbetreuung": {
        # trustlocal.de (11.12.2026): "Treppenhaus 3 Stockwerke wöchentlich".
        "cadence": "weekly", "price_from_quote": True,
        "basis_de": "Wöchentliche Reinigung (Marktbeispiel trustlocal.de 2026)"},
    "reinigung.unterhalt_buero": {
        # meister-job.de (2.9.2026) prices Unterhaltsreinigung per m² and
        # month; how often is the customer's choice. Service audit: a contract
        # holds one visit per period. Three visits a week or a daily round
        # came out as one a week, a third or a fifth of the work, so only the
        # weekly round is offered as a contract. The form opens on three.
        "cadence": None, "price_from_quote": True, "billing": "monthly",
        "cadence_from": {"frequenz": {"woechentlich": "weekly", "dreimal": None,
                                      "taeglich": None}},
        "basis_de": "Vorschlag, mit dem Kunden zu vereinbaren; "
                    "Marktpreise je m² und Monat (meister-job.de 2026)"},
    # Service audit. As above: several visits a week are no contract yet.
    "reinigung.ordination": {
        "cadence": None, "price_from_quote": True, "billing": "monthly",
        "cadence_from": {"op_frequenz": {"woechentlich": "weekly", "dreimal": None,
                                         "taeglich": None}},
        "basis_de": "Vorschlag, mit dem Kunden zu vereinbaren"},
    "reinigung.muelltonnen": {
        "cadence": None, "price_from_quote": True,
        "cadence_from": {"mu_rhythmus": {"einmal": None, "vierzehntaegig": "fortnightly",
                                         "woechentlich": "weekly"}},
        "basis_de": "Rhythmus wie im Angebot gewählt"},
    "kfz.jahresservice": {
        "cadence": "yearly", "price_from_quote": False,
        "basis_de": "Nach dem Plan des Herstellers; Preis je Termin bitte selbst festlegen"},
    "reinigung.fenster": {
        "cadence": "every_n_months", "interval_months": 6, "price_from_quote": True,
        "basis_de": "Vorschlag, mit dem Kunden zu vereinbaren"},
    # Wave D merge: the Heizung/Klima branch (heizung_klima.py) carried how
    # often these two come back as a text hint (`recurrence_hint`) that
    # nothing read. It is the same fact as a cadence here, so it is folded in
    # and the hint is gone; the source is the one that branch opened.
    "klima.wartung": {
        # ADAC (30.06.2026): Wartung "einmal im Jahr", 100-200 EUR je Termin.
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Wartung einmal im Jahr (ADAC, 30.06.2026)"},
    "boiler.entkalken": {
        # megabad.com (09.11.2026): "alle 2 bis 4 Jahre". The shorter end is
        # the suggestion; the pro changes it with the water hardness.
        "cadence": "every_n_months", "interval_months": 24, "price_from_quote": True,
        "basis_de": "Alle 2 bis 4 Jahre, je nach Wasserhärte (megabad.com, 09.11.2026); "
                    "Vorschlag 24 Monate, bitte anpassen"},
    "elektrik.rauchmelder": {
        # The quote is the installation; the follow-up is a yearly check,
        # which the catalogue does not price.
        "cadence": "yearly", "price_from_quote": False,
        "basis_de": "Jährliche Funktionsprüfung der Rauchwarnmelder; Preis je Termin "
                    "bitte selbst festlegen"},
}

# Wave E P06-data-maler-geruest (maler-12, garten-14): weathered wood comes
# back. hausjournal.net "Holz lasieren" (30.04.2022, opened 24.12.2026): a
# Dünnschichtlasur is "etwa alle drei Jahre erneuert". clean-invoice.com
# "Oberflächenbehandlung Holz" (Stand 16.02.2026): Öl außen "alle 1–2
# Jahre", so oiled decking is offered yearly.
RECURRENCE["maler.holzschutz"] = {
    "cadence": "every_n_months", "interval_months": 36, "price_from_quote": True,
    "cadence_from": {"bauteil": {"terrassendielen": "yearly"}},
    "basis_de": "Lasur etwa alle drei Jahre (hausjournal.net, 2022); geölte Terrassendielen "
                "alle 1 bis 2 Jahre (clean-invoice.com, 2026), Vorschlag jährlich",
    "source": {"url": "https://www.hausjournal.net/holz-lasieren",
               "figure": "Dünnschichtlasur etwa alle drei Jahre erneuern",
               "unit": "Jahre", "as_of": "2022-04-30", "vat": "unknown", "country": "DE"}}

# Wave E P09b (elektrik-20, service-05, bundles_upsell-09): the PV service
# jobs. 42watt.de "PV reinigen" (23.12.2026): Schrägdach ab 20° "alle 3 bis 6
# Jahre", Flachdach unter 15° "alle 1 bis 3 Jahre", Industrie/Hauptstraße/
# Bahn "alle 1 bis 2 Jahre". grünes.haus "Wartung PV-Anlage" (2026): "Alle
# zwei bis vier Jahre ... Prüfung nach DIN EN 62446-1". The shorter end is
# the suggestion, as for the boiler above; the pro changes it.
RECURRENCE.update({
    "solar.pv_reinigung": {
        "cadence": "every_n_months", "interval_months": 36, "price_from_quote": True,
        "cadence_from": {"pr_lage": {
            "schraeg": {"cadence": "every_n_months", "interval_months": 36},
            "flach": {"cadence": "every_n_months", "interval_months": 12},
            "belastet": {"cadence": "every_n_months", "interval_months": 12}}},
        "basis_de": "Schrägdach alle 3 bis 6 Jahre, Flachdach alle 1 bis 3 Jahre, an Straße, "
                    "Bahn oder Industrie alle 1 bis 2 Jahre (42watt.de, 23.12.2026); "
                    "Vorschlag, bitte anpassen"},
    "elektrik.pv_check": {
        "cadence": "every_n_months", "interval_months": 24, "price_from_quote": True,
        "basis_de": "Prüfung nach DIN EN 62446-1 alle zwei bis vier Jahre (grünes.haus, 2026); "
                    "Vorschlag 24 Monate, bitte anpassen"},
})
# ── end Wave E P09b ──

# ── Wave E P14-data-service (service_gold.py) ───────────────────────────
RECURRENCE.update({
    "hausmeister.pauschale_we": {
        # clean-invoice.com (11.2.2026) prices it "je Wohneinheit und Monat".
        "cadence": "monthly", "price_from_quote": True, "billing": "monthly",
        "basis_de": "Monatliche Pauschale je Wohneinheit (clean-invoice.com 2026)"},
    "reinigung.haushalt_regelmaessig": {
        # trustlocal.de (11.12.2026): "regelmäßige Wohnungsreinigung … pro
        # Einsatz"; how often is the customer's answer.
        "cadence": "weekly", "price_from_quote": True,
        "cadence_from": {"hr_rhythmus": {"woechentlich": "weekly",
                                         "vierzehntaegig": "fortnightly"}},
        "basis_de": "Rhythmus laut Auftrag, Preis je Termin (trustlocal.de 2026)"},
    "umzug.einlagerung": {
        # hausjournal.net (22.3.2023) prices storage "je m² und Monat".
        "cadence": "monthly", "price_from_quote": True, "billing": "monthly",
        "basis_de": "Monatliche Lagermiete je m² Lagerfläche (hausjournal.net 2023)"},
})
# The staircase is cleaned per visit and sold by the month (its note
# `treppenhaus_monatlich`; hausjournal.net: "8 Parteien, 14-täglich 88,50 je
# Monat"): billed monthly like the office cleaning, the price per visit kept.
RECURRENCE["reinigung.hausbetreuung"] = {**RECURRENCE["reinigung.hausbetreuung"],
                                         "billing": "monthly"}
# ── end Wave E P14-data-service ──

CADENCES = {"weekly", "fortnightly", "monthly", "quarterly", "seasonal", "on_demand",
            "yearly", "every_n_months"}

# Wave E P04 ─────────────────────────────────────────────────────────────
#
# bundles_upsell-04: an installation starts its maintenance. The install job
# names the job that prices each later visit (`service_job`) and when the
# first one is due (`first_after_months`); `/recurring/suggest` prices that
# visit with `estimate(service_job)` instead of copying the installation's
# price. Cadence, discount and basis come from the service job's own entry.
# Only pairs whose two jobs exist today; the data packages add the rest
# (Wärmepumpe, PV, ...) when their service jobs land.
INSTALL_SERVICE = {
    "sanitaer.therme_tausch": {"service_job": "sanitaer.therme_wartung", "first_after_months": 12},
    "klima.split_montage": {"service_job": "klima.wartung", "first_after_months": 12},
    "sanitaer.boiler": {"service_job": "boiler.entkalken", "first_after_months": 24},
    "heizung.kaminofen": {"service_job": "dach.kaminkehren", "first_after_months": 12},
    # Wave E P09b: a new PV system or battery starts its Anlagencheck.
    "solar.pv_dach": {"service_job": "elektrik.pv_check", "first_after_months": 24},
    "solar.speicher_nachruesten": {"service_job": "elektrik.pv_check", "first_after_months": 24},
}

# bundles_upsell-07: what a maintenance contract costs against a single
# visit, from a price list that states both. `pct` off the single price, the
# pro edits it in the form.
#  · Brötje "Preisübersicht Wartungspauschalen (Stand 04/2026)", opened
#    24.12.2026, all prices inkl. MwSt.: Gas-Heizwerttherme 310,00 €
#    "Pauschale Wartungsvertrag", 365,00 € "Pauschale einmalige Wartung"
#    -> 1 - 310/365 = 15.1 %, taken as 15 %. DE.
#  · Mitterhuemer "Wartungsvertrag Klimaanlage 2026", opened 24.12.2026:
#    "ab € 205,00 Pauschalbetrag für Einzelwartung, inkl. MWSt.", "ab
#    € 185,00 Pauschalbetrag für Sammelwartung" im Wartungsvertrag
#    -> 1 - 185/205 = 9.8 %, taken as 10 %. AT.
SRC_BROETJE_VERTRAG = {
    "url": "https://edge.sitecorecloud.io/bdrthermea1-platform-production-864a/media/Project/Broetje/Broetje/PDF/Service/Wartung/Preisuebersicht-Wartung-04-26.pdf",
    "figure": "Gas-Heizwerttherme 310 € im Wartungsvertrag, 365 € einmalige Wartung",
    "unit": "psch", "as_of": "2026-04", "vat": "gross", "country": "DE"}
SRC_MITTERHUEMER_VERTRAG = {
    "url": "https://www.mitterhuemer.at/wp-content/uploads/2026/03/Wartungsvertrag_Klimaanlage_2026-latest.pdf",
    "figure": "Klimaanlage ab 185 € im Wartungsvertrag (Sammelwartung), ab 205 € Einzelwartung",
    "unit": "psch", "as_of": "2026-03", "vat": "gross", "country": "AT"}
CONTRACT_DISCOUNT = {
    "sanitaer.therme_wartung": {"pct": 15, "source": SRC_BROETJE_VERTRAG,
                                "basis_de": "Im Wartungsvertrag rund 15 % unter der Einzelwartung "
                                            "(Brötje Preisübersicht 04/2026: 310 € statt 365 €)"},
    "klima.wartung": {"pct": 10, "source": SRC_MITTERHUEMER_VERTRAG,
                      "basis_de": "Im Wartungsvertrag rund 10 % unter der Einzelwartung "
                                  "(Mitterhuemer 2026: ab 185 € statt ab 205 €)"},
}

# bundles_upsell-12: a cadence that depends on the answer may carry its own
# interval. A table value is then {"cadence": "every_n_months",
# "interval_months": n} instead of a bare cadence. FORUM VERLAG "Prüffristen
# nach DGUV V3" (14.04.2023, opened 24.12.2026): ortsveränderliche
# Betriebsmittel "sollten alle 6 Monate, auf Baustellen alle 3 Monate" geprüft
# werden; at a Fehlerquote under 2 % the interval may grow to one year
# (Baustellen, Werkstätten) or two years (Büros). Ortsfeste Anlagen: 4 Jahre.
# German rules; in Austria the pro sets the interval (basis_de says so).
SRC_DGUV_FRISTEN = {
    "url": "https://forum-verlag.com/fachwissen/elektrosicherheit-und-elektrotechnik/prueffristen-nach-dguv-v3/",
    "figure": "ortsveränderlich 6 Monate (Baustelle 3), bis 1 bzw. 2 Jahre bei Fehlerquote < 2 %; ortsfest 4 Jahre",
    "unit": "Monate", "as_of": "2023-04-14", "vat": "unknown", "country": "DE"}
_EVERY = lambda n: {"cadence": "every_n_months", "interval_months": n}  # noqa: E731
INTERVAL_RECURRENCE = {
    "elektrik.geraetepruefung": {
        "cadence": "every_n_months", "interval_months": 6, "price_from_quote": True,
        "cadence_from": {"geraeteart": {"buero": _EVERY(6), "werkstatt": _EVERY(6),
                                        "baustelle": _EVERY(3)}},
        "basis_de": "DGUV Vorschrift 3 (DE): alle 6 Monate, Baustellengeräte alle 3 Monate; "
                    "bei einer Fehlerquote unter 2 % bis 1 Jahr (Werkstatt) bzw. 2 Jahre (Büro). "
                    "In Österreich bitte nach eigener Vorgabe anpassen.",
        "source": SRC_DGUV_FRISTEN},
    "elektrik.e_befund": {
        "cadence": "every_n_months", "interval_months": 48, "price_from_quote": True,
        "cadence_from": {"objekt": {"gewerbe": _EVERY(48), "wohnung": None, "haus": None}},
        "basis_de": "Ortsfeste Anlagen in Betrieben nach DGUV Vorschrift 3 (DE) alle 4 Jahre; "
                    "für Wohnungen kein fester Vertrag. In Österreich bitte anpassen.",
        "source": SRC_DGUV_FRISTEN},
}


# Wave E P07-data-boden-fliesen (fliesen_boden-15, -12). Silicone joints are
# Wartungsfugen and parquet oil wants re-oiling, but no page opened gives a
# fixed interval (COMMON: no hard-coded 36 months). So the series is "on
# demand": the pro sets the date, the price comes from the quote.
for _k, _basis in {
    "fliesen.silikonfugen": "Silikonfugen sind Wartungsfugen. Ein fester Turnus ist nicht "
                            "belegt; Intervall nach Sichtprüfung bitte selbst festlegen.",
    "boden.parkett_auffrischen": "Geölte Böden brauchen regelmäßig Nachpflege. Ein fester Turnus "
                                 "ist nicht belegt; Intervall bitte selbst festlegen.",
}.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = {"cadence": "on_demand", "price_from_quote": True, "basis_de": _basis}


# Wave E P08-data-sanitaer: the Wartung of the new plant (sanitaer_gold_b.py)
# and the installation that starts it. Intervals as the pages state them:
# hausjournal.net "Hebeanlage Wartung" (23.09.2024): DIN EN 12056-4,
# Einfamilienhaus jährlich, Mehrfamilienhaus alle sechs Monate, Gewerbe
# vierteljährlich; Erftverband Rückstauhandbuch (Stand 11/2020): nach DIN EN
# 13564 zweimal pro Jahr; clean-invoice Enthärtungsanlage (30.03.2026):
# Wartung alle 1-2 Jahre (yearly taken); TÜV NORD Trinkwasserhygiene:
# Wohngebäude mindestens alle drei Jahre, gewerblich mindestens jährlich.
import sanitaer_gold_b as _p08b  # noqa: E402
INTERVAL_RECURRENCE.update({
    "sanitaer.hebeanlage_wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "cadence_from": {"hw_objekt": {"efh": "yearly", "mfh": _EVERY(6), "gewerbe": _EVERY(3)}},
        "basis_de": "DIN EN 12056-4 laut hausjournal.net (09/2024): Einfamilienhaus jährlich, "
                    "Mehrfamilienhaus halbjährlich, Gewerbe vierteljährlich (bitte prüfen)",
        "source": _p08b.HJ_HEBE_WARTUNG},
    "sanitaer.rueckstau_wartung": {
        **_EVERY(6), "price_from_quote": True,
        "basis_de": "DIN EN 13564: zweimal im Jahr (Erftverband, Rückstauhandbuch, Stand 11/2020)",
        "source": _p08b.ERFT_RUECKSTAU},
    "sanitaer.enthaertung_wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Wartung alle 1 bis 2 Jahre (clean-invoice, 03/2026); jährlich vorgeschlagen",
        "source": _p08b.CI_ENTH},
    "sanitaer.legionellenpruefung": {
        **_EVERY(36), "price_from_quote": True,
        "cadence_from": {"lg_objekt": {"wohnen": _EVERY(36), "gewerbe": _EVERY(12)}},
        # § 31 TrinkwV (Sanitär audit): purely commercial also three years.
        "basis_de": "Trinkwasserverordnung: Vermietung mindestens alle drei Jahre, öffentliche "
                    "Nutzung mindestens jährlich (bitte prüfen)",
        "source": _p08b.TUEV_LEGIO},
})
INSTALL_SERVICE.update({
    "sanitaer.hebeanlage": {"service_job": "sanitaer.hebeanlage_wartung", "first_after_months": 12},
    "sanitaer.rueckstausicherung": {"service_job": "sanitaer.rueckstau_wartung",
                                    "first_after_months": 6},
    "sanitaer.enthaertung": {"service_job": "sanitaer.enthaertung_wartung",
                             "first_after_months": 12},
})

# Wave E P09a (heizung_gold.py, heizung-10) ───────────────────────────────
# The heat pump, oil and pellet service recurs yearly: co2online
# "Heizungswartung" (05.05.2026) "Eine Heizung sollte einmal im Jahr gewartet
# werden"; Mitterhuemer prices the heat pump service per year. A new heat
# pump starts it (priced at the service job's default, Wärmepumpe); a pellet
# boiler starts the chimney sweep, like the stove (its own service is offered
# beside it, links_gold.CROSS_SELL). Contract: Mitterhuemer
# "Wartungsvereinbarung Wärmepumpe 2026" (V6 vom 10.03.26, opened
# 24.12.2026, inkl. MWSt.): "Einzelwartung ab € 320,00", im Vertrag
# "Sammelwartung ab € 285,00" -> 1 - 285/320 = 10.9 %, taken as 10 %. AT.
RECURRENCE["heizung.wartung"] = {
    "cadence": "yearly", "price_from_quote": True,
    "basis_de": "Heizungswartung einmal im Jahr (co2online 05/2026; "
                "Herstellerpreisliste Wärmepumpe 2026)"}
INSTALL_SERVICE.update({
    "heizung.waermepumpe": {"service_job": "heizung.wartung", "first_after_months": 12},
    "heizung.pelletheizung": {"service_job": "dach.kaminkehren", "first_after_months": 12},
})
SRC_MITTERHUEMER_WP_VERTRAG = {
    "url": "https://www.mitterhuemer.at/wp-content/uploads/2026/03/Wartungsvertrag-Abo_Waermepumpe_2026-latest.pdf",
    "figure": "Wärmepumpe ab 285 € im Wartungsvertrag (Sammelwartung), ab 320 € Einzelwartung",
    "unit": "psch", "as_of": "2026-03-10", "vat": "gross", "country": "AT"}
CONTRACT_DISCOUNT["heizung.wartung"] = {
    "pct": 10, "source": SRC_MITTERHUEMER_WP_VERTRAG,
    "basis_de": "Im Wartungsvertrag rund 10 % unter der Einzelwartung "
                "(Mitterhuemer Wärmepumpe 2026: ab 285 € statt ab 320 €)"}


# Wave E P10-data-elektrik ────────────────────────────────────────────────
# handwerker_klein-11, bundles_upsell-18, elektrik-19: the yearly detector
# check is its own job now (`elektrik.rauchmelder_wartung`), priced from its
# quote, and the installation starts it (INSTALL_SERVICE) instead of
# recurring itself at no price. Verbraucherzentrale "Rauchmelder
# austauschen" (30.03.2026): check "mindestens einmal im Jahr", replace
# "spätestens nach 10 Jahren" — the replacement is the service job's
# unticked "Melder tauschen" line and its follow-up, since one job carries
# one cadence. DE basis; Austrian duties differ by Land, so no AT claim.
# elektrik-09: VDE "Blitzschutz" (Stand 28.01.2021), Schutzklasse III:
# detaillierte Prüfung alle 4 Jahre, Sichtprüfung alle 2 Jahre.
RECURRENCE.pop("elektrik.rauchmelder")
RECURRENCE["elektrik.rauchmelder_wartung"] = {
    "cadence": "yearly", "price_from_quote": True,
    "follow_ups": ["elektrik.rauchmelder"],
    "basis_de": "Funktionsprüfung mindestens einmal im Jahr, Tausch spätestens nach 10 Jahren "
                "(Verbraucherzentrale, 30.03.2026). Wer prüfen muss, regelt das Land; in "
                "Österreich bitte anpassen."}
RECURRENCE["elektrik.blitzschutz_pruefung"] = {
    "cadence": "every_n_months", "interval_months": 48, "price_from_quote": True,
    "basis_de": "Schutzklasse III: detaillierte Prüfung alle 4 Jahre, Sichtprüfung alle 2 Jahre "
                "(VDE, Stand 28.01.2021); bitte prüfen."}
INSTALL_SERVICE["elektrik.rauchmelder"] = {"service_job": "elektrik.rauchmelder_wartung",
                                           "first_after_months": 12}
INSTALL_SERVICE["elektrik.blitzschutz"] = {"service_job": "elektrik.blitzschutz_pruefung",
                                           "first_after_months": 48}
# ── end Wave E P10-data-elektrik ──


# Elektrik audit (1 January 2027): Austria has intervals of its own, so a
# rule may carry `by_country`, whose fields replace the general ones there
# (services/recurring_offer.for_country). ESV 2012 § 9 and § 15 Abs. 3
# (jusline.at, 1.1.2027; the AUVA checklist says the same): installations and
# class I devices in workplaces 5 years, 10 at low load, 1 on building sites;
# lightning protection 3 years. WKO (01.01.2026): Sicherheitsbeleuchtung
# yearly, at most 15 months.
for _k, _at in {
    "elektrik.geraetepruefung": {
        **_EVERY(120),
        "cadence_from": {"geraeteart": {"buero": _EVERY(120), "werkstatt": _EVERY(60),
                                        "baustelle": _EVERY(12)}},
        "basis_de": "ESV 2012 § 9: in Arbeitsstätten längstens alle 5 Jahre, bei geringer "
                    "Belastung (Büro) alle 10 Jahre, auf Baustellen jährlich."},
    "elektrik.e_befund": {
        **_EVERY(60),
        "cadence_from": {"objekt": {"gewerbe": _EVERY(60), "wohnung": None, "haus": None}},
        "basis_de": "ESV 2012 § 9: in Arbeitsstätten längstens alle 5 Jahre, bei geringer "
                    "Belastung (Büro, Handel) alle 10 Jahre; für Wohnungen kein fester Vertrag."},
}.items():
    INTERVAL_RECURRENCE[_k]["by_country"] = {"AT": _at}
    INTERVAL_RECURRENCE[_k]["basis_de"] = INTERVAL_RECURRENCE[_k]["basis_de"].replace(
        " In Österreich bitte nach eigener Vorgabe anpassen.", "").replace(
        " In Österreich bitte anpassen.", "")
RECURRENCE["elektrik.blitzschutz_pruefung"]["by_country"] = {"AT": {
    **_EVERY(36),
    "basis_de": "ESV 2012 § 15: in Arbeitsstätten längstens alle 3 Jahre, in "
                "explosionsgefährdeten Bereichen jährlich; für Wohnhäuser als Vorschlag."}}
INSTALL_SERVICE["elektrik.blitzschutz"]["by_country"] = {"AT": {
    "first_after_months": 36,
    "basis_de": "Erste Prüfung 36 Monate nach dem Einbau, danach alle 3 Jahre (ESV 2012 § 15, "
                "für Arbeitsstätten; für Wohnhäuser als Vorschlag)."}}
RECURRENCE["elektrik.notlicht_pruefung"] = {
    "cadence": "yearly", "price_from_quote": True,
    "basis_de": "Sicherheitsbeleuchtung jährlich, längstens alle 15 Monate (WKO für Österreich, "
                "01.01.2026); in Deutschland bitte prüfen."}
INSTALL_SERVICE["elektrik.pv_anschluss"] = {"service_job": "elektrik.pv_check",
                                            "first_after_months": 24}
# ── end Elektrik audit ──


# Wave E P11-data-fenster-montage (fenster_tueren-05/-09): the two
# maintenance jobs of fenster_gold.py. aroundhome (27.08.2025): Fenster
# warten "alle 1–2 Jahre"; clean-invoice (17.03.2026): Garagentor Wartung
# 80–150 € once, Wartungsvertrag 60–100 € a year — mids 80 against 115, about
# 30 % below the single visit.
_P11_RECURRENCE = {
    "fenster.wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Fensterwartung alle 1–2 Jahre (aroundhome 2025)"},
    "garagentor.service": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Garagentor-Wartung jährlich (clean-invoice 2026)"},
}
_P11_CI_GT_VERTRAG = {
    "url": "https://www.clean-invoice.com/wissen/allgemein/garagentor-wartung-pflege",
    "figure": "Wartung 80–150 €; Wartungsvertrag 60–100 € pro Jahr", "unit": "Stk",
    "as_of": "2026-03-17", "vat": "unknown", "country": "DE"}
for _k, _v in _P11_RECURRENCE.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = _v
assert "garagentor.service" not in CONTRACT_DISCOUNT
CONTRACT_DISCOUNT["garagentor.service"] = {
    "pct": 30, "source": _P11_CI_GT_VERTRAG,
    "basis_de": "Im Wartungsvertrag rund 30 % unter der Einzelwartung "
                "(clean-invoice 2026: 60–100 € pro Jahr statt 80–150 €)"}
assert "garagentor.tausch" not in INSTALL_SERVICE
INSTALL_SERVICE["garagentor.tausch"] = {"service_job": "garagentor.service",
                                        "first_after_months": 12}


# Wave E P13-data-garten (garten-04): recurrence for the garden upkeep that
# had none. No page states how often a hedge, the leaves or a bed are done
# or in which months, so every cadence and month below is a suggestion for
# the pro to change and says so ("Vorschlag"); clean-invoice Gartenpflege
# (05.03.2026) gives "1-2x pro Jahr" for Vertikutieren and no months.
_P13_RECURRENCE = {
    "garten.hecke_schnitt": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: einmal im Jahr, bitte mit dem Kunden vereinbaren"},
    "garten.laub": {
        "cadence": "seasonal", "price_from_quote": True, "season_months": [10, 11],
        "basis_de": "Vorschlag: Oktober und November, bitte mit dem Kunden vereinbaren"},
    "garten.vertikutieren": {
        "cadence": "yearly", "price_from_quote": True, "season_months": [3, 4],
        "basis_de": "1- bis 2-mal im Jahr (clean-invoice 2026); Monate März und April "
                    "als Vorschlag, bitte anpassen"},
    "garten.beetpflege": {
        "cadence": "monthly", "price_from_quote": True, "season_months": [4, 10],
        "basis_de": "Vorschlag: monatlich von April bis Oktober, bitte mit dem Kunden vereinbaren"},
}
for _k, _v in _P13_RECURRENCE.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = _v
# Garten audit (audit_garten.py): no page states the cadence, so each one is
# a suggestion and says so.
_AUDIT_GARTEN_RECURRENCE = {
    "garten.rasen_duengen": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: einmal im Jahr, im Frühjahr; bitte mit dem Kunden vereinbaren"},
    "garten.bewaesserung_wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: jeden Herbst vor dem ersten Frost, bitte mit dem Kunden "
                    "vereinbaren"},
    "garten.winterfest": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: einmal im Jahr im Herbst, bitte mit dem Kunden vereinbaren"},
    "garten.baumkontrolle": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: einmal im Jahr; den Abstand legt der Kontrolleur je Baum fest"},
    "garten.teich_pflege": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Vorschlag: einmal im Jahr, bitte mit dem Kunden vereinbaren"},
}
for _k, _v in _AUDIT_GARTEN_RECURRENCE.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = _v
INSTALL_SERVICE["garten.bewaesserung"] = {"service_job": "garten.bewaesserung_wartung",
                                          "first_after_months": 6}
# Sanitär audit (audit_sanitaer.py).
_AUDIT_SANITAER_RECURRENCE = {
    "sanitaer.wasserfilter_wartung": {
        "cadence": "every_n_months", "interval_months": 6, "price_from_quote": True,
        "basis_de": "Nicht rückspülbare Filter werden alle sechs Monate getauscht (hausjournal); "
                    "bitte nach Herstellerangabe anpassen"},
}
for _k, _v in _AUDIT_SANITAER_RECURRENCE.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = _v
INSTALL_SERVICE["sanitaer.druckminderer"] = {"service_job": "sanitaer.wasserfilter_wartung",
                                             "first_after_months": 6}

# Heizung audit (audit_heizung.py). A heating firm does not sell the sweep's
# yearly visit: a stove starts its cleaning, a pellet boiler its own service
# (`answers`: priced as a pellet boiler, services/recurring_offer.py).
for _k, _v in {
    "rauchfangkehrer.kehrung_tarif": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Jahrestarif; wie oft gekehrt wird, regelt das Kehrrecht des Landes"},
    "rauchfangkehrer.ofen_reinigen": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Einmal im Jahr vor der Heizsaison (Vorschlag)"},
    "heizung.ofen_reinigen": {
        "cadence": "yearly", "price_from_quote": True,
        "basis_de": "Einmal im Jahr vor der Heizsaison (Vorschlag)"},
    "heizung.solarthermie_wartung": {
        **_EVERY(24), "price_from_quote": True,
        "basis_de": "Alle zwei Jahre (Vorschlag); bitte nach Herstellerangabe anpassen"},
    "solar.anlagencheck": dict(RECURRENCE["elektrik.pv_check"]),
}.items():
    assert _k not in RECURRENCE, _k
    RECURRENCE[_k] = _v
INSTALL_SERVICE.update({
    "heizung.kaminofen": {"service_job": "heizung.ofen_reinigen", "first_after_months": 12},
    "heizung.pelletheizung": {"service_job": "heizung.wartung", "first_after_months": 12,
                              "answers": {"hw_typ": "pellet"}},
    "heizung.kessel_tausch": {"service_job": "heizung.wartung", "first_after_months": 12,
                              "answers": {"hw_typ": "gas"}},
    "heizung.solarthermie": {"service_job": "heizung.solarthermie_wartung",
                             "first_after_months": 24},
    "solar.pv_dach": {"service_job": "solar.anlagencheck", "first_after_months": 24},
    "solar.pv_flachdach": {"service_job": "solar.anlagencheck", "first_after_months": 24},
    "solar.speicher_nachruesten": {"service_job": "solar.anlagencheck",
                                   "first_after_months": 24},
})


def _p04_recurrence(by_key, problems) -> dict:
    """The Wave E P04 rows, merged into RECURRENCE by `apply`."""
    out = {k: dict(v) for k, v in INTERVAL_RECURRENCE.items()}
    for key, disc in CONTRACT_DISCOUNT.items():
        if not 0 < disc["pct"] < 50:
            problems.append(f"{key}: contract discount {disc['pct']} %")
        out[key] = {**RECURRENCE.get(key, {}), **out.get(key, {}), "contract_discount": dict(disc)}
    for key, link in INSTALL_SERVICE.items():
        svc = {**RECURRENCE.get(link["service_job"], {}), **out.get(link["service_job"], {})}
        if not svc:
            problems.append(f"{key}: service job {link['service_job']!r} does not recur")
            continue
        if key in RECURRENCE:
            problems.append(f"{key}: an installation already recurs on its own")
        out[key] = {"cadence": svc["cadence"], "interval_months": svc.get("interval_months"),
                    "price_from_quote": False, **link,
                    "basis_de": f"Erste Wartung {link['first_after_months']} Monate nach dem "
                                f"Einbau; danach: {svc.get('basis_de', '')}"}
        if out[key]["interval_months"] is None:
            del out[key]["interval_months"]
    return out


# Wave E P12-data-dach-bau ───────────────────────────────────────────────
# dach_fassade-07/-10: the gutter is cleaned once a year in late autumn
# after the leaves are down, twice under many trees (meister-job.de
# Dachrinnenreinigung, 02.09.2026); a new gutter starts that cycle. The roof
# inspection is yearly, a flat roof twice a year (clean-invoice Dachwartung,
# 05.03.2026).
RECURRENCE.update({
    "dach.rinne_reinigen": {
        "cadence": "yearly", "price_from_quote": True, "season_months": [10, 11],
        "basis_de": "1× jährlich im Spätherbst nach dem Laubfall, bei großem Baumbestand 2× "
                    "(meister-job.de, 02.09.2026)"},
    "dach.wartung": {
        "cadence": "yearly", "price_from_quote": True,
        "cadence_from": {"dw_dachart": {"steildach": "yearly", "flachdach": _EVERY(6)}},
        "basis_de": "Einfamilienhaus 1× jährlich, Flachdach 2× jährlich "
                    "(clean-invoice.com, 05.03.2026)"},
})
INSTALL_SERVICE.update({
    "dach.rinne": {"service_job": "dach.rinne_reinigen", "first_after_months": 12},
})
# end Wave E P12-data-dach-bau


def apply(jobs) -> None:
    """Add the optional operations and the recurrence. Run after the hours
    are final (after `axes.fold_none_axis_uplift`), so the sourced hours are
    not folded a second time."""
    by_key = {j.key: j for j in jobs}
    unknown = sorted((set(OPTIONAL_OPS) | set(RECURRENCE)) - set(by_key))
    assert not unknown, f"recur.py names jobs that do not exist: {unknown}"
    problems = []
    for key, ops in OPTIONAL_OPS.items():
        job = by_key[key]
        have = {o.key for o in job.operations}
        for op in ops:
            if op.key in have:
                problems.append(f"{key}/{op.key}: already an operation")
            # An optional line is labour and material only; a fee, a
            # container or debris would need the quote-level rules.
            if any(op.debris_kg_per_unit) or op.fee_net or op.container or op.only_if:
                problems.append(f"{key}/{op.key}: an optional position carries no "
                                f"debris, fee, container or condition")
            if not op.optional:
                problems.append(f"{key}/{op.key}: must be optional")
            job.operations.append(op)
        src = OPTIONAL_SOURCES.get(key)
        if src and src not in job.sources:
            job.sources.append(src)
    unknown = sorted((set(INSTALL_SERVICE) | set(CONTRACT_DISCOUNT) | set(INTERVAL_RECURRENCE)
                      | {v["service_job"] for v in INSTALL_SERVICE.values()}) - set(by_key))
    assert not unknown, f"recur.py (Wave E P04) names jobs that do not exist: {unknown}"
    for key, rec in {**RECURRENCE, **_p04_recurrence(by_key, problems)}.items():
        if rec["cadence"] not in CADENCES and not (rec["cadence"] is None
                                                   and rec.get("cadence_from")):
            problems.append(f"{key}: cadence {rec['cadence']!r}")
        if rec["cadence"] == "every_n_months" and not rec.get("interval_months"):
            problems.append(f"{key}: every_n_months needs interval_months")
        for q, table in (rec.get("cadence_from") or {}).items():
            question = next((x for x in by_key[key].guided_form if x.key == q), None)
            offered = {v for v, _ in question.options} if question else set()
            if not question or set(table) - offered:
                problems.append(f"{key}: cadence_from {q!r} does not match the form")
            if any(c is not None and (c if isinstance(c, str) else c.get("cadence"))
                   not in CADENCES for c in table.values()):
                problems.append(f"{key}: cadence_from names an unknown cadence")
            # Wave E P04 (bundles_upsell-12): {"cadence", "interval_months"}.
            if any(isinstance(c, dict) and c.get("cadence") == "every_n_months"
                   and not c.get("interval_months") for c in table.values()):
                problems.append(f"{key}: cadence_from every_n_months needs interval_months")
        for f in rec.get("follow_ups") or []:
            if f not in by_key:
                problems.append(f"{key}: follow-up {f!r} is not a job")
        by_key[key].recurrence = dict(rec)
    assert not problems, "recur.py:\n  " + "\n  ".join(problems)
