"""The German Umsatzsteuer-Voranmeldung, as Kennzahlen.

Pure: takes the per-rate/treatment rows `repositories.tax.ust_va` already
computes and maps them onto the boxes of the ELSTER form. Austria keeps its
own screen; this exists because German pros were shown the Austrian one.

Only the boxes this product has data for are filled:

  81  steuerpflichtige Umsätze 19 %          (Bemessungsgrundlage, Steuer)
  86  steuerpflichtige Umsätze 7 %           (Bemessungsgrundlage, Steuer)
  35/36 Umsätze zu anderen Steuersätzen      (Bemessungsgrundlage / Steuer)
  60  Umsätze, für die der Leistungsempfänger die Steuer nach § 13b Abs. 5
      UStG schuldet (the pro's own Bauleistungen to a Bauleister)
  66  Vorsteuerbeträge aus Rechnungen anderer Unternehmer
  83  verbleibende Vorauszahlung / Überschuss

46/47 and 67 (§ 13b as the *recipient*) are not filled: the receipts ledger
does not record whether a supplier's invoice was reverse-charged, so any
figure there would be invented. Intra-EU and export turnover is reported as
an unassigned total, because whether it belongs in 41, 21 or 43 depends on
whether it was a delivery of goods or a service — which the invoice line does
not say. Other 0 % lines join it: 87 (§ 12 Abs. 3) or a tax-free box, which
the line does not say either. The screen names both gaps instead of filling them.

Bemessungsgrundlagen are entered in whole euros on the form (cents dropped);
the tax is entered with cents. Both are given.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_DOWN
from typing import Optional

ZERO_RATED_UNASSIGNED = ("intra_eu", "export", "zero")


def _whole(v: Decimal) -> int:
    # Toward zero, so a negative correction is not rounded up into a larger one.
    return int(v.quantize(Decimal(1), rounding=ROUND_DOWN))


def kennzahlen(rows: list[dict], *, input_vat: Decimal, payable: Decimal) -> dict:
    """Rows are {vat_rate, treatment, net, vat} with Decimal-convertible values."""
    buckets: dict[str, dict[str, Decimal]] = {}

    def add(kz: str, net: Decimal, vat: Decimal) -> None:
        b = buckets.setdefault(kz, {"base": Decimal(0), "tax": Decimal(0)})
        b["base"] += net
        b["tax"] += vat

    unassigned = Decimal(0)
    for r in rows:
        net = Decimal(str(r["net"]))
        vat = Decimal(str(r["vat"]))
        rate = Decimal(str(r["vat_rate"]))
        treatment = r["treatment"]
        if treatment == "reverse_charge_13b":
            add("60", net, Decimal(0))
        elif treatment == "kleinunternehmer":
            # A Kleinunternehmer files no UStVA.
            continue
        elif treatment in ZERO_RATED_UNASSIGNED or rate == 0:
            # 0 % lines ("zero", e.g. a PV system under § 12 Abs. 3, Kz 87,
            # or tax-free turnover) were dropped here without a word, so the
            # return under-reported turnover. Which box they belong in is not
            # on the line, so they are named as unassigned instead.
            unassigned += net
        elif rate == Decimal(19):
            add("81", net, vat)
        elif rate == Decimal(7):
            add("86", net, vat)
        else:
            add("35", net, vat)

    labels = {
        "81": "Steuerpflichtige Umsätze zum Steuersatz von 19 %",
        "86": "Steuerpflichtige Umsätze zum Steuersatz von 7 %",
        "35": "Umsätze, die anderen Steuersätzen unterliegen",
        "60": "Umsätze, für die der Leistungsempfänger die Steuer nach § 13b Abs. 5 UStG schuldet",
    }
    out = []
    for kz in ("81", "86", "35", "60"):
        if kz not in buckets:
            continue
        b = buckets[kz]
        entry = {"kz": kz, "label": labels[kz], "base": float(b["base"]),
                 "base_whole_eur": _whole(b["base"])}
        if kz in ("81", "86"):
            entry["tax"] = float(b["tax"])
        if kz == "35":
            entry["tax_kz"] = "36"
            entry["tax"] = float(b["tax"])
        out.append(entry)
    out.append({"kz": "66", "label": "Vorsteuerbeträge aus Rechnungen von anderen Unternehmern",
                "tax": float(input_vat)})
    out.append({"kz": "83", "label": "Verbleibende Umsatzsteuer-Vorauszahlung bzw. Überschuss",
                "tax": float(payable)})
    return {
        "kennzahlen": out,
        "unassigned_zero_rated_net": float(unassigned),
    }


def _next_workday(d: date) -> date:
    # Saturday/Sunday only; public holidays differ by Land and are not known
    # here, which the screen says.
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def deadline(year: int, *, month: Optional[int] = None,
             quarter: Optional[int] = None) -> Optional[date]:
    """§ 18 Abs. 1 UStG: the 10th day after the end of the period.

    Without Dauerfristverlängerung; with it the date moves one month later.
    """
    if month:
        end_month = month
    elif quarter:
        end_month = quarter * 3
    else:
        return None
    y, m = (year + 1, 1) if end_month == 12 else (year, end_month + 1)
    return _next_workday(date(y, m, 10))
