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
  · garten.treppe_aussen — Geländer und Handlauf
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
           optional=True, uplift_exempt=True)],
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
        # month; how often is the customer's choice.
        "cadence": "weekly", "price_from_quote": True, "billing": "monthly",
        "basis_de": "Vorschlag, mit dem Kunden zu vereinbaren; "
                    "Marktpreise je m² und Monat (meister-job.de 2026)"},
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

CADENCES = {"weekly", "fortnightly", "monthly", "quarterly", "seasonal", "on_demand",
            "yearly", "every_n_months"}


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
    for key, rec in RECURRENCE.items():
        if rec["cadence"] not in CADENCES:
            problems.append(f"{key}: cadence {rec['cadence']!r}")
        if rec["cadence"] == "every_n_months" and not rec.get("interval_months"):
            problems.append(f"{key}: every_n_months needs interval_months")
        for q, table in (rec.get("cadence_from") or {}).items():
            question = next((x for x in by_key[key].guided_form if x.key == q), None)
            offered = {v for v, _ in question.options} if question else set()
            if not question or set(table) - offered:
                problems.append(f"{key}: cadence_from {q!r} does not match the form")
            if any(c is not None and c not in CADENCES for c in table.values()):
                problems.append(f"{key}: cadence_from names an unknown cadence")
        for f in rec.get("follow_ups") or []:
            if f not in by_key:
                problems.append(f"{key}: follow-up {f!r} is not a job")
        by_key[key].recurrence = dict(rec)
    assert not problems, "recur.py:\n  " + "\n  ".join(problems)
