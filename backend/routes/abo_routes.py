"""The Abo of a business (go-live batch 4, package B4-ABO, migration 110).

Tenant, read-only:

    GET    /api/plan/abo                               what was agreed

Admin (require_admin):

    GET    /api/admin/plans/{pro_id}/abo               the Abo, its history,
                                                       its billing, what the
                                                       invoicing business lacks
    POST   /api/admin/plans/{pro_id}/abo               record one
    PATCH  /api/admin/plans/{pro_id}/abo               term, notice, billing from
    POST   /api/admin/plans/{pro_id}/abo/terms         new plan / price / rhythm
    DELETE /api/admin/plans/{pro_id}/abo/terms/{term_id}   one not in force yet
    POST   /api/admin/plans/{pro_id}/abo/cancel        cancellation and end
    DELETE /api/admin/plans/{pro_id}/abo/cancel        take it back
    POST   /api/admin/plans/{pro_id}/abo/drafts        draft what is due
    POST   /api/admin/plans/{pro_id}/abo/periods/{period_id}/redraft

Every price is typed by the admin; nothing is filled in from the catalogue.
The rules are in services/abo.py.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import get_current_user, require_admin
from db import pg
from repositories import period_billing as billing
from routes._pro import require_pro_id
from services import abo

router = APIRouter(prefix="/plan", tags=["plan"])
admin_router = APIRouter(prefix="/admin/plans", tags=["admin-plans"])

PLAN = "^(solo|team|solo_plus|team_plus)$"
RHYTHM = "^(monthly|quarterly)$"


@asynccontextmanager
async def _answers():
    """The repository's refusals as answers the screen can show."""
    if not await billing.ready():
        raise HTTPException(503, "Migration 110 fehlt noch: Abos sind noch nicht verfügbar.")
    try:
        yield
    except LookupError as e:
        raise HTTPException(404, str(e))
    except billing.Conflict as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


async def _known(pro_id: str) -> None:
    if not await pg.fetchval("select 1 from pro_profiles where id::text = $1", pro_id):
        raise HTTPException(404, "Betrieb nicht gefunden")


@router.get("/abo")
async def my_abo(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await billing.ready():
        return {"abo": None}
    return {"abo": await abo.view(pro_id, admin=False)}


async def _admin_view(pro_id: str) -> dict:
    return {"abo": await abo.view(pro_id, admin=True), "issuer": await abo.issuer()}


@admin_router.get("/{pro_id}/abo")
async def admin_abo(pro_id: str, _: dict = Depends(require_admin)):
    async with _answers():
        await _known(pro_id)
        return await _admin_view(pro_id)


class TermIn(BaseModel):
    plan: str = Field(pattern=PLAN)
    price_month: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    billing: str = Field(pattern=RHYTHM)


class AboIn(TermIn):
    starts_on: date
    billing_from: Optional[date] = None
    min_term_months: Optional[int] = Field(default=None, ge=1, le=120)
    notice_months: Optional[int] = Field(default=None, ge=0, le=24)


@admin_router.post("/{pro_id}/abo", status_code=201)
async def admin_abo_create(pro_id: str, body: AboIn, admin: dict = Depends(require_admin)):
    async with _answers():
        await _known(pro_id)
        await abo.create(pro_id, admin, plan=body.plan, price=body.price_month, rhythm=body.billing,
                         starts_on=body.starts_on, billing_from=body.billing_from,
                         min_term=body.min_term_months, notice=body.notice_months)
        return await _admin_view(pro_id)


class AboPatch(BaseModel):
    min_term_months: Optional[int] = Field(default=None, ge=1, le=120)
    notice_months: Optional[int] = Field(default=None, ge=0, le=24)
    billing_from: Optional[date] = None


@admin_router.patch("/{pro_id}/abo")
async def admin_abo_change(pro_id: str, body: AboPatch, admin: dict = Depends(require_admin)):
    async with _answers():
        await abo.change(pro_id, admin, {k: getattr(body, k) for k in body.model_fields_set})
        return await _admin_view(pro_id)


class NewTermIn(TermIn):
    valid_from: date


@admin_router.post("/{pro_id}/abo/terms", status_code=201)
async def admin_abo_term(pro_id: str, body: NewTermIn, admin: dict = Depends(require_admin)):
    async with _answers():
        await abo.set_term(pro_id, admin, plan=body.plan, price=body.price_month,
                           rhythm=body.billing, valid_from=body.valid_from)
        return await _admin_view(pro_id)


@admin_router.delete("/{pro_id}/abo/terms/{term_id}")
async def admin_abo_term_remove(pro_id: str, term_id: str, admin: dict = Depends(require_admin)):
    async with _answers():
        await abo.remove_term(pro_id, admin, term_id)
        return await _admin_view(pro_id)


class CancelIn(BaseModel):
    cancelled_on: date
    ends_on: date
    # The admin confirmed an end before the earliest regular one.
    early: bool = False


@admin_router.post("/{pro_id}/abo/cancel")
async def admin_abo_cancel(pro_id: str, body: CancelIn, admin: dict = Depends(require_admin)):
    async with _answers():
        await abo.cancel(pro_id, admin, cancelled_on=body.cancelled_on, ends_on=body.ends_on,
                         early=body.early)
        return await _admin_view(pro_id)


@admin_router.delete("/{pro_id}/abo/cancel")
async def admin_abo_uncancel(pro_id: str, admin: dict = Depends(require_admin)):
    async with _answers():
        await abo.uncancel(pro_id, admin)
        return await _admin_view(pro_id)


async def _latest_id(pro_id: str) -> str:
    a = await abo.view(pro_id, admin=True)
    if not a:
        raise LookupError("Für diesen Betrieb ist kein Abo erfasst.")
    if a["invoices"]["blocked"] == "issuer":
        raise billing.Conflict("Dem Konto des Betreibers fehlt ein Betriebsprofil oder die bestätigte "
                               "E-Mail-Adresse. Ohne beides kann "
                               "keine Abo-Rechnung erstellt werden.")
    return a["id"]


@admin_router.post("/{pro_id}/abo/drafts")
async def admin_abo_drafts(pro_id: str, admin: dict = Depends(require_admin)):
    async with _answers():
        made = await billing.create_due("abo", await _latest_id(pro_id), admin)
        return {"created": len(made), **await _admin_view(pro_id)}


@admin_router.post("/{pro_id}/abo/periods/{period_id}/redraft")
async def admin_abo_redraft(pro_id: str, period_id: str, admin: dict = Depends(require_admin)):
    async with _answers():
        out = await billing.redraft("abo", await _latest_id(pro_id), period_id, admin)
        return {"invoice_id": out["invoice_id"], **await _admin_view(pro_id)}
