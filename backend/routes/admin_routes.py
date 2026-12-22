"""Admin: users, bans and which calculators each pro may use.

The admin panel (frontend/src/pages/admin) called /api/admin/users and
/api/admin/users/{id}/ban long before anything answered them. This router
answers those two, plus the per-pro calculator switch: the admin enables the
Gewerke a pro holds a trade licence (Gewerbeschein) for.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from auth import require_admin
from db import pg
from services import storage, trades

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/trades")
async def list_trades(_: dict = Depends(require_admin)):
    """The switchable calculators, in display order, with the default set."""
    return {
        "trades": [{"key": k, "label": trades.LABELS.get(k, k)} for k in trades.ALL_TRADES],
        "default": list(trades.DEFAULT_TRADES),
    }


@router.get("/users")
async def list_users(role: Optional[str] = Query(default=None, pattern="^(tradesperson|customer|admin)$"),
                     q: Optional[str] = None,
                     year: Optional[int] = None,
                     page: int = Query(default=1, ge=1),
                     per_page: int = Query(default=25, ge=1, le=200),
                     _: dict = Depends(require_admin)):
    where = ["u.deleted_at is null"]
    args: list = []
    if role:
        args.append(role)
        where.append(f"u.role::text = ${len(args)}")
    if q:
        args.append(f"%{q.strip()}%")
        n = len(args)
        where.append(f"(u.name ilike ${n} or u.email::text ilike ${n} or coalesce(u.city, '') ilike ${n}"
                     f" or coalesce(p.business_name, '') ilike ${n})")
    if year:
        args.append(year)
        where.append(f"extract(year from u.created_at) = ${len(args)}")
    cond = " and ".join(where)

    total = await pg.fetchval(
        f"select count(*) from users u left join pro_profiles p on p.user_id = u.id where {cond}", *args)
    args += [per_page, (page - 1) * per_page]
    rows = await pg.fetch(
        f"""
        select u.id::text as id, u.name, u.email::text as email, u.role::text as role, u.country,
               u.city, u.phone, u.lang, u.created_at, u.onboarding_complete, u.is_email_verified,
               coalesce(u.banned, false) as banned,
               p.id::text as pro_id, p.business_name, p.licence_status, p.enabled_trades
          from users u
          left join pro_profiles p on p.user_id = u.id
         where {cond}
         order by u.created_at desc
         limit ${len(args) - 1} offset ${len(args)}
        """, *args)
    users = []
    for r in rows:
        r = dict(r)
        stored = r.pop("enabled_trades")
        r["enabled_trades"] = trades.effective(stored) if r["pro_id"] else None
        r["trades_custom"] = stored is not None
        users.append(r)
    return {"users": users, "total": total, "page": page, "per_page": per_page}


class BanIn(BaseModel):
    banned: bool


@router.patch("/users/{user_id}/ban")
async def set_ban(user_id: str, body: BanIn, admin: dict = Depends(require_admin)):
    if str(admin.get("id") or admin.get("_id")) == user_id:
        raise HTTPException(400, "You cannot ban yourself")
    done = await pg.fetchval(
        "update users set banned = $2, updated_at = now() where id::text = $1 returning id::text",
        user_id, body.banned)
    if not done:
        raise HTTPException(404, "User not found")
    return {"id": done, "banned": body.banned}


class TradesIn(BaseModel):
    trades: list[str]


@router.patch("/users/{user_id}/trades")
async def set_trades(user_id: str, body: TradesIn, _: dict = Depends(require_admin)):
    """Switch a pro's calculators. Takes the full list of enabled trades."""
    chosen = trades.clean(body.trades)
    done = await pg.fetchval(
        "update pro_profiles set enabled_trades = $2, updated_at = now() "
        "where user_id::text = $1 returning id::text",
        user_id, chosen)
    if not done:
        raise HTTPException(404, "Pro profile not found")
    return {"enabled_trades": chosen, "trades_custom": True}


# ── Document verification ──────────────────────────────────────────────
# The Verifications tab called both of these and got 404, so a document a
# pro uploaded (Settings → Firmendokumente) could never be approved and the
# badge it is for never appeared.
_DOCS = ("licence", "insurance", "meister")


async def _signed(ref: Optional[str]) -> Optional[str]:
    if not ref:
        return None
    try:
        return await storage.signed_url_for(ref)
    except Exception:  # noqa: BLE001 — a broken ref must not hide the whole queue
        return None


@router.get("/verifications")
async def verifications(_: dict = Depends(require_admin)):
    """Pros with at least one document waiting for a decision, oldest first."""
    rows = await pg.fetch(
        """
        select p.id::text as id, p.business_name,
               p.licence_file_id, p.licence_status,
               p.insurance_file_id, p.insurance_status,
               p.meister_file_id, p.meister_status,
               u.name as user_name, u.email::text as user_email,
               u.phone as user_phone, u.country as user_country
          from pro_profiles p join users u on u.id = p.user_id
         where u.deleted_at is null
           and 'pending' in (p.licence_status, p.insurance_status, p.meister_status)
         order by p.updated_at
        """)
    pros = []
    for r in rows:
        r = dict(r)
        for k in _DOCS:
            r[f"{k}_url"] = await _signed(r.pop(f"{k}_file_id"))
        pros.append(r)
    return {"pros": pros}


class VerifyIn(BaseModel):
    licence_status: Optional[str] = None
    insurance_status: Optional[str] = None
    meister_status: Optional[str] = None


@router.patch("/pros/{pro_id}/verify")
async def verify_pro(pro_id: str, body: VerifyIn, _: dict = Depends(require_admin)):
    data = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not data:
        raise HTTPException(400, "Nothing to change")
    if any(v not in ("missing", "pending", "verified", "rejected") for v in data.values()):
        raise HTTPException(400, "status must be missing, pending, verified or rejected")
    cols = list(data)
    sets = ", ".join(f"{c} = ${i}" for i, c in enumerate(cols, start=2))
    # The badges follow the statuses, in the same statement, so they cannot
    # disagree: a badge on the public profile is a claim the platform makes.
    row = await pg.fetchrow(
        f"""
        update pro_profiles set {sets}, updated_at = now()
         where id::text = $1
        returning id::text, licence_status, insurance_status, meister_status
        """, pro_id, *data.values())
    if not row:
        raise HTTPException(404, "Pro profile not found")
    await pg.execute(
        """
        update pro_profiles
           set is_licensed = (licence_status = 'verified'),
               is_verified = (licence_status = 'verified'),
               is_insured  = (insurance_status = 'verified')
         where id::text = $1
        """, pro_id)
    return dict(row)
