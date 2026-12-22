"""The notification bell.

The header polled /api/notifications every 90 seconds and got 404 each time,
so the bell could never show anything. The table has existed since 007; this
reads it. There is deliberately no /stream: a serverless function cannot hold
a connection open, and the poll already covers it.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from auth import get_current_user
from db import pg

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(user: dict = Depends(get_current_user)):
    rows = await pg.fetch(
        """
        select id::text as id, kind, title, body, link_to, job_id::text as job_id,
               is_read, created_at
          from notifications
         where user_id = $1
         order by created_at desc
         limit 50
        """, user["id"])
    unread = await pg.fetchval(
        "select count(*) from notifications where user_id = $1 and not is_read", user["id"])
    return {"notifications": rows, "unread": unread}


# Declared before /{nid}/read so "read-all" is never taken for an id.
@router.patch("/read-all")
async def read_all(user: dict = Depends(get_current_user)):
    await pg.execute(
        "update notifications set is_read = true where user_id = $1 and not is_read", user["id"])
    return {"ok": True}


@router.patch("/{nid}/read")
async def read_one(nid: str, user: dict = Depends(get_current_user)):
    done = await pg.fetchval(
        "update notifications set is_read = true where id::text = $1 and user_id = $2 returning id::text",
        nid, user["id"])
    if not done:
        raise HTTPException(404, "Notification not found")
    return {"ok": True}


@router.delete("")
async def clear_all(user: dict = Depends(get_current_user)):
    await pg.execute("delete from notifications where user_id = $1", user["id"])
    return {"ok": True}
