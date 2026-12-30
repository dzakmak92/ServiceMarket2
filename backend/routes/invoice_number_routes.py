"""The format of new invoice numbers (W3-DATA, migration 107).

    GET /api/profile/pro/invoice-number           settings, next number, last issued
    GET /api/profile/pro/invoice-number/preview   the next number with other settings
    PUT /api/profile/pro/invoice-number           save; applies from the next number

The number is drawn by the database when an invoice is issued (gap-free,
unique per business); nothing here draws or changes one. Issued invoices
keep their numbers. The PUT is a setting (plan_guard.NEVER_LIMITED).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from auth import get_current_user
from routes._pro import require_pro_id
from services import invoice_numbers as num
from services import local_time

router = APIRouter(prefix="/profile/pro/invoice-number", tags=["profile"])


async def _state(pro_id: str, prefix: Optional[str] = None, yearly: Optional[bool] = None,
                 digits: Optional[int] = None) -> dict:
    cur = await num.settings(pro_id)
    year = local_time.today(cur["country"]).year
    p = cur["prefix"] if prefix is None else prefix
    y = cur["yearly"] if yearly is None else yearly
    d = cur["digits"] if digits is None else digits
    msg = num.problem(p, d)
    nxt = None if msg else await num.next_number(pro_id, p, y, d, year)
    return {"prefix": p, "yearly": y, "digits": d, "year": year,
            "next": nxt, "problem": msg,
            "taken": bool(nxt and await num.taken(pro_id, nxt)),
            "saved": {"prefix": cur["prefix"], "yearly": cur["yearly"], "digits": cur["digits"]},
            "last_issued": await num.last_issued(pro_id),
            "default_prefix": num.DEFAULT_PREFIX}


@router.get("")
async def get_format(user: dict = Depends(get_current_user)):
    return await _state(await require_pro_id(user))


@router.get("/preview")
async def preview(prefix: Optional[str] = Query(default=None, max_length=40),
                  yearly: Optional[bool] = None,
                  digits: Optional[int] = Query(default=None, ge=1, le=20),
                  user: dict = Depends(get_current_user)):
    """Stores nothing and draws no number."""
    return await _state(await require_pro_id(user), prefix, yearly, digits)


class FormatIn(BaseModel):
    prefix: str = Field(max_length=40)
    yearly: bool = True
    digits: int = Field(default=4, ge=1, le=20)


@router.put("")
async def put_format(body: FormatIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    prefix = body.prefix.strip()
    msg = num.problem(prefix, body.digits)
    if msg:
        raise HTTPException(422, msg)
    state = await _state(pro_id, prefix, body.yearly, body.digits)
    if state["taken"]:
        raise HTTPException(409, f"Die Nummer {state['next']} gibt es in Ihrem Betrieb schon. "
                                 "Bitte ein anderes Präfix wählen, damit jede Rechnungsnummer "
                                 "eindeutig bleibt.")
    await num.save(pro_id, prefix, body.yearly, body.digits)
    return await _state(pro_id)
