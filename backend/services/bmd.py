"""BMD booking import files (Austria).

Sources, all read on 2026-12-31:

1. BMD, "PR08 / PR08A - Verbuchen Erfassungsfile", version 5.B4 of
   30.10.2015, BMD's own field description for BMD 5.5:
   https://www.simplesoft.at/BMD_Hilfe_Wiki/BMD_5_5/pr08_pr08a_Beschreibung.pdf
   From it: the variable layout (first line = headings, any order,
   semicolon), the fields and their lengths, the sign rules, split bookings,
   the tax codes. The layout "pr08" uses its headings unchanged.
2. "NTCS BUCHEN", 05.07.2018, by a BMD partner:
   https://www.simplesoft.at/BMD_Hilfe_Wiki/BUCHHALTUNG/NTCS_BUCHEN.pdf
   From it: input tax has code 2 in NTCS (0 in 5.5), person accounts are
   imported with "Import variabel".
3. "FIBU04 BMD NTCS Schnittstelle", 1.0-2, 14.05.2020, by a software house:
   https://www.edv-hausleitner.at/fileadmin/FIBU04_BMD_NTCS_Schnittstelle_1.0-2_14.05.2020_Dokumentation.pdf
   From it: bookings are matched by their headings, person accounts have no
   fixed headings and the columns are assigned in BMD.

NOT documented by BMD in public: the headings and date format of NTCS. The
layout "ntcs" uses the names that several independent interfaces to NTCS
agree on (belegdatum, buchdatum, gkonto, buchsymbol, buchcode, prozent,
steuercode; dates DD.MM.YYYY). The screen and LIESMICH say so. How a payment
names the invoice it settles is documented for 5.5 only (`kost`), so the
NTCS file carries the invoice number in belegnr, extbelegnr and text and
leaves the clearing to BMD.

Sign rules (source 1): the customer's account leads, in debit (code 1), the
amount gross and positive, the VAT negative. A credit note or Storno flips
only the signs and stays in debit. Credit bookings (code 2) carry a minus. A
leading expense account takes the net amount, input tax is positive.
Verbuchkz A lets BMD make the counter and collective entries itself.

BMD compares the VAT with the percentage and tolerates 2 cents. Our VAT is
the sum of the lines' rounded VAT, as printed on the invoice, so an invoice
with very many lines can be further off; it is not "corrected" here, because
the invoice is what was charged.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from services import fibu_at as f

# our name -> (heading in NTCS, heading in PR08); None = not in that layout.
FIELDS = [
    ("satzart", "satzart", "satzart"),
    ("konto", "konto", "konto"),
    ("gkonto", "gkonto", "gkto"),
    ("belegnr", "belegnr", "belegnr"),
    ("belegdatum", "belegdatum", "belegdat"),
    ("buchdatum", "buchdatum", "buchdat"),
    ("symbol", "buchsymbol", "symbol"),
    ("code", "buchcode", "bucod"),
    ("rate", "prozent", "mwst"),
    ("taxcode", "steuercode", "steucod"),
    ("amount", "betrag", "betrag"),
    ("tax", "steuer", "steuer"),
    ("text", "text", "text"),
    ("ext", "extbelegnr", "extbelegnr"),
    ("due", None, "zziel"),
    ("settles", None, "kost"),
    ("counter", "gegenbuchkz", "gegenbuchkz"),
    ("post", "verbuchkz", "verbuchkz"),
]
TEXT_MAX = 18       # documented for PR08; the same bound is kept for NTCS
EXT_MAX = 12
CUSTOMER_COLUMNS = ["Konto", "Name", "Strasse", "Postleitzahl", "Ort", "Land", "UID-Nummer"]


def headings(layout: str) -> list[str]:
    i = 1 if layout == "ntcs" else 2
    return [x[i] for x in FIELDS if x[i]]


def _date(d: date, layout: str) -> str:
    return d.strftime("%d.%m.%Y" if layout == "ntcs" else "%Y%m%d")


def _ext(number: Any) -> str:
    """extbelegnr takes 12 characters; a longer number keeps its end, where
    the counter is."""
    return f.text(number, 40)[-EXT_MAX:].lstrip("-")


def _line(row: dict, layout: str) -> str:
    i = 1 if layout == "ntcs" else 2
    return ";".join(str(row.get(x[0], "")) for x in FIELDS if x[i])


def _render(rows: list[dict], layout: str) -> bytes:
    return f.encode([";".join(headings(layout)), *(_line(r, layout) for r in rows)])


def _base(layout: str, day: date) -> dict:
    return {"satzart": "0", "belegdatum": _date(day, layout), "buchdatum": _date(day, layout),
            "counter": "E", "post": "A"}


def invoices(bookings: list[dict], s: dict) -> bytes:
    layout, rows = s["layout"], []
    for b in bookings:
        for p in b["parts"]:
            rows.append({
                **_base(layout, b["issue_date"]),
                "konto": b["account"], "gkonto": p["account"],
                "belegnr": f.digits(b["invoice_number"], 9),
                "symbol": f.symbol(s, "invoices"), "code": "1",
                "rate": f.rate(p["rate"]), "taxcode": f.bmd_code(s, p["treatment"]),
                "amount": f.amount(p["net"] + p["vat"]), "tax": f.amount(_neg(p["vat"])),
                "text": f.text(f.invoice_text(b), TEXT_MAX), "ext": _ext(b["invoice_number"]),
                "due": b.get("payment_terms_days") if b.get("payment_terms_days") is not None else "",
            })
    return _render(rows, layout)


def payments(bookings: list[dict], s: dict) -> bytes:
    layout, rows = s["layout"], []
    for p in bookings:
        nr = f.digits(p["invoice_number"], 9)
        rows.append({
            **_base(layout, p["paid_on"]),
            "konto": p["account"], "gkonto": p["money"], "belegnr": nr, "settles": nr,
            "symbol": p["symbol"], "code": "2", "rate": "0", "taxcode": "0",
            "amount": f.amount(_neg(p["gross"])), "tax": f.amount(Decimal(0)),
            "text": f.text(p["invoice_number"], TEXT_MAX), "ext": _ext(p["invoice_number"]),
        })
    return _render(rows, layout)


def expenses(bookings: list[dict], s: dict) -> bytes:
    layout, rows = s["layout"], []
    for e in bookings:
        rows.append({
            **_base(layout, e["expense_date"]),
            "konto": e["account"], "gkonto": e["money"], "belegnr": str(e["n"]),
            "symbol": e["symbol"], "code": "1", "rate": f.rate(e["rate"]),
            "taxcode": "2" if e["vat"] and layout == "ntcs" else "0",
            "amount": f.amount(e["net"]), "tax": f.amount(e["vat"]),
            "text": f.text(e.get("vendor") or e.get("description") or e.get("category"), TEXT_MAX),
        })
    return _render(rows, layout)


def customers(rows: list[dict], s: dict) -> bytes:
    lines = [";".join(CUSTOMER_COLUMNS)]
    for c in rows:
        lines.append(";".join([
            str(c["account"]), f.text(c["name"], 60), f.text(c.get("address"), 60),
            f.text(c.get("postal_code"), 10), f.text(c.get("city"), 60),
            f.text(c.get("country"), 2), f.uid(c.get("vat_id"))]))
    return f.encode(lines)


def _neg(v: Decimal) -> Decimal:
    """-v without a "-0,00"."""
    return -v if v else Decimal(0)
