"""Tenant checks for ids that arrive from the client.

Every route scopes the row it is asked about by `pro_id`, but a row can also
carry ids of *other* rows — a job's customer, an expense's job, a quote line
an invoice line came from. Those were written as given, so a pro who knew
another business's customer id (the portal payload used to hand it out)
could attach that customer to their own job and read the whole record back.

One place, so every write path asks the same question the same way.
"""
from __future__ import annotations

import uuid
from typing import Iterable, Optional

from db import pg


def _uuids(values: Iterable) -> list[str]:
    """Parse before asking: a malformed id is simply not found, rather than a
    driver error surfacing as a 500."""
    try:
        return [str(uuid.UUID(str(v))) for v in values]
    except ValueError:
        raise NotOwned("Not found") from None


class NotOwned(LookupError):
    """An id that is not this business's.

    A LookupError, so callers answer it with the same 404 a nonexistent id
    gets: probing cannot tell "not yours" from "not there".
    """


# table → (label, extra condition). Soft-deleted customers and jobs are
# refused too: a new link to a deleted record is a link nobody can see.
_TABLES = {
    "customer_id": ("customers", "Customer", "and deleted_at is null"),
    "job_id": ("jobs", "Job", "and deleted_at is null"),
    "recurring_contract_id": ("recurring_contracts", "Contract", ""),
    "quote_id": ("quotes", "Quote", ""),
    "invoice_id": ("invoices", "Invoice", ""),
}


async def require(pro_id: str, **ids: Optional[str]) -> None:
    """Raise NotOwned unless every non-empty id belongs to `pro_id`."""
    for field, value in ids.items():
        if not value:
            continue
        table, label, extra = _TABLES[field]
        try:
            (value,) = _uuids([value])
        except NotOwned:
            raise NotOwned(f"{label} not found") from None
        if not await pg.fetchval(
                f"select 1 from {table} where id = $1::uuid and pro_id = $2 {extra}",
                value, pro_id):
            raise NotOwned(f"{label} not found")


def changed(current: Optional[dict], **ids: Optional[str]) -> dict:
    """The ids an update actually changes. Editing a row resends the links it
    already has, and one of those may since have been soft-deleted (an
    expense on a deleted job): re-checking it refused the whole edit, while a
    link that stays as it was grants nothing new."""
    cur = current or {}
    return {k: v for k, v in ids.items()
            if v and str(v) != str(cur.get(k) or "")}


async def require_line_sources(pro_id: str, lines: list[dict]) -> None:
    """Invoice lines may point back at the quote line or Nachtrag they came
    from. Those pointers must be this business's too, or a pro could pin a
    competitor's change order as "invoiced" in the erasure bookkeeping."""
    ql = set(_uuids(l["source_quote_line_id"] for l in lines if l.get("source_quote_line_id")))
    co = set(_uuids(l["source_change_order_id"] for l in lines if l.get("source_change_order_id")))
    if ql:
        n = await pg.fetchval(
            "select count(*) from quote_lines l join quotes q on q.id = l.quote_id "
            "where l.id = any($1::uuid[]) and q.pro_id = $2", list(ql), pro_id)
        if int(n or 0) != len(ql):
            raise NotOwned("Quote line not found")
    if co:
        n = await pg.fetchval(
            "select count(*) from change_orders c join jobs j on j.id = c.job_id "
            "where c.id = any($1::uuid[]) and j.pro_id = $2", list(co), pro_id)
        if int(n or 0) != len(co):
            raise NotOwned("Change order not found")


def storage_ref_owned(pro_id: str, ref: Optional[str],
                      buckets: Optional[Iterable[str]] = None) -> bool:
    """Storage keys always begin with the owning pro's id (see
    services.storage.build_key), so ownership is a prefix check — made on the
    normalised key, so "../", "./", "//" or an encoded dot cannot walk out of
    the prefix the check looked at. The same rule GET /api/uploads/signed
    applies before signing a URL."""
    if not ref:
        return True
    from services import storage
    try:
        storage.normalize_ref(ref, pro_id=pro_id, buckets=buckets)
    except storage.InvalidRef:
        return False
    return True


def require_storage_ref(pro_id: str, ref: Optional[str],
                        buckets: Optional[Iterable[str]] = None) -> None:
    if not storage_ref_owned(pro_id, ref, buckets):
        raise NotOwned("File not found")


async def require_stored_file(pro_id: str, ref: Optional[str],
                              buckets: Optional[Iterable[str]] = None) -> None:
    """require_storage_ref, plus: the object must actually be in storage when
    that can be checked. A row pointing at nothing is a receipt that is gone
    at the tax audit, or a portal photo that renders broken."""
    require_storage_ref(pro_id, ref, buckets)
    if not ref:
        return
    from services import storage
    if await storage.exists(*storage.normalize_ref(ref)) is False:
        raise NotOwned("File not found")
