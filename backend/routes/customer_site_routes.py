"""Websites: the registry of customer sites and their minutes log. Owner only.

Which website ServiceMarket runs for which business, where it is hosted,
who holds the domain and the DNS, what the DNS looked like before anyone
touched it, and every change made to it with its minutes. Tables of
migration 103; the month maths (allowance, 15-minute steps, approval, the
catalogue price) is services/site_minutes.

Same guard as Mein Katalog and the Prospector: require_admin on every route
(a tradesperson gets 403). Mounted under /api/owner/, which the plan gate
does not treat as a tenant route (services/plans.NOT_TENANT_PREFIXES).
Nothing here is read by a tenant route.
"""
from __future__ import annotations

import csv
import io
import unicodedata
from datetime import date
from decimal import Decimal
from typing import Any, Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator

from auth import require_admin
from db import pg
from services import admin_audit, csv_safe, local_time
from services import site_minutes as sm

router = APIRouter(prefix="/owner/sites", tags=["owner"])

STATUSES = ("geplant", "in_arbeit", "live", "pausiert", "beendet")
HOLDERS = ("kunde", "servicemarket", "dritte")
NOINDEX = {"X-Robots-Tag": "noindex, nofollow, noarchive", "Cache-Control": "no-store"}

Status = Literal["geplant", "in_arbeit", "live", "pausiert", "beendet"]
Holder = Literal["kunde", "servicemarket", "dritte"]

SITE_COLS = """
  s.id::text as id, s.pro_id::text as pro_id, s.prospect_id::text as prospect_id,
  s.source_demo_id::text as source_demo_id, s.status, s.host, s.domain,
  s.domain_owner, s.dns_owner, s.dns_snapshot, s.dns_snapshot_at, s.published_version,
  s.live_on, s.ended_on, s.notes, s.created_at, s.updated_at,
  nullif(p.business_name, '') as business_name, u.email::text as business_email,
  p.business_city as business_city, (u.deleted_at is not null) as business_erased,
  pr.name as prospect_name, pr.city as prospect_city, pr.status as prospect_status,
  dm.title as demo_title, dm.kind as demo_kind, dm.created_at as demo_created_at"""

SITE_FROM = """
  from customer_sites s
  left join pro_profiles p on p.id = s.pro_id
  left join users u on u.id = p.user_id
  left join prospects pr on pr.id = s.prospect_id
  left join prospect_demos dm on dm.id = s.source_demo_id"""


# ── input ──────────────────────────────────────────────────────────────

def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = v.strip()
    return v or None


class SiteIn(BaseModel):
    """Create, or (PATCH) change the fields sent. A field sent as null is
    cleared."""
    pro_id: Optional[str] = Field(default=None, max_length=64)
    prospect_id: Optional[str] = Field(default=None, max_length=64)
    source_demo_id: Optional[str] = Field(default=None, max_length=64)
    status: Optional[Status] = None
    host: Optional[str] = Field(default=None, max_length=200)
    domain: Optional[str] = Field(default=None, max_length=253)
    domain_owner: Optional[Holder] = None
    dns_owner: Optional[Holder] = None
    dns_snapshot: Optional[str] = Field(default=None, max_length=20000)
    published_version: Optional[str] = Field(default=None, max_length=500)
    live_on: Optional[date] = None
    ended_on: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=10000)
    # Replacing DNS records already noted down must be said explicitly; the
    # earlier text is kept in the site's DNS history either way.
    replace_dns_snapshot: bool = False

    @field_validator("domain")
    @classmethod
    def _domain(cls, v: Optional[str]) -> Optional[str]:
        v = _clean(v)
        if v is None:
            return None
        v = v.lower()
        for p in ("https://", "http://"):
            if v.startswith(p):
                v = v[len(p):]
        v = v.split("/")[0].strip(".")
        if not v or " " in v or "." not in v:
            raise ValueError("Domain wie beispiel.at angeben")
        return v


class EntryIn(BaseModel):
    work_date: Optional[date] = None
    minutes: Optional[int] = Field(default=None, ge=15, le=1440)
    what: Optional[str] = Field(default=None, max_length=4000)
    requested_by: Optional[str] = Field(default=None, max_length=200)
    approved: Optional[bool] = None

    @field_validator("minutes")
    @classmethod
    def _steps(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v % sm.STEP:
            raise ValueError("Minuten in 15-Minuten-Schritten angeben")
        return v


class BillIn(BaseModel):
    invoice_no: str = Field(min_length=1, max_length=60)
    # Minutes beyond the allowance without the customer's approval are not
    # billed. They stay unbilled while the month is marked "abgerechnet"
    # (only "Abrechnung aufheben" reopens it), so it has to be said
    # explicitly.
    accept_unapproved: bool = False


# ── reading ────────────────────────────────────────────────────────────

async def _terms() -> dict:
    """Allowance, price, unit and term from the owner catalogue, through the
    catalogue's own code (file merged with the Mein Katalog edits)."""
    from routes import owner_catalog_routes as oc
    return sm.terms_from_catalog(oc._merge(oc._base(), await oc._rows()))


def _terms_out(t: dict) -> dict:
    out = dict(t)
    out["hourly_price"] = float(t["hourly_price"]) if t.get("hourly_price") is not None else None
    out["problem_texts"] = [sm.PROBLEMS.get(p, p) for p in t.get("problems") or []]
    return out


def _num(v: Any) -> Any:
    return float(v) if isinstance(v, Decimal) else v


def _site_name(s: dict) -> str:
    return s.get("domain") or s.get("business_name") or s.get("prospect_name") or "Website"


async def _site(con, sid: str, *, lock: bool = False) -> dict:
    """One site, or 404. `lock` takes the site's row lock in `con`'s
    transaction: every write to a site's log or months holds it, so a month
    cannot be billed while an entry of it is being written."""
    try:
        if lock:
            ok = await con.fetchval("select id from customer_sites where id = $1::uuid for update", sid)
            if not ok:
                raise HTTPException(404, "Website nicht gefunden")
        row = await con.fetchrow(f"select {SITE_COLS} {SITE_FROM} where s.id = $1::uuid", sid)
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 — a malformed id is a missing site
        row = None
    if not row:
        raise HTTPException(404, "Website nicht gefunden")
    return dict(row)


async def _entries(con, sid: str, month: Optional[date] = None) -> list[dict]:
    sql = ("select e.id::text as id, e.work_date, e.minutes, e.what, e.requested_by, e.approved, "
           "e.created_at, e.updated_at, u.name as by_name from customer_site_entries e "
           "left join users u on u.id = e.created_by where e.site_id = $1::uuid ")
    args: list[Any] = [sid]
    if month:
        sql += "and date_trunc('month', e.work_date)::date = $2 "
        args.append(month)
    sql += "order by e.work_date, e.created_at, e.id"
    return [dict(r) for r in await con.fetch(sql, *args)]


async def _months_billed(con, sid: str) -> dict[date, dict]:
    rows = await con.fetch(
        "select m.*, u.name as billed_by_name from customer_site_months m "
        "left join users u on u.id = m.billed_by where m.site_id = $1::uuid", sid)
    return {r["month"]: dict(r) for r in rows}


def _billed_out(b: Optional[dict]) -> Optional[dict]:
    if not b:
        return None
    return {k: _num(v) for k, v in b.items() if k not in ("site_id", "month", "billed_by")}


def _month_out(month: date, entries: list[dict], terms: dict, billed: Optional[dict]) -> dict:
    """The month as the page shows it. A billed month shows what was billed
    (its snapshot), with the entries split by the allowance it was billed
    with."""
    if billed:
        t = {**terms, "allowance_minutes": billed["allowance_minutes"],
             "hourly_price": billed["hourly_price"], "unit": billed["price_unit"],
             "term": billed["price_term"], "problems": []}
    else:
        t = terms
    s = sm.month_summary(entries, t)
    if billed:
        s["amount_net"] = billed["amount_net"]
        s["billable_minutes"] = billed["billable_minutes"]
    s["entries"] = [{**e, "work_date": e["work_date"].isoformat()} for e in s["entries"]]
    for k in ("hourly_price", "amount_net"):
        s[k] = _num(s[k])
    s["month"] = sm.month_key(month)
    s["billed"] = _billed_out(billed)
    s["problem_texts"] = [sm.PROBLEMS.get(p, p) for p in s["problems"]]
    return s


async def _detail(sid: str) -> dict:
    terms = await _terms()
    async with pg.connection() as con:
        site = await _site(con, sid)
        entries = await _entries(con, sid)
        billed = await _months_billed(con, sid)
        dns_history = [dict(r) for r in await con.fetch(
            "select h.snapshot, h.taken_at, h.replaced_at, u.name as replaced_by_name "
            "from customer_site_dns_history h left join users u on u.id = h.replaced_by "
            "where h.site_id = $1::uuid order by h.replaced_at desc, h.id", sid)]
        demos = []
        if site.get("prospect_id"):
            demos = [dict(r) for r in await con.fetch(
                "select id::text as id, title, kind, created_at from prospect_demos "
                "where prospect_id = $1::uuid order by created_at desc", site["prospect_id"])]
    by_month: dict[date, list[dict]] = {}
    for e in entries:
        by_month.setdefault(e["work_date"].replace(day=1), []).append(e)
    this_month = local_time.today("AT").replace(day=1)
    keys = sorted(set(by_month) | set(billed) | {this_month}, reverse=True)
    months = [_month_out(m, by_month.get(m, []), terms, billed.get(m)) for m in keys]
    site["name"] = _site_name(site)
    return {"site": site, "terms": _terms_out(terms), "months": months, "demos": demos,
            "dns_history": dns_history, "statuses": list(STATUSES), "holders": list(HOLDERS)}


@router.get("")
async def list_sites(status: Optional[str] = Query(default=None, max_length=20),
                     q: Optional[str] = Query(default=None, max_length=100),
                     _: dict = Depends(require_admin)):
    if status and status not in STATUSES:
        raise HTTPException(422, "Unbekannter Status")
    this_month = local_time.today("AT").replace(day=1)
    rows = await pg.fetch(
        f"""select {SITE_COLS},
              (select coalesce(sum(e.minutes), 0)::int from customer_site_entries e
                where e.site_id = s.id and date_trunc('month', e.work_date)::date = $3) as minutes_this_month,
              (select max(m.month) from customer_site_months m where m.site_id = s.id) as last_billed_month
            {SITE_FROM}
            where ($1::text is null or s.status = $1)
              and ($2::text is null or s.domain ilike '%' || $2 || '%' or p.business_name ilike '%' || $2 || '%'
                   or pr.name ilike '%' || $2 || '%' or s.host ilike '%' || $2 || '%')
            order by case s.status when 'live' then 0 when 'in_arbeit' then 1 when 'geplant' then 2
                     when 'pausiert' then 3 else 4 end, s.updated_at desc
            limit 500""", status, _clean(q), this_month)
    counts = {r["status"]: r["n"] for r in await pg.fetch(
        "select status, count(*)::int as n from customer_sites group by status")}
    terms = await _terms()
    open_ = await _open_approvals([r["id"] for r in rows], terms)
    for r in rows:
        r["open_unapproved"] = open_.get(r["id"], 0)
        r["name"] = _site_name(r)
        r["last_billed_month"] = sm.month_key(r["last_billed_month"]) if r["last_billed_month"] else None
        r.pop("dns_snapshot", None)
    return {"sites": rows, "counts": {s: counts.get(s, 0) for s in STATUSES},
            "total": sum(counts.values()), "terms": _terms_out(terms)}


async def _open_approvals(site_ids: list[str], terms: dict) -> dict[str, int]:
    """Per site: entries of months not yet billed that lie beyond the month's
    allowance and still lack the customer's approval. Worked out with the
    same month maths as the detail page (site_minutes.month_summary), so an
    entry inside the allowance never counts."""
    if not site_ids:
        return {}
    rows = await pg.fetch(
        "select e.site_id::text as site_id, e.id::text as id, e.work_date, e.minutes, e.approved, e.created_at "
        "from customer_site_entries e where e.site_id = any($1::uuid[]) and not exists "
        "(select 1 from customer_site_months m where m.site_id = e.site_id "
        " and m.month = date_trunc('month', e.work_date)::date)", site_ids)
    groups: dict[tuple[str, date], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["site_id"], r["work_date"].replace(day=1)), []).append(r)
    out: dict[str, int] = {}
    for (site, _m), entries in groups.items():
        n = sm.month_summary(entries, terms)["needs_approval"]
        if n:
            out[site] = out.get(site, 0) + n
    return out


@router.get("/lookup")
async def lookup(q: str = Query(min_length=2, max_length=100), _: dict = Depends(require_admin)):
    """Businesses (accounts) and Prospector businesses to link a site to."""
    like = f"%{q.strip()}%"
    biz = await pg.fetch(
        "select p.id::text as id, nullif(p.business_name, '') as name, u.email::text as email, "
        "p.business_city as city from pro_profiles p join users u on u.id = p.user_id "
        "where u.deleted_at is null and (p.business_name ilike $1 or u.email ilike $1) "
        "order by p.business_name limit 20", like)
    pros = await pg.fetch(
        "select pr.id::text as id, pr.name, pr.city, pr.status, pp.id::text as pro_id "
        "from prospects pr left join pro_profiles pp on pp.user_id = pr.user_id "
        "where pr.name ilike $1 or pr.domain ilike $1 order by pr.name limit 20", like)
    return {"businesses": biz, "prospects": pros}


@router.get("/prospect-demos/{prospect_id}")
async def prospect_demos(prospect_id: str, _: dict = Depends(require_admin)):
    try:
        rows = await pg.fetch(
            "select id::text as id, title, kind, created_at from prospect_demos "
            "where prospect_id = $1::uuid order by created_at desc", prospect_id)
    except Exception:  # noqa: BLE001 — malformed id
        rows = []
    return {"demos": rows}


@router.get("/{sid}")
async def get_site(sid: str, _: dict = Depends(require_admin)):
    return await _detail(sid)


# ── writing a site ─────────────────────────────────────────────────────

async def _check_links(con, vals: dict, keep_pro: Optional[str] = None) -> dict:
    """The business, prospect and demo exist and fit together. A prospect
    linked to an account brings that account's business when none is given;
    a demo must be one of the prospect's."""
    # `keep_pro`: the site's current business, which stays valid even after
    # that account was erased (a kept site points at its anonymised profile).
    if vals.get("pro_id") and vals["pro_id"] != keep_pro:
        ok = await con.fetchval(
            "select p.id from pro_profiles p join users u on u.id = p.user_id "
            "where p.id::text = $1 and u.deleted_at is null", vals["pro_id"])
        if not ok:
            raise HTTPException(422, "Betrieb nicht gefunden")
    if vals.get("prospect_id"):
        pr = await con.fetchrow(
            "select pr.id, pp.id::text as pro_id from prospects pr "
            "left join pro_profiles pp on pp.user_id = pr.user_id where pr.id::text = $1",
            vals["prospect_id"])
        if not pr:
            raise HTTPException(422, "Prospector-Betrieb nicht gefunden")
        if "pro_id" in vals and not vals["pro_id"] and pr["pro_id"]:
            vals["pro_id"] = pr["pro_id"]
    if vals.get("source_demo_id"):
        ok = vals.get("prospect_id") and await con.fetchval(
            "select 1 from prospect_demos where id::text = $1 and prospect_id::text = $2",
            vals["source_demo_id"], vals["prospect_id"])
        if not ok:
            raise HTTPException(422, "Die Demo gehört nicht zu diesem Prospector-Betrieb")
    return vals


def _site_values(body: SiteIn, sent: set[str]) -> dict:
    vals: dict[str, Any] = {}
    for f in sent:
        v = getattr(body, f)
        if isinstance(v, str):
            v = _clean(v)
        vals[f] = v
    if vals.get("live_on") and vals.get("ended_on") and vals["ended_on"] < vals["live_on"]:
        raise HTTPException(422, "Das Enddatum liegt vor dem Livegang")
    return vals


_WRITABLE = ("pro_id", "prospect_id", "source_demo_id", "status", "host", "domain", "domain_owner",
             "dns_owner", "dns_snapshot", "published_version", "live_on", "ended_on", "notes")
_UUIDS = ("pro_id", "prospect_id", "source_demo_id")


@router.post("", status_code=201)
async def create_site(body: SiteIn, user: dict = Depends(require_admin)):
    vals = _site_values(body, set(_WRITABLE))
    if not vals.get("pro_id") and not vals.get("prospect_id"):
        raise HTTPException(422, "Betrieb oder Prospector-Betrieb angeben")
    vals["status"] = vals.get("status") or "geplant"
    async with pg.transaction() as con:
        vals = await _check_links(con, vals)
        cols = list(_WRITABLE)
        ph = [f"${i + 1}::uuid" if c in _UUIDS else f"${i + 1}" for i, c in enumerate(cols)]
        sid = await con.fetchval(
            f"insert into customer_sites ({', '.join(cols)}, dns_snapshot_at, created_by, updated_by) "
            f"values ({', '.join(ph)}, case when ${len(cols) + 1}::text is null then null else now() end, "
            f"${len(cols) + 2}::uuid, ${len(cols) + 2}::uuid) returning id::text",
            *[vals.get(c) for c in cols], vals.get("dns_snapshot"), user["id"])
    admin_audit.note(target_id=sid)
    return await _detail(sid)


@router.patch("/{sid}")
async def update_site(sid: str, body: SiteIn, user: dict = Depends(require_admin)):
    sent = body.model_fields_set & set(_WRITABLE)
    if not sent:
        raise HTTPException(422, "Nichts zu speichern")
    vals = _site_values(body, sent)
    if "status" in vals and not vals["status"]:
        raise HTTPException(422, "Status angeben")
    async with pg.transaction() as con:
        cur = await _site(con, sid, lock=True)
        merged = {f: cur.get(f) for f in _WRITABLE}
        merged.update(vals)
        relink = [f for f in ("pro_id", "prospect_id") if f in vals and vals[f] != cur.get(f)]
        # A business or a Prospector business is asked for when the links are
        # changed. A site whose business was erased keeps neither and must
        # stay editable (status, dates, DNS), so other changes pass, also
        # when the edit form sends the empty links back unchanged.
        if relink and not merged.get("pro_id") and not merged.get("prospect_id"):
            raise HTTPException(422, "Betrieb oder Prospector-Betrieb angeben")
        dns_changed = "dns_snapshot" in vals and vals["dns_snapshot"] != cur.get("dns_snapshot")
        if dns_changed and cur.get("dns_snapshot") and not body.replace_dns_snapshot:
            raise HTTPException(409, {
                "code": "dns_replace",
                "detail": "Es ist schon ein DNS-Stand erfasst. Ersetzen Sie ihn ausdrücklich; der bisherige "
                          "bleibt im Verlauf erhalten."})
        if merged.get("live_on") and merged.get("ended_on") and merged["ended_on"] < merged["live_on"]:
            raise HTTPException(422, "Das Enddatum liegt vor dem Livegang")
        # A demo belongs to its prospect: a new prospect drops the old demo.
        if "prospect_id" in vals and "source_demo_id" not in vals \
                and merged.get("prospect_id") != cur.get("prospect_id"):
            vals["source_demo_id"] = merged["source_demo_id"] = None
        check = {k: merged[k] for k in _UUIDS}
        await _check_links(con, check, keep_pro=cur.get("pro_id"))
        # A billed month is the record behind an invoice to one business, and
        # that business's erasure decides about it: a link already set is
        # not moved or removed while the site has a billed month (filling an
        # empty one is fine).
        moved = [f for f in ("pro_id", "prospect_id") if cur.get(f) and check[f] != cur.get(f)]
        if moved and await con.fetchval(
                "select 1 from customer_site_months where site_id = $1::uuid limit 1", sid):
            raise HTTPException(409, {
                "code": "billed_relink",
                "detail": "Diese Website hat abgerechnete Monate. Betrieb und Prospector-Betrieb lassen sich "
                          "erst ändern, wenn die Abrechnungen aufgehoben sind."})
        if check["pro_id"] != merged.get("pro_id"):
            vals["pro_id"] = check["pro_id"]
        if dns_changed and cur.get("dns_snapshot"):
            await con.execute(
                "insert into customer_site_dns_history (site_id, snapshot, taken_at, replaced_by) "
                "values ($1::uuid, $2, $3, $4::uuid)", sid, cur["dns_snapshot"], cur.get("dns_snapshot_at"),
                user["id"])
        sets, args = [], [sid]
        for f, v in vals.items():
            args.append(v)
            sets.append(f"{f} = ${len(args)}" + ("::uuid" if f in _UUIDS else ""))
            if f == "dns_snapshot" and dns_changed:
                # When the records were noted down: the runbook asks for them
                # before any DNS change, so the time matters.
                sets.append(f"dns_snapshot_at = case when ${len(args)}::text is null then null else now() end")
        args.append(user["id"])
        sets.append(f"updated_by = ${len(args)}::uuid")
        await con.execute(f"update customer_sites set {', '.join(sets)} where id = $1::uuid", *args)
    return await _detail(sid)


@router.delete("/{sid}")
async def delete_site(sid: str, _: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        if await con.fetchval("select 1 from customer_site_months where site_id = $1::uuid limit 1", sid):
            raise HTTPException(409, "Diese Website hat abgerechnete Monate und wird nicht gelöscht. "
                                     "Setzen Sie den Status auf „beendet“.")
        await con.execute("delete from customer_sites where id = $1::uuid", sid)
    return {"ok": True}


# ── the minutes log ────────────────────────────────────────────────────

async def _refuse_billed(con, sid: str, d: date) -> None:
    m = await con.fetchrow(
        "select invoice_no from customer_site_months where site_id = $1::uuid and month = $2",
        sid, d.replace(day=1))
    if m:
        raise HTTPException(409, {"code": "month_billed", "month": sm.month_key(d),
                                  "detail": f"{d:%m/%Y} ist abgerechnet (Rechnung {m['invoice_no']}) "
                                            "und kann nicht mehr geändert werden."})


def _not_future(d: date) -> None:
    if d > local_time.today("AT"):
        raise HTTPException(422, "Das Datum liegt in der Zukunft")


async def _entry(con, sid: str, eid: str) -> dict:
    try:
        row = await con.fetchrow(
            "select id::text as id, work_date, minutes, what, requested_by, approved "
            "from customer_site_entries where id = $1::uuid and site_id = $2::uuid", eid, sid)
    except Exception:  # noqa: BLE001 — malformed id
        row = None
    if not row:
        raise HTTPException(404, "Eintrag nicht gefunden")
    return dict(row)


@router.post("/{sid}/entries", status_code=201)
async def add_entry(sid: str, body: EntryIn, user: dict = Depends(require_admin)):
    what = _clean(body.what)
    if body.work_date is None or body.minutes is None or not what:
        raise HTTPException(422, "Datum, Minuten und was geändert wurde angeben")
    _not_future(body.work_date)
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        await _refuse_billed(con, sid, body.work_date)
        await con.execute(
            "insert into customer_site_entries (site_id, work_date, minutes, what, requested_by, approved, "
            "created_by, updated_by) values ($1::uuid, $2, $3, $4, $5, $6, $7::uuid, $7::uuid)",
            sid, body.work_date, body.minutes, what, _clean(body.requested_by), bool(body.approved),
            user["id"])
    return await _detail(sid)


@router.patch("/{sid}/entries/{eid}")
async def update_entry(sid: str, eid: str, body: EntryIn, user: dict = Depends(require_admin)):
    sent = body.model_fields_set & {"work_date", "minutes", "what", "requested_by", "approved"}
    if not sent:
        raise HTTPException(422, "Nichts zu speichern")
    vals: dict[str, Any] = {}
    for f in sent:
        v = getattr(body, f)
        if f in ("what", "requested_by"):
            v = _clean(v)
        if v is None and f in ("work_date", "minutes", "what", "approved"):
            raise HTTPException(422, "Datum, Minuten, Beschreibung und Freigabe dürfen nicht leer sein")
        vals[f] = v
    if "work_date" in vals:
        _not_future(vals["work_date"])
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        cur = await _entry(con, sid, eid)
        await _refuse_billed(con, sid, cur["work_date"])
        if "work_date" in vals:
            await _refuse_billed(con, sid, vals["work_date"])
        sets, args = [], [eid, sid]
        for f, v in vals.items():
            args.append(v)
            sets.append(f"{f} = ${len(args)}")
        args.append(user["id"])
        sets.append(f"updated_by = ${len(args)}::uuid")
        await con.execute(
            f"update customer_site_entries set {', '.join(sets)} where id = $1::uuid and site_id = $2::uuid",
            *args)
    return await _detail(sid)


@router.delete("/{sid}/entries/{eid}")
async def delete_entry(sid: str, eid: str, _: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        cur = await _entry(con, sid, eid)
        await _refuse_billed(con, sid, cur["work_date"])
        await con.execute("delete from customer_site_entries where id = $1::uuid and site_id = $2::uuid",
                          eid, sid)
    return await _detail(sid)


# ── a month: abgerechnet, CSV ──────────────────────────────────────────

def _month(ym: str) -> date:
    m = sm.parse_month(ym)
    if not m:
        raise HTTPException(422, "Monat als JJJJ-MM angeben")
    return m


@router.post("/{sid}/months/{ym}/bill")
async def bill_month(sid: str, ym: str, body: BillIn, user: dict = Depends(require_admin)):
    """Mark a month "abgerechnet" with the number of the invoice the owner
    issued from their own business. Stores what was billed and locks the
    month's entries."""
    month = _month(ym)
    this_month = local_time.today("AT").replace(day=1)
    if month > this_month:
        raise HTTPException(422, "Ein Monat in der Zukunft kann nicht abgerechnet werden")
    if month == this_month:
        # A billed month takes no more entries: work done later this month
        # could not be logged, or would land in the wrong month.
        raise HTTPException(422, {"code": "running_month",
                                  "detail": "Der laufende Monat kann erst nach seinem Ende abgerechnet werden."})
    invoice_no = _clean(body.invoice_no)
    if not invoice_no:
        raise HTTPException(422, "Rechnungsnummer angeben")
    terms = await _terms()
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        await _refuse_billed(con, sid, month)
        s = sm.month_summary(await _entries(con, sid, month), terms)
        if s["problems"]:
            raise HTTPException(409, {"code": "catalogue", "problems": s["problems"],
                                      "detail": " ".join(sm.PROBLEMS.get(p, p) for p in s["problems"])})
        if not s["total_minutes"]:
            raise HTTPException(409, {"code": "empty_month", "detail": "In diesem Monat gibt es keine Einträge."})
        if s["unapproved_minutes"] and not body.accept_unapproved:
            raise HTTPException(409, {
                "code": "unapproved", "minutes": s["unapproved_minutes"],
                "detail": f"{s['unapproved_minutes']} Minuten über dem Inklusivkontingent haben keine "
                          "Freigabe des Kunden. Sie bleiben unberechnet, solange der Monat abgerechnet ist; "
                          "nachholen lässt sich das nur, wenn Sie die Abrechnung aufheben."})
        await con.execute(
            """insert into customer_site_months
                 (site_id, month, invoice_no, billed_by, allowance_minutes, total_minutes, included_minutes,
                  billable_minutes, unapproved_minutes, hourly_price, price_unit, price_term, amount_net)
               values ($1::uuid, $2, $3, $4::uuid, $5, $6, $7, $8, $9, $10, $11, $12, $13)""",
            sid, month, invoice_no, user["id"], s["allowance_minutes"], s["total_minutes"],
            s["included_minutes"], s["billable_minutes"], s["unapproved_minutes"], s["hourly_price"],
            s["unit"], s["term"], s["amount_net"])
    return await _detail(sid)


@router.delete("/{sid}/months/{ym}/bill")
async def unbill_month(sid: str, ym: str, _: dict = Depends(require_admin)):
    """"Abrechnung aufheben": for an invoice that was cancelled (Storno) or a
    wrong number. The month's entries can be changed again."""
    month = _month(ym)
    async with pg.transaction() as con:
        await _site(con, sid, lock=True)
        n = await con.fetchval(
            "with d as (delete from customer_site_months where site_id = $1::uuid and month = $2 "
            "returning 1) select count(*) from d", sid, month)
    if not n:
        raise HTTPException(404, "Dieser Monat ist nicht abgerechnet")
    return await _detail(sid)


def _de_num(v: Any) -> str:
    return "" if v is None else f"{float(v):.2f}".replace(".", ",")


def _hours(minutes: int) -> str:
    return f"{minutes / 60:.2f}".replace(".", ",")


@router.get("/{sid}/months/{ym}/export.csv")
async def month_csv(sid: str, ym: str, _: dict = Depends(require_admin)):
    """The month as a CSV for the invoice: every entry with its split, then
    the totals. Semicolons and a BOM, for Excel in a German locale."""
    month = _month(ym)
    terms = await _terms()
    async with pg.connection() as con:
        site = await _site(con, sid)
        entries = await _entries(con, sid, month)
        billed = (await _months_billed(con, sid)).get(month)
    s = _month_out(month, entries, terms, billed)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    w.writerow(["Datum", "Minuten", "Inklusive", "Abrechenbar", "Ohne Freigabe", "Freigabe Kunde",
                "Was geändert", "Wer beauftragt"])
    for e in s["entries"]:
        d = date.fromisoformat(e["work_date"])
        w.writerow(csv_safe.row([
            d.strftime("%d.%m.%Y"), e["minutes"], e["included_minutes"], e["billable_minutes"],
            e["unapproved_minutes"], "ja" if e["approved"] else "nein", e["what"], e["requested_by"] or ""]))
    w.writerow([])
    unit = s.get("unit") or ""
    rows = [
        ("Website", _site_name(site)),
        ("Betrieb", site.get("business_name") or site.get("prospect_name") or ""),
        ("Monat", f"{month:%m/%Y}"),
        ("Minuten gesamt", s["total_minutes"]),
        ("Inklusive (Kontingent)", f"{s['included_minutes']} von {s['allowance_minutes'] or 0}"),
        ("Abrechenbar, auf 15 Minuten aufgerundet", s["billable_minutes"]),
        ("Abrechenbar in Stunden", _hours(s["billable_minutes"])),
        ("Ohne Freigabe, nicht abgerechnet", s["unapproved_minutes"]),
        (f"Preis ({unit})".strip(), _de_num(s["hourly_price"])),
        ("Betrag netto", _de_num(s["amount_net"])),
        ("Bedingungen", s.get("term") or ""),
        ("Rechnungsnummer", (s["billed"] or {}).get("invoice_no") or "noch nicht abgerechnet"),
    ]
    for k, v in rows:
        w.writerow(csv_safe.row([k, v]))
    name = f"website-{_file_slug(_site_name(site))}-{sm.month_key(month)}.csv"
    readable = f"website-{_site_name(site)}-{sm.month_key(month)}.csv"
    # Header values travel as Latin-1: the plain name is ASCII only, the
    # readable one (Kovač, Yılmaz, an IDN domain) goes as RFC 5987 UTF-8.
    disp = f'attachment; filename="{name}"; filename*=UTF-8\'\'{quote(readable, safe="")}'
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={
        **NOINDEX, "Content-Disposition": disp})


def _file_slug(text: str) -> str:
    """ASCII letters, digits, dot and hyphen: "Kovač Installationen" ->
    "Kovac-Installationen"."""
    flat = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = "".join(ch if ch.isalnum() or ch in ".-" else "-" for ch in flat).strip("-")[:60]
    return slug or "site"

