"""RZL booking import files (RZL Fibu / EA, Austria).

Source: RZL Software GmbH, "Handbuch Datenimport", Stand November 2026, read
on 2026-12-31:
https://rzlsoftware.at/fileadmin/user_upload/PDF_Schnittstelle/RZL_FIBU_Import_Schnittstelle.pdf

From it: Windows code page 1252, semicolon, CR/LF, no heading line, no
semicolon inside a text, no separator after the last field; 32 fields per
booking (as in all of the manual's samples) and 19 per person account; the
USt-Schlüssel, USt-Codes and Sondercodes; the Kontenarten.

The bookings follow the manual's examples: invoice with counter entry (1, 9,
10), export (4), EU (5), construction work (6), Storno (11: same sides, all
amounts negative), split booking for several tax rates (collective entry
Buchungsart 4 with counter account 0, then the revenue accounts with
Buchungsart 3), payment with clearing (12), expense paid by bank (19).

Not used, because the manual says a final invoice booked with them cannot be
imported: the Sondercodes for down payments (10, 12). An Abschlagsrechnung is
an ordinary invoice here and the Schlussrechnung carries only the rest, as in
the DATEV export. RZL clears an open item by itself only when the amounts are
equal; partial payments and Skonto stay open for the adviser.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from services import fibu_at as f

BOOKING_FIELDS = 32
CUSTOMER_FIELDS = 19
# The manual's keys for percentages of Austrian VAT.
RATE_KEYS = {Decimal(20): "20", Decimal(19): "19", Decimal(13): "13", Decimal(10): "10",
             Decimal("4.9"): "49"}
# Leistungsempfänger's UID "verpflichtend" (manual, USt-Schlüssel 2 and 3,
# Sondercode 14): RZL refuses the line without it.
NEEDS_UID_KEYS = {"2", "3"}
NEEDS_UID_SPECIAL = {"14"}

# ISO country -> PLZ-Länderkennzeichen, from the manual's Anhang V. A country
# not listed here leaves the optional field empty.
COUNTRY = {
    "AT": "A", "DE": "D", "CH": "CH", "LI": "FL", "IT": "I", "SI": "SLO", "HU": "H",
    "SK": "SK", "HR": "HR", "PL": "PL", "RO": "RO", "BG": "BG", "FR": "F", "NL": "NL",
    "BE": "B", "LU": "L", "ES": "E", "PT": "P", "SE": "S", "DK": "DK", "FI": "FIN",
    "GR": "GR", "GB": "GB", "IE": "IRL", "RS": "RS", "UA": "UA",
}
ZERO = Decimal(0)


def _row(*, account: Any, counter: Any, op: str, day: date, debit: Decimal, credit: Decimal,
         tax: Decimal, circle: str, number: str, key: str, code: str, special: str, kind: str,
         text: str, text2: str = "", uid: str = "", due: Any = "") -> str:
    v = [""] * BOOKING_FIELDS
    v[0], v[1], v[2], v[3] = str(account), str(counter), op, f.ddmmyyyy(day)
    v[5] = "EUR"
    v[6], v[7], v[8] = f.amount(debit), f.amount(credit), f.amount(tax)
    v[10], v[11], v[12] = "0,00", "0,00", "0"
    v[13], v[14] = circle, number
    v[15], v[16], v[17], v[18], v[19] = "1", key, code, special, kind
    v[20] = str(due if due is not None else "")
    v[23], v[24], v[25] = text, text2, uid
    return ";".join(v)


def _number(v: Any) -> str:
    """Belegnummer: 15 characters; a longer one keeps its end."""
    return f.text(v, 40)[-15:]


def _due(days: Any) -> str:
    """Zahlungsfrist in days, at most 9998; none is left to the account."""
    return str(days) if days and 1 <= int(days) <= 9998 else ""


def invoices(bookings: list[dict], s: dict) -> bytes:
    lines: list[str] = []
    no_uid: list[str] = []
    circle = f.symbol(s, "invoices")
    for b in bookings:
        parts = []
        for p in b["parts"]:
            key, special = f.rzl_code(s, p["treatment"])
            if key is None:
                key = RATE_KEYS.get(p["rate"])
                if key is None:
                    raise f.NotExportable(
                        f"Rechnung {b['invoice_number']}: Für {f.rate(p['rate'])} % USt nennt "
                        "das RZL-Handbuch keinen USt-Schlüssel.")
            parts.append({**p, "key": key, "special": special})
        uid = f.uid(b.get("customer_vat_id"))
        if not uid and any(p["key"] in NEEDS_UID_KEYS or p["special"] in NEEDS_UID_SPECIAL
                           for p in parts):
            no_uid.append(b["invoice_number"])
        # A Storno closes the open item of the invoice it cancels.
        op = f.digits(b.get("storno_of_number") or b["invoice_number"], 16)
        common = {"op": op, "day": b["issue_date"], "circle": circle, "uid": uid,
                  "number": _number(b["invoice_number"]),
                  "due": _due(b.get("payment_terms_days")),
                  "text": f.text(f.invoice_text(b), 40)}
        if len(parts) == 1:
            p = parts[0]
            tax = {"key": p["key"], "code": "2", "special": p["special"], "kind": "1"}
            lines.append(_row(account=b["account"], counter=p["account"], debit=b["gross"],
                              credit=ZERO, tax=ZERO, **tax, **common))
            lines.append(_row(account=p["account"], counter=b["account"], debit=ZERO,
                              credit=p["net"], tax=p["vat"], **tax, **common))
            continue
        same = {(p["key"], p["special"]) for p in parts}
        key, special = same.pop() if len(same) == 1 else ("0", "0")
        lines.append(_row(account=b["account"], counter="0", debit=b["gross"], credit=ZERO,
                          tax=ZERO, key=key, code="2" if key != "0" else "0", special=special,
                          kind="4", **common))
        for p in parts:
            lines.append(_row(account=p["account"], counter=b["account"], debit=ZERO,
                              credit=p["net"], tax=p["vat"], key=p["key"], code="2",
                              special=p["special"], kind="3", **common))
    if no_uid:
        raise f.NotExportable(
            "RZL verlangt bei diesen Rechnungen die UID des Kunden. Bitte beim Kunden "
            f"nachtragen: {', '.join(no_uid)}.")
    return f.encode(lines) if lines else b""


def payments(bookings: list[dict], s: dict) -> bytes:
    lines = []
    for p in bookings:
        common = {"day": p["paid_on"], "tax": ZERO, "circle": p["symbol"],
                  "number": _number(p["invoice_number"]), "key": "", "code": "",
                  "special": "99", "kind": "1",
                  "text": f.text(f"Zahlung {p['invoice_number']}", 40)}
        lines.append(_row(account=p["money"], counter=p["account"], op="", debit=p["gross"],
                          credit=ZERO, **common))
        lines.append(_row(account=p["account"], counter=p["money"],
                          op=f.digits(p["invoice_number"], 16), debit=ZERO,
                          credit=p["gross"], **common))
    return f.encode(lines) if lines else b""


def expenses(bookings: list[dict], s: dict) -> bytes:
    lines = []
    for e in bookings:
        key = code = "0"
        if e["vat"]:
            key, code = RATE_KEYS.get(e["rate"]) or "", "1"
            if not key:
                raise f.NotExportable(
                    f"Ausgabe vom {e['expense_date'].strftime('%d.%m.%Y')}: Für "
                    f"{f.rate(e['rate'])} % Vorsteuer nennt das RZL-Handbuch keinen "
                    "USt-Schlüssel.")
        common = {"op": "0", "day": e["expense_date"], "circle": e["symbol"],
                  "number": str(e["n"]), "key": key, "code": code, "special": "", "kind": "1",
                  "text": f.text(e.get("vendor") or e.get("category"), 40),
                  "text2": f.text(e.get("description"), 40)}
        lines.append(_row(account=e["account"], counter=e["money"], debit=e["net"], credit=ZERO,
                          tax=e["vat"], **common))
        lines.append(_row(account=e["money"], counter=e["account"], debit=ZERO,
                          credit=e["gross"], tax=ZERO, **common))
    return f.encode(lines) if lines else b""


def customers(rows: list[dict], s: dict) -> bytes:
    lines = []
    for c in rows:
        v = [""] * CUSTOMER_FIELDS
        v[0], v[1] = str(c["account"]), str(f.rzl_kind(c["account"]))
        v[3] = f.uid(c.get("vat_id"))
        v[5] = f.text(c["name"], 40) or str(c["account"])
        v[6], v[7] = f.text(c.get("address"), 40), f.text(c.get("city"), 25)
        v[12] = COUNTRY.get((c.get("country") or "").upper(), "")
        v[13] = f.text(c.get("postal_code"), 10)
        lines.append(";".join(v))
    return f.encode(lines) if lines else b""
