"""The Prospector's objection rules, in one place.

The database enforces the block itself (migration 070: a prospect matching
the block list, or marked do_not_contact, cannot be contactable, whichever
path writes it). This module is the Python half that every route uses:

  * `blocked(p)`          – whether a prospect may be worked at all;
  * `require_open(p, …)`  – the 409 every outreach, demo and build path raises;
  * `record_objection()`  – the only way an objection is written: the flag,
                            block-list rows for the business's own identifiers
                            (so a re-import comes in blocked), a log entry,
                            and running website builds stopped;
  * `lift_block()`        – the deliberate reverse, which also removes the
                            business's block-list rows (otherwise the
                            database would put the block straight back).
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from fastapi import HTTPException

from repositories.privacy import FREEMAIL

# Hosts many businesses share: a block on one of these would block them all.
SHARED_HOSTS = FREEMAIL | frozenset({
    "jimdo.com", "jimdosite.com", "wixsite.com", "wix.com", "webnode.at", "webnode.de",
    "business.site", "sites.google.com", "wordpress.com", "blogspot.com", "one.com",
})


def digits(s: Optional[str]) -> str:
    return re.sub(r"\D", "", s or "")


def blocked(p: dict) -> bool:
    return bool(p.get("do_not_contact") or p.get("status") == "do_not_contact")


def require_open(p: dict, what: str = "contact") -> None:
    """Refuse anything done *for* a business that objected."""
    if blocked(p):
        raise HTTPException(409, f"This business objected – no {what}")


def objection_entries(p: dict) -> list[tuple[str, str]]:
    """The block-list rows an objection by this business writes: its own
    identifiers, never a host or mail provider others share."""
    out: list[tuple[str, str]] = []
    if p.get("place_id"):
        out.append(("place_id", str(p["place_id"]).strip()))
    dom = (p.get("domain") or "").strip().lower()
    if dom and dom not in SHARED_HOSTS and not any(dom.endswith("." + h) for h in ("wixsite.com", "jimdosite.com")):
        out.append(("domain", dom))
    ph = digits(p.get("phone"))
    if ph:
        out.append(("phone", ph))
    em = (p.get("email") or "").strip().lower()
    if "@" in em:
        out.append(("email", em))
    return [(k, v) for k, v in out if len(v) >= 3]


async def record_objection(con, pids: Iterable[str], by: Optional[str], *,
                           note: str = "Objection recorded", reason: Optional[str] = None) -> int:
    """Block these prospects for good. Returns how many were newly blocked.

    Runs inside the caller's transaction (`con`)."""
    ids = list(dict.fromkeys(str(x) for x in pids))
    if not ids:
        return 0
    rows = await con.fetch(
        "select id::text as id, name, place_id, domain, phone, email::text as email, do_not_contact "
        "from prospects where id = any($1::uuid[])", ids)
    entries = []
    for p in rows:
        why = (reason or f"Objection: {p['name']}")[:500]
        entries += [(k, v, why) for k, v in objection_entries(dict(p))]
    if entries:
        await con.executemany(
            "insert into prospect_suppressions (kind, value, reason) values ($1, $2, $3) "
            "on conflict (kind, value) do nothing", entries)
    # The suppression trigger has blocked most of them already; this catches a
    # business with no identifier at all, and stamps the activity time.
    newly = [p["id"] for p in rows if not p["do_not_contact"]]
    await con.execute(
        "update prospects set do_not_contact = true, status = 'do_not_contact', last_activity_at = now() "
        "where id = any($1::uuid[])", [p["id"] for p in rows])
    await con.executemany(
        "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
        "values ($1::uuid, 'objection', 'do_not_contact', $2, $3::uuid)",
        [(p["id"], note, by) for p in rows if not p["do_not_contact"]])
    # Open invite and demo links stop working with the objection.
    try:
        await con.execute("update prospects set invite_hash = null, invite_expires_at = null "
                          "where id = any($1::uuid[])", ids)
        await con.execute("update prospect_demos set share_hash = null, share_expires_at = null "
                          "where prospect_id = any($1::uuid[])", ids)
    except Exception:  # noqa: BLE001 — migration 073 not applied: no links exist
        pass
    # A demo is built to market to the business; an objection ends that.
    try:
        await con.execute(
            "update prospect_builds set status = 'failed', finished_at = now(), updated_at = now(), "
            "error = 'Einspruch – Build abgebrochen' "
            "where prospect_id = any($1::uuid[]) and status in ('researching','building','finishing')", ids)
    except Exception:  # noqa: BLE001 — migration 023 not applied: nothing to stop
        pass
    return len(newly)


async def lift_block(con, pid: str) -> list[tuple[str, str]]:
    """Remove the block-list rows that match this prospect. Returns them, so
    the log can say exactly what was lifted."""
    rows = await con.fetch(
        "delete from prospect_suppressions s using prospects p, "
        "lateral prospect_suppression_keys(p.place_id, p.domain, p.phone, p.email::text, p.emails) k "
        "where p.id = $1::uuid and s.kind = k.kind and s.value = k.value and s.value not like 'h:%' "
        "returning s.kind, s.value", pid)
    return [(r["kind"], r["value"]) for r in rows]
