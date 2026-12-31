"""Austrian social insurance and income tax — arithmetic only.

Pure functions with no database, no clock and no request. Extracted from the
Mongo-era `tax_reports` for the same reason the PDF layout was: that module
imports bson and the Mongo client at the top, so the Postgres side could not
touch it without dragging MongoDB into the serverless bundle.

**These are estimates and the app must say so.** SVS bases contributions on a
provisional figure and reconciles years later; Einkommensteuer depends on
allowances, loss carry-forward and the Gewinnfreibetrag, none of which this
knows about. The output is the shape of the bill, not the bill. A number
presented as final here is a number a tradesperson budgets against and is then
short of, which is worse than showing nothing.

Rates are kept per year (SVS_BY_YEAR, EST_BY_YEAR) with their source, so a
stale figure is visible in a diff and a year without values says so.
"""
from __future__ import annotations

from typing import Optional

# ── Per-year values, keyed by the year they apply to ──────────────────
#
# Every figure below was read from an official source, named beside it (2025
# and 2026 on 2026-12-23, 2027 on 2026-12-31). A year with no entry is computed with the nearest confirmed
# year and the result says so (`values_year`, `values_note`); nothing is
# extrapolated. This used to be one YEAR = 2026 with brackets mixing the 2024
# and 2025 band limits, a 2021-era minimum basis, a 2024 maximum basis and no
# Selbständigenvorsorge — and every selected year was labelled 2026.

# SVS, GSVG Gewerbetreibende. Monthly figures as published; the yearly
# amounts are twelve times those.
#   pension_rate  § 27 Abs. 2 Z 1 GSVG, 18,5 % (RIS, Fassung 1.1.2020–31.12.2026;
#                 the Fassung from 1.1.2027 has the same rate)
#   health_rate   § 27 Abs. 1a Z 1 GSVG, 6,8 % (same Fassungen)
#   vorsorge_rate § 52 Abs. 1 BMSVG, 1,53 % of the GSVG health-insurance basis
#                 (§ 52 Abs. 3; RIS, Fassung ab 1.1.2020); SVS-Infoblatt
#                 "Selbständigenvorsorge" (VS-027, 2026): Pflichtmodell for
#                 Gewerbetreibende, 1,53 % der (vorläufigen) KV-Beitragsgrundlage
#   min_basis     § 25 Abs. 4 GSVG → the amount in § 5 Abs. 2 ASVG
#   max_basis     § 48 GSVG
#   accident      § 74 Abs. 1 Z 1 ASVG, a fixed monthly sum
SVS_BY_YEAR: dict[int, dict] = {
    # BGBl. II Nr. 417/2024 (Kundmachung Aufwertung und Anpassung 2025):
    # § 2 Z 1 "im § 5 Abs. 2 statt 518,44 € mit 551,1 €", § 2 Z 10 "im § 74
    # Abs. 1 Z 1 statt 11,35 € mit 12,07 €", § 3 "Höchstbeitragsgrundlage
    # nach § 48 GSVG mit 7 525,00 €".
    2025: {"pension_rate": 0.185, "health_rate": 0.068, "vorsorge_rate": 0.0153,
           "min_basis_month": 551.10, "max_basis_month": 7525.00,
           "accident_month": 12.07},
    # SVS, "Monatliche Beitragsgrundlagen (BG) und Beiträge 2026 in der
    # GSVG-/FSVG-Pflichtversicherung": PV 18,5 %, KV 6,8 %, Mindest 551,10,
    # Höchst 8.085,00 (97.020 pro Jahr), "Monatsbeitrag zur
    # Unfallversicherung: 12,95 Euro".
    2026: {"pension_rate": 0.185, "health_rate": 0.068, "vorsorge_rate": 0.0153,
           "min_basis_month": 551.10, "max_basis_month": 8085.00,
           "accident_month": 12.95},
    # BGBl. II Nr. 386/2026 (Kundmachung Aufwertung und Anpassung 2027,
    # 23.12.2026): § 3 "Höchstbeitragsgrundlage nach § 48 GSVG mit
    # 8 645,00 €", § 2 Z 10 "im § 74 Abs. 1 Z 1 statt 12,95 € mit 13,55 €".
    #   https://www.ris.bka.gv.at/Dokumente/BgblAuth/BGBLA_2026_II_386/BGBLA_2026_II_386.pdf
    # The minimum stays at 551,10: § 824 Abs. 2a ASVG (BGBl. I Nr. 62/2026,
    # Art. 55 Z 13), the amount in § 5 Abs. 2 is "für das Kalenderjahr 2027
    # nicht zu vervielfachen"; ÖGK, "Veränderliche Werte 2027": 551,10 €.
    #   https://www.ris.bka.gv.at/Dokumente/BgblAuth/BGBLA_2026_I_62/BGBLA_2026_I_62.html
    # Rates 18,5 % and 6,8 %: § 27 GSVG, Fassung from 1.1.2027 (NOR40281004).
    #   https://www.ris.bka.gv.at/Dokumente/Bundesnormen/NOR40281004/NOR40281004.pdf
    # 1,53 %: § 52 BMSVG, Fassung on 1.1.2027.
    2027: {"pension_rate": 0.185, "health_rate": 0.068, "vorsorge_rate": 0.0153,
           "min_basis_month": 551.10, "max_basis_month": 8645.00,
           "accident_month": 13.55},
}

# Einkommensteuer, § 33 Abs. 1 EStG 1988 as indexed each year: (upper bound
# of the band, marginal rate). BMF, "Steuertarif und Steuerabsetzbeträge",
# and USP, "Tarifstufen" — both list 2024, 2025 and 2026 with the same
# figures. The 55 % band is limited to 2029 (BMF footnote).
# 2027: Inflationsanpassungsverordnung 2027, BGBl. II Nr. 260/2026, and § 33
# Abs. 1 EStG in the Fassung of 1.1.2027 (RIS), the same five limits.
#   https://www.bmf.gv.at/dam/jcr:0be4f02c-121a-4dc8-a144-ac0d622e24e0/BGBLA_2026_II_260.pdf
#   https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004570&Paragraf=33&FassungVom=2027-01-01
EST_BY_YEAR: dict[int, list[tuple[float, float]]] = {
    2024: [(12816, 0.00), (20818, 0.20), (34513, 0.30), (66612, 0.40),
           (99266, 0.48), (1000000, 0.50), (float("inf"), 0.55)],
    2025: [(13308, 0.00), (21617, 0.20), (35836, 0.30), (69166, 0.40),
           (103072, 0.48), (1000000, 0.50), (float("inf"), 0.55)],
    2026: [(13539, 0.00), (21992, 0.20), (36458, 0.30), (70365, 0.40),
           (104859, 0.48), (1000000, 0.50), (float("inf"), 0.55)],
    2027: [(13846, 0.00), (22491, 0.20), (37285, 0.30), (71960, 0.40),
           (107236, 0.48), (1000000, 0.50), (float("inf"), 0.55)],
}

SVS_KEYS = ("pension_rate", "health_rate", "vorsorge_rate",
            "min_basis_month", "max_basis_month", "accident_month")

DISCLAIMER = ("Richtwert auf Basis des Gewinns dieses Jahres. SVS rechnet "
              "vorläufig ab und stellt Jahre später endgültig fest; in den "
              "ersten beiden Jahren gilt in der Krankenversicherung eine fixe "
              "Beitragsgrundlage. Gewinnfreibetrag, Verlustvortrag und "
              "persönliche Absetzbeträge sind nicht berücksichtigt. Keine "
              "Steuerberatung.")


def values_year(table: dict, year: Optional[int]) -> int:
    """The confirmed year whose values are used for `year`.

    The year itself if it has an entry; otherwise the latest confirmed year
    before it, or the earliest one for a year before the table starts.
    """
    years = sorted(table)
    if year in table:
        return year
    if year is None:
        return years[-1]
    earlier = [y for y in years if y <= year]
    return earlier[-1] if earlier else years[0]


def _stand(year: int, used: int) -> dict:
    """What the screen and the PDF print next to an estimate."""
    confirmed = used == year
    return {
        "year": year,
        "values_year": used,
        "values_confirmed": confirmed,
        "values_note": None if confirmed else
            f"Werte Stand {used} – bitte prüfen (für {year} noch nicht hinterlegt).",
    }


def svs_contribution(annual_profit_eur: float, year: Optional[int] = None) -> dict:
    """What SVS will provisionally ask for on this profit, for `year`.

    The monthly figure is the one that matters day to day: SVS bills
    quarterly and a tradesperson who has not set it aside finds out in
    February.
    """
    used = values_year(SVS_BY_YEAR, year)
    v = SVS_BY_YEAR[used]
    min_basis = round(v["min_basis_month"] * 12, 2)
    max_basis = round(v["max_basis_month"] * 12, 2)
    accident = round(v["accident_month"] * 12, 2)
    profit = max(float(annual_profit_eur or 0), 0.0)
    basis = min(max(profit, min_basis), max_basis)
    pension = round(basis * v["pension_rate"], 2)
    health = round(basis * v["health_rate"], 2)
    # Selbständigenvorsorge: on the health-insurance basis, which for a
    # Gewerbetreibender is the same floored and capped figure.
    vorsorge = round(basis * v["vorsorge_rate"], 2)
    total = round(pension + health + vorsorge + accident, 2)
    return {
        **_stand(year if year is not None else used, used),
        "annual_profit_eur": round(profit, 2),
        "basis_eur": round(basis, 2),
        # Stated so a pro can see *why* a loss-making year still owes money,
        # and why a very good one stops rising.
        "basis_floored": profit < min_basis,
        "basis_capped": profit > max_basis,
        "min_basis_eur": min_basis,
        "max_basis_eur": max_basis,
        "pension_rate_pct": round(v["pension_rate"] * 100, 2),
        "health_rate_pct": round(v["health_rate"] * 100, 2),
        "vorsorge_rate_pct": round(v["vorsorge_rate"] * 100, 2),
        "pension_eur": pension,
        "health_eur": health,
        "vorsorge_eur": vorsorge,
        "accident_eur": accident,
        "total_eur": total,
        "monthly_eur": round(total / 12, 2),
        "quarterly_eur": round(total / 4, 2),
        "disclaimer": DISCLAIMER,
    }


def income_tax(taxable_profit_eur: float, year: Optional[int] = None) -> dict:
    """Progressive Einkommensteuer on a taxable profit.

    Returns the band-by-band working, not just a total. A pro who can see that
    the next 1,000 EUR of profit is taxed at 40 % can make a decision about
    it; a single number invites the belief that a raise pushes all income into
    a higher band.
    """
    used = values_year(EST_BY_YEAR, year)
    profit = max(float(taxable_profit_eur or 0), 0.0)
    tax = 0.0
    last = 0.0
    bands = []
    for cap, rate in EST_BY_YEAR[used]:
        amount = min(profit, cap) - last
        if amount <= 0:
            break
        band_tax = round(amount * rate, 2)
        bands.append({"up_to_eur": None if cap == float("inf") else cap,
                      "rate_pct": round(rate * 100),
                      "amount_eur": round(amount, 2),
                      "tax_eur": band_tax})
        tax += band_tax
        last = cap
        if profit <= cap:
            break
    return {
        **_stand(year if year is not None else used, used),
        "taxable_profit_eur": round(profit, 2),
        "estimated_tax_eur": round(tax, 2),
        "effective_rate_pct": round(tax / profit * 100, 1) if profit else 0.0,
        # What the next euro costs, which is the number that changes decisions.
        "marginal_rate_pct": bands[-1]["rate_pct"] if bands else 0,
        "bands": bands,
        "disclaimer": DISCLAIMER,
    }


def liability(revenue_net: float, expenses_net: float, year: Optional[int] = None,
              svs_paid_net: float = 0.0) -> dict:
    """Both, in the order they actually apply.

    SVS is deductible from the income-tax base, so it must be computed first
    and subtracted. Running them independently against the same profit — the
    obvious thing to do — overstates income tax by roughly a quarter of the
    SVS bill.

    `svs_paid_net`: SVS payments the pro booked as expenses (category
    "SVS-Beiträge"). They are taken out of the expenses the estimate starts
    from, because the estimate subtracts its own SVS figure; leaving them in
    deducted SVS twice.
    """
    svs_paid = round(float(svs_paid_net or 0), 2)
    expenses = round(float(expenses_net or 0) - svs_paid, 2)
    profit = round(float(revenue_net or 0) - expenses, 2)
    svs = svs_contribution(profit, year)
    taxable = max(profit - svs["total_eur"], 0.0)
    est = income_tax(taxable, year)
    total = round(svs["total_eur"] + est["estimated_tax_eur"], 2)
    notes = [n for n in (svs["values_note"], est["values_note"]) if n]
    return {
        "year": svs["year"],
        "revenue_net_eur": round(float(revenue_net or 0), 2),
        "expenses_net_eur": expenses,
        "svs_expenses_excluded_eur": svs_paid,
        "profit_eur": profit,
        "svs": svs,
        "income_tax": est,
        "total_due_eur": total,
        # The number to put aside from every euro that comes in. A pro who
        # knows this is 34 % prices differently from one who does not.
        "set_aside_pct": round(total / profit * 100, 1) if profit > 0 else 0.0,
        "values_note": " ".join(dict.fromkeys(notes)) or None,
        "disclaimer": DISCLAIMER,
    }
