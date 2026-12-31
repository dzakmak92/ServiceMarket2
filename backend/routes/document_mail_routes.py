"""Documents sent by the platform (services/document_mail; migration 101).

    GET  /api/documents/{kind}/{doc_id}/email          the draft: recipient,
         From, Reply-To, default subject and text, attachment, whether it may
         be sent (refusal), and the log
    POST /api/documents/{kind}/{doc_id}/email/preview  exactly what would go
         out with the edited subject and text (nothing is stored or sent)
    POST /api/documents/{kind}/{doc_id}/email          send it ({subject,
         text, idempotency_key, level?}); answers the log row
    GET  /api/documents/{kind}/{doc_id}/deliveries     the log

`kind` is quote, invoice, reminder or visit (the appointment of a maintenance
visit: its job, no PDF; migration 114); a reminder's doc_id is its invoice and
`level` (reminder | first | second) defaults to the level the ladder offers
now. Another business's document is a 404. Sending an existing document is
never limited by the plan (services/plans.NEVER_LIMITED); the hourly limit
per business is services/document_mail.max_per_hour.

    POST /api/webhook/resend   Resend's delivery events (bounces, complaints),
         signed (services/resend_webhook); no session.
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from auth import get_current_user
from routes._pro import require_pro_id, user_uuid
from services import document_mail as dm
from services import resend_webhook

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["document-mail"])
webhook_router = APIRouter(prefix="/webhook", tags=["webhooks"])

LEVEL = "^(reminder|first|second)$"


class PreviewIn(BaseModel):
    subject: str = Field(default="", max_length=1000)
    text: str = Field(default="", max_length=20000)
    level: Optional[str] = Field(default=None, pattern=LEVEL)


class SendIn(PreviewIn):
    idempotency_key: str = Field(default="", max_length=200)


def _base(request: Request) -> str:
    return (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")


def _refuse(e: dm.Refused):
    raise HTTPException(e.status, e.body())


async def _doc(user: dict, kind: str, doc_id: str, level: Optional[str], request: Request):
    pro_id = await require_pro_id(user)
    if kind not in dm.KINDS:
        raise HTTPException(404, "Not found")
    try:
        uuid.UUID(str(doc_id))
    except ValueError:
        raise HTTPException(404, "Not found") from None
    if not await (dm.jobs_ready() if kind in dm.JOB_KINDS else dm.ready()):
        raise HTTPException(503, {"code": "not_ready",
                                  "message": "Der E-Mail-Versand ist noch nicht freigeschaltet."})
    try:
        return pro_id, await dm.load(pro_id, kind, str(doc_id), level=level, base_url=_base(request))
    except LookupError:
        raise HTTPException(404, "Not found") from None
    except dm.Refused as e:
        _refuse(e)


def _draft(doc: dm.Doc, log: list[dict]) -> dict:
    msg = dm.compose(doc, doc.subject, doc.text)
    return {
        "kind": doc.kind, "level": doc.level, "label": doc.label, "number": doc.number,
        "to": doc.to, "from": msg["from"], "reply_to": doc.reply_to,
        "subject": doc.subject, "text": doc.text,
        "footer": dm.footer(doc.business, doc.reply_to),
        "attachment": msg["attachment"], "portal_url": doc.portal_url,
        "can_send": doc.refusal is None,
        "refusal": doc.refusal.body() if doc.refusal else None,
        "status": doc.refusal.status if doc.refusal else None,
        # For a mail about a job: the same text by WhatsApp.
        "phone": doc.row.get("customer_phone") if doc.kind in dm.JOB_KINDS else None,
        "country": doc.row.get("customer_country") if doc.kind in dm.JOB_KINDS else None,
        "deliveries": log,
        "max_per_hour": dm.max_per_hour(),
    }


@router.get("/{kind}/{doc_id}/email")
async def email_draft(kind: str, doc_id: str, request: Request,
                      level: Optional[str] = Query(default=None, pattern=LEVEL),
                      user: dict = Depends(get_current_user)):
    pro_id, doc = await _doc(user, kind, doc_id, level, request)
    return _draft(doc, await dm.deliveries(pro_id, kind, doc.doc_id))


@router.post("/{kind}/{doc_id}/email/preview")
async def email_preview(kind: str, doc_id: str, body: PreviewIn, request: Request,
                        user: dict = Depends(get_current_user)):
    """Nothing is stored or sent: the message as it would go out."""
    _, doc = await _doc(user, kind, doc_id, body.level, request)
    try:
        msg = dm.compose(doc, dm.clean_subject(body.subject), dm.clean_text(body.text))
    except dm.Refused as e:
        _refuse(e)
    return {**msg, "can_send": doc.refusal is None,
            "refusal": doc.refusal.body() if doc.refusal else None}


@router.post("/{kind}/{doc_id}/email")
async def email_send(kind: str, doc_id: str, body: SendIn, request: Request,
                     user: dict = Depends(get_current_user)):
    pro_id, doc = await _doc(user, kind, doc_id, body.level, request)
    try:
        row, duplicate = await dm.send(doc, subject=body.subject, text=body.text,
                                       key=body.idempotency_key, base_url=_base(request),
                                       user_id=await user_uuid(user))
    except dm.Refused as e:
        _refuse(e)
    return {"delivery": row, "duplicate": duplicate,
            "deliveries": await dm.deliveries(pro_id, kind, doc.doc_id)}


@router.get("/{kind}/{doc_id}/deliveries")
async def email_log(kind: str, doc_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if kind not in dm.KINDS:
        raise HTTPException(404, "Not found")
    try:
        uuid.UUID(str(doc_id))
    except ValueError:
        raise HTTPException(404, "Not found") from None
    if not await (dm.jobs_ready() if kind in dm.JOB_KINDS else dm.ready()):
        return {"deliveries": []}
    from db import pg
    table = {"quote": "quotes", "visit": "jobs"}.get(kind, "invoices")
    if not await pg.fetchval(f"select 1 from {table} where id = $1 and pro_id = $2",
                             str(doc_id), pro_id):
        raise HTTPException(404, "Not found")
    return {"deliveries": await dm.deliveries(pro_id, kind, str(doc_id))}


@webhook_router.post("/resend")
async def resend_events(request: Request):
    """Resend's delivery events. Signed (Svix); without RESEND_WEBHOOK_SECRET
    nothing is accepted. Answers 200 for an event about a mail that is not a
    document mail, so the provider does not retry it forever; with 409 while
    a document mail is between the provider's answer and its stored id
    (dm.sending_recently), so the provider retries the event."""
    secret = resend_webhook.secret()
    if not secret:
        raise HTTPException(503, "Webhook not configured")
    raw = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    if not resend_webhook.verify(secret, headers, raw):
        raise HTTPException(401, "Invalid signature")
    try:
        event = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(400, "Invalid JSON") from None
    if not isinstance(event, dict):
        raise HTTPException(400, "Invalid event")
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    provider_id = str(data.get("email_id") or "")[:200]
    at = None
    try:
        if event.get("created_at"):
            at = datetime.fromisoformat(str(event["created_at"]).replace("Z", "+00:00"))
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)
    except ValueError:
        at = None
    changed = 0
    kind = str(event.get("type") or "")
    if await dm.ready():
        changed = await dm.apply_event(kind, provider_id,
                                       detail=resend_webhook.detail_of(event), at=at)
        if (not changed and provider_id and dm.EVENT_STATUS.get(kind)
                and await dm.sending_recently()):
            raise HTTPException(409, "Not known yet; retry")
    return {"ok": True, "changed": changed}
