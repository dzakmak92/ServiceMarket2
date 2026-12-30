"""Calendar extras (W3-DATA): public holidays and the secret ICS feed.

    GET    /api/calendar/holidays?start=&end=   holidays of the business's
                                                country (and Bundesland)
    GET    /api/calendar/settings               region, feed state
    PUT    /api/calendar/settings               region, feed switches
    POST   /api/calendar/feed                   make or regenerate the address
    DELETE /api/calendar/feed                   revoke it
    GET    /api/calendar-feed/{token}.ics       the feed itself (no session)

Every tenant query is scoped by the caller's pro_id; the public feed finds
its business by the token's hash and nothing else. The settings, making and
revoking the address are settings (plan_guard.NEVER_LIMITED): a business
whose plan ended still sees its calendar, and must always be able to revoke
an address it gave out.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from routes._pro import require_pro_id
from services import calendar_feed as feed
from services import holidays as hol
from services import local_time

router = APIRouter(prefix="/calendar", tags=["calendar"])
public_router = APIRouter(tags=["calendar"])

MAX_SPAN_DAYS = 400
REGION_PATTERN = r"^(AT-[1-9]|DE-(BW|BY|BE|BB|HB|HH|HE|MV|NI|NW|RP|SL|SN|ST|SH|TH))$"


async def _business(pro_id: str) -> dict:
    row = await pg.fetchrow(
        "select coalesce(nullif(invoice_country, ''), nullif(business_country, ''), 'AT') as country, "
        "holiday_region, coalesce(nullif(business_name, ''), 'ServiceMarket') as name "
        "from pro_profiles where id = $1", pro_id) or {}
    country = row.get("country") if row.get("country") in hol.COUNTRIES else "AT"
    return {"country": country, "region": row.get("holiday_region"), "name": row.get("name")}


def _day(v: Optional[str], what: str) -> Optional[date]:
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise HTTPException(400, f"{what} must be YYYY-MM-DD")


@router.get("/holidays")
async def holidays(start: Optional[str] = Query(default=None), end: Optional[str] = Query(default=None),
                   user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    biz = await _business(pro_id)
    first = _day(start, "start") or local_time.today(biz["country"]).replace(month=1, day=1)
    last = _day(end, "end") or first.replace(month=12, day=31)
    if last < first:
        raise HTTPException(400, "end is before start")
    if (last - first).days > MAX_SPAN_DAYS:
        raise HTTPException(400, f"at most {MAX_SPAN_DAYS} days at once")
    try:
        items = hol.between(first, last, biz["country"], biz["region"])
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"country": biz["country"], "region": biz["region"],
            "holidays": [h.as_dict() for h in items]}


def _feed_state(row: Optional[dict]) -> dict:
    row = row or {}
    return {"active": bool(row.get("token_hash")),
            "include_details": bool(row.get("include_details")),
            "include_holidays": bool(row.get("include_holidays")),
            "created_at": row.get("created_at"), "rotated_at": row.get("rotated_at"),
            "last_fetched_at": row.get("last_fetched_at")}


async def _feed_row(pro_id: str) -> Optional[dict]:
    return await pg.fetchrow("select * from calendar_feeds where pro_id = $1", pro_id)


@router.get("/settings")
async def get_settings(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    biz = await _business(pro_id)
    return {"country": biz["country"], "holiday_region": biz["region"],
            "regions": [{"key": k, "name": v} for k, v in hol.REGIONS.items()
                        if k.startswith(biz["country"])],
            "feed": _feed_state(await _feed_row(pro_id))}


class SettingsIn(BaseModel):
    holiday_region: Optional[str] = Field(default=None, pattern=REGION_PATTERN)
    include_details: Optional[bool] = None
    include_holidays: Optional[bool] = None


@router.put("/settings")
async def put_settings(body: SettingsIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    sent = body.model_fields_set
    if "holiday_region" in sent:
        biz = await _business(pro_id)
        if body.holiday_region and hol.region_country(body.holiday_region) != biz["country"]:
            raise HTTPException(422, "Das Bundesland gehört nicht zum Land Ihres Betriebs.")
        await pg.execute("update pro_profiles set holiday_region = $2 where id = $1",
                         pro_id, body.holiday_region)
    if {"include_details", "include_holidays"} & sent:
        await pg.execute(
            "insert into calendar_feeds (pro_id, include_details, include_holidays) "
            "values ($1, coalesce($2, false), coalesce($3, false)) "
            "on conflict (pro_id) do update set "
            "include_details = coalesce($2, calendar_feeds.include_details), "
            "include_holidays = coalesce($3, calendar_feeds.include_holidays)",
            pro_id, body.include_details, body.include_holidays)
    return await get_settings(user)


def _feed_url(request: Request, token: str) -> str:
    base = (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")
    return f"{base}/api/calendar-feed/{token}.ics"


@router.post("/feed")
async def make_feed(request: Request, user: dict = Depends(get_current_user)):
    """A new secret address. An earlier one stops working at once. The
    address is in this answer only: the database keeps its hash."""
    pro_id = await require_pro_id(user)
    token = feed.new_token()
    row = await pg.fetchrow(
        "insert into calendar_feeds (pro_id, token_hash, created_at) values ($1, $2, now()) "
        "on conflict (pro_id) do update set token_hash = excluded.token_hash, rotated_at = now(), "
        "last_fetched_at = null returning *",
        pro_id, feed.token_hash(token))
    url = _feed_url(request, token)
    return {"url": url, "webcal": "webcal://" + url.split("://", 1)[-1],
            "feed": _feed_state(row)}


@router.delete("/feed")
async def revoke_feed(user: dict = Depends(get_current_user)):
    """Switch the subscription off. The details switch goes back to its
    default (off): a new address made later starts without names and
    addresses until the pro switches them on again for it."""
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow(
        "update calendar_feeds set token_hash = null, rotated_at = now(), last_fetched_at = null, "
        "include_details = false where pro_id = $1 returning *", pro_id)
    return {"revoked": True, "feed": _feed_state(row)}


# ── the feed ───────────────────────────────────────────────────────────

FEED_SQL = """
select j.id::text as id, j.job_number, j.title, j.status::text as status,
       j.scheduled_start, j.scheduled_end, j.recurring_contract_id, j.lead_captured_at,
       j.site_address, j.site_postal_code, j.site_city,
       c.name as customer_name, c.company_name as customer_company,
       c.address as customer_address, c.postal_code as customer_postal_code,
       c.city as customer_city
  from jobs j
  left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
 where j.pro_id = $1
   and j.deleted_at is null
   and j.status <> 'cancelled'
   and j.scheduled_start is not null
   -- still running at the window's start (a project that began earlier
   -- and ends later is in it, as on the in-app board), starting before
   -- its end
   and coalesce(j.scheduled_end, j.scheduled_start) >= $2
   and j.scheduled_start < $3
 order by j.scheduled_start
"""


@public_router.get("/calendar-feed/{token}.ics")
async def ics(token: str):
    if not feed.looks_like_token(token):
        raise HTTPException(404, "Not found")
    # The account behind the address must still exist: a deleted one serves
    # nothing, even if a feed row were left behind (repositories/privacy
    # .purge_due deletes it). During the grace period before a deletion the
    # feed still works, as the rest of the account does.
    row = await pg.fetchrow(
        "select f.*, p.id::text as pro from calendar_feeds f "
        "join pro_profiles p on p.id = f.pro_id "
        "join users u on u.id = p.user_id "
        "where f.token_hash = $1 and u.deleted_at is null", feed.token_hash(token))
    if not row:
        raise HTTPException(404, "Not found")
    pro_id = row["pro"]
    biz = await _business(pro_id)
    first, last = feed.window(local_time.today(biz["country"]))
    start = datetime.combine(first, datetime.min.time(), tzinfo=timezone.utc)
    end = datetime.combine(last, datetime.min.time(), tzinfo=timezone.utc)
    jobs = await pg.fetch(FEED_SQL, pro_id, start, end)
    days = hol.between(first, last, biz["country"], biz["region"]) if row["include_holidays"] else []
    body = feed.build_ics(calendar_name=f"{biz['name']} (ServiceMarket)", jobs=jobs,
                          include_details=bool(row["include_details"]), holidays=days)
    seen = row.get("last_fetched_at")
    if seen is None or datetime.now(timezone.utc) - seen > timedelta(hours=1):
        await pg.execute("update calendar_feeds set last_fetched_at = now() where pro_id = $1 "
                         "and token_hash = $2", pro_id, feed.token_hash(token))
    return Response(content=body.encode("utf-8"), media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "private, max-age=300",
                             "Content-Disposition": 'inline; filename="kalender.ics"',
                             "X-Robots-Tag": "noindex"})
