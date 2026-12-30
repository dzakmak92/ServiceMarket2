"""The archived copy of an issued invoice, and its audit trail.

GoBD asks two things this app could not show: that the document a customer
received can be reproduced unchanged, and that changes to bookkeeping records
are traceable. Every PDF download re-rendered the invoice with the current
code, and audit_log held only registration consents.

Here an issued invoice's PDF (and each e-invoice XML) is rendered once,
hashed with SHA-256 and stored in invoice_documents (migration 056) — the
bytes in Supabase Storage when it is configured, otherwise in the row — and
every later download serves that copy. Invoices issued before this existed
are archived on their first download and marked `backfilled`, because that
copy was not made at the moment of issue.

Archiving never fails an issue: the invoice is already committed and
numbered when this runs. A failure is logged and written to audit_log, and
the next download tries again.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from typing import Any, Awaitable, Callable, Optional

from db import pg
from services import storage

logger = logging.getLogger(__name__)

MEDIA_TYPES = {"pdf": "application/pdf", "xrechnung": "application/xml",
               "cii": "application/xml", "ebinterface": "application/xml"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def audit(con: Any, *, pro_id: Optional[str], user_id: Optional[str],
                entity_id: Optional[str], action: str, detail: dict,
                entity: str = "invoice") -> None:
    """One audit_log row. `con` is a connection inside the caller's
    transaction, so the record commits or rolls back with the change it
    describes; pg itself works too, for actions outside one."""
    await con.execute(
        "insert into audit_log (pro_id, user_id, entity, entity_id, action, detail) "
        "values ($1, $2, $3, $4, $5, $6::jsonb)",
        pro_id, user_id, entity, entity_id, action, json.dumps(detail, default=str))


async def stored(invoice_id: str, kind: str = "pdf") -> Optional[dict]:
    """The archived document row, without its bytes; None when there is none
    or when migration 056 has not been applied yet."""
    try:
        return await pg.fetchrow(
            "select id, invoice_id, kind, sha256, size_bytes, storage_ref, backfilled, "
            "created_at from invoice_documents where invoice_id = $1 and kind = $2",
            invoice_id, kind)
    except Exception as exc:  # noqa: BLE001 - an unmigrated table must not 500 a download
        logger.warning("invoice archive unavailable: %s", exc)
        return None


async def _bytes_of(row: dict) -> bytes:
    if row.get("storage_ref"):
        return await storage.download(*storage.parse_ref(row["storage_ref"]))
    return bytes(await pg.fetchval(
        "select content from invoice_documents where id = $1", row["id"]))


async def archive(inv: dict, kind: str, render: Callable[[], Awaitable[bytes]], *,
                  user_id: Optional[str] = None, backfilled: bool = False) -> tuple[bytes, Optional[dict]]:
    """Render, hash and store; returns the bytes and the archive row.

    Only for issued invoices. When another request archived the same
    document first, its copy wins and is what comes back.
    """
    data = await render()
    digest = sha256(data)
    pro_id = str(inv["pro_id"])
    invoice_id = str(inv["id"])
    ref = None
    if kind == "pdf" and storage.is_configured():
        name = (inv.get("invoice_number") or invoice_id).replace("/", "-")
        key = f"{pro_id}/invoices/{name}-{digest[:12]}.pdf"
        try:
            ref = await storage.upload(storage.BUCKET_DOCUMENTS, key, data,
                                       content_type="application/pdf", upsert=True)
        except Exception as exc:  # noqa: BLE001 - fall back to the row
            logger.warning("invoice %s: storage upload failed, keeping the PDF in the "
                           "database: %s", inv.get("invoice_number"), exc)
    try:
        async with pg.transaction() as con:
            row = await con.fetchrow(
                """
                insert into invoice_documents (invoice_id, pro_id, kind, sha256,
                  size_bytes, storage_ref, content, backfilled)
                values ($1, $2, $3, $4, $5, $6, $7, $8)
                on conflict (invoice_id, kind) do nothing
                returning id, invoice_id, kind, sha256, size_bytes, storage_ref,
                          backfilled, created_at
                """, invoice_id, pro_id, kind, digest, len(data), ref,
                None if ref else data, backfilled)
            if not row:
                # Lost a race: the first copy is the archived one.
                existing = await con.fetchrow(
                    "select id, invoice_id, kind, sha256, size_bytes, storage_ref, "
                    "backfilled, created_at from invoice_documents "
                    "where invoice_id = $1 and kind = $2", invoice_id, kind)
                return await _bytes_of(dict(existing)), existing
            if kind == "pdf" and ref:
                # pdf_ref is in the immutability trigger's mutable set, and
                # the erasure code keeps whatever it points at.
                await con.execute("update invoices set pdf_ref = $2 where id = $1",
                                  invoice_id, ref)
            await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                        action=f"{kind}_archived",
                        detail={"invoice_number": inv.get("invoice_number"),
                                "sha256": digest, "size": len(data),
                                "location": "storage" if ref else "database",
                                "backfilled": backfilled})
    except Exception as exc:  # noqa: BLE001
        logger.exception("invoice %s: archiving the %s failed", inv.get("invoice_number"), kind)
        try:
            await audit(pg, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                        action="archive_failed",
                        detail={"kind": kind, "error": str(exc)[:300]})
        except Exception:  # noqa: BLE001
            pass
        return data, None
    return data, row


async def archive_at_issue(inv: dict, *, user_id: Optional[str] = None) -> None:
    """Archive the PDF right after issue or Storno. The invoice is committed
    and numbered by now, so nothing here may turn that into an error
    response: archive() already absorbs a failed write, and this absorbs a
    failed render too. The first download retries (and marks it backfilled)."""
    try:
        await archive(inv, "pdf", pdf_renderer(inv), user_id=user_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("invoice %s: rendering the PDF to archive failed",
                         inv.get("invoice_number"))
        try:
            await audit(pg, pro_id=str(inv["pro_id"]), user_id=user_id,
                        entity_id=str(inv["id"]), action="archive_failed",
                        detail={"kind": "pdf", "error": str(exc)[:300]})
        except Exception:  # noqa: BLE001
            pass


async def document(inv: dict, kind: str, render: Callable[[], Awaitable[bytes]], *,
                   user_id: Optional[str] = None) -> tuple[bytes, Optional[dict]]:
    """What a download serves: the archived copy of an issued invoice,
    archiving it now if it has none; a fresh render for a draft."""
    if inv.get("status") == "draft":
        return await render(), None
    row = await stored(str(inv["id"]), kind)
    if row:
        data = await _bytes_of(dict(row))
        if sha256(data) != row["sha256"]:
            # Served anyway — the customer still needs the invoice — but
            # loudly: an archive that no longer matches its hash is exactly
            # what an auditor asks about.
            logger.error("invoice %s: archived %s does not match its SHA-256",
                         inv.get("invoice_number"), kind)
            try:
                await audit(pg, pro_id=str(inv["pro_id"]), user_id=user_id,
                            entity_id=str(inv["id"]), action="archive_hash_mismatch",
                            detail={"kind": kind, "expected": row["sha256"]})
            except Exception:  # noqa: BLE001
                pass
        return data, row
    return await archive(inv, kind, render, user_id=user_id, backfilled=True)


async def logo_ref(inv: dict) -> Optional[str]:
    """Which logo the invoice carries. An issued invoice keeps the business
    as it was at issue (its pro_snapshot, which holds logo_file_id); a draft
    has no snapshot yet and shows the current logo. Never raises."""
    snap = inv.get("pro_snapshot")
    if isinstance(snap, str):
        try:
            snap = json.loads(snap or "{}")
        except ValueError:
            snap = {}
    if isinstance(snap, dict) and snap:
        ref = snap.get("logo_file_id")
        return ref if ref and ref != "None" else None
    try:
        return await pg.fetchval("select logo_file_id from pro_profiles where id = $1",
                                 str(inv["pro_id"]))
    except Exception:  # noqa: BLE001 — no logo is better than no invoice
        return None


def pdf_renderer(inv: dict) -> Callable[[], Awaitable[bytes]]:
    """The invoice PDF, off the event loop: rendering is CPU-bound."""
    from services import pdf_logo
    from services.invoice_pdf import render_invoice_pdf

    async def _render() -> bytes:
        ref = await logo_ref(inv)
        logo = await pdf_logo.load(ref)
        if ref and logo is None and inv.get("status") != "draft":
            # An issued invoice is rendered once, to be archived, so a logo
            # that could not be read now is missing from its copy for good.
            # Logged and audited, so support can say why.
            logger.warning("invoice %s: archived without its logo (%s could not be read)",
                           inv.get("invoice_number"), ref)
            try:
                await audit(pg, pro_id=str(inv["pro_id"]), user_id=None,
                            entity_id=str(inv["id"]), action="archived_without_logo",
                            detail={"invoice_number": inv.get("invoice_number"), "logo": ref})
            except Exception:  # noqa: BLE001
                pass
        return await asyncio.to_thread(render_invoice_pdf, inv, logo)
    return _render


def headers(row: Optional[dict]) -> dict:
    """Response headers that say which copy this is."""
    if not row:
        return {}
    return {"X-Archive-SHA256": row["sha256"],
            "X-Archive-Created": str(row["created_at"]),
            "X-Archive-Backfilled": "1" if row["backfilled"] else "0"}
