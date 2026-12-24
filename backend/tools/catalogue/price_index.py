"""Construction price index per country (catalogue Wave E P05, critic addition).

A sourced figure is a price on the day its page was written. The catalogue
cites pages from 2017 to December 2026, and residential construction prices
rose by a third to a half in that time (DE +49 % from February 2021 to
August 2026, AT +60 % from Q1 2017 to Q3 2026), so a 2022 figure read as
today's price is about 20 % low. This module ages a figure from its `as_of`
to the newest published quarter with the official building price index of
its country, so a band is fitted to what the page's price is worth today,
not to what it was.

The two series, as published (the index is VAT-neutral as a ratio, so it
does not matter that both statistical offices quote prices including VAT):

- DE: Destatis, Baupreisindex für den Neubau konventionell gefertigter
  Wohngebäude, Originalwert 2021 = 100, inkl. Umsatzsteuer, quarterly with
  the reporting months Februar / Mai / August / November.
  https://www.destatis.de/DE/Themen/Wirtschaft/Konjunkturindikatoren/Preise/bpr110.html
  (table opened 24.12.2026; "Stand 9. Oktober 2026"). Checked against the
  press releases https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/10/PD26_360_61261.html
  (August 2026 +5.5 % on August 2025, +1.0 % on May 2026: 141.7 / 134.3 and
  141.7 / 140.3) and .../2026/04/PD26_126_61261.html (February 2026 +3.3 %:
  137.0 / 132.6). The series starts in February 2021; an older figure is not
  indexed (`factor` returns None) and the harness warns about it.
- AT: Statistik Austria, Baupreisindex Hochbau, Wohnhaus- und Siedlungsbau
  insgesamt, chained series on base 2015 = 100 (quarter values),
  https://www.statistik.at/fileadmin/pages/196/Entwicklung_BPI_Hochbau.ods
  ("Erstellt am 10.11.2026"; opened 24.12.2026, linked from
  https://www.statistik.at/statistiken/industrie-bau-handel-und-dienstleistungen/konjunktur/baupreisindex).
  Its Q3 2026 matches the base-2025 sheet BPI_WS_SH_Gesamt.ods (104.7, +4.6 %
  on Q3 2025). A quarter is filed under its middle month (Q1 = "-02") so
  both countries are read the same way.

`factor(country, as_of)` is level(newest quarter) / level(quarter of the
figure): the newest observation on or before the figure's date. A date given
as a year only is read as mid-year (June), a month as that month. The
newest quarter is a constant of this file, not today's date, so the export
stays reproducible; update both series together when a quarter is published.
"""
import re

SERIES_URL = {
    "DE": "https://www.destatis.de/DE/Themen/Wirtschaft/Konjunkturindikatoren/Preise/bpr110.html",
    "AT": "https://www.statistik.at/fileadmin/pages/196/Entwicklung_BPI_Hochbau.ods",
}
SERIES_LABEL = {
    "DE": "Destatis Baupreisindex Wohngebäude (Neubau), 2021 = 100",
    "AT": "Statistik Austria Baupreisindex Wohnhaus- und Siedlungsbau, 2015 = 100",
}

# "YYYY-MM" (reporting month) -> index level.
SERIES = {
    "DE": {
        "2021-02": 95.0, "2021-05": 98.7, "2021-08": 102.1, "2021-11": 104.2,
        "2022-02": 108.8, "2022-05": 115.9, "2022-08": 118.9, "2022-11": 121.7,
        "2023-02": 125.0, "2023-05": 126.0, "2023-08": 126.4, "2023-11": 126.9,
        "2024-02": 128.5, "2024-05": 129.4, "2024-08": 130.3, "2024-11": 130.8,
        "2025-02": 132.6, "2025-05": 133.6, "2025-08": 134.3, "2025-11": 135.0,
        "2026-02": 137.0, "2026-05": 140.3, "2026-08": 141.7,
    },
    "AT": {
        "2015-02": 99.4, "2015-05": 100.1, "2015-08": 100.2, "2015-11": 100.3,
        "2016-02": 101.1, "2016-05": 101.7, "2016-08": 102.0, "2016-11": 102.3,
        "2017-02": 103.3, "2017-05": 104.3, "2017-08": 105.0, "2017-11": 105.6,
        "2018-02": 107.2, "2018-05": 108.2, "2018-08": 108.9, "2018-11": 109.4,
        "2019-02": 111.0, "2019-05": 111.9, "2019-08": 112.4, "2019-11": 112.8,
        "2020-02": 114.4, "2020-05": 115.5, "2020-08": 116.1, "2020-11": 116.3,
        "2021-02": 118.7, "2021-05": 123.8, "2021-08": 127.2, "2021-11": 129.6,
        "2022-02": 134.8, "2022-05": 142.8, "2022-08": 147.3, "2022-11": 149.2,
        "2023-02": 153.1, "2023-05": 155.3, "2023-08": 154.3, "2023-11": 154.2,
        "2024-02": 156.8, "2024-05": 156.2, "2024-08": 156.2, "2024-11": 156.2,
        "2025-02": 156.6, "2025-05": 157.7, "2025-08": 157.8, "2025-11": 158.1,
        "2026-02": 160.0, "2026-05": 163.4, "2026-08": 165.0,
    },
}
LATEST = {c: max(s) for c, s in SERIES.items()}

_DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-\d{2})?$")


def month_of(as_of: str):
    """"YYYY-MM-DD" / "YYYY-MM" / "YYYY" -> "YYYY-MM" (a bare year is June),
    None when empty or malformed."""
    m = _DATE.match(str(as_of or ""))
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2) or '06'}"


def level(country: str, as_of: str):
    """The index level in force on `as_of`: the newest observation on or
    before it. None before the series starts or without a date."""
    mon = month_of(as_of)
    series = SERIES.get("DE" if country == "AT+DE" else country)
    if not mon or not series:
        return None
    keys = [k for k in series if k <= mon]
    return series[max(keys)] if keys else None


def factor(country: str, as_of: str):
    """What a price of `as_of` is worth in the newest published quarter, as a
    factor (>= 1 while prices rise). None when it cannot be indexed."""
    c = "DE" if country == "AT+DE" else country
    lv = level(c, as_of)
    return None if lv is None else SERIES[c][LATEST[c]] / lv


def age_months(as_of: str, today: str):
    """Whole months from `as_of` to `today` ("YYYY-MM..."), None without a date."""
    a, t = month_of(as_of), month_of(today)
    if not a or not t:
        return None
    return (int(t[:4]) - int(a[:4])) * 12 + int(t[5:7]) - int(a[5:7])
