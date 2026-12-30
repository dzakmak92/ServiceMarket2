"""Shared pro-scoping helper for the Postgres routes.

Every tenant query is scoped by `pro_profiles.id`. Resolving it in one place
means a route can never accidentally skip the check.
"""
from __future__ import annotations

from fastapi import HTTPException

from auth import id_or_legacy
from db import pg


async def require_pro_id(user: dict) -> str:
    """Resolve the caller's pro_profiles.id, or refuse.

    During the Mongo→Postgres transition the JWT still carries the legacy
    Mongo user id, so we fall back to matching on `legacy_id`. That fallback
    is removed once the import is verified and the legacy columns are dropped.
    """
    if user.get("role") != "tradesperson":
        raise HTTPException(403, "Tradesperson account required")

    pro_id = await pg.fetchval(
        """
        select p.id from pro_profiles p
          join users u on u.id = p.user_id
         where u.id = $1 or u.legacy_id = $2
         limit 1
        """,
        *id_or_legacy(user["_id"]),
    )
    if not pro_id:
        raise HTTPException(404, "Pro profile not found")
    return str(pro_id)


async def user_uuid(user: dict) -> str | None:
    """The caller's users.id, for "who did it" columns (the JWT may still
    carry the legacy id). None when there is no such row."""
    uid = str(user.get("_id") or "")
    if not uid:
        return None
    found = await pg.fetchval(
        "select id::text from users where id = $1 or legacy_id = $2 limit 1", *id_or_legacy(uid))
    return found
