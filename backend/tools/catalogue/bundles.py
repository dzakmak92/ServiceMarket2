"""Wave E P04 (bundles_upsell-03): packages of existing jobs.

A package is not a job and has no hours of its own. It is a list of
positions, each an existing job at a quantity read from the package's few
inputs, priced by `services/estimate_package.py` with `estimator.estimate`
per position and `estimate_merge` across them (setup per trade, one
container, one Mindesteinsatz per trade) — the same arithmetic as a
multi-position quote. So no job's price moves, and a package total is
always the sum of quotable positions.

`band` (EUR per unit of `band_unit`) is set only where a page gives a figure
for the package as a whole *for the same scope*; the harness then asserts
the package at its default inputs lands in it. None of the three seeds has
one:

  · wohnung_sanieren — the sourced "Kernsanierung" figures are for a wider
    scope than this package. infina.at/ratgeber/kernsanierung (19.11.2026,
    opened 24.12.2026): "zwischen 1.000 und 2.000 Euro pro Quadratmeter",
    VAT not stated, and a Kernsanierung there "umfasst typischerweise
    Fassade, Dach, Fenster und Türen, Haustechnik (Heizung, Elektrik usw.),
    Wände sowie Bodenbeläge und Sanitäranlagen". clean-invoice.com/wissen/
    allgemein/kernsanierung-kosten (aktualisiert 16.03.2026, opened
    24.12.2026): "Kosten pro m²: 1.500 – 2.500 €" for a house, VAT not
    stated, including Gebäudehülle and Heizung (Wärmepumpe + FBH pauschal
    45,000-55,000 EUR). This package is the interior of a flat (Abbruch der
    Beläge, Elektrik, Bad, Boden, Maler, Innentüren), so it is held against
    those figures as a *reference*: at its default inputs it must lie
    between a quarter of the reference's lower end and that lower end (a
    flat's interior is a real share of a Kernsanierung and cannot cost
    what the whole building costs). tests/test_wave_e_p04.py asserts it per
    country with the estimator's merged positions. At the default 75 m² it
    comes to about 500 EUR/m² gross in AT and 470 EUR/m² in DE.
  · bad_teilsanierung — the aroundhome figure in the review (5,000-18,000
    EUR gross) was not re-opened, so no band.
  · bad_fliesen (Fliesen/Boden audit, 1 January 2027) — pages price bathrooms
    of other sizes and scopes; they are sources, not a band. The 8 m² of wall
    to seal is a suggestion the business changes on the position.
  · mieterwechsel — no page prices the package as a whole.
  · garten_jahrespflege (Garten audit, 1 January 2027) — clean-invoice.com
    Gartenpflege (05.03.2026, DE, VAT not stated) prices a Jahresvertrag for
    200-500 m² with "Rasen, Hecke, Beete, Düngen" at 2,400-4,800 EUR a year.
    `band` has no country, so the figure is a source here and the package is
    held against it in tests/test_catalogue_audit_garten.py. 14 mowing visits
    a season: lokali.at (07.12.2026). The other visits are suggestions; each
    number is an input the business changes.

**Visits.** A position with `visits` (or `visits_from`, an input) is work that
comes back: it is priced as one visit, with its own travel and minimum, times
the number of visits. Nothing of it is shared with the other positions,
because two visits on different days share no journey.
"""

SRC_INFINA = {"url": "https://www.infina.at/ratgeber/kernsanierung/",
              "figure": "Kernsanierung 1.000-2.000 €/m² (inkl. Fassade, Dach, Fenster, Haustechnik)",
              "unit": "m2", "as_of": "2026-11-19", "vat": "unknown", "country": "AT"}
SRC_CI_KERN = {"url": "https://www.clean-invoice.com/wissen/allgemein/kernsanierung-kosten",
               "figure": "Kernsanierung Haus 1.500-2.500 €/m² (inkl. Gebäudehülle, Heizung)",
               "unit": "m2", "as_of": "2026-03-16", "vat": "unknown", "country": "DE"}


SRC_CI_JAHR = {"url": "https://www.clean-invoice.com/wissen/gewerke/gartenpflege-kosten",
               "figure": "Jahresvertrag 200-500 m² (Rasen, Hecke, Beete, Düngen) "
                         "2.400-4.800 € im Jahr",
               "unit": "psch", "as_of": "2026-03-05", "vat": "unknown", "country": "DE"}
SRC_LOKALI_JAHR = {"url": "https://lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich",
                   "figure": "14 Mäheinsätze je Saison", "unit": "Stk",
                   "as_of": "2026-12-07", "vat": "unknown", "country": "AT"}


# What pages say about tiling a bathroom; each has another scope, so none is a
# band. tests/test_catalogue_audit_fliesenboden.py holds the package to them.
SRC_SKY_BAD = {"url": "https://skylinebau.com/fliesen-verlegen-wien",
               "figure": "Bad 5 m² Boden und 22 m² Wand 2.600-4.700 € (Arbeit, netto); "
                         "34 m² im 6-m²-Bad mit Gefälle rund 6.960 €",
               "unit": "psch", "as_of": "2026-10", "vat": "net", "country": "AT"}
SRC_MJ_BAD = {"url": "https://meister-job.de/was-kosten-fliesen-verlegen/",
              "figure": "30 m² fliesen, Beispielrechnung 3.020 €", "unit": "psch",
              "as_of": "2026-09-02", "vat": "net", "country": "DE"}
SRC_FB_BAD = {"url": "https://www.fixbuddy.at/ratgeber/was-kostet-fliesen-verlegen",
              "figure": "Bad mit 26 m² Fliesen 2.792-5.403 € mit Fliesen", "unit": "psch",
              "as_of": "2026-12", "vat": "unknown", "country": "AT"}


def _pos(job_key, qty=None, qty_from="", factor=1.0, optional=False, answers=None,
         visits=None, visits_from=""):
    out = {"job_key": job_key, "qty": qty, "qty_from": qty_from, "factor": factor,
           "optional": optional, "answers": dict(answers or {})}
    if visits:
        out["visits"] = visits
    if visits_from:
        out["visits_from"] = visits_from
    return out


BUNDLES = {
    "mieterwechsel": {
        "label_de": "Mieterwechsel: Wohnung übergabefertig machen",
        "aliases_de": ["Mieterwechsel", "Wohnungsübergabe", "Wohnung übergabefertig",
                       "Wohnung renovieren Auszug", "Auszugsrenovierung"],
        "unit": "m2",
        "inputs": [{"key": "wohnflaeche", "label_de": "Wohnfläche", "unit": "m2", "default": 60}],
        "positions": [
            _pos("maler.wohnung_komplett", qty_from="wohnflaeche"),
            _pos("fliesen.silikonfugen", qty=8),
            _pos("reinigung.grundreinigung", qty_from="wohnflaeche"),
            _pos("boden.parkett_schleifen", qty_from="wohnflaeche", factor=0.6, optional=True),
        ],
        "band": None, "reference": None, "sources": []},
    "bad_teilsanierung": {
        "label_de": "Bad-Teilsanierung (ohne Fliesen abschlagen)",
        "aliases_de": ["Bad renovieren ohne Fliesen abschlagen", "Bad Teilsanierung",
                       "Badrenovierung", "Bad modernisieren", "Badewanne raus Dusche rein"],
        "unit": "psch",
        "inputs": [],
        "positions": [
            _pos("sanitaer.wc_tauschen", qty=1),
            _pos("sanitaer.waschtisch", qty=1),
            _pos("sanitaer.wanne_zu_dusche", qty=1),
            _pos("fliesen.silikonfugen", qty=8),
            _pos("elektrik.leuchte_montieren", qty=1, optional=True),
        ],
        "band": None, "reference": None, "sources": []},
    # Fliesen/Boden audit: the order tilers get most, as positions of their own.
    "bad_fliesen": {
        "label_de": "Bad neu fliesen",
        "aliases_de": ["Bad fliesen", "Badezimmer fliesen", "Bad neu verfliesen",
                       "Bad Fliesen erneuern", "Badfliesen erneuern"],
        "unit": "psch",
        "inputs": [{"key": "alt", "label_de": "Alte Fliesen entfernen", "unit": "m2",
                    "default": 26, "zero": True},
                   {"key": "boden", "label_de": "Bodenfläche", "unit": "m2", "default": 6},
                   {"key": "wand", "label_de": "Wandfläche", "unit": "m2", "default": 20}],
        "positions": [
            _pos("fliesen.entfernen_duennbett", qty_from="alt"),
            _pos("fliesen.verlegen_boden", qty_from="boden", answers={"raum": "bad"}),
            _pos("fliesen.verlegen_wand", qty_from="wand",
                 answers={"raum": "bad", "abdichtung_m2": 8}),
            _pos("fliesen.dusche_bodengleich", qty=1, optional=True),
        ],
        "band": None, "reference": None,
        "sources": [SRC_SKY_BAD, SRC_MJ_BAD, SRC_FB_BAD]},
    "wohnung_sanieren": {
        "label_de": "Wohnung sanieren (Innenausbau)",
        "aliases_de": ["Wohnung sanieren", "Wohnung komplett sanieren", "Wohnungssanierung",
                       "Komplettsanierung Wohnung", "Kernsanierung Wohnung",
                       "Wohnung renovieren Kosten"],
        "unit": "m2",
        "inputs": [{"key": "wohnflaeche", "label_de": "Wohnfläche", "unit": "m2", "default": 75},
                   {"key": "badflaeche", "label_de": "Badfläche", "unit": "m2", "default": 7},
                   {"key": "tueren", "label_de": "Innentüren", "unit": "Stk", "default": 4}],
        "positions": [
            _pos("boden.belag_entfernen", qty_from="wohnflaeche-badflaeche"),
            _pos("elektrik.wohnung_neuinstallation", qty_from="wohnflaeche"),
            _pos("sanitaer.bad_komplett", qty_from="badflaeche"),
            _pos("maler.wohnung_komplett", qty_from="wohnflaeche"),
            _pos("boden.vinyl", qty_from="wohnflaeche-badflaeche"),
            _pos("tischler.innentuer", qty_from="tueren"),
            _pos("reinigung.bauendreinigung", qty_from="wohnflaeche"),
            _pos("heizung.heizkoerper", qty=4, optional=True),
            _pos("fenster.tausch", qty=4, optional=True),
        ],
        "band": None,
        # Wider scope, see the module docstring: the package must stay below
        # the reference's upper end, per m² Wohnfläche, gross.
        "reference": {"AT": {"per_m2": [1000, 2000], "source": SRC_INFINA},
                      "DE": {"per_m2": [1500, 2500], "source": SRC_CI_KERN},
                      "scope_de": "Kernsanierung inkl. Fassade, Dach, Fenster und Heizung"},
        "sources": [SRC_INFINA, SRC_CI_KERN]},
    "garten_jahrespflege": {
        "label_de": "Garten-Jahrespflege",
        "aliases_de": ["Jahrespflege Garten", "Gartenpflege Jahresvertrag", "Gartenpflege Vertrag",
                       "Gartenpflege Abo", "Garten Dauerpflege"],
        "unit": "psch",
        "inputs": [
            {"key": "rasen", "label_de": "Rasenfläche", "unit": "m2", "default": 300, "zero": True},
            {"key": "hecke", "label_de": "Heckenlänge", "unit": "lfm", "default": 20, "zero": True},
            {"key": "beete", "label_de": "Beetfläche", "unit": "m2", "default": 15, "zero": True},
            {"key": "maehen", "label_de": "Mähen, Einsätze im Jahr", "unit": "Stk",
             "default": 14, "zero": True},
            {"key": "heckenschnitte", "label_de": "Hecke schneiden, Einsätze im Jahr",
             "unit": "Stk", "default": 1, "zero": True},
            {"key": "beetgaenge", "label_de": "Beete pflegen, Einsätze im Jahr", "unit": "Stk",
             "default": 7, "zero": True},
            {"key": "laubgaenge", "label_de": "Laub entfernen, Einsätze im Jahr", "unit": "Stk",
             "default": 2, "zero": True},
            {"key": "duengen", "label_de": "Düngen, Einsätze im Jahr", "unit": "Stk",
             "default": 2, "zero": True}],
        "positions": [
            _pos("garten.rasenmaehen", qty_from="rasen", visits_from="maehen",
                 answers={"haeufigkeit": "14_taegig"}),
            _pos("garten.hecke_schnitt", qty_from="hecke", visits_from="heckenschnitte"),
            _pos("garten.beetpflege", qty_from="beete", visits_from="beetgaenge"),
            _pos("garten.laub", qty_from="rasen", visits_from="laubgaenge",
                 answers={"menge": "leicht"}),
            _pos("garten.rasen_duengen", qty_from="rasen", visits_from="duengen"),
            _pos("garten.vertikutieren", qty_from="rasen", visits=1, optional=True),
            _pos("garten.winterdienst", qty=50, visits=1, optional=True),
        ],
        "band": None, "reference": None, "sources": [SRC_CI_JAHR, SRC_LOKALI_JAHR]},
}


def qty_of(pos: dict, inputs: dict) -> float:
    """A position's quantity: fixed, or an input (or "a-b" of two inputs)
    times `factor`."""
    if not pos["qty_from"]:
        return float(pos["qty"])
    if "-" in pos["qty_from"]:
        a, b = pos["qty_from"].split("-", 1)
        base = float(inputs[a]) - float(inputs[b])
    else:
        base = float(inputs[pos["qty_from"]])
    return max(0.0, base * float(pos["factor"]))


def table(jobs) -> dict:
    """The bundles for the catalogue file; fails on a job that is not an
    offered one or a quantity that names no input."""
    by_key = {j.key: j for j in jobs}
    problems = []
    for key, b in BUNDLES.items():
        names = {i["key"] for i in b["inputs"]}
        for p in b["positions"]:
            job = by_key.get(p["job_key"])
            if not job or job.hidden:
                problems.append(f"{key}: {p['job_key']} is not an offered job")
            used = set(p["qty_from"].split("-")) - {""}
            if used - names or (not p["qty_from"] and p["qty"] is None):
                problems.append(f"{key}/{p['job_key']}: quantity names no input")
            if p.get("visits_from") and p["visits_from"] not in names:
                problems.append(f"{key}/{p['job_key']}: visits name no input")
        if b["band"] and not b["sources"]:
            problems.append(f"{key}: a band needs a source")
    assert not problems, "bundles.py:\n  " + "\n  ".join(problems)
    return {k: {kk: vv for kk, vv in v.items()} for k, v in BUNDLES.items()}
