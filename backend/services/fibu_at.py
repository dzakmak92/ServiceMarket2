"""Shared part of the BMD and RZL exports (services/bmd.py, services/rzl.py).

Settings, the bookings both formats are written from, and the text rules.
Nothing here touches a database, so it can be tested on its own.

The amounts are the ones the accountant ZIP and the USt-VA use
(repositories/books.export_records): net and VAT per document and tax rate,
after the document discount, a Schlussrechnung net of its Abschläge, a
Storno negative. So each file adds up to those figures to the cent.

What only the tax adviser can know is a setting: account numbers, the
customers' number range, the tax codes. A tax code has a default only where
the vendor's documentation names one for exactly that case; otherwise the
export says which entry is missing instead of guessing. The wording of every
message is German, as in the DATEV export.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Optional

from services import datev

SYSTEMS = ("bmd", "rzl")
LAYOUTS = ("ntcs", "pr08")
KINDS = ("customers", "invoices", "payments", "expenses")

# File names in the order the adviser imports them.
FILE_NAMES = {"customers": "Personenkonten", "invoices": "Ausgangsrechnungen",
              "payments": "Zahlungen", "expenses": "Ausgaben"}
SYSTEM_NAMES = {"bmd": "BMD", "rzl": "RZL"}

TREATMENTS = ("standard", "reduced", "reduced_alt", "reverse_charge_13b",
              "kleinunternehmer", "intra_eu", "export", "zero")
TREATMENT_LABELS = {
    "standard": "Erlöse 20 % USt",
    "reduced": "Erlöse 10 % USt",
    "reduced_alt": "Erlöse 13 % USt",
    "reverse_charge_13b": "Bauleistungen, Übergang der Steuerschuld (§ 19 Abs. 1a UStG)",
    "kleinunternehmer": "Kleinunternehmer ohne USt",
    "intra_eu": "Leistungen an Unternehmen in der EU",
    "export": "Ausfuhr und Drittland",
    "zero": "Erlöse 0 % USt",
}

# BMD Steuercode per treatment. Source: BMD's own field description PR08 /
# PR08A (see services/bmd.py): 03 Soll-Umsatzsteuer "= normale Umsatzsteuer",
# 17 "Steuerfreie Bauleistung (Erlös)". It names no code for a
# Kleinunternehmer, for services to EU businesses, for exports or for other
# 0 % turnover: no default.
BMD_CODES = {"standard": "3", "reduced": "3", "reduced_alt": "3",
             "reverse_charge_13b": "17"}

# RZL (USt-Schlüssel, Sondercode) per treatment, from RZL's own manual (see
# services/rzl.py). None = the percentage is the key. For EU business
# customers the manual has two keys, 2 for goods and 3 for services, and an
# invoice here does not say which it was: no default. Nor for "0 %".
RZL_CODES: dict[str, tuple[Optional[str], str]] = {
    "standard": (None, "0"), "reduced": (None, "0"), "reduced_alt": (None, "0"),
    "reverse_charge_13b": ("1", "14"),
    "kleinunternehmer": ("1", "22"),
    "export": ("1", "0"),
}

# Belegsymbol / Belegkreis. AR is in both vendors' documentation, BA in
# RZL's examples; the rest are proposals the adviser can change.
SYMBOLS = {"bmd": {"invoices": "AR", "bank": "BK", "cash": "KA"},
           "rzl": {"invoices": "AR", "bank": "BA", "cash": "KA"}}

DEFAULTS: dict[str, Any] = {
    "system": "bmd", "layout": "ntcs", "customer_start": "20000",
    "collective": "", "bank": "", "cash": "",
    "revenue": {}, "expense": {}, "bmd_codes": {}, "rzl_keys": {},
    "rzl_special": {}, "symbols": {},
}
_MAPS = ("revenue", "expense", "bmd_codes", "rzl_keys", "rzl_special", "symbols")


class SettingsMissing(ValueError):
    """The period has bookings the settings cannot place. The message lists
    every missing entry at once, so the form is filled in one go."""

    def __init__(self, missing: list[str]):
        self.missing = list(dict.fromkeys(missing))
        super().__init__("Für den Export fehlen Angaben in den Einstellungen: "
                         + "; ".join(self.missing) + ".")


class NotExportable(ValueError):
    """Bookings the format cannot carry; the message says which and why."""


# ── settings ────────────────────────────────────────────────────────────

def normalise(raw: Optional[dict]) -> dict:
    raw = raw or {}
    s = {k: (str(raw[k]).strip() if raw.get(k) is not None else v)
         for k, v in DEFAULTS.items() if k not in _MAPS}
    if s["system"] not in SYSTEMS:
        s["system"] = DEFAULTS["system"]
    if s["layout"] not in LAYOUTS:
        s["layout"] = DEFAULTS["layout"]
    s["customer_start"] = s["customer_start"] or DEFAULTS["customer_start"]
    for k in _MAPS:
        s[k] = {str(a): str(b).strip() for a, b in (raw.get(k) or {}).items()
                if b is not None and str(b).strip()}
    return s


def problems(s: dict) -> Optional[str]:
    """Why these settings cannot be saved, or None."""
    known = {"revenue": set(TREATMENTS), "bmd_codes": set(TREATMENTS),
             "rzl_keys": set(TREATMENTS), "rzl_special": set(TREATMENTS),
             "symbols": {"invoices", "bank", "cash"}}
    for k, allowed in known.items():
        extra = [x for x in s[k] if x not in allowed]
        if extra:
            return f"Unbekannter Eintrag: {', '.join(extra)}"
    accounts = [s["bank"], s["cash"], s["collective"], s["customer_start"],
                *s["revenue"].values(), *s["expense"].values()]
    if any(a and not re.fullmatch(r"[1-9]\d{0,8}", a) for a in accounts):
        return "Konten bestehen nur aus Ziffern (höchstens 9) und beginnen nicht mit 0."
    codes = [*s["bmd_codes"].values(), *s["rzl_keys"].values(), *s["rzl_special"].values()]
    if any(not re.fullmatch(r"\d{1,2}", c) for c in codes):
        return "Steuercodes bestehen aus ein oder zwei Ziffern."
    if any(not re.fullmatch(r"[A-Za-z0-9]{1,2}", v) for v in s["symbols"].values()):
        return "Belegsymbole haben ein oder zwei Buchstaben oder Ziffern."
    # BMD: "Je Steuer-Prozentsatz müssen getrennte Erlöskonten verwendet
    # werden"; RZL: the key has to be allowed on the account.
    by_account: dict[str, set] = {}
    for t, a in s["revenue"].items():
        by_account.setdefault(a, set()).add(
            t if t in ("standard", "reduced", "reduced_alt") else "0 %")
    double = [a for a, rates in by_account.items() if len(rates) > 1]
    if double:
        return (f"Konto {', '.join(double)} steht bei mehreren Steuersätzen. "
                "Je Steuersatz ist ein eigenes Erlöskonto nötig.")
    if s["system"] == "rzl":
        if rzl_kind(s["customer_start"]) is None:
            return ("Der Nummernkreis der Kunden muss bei RZL 5- oder 6-stellig sein und "
                    "mit 2, 4, 6 oder 8 beginnen (Debitoren laut RZL-Handbuch).")
        if s["collective"] and rzl_kind(s["collective"]) is None:
            return ("Das Sammelkonto muss bei RZL ein Debitorenkonto sein: 5- oder "
                    "6-stellig, beginnend mit 2, 4, 6 oder 8.")
    start = int(s["customer_start"])
    if s["collective"] and range_of(start)[0] <= int(s["collective"]) <= range_of(start)[1] \
            and int(s["collective"]) >= start:
        return ("Das Sammelkonto liegt im Nummernkreis der Kunden. Bitte ein Konto "
                "davor wählen oder den Nummernkreis später beginnen lassen.")
    return None


def range_of(start: int) -> tuple[int, int]:
    """The numbers a customer range may use: same length, same first digit.
    20000 -> 20000..29999. That is how the Austrian chart of accounts (and
    RZL's table of Kontenarten) separates customers from suppliers."""
    unit = 10 ** (len(str(start)) - 1)
    first = start // unit
    return first * unit, (first + 1) * unit - 1


def rzl_kind(account: Any) -> Optional[int]:
    """RZL's Kontenart of a customer account, from the manual's table:
    Debitor I 2xxxx/2xxxxx = 5, II 4 = 6, III 6 = 9, IV 8 = 10."""
    a = str(account)
    return {"2": 5, "4": 6, "6": 9, "8": 10}.get(a[:1]) if len(a) in (5, 6) else None


def check_rzl_accounts(accounts: Iterable[Any]) -> None:
    """RZL books on a customer only under a number its table has for customers
    (numbers given out before the business switched from BMD may not fit)."""
    bad = [str(a) for a in accounts if rzl_kind(a) is None]
    if bad:
        raise NotExportable(
            f"Kundenkonto {', '.join(bad[:5])} ist laut RZL-Handbuch kein Debitorenkonto. "
            "Bitte in den Einstellungen den Nummernkreis ändern und die Kunden neu nummerieren.")


def symbol(s: dict, what: str) -> str:
    return s["symbols"].get(what) or SYMBOLS[s["system"]][what]


def bmd_code(s: dict, treatment: str) -> Optional[str]:
    return s["bmd_codes"].get(treatment) or BMD_CODES.get(treatment)


def rzl_code(s: dict, treatment: str) -> Optional[tuple[Optional[str], str]]:
    """(USt-Schlüssel or None for "the percentage", Sondercode); None when
    the adviser has to say."""
    base = RZL_CODES.get(treatment)
    key = s["rzl_keys"].get(treatment) or (base[0] if base else None)
    if base is None and key is None:
        return None
    return key, s["rzl_special"].get(treatment) or (base[1] if base else "0")


# ── text and numbers ────────────────────────────────────────────────────

def text(v: Any, limit: int) -> str:
    """Free text for an import file. Neither format documents a way to quote
    a field, so the separator, quotes and line breaks are replaced. A leading
    = + - @ is dropped rather than given the apostrophe the other CSVs use
    (services/csv_safe): the apostrophe would end up in the adviser's books,
    and without it a spreadsheet would run the cell as a formula."""
    s = datev._cp1252_safe(str(v or ""))
    s = s.replace(";", ",").replace('"', "'")
    s = " ".join("".join(ch if ch.isprintable() else " " for ch in s).split())
    return s.lstrip("=+-@' ")[:limit].strip()


def amount(v: Decimal) -> str:
    return f"{v:.2f}".replace(".", ",")


def rate(v: Any) -> str:
    """20.00 -> "20", 4.90 -> "4,9"."""
    d = Decimal(str(v or 0)).normalize()
    return f"{d:f}".replace(".", ",")


def digits(number: Any, limit: int) -> str:
    """The digits of an invoice number, for fields that take only numbers:
    RG-2026-0001 -> 20260001. Longer than the field: its last digits, which
    are the ones that differ. The full number is in the text as well."""
    d = "".join(ch for ch in str(number or "") if ch.isdigit() and ch.isascii())
    return d[-limit:].lstrip("0") or "1"


def uid(v: Any) -> str:
    return "".join(ch for ch in str(v or "").upper() if ch.isalnum() and ch.isascii())[:14]


# ── bookings, the same for both systems ─────────────────────────────────

def _d(v: Any) -> Decimal:
    return Decimal(str(v if v is not None else 0))


DOC_WORD = {"storno": "Storno", "abschlag": "Abschlag", "schluss": "Schlussrechnung"}


def invoice_bookings(invoices: Iterable[dict], s: dict) -> list[dict]:
    """One entry per document with its parts per tax rate. `account` is the
    customer's person account (repositories/fibu_at.py), None without one."""
    out: list[dict] = []
    missing: list[str] = []
    foreign: list[str] = []
    for inv in invoices:
        parts = []
        for r in inv["rates"]:
            t = r["treatment"] or "standard"
            net, vat = _d(r["net"]), _d(r["vat"])
            if (inv.get("invoice_country") or "AT").upper() != "AT":
                foreign.append(inv["invoice_number"])
                continue
            if t not in s["revenue"]:
                missing.append(f"Erlöskonto für „{TREATMENT_LABELS.get(t, t)}“")
            if s["system"] == "bmd" and bmd_code(s, t) is None:
                missing.append(f"BMD-Steuercode für „{TREATMENT_LABELS.get(t, t)}“")
            if s["system"] == "rzl" and rzl_code(s, t) is None:
                missing.append(f"RZL-USt-Schlüssel für „{TREATMENT_LABELS.get(t, t)}“")
            parts.append({"treatment": t, "rate": _d(r["vat_rate"]), "net": net, "vat": vat,
                          "account": s["revenue"].get(t, "")})
        if not parts:
            continue
        account = str(inv.get("account") or s["collective"])
        if not account:
            missing.append("Sammelkonto für Rechnungen ohne Kunden")
        out.append({**inv, "account": account, "parts": parts,
                    "gross": sum((p["net"] + p["vat"] for p in parts), Decimal(0))})
    if foreign:
        raise NotExportable(
            "Diese Rechnungen sind mit deutscher Umsatzsteuer ausgestellt und passen nicht "
            f"in einen österreichischen Buchungsimport: {', '.join(dict.fromkeys(foreign))}.")
    if missing:
        raise SettingsMissing(missing)
    return out


def money_account(s: dict, method: Optional[str], missing: list[str]) -> tuple[str, str]:
    """(account, Belegsymbol): cash goes to the cash account, everything else
    to the bank account."""
    what = "cash" if method == "cash" else "bank"
    if not s[what]:
        missing.append("Kassakonto" if what == "cash" else "Bankkonto")
    return s[what], symbol(s, what)


def payment_bookings(payments: Iterable[dict], s: dict) -> list[dict]:
    out, missing = [], []
    for p in payments:
        money, sym = money_account(s, p.get("method"), missing)
        account = str(p.get("account") or s["collective"])
        if not account:
            missing.append("Sammelkonto für Rechnungen ohne Kunden")
        out.append({**p, "money": money, "symbol": sym, "account": account})
    if missing:
        raise SettingsMissing(missing)
    return out


def expense_bookings(expenses: Iterable[dict], s: dict, *, input_tax: bool) -> list[dict]:
    """Expenses as paid on their receipt date, the way the EÜR counts them.
    VAT is booked only where it can be reclaimed; otherwise the gross amount
    is the expense. The supplier has no account of its own: the app keeps
    only a name on the receipt.

    `doc_no` is the receipt's own number (repositories/fibu_at.receipt_numbers),
    the same in every file; without it the place in this one."""
    out, missing = [], []
    for n, e in enumerate(expenses, 1):
        money, sym = money_account(s, e.get("payment_method"), missing)
        category = e.get("category") or "Sonstige"
        if category not in s["expense"]:
            missing.append(f"Aufwandskonto für „{category}“")
        gross = _d(e["gross_amount"])
        vat = _d(e["vat_amount"]) if input_tax and e.get("vat_deductible") else Decimal(0)
        if not gross:
            continue
        out.append({**e, "n": e.get("doc_no") or n, "money": money, "symbol": sym,
                    "account": s["expense"].get(category, ""),
                    "gross": gross, "vat": vat, "net": gross - vat,
                    "rate": _d(e["vat_rate"]) if vat else Decimal(0)})
    if missing:
        raise SettingsMissing(missing)
    return out


def invoice_text(b: dict) -> str:
    """The number comes first: BMD's text field holds 18 characters."""
    word = DOC_WORD.get(b.get("type") or "", "")
    if b.get("type") == "storno" and b.get("storno_of_number"):
        word = f"Storno zu {b['storno_of_number']}"
    return " ".join(x for x in (b["invoice_number"], word, b.get("customer")) if x)


def file_name(s: dict, kind: str, period: str) -> str:
    return f"{SYSTEM_NAMES[s['system']]}_{FILE_NAMES[kind]}_{period}.csv"


def ddmmyyyy(d: date) -> str:
    return d.strftime("%d%m%Y")


def encode(lines: Iterable[str]) -> bytes:
    """Windows-1252 without a byte order mark, CRLF line ends."""
    return ("\r\n".join(lines) + "\r\n").encode("cp1252", "replace")
