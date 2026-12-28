"""What a customer may decide on their link, and the evidence of each decision.

Two jobs. The first is refusing decisions the job's state does not allow: a
quote on a cancelled job, an Abnahme on work that never started, an offer
past its validity date. The second is recording, for every decision that is
allowed, the typed name, the time, the address and browser it came from and a
hash of the document as it stood — see migration 045.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
from datetime import date
from typing import Any, Optional

logger = logging.getLogger(__name__)

# A cancelled or closed job is over: nothing on its link may still bind
# anyone, and a quote accepted there would revive work the pro called off.
CLOSED_JOB = ("cancelled", "closed")

# The Abnahme fixes the date the warranty starts, so it is only possible once
# work is under way or done — not on a lead, and not on an accepted quote
# whose work has not begun.
ABNAHME_JOB = ("in_progress", "completed", "invoiced")

MSG_JOB_CLOSED = ("Dieser Auftrag wurde beendet oder storniert. Bitte wenden Sie sich "
                  "direkt an den Betrieb.")
MSG_ABNAHME_TOO_EARLY = ("Die Abnahme ist erst möglich, wenn die Arbeiten begonnen haben "
                         "oder abgeschlossen sind.")


def msg_expired(valid_until: date) -> str:
    return (f"Dieses Angebot war bis {valid_until.strftime('%d.%m.%Y')} gültig und ist "
            f"abgelaufen. Bitte fordern Sie beim Betrieb ein aktuelles Angebot an.")


def is_expired(valid_until: Optional[date], today: Optional[date] = None) -> bool:
    """Valid through the stated day, expired from the next one."""
    return bool(valid_until) and valid_until < (today or date.today())


def request_ip(request) -> Optional[str]:
    """The caller's address, validated, from the proxy header Vercel sets.

    The column is `inet`: an unparseable X-Forwarded-For would otherwise make
    the insert fail and lose the decision with it. Dropping a bad address
    costs a line of provenance; the alternative costs the evidence.
    """
    if request is None:
        return None
    fwd = request.headers.get("x-forwarded-for", "")
    first = fwd.split(",")[0].strip() if fwd else ""
    candidate = first or (request.client.host if request.client else None)
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def _digest(doc: Any) -> str:
    raw = json.dumps(doc, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# Wave E P02 (migration 088): part of what is agreed when set, left out when
# not, so the document (and its hash) of every quote without them is what it
# always was.
_DOC_MODEL_KEYS = ("pricing_mode", "skonto_pct", "skonto_days", "payment_plan",
                   "execution_period", "exclusions", "consumer_building_contract",
                   "subject_to_funding", "funding_condition")
_DOC_MODEL_DEFAULT = {"pricing_mode": "einheitspreis"}
_LINE_MODEL_KEYS = ("alt_group", "contingent", "estimated")


def quote_document(q: dict, lines: list) -> dict:
    """The parts of a quote a customer agrees to; what the hash covers."""
    doc = _quote_document(q, lines)
    for k in _DOC_MODEL_KEYS:
        v = q.get(k)
        if v not in (None, False, "", []) and v != _DOC_MODEL_DEFAULT.get(k):
            doc[k] = v
    for out, l in zip(doc["lines"], lines or []):
        for k in _LINE_MODEL_KEYS:
            if l.get(k):
                out[k] = l.get(k)
    return doc


def _quote_document(q: dict, lines: list) -> dict:
    return {
        "quote_number": q.get("quote_number"), "version": q.get("version"),
        "title": q.get("title"), "intro": q.get("intro"),
        "assumptions": q.get("assumptions"), "valid_until": q.get("valid_until"),
        "discount_pct": q.get("discount_pct"), "net_total": q.get("net_total"),
        "vat_total": q.get("vat_total"), "gross_total": q.get("gross_total"),
        "lines": [{k: l.get(k) for k in ("position", "description", "detail", "qty", "unit",
                                         "unit_price", "discount_pct", "vat_rate",
                                         "is_optional", "is_selected", "net_amount")}
                  for l in (lines or [])],
    }


def change_order_document(c: dict) -> dict:
    return {k: c.get(k) for k in ("co_number", "title", "description", "net_amount",
                                  "vat_rate", "kind")}


def evidence(request, *, subject: str, subject_id: str, job_id: str, decision: str,
             typed_name: Optional[str], document: Optional[dict] = None,
             document_ref: Optional[str] = None, channel: str = "portal") -> dict:
    return {
        "job_id": job_id, "subject": subject, "subject_id": subject_id,
        "decision": decision, "channel": channel,
        "typed_name": (typed_name or "").strip()[:200] or None,
        "ip": request_ip(request),
        "user_agent": (request.headers.get("user-agent", "") if request is not None else "")[:400]
        or None,
        "document_ref": document_ref,
        "document_hash": _digest(document) if document is not None else None,
    }


async def record(con, ev: Optional[dict]) -> None:
    """Insert one evidence row on the caller's connection (same transaction)."""
    if not ev:
        return
    await con.execute(
        """
        insert into customer_decisions
               (job_id, subject, subject_id, decision, channel, typed_name, ip,
                user_agent, document_ref, document_hash)
        values ($1, $2, $3, $4, $5, $6, $7::inet, $8, $9, $10)
        """,
        ev["job_id"], ev["subject"], ev["subject_id"], ev["decision"], ev["channel"],
        ev["typed_name"], ev["ip"], ev["user_agent"], ev["document_ref"],
        ev["document_hash"])
