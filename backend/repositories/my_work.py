"""What an employee sees and records on the phone: their own appointments,
jobs and hours (routes/my_work_routes.py, migration 113).

Two rules, in every query here:

  * only a job the person is assigned to (job_assignments), in their own
    business. Anything else does not exist for them (None, so a 404);
  * never money: no price, quote, invoice, contract amount or margin is
    selected, not even to be dropped later.

And of the hours only the person's own.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from db import pg
from repositories import pm
from repositories.staff import as_uuid
from services import local_time

EDIT_DAYS = 7           # own entries can be added and changed this far back
MAX_ENTRY = timedelta(hours=24)
AHEAD_DAYS = 60

_MINE = """exists (select 1 from job_assignments a
                    where a.job_id = j.id and a.staff_id = $2::uuid and a.pro_id = $1)"""

# The address of the work; the customer's own when the job has none.
_JOB_COLS = """
       j.id::text as id, j.job_number, j.title, j.status::text as status, j.mode::text as mode,
       j.urgency, j.scheduled_start, j.scheduled_end,
       coalesce(nullif(j.site_address, ''), c.address) as address,
       case when nullif(j.site_address, '') is null then c.postal_code else j.site_postal_code end as postal_code,
       case when nullif(j.site_address, '') is null then c.city else j.site_city end as city,
       j.site_lat as lat, j.site_lng as lng, j.site_access_note as access_note,
       c.name as customer_name, c.phone as customer_phone
"""
_JOB_FROM = "from jobs j left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id"


class EntryError(ValueError):
    """The hours entered cannot be: a sentence for the person."""


class Overlap(EntryError):
    pass


async def has_job(pro_id: str, staff_id: str, job_id: str) -> bool:
    jid = as_uuid(job_id)
    return bool(jid and await pg.fetchval(
        f"select 1 from jobs j where j.pro_id = $1 and j.id = $3::uuid and j.deleted_at is null and {_MINE}",
        pro_id, staff_id, jid))


async def day_plan(pro_id: str, staff_id: str, country: str) -> dict:
    """Today and what is coming, by appointment; then the open jobs assigned
    to the person that have no date."""
    today = local_time.today(country)
    zone = local_time.zone(country)
    begin = datetime(today.year, today.month, today.day, tzinfo=zone)
    rows = await pg.fetch(
        f"""
        select a.id::text as assignment_id, a.task_id::text as task_id, t.title as task_title,
               a.on_day, a.starts_at, a.ends_at, t.due_date as task_day, {_JOB_COLS}
          {_JOB_FROM}
          join job_assignments a on a.job_id = j.id and a.staff_id = $2::uuid and a.pro_id = $1
          left join job_tasks t on t.id = a.task_id
         where j.pro_id = $1 and j.deleted_at is null and j.status::text not in ('closed', 'cancelled')
           and (t.id is null or t.column_key <> 'done')
        """, pro_id, staff_id)
    dated, open_jobs = [], {}
    last = today + timedelta(days=AHEAD_DAYS)
    for r in rows:
        r = dict(r)
        on_day, task_day = r.pop("on_day"), r.pop("task_day")
        starts, ends = r.pop("starts_at"), r.pop("ends_at")
        if starts:
            start, end, first = starts, ends, starts.astimezone(zone).date()
        elif on_day or (r["task_id"] and task_day):
            start, end, first = None, None, on_day or task_day
        elif r["scheduled_start"]:
            start, end = r["scheduled_start"], r["scheduled_end"]
            first = start.astimezone(zone).date()
        else:
            open_jobs.setdefault(r["id"], r)
            continue
        until = end.astimezone(zone).date() if end else first
        if until < today or first > last:
            # Over, and the job itself is not: still something to find.
            if until < today:
                open_jobs.setdefault(r["id"], r)
            continue
        # A Baustelle that began last week is on today's list.
        dated.append({**r, "day": max(first, today).isoformat(), "starts_at": start, "ends_at": end,
                      "all_day": start is None})
    dated.sort(key=lambda a: (a["day"], a["starts_at"] or begin, a["title"]))
    shown = {a["id"] for a in dated}
    return {"today": today.isoformat(), "appointments": dated,
            "jobs": sorted((j for k, j in open_jobs.items() if k not in shown), key=lambda j: j["title"]),
            "running": await running(pro_id, staff_id)}


async def job(pro_id: str, staff_id: str, job_id: str) -> Optional[dict]:
    jid = as_uuid(job_id)
    row = await pg.fetchrow(
        f"select {_JOB_COLS}, j.description, j.notes {_JOB_FROM} "
        f"where j.pro_id = $1 and j.id = $3::uuid and j.deleted_at is null and {_MINE}",
        pro_id, staff_id, jid) if jid else None
    if not row:
        return None
    out = dict(row)
    out["tasks"] = await pg.fetch(
        "select t.id::text as id, t.title, t.description, t.column_key, t.due_date, t.done_at, "
        "       t.column_key = 'done' as done, "
        "       exists (select 1 from job_assignments a where a.task_id = t.id and a.staff_id = $2::uuid) as mine "
        "  from job_tasks t where t.job_id = $1::uuid order by t.sort_order, t.created_at", jid, staff_id)
    out["diary"] = await pg.fetch(
        "select d.id::text as id, d.entry_date, d.text, d.author, d.created_at "
        "  from job_diary d where d.job_id = $1::uuid order by d.entry_date desc, d.created_at desc limit 50", jid)
    out["colleagues"] = await pg.fetch(
        "select distinct s.id::text as id, s.display_name as name, s.color from job_assignments a "
        "join staff_members s on s.id = a.staff_id "
        "where a.job_id = $1::uuid and a.pro_id = $2 and s.active and s.id <> $3::uuid order by 2",
        jid, pro_id, staff_id)
    return out


async def photos(pro_id: str, staff_id: str, job_id: str) -> Optional[list[dict]]:
    if not await has_job(pro_id, staff_id, job_id):
        return None
    return await pg.fetch(
        "select d.id::text as id, d.storage_ref, d.filename, d.caption, d.created_at, "
        "       s.display_name as by_name, coalesce(s.id = $2::uuid, false) as mine "
        "  from job_documents d left join staff_members s on s.user_id = d.created_by and s.pro_id = $3 "
        " where d.job_id = $1::uuid and d.kind = 'photo' order by d.created_at desc limit 200",
        as_uuid(job_id), staff_id, pro_id)


# ── own hours ──────────────────────────────────────────────────────────

_LOG = """
select l.id::text as id, l.job_id::text as job_id, j.title, j.job_number, l.started_at, l.stopped_at,
       l.seconds, l.note, (l.stopped_at is not null and l.started_at > now() - interval '{days} days') as editable
  from job_time_logs l join jobs j on j.id = l.job_id
 where j.pro_id = $1 and l.staff_id = $2::uuid {more}
"""


def _log_sql(more: str) -> str:
    return _LOG.format(days=EDIT_DAYS, more=more)


async def running(pro_id: str, staff_id: str) -> Optional[dict]:
    return await pg.fetchrow(_log_sql("and l.stopped_at is null limit 1"), pro_id, staff_id)


async def entry(pro_id: str, staff_id: str, log_id: str) -> Optional[dict]:
    lid = as_uuid(log_id)
    return await pg.fetchrow(_log_sql("and l.id = $3::uuid"), pro_id, staff_id, lid) if lid else None


async def entries(pro_id: str, staff_id: str, first: date, last: date, country: str) -> dict:
    zone = local_time.zone(country)
    a = datetime(first.year, first.month, first.day, tzinfo=zone)
    end = last + timedelta(days=1)
    b = datetime(end.year, end.month, end.day, tzinfo=zone)
    rows = await pg.fetch(_log_sql("and l.started_at >= $3 and l.started_at < $4 order by l.started_at desc"),
                          pro_id, staff_id, a, b)
    return {"start": first.isoformat(), "end": last.isoformat(), "entries": rows,
            "total_seconds": sum(int(r["seconds"] or 0) for r in rows)}


def check_interval(started: datetime, stopped: datetime, now: Optional[datetime] = None) -> None:
    now = now or datetime.now(timezone.utc)
    if stopped <= started:
        raise EntryError("Das Ende muss nach dem Beginn liegen.")
    if stopped - started > MAX_ENTRY:
        raise EntryError("Ein Eintrag kann höchstens 24 Stunden lang sein.")
    # A phone's clock may be a little ahead.
    if stopped > now + timedelta(minutes=5):
        raise EntryError("Die Zeit darf nicht in der Zukunft liegen.")
    if started < now - timedelta(days=EDIT_DAYS):
        raise EntryError(f"Zeiten können nur für die letzten {EDIT_DAYS} Tage eingetragen oder geändert werden.")


async def _locked(con, staff_id: str) -> None:
    # The same lock as pm.start_timer: a person's hours change one at a time.
    await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"timer:{staff_id}")


async def _no_overlap(con, staff_id: str, started: datetime, stopped: datetime, but: Optional[str]) -> None:
    if await con.fetchval(
            "select 1 from job_time_logs where staff_id = $1::uuid and started_at < $3 "
            "and coalesce(stopped_at, now()) > $2 and ($4::uuid is null or id <> $4::uuid) limit 1",
            staff_id, started, stopped, but):
        raise Overlap("In dieser Zeit haben Sie schon einen Eintrag.")


async def add_entry(pro_id: str, staff_id: str, job_id: str, *, client_id: str,
                    started: datetime, stopped: datetime, note: Optional[str]) -> Optional[dict]:
    """Hours worked, entered afterwards or timed offline. The same client_id
    twice is one entry, whatever became of it since."""
    if not await has_job(pro_id, staff_id, job_id):
        return None
    async with pg.bound_transaction() as con:
        await _locked(con, staff_id)
        if not await con.fetchval("select 1 from job_time_logs where id = $1::uuid", client_id):
            check_interval(started, stopped)
            await _no_overlap(con, staff_id, started, stopped, None)
            await pm.add_time_log(pro_id, job_id, {
                "client_id": client_id, "started_at": started, "stopped_at": stopped,
                "note": note, "staff_id": staff_id})
        return await entry(pro_id, staff_id, client_id)


async def change_entry(pro_id: str, staff_id: str, log_id: str, data: dict) -> Optional[dict]:
    """Only an own, finished entry of the last EDIT_DAYS days."""
    async with pg.bound_transaction() as con:
        await _locked(con, staff_id)
        cur = await entry(pro_id, staff_id, log_id)
        if not cur:
            return None
        if not cur["editable"]:
            raise EntryError(_not_editable(cur))
        started = data.get("started_at") or cur["started_at"]
        stopped = data.get("stopped_at") or cur["stopped_at"]
        check_interval(started, stopped)
        await _no_overlap(con, staff_id, started, stopped, cur["id"])
        await con.execute(
            "update job_time_logs set started_at = $2, stopped_at = $3, note = $4 where id = $1::uuid",
            cur["id"], started, stopped, data["note"] if "note" in data else cur["note"])
        return await entry(pro_id, staff_id, log_id)


async def delete_entry(pro_id: str, staff_id: str, log_id: str) -> bool:
    cur = await entry(pro_id, staff_id, log_id)
    if not cur:
        return False
    if not cur["editable"]:
        raise EntryError(_not_editable(cur))
    await pg.execute("delete from job_time_logs where id = $1::uuid and staff_id = $2::uuid",
                     cur["id"], staff_id)
    return True


def _not_editable(cur: dict) -> str:
    if cur["stopped_at"] is None:
        return "Bitte stoppen Sie zuerst die laufende Zeit."
    return f"Einträge können nur {EDIT_DAYS} Tage lang geändert werden."
