"""Employees of a business (migration 113): the list, their invitations, who
is on which job, and the hours per person.

Everything is scoped by pro_id, like the rest of the repositories. What an
employee's login may reach is not decided here but in services/staff_access.
The owner is a person too, but has no staff_members row: a time log without
a staff_id is the owner's.
"""
from __future__ import annotations

import csv
import hashlib
import io
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import asyncpg

from auth import get_jwt_secret
from db import pg
from services import csv_safe, local_time
from services.enquirer_confirmation import recipient_hash

# A safety cap, not a price list: what a plan includes is decided elsewhere.
MAX_STAFF = 25
INVITE_TTL = timedelta(days=7)
# Links per person an hour and per business a day: a link may be mailed, and
# nobody should be able to use that to fill a stranger's mailbox.
MAX_LINKS_PER_PERSON_HOUR = 5
MAX_LINKS_PER_BUSINESS_DAY = 40
# Mails to one address in a day, over all businesses. Past it the owner still
# gets the link, only no mail goes out.
MAX_MAILS_PER_ADDRESS_DAY = 5

COLORS = ("#0F766E", "#B45309", "#1D4ED8", "#9D174D", "#4D7C0F", "#6D28D9",
          "#B91C1C", "#0369A1", "#A16207", "#334155")

OWNER = "owner"          # the owner's key in the hours

_ready = False


async def ready() -> bool:
    """Whether migrations 113 and 119 are applied. Code deployed ahead of it must not
    turn every timer into a 500."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval("select to_regclass('staff_link_log') is not null"))
        except Exception:  # noqa: BLE001 - no database: the caller's own query answers
            return False
    return _ready


class StaffError(ValueError):
    """Refused, with a sentence for the owner."""


class EmailTaken(StaffError):
    pass


class TooMany(StaffError):
    pass


EMAIL_TAKEN = ("Diese E-Mail-Adresse kann nicht eingeladen werden. "
               "Bitte verwenden Sie eine andere Adresse.")
CAP_REACHED = f"Sie können höchstens {MAX_STAFF} Mitarbeiter anlegen."
LINKS_TOO_MANY = "Es wurden gerade mehrere Links erstellt. Bitte versuchen Sie es später erneut."


def as_uuid(v: Any) -> Optional[str]:
    try:
        return str(uuid.UUID(str(v)))
    except ValueError:
        return None


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ── the list ───────────────────────────────────────────────────────────

_MEMBER_SQL = """
select s.id::text as id, s.display_name as name, s.email::text as email, s.phone, s.role, s.color,
       s.active, s.invited_at, s.accepted_at, s.deactivated_at, u.last_login_at,
       i.expires_at as link_expires_at,
       (select min(l.started_at) from job_time_logs l
         where l.staff_id = s.id and l.stopped_at is null) as clock_since
  from staff_members s
  left join users u on u.id = s.user_id
  left join lateral (
       select expires_at from staff_invitations i
        where i.staff_id = s.id and i.used_at is null and i.revoked_at is null
        order by i.created_at desc limit 1) i on true
 where s.pro_id = $1 and s.removed_at is null {more}
 order by s.active desc, lower(s.display_name), s.created_at
"""


def _member(row: dict) -> dict:
    out = dict(row)
    if not out["active"]:
        out["status"] = "deactivated"
    elif out["accepted_at"]:
        out["status"] = "active"
    elif out["link_expires_at"] and out["link_expires_at"] > datetime.now(timezone.utc):
        out["status"] = "invited"
    else:
        out["status"] = "expired"
    return out


async def members(pro_id: str) -> list[dict]:
    return [_member(r) for r in await pg.fetch(_MEMBER_SQL.format(more=""), pro_id)]


async def member(pro_id: str, staff_id: str) -> Optional[dict]:
    sid = as_uuid(staff_id)
    if not sid:
        return None
    row = await pg.fetchrow(_MEMBER_SQL.format(more="and s.id = $2"), pro_id, sid)
    return _member(row) if row else None


async def people(pro_id: str) -> list[dict]:
    """Name and colour of everybody, for the calendar and the job file.
    Somebody taken out of the business is here too, for the hours they have."""
    return await pg.fetch(
        "select id::text as id, display_name as name, color, role, active from staff_members "
        "where pro_id = $1 order by active desc, lower(display_name)", pro_id)


async def _lock(con, pro_id: str) -> None:
    await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"staff:{pro_id}")


async def _check_cap(con, pro_id: str) -> None:
    n = await con.fetchval("select count(*) from staff_members where pro_id = $1 and active", pro_id)
    if int(n or 0) >= MAX_STAFF:
        raise StaffError(CAP_REACHED)


async def email_free(con, email: str, pro_id: str, *, but: Optional[str] = None) -> bool:
    """No account has this address, and no other open invitation of this
    business. Whose it is is not said anywhere. Another business's invitation
    is no obstacle: the first one accepted opens the account, and the unique
    address refuses the second. An admin's address is not free either,
    whether or not its account exists yet."""
    from auth import ADMIN_EMAILS
    if email.strip().lower() in ADMIN_EMAILS:
        return False
    return not await con.fetchval(
        "select exists (select 1 from users where lower(email::text) = $1::text) "
        "    or exists (select 1 from staff_members where lower(email::text) = $1::text and user_id is null "
        "               and pro_id = $3::uuid and active and ($2::uuid is null or id <> $2::uuid))", email, but, pro_id)


async def _new_link(con, pro_id: str, staff_id: str, by: Optional[str]) -> tuple[str, datetime]:
    # Counted in the log, not in staff_invitations: withdrawing an invitation
    # deletes those rows, and would start the count again.
    n = await con.fetchrow(
        "select count(*) filter (where staff_id = $2::uuid and created_at > now() - interval '1 hour') as person, "
        "       count(*) as business "
        "  from staff_link_log where pro_id = $1 and created_at > now() - interval '1 day'", pro_id, staff_id)
    if int(n["person"]) >= MAX_LINKS_PER_PERSON_HOUR or int(n["business"]) >= MAX_LINKS_PER_BUSINESS_DAY:
        raise TooMany(LINKS_TOO_MANY)
    await con.execute("insert into staff_link_log (pro_id, staff_id) values ($1, $2::uuid)", pro_id, staff_id)
    # Only the newest link works.
    await con.execute(
        "update staff_invitations set revoked_at = now() "
        "where staff_id = $1::uuid and used_at is null and revoked_at is null", staff_id)
    token = secrets.token_urlsafe(32)
    expires = await con.fetchval(
        "insert into staff_invitations (staff_id, token_hash, created_by, expires_at) "
        "values ($1::uuid, $2, $3::uuid, now() + $4) returning expires_at",
        staff_id, _hash(token), by, INVITE_TTL)
    return token, expires


async def reserve_mail(pro_id: str, staff_id: str, email: str) -> bool:
    """May this address get one more invitation mail today? Marks the newest
    link as mailed when it may, so two requests at once cannot both take the
    last place."""
    h = recipient_hash(get_jwt_secret(), email)
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"staff-mail:{h}")
        if int(await con.fetchval(
                "select count(*) from staff_link_log where address_hash = $1 "
                "and created_at > now() - interval '1 day'", h) or 0) >= MAX_MAILS_PER_ADDRESS_DAY:
            return False
        await con.execute(
            "update staff_link_log set address_hash = $3 where id = (select id from staff_link_log "
            " where pro_id = $1 and staff_id = $2::uuid order by created_at desc limit 1)", pro_id, staff_id, h)
    return True


async def invite(pro_id: str, *, name: str, role: str, email: Optional[str],
                 phone: Optional[str], by: Optional[str]) -> tuple[str, str]:
    """A new employee and the first link: (staff id, token). The token is in
    this answer only."""
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        await _check_cap(con, pro_id)
        if email and not await email_free(con, email, pro_id):
            raise EmailTaken(EMAIL_TAKEN)
        used = await con.fetchval("select count(*) from staff_members where pro_id = $1", pro_id)
        sid = await con.fetchval(
            "insert into staff_members (pro_id, display_name, role, email, phone, color, invited_by) "
            "values ($1, $2, $3, $4, $5, $6, $7::uuid) returning id::text",
            pro_id, name, role, email, phone, COLORS[int(used or 0) % len(COLORS)], by)
        token, _ = await _new_link(con, pro_id, sid, by)
    return sid, token


async def new_link(pro_id: str, staff_id: str, by: Optional[str]) -> Optional[str]:
    """Send again: a fresh link, the earlier one stops working."""
    sid = as_uuid(staff_id)
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        row = await con.fetchrow(
            "select id from staff_members where id = $1::uuid and pro_id = $2 and active "
            "and accepted_at is null", sid, pro_id)
        if not row:
            return None
        return (await _new_link(con, pro_id, sid, by))[0]


async def withdraw(pro_id: str, staff_id: str) -> bool:
    """Withdraw an invitation nobody has accepted: the person goes, with the
    links and any planned assignments."""
    return bool(await pg.fetchval(
        "delete from staff_members where id = $1::uuid and pro_id = $2 "
        "and accepted_at is null and user_id is null returning true", as_uuid(staff_id), pro_id))


_EDITABLE = ("display_name", "role", "phone", "color")


async def update(pro_id: str, staff_id: str, data: dict) -> Optional[dict]:
    sid = as_uuid(staff_id)
    payload = {k: data[k] for k in _EDITABLE if k in data}
    if not sid:
        return None
    async with pg.transaction() as con:
        before = await con.fetchrow(
            "select role, user_id from staff_members where id = $1::uuid and pro_id = $2 "
            "and removed_at is null for update",
            sid, pro_id)
        if not before:
            return None
        if payload:
            sql, args = pg.build_update("staff_members", payload, "id = $1::uuid and pro_id = $2",
                                        [sid, pro_id])
            await con.execute(sql, *args)
        if before["user_id"] and payload.get("role", before["role"]) != before["role"]:
            # The new role counts from the next request anyway; signing in
            # again gives the person the screens that belong to it.
            await _end_sessions(con, "u.id = $1", before["user_id"])
        if before["user_id"] and payload.get("display_name"):
            await con.execute("update users set name = $2, updated_at = now() where id = $1",
                              before["user_id"], payload["display_name"])
    return await member(pro_id, sid)


async def _end_sessions(con, where: str, arg) -> None:
    await con.execute(
        "update users u set token_version = token_version + 1, updated_at = now() "
        f"where u.role::text = 'staff' and {where}", arg)


async def _stop_clock(con, where: str, arg) -> int:
    """Stop somebody's running clock for them. The end is provisional: an
    earlier stop their phone kept offline replaces it (my_work.stop_clock)."""
    done = await con.fetch(
        "update job_time_logs set stopped_at = greatest(clock_timestamp(), started_at), end_set_by = 'auto' "
        f"where stopped_at is null and {where} returning id", arg)
    return len(done)


async def end_all_sessions(con, pro_id: str) -> None:
    """The business's plan no longer has the team feature: sign every
    employee out and stop their clocks, which they can no longer do. The
    access itself is refused live (staff_access.member_of)."""
    if await con.fetchval("select to_regclass('staff_members') is not null"):
        await _end_sessions(con, "u.id in (select user_id from staff_members where pro_id = $1::uuid)",
                            pro_id)
        if await con.fetchval("select to_regclass('staff_link_log') is not null"):
            await _stop_clock(con, "staff_id in (select id from staff_members where pro_id = $1::uuid)", pro_id)


async def stop_clocks_without_plan() -> int:
    """Nightly: a trial that ran out by its date ends the access without
    anybody pressing anything, so its clocks are stopped here."""
    from services import plan_guard
    n = 0
    for pro_id in await pg.fetch("select distinct s.pro_id::text as id from job_time_logs l "
                                 "join staff_members s on s.id = l.staff_id where l.stopped_at is null"):
        pro_id = pro_id["id"]
        eff = await plan_guard.effective_for(pro_id, await plan_guard.owner_is_admin(pro_id))
        if not eff.feature("team"):
            async with pg.transaction() as con:
                n += await _stop_clock(
                    con, "staff_id in (select id from staff_members where pro_id = $1::uuid)", pro_id)
    return n


async def deactivate(pro_id: str, staff_id: str) -> Optional[dict]:
    """End the access now; keep the person, their hours and their name on
    what they did. A running timer stops, open links die."""
    sid = as_uuid(staff_id)
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "update staff_members set active = false, deactivated_at = coalesce(deactivated_at, now()) "
            "where id = $1::uuid and pro_id = $2 and removed_at is null returning user_id", sid, pro_id)
        if not row:
            return None
        await con.execute(
            "update staff_invitations set revoked_at = now() "
            "where staff_id = $1::uuid and used_at is null and revoked_at is null", sid)
        await _stop_clock(con, "staff_id = $1::uuid", sid)
        if row["user_id"]:
            await _end_sessions(con, "u.id = $1", row["user_id"])
    return await member(pro_id, sid)


FORMER = "Ehemalige Person"


async def remove(pro_id: str, staff_id: str, *, keep_name: bool = True) -> bool:
    """Take a person out of the business for good. The login is anonymised
    and its e-mail address is free again, for an own account or another
    employer. The hours stay, under the name, or under a neutral label when
    the person's name is to go too. Somebody who never accepted goes whole."""
    from repositories import privacy
    sid = as_uuid(staff_id)
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "select s.user_id, s.accepted_at, u.email::text as email from staff_members s "
            "left join users u on u.id = s.user_id "
            "where s.id = $1::uuid and s.pro_id = $2 and s.removed_at is null for update of s", sid, pro_id)
        if not row:
            return False
        if not row["accepted_at"]:
            await con.execute("delete from staff_members where id = $1::uuid", sid)
            return True
        await _stop_clock(con, "staff_id = $1::uuid", sid)
        if not keep_name and row["user_id"]:
            await con.execute(
                "update job_diary d set author = $3 from jobs j where j.id = d.job_id and j.pro_id = $2 "
                "and d.created_by = $1", row["user_id"], pro_id, FORMER)
        await con.execute("delete from job_assignments where staff_id = $1::uuid", sid)
        await con.execute("delete from staff_invitations where staff_id = $1::uuid", sid)
        await con.execute(
            "update staff_members set user_id = null, email = null, phone = null, active = false, "
            "deactivated_at = coalesce(deactivated_at, now()), removed_at = now(), "
            "display_name = case when $2::text is null then display_name else $2::text end "
            "where id = $1::uuid", sid, None if keep_name else FORMER)
        if row["user_id"]:
            await privacy.erase_login(con, row["user_id"], row["email"] or "")
    return True


async def reactivate(pro_id: str, staff_id: str) -> Optional[dict]:
    sid = as_uuid(staff_id)
    async with pg.transaction() as con:
        await _lock(con, pro_id)
        row = await con.fetchrow(
            "select active from staff_members where id = $1::uuid and pro_id = $2 "
            "and removed_at is null for update", sid, pro_id)
        if not row:
            return None
        if not row["active"]:
            await _check_cap(con, pro_id)
            await con.execute(
                "update staff_members set active = true, deactivated_at = null where id = $1::uuid", sid)
    return await member(pro_id, sid)


# ── accepting an invitation ────────────────────────────────────────────

_INVITE_SQL = """
select i.id::text as invitation_id, s.id::text as staff_id, s.pro_id::text as pro_id,
       s.display_name as name, s.email::text as email, s.role,
       coalesce(nullif(p.business_name, ''), 'Betrieb') as business_name,
       coalesce(nullif(p.invoice_country, ''), nullif(p.business_country, ''), 'AT') as country
  from staff_invitations i
  join staff_members s on s.id = i.staff_id
  join pro_profiles p on p.id = s.pro_id
  join users o on o.id = p.user_id
 where i.token_hash = $1 and i.used_at is null and i.revoked_at is null and i.expires_at > now()
   and s.active and s.user_id is null and s.accepted_at is null
   and o.deleted_at is null and not coalesce(o.banned, false)
"""


async def open_invitation(token: str) -> Optional[dict]:
    return await pg.fetchrow(_INVITE_SQL, _hash(token))


async def accept(token: str, *, email: str, password_hash: str, lang: Optional[str]) -> Optional[dict]:
    """Spend the link and open the account, as one step: two requests with
    one link cannot both succeed. None when the link does not work (any
    more); EmailTaken when the address has an account by now."""
    try:
        async with pg.transaction() as con:
            row = await con.fetchrow(_INVITE_SQL + " for update of i, s", _hash(token))
            if not row:
                return None
            address = (row["email"] or email or "").strip().lower()
            if not await email_free(con, address, row["pro_id"], but=row["staff_id"]):
                raise EmailTaken(EMAIL_TAKEN)
            uid = await con.fetchval(
                "insert into users (email, password_hash, name, role, country, lang, onboarding_complete) "
                "values ($1, $2, $3, 'staff', $4, coalesce($5, 'de'), true) returning id::text",
                address, password_hash, row["name"], row["country"], lang)
            await con.execute(
                "update staff_members set user_id = $2::uuid, email = $3, accepted_at = now() "
                "where id = $1::uuid", row["staff_id"], uid, address)
            await con.execute(
                "update staff_invitations set used_at = now() where id = $1::uuid", row["invitation_id"])
    except asyncpg.UniqueViolationError:
        raise EmailTaken(EMAIL_TAKEN) from None
    return {"user_id": uid, "email": address, "role": row["role"], "staff_id": row["staff_id"]}


async def purge_invitations() -> int:
    """Links spent, withdrawn or expired for a week, and the counts of links
    older than two days (nightly)."""
    await pg.execute("delete from staff_link_log where created_at < now() - interval '2 days'")
    return int(await pg.fetchval(
        "with d as (delete from staff_invitations "
        " where least(coalesce(used_at, expires_at), coalesce(revoked_at, expires_at), expires_at) "
        "       < now() - interval '7 days' returning 1) select count(*) from d") or 0)


# ── who is on which job ────────────────────────────────────────────────

_ASSIGNMENT_SQL = """
select a.id::text as id, a.job_id::text as job_id, a.task_id::text as task_id,
       a.staff_id::text as staff_id, s.display_name as staff_name, s.color, s.active as staff_active,
       a.on_day, a.starts_at, a.ends_at, t.title as task_title, t.due_date as task_day,
       j.title as job_title, j.job_number, j.status::text as job_status, j.mode::text as job_mode,
       j.scheduled_start, j.scheduled_end, c.name as customer_name, j.site_city
  from job_assignments a
  join staff_members s on s.id = a.staff_id
  join jobs j on j.id = a.job_id
  left join job_tasks t on t.id = a.task_id
  left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
 where a.pro_id = $1 and j.pro_id = $1 and j.deleted_at is null {more}
 order by coalesce(a.starts_at, a.on_day::timestamptz, j.scheduled_start, a.created_at), lower(s.display_name)
"""


async def assignments_for_job(pro_id: str, job_id: str) -> Optional[list[dict]]:
    jid = as_uuid(job_id)
    if not jid or not await pg.fetchval(
            "select 1 from jobs where id = $1::uuid and pro_id = $2 and deleted_at is null", jid, pro_id):
        return None
    return await pg.fetch(_ASSIGNMENT_SQL.format(more="and a.job_id = $2::uuid"), pro_id, jid)


async def assignments_between(pro_id: str, start: datetime, end: datetime,
                              first: date, last: date) -> list[dict]:
    """The assignments that matter in [start, end): the job's own
    appointment, or the assignment's own day or time, touches it."""
    return await pg.fetch(_ASSIGNMENT_SQL.format(more="""
        and j.status not in ('closed', 'cancelled')
        and (case when a.starts_at is not null then
                    a.starts_at < $3 and coalesce(a.ends_at, a.starts_at) >= $2
                  when a.on_day is not null then a.on_day between $4 and $5
                  when a.task_id is not null then t.due_date between $4 and $5
                  else j.scheduled_start < $3
                       and coalesce(j.scheduled_end, j.scheduled_start) >= $2 end)"""),
        pro_id, start, end, first, last)


async def assign(pro_id: str, *, job_id: str, staff_id: str, task_id: Optional[str],
                 on_day: Optional[date], starts_at: Optional[datetime], ends_at: Optional[datetime],
                 by: Optional[str]) -> Optional[dict]:
    """Put a person on a job (or a phase of it). Twice the same is once.
    None when the job, the phase or the person is not this business's."""
    jid, sid = as_uuid(job_id), as_uuid(staff_id)
    tid = as_uuid(task_id) if task_id else None
    if not jid or not sid or (task_id and not tid):
        return None
    ok = await pg.fetchval(
        "select 1 from jobs j join staff_members s on s.pro_id = j.pro_id "
        "where j.id = $1::uuid and s.id = $2::uuid and j.pro_id = $3 and j.deleted_at is null and s.active "
        "and ($4::uuid is null or exists (select 1 from job_tasks t where t.id = $4::uuid and t.job_id = j.id))",
        jid, sid, pro_id, tid)
    if not ok:
        return None
    await pg.execute(
        "insert into job_assignments (pro_id, job_id, task_id, staff_id, on_day, starts_at, ends_at, created_by) "
        "values ($1, $2::uuid, $3::uuid, $4::uuid, $5, $6, $7, $8::uuid) on conflict do nothing",
        pro_id, jid, tid, sid, on_day, starts_at, ends_at, by)
    return await pg.fetchrow(
        _ASSIGNMENT_SQL.format(more="and a.job_id = $2::uuid and a.staff_id = $3::uuid "
                                    "and a.task_id is not distinct from $4::uuid "
                                    "and a.on_day is not distinct from $5::date "
                                    "and a.starts_at is not distinct from $6::timestamptz"),
        pro_id, jid, sid, tid, on_day, starts_at)


async def unassign(pro_id: str, assignment_id: str) -> bool:
    return bool(await pg.fetchval(
        "delete from job_assignments where id = $1::uuid and pro_id = $2 returning true",
        as_uuid(assignment_id), pro_id))


# ── hours per person ───────────────────────────────────────────────────

async def country_of(pro_id: str) -> str:
    return await pg.fetchval(
        "select coalesce(nullif(invoice_country, ''), nullif(business_country, ''), 'AT') "
        "from pro_profiles where id = $1", pro_id) or "AT"


def day_start(day: date, country: str) -> datetime:
    """Midnight where the business is."""
    return datetime(day.year, day.month, day.day, tzinfo=local_time.zone(country))


async def hours(pro_id: str, first: date, last: date) -> dict:
    """Every finished time entry that began on `first`..`last` (local days),
    summed per person and day. An entry over midnight counts on the day it
    began. A running timer has no hours yet; it is listed as running."""
    country = await country_of(pro_id)
    zone = local_time.zone(country)
    rows = await pg.fetch(
        "select l.id::text as id, l.staff_id::text as staff_id, l.job_id::text as job_id, "
        "       l.started_at, l.stopped_at, l.seconds, l.note, l.billable, j.title, j.job_number "
        "  from job_time_logs l join jobs j on j.id = l.job_id "
        " where j.pro_id = $1 and l.started_at >= $2 and l.started_at < $3 order by l.started_at",
        pro_id, day_start(first, country), day_start(last + timedelta(days=1), country))
    owner = await pg.fetchval("select u.name from pro_profiles p join users u on u.id = p.user_id "
                              "where p.id = $1", pro_id)
    who = {OWNER: {"id": OWNER, "name": owner or "Inhaber", "color": "#334155", "active": True, "owner": True}}
    for p in await people(pro_id):
        who[p["id"]] = {**{k: p[k] for k in ("id", "name", "color", "active")}, "owner": False}
    for p in who.values():
        p.update(days={}, total_seconds=0, running=False, entries=[])
    total = 0
    for r in rows:
        p = who.get(r["staff_id"] or OWNER)
        if p is None:
            continue
        day = r["started_at"].astimezone(zone).date().isoformat()
        p["entries"].append({**{k: r[k] for k in ("id", "job_id", "job_number", "title", "started_at",
                                                   "stopped_at", "seconds", "note", "billable")}, "day": day})
        if r["stopped_at"] is None:
            p["running"] = True
            continue
        p["days"][day] = p["days"].get(day, 0) + int(r["seconds"] or 0)
        p["total_seconds"] += int(r["seconds"] or 0)
        total += int(r["seconds"] or 0)
    # Whoever left and has nothing in this period is not a row of it.
    listed = [p for p in who.values() if p["active"] or p["entries"]]
    return {"start": first.isoformat(), "end": last.isoformat(), "people": listed,
            "total_seconds": total}


def _h(seconds: int) -> str:
    return f"{seconds / 3600:.2f}".replace(".", ",")


async def hours_csv(pro_id: str, first: date, last: date) -> str:
    data = await hours(pro_id, first, last)
    zone = local_time.zone(await country_of(pro_id))
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["Person", "Datum", "Beginn", "Ende", "Stunden", "Auftrag", "Titel", "Notiz"])
    for p in data["people"]:
        done = [e for e in p["entries"] if e["stopped_at"]]
        for e in done:
            a, b = e["started_at"].astimezone(zone), e["stopped_at"].astimezone(zone)
            w.writerow(csv_safe.row([p["name"], a.strftime("%d.%m.%Y"), a.strftime("%H:%M"),
                                     b.strftime("%H:%M"), _h(int(e["seconds"] or 0)), e["job_number"] or "",
                                     e["title"] or "", e["note"] or ""]))
        if done:
            w.writerow(csv_safe.row([p["name"], "Summe", "", "", _h(p["total_seconds"]), "", "", ""]))
    w.writerow(["Gesamt", "", "", "", _h(data["total_seconds"]), "", "", ""])
    return buf.getvalue()
