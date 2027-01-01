"""German (and Austrian residual) price fits (catalogue Wave E P05-data-de-fit).

An override layer, applied once after the whole build (`alljobs.py`, after
`de_bands.apply` and the façade bands): the trade modules are not edited, so
the packages that own their structure stay disjoint. Each row below names
the job, the finding, the operations and questions it relies on, and what it
changes. `apply` fails the build loudly when a job, an operation, a question
or an answer it names is gone, or when a band it replaces is no longer the
one it was fitted against (`old`) — re-fit before overwriting.

What a row may change, and nothing else:
  · `hours_factor` — the per-country factor on every hour of the job
    (`JobType.hours_factor`, the mechanism of commit 29520c0; never a second
    one). It is set only for the country named, so the other country's
    price does not move. Fees, material and the condition setup hours are
    not scaled.
  · the band of a country, `band_by_answer` rows, an answer's labour uplift
    (with `uplift_ops`), a fee of one operation in one country, and the
    sources (added, dropped, or a VAT reading corrected).

How a figure becomes a band — the de_bands rule, after indexing:
  1. the figure is aged from its `as_of` to the newest published quarter by
     the building price index of its country (`price_index.factor`);
  2. "net" is taken as is; "gross" is divided by the standard rate of the
     page's country (1.19 DE, 1.20 AT); "unknown" runs from the low figure
     read as gross to the high figure read as net, so the band holds under
     either reading.
The band is the lowest low and the highest high of the row's figures. A
row's `source_mid` is the middle of that band unless the page states an
average of its own; `tests/test_de_fit.py` holds the default-answer price
within ±20 % of it.

The figures are quoted as the page states them. This package opened ADAC,
hausjournal, schwaebisch-hall (BKI), meister-job, clean-invoice (Fliesen),
trustlocal (Fliesen, Innenputz), aroundhome (Bodenverlegung), elektroklar,
ganz-wien and the AK Wien PDF; the other figures (aroundhome Maler, daibau,
solar.red, auftragsglueck, test.de, trustlocal Reinigung) are the ones the
earlier packages cite in `sources.py`, used as they cite them.
"""
import dataclasses
import math

import price_index
import sources

VAT = {"AT": 1.20, "DE": 1.19}
_KEYS = {"url", "figure", "unit", "as_of", "vat", "country"}


def fig(lo, hi, vat, as_of, country, url):
    """One priced range from one page, before indexing."""
    return {"lo": lo, "hi": hi, "vat": vat, "as_of": as_of, "country": country, "url": url}


def indexed(f):
    """(lo, hi) of a figure aged to the newest quarter. Fails for a figure
    the index cannot reach: do not fit a band to it."""
    k = price_index.factor(f["country"], f["as_of"])
    assert k, f"de_fit: {f['url']} ({f['as_of']}) cannot be indexed"
    return f["lo"] * k, f["hi"] * k


def rule_band(figs, country, nd=0):
    """The band the rule in the docstring makes of `figs` for `country`."""
    lows, highs = [], []
    for f in figs:
        # A page's VAT is its own country's, whichever band it backs.
        v = VAT["DE" if f["country"] == "AT+DE" else f["country"]]
        lo, hi = indexed(f)
        lows.append(lo if f["vat"] == "net" else lo / v)
        highs.append(hi / v if f["vat"] == "gross" else hi)
    r = (lambda x: round(x, nd)) if nd else (lambda x: int(round(x)))
    return (r(min(lows)), r(max(highs)))


def src(url, figure, unit, as_of, vat, country):
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


# ── Pages ────────────────────────────────────────────────────────────────
TL_FLIESEN = "https://trustlocal.de/kosten/fliesenleger-kosten/"
CI_FLIESEN = "https://www.clean-invoice.com/wissen/allgemein/fliesen-verlegen-kosten"
AH_BODEN = "https://www.aroundhome.de/bodenverlegung/preise-kosten/"
MJ_UMZUG = "https://meister-job.de/was-kostet-umzugsunternehmen/"
MJ_FENSTER = "https://meister-job.de/was-kosten-fensterreinigung/"
HJ_POLSTER = "https://www.hausjournal.net/polsterreinigung-sofa-kosten"
HJ_MATRATZE = "https://www.hausjournal.net/matratzenreinigung-kosten"
ADAC_ELEKTRO = "https://www.adac.de/der-adac/ueber-uns-se/zuhause/elektriker-notdienst-kosten/"
ALBOUSH = "https://alboush-elektro.de/preise"
AH_MALER = "https://www.aroundhome.de/maler/preise-kosten/"
TL_INNENPUTZ = "https://trustlocal.de/kosten/stuckateur-kosten/innenputz-kosten"
SH_HEIZUNG = ("https://www.schwaebisch-hall.de/wohnen-und-leben/energie-sparen/heizung/"
              "neue-heizung-kosten.html")
TEST_DE_WP = ("https://www.test.de/Einbau-von-Waermepumpen-Lueckenhafte-Angebote-riesige-"
              "Kostenspanne-6228678-0/")
MJ_VERTIKUTIEREN = "https://meister-job.de/was-kosten-rasen-vertikutieren/"
CI_GARTEN = "https://www.clean-invoice.com/wissen/gewerke/gartenpflege-kosten"
DAIBAU_GARTEN = "https://www.daibau.at/baukostenrechner/gartnerei"
SOLAR_RED_ZS = "https://solar.red/zaehlerschrank-waermepumpe/"
CI_ZS = "https://www.clean-invoice.com/lexikon/zaehlerschrank"
ELEKTROKLAR = "https://elektroklar.at/kosten"
AUFTRAGSGLUECK = "https://auftragsglueck.de/ratgeber/elektriker-kosten"
AK_WIEN = ("https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/"
           "preiseundprodukte/Handwerkerkosten_2026.pdf")
GANZ_WIEN = "https://www.ganz-wien.at/immobilien-wohnen/reinigungsfirma-gebaeudereinigung.html"

# Sockelleisten per m² of floor at the size the floor jobs open on: their
# `leisten` line is `sqrt:4` (the perimeter of a square room), 4·√37.5 =
# 24.5 lfm on boden.teppich's 37.5 m², 0.653 lfm per m².
TEPPICH_LFM_PER_M2 = 4 * math.sqrt(37.5) / 37.5


FITS = [
    # ── fliesen_boden-09 ─────────────────────────────────────────────────
    # The German pages price a Verbundabdichtung at 15-25 (clean-invoice,
    # "Abdichtung Nassbereich (Bad, Dusche) 15 – 25 €/m²", Stand Februar
    # 2026) and 20-40 €/m² (trustlocal, "Abdichtung (Bad) 20 bis 40 €",
    # aktualisiert 23.11.2026); the job sat at 43.34, above both. Austria
    # keeps its own (skylinebau 38-55 net).
    {"job": "fliesen.abdichtung", "finding": "fliesen_boden-09",
     "ops": ("vorbereiten", "dichtband", "abdichten", "mat"),
     "hours_factor": {"DE": 0.55},
     "bands": {"DE": {"old": (22, 48), "figures": [
         fig(20, 40, "unknown", "2026-11-23", "DE", TL_FLIESEN),
         fig(15, 25, "unknown", "2026-02", "DE", CI_FLIESEN)]}}},
    # Sockel: clean-invoice "Sockelleisten 4 – 7 €/lfm" (Februar 2026),
    # trustlocal "Sockelleisten 10 bis 20 €" (23.11.2026); the job sat at
    # 14.92, the middle of the two pages is 11-12.
    {"job": "fliesen.sockelleisten", "finding": "fliesen_boden-09",
     "ops": ("zuschnitt", "verfugen", "mat"),
     "hours_factor": {"DE": 0.66},
     "bands": {"DE": {"old": (7, 16), "nd": 1, "figures": [
         fig(4, 7, "unknown", "2026-02", "DE", CI_FLIESEN),
         fig(10, 20, "unknown", "2026-11-23", "DE", TL_FLIESEN)]}}},
    # Teppich: aroundhome prices the laying alone ("vollflächig verklebt: ca.
    # 10 bis 20 Euro", zzgl. Materialkosten) and the Sockelleisten apart
    # ("De- und Neumontage ca. 7 bis 20 Euro pro laufendem Meter", material
    # "ca. 5 bis 10 Euro / m"). The job lays the carpet AND fits the
    # Leisten, so its band is both: 10-20 €/m² plus 12-30 €/lfm at 0.653
    # lfm/m². The finding's 10-20 compared the whole job with the laying
    # alone; on the like-for-like reading the price was 5 % above the
    # middle, and the laying hours (setup, preparing, laying: 17.1 €/m²)
    # above aroundhome's 15. The hours factor brings the laying to 15.
    {"job": "boden.teppich", "finding": "fliesen_boden-09",
     "ops": ("vorbereiten", "verlegen", "leisten"),
     "hours_factor": {"DE": 0.88},
     "bands": {"DE": {"old": (14, 35), "figures": [
         fig(10 + 12 * TEPPICH_LFM_PER_M2, 20 + 30 * TEPPICH_LFM_PER_M2,
             "unknown", "2026-09-29", "DE", AH_BODEN)]}},
     "add_sources": [src(AH_BODEN, "Sockelleisten De- und Neumontage ca. 7–20 €/lfm; "
                                   "Sockelleisten Material ca. 5–10 €/m; Teppich "
                                   "vollflächig verklebt ca. 10–20 €/m² (zzgl. Material)",
                         "lfm", "2026-09-29", "unknown", "DE")]},

    # ── service-17 ───────────────────────────────────────────────────────
    # meister-job Umzugsunternehmen (Stand 2.9.2026, VAT not stated): "im
    # Durchschnitt bei etwa 55 Euro pro Kubikmeter", "zwischen 40 und 80";
    # the job sat at 46.28. The band was already the page's 40-80.
    {"job": "umzug.wohnung", "finding": "service-17",
     "ops": ("tragen", "transport"),
     # Montage audit: one set of hours put a 3-room move (30 m³) at 1,370 EUR
     # in Austria against regionalsuche's 800-1,100; 0.72 puts 24, 30 and
     # 40 m³ at about 870, 1,060 and 1,390 (600-900, 800-1,100, 1,200-1,800).
     "hours_factor": {"DE": 1.21, "AT": 0.72},
     "source_mid": {"DE": 55.0}},
    # meister-job Fensterreinigung (Stand 2.9.2026): "Standardfenster,
    # 1-flügelig 2,50 € – 6,00 €" beidseitig inkl. Rahmen, the unit of this
    # job (one Flügel); the job sat at 5.67.
    {"job": "reinigung.fenster", "finding": "service-17",
     "ops": ("fenster",),
     "hours_factor": {"DE": 0.73},
     "source_mid": {"DE": 4.25}},

    # ── service-11: Polstermöbel at half the market, in both countries ───
    # hausjournal (16.03.2023, VAT not stated): "Pro Sitzfläche ... zwischen
    # 50 und 80 EUR"; Matratze (14.03.2023) 70-120 € je Matratze. Indexed
    # from Q1 2023 (125.0) to Q3 2026 (141.7), x1.134. No Austrian page: the
    # AT band is the same German figure, as it was before.
    {"job": "reinigung.polstermoebel", "finding": "service-11",
     "ops": ("spruehex",), "questions": {"pm_moebelart": ("sitzmoebel", "matratze")},
     "hours_factor": {"DE": 2.0, "AT": 2.09},
     "bands": {c: {"old": (30, 80), "figures": [
         fig(50, 80, "unknown", "2023-03-16", "DE", HJ_POLSTER)]} for c in ("AT", "DE")},
     "band_by_answer": {"pm_moebelart": {"matratze": {c: [
         fig(70, 120, "unknown", "2023-03-14", "DE", HJ_MATRATZE)] for c in ("AT", "DE")}}}},

    # ── elektrik-05 (DE) ─────────────────────────────────────────────────
    # ADAC Elektriker-Notdienst (30.06.2026, VAT not stated), table
    # "Orientierungswerte": werktags 8-18 Uhr 150-250 € for a standard repair
    # including Anfahrt and one hour; abends/nachts 200-350; Wochenende/
    # Feiertag 250-450; a fair Anfahrt "30 bis 80 Euro" pauschal. The job
    # sat at 255.62 on a weekday, and Germany had no Notdienst-Anfahrt.
    # Its surcharge of "50 bis 100 Prozent" matches the DE factors already
    # in schema.NOTDIENST_FACTORS (nacht_sonntag 1.5-2.0), so they stay.
    # The alboush-elektro page was cited with no figure; it is dropped.
    {"job": "elektrik.stoerungssuche", "finding": "elektrik-05",
     "ops": ("messung", "behebung", "notdienst_anfahrt"),
     "questions": {"zeit": ("regulaer", "abend", "nacht_sonntag")},
     "hours_factor": {"DE": 0.69},
     "bands": {"DE": {"old": (150, 400), "figures": [
         fig(150, 250, "unknown", "2026-06-30", "DE", ADAC_ELEKTRO)]}},
     "fee": {"notdienst_anfahrt": {"DE": [30, 80]}},
     "drop_urls": [ALBOUSH],
     "add_sources": [src(ADAC_ELEKTRO, "Orientierungswerte: werktags 8–18 Uhr 150–250 € "
                                       "(Standardreparatur inkl. Anfahrt und einer Stunde), "
                                       "abends/nachts 200–350 €, Wochenende/Feiertag 250–450 €; "
                                       "Anfahrtspauschale seriös 30–80 €",
                         "psch", "2026-06-30", "unknown", "DE")]},

    # ── maler-10 (DE value; the scope question is P06's) ────────────────
    # aroundhome Malerkosten (aktualisiert 30.07.2026): "Innentür inklusive
    # Zarge lackieren ca. 170–250 € pro Tür"; the job sat at 157.68, 20 %
    # under the middle. Fitted to 180, a little under the page's middle.
    {"job": "maler.tuer_lackieren", "finding": "maler-10",
     "ops": ("demontage", "schleifen", "lackieren", "mat"),
     "hours_factor": {"DE": 1.17},
     "bands": {"DE": {"old": (143, 250), "figures": [
         fig(170, 250, "unknown", "2026-07-30", "DE", AH_MALER)]}}},

    # ── maler-18 ─────────────────────────────────────────────────────────
    # trustlocal Innenputz (aktualisiert 11.12.2026): Reibeputz "zwischen
    # 10 € und 25 € pro Quadratmeter", Dekorputz "etwa 25 € bis 50 €". The
    # default (Reibeputz) sat at 24.99, on the band's top; the band now
    # follows the answer (`band_by_answer`, P03): Spachtel-/Dekorputz is
    # checked against Dekorputz. Austria keeps its band for every answer.
    {"job": "maler.strukturputz", "finding": "maler-18",
     "ops": ("grundieren", "auftragen", "mat"),
     "questions": {"art": ("reibeputz", "spachtel_dekor")},
     "hours_factor": {"DE": 0.57},
     "bands": {"DE": {"old": (10, 25), "figures": [
         fig(10, 25, "unknown", "2026-12-11", "DE", TL_INNENPUTZ)]}},
     "band_by_answer": {"art": {"spachtel_dekor": {
         "DE": [fig(25, 50, "unknown", "2026-12-11", "DE", TL_INNENPUTZ)],
         "AT": "own"}}}},

    # ── heizung-03 ───────────────────────────────────────────────────────
    # The DE band 20,000-38,000 was labelled net but read off the VZ RLP
    # offers on test.de, which do not say whether they include VAT (the
    # finding's verifier: "vat unknown"). Net band: low = the lowest offer
    # 20,228 read as gross, /1.19 = 16,998; top = the old top read the same
    # way, 38,000 / 1.19 = 31,933. The BKI net means (Stand 3. Quartal
    # 2026, "Die Preise sind ... netto"): Luft-Wasser bis 15 kW mit Speicher
    # 23,300 Neubau / 25,300 Altbau — the default (25,500) sits on the Altbau
    # figure, so no hour moves.
    {"job": "heizung.waermepumpe", "finding": "heizung-03",
     "ops": ("geraet", "speicher", "montage"),
     "bands": {"DE": {"old": (20000, 38000), "band": (17000, 32000)}},
     "source_mid": {"DE": 25300.0},
     "set_vat": {TEST_DE_WP: "unknown"},
     "add_sources": [src(SH_HEIZUNG, "BKI Stand 3. Quartal 2026, netto: Wärmepumpe bis 15 kW, "
                                     "Luft-Wasser, mit Speicher ca. 23.300 € (Neubau) / "
                                     "25.300 € (Altbau); bis 25 kW 37.100 / 39.300 €",
                         "psch", "2026-11-06", "net", "DE")]},

    # ── garten-05 ────────────────────────────────────────────────────────
    # AT: daibau Gärtnerei (29.05.2026) "Vertikutieren 1-3 €/m²"; the job
    # sat at 0.95 on a 0.9-2.2 band. DE: the two German pages disagree —
    # clean-invoice Gartenpflege (2026) 0.30-0.80 €/m², meister-job (Stand
    # 2.9.2026) "zwischen 1,19 Euro und 2,00 Euro pro Quadratmeter
    # (inklusive Mehrwertsteuer)" = 1.00-1.68 net. CONFLICTING SOURCES: the
    # band spans both, and the German price stays where it was (0.95),
    # between the two pages' middles; a pro's real invoice should settle it.
    {"job": "garten.vertikutieren", "finding": "garten-05",
     "ops": ("kurz_maehen", "vertikutieren", "abrechen", "nachsaat"),
     "hours_factor": {"AT": 1.55},
     "bands": {"DE": {"old": (0.3, 1.0), "nd": 2, "figures": [
         fig(0.30, 0.80, "unknown", "2026", "DE", CI_GARTEN),
         fig(1.19, 2.00, "gross", "2026-09-02", "DE", MJ_VERTIKUTIEREN)]}},
     "source_mid": {"AT": 1.55},
     "conflicting": {"DE": "clean-invoice 0.30-0.80 vs meister-job 1.00-1.68 net"},
     "add_sources": [src(MJ_VERTIKUTIEREN, "zwischen 1,19 Euro und 2,00 Euro pro Quadratmeter "
                                           "(inklusive Mehrwertsteuer); Anfahrt ab etwa 13 €",
                         "m²", "2026-09-02", "gross", "DE")]},

    # ── Zählerschrank DE top (package scope) ─────────────────────────────
    # clean-invoice (11.02.2026) "gesamt 1.500–2.500 €" for an EFH; the VZ
    # RLP offers on solar.red (34 offers 09/2025-04/2026) put the median at
    # 2,966. The top follows the median; the default (1,912) does not move.
    {"job": "elektrik.zaehlerschrank", "finding": "P05 scope (Zählerschrank DE)",
     "ops": ("schrank", "montage"),
     "bands": {"DE": {"old": (1500, 2500), "band": (1500, 2966)}},
     "source_mid": {"DE": 2000.0}},

    # ── elektrik-12 (AT residual): FI nachrüsten alone ──────────────────
    # elektroklar.at (2026, "inkl. 20 % USt."): "FI-Schalter nachrüsten oder
    # tauschen: 189 €" plus Anfahrt 69 € = 258 gross = 215 net; the page
    # bills "Ersatzteile wie FI-Schalter ... zum Listenpreis" on top, at most
    # the job's own FI material line (110 net): 215-325 net. "Nur FI" sat at
    # 341. The FI and test lines of that answer take 45-55 % fewer hours
    # (the answer's own uplift, scoped to those two lines), so the default
    # (a Verteiler with Stromkreise) does not move, and Germany's "nur FI"
    # (328 → 250) lands inside auftragsglueck's "FI 150-300" (Dezember
    # 2026, gross: 126-252 net), which bands that answer in Germany.
    {"job": "elektrik.verteiler_klein", "finding": "elektrik-12",
     "ops": ("fi_tausch", "pruefung", "montage"),
     "questions": {"vk_arbeit": ("stromkreise", "nur_fi")},
     "uplift": {"vk_arbeit": {"old": {}, "new": {"nur_fi": (-0.55, -0.45)},
                              "ops": {"nur_fi": ["fi_tausch", "pruefung"]}}},
     "band_by_answer": {"vk_arbeit": {"nur_fi": {
         "AT": (215, 325),
         "DE": [fig(150, 300, "gross", "2026-12", "DE", AUFTRAGSGLUECK)]}}}},

    # ── service-14 (AT residual): Türöffnung on the AK Wien cells ───────
    # AK Wien Handwerkerkosten 2026, Aufsperrdienste im eigenen Bezirk
    # (gross prices, as `sources.ak_wien_hw` cites them), Ø / 1.2:
    # Werktag zugefallen 133.22 → 111; Werktag 22:00 zugefallen 173.66 →
    # 145; Sonn-/Feiertag 22:00 zugefallen 192.06 → 160; Werktag
    # verschlossen 209.35 → 174; Sonn-/Feiertag 22:00 verschlossen 255.18 →
    # 213. The hours (AT) and the two answers' uplifts are set so the engine
    # lands on those means; the bands per answer are each cell's minimum to
    # maximum / 1.2. The uplifts are country-neutral, so the German evening,
    # night and locked-door prices fall with them (about 12-20 %); Germany
    # has no survey of its own and keeps its band.
    {"job": "schluessel.tueroeffnung", "finding": "service-14",
     "ops": ("oeffnung",),
     "questions": {"zeit": ("regulaer", "abend", "nacht_sonntag"),
                   "schloss": ("zugefallen", "abgesperrt")},
     "hours_factor": {"AT": 0.95},
     "uplift": {"zeit": {"old": {"abend": (0.53, 0.74), "nacht_sonntag": (0.84, 1.05)},
                         "new": {"abend": (0.43, 0.64), "nacht_sonntag": (0.67, 0.88)}},
                "schloss": {"old": {"abgesperrt": (1.05, 1.26)},
                            "new": {"abgesperrt": (0.89, 1.10)}}},
     "band_by_answer": {
         "zeit": {"abend": {"AT": (100, 167), "DE": "own"},
                  "nacht_sonntag": {"AT": (100, 208), "DE": "own"}},
         "schloss": {"abgesperrt": {"AT": (100, 223), "DE": "own"}}},
     "source_mid": {"AT": 111.0},
     "answer_targets": {"AT": [({"zeit": "abend"}, 145.0), ({"zeit": "nacht_sonntag"}, 160.0),
                               ({"schloss": "abgesperrt"}, 174.0),
                               ({"schloss": "abgesperrt", "zeit": "nacht_sonntag"}, 213.0)]},
     "add_sources": [src(AK_WIEN, "Aufsperrdienst eigener Bezirk Ø (Min–Max): Werktag 22:00 "
                                  "zugefallen 173,66 (120–200); Sonn-/Feiertag 22:00 zugefallen "
                                  "192,06 (120–250); Werktag verschlossen 209,35 (120–267,29); "
                                  "Sonn-/Feiertag 22:00 verschlossen 255,18 (150–300)",
                         "Stk", "2026-10", "gross", "AT")]},

    # ── service-18 (AT residual): the Austrian Grundreinigung band ──────
    # The AT band 4-12 had no Austrian figure. ganz-wien.at (Richtpreise,
    # undated, © 2026, VAT not stated) prices a Grundreinigung by the hour,
    # "ab ca. 30 €/ Stunde" — inside the AT cleaning rate (25-42), so it
    # backs the rate, not a per-m² band. The band is lowered to the German
    # page's per-m² figure (trustlocal 280-450 € for 50-100 m², the DE
    # band 2.8-9), and stays marked as German-sourced (band_source_country
    # DE in the export). The default (4.38) does not move.
    {"job": "reinigung.grundreinigung", "finding": "service-18",
     "ops": ("reinigung",),
     "bands": {"AT": {"old": (4, 12), "band": (2.8, 9)}},
     # trustlocal's 280-450 € at the 95 m² the job opens on: 2.95-4.74 €/m².
     "source_mid": {"AT": round((280 + 450) / 2 / 95, 2)},
     "add_sources": [src(GANZ_WIEN, "Grundreinigung ab ca. 30 €/ Stunde (Richtpreis)",
                         "h", "2026", "unknown", "AT")]},
]

# Checked by tests/test_de_fit.py and nothing else: what the package scope
# asks of jobs whose price already met it when this layer was written, so a
# later change that breaks it fails a test (no value is set here).
FLOORS = [
    ("reinigung.schaedlinge", "DE", 160.0, "service-17: Schädlingsbekämpfung default ≥ 160"),
    ("reinigung.polster", "DE", 3.0, "service-17: Teppichreinigung ≥ 3 €/m²"),
    ("reinigung.polster", "AT", 3.0, "service-17: Teppichreinigung ≥ 3 €/m²"),
    ("reinigung.hausbetreuung", "AT", 45.0, "P05 scope: Hausbetreuung AT ≥ 45"),
]


def _band_of(entry, job, country):
    if "band" in entry:
        return tuple(entry["band"])
    return rule_band(entry["figures"], country, entry.get("nd", 0))


def source_mid(row, country, job):
    """The middle the default price is held to (see the docstring)."""
    if country in (row.get("source_mid") or {}):
        return float(row["source_mid"][country])
    band = (row.get("bands") or {}).get(country)
    b = _band_of(band, job, country) if band else (
        job.market_band_at if country == "AT" else job.market_band_de)
    return (float(b[0]) + float(b[1])) / 2


def _require(j, row):
    ops = {o.key for o in j.operations}
    gone = sorted(set(row.get("ops", ())) - ops)
    assert not gone, f"de_fit: {j.key} has no operation {gone} ({row['finding']}): re-fit"
    form = {q.key: q for q in j.guided_form}
    for qk, answers in (row.get("questions") or {}).items():
        assert qk in form, f"de_fit: {j.key} has no question {qk!r}: re-fit"
        offered = {str(v) for v, _ in (form[qk].options or [])}
        missing = sorted({str(a) for a in answers} - offered)
        assert not missing, f"de_fit: {j.key}/{qk} offers no {missing}: re-fit"


def apply(jobs) -> None:
    by_key = {j.key: j for j in jobs}
    missing = sorted({r["job"] for r in FITS} - set(by_key))
    assert not missing, f"de_fit: no such job {missing}"
    missing = sorted({k for k, *_ in FLOORS} - set(by_key))
    assert not missing, f"de_fit: no such job {missing}"
    for row in FITS:
        j = by_key[row["job"]]
        _require(j, row)
        for c, hf in (row.get("hours_factor") or {}).items():
            assert c not in (j.hours_factor or {}), (
                f"de_fit: {j.key} already has an {c} hours factor {j.hours_factor}")
            j.hours_factor = {**(j.hours_factor or {}), c: hf}
        for c, entry in (row.get("bands") or {}).items():
            have = j.market_band_at if c == "AT" else j.market_band_de
            assert tuple(have or ()) == tuple(entry["old"]), (
                f"de_fit: {j.key} {c} band is {have}, expected {entry['old']}; re-fit")
            new = _band_of(entry, j, c)
            if c == "AT":
                j.market_band_at = new
            else:
                j.market_band_de = new
            # Net by the rule above, whatever the VAT of its pages.
            sources.NET_BY_CONSTRUCTION.setdefault(j.key, set()).add(c)
        for qk, rows in (row.get("band_by_answer") or {}).items():
            table = dict((j.band_by_answer or {}).get(qk) or {})
            for answer, per in rows.items():
                assert answer not in table, f"de_fit: {j.key} {qk}={answer} already banded"
                cell = {}
                for c, val in per.items():
                    own = j.market_band_at if c == "AT" else j.market_band_de
                    cell[c] = (tuple(own) if val == "own" else
                               tuple(val) if isinstance(val, tuple) else rule_band(val, c))
                table[answer] = cell
            j.band_by_answer = {**(j.band_by_answer or {}), qk: table}
        for qk, spec in (row.get("uplift") or {}).items():
            form = []
            for q in j.guided_form:
                if q.key == qk:
                    # The answers this row re-sets carried exactly `old`
                    # (none of them, where `old` is empty).
                    have = {str(k): tuple(v) for k, v in (q.uplift or {}).items()
                            if str(k) in {str(a) for a in spec["new"]}}
                    want = {str(k): tuple(v) for k, v in spec["old"].items()}
                    assert have == want, (
                        f"de_fit: {j.key}/{qk} uplift is {q.uplift}, expected {spec['old']}")
                    q = dataclasses.replace(
                        q, uplift={**(q.uplift or {}), **spec["new"]},
                        uplift_ops={**(q.uplift_ops or {}), **(spec.get("ops") or {})})
                form.append(q)
            j.guided_form = form
        for ok, per in (row.get("fee") or {}).items():
            ops = []
            for o in j.operations:
                if o.key == ok:
                    for c in per:
                        assert c not in (o.fee_net or {}), f"de_fit: {j.key}.{ok} has a {c} fee"
                    o = dataclasses.replace(o, fee_net={**(o.fee_net or {}), **per})
                ops.append(o)
            j.operations = ops
        drop = set(row.get("drop_urls") or ())
        if drop:
            assert drop <= {s["url"] for s in j.sources}, f"de_fit: {j.key} cites none of {drop}"
            j.sources = [s for s in j.sources if s["url"] not in drop]
        for url, vat in (row.get("set_vat") or {}).items():
            hits = [s for s in j.sources if s["url"] == url]
            assert hits, f"de_fit: {j.key} does not cite {url}"
            j.sources = [{**s, "vat": vat} if s["url"] == url else s for s in j.sources]
        for s in row.get("add_sources") or ():
            assert set(s) == _KEYS and s["url"].startswith("https://"), (j.key, s)
            if s not in j.sources:
                j.sources = list(j.sources) + [s]
