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
                            database would put the block straight back);
  * `phone_e164()`        – the one reading of a phone number (migration 075
                            has the same rules in SQL, prospect_phone_e164);
  * `twin_group()`        – a business and its duplicate rows (duplicate_of),
                            which an objection or erasure always takes along.
"""
from __future__ import annotations

import hashlib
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
    return re.sub(r"[^0-9]", "", s or "")


COUNTRY_CODES = {"AT": "43", "DE": "49"}


def phone_e164(s: Optional[str], country: Optional[str] = "AT") -> Optional[str]:
    """A phone number as E.164 ("+4315550009"), however it was written.

    "+43 1 555 0009", "0043 1 555 0009" and, for an Austrian business,
    "01 555 0009" are one number. "00" becomes "+", a leading national "0"
    becomes the country code (AT +43, DE +49), "(0)" is dropped. Digits
    that already start with 43 or 49 are read as international (that is how
    the block list stored "+43 …" before). Same rules as the SQL function
    prospect_phone_e164 (migration 075); a test runs both."""
    raw = re.sub(r"\(0\)", "", s or "").strip()
    d = digits(raw)
    if len(d) < 3:
        return None
    cc = COUNTRY_CODES.get((country or "").strip().upper() or "AT")
    if raw.startswith("+"):
        v = "+" + d
    elif d.startswith("00"):
        v = "+" + d[2:]
    elif d.startswith("0") and cc:
        v = "+" + cc + d[1:]
    elif d.startswith(("43", "49")):
        v = "+" + d
    elif cc:
        v = "+" + cc + d
    else:
        v = "+" + d
    return re.sub(r"^\+(43|49)0", r"+\1", v)


def hashed(kind: str, value: str) -> str:
    """The block-list hash of a value (SQL prospect_hash). A phone is hashed
    over its E.164 digits without the plus (migration 075)."""
    if kind == "phone":
        value = value.lstrip("+")
    return "h:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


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
    ph = phone_e164(p.get("phone"), p.get("country"))
    if ph:
        out.append(("phone", ph))
    em = (p.get("email") or "").strip().lower()
    if "@" in em:
        out.append(("email", em))
    # The address an e-mail consent was given for (migration 096) is the
    # business's own, and campaign e-mail goes nowhere else: it is blocked
    # with the business even when it is no longer the stored address.
    ca = str(p.get("email_consent_address") or "").strip().lower()
    if "@" in ca and ca != em:
        out.append(("email", ca))
    return [(k, v) for k, v in out if len(v) >= 3]


async def twin_group(con, pids: Iterable[str], limit: int = 200) -> list[str]:
    """These prospects and every row linked to them as a duplicate twin, in
    either direction and transitively (a Google row and its OSM copies)."""
    ids = list(dict.fromkeys(str(x) for x in pids))
    if not ids:
        return []
    rows = await con.fetch(
        "with recursive g(id) as ("
        "  select unnest($1::uuid[])"
        "  union"
        "  select e.other from g cross join lateral ("
        "    select p.id as other from prospects p where p.duplicate_of = g.id"
        "    union all"
        "    select p.duplicate_of from prospects p where p.id = g.id and p.duplicate_of is not null) e"
        ") select id::text as id from g limit $2", ids, limit)
    out = [r["id"] for r in rows]
    return ids + [x for x in out if x not in ids]


async def record_objection(con, pids: Iterable[str], by: Optional[str], *,
                           note: str = "Objection recorded", reason: Optional[str] = None,
                           block_identifiers: Optional[Iterable[str]] = None) -> int:
    """Block these prospects (and their duplicate twins) for good. Returns how
    many were newly blocked.

    `block_identifiers` limits which of them put their own identifiers on the
    block list (default: all). A public /remove request matched only by the
    address or phone it gave blocks those, not the business's whole domain.

    Runs inside the caller's transaction (`con`)."""
    ids = await twin_group(con, pids)
    if not ids:
        return 0
    own = None if block_identifiers is None else set(await twin_group(con, block_identifiers))
    rows = await con.fetch(
        "select id::text as id, name, place_id, domain, phone, email::text as email, "
        "email_consent_address::text as email_consent_address, country, do_not_contact "
        "from prospects where id = any($1::uuid[])", ids)
    entries: dict[tuple[str, str], str] = {}
    for p in rows:
        if own is not None and p["id"] not in own:
            continue
        why = (reason or f"Objection: {p['name']}")[:500]
        for k, v in objection_entries(dict(p)):
            entries.setdefault((k, v), why)
    if entries:
        # One statement: the block list's trigger then runs once (migration
        # 075), not once per row.
        await con.execute(
            "insert into prospect_suppressions (kind, value, reason) "
            "select * from unnest($1::text[], $2::text[], $3::text[]) "
            "on conflict (kind, value) do nothing",
            [k for k, _ in entries], [v for _, v in entries], list(entries.values()))
    # The suppression trigger has blocked most of them already; this catches a
    # business with no identifier at all, and stamps the activity time.
    newly = [p["id"] for p in rows if not p["do_not_contact"]]
    await con.execute(
        "update prospects set do_not_contact = true, status = 'do_not_contact', last_activity_at = now() "
        "where id = any($1::uuid[])", [p["id"] for p in rows])
    if newly:
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "select unnest($1::uuid[]), 'objection', 'do_not_contact', $2, $3::uuid",
            newly, note, by)
    # Open invite and demo links stop working with the objection.
    try:
        await con.execute("update prospects set invite_hash = null, invite_expires_at = null "
                          "where id = any($1::uuid[]) and invite_hash is not null", ids)
        await con.execute("update prospect_demos set share_hash = null, share_expires_at = null "
                          "where prospect_id = any($1::uuid[]) and share_hash is not null", ids)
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
        "lateral prospect_suppression_keys(p.place_id, p.domain, p.phone, p.email::text, p.emails, p.country) k "
        "where p.id = $1::uuid and s.kind = k.kind and s.value = k.value and s.value not like 'h:%' "
        "returning s.kind, s.value", pid)
    return [(r["kind"], r["value"]) for r in rows]
