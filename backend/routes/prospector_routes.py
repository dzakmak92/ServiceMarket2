"""Prospector: the owner's sales workbench. Admin only, every route.

`prospects` holds the businesses sourced from Google Maps and OpenStreetMap
(see backend/tools/prospector). These routes put a map, a filterable list, a
pipeline and a contact log on top, and keep the compliance state that cold
outreach in Austria and Germany needs:

  * e-mail to a business that has not asked for it needs prior consent in both
    countries (AT: § 174 TKG 2021, DE: § 7 UWG);
  * a sales call needs prior consent in Austria by law; the owner's own rule
    asks the same in Germany, where the law (§ 7 UWG) would accept presumed
    consent. Presumed consent counts only when the owner switches it on in
    the campaign settings, and every call made on it is logged with its
    reason;
  * a letter is allowed in both, until the recipient objects.

So every prospect carries its consents, its objection flag and where the data
came from, and `channels()` below turns that into what may be done today. An
objection also lands in `prospect_suppressions`, which outlives a re-import.
The block itself is enforced by the database (migration 070) and written only
through services/prospect_guard.py, so no route can forget it.
"""
import csv
import io
import json
import os
import re
import time
from datetime import date, datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field

from auth import require_admin
from db import pg
from repositories import customer_sites
from routes import prospector_chat_routes
from services import optin, outreach
from services import prospect_guard as guard, prospect_sales as sales, safe_fetch, site_builder, site_builder_chat, webscore
from services import admin_audit
from services.prospect_categories import CATEGORIES, HOLD

async def _sites_probe() -> None:
    """Whether the customer-sites registry exists (migration 103) decides
    which demos count as kept; asked once per process until it does."""
    await sales.sites_ready(pg)


router = APIRouter(prefix="/prospector", tags=["prospector"], dependencies=[Depends(_sites_probe)])
# The only routes here without the admin check: an invite link and a shared
# demo, each reached by a random token whose hash alone is stored.
public_router = APIRouter(prefix="/prospector-open", tags=["prospector"])

STATUSES = ["new", "researched", "contacted", "replied", "demo", "trial",
            "customer", "not_interested", "do_not_contact"]
WEB_LABELS = ["none", "bad", "lacking", "good", "unreachable", "pending"]
ACTIVITY_KINDS = ["note", "call", "letter", "email", "meeting", "status", "consent", "objection"]
CATS = ([{"key": c[0], "label": c[1], "group": c[2], "wave": c[3], "term_at": c[4], "term_de": c[5]}
         for c in CATEGORIES]
        # On hold: kept and shown, not sourced. The label doubles as the search term.
        + [{"key": h[0], "label": h[1], "group": h[2], "wave": 9, "term_at": h[1], "term_de": h[1]}
           for h in HOLD])
CAT_BY_KEY = {c["key"]: c for c in CATS}
TREG_MAPS = "https://treg.to/call/crawl4ai.google.serp.maps"

_LIST_COLS_HEAD = """id::text as id, ref_code, name, category_key, wave, city, postal_code, region, country,
  lat::float8 as lat, lng::float8 as lng, phone, email::text as email, website, domain,
  rating::float8 as rating, review_count, legal_form, sole_proprietor, web_label, web_score,
  status, priority, next_follow_up, last_activity_at, do_not_contact, fit, source,
  consent_email_at, consent_phone_at,
  exists(select 1 from prospect_demos dm where dm.prospect_id = prospects.id
         and """


def _list_cols() -> str:
    """The list's columns. Built per request: whether a demo is kept depends
    on whether migration 103 is applied (prospect_sales.sites_ready)."""
    return _LIST_COLS_HEAD + sales.demo_live_sql("dm") + ") as has_demo"


# ── Filters ────────────────────────────────────────────────────────────
# One parser for every endpoint that narrows the list, so the map, the table,
# the numbers and the export always describe the same set of businesses.

def _csv(v: Optional[str]) -> list[str]:
    return [x for x in (v or "").split(",") if x]


class Filters:
    def __init__(self,
                 country: Optional[str] = Query(None, pattern="^(AT|DE)$"),
                 region: Optional[str] = None,
                 city: Optional[str] = None,
                 category: Optional[str] = None,
                 wave: Optional[str] = None,
                 web: Optional[str] = None,
                 status: Optional[str] = None,
                 q: Optional[str] = None,
                 has_email: Optional[bool] = None,
                 has_phone: Optional[bool] = None,
                 has_website: Optional[bool] = None,
                 sole: Optional[bool] = None,
                 min_rating: Optional[float] = None,
                 min_reviews: Optional[int] = None,
                 max_reviews: Optional[int] = None,
                 min_fit: Optional[int] = None,
                 source: Optional[str] = Query(None, pattern="^(google_maps|osm|manual)$"),
                 follow_up: Optional[str] = Query(None, pattern="^(due|week|any|none)$"),
                 consent: Optional[str] = Query(None, pattern="^(email|phone|any)$"),
                 include_dnc: bool = False,
                 include_duplicates: bool = False,
                 bbox: Optional[str] = None):
        w: list[str] = []
        a: list[Any] = []

        def add(sql: str, val: Any) -> None:
            a.append(val)
            w.append(sql.replace("?", f"${len(a)}"))

        if not include_duplicates:
            w.append("duplicate_of is null")
        if not include_dnc:
            w.append("not do_not_contact")
        if country:
            add("country = ?", country)
        if region:
            add("region = any(?::text[])", _csv(region))
        if city:
            a.append(f"%{city.strip()}%"); n1 = len(a)
            a.append(f"{city.strip()}%"); n2 = len(a)
            w.append(f"(city ilike ${n1} or postal_code like ${n2})")
        if category:
            add("category_keys && ?::text[]", _csv(category))
        if wave:
            add("wave = any(?::smallint[])", [int(x) for x in _csv(wave) if x.isdigit()])
        if web:
            add("web_label = any(?::text[])", _csv(web))
        if status:
            add("status = any(?::text[])", _csv(status))
        if q and q.strip():
            a.append(f"%{q.strip()}%"); n = len(a)
            w.append(f"(name ilike ${n} or ref_code ilike ${n} or domain ilike ${n} or city ilike ${n} or phone ilike ${n}"
                     f" or email::text ilike ${n})")
        for flag, col in ((has_email, "email"), (has_phone, "phone"), (has_website, "website")):
            if flag is not None:
                w.append(f"{col} is {'not ' if flag else ''}null")
        if sole is not None:
            w.append("sole_proprietor is true" if sole else "sole_proprietor is not true")
        if min_rating is not None:
            add("rating >= ?", min_rating)
        if min_reviews is not None:
            add("review_count >= ?", min_reviews)
        if max_reviews is not None:
            add("coalesce(review_count, 0) <= ?", max_reviews)
        if min_fit is not None:
            add("fit >= ?", min_fit)
        if source:
            add("source = ?", source)
        if follow_up == "due":
            w.append("next_follow_up <= current_date")
        elif follow_up == "week":
            w.append("next_follow_up <= current_date + 7")
        elif follow_up == "any":
            w.append("next_follow_up is not null")
        elif follow_up == "none":
            w.append("next_follow_up is null")
        if consent == "email":
            w.append("consent_email_at is not null")
        elif consent == "phone":
            w.append("consent_phone_at is not null")
        elif consent == "any":
            w.append("(consent_email_at is not null or consent_phone_at is not null)")
        if bbox:
            try:
                s, wst, n, e = (float(x) for x in bbox.split(","))
            except ValueError:
                raise HTTPException(422, "bbox must be south,west,north,east")
            for sql, val in (("lat >= ?", s), ("lat <= ?", n), ("lng >= ?", wst), ("lng <= ?", e)):
                add(sql, val)
        self.where = " and ".join(w) or "true"
        self.args = a


def channels(p: dict, de_presumed_phone: bool = False) -> dict:
    """What may be done with this prospect today, and why. `why` is the
    English reason; `code` names it so the app can show it in the user's
    language.

    `de_presumed_phone` is the owner's setting „Mutmaßliche Einwilligung für
    Anrufe bei deutschen Betrieben“ (campaign_settings, migration 096). Off
    (the default), a German business is called only with recorded consent,
    exactly like an Austrian one. On, a German business without consent may
    be called with care (`presumed`), and the call needs a logged reason."""
    if p.get("do_not_contact") or p.get("status") == "do_not_contact":
        blocked = {"allowed": False, "code": "objected", "why": "Objected – do not contact"}
        return {"letter": blocked, "phone": blocked, "email": blocked}
    at = p.get("country") == "AT"
    out = {"letter": {"allowed": True, "code": "letter_ok", "why": "Postal mail is allowed until the business objects"}}
    if p.get("consent_phone_at"):
        out["phone"] = {"allowed": True, "code": "consent", "why": "Consent on record"}
    elif at:
        out["phone"] = {"allowed": False, "code": "at_phone", "why": "Austria: sales calls need prior consent (§ 174 TKG 2021)"}
    elif de_presumed_phone:
        out["phone"] = {"allowed": True, "caution": True, "presumed": True, "code": "de_phone",
                        "why": "Germany: B2B calls only with presumed consent – you need a concrete reason this business would want the call (§ 7 UWG)"}
    else:
        out["phone"] = {"allowed": False, "code": "de_phone_consent",
                        "why": "Germany: sales calls only with recorded consent (your rule; presumed consent is switched off in the campaign settings)"}
    if p.get("consent_email_at") and (p.get("email_optin_confirmed_at") or not p.get("email_consent_address")):
        # A consent without an address (recorded before migration 096) is
        # shown as recorded; campaign e-mail still needs an address and its
        # confirmation (services/campaigns.email_to).
        out["email"] = {"allowed": True, "code": "consent", "why": "Consent on record, confirmed by the business"}
    elif p.get("consent_email_at") and p.get("email_consent_address"):
        # Double opt-in (migration 105): a consent counts for e-mail only once
        # the business clicked the link that went to the consented address.
        out["email"] = {"allowed": False, "code": "optin_pending",
                        "why": "Consent recorded, but not yet confirmed through the link sent to that address"}
    else:
        out["email"] = {"allowed": False, "code": "at_email" if at else "de_email",
                        "why": ("Austria: marketing e-mail needs prior consent (§ 174 TKG 2021)" if at
                                else "Germany: marketing e-mail needs express prior consent (§ 7 UWG)")}
    return out


async def de_presumed_phone() -> bool:
    """The owner's setting for German calls (campaign settings). Off when the
    setting or its table does not exist yet: the strict rule is the default."""
    try:
        return bool(await pg.fetchval("select de_presumed_phone from campaign_settings where id = 1"))
    except Exception:  # noqa: BLE001 — migration 096 not applied
        return False


PRESUMED_PREFIX = "Mutmaßliche Einwilligung (§ 7 UWG), Anlass: "


def _json(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


# ── Reference data and numbers ─────────────────────────────────────────

@router.get("/meta")
async def meta(_: dict = Depends(require_admin)):
    regions = await pg.fetch(
        "select country, region, count(*)::int as n from prospects "
        "where region is not null and duplicate_of is null group by 1, 2 order by 1, 3 desc")
    return {"categories": CATS, "statuses": STATUSES, "web_labels": WEB_LABELS,
            "activity_kinds": ACTIVITY_KINDS, "regions": regions,
            "sourcing_enabled": bool(os.environ.get("TREG_TOKEN"))}


@router.get("/builder/status")
async def builder_status(_: dict = Depends(require_admin)):
    """Whether "Build website" can run, and what is missing if not (names only)."""
    st = site_builder.status()
    # A Claude Code chat (scheduled task with an API trigger) is preferred:
    # it runs on the owner's subscription. The Managed Agent is the fallback.
    chat_missing = site_builder_chat.missing_config()
    st["chat_missing"] = chat_missing
    if not chat_missing:
        st.update(mode="chat", configured=True, missing=[])
    else:
        st["mode"] = "api" if st["configured"] else None
    try:
        ready = await pg.fetchval("select to_regclass('public.prospect_builds') is not null")
    except Exception:  # noqa: BLE001 — no database is reported like a missing table
        ready = False
    if not ready:
        st["missing"].append("database migration 023_prospect_builds.sql")
        st["configured"] = False
    else:
        try:
            st["limits"] = await site_builder.limits(pg)
            st["usage"] = await site_builder.usage(pg)
        except Exception:  # noqa: BLE001 — informational only
            pass
    return st


@router.get("/stats")
async def stats(f: Filters = Depends(), _: dict = Depends(require_admin)):
    row = await pg.fetchrow(f"""
        select count(*)::int as total,
               count(*) filter (where country = 'AT')::int as at,
               count(*) filter (where country = 'DE')::int as de,
               count(phone)::int as with_phone, count(email)::int as with_email,
               count(website)::int as with_website,
               count(*) filter (where sole_proprietor)::int as sole,
               count(*) filter (where next_follow_up <= current_date)::int as follow_due,
               count(*) filter (where consent_email_at is not null or consent_phone_at is not null)::int as consented,
               round(avg(fit))::int as avg_fit
        from prospects where {f.where}""", *f.args)

    # One scan for the three small breakdowns instead of three.
    groups = await pg.fetch(f"""
        select status, web_label, wave, count(*)::int as n from prospects where {f.where}
        group by grouping sets ((status), (web_label), (wave))""", *f.args)

    def group(col: str) -> dict:
        return {str(r[col]): r["n"] for r in groups if r[col] is not None}

    by_cat = await pg.fetch(f"""
        select category_key as key, count(*)::int as n,
               count(*) filter (where web_label in ('none','bad','lacking'))::int as weak_web,
               count(*) filter (where status not in ('new','not_interested','do_not_contact'))::int as worked,
               count(*) filter (where status = 'customer')::int as customers
        from prospects where {f.where} group by 1 order by 2 desc""", *f.args)
    by_region = await pg.fetch(f"""
        select country, coalesce(region, '–') as region, count(*)::int as n,
               count(*) filter (where web_label in ('none','bad','lacking'))::int as weak_web,
               count(*) filter (where status not in ('new','not_interested','do_not_contact'))::int as worked
        from prospects where {f.where} group by 1, 2 order by 3 desc limit 40""", *f.args)
    activity = await pg.fetch("""
        select to_char(date_trunc('day', created_at), 'YYYY-MM-DD') as day, kind, count(*)::int as n
        from prospect_activities where created_at > now() - interval '30 days' group by 1, 2 order by 1""")
    return {**row, "by_status": group("status"), "by_web": group("web_label"),
            "by_wave": group("wave"), "by_category": by_cat, "by_region": by_region,
            "activity": activity}


# ── Map ────────────────────────────────────────────────────────────────

@router.get("/bounds")
async def area_bounds(country: Optional[str] = Query(None, pattern="^(AT|DE)$"),
                      region: Optional[str] = None, city: Optional[str] = None,
                      _: dict = Depends(require_admin)):
    """The box the map should show for a chosen country, region or town.

    Only the place filters count: picking a trade must not move the map.
    The 2nd–98th percentile drops the odd business geocoded to the wrong end
    of the country, which would otherwise zoom the map right back out.
    """
    w = ["duplicate_of is null", "lat between 45 and 56", "lng between 5 and 18"]
    a: list[Any] = []
    if country:
        a.append(country); w.append(f"country = ${len(a)}")
    if region:
        a.append(_csv(region)); w.append(f"region = any(${len(a)}::text[])")
    if city and city.strip():
        a.append(f"%{city.strip()}%"); n1 = len(a)
        a.append(f"{city.strip()}%"); n2 = len(a)
        w.append(f"(city ilike ${n1} or postal_code like ${n2})")
    row = await pg.fetchrow(f"""
        select count(*)::int as n,
               percentile_cont(0.02) within group (order by lat)::float8 as south,
               percentile_cont(0.98) within group (order by lat)::float8 as north,
               percentile_cont(0.02) within group (order by lng)::float8 as west,
               percentile_cont(0.98) within group (order by lng)::float8 as east
        from prospects where {" and ".join(w)}""", *a)
    if not row or not row["n"]:
        return None
    return dict(row)


@router.get("/map")
async def map_data(zoom: int = Query(7, ge=3, le=19), f: Filters = Depends(),
                   _: dict = Depends(require_admin)):
    """Heat cells for the whole view, plus individual markers once zoomed in.

    The heat layer never ships one point per business: the database bins them
    to a grid that gets finer with the zoom level, so a view of all of
    Germany is a few thousand cells rather than a hundred thousand rows.
    """
    prec = 1 if zoom <= 6 else 2 if zoom <= 10 else 3
    cells = await pg.fetch(f"""
        select round(lat, {prec})::float8 as lat, round(lng, {prec})::float8 as lng, count(*)::int as n
        from prospects where {f.where} and lat between 45 and 56 and lng between 5 and 18
        group by 1, 2 limit 20000""", *f.args)
    total = sum(c["n"] for c in cells)
    points: list[dict] = []
    if zoom >= 11 and total <= 2500:
        points = await pg.fetch(f"""
            select id::text as id, ref_code, name, lat::float8 as lat, lng::float8 as lng, web_label, status,
                   category_key, fit, city, phone, rating::float8 as rating, review_count, domain,
                   (website is not null) as has_website, do_not_contact,
                   exists(select 1 from prospect_demos dm where dm.prospect_id = prospects.id
                          and {sales.demo_live_sql("dm")}) as has_demo
            from prospects where {f.where} and lat is not null limit 2500""", *f.args)
    return {"total": total, "cells": [[c["lat"], c["lng"], c["n"]] for c in cells], "points": points}


# ── List, export ───────────────────────────────────────────────────────

SORTS = {
    "fit": "fit desc, review_count desc nulls last",
    "name": "name asc",
    "city": "city asc nulls last, name asc",
    "rating": "rating desc nulls last, review_count desc nulls last",
    "reviews": "review_count desc nulls last",
    "web": "web_score asc nulls first",
    "follow_up": "next_follow_up asc nulls last",
    "activity": "last_activity_at desc nulls last",
    "newest": "created_at desc",
    "priority": "priority desc, fit desc",
}


@router.get("/list")
async def list_prospects(f: Filters = Depends(),
                         sort: str = Query("fit"),
                         page: int = Query(1, ge=1),
                         per_page: int = Query(50, ge=1, le=200),
                         _: dict = Depends(require_admin)):
    order = SORTS.get(sort, SORTS["fit"])
    total = await pg.fetchval(f"select count(*) from prospects where {f.where}", *f.args)
    args = f.args + [per_page, (page - 1) * per_page]
    rows = await pg.fetch(
        f"select {_list_cols()} from prospects where {f.where} order by {order}, id "
        f"limit ${len(args) - 1} offset ${len(args)}", *args)
    return {"total": total, "page": page, "per_page": per_page, "rows": rows}


@router.get("/export.csv")
async def export_csv(f: Filters = Depends(), limit: int = Query(20000, ge=1, le=50000),
                     _: dict = Depends(require_admin)):
    """The filtered list as CSV, for a mail-merge of letters or a call sheet.

    Objections are never exported, whatever the filter says, and the consent
    and source columns travel with every row so the file can stand on its own
    if anyone asks where an address came from.
    """
    cols = ["name", "category_key", "street", "postal_code", "city", "region", "country", "phone",
            "email", "website", "rating", "review_count", "legal_form", "sole_proprietor",
            "web_label", "web_score", "fit", "status", "priority", "next_follow_up", "notes",
            "consent_email_at", "email_consent_address", "consent_phone_at", "source", "source_query",
            "collected_at"]
    # An e-mail consent is for one address (migration 096): the file names
    # it next to the date, and a consent without an address (recorded before
    # 096) is no consent for a mail-merge.
    sel = {"email": "email::text as email",
           "email_consent_address": "email_consent_address::text as email_consent_address",
           "consent_email_at": "case when email_consent_address is not null then consent_email_at end "
                               "as consent_email_at"}
    rows = await pg.fetch(
        f"select {', '.join(sel.get(c, c) for c in cols)} "
        f"from prospects where {f.where} and not do_not_contact and status <> 'do_not_contact' "
        f"order by fit desc, id "
        f"limit ${len(f.args) + 1}", *f.args, limit)
    from services import csv_safe
    buf = io.StringIO()
    buf.write("﻿")                     # Excel reads UTF-8 only with a BOM
    wr = csv.writer(buf, delimiter=";")
    wr.writerow(cols)
    for r in rows:
        # Scraped names and notes are outside text; no formulas (services.csv_safe).
        wr.writerow(csv_safe.row(["" if r[c] is None else r[c] for c in cols]))
    buf.seek(0)
    name = f"prospects-{date.today().isoformat()}.csv"
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ── Follow-ups ─────────────────────────────────────────────────────────

@router.get("/followups")
async def followups(_: dict = Depends(require_admin)):
    rows = await pg.fetch(
        f"select {_list_cols()}, notes from prospects where next_follow_up is not null "
        "and not do_not_contact and next_follow_up <= current_date + 14 "
        "order by next_follow_up asc, priority desc limit 200")
    return {"rows": rows}


# ── Suppressions (objections) ──────────────────────────────────────────

class SuppressionIn(BaseModel):
    kind: str = Field(pattern="^(domain|email|phone|place_id)$")
    value: str = Field(min_length=3, max_length=300)
    reason: Optional[str] = Field(default=None, max_length=500)
    # A phone written nationally ("01 555 0009") is read in this country.
    country: str = Field(default="AT", pattern="^(AT|DE)$")


_digits = guard.digits


@router.get("/suppressions")
async def list_suppressions(q: Optional[str] = Query(None, max_length=200),
                            kind: Optional[str] = Query(None, pattern="^(domain|email|phone|place_id)$"),
                            page: int = Query(1, ge=1), per_page: int = Query(100, ge=1, le=500),
                            _: dict = Depends(require_admin)):
    """The block list, searchable and paged (it used to stop at 500 rows)."""
    w, a = ["true"], []
    if q and q.strip():
        term = q.strip().lower()
        a.append(f"%{term}%")
        cond = f"(value ilike ${len(a)} or reason ilike ${len(a)}"
        if _digits(term) and len(_digits(term)) >= 3 and not re.search(r"[a-z@]", term):
            # Phones are stored as E.164 (+4315550009): a national "01 555"
            # is found without its leading zero.
            a.append(f"%{_digits(term).lstrip('0') or _digits(term)}%")
            cond += f" or (kind = 'phone' and value like ${len(a)})"
        w.append(cond + ")")
    if kind:
        a.append(kind); w.append(f"kind = ${len(a)}")
    cond = " and ".join(w)
    total = await pg.fetchval(f"select count(*) from prospect_suppressions where {cond}", *a)
    a2 = a + [per_page, (page - 1) * per_page]
    rows = await pg.fetch(
        f"select id::text as id, kind, value, reason, created_at, (value like 'h:%') as hashed "
        f"from prospect_suppressions where {cond} order by created_at desc, id "
        f"limit ${len(a2) - 1} offset ${len(a2)}", *a2)
    return {"rows": rows, "total": total, "page": page, "per_page": per_page}


@router.post("/suppressions")
async def add_suppression(body: SuppressionIn, _: dict = Depends(require_admin)):
    value = body.value.strip().lower()
    if body.kind == "domain":
        value = re.sub(r"^(https?://)?(www\.)?", "", value).split("/")[0]
    elif body.kind == "phone":
        value = guard.phone_e164(value, body.country) or ""
    if body.kind == "domain" and value in guard.SHARED_HOSTS:
        raise HTTPException(422, "A mail provider or shared host is used by many businesses – block the "
                                 "address instead")
    if len(value) < 3:
        raise HTTPException(422, "value too short")
    async with pg.transaction() as con:
        # Counted before the insert: the insert's trigger blocks them.
        hit = await con.fetchrow(
            "select count(*) as matched, count(*) filter (where not do_not_contact) as blocked from prospects "
            "where id in (select prospect_suppression_targets($1, $2))", body.kind, value)
        await con.execute(
            "insert into prospect_suppressions (kind, value, reason) values ($1, $2, $3) "
            "on conflict (kind, value) do update set reason = coalesce(excluded.reason, prospect_suppressions.reason)",
            body.kind, value, body.reason)
    # `value` is what was stored (a phone as E.164): an entry that matches no
    # business is shown with it, so a typo is visible at once.
    return {"ok": True, "kind": body.kind, "value": value,
            "prospects_matched": int(hit["matched"] or 0), "prospects_blocked": int(hit["blocked"] or 0)}


@router.delete("/suppressions/{sid}")
async def delete_suppression(sid: str, _: dict = Depends(require_admin)):
    await pg.execute("delete from prospect_suppressions where id = $1::uuid", sid)
    return {"ok": True}


# ── Saved views ────────────────────────────────────────────────────────

class ViewIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    filters: dict


@router.get("/views")
async def list_views(_: dict = Depends(require_admin)):
    rows = await pg.fetch("select id::text as id, name, filters, created_at from prospect_views order by name")
    for r in rows:
        r["filters"] = _json(r["filters"]) or {}
    return {"rows": rows}


@router.post("/views")
async def save_view(body: ViewIn, _: dict = Depends(require_admin)):
    vid = await pg.fetchval(
        "insert into prospect_views (name, filters) values ($1, $2::jsonb) returning id::text",
        body.name.strip(), json.dumps(body.filters))
    return {"id": vid}


@router.delete("/views/{vid}")
async def delete_view(vid: str, _: dict = Depends(require_admin)):
    await pg.execute("delete from prospect_views where id = $1::uuid", vid)
    return {"ok": True}


# ── Sourcing: coverage and the console ─────────────────────────────────

@router.get("/runs")
async def runs(country: Optional[str] = Query(None, pattern="^(AT|DE)$"),
               capped: Optional[bool] = None,
               page: int = Query(1, ge=1), per_page: int = Query(50, ge=1, le=200),
               _: dict = Depends(require_admin)):
    w, a = ["true"], []
    if country:
        a.append(country); w.append(f"country = ${len(a)}")
    if capped is not None:
        w.append("capped" if capped else "not capped")
    cond = " and ".join(w)
    summary = await pg.fetchrow(f"""
        select count(*)::int as queries, coalesce(sum(result_count), 0)::int as results,
               coalesce(sum(new_count), 0)::int as new, coalesce(sum(cost_micro), 0)::bigint as cost_micro,
               count(*) filter (where capped)::int as capped, count(distinct area)::int as areas,
               max(created_at) as last_run
        from prospect_source_runs where {cond}""", *a)
    by_cat = await pg.fetch(f"""
        select category_key as key, country, count(*)::int as queries, sum(result_count)::int as results,
               sum(new_count)::int as new, count(*) filter (where capped)::int as capped
        from prospect_source_runs where {cond} group by 1, 2 order by 4 desc""", *a)
    a2 = a + [per_page, (page - 1) * per_page]
    rows = await pg.fetch(f"""
        select id::text as id, category_key, term, area, country, result_count, new_count, capped,
               cost_micro, created_at
        from prospect_source_runs where {cond} order by created_at desc
        limit ${len(a2) - 1} offset ${len(a2)}""", *a2)
    return {"summary": summary, "by_category": by_cat, "rows": rows}


_LEGAL = [
    (r"\bgmbh\s*&\s*co\.?\s*kg\b", "GmbH & Co KG", False), (r"\bgmbh\b|\bgesmbh\b|\bges\.?\s?m\.?\s?b\.?\s?h\b", "GmbH", False),
    (r"\bug\b", "UG", False), (r"\bag\b", "AG", False), (r"\bkg\b", "KG", False),
    (r"\bog\b", "OG", False), (r"\bohg\b", "OHG", False), (r"\bgbr\b", "GbR", False),
    (r"\be\.?\s?u\.?(\s|$)", "e.U.", True), (r"\be\.?\s?k\.?(\s|$)", "e.K.", True),
    (r"\b(inh\.|inhaber)\b", "Einzelunternehmen", True),
]


def _legal_form(name: str):
    low = name.lower()
    for pat, form, sole in _LEGAL:
        if re.search(pat, low):
            return form, sole
    return None, None


def _domain(url: Optional[str]) -> Optional[str]:
    if not url or webscore.is_social(url):
        return None
    m = re.match(r"^(?:https?://)?(?:www\.)?([^/:?#]+)", url.strip().lower())
    return m.group(1) if m else None


INGEST_SQL = """
with ins as (
  insert into prospects (source, place_id, cid, name, category_key, category_keys, wave,
    gmaps_category, gmaps_categories, address, street, postal_code, city, region, country,
    lat, lng, phone, website, domain, rating, review_count, business_status,
    legal_form, sole_proprietor, web_label, source_query, do_not_contact, status)
  select 'google_maps', r->>'place_id', r->>'cid', r->>'name', r->>'category_key',
    array[r->>'category_key'], (r->>'wave')::smallint, r->>'gmaps_category',
    case when jsonb_typeof(r->'gmaps_categories') = 'array'
         then array(select jsonb_array_elements_text(r->'gmaps_categories')) end,
    r->>'address', r->>'street', r->>'postal_code', r->>'city', r->>'region', r->>'country',
    (r->>'lat')::numeric, (r->>'lng')::numeric, r->>'phone', r->>'website', r->>'domain',
    (r->>'rating')::numeric, (r->>'review_count')::int, r->>'business_status',
    r->>'legal_form', (r->>'sole_proprietor')::boolean,
    case when r->>'website' is null then 'none' else 'pending' end, r->>'source_query',
    s.hit is not null, case when s.hit is not null then 'do_not_contact' else 'new' end
  from jsonb_array_elements($1::jsonb) r
  left join lateral (
    select 1 as hit from prospect_suppressions x
    where (x.kind = 'place_id' and x.value = r->>'place_id')
       or (x.kind = 'domain' and x.value = r->>'domain')
       or (x.kind = 'phone' and x.value = regexp_replace(coalesce(r->>'phone', ''), '\\D', '', 'g'))
    limit 1) s on true
  where r->>'place_id' is not null and r->>'name' is not null
  on conflict (place_id) do update set
    category_keys = array(select distinct unnest(prospects.category_keys || excluded.category_keys)),
    category_key  = case when excluded.wave < prospects.wave then excluded.category_key else prospects.category_key end,
    wave          = least(prospects.wave, excluded.wave),
    rating        = coalesce(excluded.rating, prospects.rating),
    review_count  = coalesce(excluded.review_count, prospects.review_count)
  returning (xmax = 0) as is_new
) select count(*) filter (where is_new)::int as new, count(*)::int as total from ins
"""


class SourceIn(BaseModel):
    category_key: str
    area: str = Field(min_length=2, max_length=120)
    country: str = Field(pattern="^(AT|DE)$")
    region: Optional[str] = Field(default=None, max_length=60)


@router.post("/source")
async def source_area(body: SourceIn, _: dict = Depends(require_admin)):
    """Search one trade in one place on Google Maps and add what comes back.

    One paid lookup (a fraction of a cent) through treg; needs TREG_TOKEN in
    the environment. Businesses already in the list are not duplicated, only
    tagged with the additional trade.
    """
    import httpx

    token = os.environ.get("TREG_TOKEN")
    if not token:
        raise HTTPException(503, "TREG_TOKEN is not set – add it in the Vercel project settings")
    cat = CAT_BY_KEY.get(body.category_key)
    if not cat:
        raise HTTPException(422, "unknown category")
    term = cat["term_at"] if body.country == "AT" else cat["term_de"]
    area = body.area.strip()
    if not re.search(r"(Österreich|Deutschland|Austria|Germany)\s*$", area, re.I):
        area += ", Österreich" if body.country == "AT" else ", Deutschland"
    async with httpx.AsyncClient(timeout=50) as c:
        r = await c.post(TREG_MAPS, json={"query": term, "location": area, "limit": 100},
                         headers={"X-Treg-Token": token})
    if r.status_code == 402:
        raise HTTPException(402, "treg balance is used up")
    if r.status_code != 200:
        raise HTTPException(502, f"treg answered {r.status_code}")
    found = r.json().get("rows") or []
    rows, seen = [], set()
    for x in found:
        pid = x.get("place_id")
        if not pid or pid in seen or not x.get("name"):
            continue
        if x.get("business_status") and x["business_status"] != "operational":
            continue
        if x.get("country") and x["country"] != body.country:
            continue
        seen.add(pid)
        form, sole = _legal_form(x["name"])
        rows.append({
            "place_id": pid, "name": x["name"][:300],
            "category_key": cat["key"], "wave": cat["wave"],
            "gmaps_category": x.get("category"),
            "address": x.get("address"), "street": x.get("street"),
            "postal_code": x.get("postal_code"), "city": x.get("city"),
            "region": body.region, "country": body.country,
            "lat": x.get("latitude"), "lng": x.get("longitude"),
            "phone": x.get("phone"), "website": x.get("website"), "domain": _domain(x.get("website")),
            "rating": x.get("rating"), "review_count": x.get("review_count"),
            "business_status": x.get("business_status"),
            "legal_form": form, "sole_proprietor": sole, "source_query": f"{term} · {area}",
        })
    cost = int(r.headers.get("X-Treg-Cost-Micro") or 0)
    async with pg.transaction() as con:
        res = await con.fetchrow(INGEST_SQL, json.dumps(rows))
        await con.execute("""
            insert into prospect_source_runs (category_key, term, area, country, result_count, new_count, capped, cost_micro)
            values ($1, $2, $3, $4, $5, $6, $7, $8)
            on conflict (term, area, country) do update set result_count = excluded.result_count,
              new_count = excluded.new_count, capped = excluded.capped,
              cost_micro = prospect_source_runs.cost_micro + excluded.cost_micro, created_at = now()""",
            cat["key"], term, area, body.country, len(found), res["new"], len(found) >= 100, cost)
    return {"found": len(found), "kept": len(rows), "new": res["new"], "capped": len(found) >= 100,
            "cost_usd": cost / 1_000_000, "term": term, "area": area}


# ── Manual add, bulk change ────────────────────────────────────────────

class ProspectIn(BaseModel):
    name: str = Field(min_length=2, max_length=300)
    category_key: str
    # Required and never defaulted: the country decides what the law allows
    # (an Austrian business filed as DE showed calls as allowed).
    country: str = Field(pattern="^(AT|DE)$")
    street: Optional[str] = Field(default=None, max_length=200)
    postal_code: Optional[str] = Field(default=None, max_length=10)
    city: Optional[str] = Field(default=None, max_length=120)
    region: Optional[str] = Field(default=None, max_length=60)
    phone: Optional[str] = Field(default=None, max_length=60)
    email: Optional[str] = Field(default=None, max_length=200)
    website: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=10000)


def _address(street: Optional[str], postal: Optional[str], city: Optional[str]) -> Optional[str]:
    """The one-line address, in the form Google gives it ("Street 1, 1010 Wien")."""
    town = " ".join(x for x in (postal, city) if x)
    return ", ".join(x for x in (street, town) if x) or None


def _clean(v: Optional[str]) -> Optional[str]:
    return (v or "").strip() or None


@router.post("")
async def create_prospect(body: ProspectIn, _: dict = Depends(require_admin)):
    cat = CAT_BY_KEY.get(body.category_key)
    if not cat:
        raise HTTPException(422, "unknown category")
    form, sole = _legal_form(body.name)
    street, postal, city = _clean(body.street), _clean(body.postal_code), _clean(body.city)
    website = _clean(body.website)
    pid = await pg.fetchval("""
        insert into prospects (source, name, category_key, category_keys, wave, street, postal_code, city,
          region, country, phone, email, website, domain, notes, legal_form, sole_proprietor, web_label,
          source_query, address)
        values ('manual', $1, $2, array[$2], $3, $4, $5, $6, $7, $8, $9, nullif($10, '')::citext, $11, $12,
          $13, $14, $15, case when $11::text is null then 'none' else 'pending' end, 'added by hand', $16)
        returning id::text""",
        body.name.strip(), cat["key"], cat["wave"], street, postal, city, _clean(body.region),
        body.country, _clean(body.phone), (body.email or "").strip().lower(), website,
        _domain(website), _clean(body.notes), form, sole, _address(street, postal, city))
    if pid is None:
        # The insert trigger refused it: this business was erased at its own
        # request, and its identifiers are kept (hashed) only to keep it out.
        raise HTTPException(409, "This business asked for its data to be erased and cannot be added again")
    admin_audit.note(target_id=pid)
    return {"id": pid}


class BulkIn(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    status: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=0, le=3)
    next_follow_up: Optional[date] = None
    clear_follow_up: bool = False


@router.post("/bulk")
async def bulk(body: BulkIn, admin: dict = Depends(require_admin)):
    if body.status and body.status not in STATUSES:
        raise HTTPException(422, "unknown status")
    if body.status == "do_not_contact":
        # A bulk objection is an objection: block-list rows and log entries
        # for each business, the same as one recorded in the drawer.
        async with pg.transaction() as con:
            n = await guard.record_objection(con, body.ids, admin.get("id"), note="Widerspruch eingetragen (Sammelaktion)")
            if body.priority is not None or body.next_follow_up or body.clear_follow_up:
                await con.execute(
                    "update prospects set priority = coalesce($2, priority), "
                    "next_follow_up = case when $4 then null else coalesce($3, next_follow_up) end "
                    "where id = any($1::uuid[])", body.ids, body.priority, body.next_follow_up,
                    bool(body.clear_follow_up and not body.next_follow_up))
        return {"updated": n, "skipped_blocked": 0}
    sets, args = [], [body.ids]
    if body.status:
        args.append(body.status); sets.append(f"status = ${len(args)}")
        sets.append("last_activity_at = now()")
    if body.priority is not None:
        args.append(body.priority); sets.append(f"priority = ${len(args)}")
    if body.next_follow_up:
        args.append(body.next_follow_up); sets.append(f"next_follow_up = ${len(args)}")
    elif body.clear_follow_up:
        sets.append("next_follow_up = null")
    if not sets:
        raise HTTPException(422, "nothing to change")
    # Objectors are left alone: a status change must not move a business out
    # of its block (the database would refuse to anyway), and saying how many
    # were skipped beats a count that silently does not add up.
    async with pg.transaction() as con:
        changed = await con.fetch(
            f"update prospects set {', '.join(sets)} where id = any($1::uuid[]) and not do_not_contact "
            "returning id", *args)
        if body.status and changed:
            await con.execute(
                "insert into prospect_activities (prospect_id, kind, outcome, created_by) "
                "select unnest($1::uuid[]), 'status', $2, $3::uuid", [r["id"] for r in changed],
                body.status, admin["id"])
    return {"updated": len(changed), "skipped_blocked": len(set(body.ids)) - len(changed)}


_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                     "Chrome/131.0 Safari/537.36 ServiceMarketProspector/1.0 (+https://servicemarket.at)",
       "Accept-Language": "de-AT,de;q=0.9"}


def _slim(checks: dict) -> dict:
    return {k: v for k, v in checks.items() if v not in (False, None) and k != "final_url"}


async def _score_site(client, website: Optional[str]) -> tuple[str, Optional[int], dict, list[str]]:
    """Fetch one website and rate it. Never raises: a failure is the finding."""
    url = webscore.normalise_url(website or "")
    if not url or webscore.is_social(url):
        return "none", None, {"social_only": bool(url)}, []
    try:
        t0 = time.time()
        r = await client.get(url)
        ms = int((time.time() - t0) * 1000)
        if r.status_code >= 400 or not r.text.strip():
            blocked = r.status_code in (401, 403, 406, 429, 503)
            return "unreachable", (None if blocked else 0), {"http_status": r.status_code, "blocked": blocked}, []
        if webscore.is_social(str(r.url)):
            return "none", None, {"social_only": True}, []
        extra = ""
        for sub in webscore.find_subpages(r.text, str(r.url)):
            try:
                extra += "\n" + (await client.get(sub)).text[:400_000]
            except Exception:  # noqa: BLE001
                pass
        res = webscore.analyse(str(r.url), r.text[:700_000], extra, ms)
        return res["label"], res["score"], _slim(res["checks"]), res["emails"]
    except Exception as exc:  # noqa: BLE001 — any network failure is the finding
        if safe_fetch.is_blocked(exc):
            # A private or loopback address (or a redirect to one): never fetched.
            return "unreachable", None, {"blocked_address": True, "error": "Private address"}, []
        if safe_fetch.is_tls_error(exc):
            # Verification stays on. Visitors get a browser warning on such a
            # site, so it counts as broken; the content is not scored.
            return "bad", None, {"tls_invalid": True, "error": "TLS invalid"}, []
        return "unreachable", 0, {"error": type(exc).__name__}, []


_SCORE_SQL = (
    "update prospects set web_label = $2, web_score = $3, web_checks = $4::jsonb, web_checked_at = now(), "
    "email = coalesce(email, $5::citext), emails = case when cardinality($6::text[]) > 0 then $6 else emails end "
    "where id = $1::uuid")


@router.post("/check-websites")
async def check_websites(f: Filters = Depends(), limit: int = Query(20, ge=1, le=30),
                         _: dict = Depends(require_admin)):
    """Rate the next few unchecked websites inside the current filter.

    The page calls this in a loop and shows the count going down, so a slice
    of the list ("painters in Munich") can be checked on demand without a
    batch job. Small batches on purpose: the function has sixty seconds.
    """
    import asyncio
    import httpx

    rows = await pg.fetch(
        f"select id::text as id, website from prospects where {f.where} and web_label = 'pending' "
        f"and website is not null order by fit desc, id limit ${len(f.args) + 1}", *f.args, limit)
    done: list[tuple] = []
    if rows:
        async with safe_fetch.client(timeout=httpx.Timeout(9, connect=5), follow_redirects=True,
                                     headers=_UA, max_redirects=5) as c:
            async def one(r: dict):
                try:
                    return await asyncio.wait_for(_score_site(c, r["website"]), 22)
                except Exception:  # noqa: BLE001 — includes the timeout
                    return "unreachable", 0, {"error": "Timeout"}, []
            results = await asyncio.gather(*(one(r) for r in rows))
        done = [(r["id"], lab, sc, json.dumps(ch), em[0] if em else None, em)
                for r, (lab, sc, ch, em) in zip(rows, results)]
        async with pg.transaction() as con:
            await con.executemany(_SCORE_SQL, done)
    remaining = await pg.fetchval(
        f"select count(*) from prospects where {f.where} and web_label = 'pending' and website is not null",
        *f.args)
    tally: dict[str, int] = {}
    for d in done:
        tally[d[1]] = tally.get(d[1], 0) + 1
    return {"checked": len(done), "remaining": remaining, "labels": tally}



# ── One prospect ───────────────────────────────────────────────────────

async def _load(pid: str) -> dict:
    try:
        p = await pg.fetchrow(
            "select p.*, p.id::text as id, p.email::text as email, p.lat::float8 as lat, p.lng::float8 as lng, "
            "p.rating::float8 as rating, p.directory_id::text as directory_id, "
            "p.duplicate_of::text as duplicate_of from prospects p where p.id = $1::uuid", pid)
    except Exception:
        p = None
    if not p:
        raise HTTPException(404, "Prospect not found")
    p["web_checks"] = _json(p.get("web_checks"))
    # A site in the customer-sites registry keeps the demos (prospect_sales).
    p["has_site"] = bool(await sales.sites_ready(pg) and await pg.fetchval(
        "select 1 from customer_sites where prospect_id = $1::uuid limit 1", pid))
    p.pop("invite_hash", None)
    p.pop("id_keys", None)  # index keys (migration 075), not data about the business
    return p


@router.get("/{pid}")
async def get_prospect(pid: str, _: dict = Depends(require_admin)):
    p = await _load(pid)
    acts = await pg.fetch(
        "select a.id::text as id, a.kind, a.outcome, a.body, a.created_at, u.name as by_name "
        "from prospect_activities a left join users u on u.id = a.created_by "
        "where a.prospect_id = $1::uuid order by a.created_at desc limit 200", pid)
    twins = await pg.fetch(
        "select id::text as id, name, city, source from prospects where duplicate_of = $1::uuid limit 10", pid)
    # A business that bought keeps its demos past the 60 days (the purge
    # skips them), so they stay listed, marked as kept instead of a date.
    kept = sales.demo_kept(p)
    kept_reason = sales.demo_kept_reason(p)
    try:
        demos = await pg.fetch(
            "select id::text as id, kind, title, created_at, delete_after, "
            "round(length(html) / 1024.0)::int as size_kb, (share_hash is not null) as shared, "
            "share_expires_at, share_viewed_at from prospect_demos "
            "where prospect_id = $1::uuid and ($2::boolean or delete_after >= current_date) "
            "order by kind desc, created_at", pid, kept)
    except Exception:  # noqa: BLE001 — migration 073 not applied
        demos = await pg.fetch(
            "select id::text as id, kind, title, created_at, delete_after, "
            "round(length(html) / 1024.0)::int as size_kb from prospect_demos "
            "where prospect_id = $1::uuid and ($2::boolean or delete_after >= current_date) "
            "order by kind desc, created_at", pid, kept)
    for m in demos:
        m["kept"] = kept
        m["kept_reason"] = kept_reason
    account = None
    if p.get("user_id"):
        account = await pg.fetchrow(
            "select u.id::text as id, u.email::text as email, u.name, u.created_at, u.onboarding_complete, "
            "pp.business_name, pp.plan_tier from users u left join pro_profiles pp on pp.user_id = u.id "
            "where u.id = $1::uuid", str(p["user_id"]))
    cat = CAT_BY_KEY.get(p["category_key"], {})
    try:
        build = site_builder.public(await site_builder.PgJobStore(pg).latest(pid))
    except Exception:  # noqa: BLE001 — migration 023 not applied yet
        build = None
    optins = await optin.latest([pid])
    return {"prospect": p, "activities": acts, "channels": channels(p, await de_presumed_phone()),
            "optin": optins.get(pid), "objection_grace_days": outreach.objection_grace_days(),
            "duplicates": twins, "demos": demos,
            "build": build, "account": account,
            "category": {"key": p["category_key"], "label": cat.get("label", p["category_key"]),
                         "group": cat.get("group")}}


class ProspectPatch(BaseModel):
    status: Optional[str] = None
    priority: Optional[int] = Field(default=None, ge=0, le=3)
    next_follow_up: Optional[date] = None
    clear_follow_up: bool = False
    notes: Optional[str] = Field(default=None, max_length=10000)
    phone: Optional[str] = Field(default=None, max_length=60)
    email: Optional[str] = Field(default=None, max_length=200)
    website: Optional[str] = Field(default=None, max_length=500)
    category_key: Optional[str] = None
    do_not_contact: Optional[bool] = None
    consent_email: Optional[bool] = None
    consent_phone: Optional[bool] = None
    art14_notified: Optional[bool] = None
    sole_proprietor: Optional[bool] = None
    country: Optional[str] = Field(default=None, pattern="^(AT|DE)$")
    street: Optional[str] = Field(default=None, max_length=200)
    postal_code: Optional[str] = Field(default=None, max_length=10)
    city: Optional[str] = Field(default=None, max_length=120)
    region: Optional[str] = Field(default=None, max_length=60)
    # The owner's name, for the salutation in campaign letters (migration 094).
    owner_name: Optional[str] = Field(default=None, max_length=120)


def _clear_returned(cur: dict, sets: list, log: list, why: str) -> bool:
    """A returned letter (migration 102) stopped every postal step to this
    business until its address is corrected: this is the correction."""
    if not cur.get("letter_returned_at"):
        return False
    sets.append("letter_returned_at = null, letter_returned_note = null")
    log.append(("note", "letter_returned_cleared",
                f"Rücksendung erledigt: {why}, Briefe und Postkarten gehen wieder hinaus"))
    return True


@router.patch("/{pid}")
async def patch_prospect(pid: str, body: ProspectPatch, request: Request, admin: dict = Depends(require_admin)):
    cur = await _load(pid)
    data = body.model_dump(exclude_unset=True)
    sets: list[str] = []
    args: list[Any] = [pid]
    log: list[tuple[str, str, Optional[str]]] = []
    # The e-mail consent recorded here waits for its confirmation through the
    # link sent to that address (double opt-in, migration 105).
    has_optin = "email_optin_confirmed_at" in cur
    optin_addr: Optional[str] = None
    optin_withdrawn = False

    def put(col: str, val: Any, cast: str = "") -> None:
        args.append(val)
        sets.append(f"{col} = ${len(args)}{cast}")

    lifting = data.get("do_not_contact") is False and guard.blocked(cur)
    objecting = (data.get("do_not_contact") is True or data.get("status") == "do_not_contact") \
        and not guard.blocked(cur)
    if "status" in data and data["status"] != cur["status"] and data["status"] != "do_not_contact":
        if data["status"] not in STATUSES:
            raise HTTPException(422, "unknown status")
        if guard.blocked(cur) and not lifting:
            raise HTTPException(409, "This business objected – lift the block first to change its stage")
        put("status", data["status"])
        log.append(("status", data["status"], f"{cur['status']} → {data['status']}"))
    if data.get("priority") is not None:
        put("priority", data["priority"])
    if data.get("next_follow_up"):
        put("next_follow_up", data["next_follow_up"])
    elif data.get("clear_follow_up"):
        sets.append("next_follow_up = null")
    if "notes" in data:
        put("notes", data["notes"] or None)
    if "phone" in data:
        put("phone", (data["phone"] or "").strip() or None)
    if "email" in data:
        put("email", (data["email"] or "").strip().lower() or None, "::citext")
    if "website" in data:
        site = (data["website"] or "").strip() or None
        put("website", site)
        put("domain", _domain(site))
        if site != cur.get("website"):
            sets.append("web_label = " + ("'pending'" if site else "'none'"))
            sets.append("web_score = null, web_checks = null, web_checked_at = null")
    if data.get("category_key"):
        cat = CAT_BY_KEY.get(data["category_key"])
        if not cat:
            raise HTTPException(422, "unknown category")
        put("category_key", cat["key"])
        put("wave", cat["wave"])
        sets.append(f"category_keys = array(select distinct unnest(category_keys || ${len(args) - 1}::text))")
    if "sole_proprietor" in data:
        put("sole_proprietor", data["sole_proprietor"])
    # Address and country: a business filed under the wrong country got the
    # wrong contact rules, and nothing could correct it.
    place = {k: _clean(data[k]) for k in ("street", "postal_code", "city") if k in data}
    returned_cleared = False
    if any(place[k] != cur.get(k) for k in place):
        for k, v in place.items():
            put(k, v)
        merged = {k: place.get(k, cur.get(k)) for k in ("street", "postal_code", "city")}
        put("address", _address(merged["street"], merged["postal_code"], merged["city"]))
        # Google's pin belonged to the old address; a stale pin misleads more
        # than none (the map shows the business again after a rescore/import).
        sets.append("lat = null, lng = null")
        log.append(("note", "address", "Adresse geändert: " + (_address(
            cur.get("street"), cur.get("postal_code"), cur.get("city")) or "–") + " → " + (_address(
            merged["street"], merged["postal_code"], merged["city"]) or "–")))
        returned_cleared = _clear_returned(cur, sets, log, "Adresse berichtigt")
    if "region" in data and _clean(data["region"]) != cur.get("region"):
        put("region", _clean(data["region"]))
    if "owner_name" in data:
        put("owner_name", _clean(data["owner_name"]))
    new_country = data.get("country")
    if new_country and new_country != cur["country"]:
        # The number carries the country (43/… or 49/…) and is unique per
        # country, so a business moved to the other country gets the next
        # number there, in the same statement. The old one stays in the log.
        n = await pg.fetchval("select nextval($1::regclass)",
                              "prospects_ref_de_seq" if new_country == "DE" else "prospects_ref_at_seq")
        town = place.get("city", cur.get("city"))
        addr = _address(*(place.get(k, cur.get(k)) for k in ("street", "postal_code", "city"))) \
            if place else cur.get("address")
        code = await pg.fetchval("select prospect_ref_code($1, $2, $3, $4)", new_country, town, addr, n)
        put("country", new_country)
        put("ref_no", n)
        put("ref_code", code)
        log.append(("note", "country", f"Land geändert: {cur['country']} → {new_country}; "
                                       f"Nummer {cur.get('ref_code')} → {code}"))
        # The country is part of the postal address: a letter that came
        # back to the old one may reach the corrected one.
        if not returned_cleared:
            returned_cleared = _clear_returned(cur, sets, log, "Land berichtigt")
    for key, col, label in (("consent_email", "consent_email_at", "E-Mail"),
                            ("consent_phone", "consent_phone_at", "Telefon")):
        if key in data and data[key] is not None and bool(cur.get(col)) != data[key]:
            if key == "consent_email":
                # Consent is for one address (migration 096): the address this
                # request stores, else the one stored now. Bound as a value:
                # in the same UPDATE a column reference would read the old
                # row, and a new address would get the old one's consent.
                if data[key]:
                    addr = ((data.get("email") or "").strip().lower() or None) if "email" in data \
                        else (str(cur.get("email") or "").strip().lower() or None)
                    if not addr:
                        raise HTTPException(422, "Store the e-mail address first: a consent is given for one address")
                    put("email_consent_address", addr, "::text")
                    label = f"E-Mail an {addr} (gilt für Kampagnen-E-Mails, sobald sie über den dorthin gesendeten Link bestätigt ist)"
                    if has_optin:
                        sets.append("email_optin_confirmed_at = null")
                        optin_addr = addr
                else:
                    sets.append("email_consent_address = null")
                    if has_optin:
                        sets.append("email_optin_confirmed_at = null")
                        optin_withdrawn = True
            sets.append(f"{col} = " + ("now()" if data[key] else "null"))
            log.append(("consent", "granted" if data[key] else "withdrawn",
                        f"Einwilligung für {label} {'eingetragen' if data[key] else 'widerrufen'}"))
    if "art14_notified" in data and data["art14_notified"] is not None \
            and bool(cur.get("art14_notified_at")) != data["art14_notified"]:
        sets.append("art14_notified_at = " + ("now()" if data["art14_notified"] else "null"))
        log.append(("note", "art14", "Datenschutzhinweis (Art. 14) " + ("gegeben" if data["art14_notified"] else "– Vermerk entfernt")))
    if lifting:
        # Both together, or the database keeps the block (migration 070).
        sets.append("do_not_contact = false")
        if "objection_erase_after" in cur:
            # A lifted block also ends a pending erasure and the owner's
            # review flag of an objection (migration 105).
            sets.append("objection_erase_after = null, objection_review_at = null, objection_review_note = null, "
                        "objection_kept_stage = null")
        if "status" not in data or data["status"] == "do_not_contact":
            # A customer whose objection was kept for the owner is a
            # customer again once the block is lifted.
            sets.append("status = case when (to_jsonb(prospects) ->> 'objection_kept_stage') = 'customer' "
                        "then 'customer' else 'not_interested' end")
    if not sets and not objecting:
        return await get_prospect(pid, admin)
    if log or lifting:
        sets.append("last_activity_at = now()")
    async with pg.transaction() as con:
        if lifting:
            # The block list would put the block straight back; a lift is the
            # owner's deliberate decision to drop this business's entries too.
            gone = await guard.lift_block(con, pid)
            log.append(("objection", "lifted", "Sperre aufgehoben" + (
                " – von der Sperrliste genommen: " + ", ".join(f"{k} {v}" for k, v in gone) if gone else "")))
        if sets:
            await con.execute(f"update prospects set {', '.join(sets)} where id = $1::uuid", *args)
        if lifting and await con.fetchval("select do_not_contact from prospects where id = $1::uuid", pid):
            # Still matched by an entry the lift may not remove (an erased
            # business's hashed identifiers, e.g. a shared phone number): the
            # database kept the block, so say so instead of logging a lift.
            raise HTTPException(409, "The block stays: this business still matches the block list "
                                     "(e.g. the hashed identifiers of an erased business). "
                                     "Check the Compliance tab.")
        for kind, outcome, text in log:
            await con.execute(
                "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
                "values ($1::uuid, $2, $3, $4, $5::uuid)", pid, kind, outcome, text, admin["id"])
        if objecting:
            await guard.record_objection(con, [pid], admin.get("id"))
        optin_id = None
        if optin_withdrawn:
            await optin.withdraw(con, pid)
        elif optin_addr:
            optin_id = await optin.record(con, prospect_id=pid, address=optin_addr, source="owner",
                                          wording_version=outreach.OWNER_WORDING, wording=None,
                                          by=admin.get("id"))
    out = await get_prospect(pid, admin)
    if optin_id:
        # The confirmation link goes out now when campaign e-mail may go out
        # at all; otherwise the consent waits and the owner sends it later.
        out["optin_mail"] = await optin.send(optin_id, _site(request))
    return out


@router.get("/{pid}/export")
async def export_prospect(pid: str, _: dict = Depends(require_admin)):
    """Everything held about one business, for an Art. 15 access request."""
    p = await _load(pid)
    acts = await pg.fetch(
        "select kind, outcome, body, created_at from prospect_activities where prospect_id = $1::uuid "
        "order by created_at", pid)
    demos = await pg.fetch(
        "select kind, title, created_at, delete_after from prospect_demos where prospect_id = $1::uuid "
        "order by created_at", pid)
    try:
        builds = await pg.fetch(
            "select status, started_at, finished_at, research_summary from prospect_builds "
            "where prospect_id = $1::uuid order by started_at", pid)
        for b in builds:
            b["research_summary"] = _json(b.get("research_summary"))
    except Exception:  # noqa: BLE001 — migration 023 not applied
        builds = []
    blocks = await pg.fetch(
        "select s.kind, s.value, s.reason, s.created_at from prospect_suppressions s "
        "join prospect_suppression_keys($1, $2, $3, $4, $5, $6) k on k.kind = s.kind and k.value = s.value "
        "where s.value not like 'h:%'",
        p.get("place_id"), p.get("domain"), p.get("phone"), p.get("email"), p.get("emails"), p.get("country"))
    for k in ("fit",):
        p.pop(k, None)
    # The e-mail consent requests and their confirmations (migration 105),
    # without the link's hash.
    optins = await pg.fetch(
        "select address::text as address, source, wording_version, wording, requested_at, mail_sent_at, "
        "expires_at, confirmed_at, superseded_at from prospect_email_optins where prospect_id = $1::uuid "
        "order by requested_at", pid) if await optin.ready() else []
    return {"exported_at": datetime.now(timezone.utc), "prospect": p, "activities": acts,
            "demos": demos, "builds": builds, "block_list": blocks, "email_optins": optins,
            "source_note": "Collected from public listings (Google Maps / OpenStreetMap) or added by hand; "
                           "see source and source_query."}


class EraseIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


def _exact_ilike(v: str) -> str:
    """A LIKE pattern that matches exactly `v`, case-blind."""
    return re.sub(r"([\\%_])", r"\\\1", v)


async def _erasure_group(con, cur: dict) -> list[dict]:
    """The rows an erasure takes: the business, its duplicate twins (either
    direction, transitively), and any row with the same name at the same
    postcode – one business sourced twice and never linked. Leaving one of
    them would keep the data the business asked us to delete, and bring it
    back as a fresh, contactable prospect."""
    ids = await guard.twin_group(con, [cur["id"]])
    cols = ("id::text as id, ref_code, name, place_id, domain, phone, email::text as email, emails, "
            "email_consent_address::text as email_consent_address, country, postal_code")
    rows = await con.fetch(f"select {cols} from prospects where id = any($1::uuid[])", ids)
    same = set()
    for r in rows:
        if r.get("postal_code") and (r.get("name") or "").strip():
            # The name trigram index serves the ilike; the escaped name makes
            # it an exact, case-blind comparison.
            found = await con.fetch(
                "select id::text as id from prospects where name ilike $1 and postal_code = $2 and country = $3",
                _exact_ilike(r["name"]), r["postal_code"], r["country"])
            same |= {x["id"] for x in found}
    more = [x for x in same if x not in ids]
    if more:
        ids = await guard.twin_group(con, ids + more)
        rows = await con.fetch(f"select {cols} from prospects where id = any($1::uuid[])", ids)
    first = {cur["id"]: 0}
    return sorted(rows, key=lambda r: (first.get(r["id"], 1), r.get("ref_code") or ""))


@router.delete("/{pid}")
async def erase_prospect(pid: str, body: EraseIn, admin: dict = Depends(require_admin)):
    """Erase a business (Art. 17): the row, its log, demos and builds – and
    every duplicate row of the same business, in the same transaction.

    Its identifiers stay on the block list only as hashes, so a later
    import or manual add cannot bring it back, and an erasure record keeps
    the date and reason without naming anyone."""
    cur = await _load(pid)
    async with pg.transaction() as con:
        return await erase_in(con, cur, body.reason.strip(), admin.get("id"))


async def erase_in(con, cur: dict, reason: str, by: Optional[str]) -> dict:
    """The erasure itself, inside the caller's transaction (`con`): also
    used by a business's own objection through a campaign link."""
    group = await _erasure_group(con, cur)
    entries: list[tuple[str, str]] = []
    for r in group:
        entries += guard.objection_entries(r)
        entries += [("email", e.strip().lower()) for e in (r.get("emails") or []) if "@" in (e or "")]
    entries = list(dict.fromkeys(entries))
    ids = [r["id"] for r in group]
    # Websites registered for these businesses only (no account): the same
    # rule as an account's erasure. What was never billed goes; a billed
    # month's log stays as the record behind an invoice, without who asked,
    # on a site set to "beendet" without notes or DNS records. A site that
    # names a business account belongs to that account and only loses its
    # link here (the foreign key).
    await customer_sites.erase_sites(con, await customer_sites.site_ids_of_prospects(con, ids))
    # Plaintext block-list rows for exactly these identifiers give way to
    # their hashes: blocking keeps working, the address is no longer kept.
    if entries:
        await con.execute(
            "delete from prospect_suppressions s using unnest($1::text[], $2::text[]) e(kind, value) "
            "where s.kind = e.kind and s.value = e.value",
            [k for k, _ in entries], [v for _, v in entries])
    # An account opened through this business's invite (migration 102) kept
    # a copy of the prospect record as its pre-fill: it goes with the
    # prospect, so only the hashes remain. What the account holder entered
    # at onboarding is the account's own data and stays with the account.
    if await sales.ready(con):
        await con.execute(
            "update account_handovers set prefill = '{}'::jsonb, prospect_ref = null, prospect_id = null, "
            "demo_id = null where prospect_id = any($1::uuid[])", ids)
    await con.execute("delete from prospects where id = any($1::uuid[])", ids)
    label = f"Gelöscht (Art. 17) {cur.get('ref_code') or ''}".strip()
    hashed = list(dict.fromkeys((k, guard.hashed(k, v)) for k, v in entries))
    if hashed:
        await con.execute(
            "insert into prospect_suppressions (kind, value, reason) "
            "select e.kind, e.value, $3 from unnest($1::text[], $2::text[]) e(kind, value) "
            "on conflict (kind, value) do nothing",
            [k for k, _ in hashed], [v for _, v in hashed], label)
    for r in group:
        await con.execute(
            "insert into prospect_erasures (ref_code, reason, keys_hashed, erased_by) "
            "values ($1, $2, $3, $4::uuid)",
            r.get("ref_code"),
            reason if r["id"] == cur["id"] else f"{reason} (Dublette von {cur.get('ref_code')})"[:500],
            len(hashed) if r["id"] == cur["id"] else 0, by)
    # Nothing with this business's name and postcode may survive.
    if cur.get("postal_code") and await con.fetchval(
            "select count(*) from prospects where name ilike $1 and postal_code = $2 and country = $3",
            _exact_ilike(cur.get("name") or ""), cur["postal_code"], cur["country"]):
        raise HTTPException(500, "Erasure incomplete – a row of this business is still stored")
    return {"ok": True, "ref_code": cur.get("ref_code"), "keys_hashed": len(hashed),
            "erased": [r.get("ref_code") for r in group]}


class ActivityIn(BaseModel):
    kind: str
    outcome: Optional[str] = Field(default=None, max_length=80)
    body: Optional[str] = Field(default=None, max_length=5000)
    next_follow_up: Optional[date] = None
    status: Optional[str] = None
    # Ticked when this contact carried the Art. 14 GDPR notice (where the data
    # came from, why, how to object). Required on the first contact.
    art14_notice: bool = False


CONTACT_KINDS = ("call", "letter", "email", "meeting")


@router.post("/{pid}/activities")
async def add_activity(pid: str, body: ActivityIn, admin: dict = Depends(require_admin)):
    if body.kind not in ACTIVITY_KINDS:
        raise HTTPException(422, "unknown activity kind")
    cur = await _load(pid)
    if body.kind == "objection" or body.status == "do_not_contact":
        # An objection logged here is the same objection as anywhere else.
        async with pg.transaction() as con:
            if guard.blocked(cur):
                await con.execute(
                    "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
                    "values ($1::uuid, 'objection', $2, $3, $4::uuid)",
                    pid, body.outcome or "do_not_contact", body.body, admin["id"])
            else:
                await guard.record_objection(con, [pid], admin.get("id"),
                                             note=(body.body or "Widerspruch eingetragen")[:5000])
        return await get_prospect(pid, admin)
    ch = channels(cur, await de_presumed_phone())
    # The log refuses what the law refuses: an e-mail or a call cannot be
    # recorded as made to someone who may not be e-mailed or called.
    gate = {"email": "email", "call": "phone", "letter": "letter", "meeting": "letter"}.get(body.kind)
    if gate and not ch[gate]["allowed"]:
        raise HTTPException(409, ch[gate]["why"])
    if body.kind == "call" and ch["phone"].get("presumed"):
        # A call on presumed consent stands on its reason: it is logged with it.
        why = (body.body or "").strip()
        if not why:
            raise HTTPException(422, "Germany, presumed consent: write down the concrete reason for this call")
        if not why.startswith(PRESUMED_PREFIX):
            body.body = (PRESUMED_PREFIX + why)[:5000]
    if body.status and body.status != cur["status"] and guard.blocked(cur):
        raise HTTPException(409, "This business objected – lift the block first to change its stage")
    # Art. 14(3)(b) GDPR: data not collected from the person must be explained
    # at the latest with the first communication. The log will not record a
    # first contact without that, so the date in the card is evidence.
    art14_now = body.kind in CONTACT_KINDS and not cur.get("art14_notified_at")
    if art14_now and not body.art14_notice:
        # A plain string: the frontend's formatError shows only string details.
        raise HTTPException(409, "First contact: confirm the Art. 14 GDPR notice was given "
                                 "(source of the data, purpose, right to object)")
    sets, args = ["last_activity_at = now()"], [pid]
    if art14_now:
        sets.append("art14_notified_at = now()")
    if body.next_follow_up:
        args.append(body.next_follow_up); sets.append(f"next_follow_up = ${len(args)}")
    new_status = body.status
    if not new_status and body.kind in ("call", "letter", "email", "meeting") and cur["status"] in ("new", "researched"):
        new_status = "contacted"
    if new_status and new_status != cur["status"]:
        if new_status not in STATUSES:
            raise HTTPException(422, "unknown status")
        args.append(new_status); sets.append(f"status = ${len(args)}")
    async with pg.transaction() as con:
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, $2, $3, $4, $5::uuid)", pid, body.kind, body.outcome, body.body, admin["id"])
        await con.execute(f"update prospects set {', '.join(sets)} where id = $1::uuid", *args)
    return await get_prospect(pid, admin)


@router.delete("/{pid}/activities/{aid}")
async def delete_activity(pid: str, aid: str, admin: dict = Depends(require_admin)):
    # Consent and objection entries are the proof the law asks for (§ 174 TKG,
    # § 7 UWG, Art. 21 GDPR); a withdrawal is logged as a new entry instead.
    row = await pg.fetchrow(
        "select kind, body from prospect_activities where id = $1::uuid and prospect_id = $2::uuid", aid, pid)
    kind = (row or {}).get("kind")
    if kind in ("consent", "objection"):
        raise HTTPException(409, "Consent and objection records are kept as evidence and cannot be deleted")
    # A call on presumed consent stands on the reason logged with it
    # (migration 096 keeps it in the database as well).
    if kind == "call" and PRESUMED_PREFIX in ((row or {}).get("body") or ""):
        raise HTTPException(409, "A call on presumed consent is kept with its reason as evidence and cannot be deleted")
    await pg.execute("delete from prospect_activities where id = $1::uuid and prospect_id = $2::uuid", aid, pid)
    return await get_prospect(pid, admin)


@router.post("/{pid}/rescore")
async def rescore(pid: str, admin: dict = Depends(require_admin)):
    """Fetch the prospect's website now and score it again."""
    cur = await _load(pid)
    async with safe_fetch.client(timeout=12, follow_redirects=True, headers=_UA, max_redirects=5) as c:
        label, score, checks, emails = await _score_site(c, cur.get("website"))
    await pg.execute(_SCORE_SQL, pid, label, score, json.dumps(checks), emails[0] if emails else None, emails)
    return await get_prospect(pid, admin)


# ── Demo websites ──────────────────────────────────────────────────────
# Drafts built for a prospect carry the business's real name, so they are
# served only here, behind the admin check, never from a public URL. The
# drawer fetches the HTML with the admin's token and opens it in a new tab.

DEMO_CSP = "sandbox allow-scripts allow-popups allow-forms; frame-ancestors 'self'"


@router.get("/{pid}/demos/{did}", response_class=HTMLResponse)
async def get_demo(pid: str, did: str, _: dict = Depends(require_admin)):
    p = await _load(pid)
    guard.require_open(p, "demo")
    try:
        row = await pg.fetchrow(
            "select html, delete_after from prospect_demos where id = $1::uuid and prospect_id = $2::uuid", did, pid)
    except Exception:
        row = None
    if not row:
        raise HTTPException(404, "Demo not found")
    if row["delete_after"] < date.today() and not sales.demo_kept(p):
        raise HTTPException(410, "This demo passed its 60-day limit and is due for deletion")
    # The page was written by an LLM from scraped web content, so its scripts
    # are untrusted. Served on the app's own origin they ran with the admin's
    # session (a demo could read /api/admin/users). `sandbox` without
    # allow-same-origin gives the document an opaque origin: it renders and
    # its scripts run, but it holds no cookies and cannot call the API.
    return HTMLResponse(row["html"], headers={
        "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store",
        "Content-Disposition": "inline",
        "Content-Security-Policy": DEMO_CSP,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer"})


class DemoIn(BaseModel):
    kind: str = Field(default="site", pattern="^(site|compare)$")
    title: str = Field(min_length=1, max_length=200)
    # A self-contained page (fonts and images inlined) is up to ~1.5 MB;
    # Vercel caps a request body at 4.5 MB.
    html: str = Field(min_length=20, max_length=4_000_000)


@router.post("/{pid}/demos")
async def add_demo(pid: str, body: DemoIn, admin: dict = Depends(require_admin)):
    """Attach a demo website (one self-contained HTML file) to a prospect."""
    guard.require_open(await _load(pid), "demo")
    if "<html" not in body.html[:5000].lower():
        raise HTTPException(422, "That file is not an HTML page")
    async with pg.transaction() as con:
        await con.execute(
            "insert into prospect_demos (prospect_id, kind, title, html) values ($1::uuid, $2, $3, $4)",
            pid, body.kind, body.title.strip(), body.html)
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'note', 'demo_uploaded', $2, $3::uuid)",
            pid, f"Demo hochgeladen: {body.title.strip()} (bis {date.fromordinal(date.today().toordinal() + 60):%d.%m.%Y} löschen)",
            admin["id"])
        await con.execute("update prospects set last_activity_at = now() where id = $1::uuid", pid)
    return await get_prospect(pid, admin)


@router.delete("/{pid}/demos/{did}")
async def delete_demo(pid: str, did: str, admin: dict = Depends(require_admin)):
    await pg.execute("delete from prospect_demos where id = $1::uuid and prospect_id = $2::uuid", did, pid)
    return await get_prospect(pid, admin)


# ── From prospect to account ───────────────────────────────────────────
# An invite link pre-fills the sign-up and links the new account to the
# prospect; a share link shows one demo to the business itself. Both are
# random tokens stored only as hashes, both stop with an objection.

def _site(request: Request) -> str:
    return (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")


@router.delete("/{pid}/letter-returned")
async def undo_letter_returned(pid: str, admin: dict = Depends(require_admin)):
    """Rücklauf zurücknehmen: a returned letter entered for the wrong business
    (or by mistake) is taken back without touching the address. Logged on
    the business's timeline; letters and postcards go out again."""
    cur = await _load(pid)
    if not cur.get("letter_returned_at"):
        raise HTTPException(409, "Für diesen Betrieb ist kein Rücklauf eingetragen.")
    async with pg.transaction() as con:
        await con.execute(
            "update prospects set letter_returned_at = null, letter_returned_note = null, "
            "last_activity_at = now() where id = $1::uuid", pid)
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'note', 'letter_returned_undone', $2, $3::uuid)", pid,
            "Rücksendung zurückgenommen (irrtümlich eingetragen): Briefe und Postkarten gehen wieder hinaus"
            + (f" – war: {cur.get('letter_returned_note')}" if cur.get("letter_returned_note") else ""),
            admin["id"])
    return await get_prospect(pid, admin)


@router.post("/{pid}/invite")
async def make_invite(pid: str, request: Request, replace: bool = False,
                      admin: dict = Depends(require_admin)):
    return await create_invite(pid, request, admin, replace=replace)


def invite_open_error(until) -> HTTPException:
    """An invite is still open: a new link would stop the one the business
    may already hold (only the hash is stored, so the open link cannot be
    shown again). The caller asks the owner and repeats with replace=true."""
    return HTTPException(409, {
        "code": "invite_open",
        "detail": (f"Eine Einladung ist noch offen bis {until:%d.%m.%Y}. Ein neuer Link ersetzt sie: "
                   "der Link, den der Betrieb schon hat, funktioniert danach nicht mehr."),
        "expires_at": until.isoformat()})


async def create_invite(pid: str, request: Request, admin: dict,
                        campaign: Optional[dict] = None, *, replace: bool = False) -> dict:
    """A new invite link for this business. `campaign` (the campaign file it
    was made from) is kept with the invite (migration 102), so the account it
    opens knows where it came from. The invite is on the business's timeline
    either way.

    While an earlier invite is still open, a new one is made only with
    `replace` (409 invite_open otherwise): the earlier link stops working,
    and a link the business already has from an e-mail must not die by a
    click on "copy"."""
    cur = await _load(pid)
    guard.require_open(cur, "invite")
    if cur.get("user_id"):
        raise HTTPException(409, "This business already has an account")
    token = sales.new_token()
    via = f" aus Kampagne {campaign['code']} ({campaign['name']})" if campaign else ""
    async with pg.transaction() as con:
        # Under the row lock: two clicks (or two tabs) cannot both pass.
        open_until = await con.fetchval(
            "select invite_expires_at from prospects where id = $1::uuid and invite_hash is not null "
            "and invite_expires_at > now() for update", pid)
        if open_until and not replace:
            raise invite_open_error(open_until)
        until = await con.fetchval(
            "update prospects set invite_hash = $2, invite_expires_at = now() + make_interval(days => $3) "
            "where id = $1::uuid returning invite_expires_at", pid, sales.token_hash(token), sales.INVITE_DAYS)
        if await sales.ready(con):
            await con.execute(
                "update prospects set invite_campaign_id = $2::uuid, invite_created_at = now() "
                "where id = $1::uuid", pid, (campaign or {}).get("id"))
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'note', 'invite', $2, $3::uuid)",
            pid, f"Einladungs-Link erstellt{via} (gültig bis {until:%d.%m.%Y})"
            + ("; der frühere Link (gültig bis " + f"{open_until:%d.%m.%Y}) geht nicht mehr" if open_until else ""),
            admin["id"])
    return {"url": f"{_site(request)}/auth?invite={token}", "expires_at": until}


class AccountIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)


@router.post("/{pid}/account")
async def link_account(pid: str, body: AccountIn, admin: dict = Depends(require_admin)):
    """Link an account that already exists (signed up without the invite)."""
    cur = await _load(pid)
    user = await pg.fetchrow("select id::text as id, email::text as email from users "
                             "where email = $1 and deleted_at is null and role::text <> 'staff'",
                             body.email.strip().lower())
    if not user:
        raise HTTPException(404, "No account with that e-mail")
    other = await pg.fetchval("select ref_code from prospects where user_id = $1::uuid and id <> $2::uuid",
                              user["id"], pid)
    if other:
        raise HTTPException(409, f"That account is already linked to {other}")
    async with pg.transaction() as con:
        await sales.link(con, pid, user["id"], f"Mit dem Konto {user['email']} verknüpft", admin.get("id"))
    return await get_prospect(pid, admin)


@router.delete("/{pid}/account")
async def unlink_account(pid: str, admin: dict = Depends(require_admin)):
    cur = await _load(pid)
    if not cur.get("user_id"):
        return await get_prospect(pid, admin)
    async with pg.transaction() as con:
        await con.execute("update prospects set user_id = null, linked_at = null where id = $1::uuid", pid)
        await customer_sites.unlink_business(con, pid, str(cur["user_id"]))
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'note', 'account_unlinked', 'Account link removed', $2::uuid)", pid, admin["id"])
    return await get_prospect(pid, admin)


@router.post("/{pid}/demos/{did}/share")
async def share_demo(pid: str, did: str, request: Request, admin: dict = Depends(require_admin)):
    """A link that shows this one demo to the business, until it expires or
    the demo is deleted (whichever is first). A kept demo (the business
    bought) is not deleted, so its link runs the full SHARE_DAYS."""
    guard.require_open(await _load(pid), "demo link")
    token = sales.new_token()
    kept = sales.demo_kept_sql("d")
    row = await pg.fetchrow(
        "update prospect_demos d set share_hash = $3, share_viewed_at = null, "
        "share_expires_at = case when " + kept + " then now() + make_interval(days => $4) "
        "else least(now() + make_interval(days => $4), (d.delete_after + 1)::timestamptz) end "
        "where d.id = $1::uuid and d.prospect_id = $2::uuid and " + sales.demo_live_sql("d") + " "
        "returning d.share_expires_at", did, pid, sales.token_hash(token), sales.SHARE_DAYS)
    if not row:
        raise HTTPException(404, "Demo not found")
    await pg.execute(
        "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
        "values ($1::uuid, 'note', 'demo_link', $2, $3::uuid)",
        pid, f"Demo link created (valid until {row['share_expires_at']:%d.%m.%Y})", admin["id"])
    return {"url": f"{_site(request)}/api/prospector-open/demo/{token}", "expires_at": row["share_expires_at"]}


@router.delete("/{pid}/demos/{did}/share")
async def unshare_demo(pid: str, did: str, admin: dict = Depends(require_admin)):
    await pg.execute("update prospect_demos set share_hash = null, share_expires_at = null "
                     "where id = $1::uuid and prospect_id = $2::uuid", did, pid)
    return await get_prospect(pid, admin)


@public_router.get("/invite/{token}")
async def invite_info(token: str):
    """What the sign-up page may pre-fill: the business name and its e-mail."""
    p = await sales.invite_target(pg, token)
    if not p or p["user_id"] or p["do_not_contact"]:
        raise HTTPException(404, "Diese Einladung ist nicht mehr gültig")
    return {"business_name": p["name"], "email": p["email"]}


@public_router.get("/demo/{token}", response_class=HTMLResponse)
async def shared_demo(token: str):
    if not token or len(token) > 100:
        raise HTTPException(404, "Link nicht gefunden")
    row = await pg.fetchrow(
        "select d.id::text as id, d.prospect_id::text as prospect_id, d.html, d.share_expires_at, "
        "d.share_viewed_at, p.do_not_contact from prospect_demos d join prospects p on p.id = d.prospect_id "
        "where d.share_hash = $1", sales.token_hash(token))
    if not row or row["do_not_contact"]:
        raise HTTPException(404, "Link nicht gefunden")
    if row["share_expires_at"] is None or row["share_expires_at"] < datetime.now(timezone.utc):
        raise HTTPException(410, "Dieser Link ist abgelaufen")
    if row["share_viewed_at"] is None:
        # The first look is the signal worth a follow-up call.
        async with pg.transaction() as con:
            await con.execute("update prospect_demos set share_viewed_at = now() where id = $1::uuid", row["id"])
            await con.execute(
                "insert into prospect_activities (prospect_id, kind, outcome, body) "
                "values ($1::uuid, 'note', 'demo_viewed', 'Demo link opened for the first time')",
                row["prospect_id"])
    # Same sandbox as the admin view: untrusted LLM-written scripts get an
    # opaque origin, no cookies and no API.
    return HTMLResponse(row["html"], headers={
        "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store",
        "Content-Disposition": "inline", "Content-Security-Policy": DEMO_CSP,
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


# ── Build a demo website (Claude Managed Agents) ───────────────────────
# The POST researches the business here (website, Google profile and reviews,
# search results; each part optional) and starts a Managed Agents session that
# builds the page on Anthropic's side. The GET is the poll: each call looks at
# the session once and, when the agent has finished, fetches index.html,
# checks it and stores it as a demo. See services/site_builder.py.

_BUILD_POST_START_WINDOW_S = 35   # after this, the session is started by the next poll instead
_BUILD_POLL_CAP_S = 9.5


def _build_starter(pid: str):
    async def start(job: dict) -> dict:
        store = site_builder.PgJobStore(pg)
        p = await _load(pid)
        if guard.blocked(p):
            return await store.update(job["id"], status="failed", finished_at="now",
                                      error="Einspruch – keine Demo")
        doc = await store.research_of(job["id"]) or {}
        label = CAT_BY_KEY.get(p["category_key"], {}).get("label")
        return await site_builder.begin(store, site_builder.make_client(), p, label, job, doc)
    return start


def _api_base(request: Request) -> str:
    """Where the chat sends its results: this deployment's own API, so a build
    started from staging or a local setup never writes to production."""
    return (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/") + "/api"


async def _start_chat_build(pid: str, admin: dict, api_base: str) -> dict:
    p = await _load(pid)
    guard.require_open(p, "demo website")
    store = site_builder.PgJobStore(pg)
    try:
        # A chat that never reported back must not block the business forever.
        await pg.execute(
            "update prospect_builds set status = 'failed', finished_at = now(), updated_at = now(), "
            "error = 'Kein Ergebnis vom Claude-Code-Chat nach 6 Stunden' "
            "where prospect_id = $1::uuid and mode = 'chat' and status in ('researching','building','finishing') "
            "and started_at < now() - interval '6 hours'", pid)
        row = await pg.fetchrow(
            "insert into prospect_builds (prospect_id, created_by, status, mode, stage) "
            "values ($1::uuid, $2::uuid, 'building', 'chat', 'Claude-Code-Chat wird gestartet') "
            "on conflict (prospect_id) where status in ('researching','building','finishing') do nothing "
            "returning id::text as id", pid, admin.get("id"))
    except Exception as exc:  # noqa: BLE001
        if "mode" in str(exc) or "prospect_builds" in str(exc):
            raise HTTPException(503, "Website builder is not set up – missing: database migrations "
                                     "023_prospect_builds.sql and 024_prospect_builds_chat.sql")
        raise
    if row is None:
        raise HTTPException(409, "A website build is already running for this business")
    token = site_builder_chat.new_callback_token()
    try:
        await store.update(row["id"], callback_hash=prospector_chat_routes.token_hash(token),
                           callback_expires_at=datetime.now(timezone.utc) + site_builder_chat.CALLBACK_TTL)
    except Exception:  # noqa: BLE001 — migration 029 not applied
        return site_builder.public(await store.update(
            row["id"], status="failed", finished_at="now",
            error="Datenbank-Migration 029_prospect_build_callback.sql fehlt"))
    try:
        title = site_builder_chat.chat_title(p.get("name"), p.get("ref_code"))
        chat = await site_builder_chat.fire(row["id"], pid, title=title,
                                            api=api_base, token=token)
    except Exception as exc:  # noqa: BLE001 — shown to the owner, never a crash
        msg = str(exc) if isinstance(exc, RuntimeError) else "Claude Code nicht erreichbar"
        return site_builder.public(await store.update(row["id"], status="failed", finished_at="now", error=msg))
    return site_builder.public(await store.update(
        row["id"], session_id=chat["session_id"], session_url=chat["session_url"],
        stage="Chat läuft in Claude Code"))


@router.post("/{pid}/build")
async def start_build(pid: str, request: Request, admin: dict = Depends(require_admin)):
    """Start building the prospect's demo website: in a Claude Code chat when
    one is set up, otherwise with a Managed Agent."""
    return await begin_build(pid, admin, _api_base(request))


async def begin_build(pid: str, admin: dict, api_base: str) -> dict:
    """The start itself, also used by the bulk preview queue (routes/
    outreach_routes, the demo_build_queue job). Raises HTTPException with
    the reason when no build may start (429: the spend or concurrency
    ceiling)."""
    guard.require_open(await _load(pid), "demo website")
    # Spend and concurrency ceilings (platform_settings "site_builder_limits").
    # Checked before the insert, so two starts in the same instant can pass
    # one over the concurrency limit; the monthly figure still holds.
    paid = not site_builder_chat.configured()
    try:
        await site_builder.expire_stuck(pg)
        why = await site_builder.capacity_error(pg, paid=paid)
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 — migration 023 missing: reported below
        why = None
    if why:
        raise HTTPException(429, why)
    if not paid:
        return await _start_chat_build(pid, admin, api_base)
    missing = site_builder.missing_config()
    if missing:
        raise HTTPException(503, "Website builder is not set up – missing: " + ", ".join(missing))
    p = await _load(pid)
    store = site_builder.PgJobStore(pg)
    t0 = time.monotonic()
    try:
        job = await store.create(pid, admin.get("id"), site_builder.budget_usd())
    except Exception as exc:  # noqa: BLE001
        if "prospect_builds" in str(exc):
            raise HTTPException(503, "Website builder is not set up – missing: database migration "
                                     "023_prospect_builds.sql")
        raise
    if job is None:
        raise HTTPException(409, "A website build is already running for this business")
    label = CAT_BY_KEY.get(p["category_key"], {}).get("label")
    try:
        doc = await site_builder.research(p, label, timeout=25)
    except Exception as exc:  # noqa: BLE001 — research is best effort, never a crash
        doc = None
        err = site_builder.describe_error(exc)
    if doc is None:
        return site_builder.public(await store.update(job["id"], status="failed", finished_at="now",
                                                      error=f"Recherche fehlgeschlagen: {err}"))
    job = await store.update(job["id"], research=doc, research_summary=site_builder.research_summary(doc),
                             stage="Agent wird gestartet")
    if time.monotonic() - t0 > _BUILD_POST_START_WINDOW_S:
        return site_builder.public(job)          # the next poll opens the session
    job = await site_builder.begin(store, site_builder.make_client(), p, label, job, doc)
    return site_builder.public(job)


@router.get("/{pid}/build")
async def get_build(pid: str, _: dict = Depends(require_admin)):
    """The latest build for this prospect, moved forward if it is running."""
    import asyncio

    store = site_builder.PgJobStore(pg)
    try:
        job = await store.latest(pid)
    except Exception:  # noqa: BLE001 — migration 023 not applied yet
        return None
    if job and job.get("mode") == "chat":
        # The chat finishes the row itself; this side only reads it.
        out = site_builder.public(job)
        if out and job["status"] in site_builder.ACTIVE and site_builder_chat.is_stale(job):
            out["stale"] = True
        return out
    if job and job["status"] in site_builder.ACTIVE and not site_builder.missing_config():
        try:
            job = await asyncio.wait_for(
                site_builder.advance(store, site_builder.make_client, job, starter=_build_starter(pid)),
                _BUILD_POLL_CAP_S)
        except asyncio.TimeoutError:
            job = await store.get(job["id"])     # the work resumes on the next poll
    return site_builder.public(job)
