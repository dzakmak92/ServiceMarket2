"""Feedback from pros, and the admin's answer to it.

/feedback (the page behind "Feedback & Support" in the user menu) posted to
/api/feedback and listed /api/feedback/mine, and the admin Feedback tab read
/api/admin/feedback — none of it was mounted, so a pro's message was lost
with a "Not Found" and the tab showed an empty list. The table has existed
since migration 007; 040 adds the rating and reply columns these screens use.

A reply also lands in the pro's notification bell, and a new message in each
admin's, so neither side has to keep reopening the page to find out.
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from auth import ADMIN_EMAILS, get_current_user, require_admin
from db import pg

router = APIRouter(prefix="/feedback", tags=["feedback"])
admin_router = APIRouter(prefix="/admin/feedback", tags=["admin"])

KINDS = ("feedback", "feature", "issue")
STATUSES = ("open", "in_progress", "resolved", "closed")

_COLUMNS = """f.id::text as id, f.kind, f.subject, f.message, f.rating, f.status,
              f.admin_response, f.created_at, f.updated_at, f.resolved_at"""


class FeedbackIn(BaseModel):
    # Strip before the length checks: "   " passed min_length=3 and was
    # stored as an empty subject once the handler stripped it.
    model_config = ConfigDict(str_strip_whitespace=True)

    kind: Literal["feedback", "feature", "issue"] = "feedback"
    subject: str = Field(min_length=3, max_length=140)
    message: str = Field(min_length=5, max_length=4000)
    rating: Optional[int] = Field(default=None, ge=1, le=5)


@router.post("", status_code=201)
async def submit(body: FeedbackIn, user: dict = Depends(get_current_user)):
    # A star rating only means something on general feedback; on a bug
    # report it would read as a verdict on the bug.
    rating = body.rating if body.kind == "feedback" else None
    row = await pg.fetchrow(
        f"""
        insert into feedback (user_id, kind, subject, message, rating)
        values ($1, $2, $3, $4, $5)
        returning {_COLUMNS.replace('f.', '')}
        """, user["id"], body.kind, body.subject, body.message, rating)
    await _notify_admins(user, body.kind, body.subject)
    return row


@router.get("/mine")
async def mine(user: dict = Depends(get_current_user)):
    rows = await pg.fetch(
        f"select {_COLUMNS} from feedback f where f.user_id = $1 order by f.created_at desc limit 200",
        user["id"])
    return {"items": rows}


async def _notify_admins(sender: dict, kind: str, subject: str) -> None:
    """Put the new message in every admin's bell. Best effort: the feedback is
    already stored, and a failed notification must not turn that into a 500."""
    try:
        await pg.execute(
            """
            insert into notifications (user_id, kind, title, body, link_to)
            select u.id, 'feedback_new', $1, $2, '/admin'
              from users u
             where u.deleted_at is null
               and (u.role = 'admin' or (u.is_email_verified
                    and lower(u.email::text) = any($3::text[])))
               and u.id <> $4
            """,
            f"Neues {'Feedback' if kind == 'feedback' else 'Feature-Wunsch' if kind == 'feature' else 'Problem'}",
            f"{sender.get('name') or sender.get('email')}: {subject}"[:240],
            sorted(ADMIN_EMAILS), sender["id"])
    except Exception:  # noqa: BLE001 — see docstring
        pass


# ── Admin ──────────────────────────────────────────────────────────────

@admin_router.get("")
async def admin_list(kind: Optional[str] = Query(default=None, pattern="^(feedback|feature|issue)$"),
                     status: Optional[str] = Query(default=None, pattern="^(open|in_progress|resolved|closed)$"),
                     q: Optional[str] = None,
                     year: Optional[int] = None,
                     page: int = Query(default=1, ge=1),
                     per_page: int = Query(default=25, ge=1, le=200),
                     _: dict = Depends(require_admin)):
    where = ["true"]
    args: list = []
    if kind:
        args.append(kind)
        where.append(f"f.kind = ${len(args)}")
    if status:
        args.append(status)
        where.append(f"f.status = ${len(args)}")
    if q:
        args.append(f"%{q.strip()}%")
        n = len(args)
        where.append(f"(f.subject ilike ${n} or f.message ilike ${n} or coalesce(u.name, '') ilike ${n}"
                     f" or coalesce(u.email::text, '') ilike ${n})")
    if year:
        args.append(year)
        where.append(f"extract(year from f.created_at) = ${len(args)}")
    cond = " and ".join(where)
    base = f"from feedback f left join users u on u.id = f.user_id where {cond}"

    total = await pg.fetchval(f"select count(*) {base}", *args)
    page_args = [*args, per_page, (page - 1) * per_page]
    rows = await pg.fetch(
        f"""
        select {_COLUMNS}, u.name as user_name, u.email::text as user_email
          {base}
         order by (f.status = 'open') desc, f.created_at desc
         limit ${len(page_args) - 1} offset ${len(page_args)}
        """, *page_args)

    # Counts ignore the filters on purpose: they label the filter chips, and a
    # chip that read 0 the moment another chip was picked would be useless.
    agg = await pg.fetchrow(
        """
        select count(*) as all,
               count(*) filter (where kind = 'feedback') as feedback,
               count(*) filter (where kind = 'feature') as feature,
               count(*) filter (where kind = 'issue') as issue,
               count(*) filter (where status = 'open') as status_open,
               count(*) filter (where status = 'in_progress') as status_in_progress,
               count(*) filter (where status = 'resolved') as status_resolved,
               count(*) filter (where status = 'closed') as status_closed
          from feedback
        """)
    return {"items": rows, "total": total, "page": page, "per_page": per_page, "counts": dict(agg)}


class FeedbackPatch(BaseModel):
    status: Optional[Literal["open", "in_progress", "resolved", "closed"]] = None
    admin_response: Optional[str] = Field(default=None, max_length=4000)


@admin_router.patch("/{feedback_id}")
async def admin_update(feedback_id: str, body: FeedbackPatch, _: dict = Depends(require_admin)):
    before = await pg.fetchrow(
        "select id, user_id, subject, admin_response from feedback where id::text = $1", feedback_id)
    if not before:
        raise HTTPException(404, "Feedback not found")
    if body.status is None and body.admin_response is None:
        raise HTTPException(400, "Nothing to change")

    reply = body.admin_response.strip() if body.admin_response is not None else None
    row = await pg.fetchrow(
        f"""
        update feedback f
           set status = coalesce($2, f.status),
               admin_response = case when $3::boolean then nullif($4, '') else f.admin_response end,
               resolved_at = case
                   when coalesce($2, f.status) in ('resolved', 'closed') then coalesce(f.resolved_at, now())
                   else null end,
               updated_at = now()
         where f.id = $1
        returning {_COLUMNS}
        """, before["id"], body.status, reply is not None, reply)

    # Tell the pro when there is a new answer to read — not on every status
    # flip, which would be noise.
    if reply and reply != (before["admin_response"] or "") and before["user_id"]:
        try:
            await pg.execute(
                "insert into notifications (user_id, kind, title, body, link_to) "
                "values ($1, 'feedback_reply', $2, $3, '/feedback')",
                before["user_id"], "Antwort auf Ihr Feedback", (before["subject"] or "")[:240])
        except Exception:  # noqa: BLE001 — the reply is saved; the bell is a courtesy
            pass
    return row
