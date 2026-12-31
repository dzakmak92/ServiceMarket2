"""The format of a business's NEW invoice numbers (migration 107).

The number itself is still drawn by the database when an invoice leaves
draft (`invoices_assign_number` -> `next_invoice_number`), from a counter row
locked by the issuing transaction: gap-free, unique per business, and an
issued invoice is never renumbered. This module only reads and writes the
three settings and asks the database's own formatter for the preview, so
the preview and the issued number cannot disagree.

    prefix  null = 'RG-' (the format before 107), '' = none
    yearly  True: prefix + YYYY + '-' + n, counter per calendar year
            False: prefix + n, one counter that never restarts
    digits  3..8, n zero-padded to it (never cut)
"""
from __future__ import annotations

import re
from typing import Optional

from db import pg

DEFAULT_PREFIX = "RG-"
PREFIX_RE = re.compile(r"^[A-Za-z0-9/_.-]{0,12}$")
MIN_DIGITS, MAX_DIGITS = 3, 8


def problem(prefix: Optional[str], digits: int) -> Optional[str]:
    """German message for a format the database would refuse, else None."""
    p = prefix if prefix is not None else DEFAULT_PREFIX
    if not PREFIX_RE.match(p):
        return ("Das Präfix darf höchstens 12 Zeichen haben: Buchstaben, Ziffern "
                "und - / _ . (keine Leerzeichen).")
    if p and p[-1].isdigit():
        return ("Das Präfix darf nicht mit einer Ziffer enden, sonst läuft es mit der "
                "laufenden Nummer zusammen. Zum Beispiel „RE-“ statt „RE1“.")
    if not (MIN_DIGITS <= int(digits) <= MAX_DIGITS):
        return f"Die Stellenzahl muss zwischen {MIN_DIGITS} und {MAX_DIGITS} liegen."
    return None


def normalise_prefix(prefix: Optional[str]) -> Optional[str]:
    """Stored form: None for the default 'RG-' so the original format stays
    'unchanged' in the data, the text otherwise (trimmed)."""
    if prefix is None:
        return None
    p = prefix.strip()
    return None if p == DEFAULT_PREFIX else p


async def settings(pro_id: str) -> dict:
    row = await pg.fetchrow(
        "select invoice_number_prefix as prefix, invoice_number_yearly as yearly, "
        "invoice_number_digits as digits, "
        "coalesce(nullif(invoice_country, ''), nullif(business_country, ''), 'AT') as country "
        "from pro_profiles where id = $1", pro_id) or {}
    return {"prefix": row.get("prefix") if row.get("prefix") is not None else DEFAULT_PREFIX,
            "yearly": True if row.get("yearly") is None else bool(row["yearly"]),
            "digits": int(row.get("digits") or 4),
            "country": row.get("country") or "AT"}


async def next_number(pro_id: str, prefix: Optional[str], yearly: bool, digits: int,
                      year: int) -> str:
    """The number the next issued invoice would get with these settings,
    without drawing it (the counter is only read)."""
    counter_year = year if yearly else 0
    current = await pg.fetchval(
        "select value from number_counters where pro_id = $1 and kind = 'invoice' and year = $2",
        pro_id, counter_year) or 0
    return await pg.fetchval(
        "select format_invoice_number($1, $2, $3, $4, $5)",
        prefix if prefix is not None else DEFAULT_PREFIX, yearly, digits, year, int(current) + 1)


async def last_issued(pro_id: str) -> Optional[dict]:
    """The invoice that most recently drew a number. A draft made earlier
    and issued later has the higher number, so the draft's created_at says
    nothing: the order is the issue date (the number's year comes from it),
    then the counter value at the end of the number, then created_at."""
    row = await pg.fetchrow(
        "select invoice_number, issue_date from invoices where pro_id = $1 "
        "and invoice_number is not null "
        "order by issue_date desc nulls last, "
        "nullif(substring(invoice_number from '([0-9]+)$'), '')::numeric desc nulls last, "
        "created_at desc limit 1",
        pro_id)
    if not row:
        return None
    return {"number": row["invoice_number"],
            "issue_date": row["issue_date"].isoformat() if row.get("issue_date") else None}


async def taken(pro_id: str, number: str) -> bool:
    return bool(await pg.fetchval(
        "select 1 from invoices where pro_id = $1 and invoice_number = $2", pro_id, number))


async def save(pro_id: str, prefix: Optional[str], yearly: bool, digits: int) -> None:
    await pg.execute(
        "update pro_profiles set invoice_number_prefix = $2, invoice_number_yearly = $3, "
        "invoice_number_digits = $4 where id = $1",
        pro_id, normalise_prefix(prefix), yearly, digits)
