"""Dated rate constants and the regional factor (catalogue Wave D, E27).

rates-15: every rate constant in the catalogue was an undated pair of numbers.
The values stay where they are (`schema.py`); this file says, for each of
them, how old it is, where it comes from and whether anyone sourced it at all,
so the app can print "Stand <Monat Jahr>, Quelle" beside a rate and a yearly
refresh knows what to re-read. Every value here is net (`vat: "net"`): the
gross sources were converted at 20 % (AT) / 19 % (DE) when the constant was
set, and that conversion is noted beside the constant in `schema.py`.

`region` is where the SOURCE's figures were collected (ISO 3166-2 for an
Austrian Bundesland, "AT"/"DE" for a country-wide figure), not where the
constant applies: the AT Maler row is applied nationwide but was surveyed in
Wien, which is exactly what a reader of the rate needs to know.

A constant without an entry is exported as unsourced (`sourced: False`,
no date, no URL). That is the honest state of most model rows, and it keeps a
new constant from being published with a source it does not have.

rates-06: `REGION_FACTORS` scales the catalogue hourly rate for a region;
see the block below for the key and the evidence.
"""
from schema import (HOURLY, HOURLY_NOTDIENST, NOTDIENST_FACTORS, MIN_CALLOUT_NET,
                    DISPOSAL_PER_T, CONTAINER_FEE, NOTDIENST_ANFAHRT_NET)
from schema import NOTDIENST_FACTORS_BY_TRADE  # Wave E P03
from schema import CREW_RATES, MARKUP_PCT  # Wave E P03

# ── Sources ──────────────────────────────────────────────────────────────
#
# Each one as the rates review (catalogue/rates/sources_and_proposal.json) and
# the Wave B/C constant comments in `schema.py` cite it. `url` is the exact
# address where the review gives one, otherwise the address as cited there —
# never a path made up here. `as_of` is the date the source states (or the
# survey end), at the precision it states.
SOURCES = {
    "ganz_wien_reinigung_2026": {
        "label": "ganz-wien.at Reinigungsfirma, Richtpreise",
        "url": "https://www.ganz-wien.at/immobilien-wohnen/"
               "reinigungsfirma-gebaeudereinigung.html",
        "as_of": "2026", "region": "AT-9", "source_vat": "unknown"},
    "meister_job_fensterreinigung_2026": {
        "label": "meister-job.de Was kostet Fensterreinigung",
        "url": "https://meister-job.de/was-kosten-fensterreinigung/",
        "as_of": "2026-09-02", "region": "DE", "source_vat": "unknown"},
    "ak_wien_2026": {
        "label": "AK Wien Handwerkerkosten 2026",
        "url": "https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
               "preiseundprodukte/Handwerkerkosten_2026.pdf",
        "as_of": "2026-11", "region": "AT-9", "source_vat": "gross"},
    "ak_wien_wko_2026": {
        "label": "AK Wien Handwerkerkosten 2026; WKO Musterstundensatz 2026 (OÖ, Kärnten)",
        "url": "https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
               "preiseundprodukte/Handwerkerkosten_2026.pdf",
        "as_of": "2026-11", "region": "AT", "source_vat": "gross"},
    "werkflow_elektro_2026": {
        "label": "werkflow.at Elektriker Kosten Österreich 2026",
        "url": "https://werkflow.at/elektriker-kosten",
        "as_of": "2026", "region": "AT", "source_vat": "net"},
    "aroundhome_tapezieren_2026": {
        "label": "aroundhome Tapezieren (Geselle 45-70 net); Berlin Maler Ecklohn 2026",
        "url": "https://www.aroundhome.de",
        "as_of": "2026-11-09", "region": "DE", "source_vat": "net"},
    "umzug_at": {
        "label": "regionalsuche.at Umzugsfirma Österreich; herold.at Umzug Wien",
        "url": "https://regionalsuche.at/wie-viel-kostet-eine-umzugsfirma-in-oesterreich",
        "as_of": "2025-10-20", "region": "AT", "source_vat": "unknown"},
    "umzug_de": {
        "label": "meister-job.de Was kostet ein Umzugsunternehmen",
        "url": "https://meister-job.de/was-kostet-umzugsunternehmen",
        "as_of": "2026-09-02", "region": "DE", "source_vat": "unknown"},
    "jveg_2025": {
        "label": "JVEG Anlage 1 Nr. 4.3 (Honorargruppe Bau)",
        "url": "https://www.gesetze-im-internet.de/jveg/anlage_1.html",
        "as_of": "2025-06-01", "region": "DE", "source_vat": "net"},
    "meister_job_gutachter_2026": {
        "label": "meister-job.de Bausachverständiger 90-180 €/h",
        "url": "https://meister-job.de/was-kosten-bausachverstaendigen-beauftragen",
        "as_of": "2026-09-02", "region": "DE", "source_vat": "gross"},
    "ak_ooe_kfz_2026": {
        "label": "AK OÖ Werkstätten-Preise 2026 (Mechaniker Ø 139 €/h)",
        "url": "https://ooe.arbeiterkammer.at",
        "as_of": "2026-09-23", "region": "AT-4", "source_vat": "unknown"},
    "clean_invoice_metallbau_2026": {
        "label": "clean-invoice.com Kosten und Kalkulation Metallbau",
        "url": "https://www.clean-invoice.com/metallbau/kosten-und-kalkulation-metallbau",
        "as_of": "2026-02-11", "region": "DE", "source_vat": "net"},
    "lokali_gartenpflege_2026": {
        "label": "lokali.at Gartenpflege Kosten Österreich",
        "url": "https://lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich",
        "as_of": "2026-12-07", "region": "AT", "source_vat": "unknown"},
    "angebots_meister_galabau_2026": {
        "label": "angebots-meister.de GaLaBau-Preise 2026 (Geselle 45-62 net)",
        "url": "https://angebots-meister.de/blog/galabau-preise-2026",
        "as_of": "2026-12-21", "region": "DE", "source_vat": "net"},
    "bike_magazin_2025": {
        "label": "bike-magazin.de Leitfaden zur Fahrrad-Reparatur (Ø 85 €/h)",
        "url": "https://bike-magazin.de",
        "as_of": "2025-10-31", "region": "DE", "source_vat": "gross"},
    "kehrtarif_wien_2026": {
        "label": "Kehrtarif Wien 2026, LGBl. für Wien Nr. 66/2025 (Höchsttarif)",
        "url": "https://ris.bka.gv.at",
        "as_of": "2026-01-01", "region": "AT-9", "source_vat": "gross"},
    "clean_invoice_stundenlohn_2026": {
        "label": "clean-invoice.com Handwerker Stundenlohn 2026",
        "url": "https://www.clean-invoice.com/wissen/allgemein/handwerker-stundenlohn-kosten-2026",
        "as_of": "2026-12-23", "region": "DE", "source_vat": "gross"},
    "meister_job_geruest_2026": {
        "label": "meister-job.de Was kostet ein Baugerüst (Mindestpreis ca. 1.200 €)",
        "url": "https://meister-job.de/was-kosten-baugeruest-mieten",
        "as_of": "2026-09-02", "region": "DE", "source_vat": "net"},
    "wopfinger_2025": {
        "label": "Wopfinger Baurestmassen Preise 2025 (Großwilfersdorf, Kendl)",
        "url": "https://wopfinger.com/files/cto_layout/media/preislisten/2025/"
               "Kendl_Preise_Baurestmassen-2025.pdf",
        "as_of": "2025", "region": "AT", "source_vat": "net"},
    "ikb_2026": {
        "label": "IKB Innsbruck Recyclinghof Preisliste 2026",
        "url": "https://www.ikb.at/fileadmin/user_upload/Dokumente/Abfall/Preisliste_Recyclinghof.pdf",
        "as_of": "2026", "region": "AT-7", "source_vat": "gross"},
    "kaev_2026": {
        "label": "KAEV Entgeltordnung 2026",
        "url": "https://www.kaev.de/Media/public/Website/Downloads/Satzungen/"
               "Erste-Aenderung-Entgeltordnung_2026-inkl-Anlagen-1-3.pdf",
        "as_of": "2026", "region": "DE", "source_vat": "net"},
    "kaev_lkwf": {
        "label": "LK Wolfenbüttel Entgeltordnung 2025; KAEV Entgeltordnung 2026",
        "url": "https://portal.lkwf.de/documents/d/guest/2025-01-24_entgeltordnung_2025_unterzeichnet",
        "as_of": "2025-01-24", "region": "DE", "source_vat": "net"},
    # Wave E P03 (handwerker_klein-01/-20, elektrik-05): pages the findings'
    # verifiers opened, with the figure each states (see schema.py).
    "hilfy_2026": {
        "label": "hilfy.at Preise Wien (Allrounder erste Stunde 49 €, je weitere "
                 "angefangene 15 Min 12 €, Anfahrt 39 €, netto)",
        "url": "https://hilfy.at/",
        "as_of": "2026-12", "region": "AT-9", "source_vat": "net"},
    "clean_invoice_fensterbau_2026": {
        "label": "clean-invoice.com Kosten und Kalkulation Fensterbau "
                 "(Anfahrtspauschale 30–60 € netto) plus 1 h Montage",
        "url": "https://www.clean-invoice.com/fensterbau/kosten-und-kalkulation-fensterbau",
        "as_of": "2026-07-14", "region": "DE", "source_vat": "net"},
    "clean_invoice_hausmeister_2026": {
        "label": "clean-invoice.com Hausmeisterservice (30–50 € netto); meister-job.de "
                 "Montageservice 50–97,50 €/h (MwSt. nicht angegeben)",
        "url": "https://www.clean-invoice.com/hausmeisterservice/"
               "kosten-und-kalkulation-hausmeisterservice",
        "as_of": "2026-02-11", "region": "DE", "source_vat": "net"},
    "elektroklar_2026": {
        "label": "elektroklar.at Kosten (Notdienst nach Zeitfenster, Wien, eine Firma)",
        "url": "https://elektroklar.at/kosten",
        "as_of": "2026", "region": "AT-9", "source_vat": "gross"},
    # Wave E P03 (calc_tool-08, calc_tool-04): opened 24.12.2026.
    "wko_ooe_hkls_2026": {
        "label": "WKO OÖ Musterstundensatzkalkulation 2026 Sanitär-, Heizungs- und "
                 "Lüftungstechniker (Monteur 87,56, Helfer 76,55 netto; "
                 "Materialaufschlag 25 %, Fremdleistungen 15 %)",
        "url": "https://www.wko.at/ooe/wirinstallateure/"
               "stundensatzkalkulation-vier-personen-100-prozent-material.pdf",
        "as_of": "2026-03", "region": "AT-4", "source_vat": "net"},
}

# ── Which source backs which constant ────────────────────────────────────
#
# (table, country, key) → source id. Only rows whose comment in `schema.py`
# names a source; every other row is exported unsourced. A DE row priced from
# an Austrian page (garten_pflege) is listed as unsourced for DE: an AT figure
# is not a German source.
_H = "hourly_rates"
SOURCED = {
    (_H, "AT", "maler"): "ak_wien_2026",
    (_H, "AT", "sanitaer"): "ak_wien_wko_2026",
    (_H, "AT", "heizung"): "ak_wien_wko_2026",
    (_H, "AT", "elektrik"): "werkflow_elektro_2026",
    (_H, "AT", "glaser"): "ak_wien_2026",
    (_H, "AT", "umzug"): "umzug_at",
    (_H, "AT", "gutachter"): "meister_job_gutachter_2026",
    (_H, "AT", "kfz"): "ak_ooe_kfz_2026",
    (_H, "AT", "metallbau"): "clean_invoice_metallbau_2026",
    (_H, "AT", "garten_pflege"): "lokali_gartenpflege_2026",
    (_H, "AT", "galabau"): "angebots_meister_galabau_2026",
    (_H, "AT", "rauchfangkehrer"): "kehrtarif_wien_2026",
    (_H, "DE", "maler"): "aroundhome_tapezieren_2026",
    (_H, "DE", "umzug"): "umzug_de",
    (_H, "DE", "gutachter"): "jveg_2025",
    (_H, "DE", "metallbau"): "clean_invoice_metallbau_2026",
    (_H, "DE", "galabau"): "angebots_meister_galabau_2026",
    (_H, "DE", "fahrrad"): "bike_magazin_2025",
    ("hourly_notdienst", "AT", None): "ak_wien_2026",
    ("notdienst_factors", "AT", "abend"): "ak_wien_2026",
    ("notdienst_factors", "AT", "nacht_sonntag"): "ak_wien_2026",
    ("notdienst_factors", "DE", "abend"): "clean_invoice_stundenlohn_2026",
    ("notdienst_factors", "DE", "nacht_sonntag"): "clean_invoice_stundenlohn_2026",
    ("min_callout_net", "AT", "elektrik"): "ak_wien_2026",
    ("min_callout_net", "AT", "sanitaer"): "ak_wien_2026",
    ("min_callout_net", "AT", "garten_pflege"): "lokali_gartenpflege_2026",
    ("min_callout_net", "AT", "rauchfangkehrer"): "kehrtarif_wien_2026",
    ("min_callout_net", "DE", "elektrik"): "clean_invoice_stundenlohn_2026",
    ("min_callout_net", "DE", "sanitaer"): "clean_invoice_stundenlohn_2026",
    ("min_callout_net", "DE", "maler"): "clean_invoice_stundenlohn_2026",
    ("min_callout_net", "DE", "geruest"): "meister_job_geruest_2026",
    ("disposal_per_tonne", "AT", "bauschutt"): "wopfinger_2025",
    ("disposal_per_tonne", "AT", "sperrmuell"): "ikb_2026",
    ("disposal_per_tonne", "AT", "baumischabfall"): "ikb_2026",
    ("disposal_per_tonne", "AT", "altholz_a4"): "ikb_2026",
    ("disposal_per_tonne", "AT", "altholz_a2_a3"): "ikb_2026",
    ("disposal_per_tonne", "DE", "baumischabfall"): "kaev_2026",
    ("disposal_per_tonne", "DE", "altholz_a4"): "kaev_lkwf",
    ("disposal_per_tonne", "DE", "altholz_a2_a3"): "kaev_lkwf",
    ("disposal_per_tonne", "DE", "gruenschnitt"): "kaev_lkwf",
    ("container_fee", "DE", "skip_7_10m3"): "kaev_2026",
    ("notdienst_anfahrt_net", "AT", None): "ak_wien_2026",
    # Wave E P03: values unchanged (Hilfy 48-49 €/h net lies in AT 35-58,
    # clean-invoice 30-50 net and meister-job 50-97.50 overlap DE 35-60).
    (_H, "AT", "montage"): "hilfy_2026",
    (_H, "DE", "montage"): "clean_invoice_hausmeister_2026",
    ("min_callout_net", "AT", "montage"): "hilfy_2026",
    ("min_callout_net", "DE", "montage"): "clean_invoice_fensterbau_2026",
    ("min_callout_net", "AT", "reinigung"): "ganz_wien_reinigung_2026",
    ("min_callout_net", "DE", "reinigung"): "meister_job_fensterreinigung_2026",
    ("notdienst_factors_by_trade", "AT", "elektrik"): "elektroklar_2026",
    ("crew_rates", "AT", "elektrik"): "ak_wien_2026",
    ("crew_rates", "AT", "sanitaer"): "ak_wien_2026",
    ("crew_rates", "AT", "maler"): "ak_wien_2026",
    ("crew_rates", "AT", "heizung"): "wko_ooe_hkls_2026",
    ("markup_pct", "AT", "material"): "wko_ooe_hkls_2026",
    ("markup_pct", "AT", "fremdleistung"): "wko_ooe_hkls_2026",
}

TABLES = {
    "hourly_rates": HOURLY,
    "hourly_notdienst": HOURLY_NOTDIENST,
    "notdienst_factors": NOTDIENST_FACTORS,
    "min_callout_net": MIN_CALLOUT_NET,
    "container_fee": CONTAINER_FEE,
    "disposal_per_tonne": DISPOSAL_PER_T,
    # The travel constant: the Notdienst-Anfahrt fee (economics.py).
    "notdienst_anfahrt_net": NOTDIENST_ANFAHRT_NET,
    # Wave E P03: per-trade Notdienst factors ({slot: range} per trade).
    "notdienst_factors_by_trade": NOTDIENST_FACTORS_BY_TRADE,
    # Wave E P03: Facharbeiter/Helfer per trade, Aufschlag by kind.
    "crew_rates": CREW_RATES,
    "markup_pct": MARKUP_PCT,
}


def _entry(value, src_id):
    if isinstance(value, tuple):
        value = list(value)
    src = SOURCES.get(src_id) if src_id else None
    if not src:
        return {"value": value, "as_of": None, "source": None, "source_url": None,
                "vat": "net", "region": None, "sourced": False}
    return {"value": value, "as_of": src["as_of"], "source": src["label"],
            "source_url": src["url"], "vat": "net", "region": src["region"],
            "source_vat": src["source_vat"], "sourced": True}


def dated_constants() -> dict:
    """Every rate constant as {value, as_of, source, source_url, vat, region,
    sourced}. The value is read from the constant itself, so the two cannot
    drift; the plain tables stay in the catalogue for the engine."""
    out: dict = {}
    for name, table in TABLES.items():
        out[name] = {}
        for country, row in table.items():
            if isinstance(row, dict):
                out[name][country] = {k: _entry(v, SOURCED.get((name, country, k)))
                                      for k, v in row.items()}
            else:   # a single pair per country (flat Notdienst rate, Anfahrt)
                out[name][country] = _entry(row, SOURCED.get((name, country, None)))
    return out


_unknown = sorted(set(SOURCED.values()) - set(SOURCES))
assert not _unknown, f"constants cite sources that are not listed: {_unknown}"
_stale = sorted(k for k in SOURCED
                if k[0] not in TABLES or k[1] not in TABLES[k[0]]
                or (k[2] is not None and k[2] not in TABLES[k[0]][k[1]]))
assert not _stale, f"sources for constants that do not exist: {_stale}"


# ── Region factor (rates-06) ─────────────────────────────────────────────
#
# A factor on the CATALOGUE hourly rate for the region the work is in. The
# pro's own Stundensatz is never scaled (it already is their region), nor are
# fees, disposal, material or a minimum per call-out.
#
# Key: AT — the Bundesland as ISO 3166-2 (AT-1 … AT-9). The app derives it
# from a four-digit postcode (services/region.py); a request may also name it.
# DE — the first postcode digit ("DE-0" … "DE-9", the Leitzone), so the key
# exists for a later index; there is no factor behind it yet.
#
# AT: werkflow.at "Elektriker Kosten nach Bundesland: Preisindex 2026" (opened
# 24.12.2026; the page states 2026 but no day): Wien +12 %, Vorarlberg +9 %,
# Salzburg +4 %, OÖ + Steiermark Schnitt, Kärnten + Tirol -2 %, NÖ +
# Burgenland -5 %, against the national 68-115 €/h net. It is an Elektriker
# index; it is applied to every trade's catalogue rate because it is the only
# dated regional index found for Austria. The AK Wien figures behind some
# national rows (maler, sanitaer) are Wien-weighted, so a Wien factor on them
# leans high; the factor is shown on the card so a pro can see and override it.
# The rates review's Wien 1.15-1.25 proposal is not used: it compared the AK
# market average with the BMAW Regiesatz, a negotiated public-contract rate.
#
# DE: no factor. The only regional figures found are clean-invoice.com's
# (Stand 23.12.2026: München/Frankfurt/Stuttgart +20-30 %, Hamburg/Düsseldorf/
# Köln +10-20 %, ländlich/Ost -10-20 %), which give no method and contradict
# the same page ("15-25 % höher als in ländlichen Regionen"); no chamber or
# Innung survey was found. Every DE region stays 1.0 until one is.
REGION_SOURCE = {
    "AT": {"label": "werkflow.at Elektriker Kosten nach Bundesland, Preisindex 2026",
           "url": "https://werkflow.at/elektriker-kosten", "as_of": "2026"},
    "DE": None,
}
REGION_FACTORS = {
    "AT": {
        "AT-9": {"factor": 1.12, "label_de": "Wien"},
        "AT-8": {"factor": 1.09, "label_de": "Vorarlberg"},
        "AT-5": {"factor": 1.04, "label_de": "Salzburg"},
        "AT-4": {"factor": 1.00, "label_de": "Oberösterreich"},
        "AT-6": {"factor": 1.00, "label_de": "Steiermark"},
        "AT-2": {"factor": 0.98, "label_de": "Kärnten"},
        "AT-7": {"factor": 0.98, "label_de": "Tirol"},
        "AT-3": {"factor": 0.95, "label_de": "Niederösterreich"},
        "AT-1": {"factor": 0.95, "label_de": "Burgenland"},
    },
    "DE": {},
}
# Regulated tariffs are not market rates: the Kehrtarif Wien is a legal
# maximum, so no regional factor may lift it.
REGION_EXEMPT = ["rauchfangkehrer"]

assert all(k in HOURLY[c] for c in HOURLY for k in REGION_EXEMPT)
assert all(0.8 <= r["factor"] <= 1.3 for c in REGION_FACTORS.values() for r in c.values())


# Wave E P05-data-de-fit (buyer_vu-16), option B: a country with no
# regional factors says so, rather than letting a national mean pass for the
# local price. The BA Entgeltatlas shows German wages apart by region (the
# finding: Elektroniker BW +9.4 %, SN -15.5 % against the Bund), but no
# source prices the trades by postcode, so no factor is set (option A, a
# clamped factor, would rest on that assumption alone and is not shipped).
REGION_NOTE = {
    "DE": "Regionale Preisunterschiede sind nicht berücksichtigt: die Stundensätze "
          "sind bundesweite Mittelwerte.",
}
assert all(not REGION_FACTORS[c] for c in REGION_NOTE), "a note for a country with factors"


def region_block() -> dict:
    return {"factors": REGION_FACTORS, "source": REGION_SOURCE,
            "exempt_rates": REGION_EXEMPT,
            "applies_to": "catalogue hourly rate only",
            # Wave E P05: shown where the country has no factors.
            "note_de": REGION_NOTE}
