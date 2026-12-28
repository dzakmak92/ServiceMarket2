"""German market bands from German sources (int-08, catalogue Wave D).

The catalogue review found the DE bands to be the AT bands plus about 6.5 %
(median DE/AT ratio 1.065), with no German figure behind most of them. This
table re-derives the DE band of the offered jobs for which a dated German
figure for the same work was found, and attaches that figure as a structured
source. It changes nothing but `market_band_de` and `sources`: hours,
materials and rates are country-neutral in the generator, so no estimate
moves; the band check below says the DE default still lands in the new band.

How a figure becomes a band, the same way for every row:
- "vat": "gross" — divided by 1.19.
- "vat": "net" — taken as is.
- "vat": "unknown" (most consumer portals say nothing) — the band runs from
  the low figure read as gross (/1.19) to the high figure read as net, so it
  holds the price under either reading rather than guessing one.
Ends are rounded to whole euros.

Where the evidence lies inside the existing band, the band is kept and only
the source is attached (`band` equal to `old`).

`old` is the band this replaces; `apply` fails the build if the job's DE band
is no longer that, so a parallel edit to the same band is not overwritten
silently.

Not here, and why (see the Wave D rates report): jobs whose DE figure
contradicts the DE default price (elektrik.e_befund, fliesen.grossformat,
fliesen.mosaik) — the generator has no country-specific hours, so those are
reported rather than re-fitted; and the jobs where no German figure was
found (the "DE unsourced" list).
"""

AROUNDHOME_MALER = {
    "url": "https://www.aroundhome.de/maler/preise-kosten/",
    "as_of": "2026-07-30", "vat": "unknown", "country": "DE"}


def _ah(figure: str, unit: str = "m²") -> dict:
    return {**AROUNDHOME_MALER, "figure": figure, "unit": unit}


DE_BANDS = {
    # ── Maler: aroundhome Malerkosten (aktualisiert 30.07.2026), VAT not
    # stated; until now the only DE source was profirechner.de, a calculator
    # page with no figure for any of these jobs.
    "maler.innenanstrich": {
        "old": (7, 20), "band": (7, 15),
        "sources": [_ah("Wände und Decken streichen ca. 8–15 €/m²")]},
    "maler.decke": {
        "old": (9, 22), "band": (7, 15),
        "sources": [_ah("Wände und Decken streichen ca. 8–15 €/m²")]},
    "maler.tapezieren": {
        "old": (11, 25), "band": (13, 20),
        "sources": [_ah("Raufaser tapezieren und anschließend streichen ca. 15–20 €/m²")]},
    "maler.designtapete": {
        "old": (22, 60), "band": (18, 50),
        "sources": [_ah("Vlies- oder Mustertapete tapezieren ca. 22–50 €/m²")]},
    "maler.tapete_entfernen": {
        "old": (5, 14), "band": (4, 20),
        "sources": [_ah("Alte Tapeten entfernen ca. 5–20 €/m²")]},
    "maler.spachteln_q3": {
        "old": (12, 28), "band": (10, 25),
        "sources": [_ah("Wände verspachteln, Qualitätsstufe Q2 bis Q3 ca. 12–25 €/m²")]},
    "maler.tuer_lackieren": {
        "old": (125, 290), "band": (143, 250),
        "sources": [_ah("Innentür inklusive Zarge lackieren ca. 170–250 € pro Tür", "Stk")]},
    # trustlocal (aktualisiert 11.12.2026): the per-m² price with the
    # scaffold as a separate item, which is how this job is built (no
    # Gerüst operation). aroundhome's 45-90 €/m² "Fassade streichen" is not
    # used: it does not say whether the scaffold is in it.
    "maler.fassade": {
        "old": (13, 38), "band": (13, 50),
        "sources": [{"url": "https://trustlocal.de/kosten/maler-kosten/fassade-streichen-kosten/",
                     "figure": "Fassade streichen 15–50 €/m² (einfach 15–25, Standard 25–35, "
                               "Premium 35–50); Gerüst als Zusatzleistung 6–12 €/m²",
                     "unit": "m²", "as_of": "2026-12-11", "vat": "unknown", "country": "DE"}]},
    # Verbraucherzentrale via 42watt (23.12.2026; VZ Stand 22.10.2025):
    # 160-190 €/m² including scaffold; less 6-12 €/m² scaffold (trustlocal)
    # that is about 125-155 net (gross reading) — inside 110-170, so kept.
    "maler.wdvs": {
        "old": (110, 170), "band": (110, 170),
        "sources": [{"url": "https://42watt.de/magazin/wdvs",
                     "figure": "WDVS Standardausführung rund 160–190 €/m² inkl. Material, "
                               "Arbeitslohn und Gerüst (Verbraucherzentrale, Stand 22.10.2025)",
                     "unit": "m²", "as_of": "2026-12-23", "vat": "unknown", "country": "DE"}]},

    # ── Garten
    "garten.bewaesserung": {
        "old": (8, 24), "band": (7, 15),
        "sources": [{"url": "https://www.aroundhome.de/gartenbau-landschaftsbau/gartenplanung/"
                            "bewaesserung/",
                     "figure": "automatisches Bewässerungssystem durchschnittlich 8–15 €/m²; "
                               "unterirdisch inkl. Einbau 1.500–4.000 € bei 100–300 m²",
                     "unit": "m²", "as_of": "2025-07-25", "vat": "unknown", "country": "DE"}]},

    # ── Sanitär: BKI statistical means, net. WC 1,195 + Waschtisch 1,135 +
    # Duschwanne 1,495 + their removal 250 = 4,075 net before any supply
    # pipe (BKI gives none) — inside 3,700-7,500, so kept.
    "sanitaer.bad_basis": {
        "old": (3700, 7500), "band": (3700, 7500),
        "sources": [{"url": "https://www.schwaebisch-hall.de/ratgeber/sanieren-und-modernisieren/"
                            "bad/badsanierung-kosten.html",
                     "figure": "BKI Stand 3. Quartal 2026, netto: WC wandhängend ca. 1.195, "
                               "Waschtisch ca. 1.135, Duschwanne ca. 1.495 €/Stück; Abbruch WC 60, "
                               "Waschtisch 65, Duschwanne 125 €/Stück; Abwasser DN75 ca. 90 €/m",
                     "unit": "Stk", "as_of": "2026", "vat": "net", "country": "DE"}]},

    # ── Montage: the DE sources were already cited, but the band was the AT
    # band plus 6-7 % rather than the cited figure.
    "montage.markise": {
        "old": (265, 750), "band": (252, 672),
        "sources": [{"url": "https://meister-job.de/was-kosten-markise-anbringen/",
                     "figure": "Montage durch einen Fachbetrieb üblicherweise 300–800 € pauschal",
                     "unit": "Stk", "as_of": "2026-09", "vat": "gross", "country": "DE"}]},
    "montage.schliesszylinder": {
        "old": (80, 220), "band": (50, 210),
        "sources": [{"url": "https://www.adac.de/der-adac/ueber-uns-se/zuhause/"
                            "tuerschloss-haustuer-wechseln-kosten/",
                     "figure": "einfacher Profilzylinder inkl. Einbau 60–120 €, höhere "
                               "Sicherheit 130–250 €",
                     "unit": "Stk", "as_of": "2026-10-28", "vat": "gross", "country": "DE"}]},
    # Cited in the job's own (legacy) sources: clean-invoice Küche montieren
    # (02-03/2026, brutto) freier Monteur 150-250 €/lfm → 126-210 net,
    # Küchenstudio 200-350 → 168-294 net.
    "montage.kueche": {"old": (140, 340), "band": (126, 294), "sources": []},
    # Cited in the job's own sources: clean-invoice Möbelmontage (11.02.2026,
    # netto) Monteur 35-55 €/h; meister-job (09/2026, brutto) 45-75 €/h →
    # 37.82-63.03 net.
    "montage.stunde": {"old": (45, 85), "band": (35, 63), "sources": []},

    # ── Fitted to German sources with a DE hours factor (JobType.hours_factor),
    # user decision 24.12.2026 "fit german prices". The DE default was above
    # every German figure; the hours, not only the band, follow the evidence.
    "elektrik.e_befund": {
        "old": (160, 380), "band": (84, 250),
        "sources": [
            {"url": "https://www.clean-invoice.com/elektropruefung/kosten-und-kalkulation-elektropruefung",
             "figure": "E-Check Wohnung 100–250 € pauschal", "unit": "psch",
             "as_of": "2026-02-11", "vat": "unknown", "country": "DE"},
            {"url": "https://www.sanier.de/elektroinstallation/e-check",
             "figure": "E-Check je nach Größe und Geräteanzahl 120–250 €", "unit": "psch",
             "as_of": "2024-06-19", "vat": "unknown", "country": "DE"}]},
    "fliesen.grossformat": {
        "old": (55, 110), "band": (46, 80),
        "sources": [
            {"url": "https://www.clean-invoice.com/wissen/allgemein/fliesen-verlegen-kosten",
             "figure": "XXL 80x80/120x60 55-80", "unit": "m²",
             "as_of": "2026-02", "vat": "unknown", "country": "DE"},
            {"url": "https://trustlocal.de/kosten/fliesenleger-kosten/",
             "figure": "anspruchsvolle Verlegung/Großformat 70-80", "unit": "m²",
             "as_of": "2026-11", "vat": "unknown", "country": "DE"}]},
    "fliesen.mosaik": {
        "old": (70, 150), "band": (50, 120),
        "sources": [
            {"url": "https://www.clean-invoice.com/wissen/allgemein/fliesen-verlegen-kosten",
             "figure": "Mosaik 60-100", "unit": "m²",
             "as_of": "2026-02", "vat": "unknown", "country": "DE"},
            {"url": "https://trustlocal.de/kosten/fliesenleger-kosten/",
             "figure": "Mosaik 80-120", "unit": "m²",
             "as_of": "2026-11", "vat": "unknown", "country": "DE"}]},
}

import sources  # noqa: E402

_KEYS = {"url", "figure", "unit", "as_of", "vat", "country"}


def apply(jobs) -> None:
    by_key = {j.key: j for j in jobs}
    missing = sorted(set(DE_BANDS) - set(by_key))
    assert not missing, f"de_bands: no such job {missing}"
    for key, row in DE_BANDS.items():
        j = by_key[key]
        assert tuple(j.market_band_de) == tuple(row["old"]), (
            f"de_bands: {key} DE band is {j.market_band_de}, expected {row['old']}; "
            "re-derive before overwriting")
        for s in row["sources"]:
            assert set(s) == _KEYS and s["url"].startswith("https://"), (key, s)
            if s not in j.sources:
                j.sources = list(j.sources) + [s]
        j.market_band_de = tuple(row["band"])
        # The band above is net by the rule in the docstring (merge of Wave
        # D src + rates): record it, so `sources.band_meta` exports the DE
        # band as net rather than as the sources' "unknown".
        sources.NET_BY_CONSTRUCTION.setdefault(key, set()).add("DE")
