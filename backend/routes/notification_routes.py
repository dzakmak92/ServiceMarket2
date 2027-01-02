"""The header bell (Postgres).

The bell polled /api/notifications on every page and got a 404, because the
router behind it was never ported from the marketplace build. The table has
existed since migration 007; this reads it. No stream endpoint: a serverless
function cannot hold a connection open, so the client polls.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from auth import get_current_user
from db import pg

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(limit: int = Query(default=50, ge=1, le=500),
                             user: dict = Depends(get_current_user)):
    rows = await pg.fetch(
        """
        select id::text as id, kind, kind as type, title, body, link_to,
               job_id::text as job_id, is_read, created_at
          from notifications where user_id = $1
         order by created_at desc limit $2
        """, user["id"], limit)
    n = await pg.fetchrow(
        "select count(*) as total, count(*) filter (where not is_read) as unread "
        "from notifications where user_id = $1", user["id"])
    return {"notifications": rows, "unread": int(n["unread"] or 0), "total": int(n["total"] or 0)}


@router.patch("/read-all")
async def mark_all_read(user: dict = Depends(get_current_user)):
    await pg.execute(
        "update notifications set is_read = true where user_id = $1 and not is_read", user["id"])
    return {"ok": True}


@router.patch("/{notification_id}/read")
async def mark_read(notification_id: str, user: dict = Depends(get_current_user)):
    try:
        row = await pg.fetchrow(
            "update notifications set is_read = true where id = $1::uuid and user_id = $2 "
            "returning id", notification_id, user["id"])
    except Exception:  # a malformed id is a 404, not a 500
        row = None
    if not row:
        raise HTTPException(404, "Benachrichtigung nicht gefunden")
    return {"ok": True}


@router.delete("")
async def clear_all(user: dict = Depends(get_current_user)):
    await pg.execute("delete from notifications where user_id = $1", user["id"])
    return {"ok": True}
