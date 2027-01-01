"""BMD and RZL exports: settings, person accounts, and the files (migration 115).

The records come from repositories/books.export_records, the same rows the
accountant ZIP lists, so the files cannot drift from its journals or from the
USt-VA. The formats are in services/bmd.py and services/rzl.py.

A customer gets a person account number the first time an export books on it
and keeps it. The numbers are handed out under a per-business lock, so two
downloads at once cannot give one number twice. Every query is scoped to the
business.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Optional

from db import pg
from repositories import books, tax
from services import bmd, rzl
from services import fibu_at as f

AT_ONLY = "BMD- und RZL-Exporte gibt es nur für Unternehmen in Österreich."
NOT_READY = "Der BMD-/RZL-Export ist noch nicht freigeschaltet (Migration 115 fehlt)."


class RangeFull(ValueError):
    pass


_ready = False


async def ready() -> bool:
    """Whether migration 115 is applied; code may be deployed ahead of it."""
    global _ready
    if not _ready:
        _ready = bool(await pg.fetchval(
            "select to_regclass('fibu_settings') is not null "
            "and to_regclass('fibu_customer_accounts') is not null"))
    return _ready


async def settings(pro_id: str) -> tuple[dict, bool]:
    """(settings, whether the business ever saved any)."""
    raw = await pg.fetchval("select settings from fibu_settings where pro_id = $1", pro_id)
    if isinstance(raw, str):
        raw = json.loads(raw)
    return f.normalise(raw), raw is not None


async def save_settings(pro_id: str, data: dict, *, renumber: bool = False) -> dict:
    """Raises ValueError with the reason when an entry cannot be right."""
    s = f.normalise(data)
    reason = f.problems(s)
    if reason:
        raise ValueError(reason)
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        if renumber:
            await con.execute("delete from fibu_customer_accounts where pro_id = $1", pro_id)
        elif s["collective"] and await con.fetchval(
                "select 1 from fibu_customer_accounts where pro_id = $1 and account = $2",
                pro_id, int(s["collective"])):
            raise ValueError("Das Sammelkonto ist schon an einen Kunden vergeben.")
        await con.execute(
            "insert into fibu_settings (pro_id, settings) values ($1, $2::jsonb) "
            "on conflict (pro_id) do update set settings = excluded.settings, updated_at = now()",
            pro_id, json.dumps(s))
    return s


async def account_count(pro_id: str) -> int:
    return int(await pg.fetchval(
        "select count(*) from fibu_customer_accounts where pro_id = $1", pro_id) or 0)


async def _lock(con: Any, pro_id: str) -> None:
    await con.execute("select pg_advisory_xact_lock(hashtextextended('fibu:' || $1, 0))",
                      str(pro_id))


async def customer_accounts(pro_id: str, customer_ids: list[str], s: dict) -> dict[str, int]:
    """customer id -> person account, giving the ones without a number the
    next free ones of the range, in the order the customers were created."""
    ids = sorted({str(c) for c in customer_ids})
    if not ids:
        return {}
    known_sql = ("select customer_id::text as id, account from fibu_customer_accounts "
                 "where pro_id = $1 and customer_id = any($2::uuid[])")
    known = {r["id"]: r["account"] for r in await pg.fetch(known_sql, pro_id, ids)}
    if len(known) == len(ids):
        return known
    start = int(s["customer_start"])
    last = f.range_of(start)[1]
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        known = {r["id"]: r["account"] for r in await con.fetch(known_sql, pro_id, ids)}
        fresh = [r["id"] for r in await con.fetch(
            "select id::text as id from customers where pro_id = $1 and id = any($2::uuid[]) "
            "order by created_at, id", pro_id, ids) if r["id"] not in known]
        top = await con.fetchval(
            "select max(account) from fibu_customer_accounts where pro_id = $1 "
            "and account between $2 and $3", pro_id, start, last)
        number = max(start, (top or 0) + 1)
        new = []
        for cid in fresh:
            if str(number) == s["collective"]:
                number += 1
            if number > last:
                raise RangeFull(
                    f"Der Nummernkreis der Kunden ist voll ({start} bis {last}). Bitte in den "
                    "Einstellungen einen anderen Nummernkreis eintragen.")
            new.append((pro_id, cid, number))
            known[cid] = number
            number += 1
        if new:
            await con.executemany(
                "insert into fibu_customer_accounts (pro_id, customer_id, account) "
                "values ($1, $2, $3)", new)
    return known


async def receipt_numbers(pro_id: str, expenses: list[dict]) -> dict[str, int]:
    """expense id -> its document number, one series per business and year.
    A receipt gets the next free number the first time an export books it and
    keeps it: two quarters never share a number, and a receipt entered late
    moves nobody else's. Nothing before migration 119 (the files then number
    their own lines)."""
    if not expenses or not await pg.fetchval("select to_regclass('fibu_receipt_numbers') is not null"):
        return {}
    ids = sorted({str(e["id"]) for e in expenses})
    out: dict[str, int] = {}
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        known = {(str(r["expense_id"]), r["year"]): r["number"] for r in await con.fetch(
            "select expense_id, year, number from fibu_receipt_numbers "
            "where pro_id = $1 and expense_id = any($2::uuid[])", pro_id, ids)}
        top = {r["year"]: r["n"] for r in await con.fetch(
            "select year, max(number) as n from fibu_receipt_numbers where pro_id = $1 group by year", pro_id)}
        new = []
        for e in expenses:                      # by receipt date, as in the file
            key = (str(e["id"]), e["expense_date"].year)
            if key not in known:
                known[key] = top[key[1]] = top.get(key[1], 0) + 1
                new.append((pro_id, key[0], key[1], known[key]))
            out[key[0]] = known[key]
        if new:
            await con.executemany(
                "insert into fibu_receipt_numbers (pro_id, expense_id, year, number) values ($1, $2, $3, $4)", new)
    return out


async def _customers_of(pro_id: str, invoice_ids: list[str]) -> dict[str, dict]:
    """invoice id -> what the export needs beside the shared records."""
    rows = await pg.fetch(
        """
        select i.id::text as id, i.customer_id::text as customer_id, i.invoice_country,
               i.payment_terms_days, c.name, c.company_name, c.address, c.postal_code,
               c.city, c.country, c.vat_id, i.customer_snapshot ->> 'vat_id' as snapshot_vat_id
          from invoices i
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.pro_id = $1 and i.id = any($2::uuid[])
        """, pro_id, sorted({str(i) for i in invoice_ids}))
    return {r["id"]: dict(r) for r in rows}


async def _input_tax(pro_id: str) -> bool:
    """A Kleinunternehmer reclaims no input tax: expenses are booked gross."""
    return not await pg.fetchval(
        "select is_kleinunternehmer from pro_profiles where id = $1", pro_id)


async def build(pro_id: str, kind: str, start: date, end: date, *,
                records: Optional[dict] = None, s: Optional[dict] = None) -> bytes:
    """One import file for [start, end). Raises f.SettingsMissing,
    f.NotExportable or RangeFull with the reason in German.

    The settings are checked before any customer gets a number, so a refused
    export leaves nothing behind.
    """
    if s is None:
        s, _ = await settings(pro_id)
    fmt = bmd if s["system"] == "bmd" else rzl
    records = records or await books.export_records(pro_id, start, end)
    if kind == "expenses":
        rows, input_tax = records["expenses"], await _input_tax(pro_id)
        fmt.expenses(f.expense_bookings(rows, s, input_tax=input_tax), s)
        numbers = await receipt_numbers(pro_id, rows)
        return fmt.expenses(f.expense_bookings(
            [{**e, "doc_no": numbers.get(str(e["id"]))} for e in rows], s, input_tax=input_tax), s)

    invoices = records["invoices"] if kind in ("invoices", "customers") else []
    payments = records["payments"] if kind in ("payments", "customers") else []
    # A document without any amount (a Schlussrechnung fully covered by its
    # Abschläge) has no booking and gives nobody an account.
    invoices = [i for i in invoices if i["rates"]]
    info = await _customers_of(pro_id, [i["id"] for i in invoices]
                               + [p["invoice_id"] for p in payments])

    def prepared(rows: list[dict], key: str, accounts: Optional[dict]) -> list[dict]:
        out = []
        for r in rows:
            c = info.get(str(r[key])) or {}
            cid = c.get("customer_id")
            out.append({**r, "invoice_country": c.get("invoice_country"),
                        "payment_terms_days": c.get("payment_terms_days"),
                        "customer_vat_id": c.get("vat_id") or c.get("snapshot_vat_id"),
                        "account": (accounts.get(cid) if accounts is not None else 1)
                        if cid else None})
        return out

    if kind == "invoices":
        fmt.invoices(f.invoice_bookings(prepared(invoices, "id", None), s), s)
    elif kind == "payments":
        f.payment_bookings(prepared(payments, "invoice_id", None), s)
    accounts = await customer_accounts(
        pro_id, [c["customer_id"] for c in info.values() if c["customer_id"]], s)
    if s["system"] == "rzl":
        f.check_rzl_accounts(sorted(set(accounts.values())))

    if kind == "invoices":
        return fmt.invoices(f.invoice_bookings(prepared(invoices, "id", accounts), s), s)
    if kind == "payments":
        return fmt.payments(f.payment_bookings(prepared(payments, "invoice_id", accounts), s), s)
    people = {accounts[c["customer_id"]]: {
        **c, "account": accounts[c["customer_id"]],
        "name": c["company_name"] or c["name"]}
        for c in info.values() if c["customer_id"] in accounts}
    return fmt.customers([people[a] for a in sorted(people)], s)


async def build_all(pro_id: str, start: date, end: date, period: str, *,
                    records: Optional[dict] = None) -> tuple[dict[str, bytes], list[str]]:
    """({file name: bytes}, what is missing and why) for the accountant ZIP.
    Nothing at all for a business outside Austria or one that never set the
    export up: then the ZIP is as it was."""
    if await tax.pro_country(pro_id) != "AT" or not await ready():
        return {}, []
    s, saved = await settings(pro_id)
    if not saved:
        return {}, []
    records = records or await books.export_records(pro_id, start, end)
    files, notes = {}, []
    for kind in f.KINDS:
        name = f.file_name(s, kind, period)
        try:
            files[name] = await build(pro_id, kind, start, end, records=records, s=s)
        except (f.SettingsMissing, f.NotExportable, RangeFull) as exc:
            notes.append(f"{name}: {exc}")
    return files, notes


async def form(pro_id: str, year: int) -> dict:
    """What the settings form shows: the saved values, and which entries the
    year's records need, with the default where there is one."""
    start, end = date(year, 1, 1), date(year + 1, 1, 1)
    s, saved = await settings(pro_id)
    r = await books.export_records(pro_id, start, end)
    booked = {x["treatment"] or "standard" for i in r["invoices"] for x in i["rates"]}
    spent = {e["category"] or "Sonstige" for e in r["expenses"]}
    methods = {x.get("method") for x in r["payments"]} \
        | {x.get("payment_method") for x in r["expenses"]}
    loose = await pg.fetchval(
        "select exists (select 1 from invoices where pro_id = $1 and customer_id is null "
        "and status <> 'draft' and issue_date >= $2 and issue_date < $3)", pro_id, start, end)
    return {
        "settings": s, "saved": saved, "customer_accounts": await account_count(pro_id),
        "treatments": [
            {"key": t, "label": f.TREATMENT_LABELS[t], "bmd_default": f.BMD_CODES.get(t),
             # "%" = the percentage itself is RZL's key
             "rzl_default": ((f.RZL_CODES[t][0] or "%") if t in f.RZL_CODES else None),
             "rzl_special_default": f.RZL_CODES[t][1] if t in f.RZL_CODES else "0"}
            for t in f.TREATMENTS if t in booked or t in s["revenue"]],
        "categories": sorted(spent | set(s["expense"]), key=lambda c: (
            tax.EXPENSE_CATEGORIES.index(c) if c in tax.EXPENSE_CATEGORIES else 99, c)),
        "needs": {"collective": bool(loose), "cash": "cash" in methods,
                  "bank": bool(methods - {"cash"})},
        "symbol_defaults": f.SYMBOLS,
    }
