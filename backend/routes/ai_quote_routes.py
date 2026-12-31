"""Angebots-Entwurf aus Beschreibung und Fotos (services/ai_quote.py).

GET    /ai-quote          whether it is on for this business, its consent, uses
POST   /ai-quote/consent  agree to what goes to the AI provider
DELETE /ai-quote/consent  withdraw
POST   /ai-quote/draft    text and up to four photos → a calculation draft

The draft is stored like any other (/calc/drafts) and counts as a
Kalkulation; the photos are read, sent and forgotten.
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from routes import calc_routes
from routes._pro import require_owner_id, require_pro_id
from routes.estimate_routes import _country_for
from services import ai_quote, estimator, plan_guard, storage, trades

router = APIRouter(prefix="/ai-quote", tags=["ai-quote"])


def _refuse(err: ai_quote.AiQuoteError) -> HTTPException:
    return HTTPException(err.status, {"code": err.code, "message": err.message})


async def _require_on() -> None:
    if not await ai_quote.ready():
        raise HTTPException(503, {"code": "off", "message": "KI-Entwürfe sind nicht eingeschaltet."})


async def _trades(pro_id: str) -> list[str]:
    return [t for t in await trades.enabled_for(pro_id) if t in estimator.OFFERED_TRADES]


@router.get("")
async def status(user: dict = Depends(get_current_user)):
    """`enabled: false` and nothing else while it is off: what is missing is
    the operator's business (Admin → Einrichtung)."""
    pro_id = await require_pro_id(user)
    if not await ai_quote.ready() or not await _trades(pro_id):
        return {"enabled": False}
    c = await ai_quote.consent(pro_id)
    return {"enabled": True, "agreed": bool(c), "agreed_at": c["agreed_at"].isoformat() if c else None,
            "consent_version": ai_quote.CONSENT_VERSION,
            "used": await ai_quote.used(pro_id), "limit": ai_quote.USES_PER_MONTH,
            "max_photos": ai_quote.MAX_PHOTOS, "max_text": ai_quote.MAX_TEXT}


class ConsentIn(BaseModel):
    version: str = Field(max_length=40)


@router.post("/consent")
async def agree(body: ConsentIn, user: dict = Depends(get_current_user)):
    """The owner's decision: an employee cannot agree for the business."""
    pro_id = await require_owner_id(user)
    await _require_on()
    if body.version != ai_quote.CONSENT_VERSION:
        raise HTTPException(409, {"code": "version", "message":
                                  "Der Text hat sich geändert. Bitte laden Sie die Seite neu."})
    c = await ai_quote.agree(pro_id, str(user["id"]))
    return {"agreed": True, "agreed_at": c["agreed_at"].isoformat()}


@router.delete("/consent")
async def withdraw(user: dict = Depends(get_current_user)):
    """Works while the feature is switched off, too."""
    pro_id = await require_owner_id(user)
    if await pg.fetchval("select to_regclass('ai_quote_consents') is not null"):
        await ai_quote.withdraw(pro_id)
    return {"agreed": False}


async def _own(table: str, value: Optional[str], pro_id: str, message: str) -> Optional[str]:
    """The id when the row is this business's, else 404."""
    if not value:
        return None
    if not await pg.fetchval(f"select 1 from {table} where id::text = $1 and pro_id = $2", value, pro_id):
        raise HTTPException(404, message)
    return value


@router.post("/draft")
async def draft(text: str = Form("", max_length=ai_quote.MAX_TEXT * 2),
                photos: list[UploadFile] = File(default=[]),
                job_id: Optional[str] = Form(None), customer_id: Optional[str] = Form(None),
                lang: str = Form("de", max_length=5), user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await _require_on()
    if not await ai_quote.consent(pro_id):
        raise HTTPException(409, {"code": "consent", "message":
                                  "Bitte stimmen Sie zuerst zu, welche Daten an den KI-Anbieter gehen."})
    text = text.strip()
    if len(text) > ai_quote.MAX_TEXT:
        raise HTTPException(400, f"Bitte höchstens {ai_quote.MAX_TEXT} Zeichen.")
    if len(photos) > ai_quote.MAX_PHOTOS:
        raise HTTPException(400, f"Höchstens {ai_quote.MAX_PHOTOS} Fotos.")
    if len(text) < 10 and not photos:
        raise HTTPException(400, "Bitte beschreiben Sie kurz, was zu tun ist.")
    job_id = await _own("jobs", job_id, pro_id, "Auftrag nicht gefunden")
    customer_id = await _own("customers", customer_id, pro_id, "Kunde nicht gefunden")
    country = await _country_for(pro_id)
    cat = ai_quote.catalogue(await _trades(pro_id), country)
    if not cat:
        raise HTTPException(409, "Für Ihr Gewerk gibt es keinen Katalog, aus dem gewählt werden kann.")
    # The trial's number of Kalkulationen, before anything is paid for.
    await plan_guard.require_create(user, pro_id, "kalkulationen")

    known = await ai_quote.known_contacts(pro_id, text, customer_id, job_id)
    clean = ai_quote.scrub(text, known, ai_quote.catalogue_words(cat))
    try:
        pictures, total = [], 0
        for p in photos:
            raw = await p.read(storage.UPLOAD_BODY_LIMIT + 1)
            total += len(raw)
            if total > storage.UPLOAD_BODY_LIMIT:
                raise ai_quote.AiQuoteError(413, "photo", "Die Fotos sind zusammen zu groß.")
            pictures.append(await asyncio.to_thread(ai_quote.clean_photo, raw))
        request = ai_quote.build_request(clean, pictures, cat, country, lang)
        use_id = await ai_quote.start_use(pro_id, str(user["id"]), len(pictures),
                                          ai_quote.reserve_usd(request))
        result = await ai_quote.ask(request, use_id, cat)
    except ai_quote.AiQuoteError as err:
        raise _refuse(err) from err

    out = {"entry": None, "questions": result["questions"], "notes": result["notes"],
           "used": await ai_quote.used(pro_id), "limit": ai_quote.USES_PER_MONTH}
    if result["lines"]:
        first = next(iter(cat.values()))["trade"]
        entry = ai_quote.draft_entry(result, trade=first, job_id=job_id)
        async with plan_guard.creating(user, pro_id, "kalkulationen"):
            out["entry"] = await calc_routes._store_draft(
                pro_id, f"ai_{uuid.uuid4().hex[:20]}",
                calc_routes.DraftIn(kind="estimate", title=entry["title"], entry=entry))
    return out
