"""Customer CRM endpoints (Postgres).

Replaces nothing — the marketplace had no customer records of its own.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

from auth import get_current_user
from db import pg
from repositories import customers as repo
from repositories import customer_figures
from routes._pro import require_pro_id
from services import eu_vat

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerIn(BaseModel):
    type: str = Field(default="private", pattern="^(private|business)$")
    name: str = Field(min_length=1, max_length=200)
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = Field(default=None, pattern="^[A-Z]{2}$")
    vat_id: Optional[str] = None
    is_bauleister: Optional[bool] = None
    notes: Optional[str] = None
    tags: Optional[list[str]] = None


class CustomerCreate(CustomerIn):
    # "Andere Person – neu anlegen": the pro has seen the possible duplicates
    # and says this is someone else.
    force: bool = False


class CustomerPatch(CustomerIn):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    type: Optional[str] = Field(default=None, pattern="^(private|business)$")


def _check_vat(data: dict, current: Optional[dict] = None) -> None:
    """Normalise the UID and refuse one that cannot belong to the country.

    Checked against the merged record, so changing only the country of a
    customer with an Austrian UID to Germany is caught as well.
    """
    cur = current or {}
    if current is not None:
        same_uid = ("vat_id" not in data
                    or eu_vat.normalise(data["vat_id"]) == eu_vat.normalise(cur.get("vat_id")))
        same_country = (data.get("country") or cur.get("country")) == cur.get("country")
        if same_uid and same_country:
            # The edit form sends every field. A UID stored before this check
            # existed ("ATU 1234") must not make the customer's phone number
            # uneditable: an unchanged UID in an unchanged country is left as
            # it is, and checked the day somebody changes either.
            data.pop("vat_id", None)
            return
    if data.get("vat_id"):
        data["vat_id"] = eu_vat.normalise(data["vat_id"])
    vat_id = data["vat_id"] if "vat_id" in data else cur.get("vat_id")
    country = data.get("country") or cur.get("country")
    msg = eu_vat.problem(vat_id, country)
    if msg:
        raise HTTPException(422, msg)


@router.get("")
async def list_customers(
    q: str = "",
    type: Optional[str] = Query(default=None, pattern="^(private|business)$"),
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    user: dict = Depends(get_current_user),
):
    pro_id = await require_pro_id(user)
    return await repo.search(pro_id, q=q, limit=limit, offset=offset, customer_type=type)


@router.post("", status_code=201)
async def create_customer(body: CustomerCreate, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = body.model_dump(exclude_none=True, exclude={"force"})
    # No country sent: the pro's own, which is where most of their customers
    # are. The column used to default to 'AT' for everyone, German pros too.
    data.setdefault("country", await repo.pro_country(pro_id))
    _check_vat(data)

    # Surface a likely duplicate rather than silently creating a second record
    # for the same person — but never by handing back the existing row in
    # place of what was typed. That merged a Graz customer into a Munich one.
    # 409 with the candidates; the pro picks one or says "create anyway".
    if not body.force:
        candidates = await repo.find_candidates(pro_id, data)
        if candidates:
            return JSONResponse(status_code=409, content=jsonable_encoder({
                "detail": "Es gibt bereits einen ähnlichen Kunden. Bitte den vorhandenen "
                          "verwenden oder bestätigen, dass es eine andere Person ist.",
                "candidates": candidates[:5],
            }))

    return {"customer": await repo.create(pro_id, data), "created": True}


@router.get("/figures")
async def customer_figures_all(year: Optional[int] = Query(default=None, ge=2000, le=2100),
                               user: dict = Depends(get_current_user)):
    """The money columns of the Kunden list, for every customer at once:
    paid this year, open, overdue, running, how fast they pay, and what is
    next. Declared before /{customer_id} so "figures" is not read as an id."""
    pro_id = await require_pro_id(user)
    return await customer_figures.figures(pro_id, year=year)


@router.get("/{customer_id}")
async def get_customer(customer_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    cust = await repo.get(pro_id, customer_id)
    if not cust:
        raise HTTPException(404, "Customer not found")
    return cust


@router.patch("/{customer_id}")
async def update_customer(customer_id: str, body: CustomerPatch,
                          user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    # exclude_unset, not exclude_none: the two mean different things on a
    # PATCH. Omitting a field must leave it alone; sending it as null must
    # clear it. With exclude_none there was no way to say the second, so a
    # phone number typed wrong could be corrected but never removed.
    data = body.model_dump(exclude_unset=True)
    current = await repo.get(pro_id, customer_id)
    if not current:
        raise HTTPException(404, "Customer not found")
    if data.get("country") is None:
        data.pop("country", None)       # the column cannot be blank
    _check_vat(data, current)
    cust = await repo.update(pro_id, customer_id, data)
    if not cust:
        raise HTTPException(404, "Customer not found")
    # A confirmation is about one UID in one country. Changing either makes
    # it a statement about something that was never checked.
    changed = (("vat_id" in data and (data["vat_id"] or None) != (current.get("vat_id") or None))
               or ("country" in data and data["country"] != current.get("country")))
    if changed and cust.get("vat_id_validated_at"):
        cust = await pg.fetchrow(
            "update customers set vat_id_validated_at = null "
            "where id = $1 and pro_id = $2 returning *", customer_id, pro_id)
    return cust


@router.get("/{customer_id}/activity")
async def customer_activity(customer_id: str, user: dict = Depends(get_current_user)):
    """What the Kundenakte shows beside the customer's jobs and invoices:
    their quotes, payments, money in by year and service contracts."""
    pro_id = await require_pro_id(user)
    if not await repo.get(pro_id, customer_id):
        raise HTTPException(404, "Customer not found")
    return await customer_figures.activity(pro_id, customer_id)


@router.post("/{customer_id}/check-vat")
async def check_vat(customer_id: str, user: dict = Depends(get_current_user)):
    """Ask the EU's VIES register whether the customer's UID is valid.

    "valid" stamps `vat_id_validated_at`, which is what lets intra-EU reverse
    charge apply. "invalid" clears it. "unavailable" (the member state's
    register is down, or the network is) changes nothing: not being able to
    ask is not an answer.
    """
    pro_id = await require_pro_id(user)
    cust = await repo.get(pro_id, customer_id)
    if not cust:
        raise HTTPException(404, "Customer not found")
    if not cust.get("vat_id"):
        raise HTTPException(400, "Für diesen Kunden ist keine UID hinterlegt.")
    msg = eu_vat.problem(cust["vat_id"], cust.get("country"))
    if msg:
        raise HTTPException(422, msg)
    result = await eu_vat.vies_check(cust["vat_id"])
    if result["status"] == "valid":
        cust = await pg.fetchrow(
            "update customers set vat_id_validated_at = now() "
            "where id = $1 and pro_id = $2 returning *", customer_id, pro_id)
    elif result["status"] == "invalid" and cust.get("vat_id_validated_at"):
        cust = await pg.fetchrow(
            "update customers set vat_id_validated_at = null "
            "where id = $1 and pro_id = $2 returning *", customer_id, pro_id)
    return {**result, "customer": cust}


@router.delete("/{customer_id}")
async def delete_customer(customer_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.soft_delete(pro_id, customer_id):
        raise HTTPException(404, "Customer not found")
    # Soft delete only: invoices referencing this customer are legally retained
    # for 7 years (DE: up to 10) and hold a foreign key to it.
    return {"deleted": True, "soft": True}
