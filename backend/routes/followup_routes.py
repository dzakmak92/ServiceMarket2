"""What a business does after or before the work itself (migration 114).

    GET  /api/followups                     for Heute: maintenance visits to
         schedule, and accepted jobs whose customer can be asked for a review
    GET  /api/jobs/{job_id}/review-request  the prepared message, what is
         possible and what was asked before
    POST /api/jobs/{job_id}/review-request  log one request ({channel: copy |
         whatsapp | email, idempotency_key, again?}); email also sends it and
         needs {subject, text, consent: true}

Nothing here sends anything by itself (services/review_request). Another
business's job is a 404.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from routes._pro import require_pro_id, user_uuid
from services import document_mail as dm
from services import review_request, visit_reminders

router = APIRouter(tags=["followups"])


class ReviewAskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: str = Field(pattern="^(copy|whatsapp|email)$")
    idempotency_key: str = Field(max_length=100)
    # On purpose a second time for the same job.
    again: bool = False
    # E-mail only: the customer agreed to be asked by e-mail.
    consent: bool = False
    subject: str = Field(default="", max_length=1000)
    text: str = Field(default="", max_length=20000)


@router.get("/followups")
async def followups(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return {"visits": await visit_reminders.due(pro_id),
            "reviews": await review_request.open_jobs(pro_id)}


async def _pro(user: dict) -> str:
    pro_id = await require_pro_id(user)
    if not await review_request.ready():
        raise HTTPException(503, {"code": "not_ready",
                                  "message": "Bewertungsanfragen sind noch nicht freigeschaltet."})
    return pro_id


@router.get("/jobs/{job_id}/review-request")
async def review_draft(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return await review_request.draft(await _pro(user), job_id)
    except LookupError:
        raise HTTPException(404, "Job not found") from None


@router.post("/jobs/{job_id}/review-request")
async def review_ask(job_id: str, body: ReviewAskIn, user: dict = Depends(get_current_user)):
    try:
        return await review_request.ask(
            await _pro(user), job_id, channel=body.channel, key=body.idempotency_key,
            user_id=await user_uuid(user), again=body.again, consent=body.consent,
            subject=body.subject, text=body.text)
    except LookupError:
        raise HTTPException(404, "Job not found") from None
    except dm.Refused as e:
        raise HTTPException(e.status, e.body()) from None
