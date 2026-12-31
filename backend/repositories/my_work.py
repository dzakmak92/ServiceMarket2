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
# Phones and server never agree to the second: a new start this little before
# the end of the last entry begins there instead of being an overlap.
SLACK = timedelta(minutes=2)
OVERLAP = "In dieser Zeit haben Sie schon einen Eintrag."
OVERLAP_OF = "In dieser Zeit gibt es schon einen Eintrag dieser Person."
ENDED_BY_OWNER = "Ihr Betrieb hat das Ende dieser Zeit schon eingetragen."
# How long a job stays open to its people after it is done: what a phone kept
# offline still arrives, and then a customer's address and phone number are
# no longer an employee's to see.
AFTER_DAYS = 14

_OPEN = f"""(j.status::text not in ('completed', 'invoiced', 'closed', 'cancelled')
             or greatest(j.updated_at, coalesce(j.scheduled_end, j.scheduled_start, j.updated_at), a.created_at)
                > now() - interval '{AFTER_DAYS} days')"""
_MINE = f"""exists (select 1 from job_assignments a
                    where a.job_id = j.id and a.staff_id = $2::uuid and a.pro_id = $1 and {_OPEN})"""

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


class EndedByOwner(Overlap):
    """The owner entered this end: the person sees it instead of a silent yes."""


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
           and (t.id is null or t.column_key <> 'done') and {_OPEN}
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


async def tick(pro_id: str, job_id: str, task_id: Optional[str], done: bool,
               at: Optional[datetime] = None) -> Optional[dict]:
    """Tick a task off or open it again. `at`: when it was ticked on a phone
    without a connection; a task that was already done keeps its time."""
    was = await pg.fetchval("select column_key from job_tasks where id = $1::uuid and job_id = $2::uuid",
                            task_id, job_id) if task_id else None
    if was is None:
        return None
    row = await pm.update_task(pro_id, job_id, task_id, {"column_key": "done" if done else "todo"})
    if row and done and at and was != "done":
        row = await pg.fetchrow("update job_tasks set done_at = least($3, now()) "
                                "where id = $1::uuid and job_id = $2::uuid returning *", task_id, job_id, at)
    return row


async def photo(pro_id: str, user_id: str, job_id: str, doc_id: str) -> Optional[dict]:
    """The person's own photo by the id their phone chose, on this job."""
    return await pg.fetchrow(
        "select d.* from job_documents d join jobs j on j.id = d.job_id "
        " where j.pro_id = $1 and d.created_by = $2::uuid and d.job_id = $3::uuid and d.id = $4::uuid "
        "   and d.kind in ('photo_before', 'photo', 'photo_after')", pro_id, user_id, job_id, doc_id)


async def photos(pro_id: str, staff_id: str, job_id: str) -> Optional[list[dict]]:
    if not await has_job(pro_id, staff_id, job_id):
        return None
    return await pg.fetch(
        "select d.id::text as id, d.kind, d.storage_ref, d.filename, d.caption, d.taken_at, d.created_at, "
        "       s.display_name as by_name, coalesce(s.id = $2::uuid, false) as mine "
        "  from job_documents d left join staff_members s on s.user_id = d.created_by and s.pro_id = $3 "
        " where d.job_id = $1::uuid and d.kind in ('photo_before', 'photo', 'photo_after') order by d.created_at desc limit 200",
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


async def _stop(con, log_id: str, at: datetime) -> None:
    await con.execute("update job_time_logs set stopped_at = greatest($2, started_at) "
                      "where id = $1::uuid and stopped_at is null", log_id, at)


async def start_clock(pro_id: str, staff_id: str, job_id: str, *, client_id: Optional[str] = None,
                      started: Optional[datetime] = None, note: Optional[str] = None) -> Optional[dict]:
    """Start the person's clock, now or (tapped without a connection) at
    `started`. The same client_id twice is one entry. A clock that runs on
    another job ends at that moment; one on this job goes on."""
    async with pg.bound_transaction() as con:
        await _locked(con, staff_id)
        if client_id and await con.fetchval("select 1 from job_time_logs where id = $1::uuid", client_id):
            return await entry(pro_id, staff_id, client_id)
        if not await has_job(pro_id, staff_id, job_id):
            return None
        now = datetime.now(timezone.utc)
        check_moment(started, now)
        at = min(started or now, now)
        cur = await running(pro_id, staff_id)
        if cur and cur["started_at"] > at + SLACK:
            raise Overlap(OVERLAP)
        if cur and cur["job_id"] == as_uuid(job_id):
            return cur
        if cur:
            await _stop(con, cur["id"], at)
        last = await con.fetchval(
            "select max(stopped_at) from job_time_logs where staff_id = $1::uuid and stopped_at > $2", staff_id, at)
        if last and last > at + SLACK:
            raise Overlap(OVERLAP)
        row = await con.fetchrow(
            "insert into job_time_logs (id, job_id, staff_id, started_at, note) "
            "values (coalesce($1::uuid, gen_random_uuid()), $2::uuid, $3::uuid, $4, $5) returning id::text as id",
            client_id, job_id, staff_id, min(last or at, now), note)
        return await entry(pro_id, staff_id, row["id"])


async def stop_clock(pro_id: str, staff_id: str, *, log_id: Optional[str] = None,
                     job_id: Optional[str] = None, stopped: Optional[datetime] = None) -> Optional[dict]:
    """Stop the person's clock, now or at `stopped`. With `log_id` only that
    entry: sent twice, the first stop counts, and a clock started since is
    left alone. When that entry never came to be because the clock on the
    same job was already running (start_clock), that one is meant."""
    async with pg.bound_transaction() as con:
        await _locked(con, staff_id)
        cur = await entry(pro_id, staff_id, log_id) if log_id else None
        if not cur:
            cur = await running(pro_id, staff_id)
            if cur and log_id and cur["job_id"] != as_uuid(job_id or ""):
                cur = None
        if not cur:
            return None
        now = datetime.now(timezone.utc)
        if cur["stopped_at"]:
            # Stopped before. When somebody else did that for the person, the
            # phone's own, earlier stop is the true one.
            by = await con.fetchval("select end_set_by from job_time_logs where id = $1::uuid", cur["id"])
            if by and stopped and stopped < cur["stopped_at"] - SLACK:
                if by == "owner":
                    raise EndedByOwner(ENDED_BY_OWNER)
                check_moment(stopped, now)
                await con.execute("update job_time_logs set stopped_at = greatest($2, started_at), "
                                  "end_set_by = null where id = $1::uuid", cur["id"], stopped)
                return await entry(pro_id, staff_id, cur["id"])
            return cur
        check_moment(stopped, now)
        at = min(stopped or now, now)
        if at < cur["started_at"] - SLACK:
            raise EntryError("Das Ende muss nach dem Beginn liegen.")
        await _stop(con, cur["id"], at)
        return await entry(pro_id, staff_id, cur["id"])


def check_moment(at: Optional[datetime], now: datetime) -> None:
    if at and at > now + timedelta(minutes=5):
        raise EntryError("Die Zeit darf nicht in der Zukunft liegen.")
    if at and at < now - timedelta(days=EDIT_DAYS):
        raise EntryError(f"Zeiten können nur für die letzten {EDIT_DAYS} Tage eingetragen oder geändert werden.")


def check_interval(started: datetime, stopped: datetime, now: Optional[datetime] = None,
                   days: Optional[int] = EDIT_DAYS) -> None:
    now = now or datetime.now(timezone.utc)
    if stopped <= started:
        raise EntryError("Das Ende muss nach dem Beginn liegen.")
    if stopped - started > MAX_ENTRY:
        raise EntryError("Ein Eintrag kann höchstens 24 Stunden lang sein.")
    # A phone's clock may be a little ahead.
    if stopped > now + timedelta(minutes=5):
        raise EntryError("Die Zeit darf nicht in der Zukunft liegen.")
    if days is not None and started < now - timedelta(days=days):
        raise EntryError(f"Zeiten können nur für die letzten {days} Tage eingetragen oder geändert werden.")


async def _locked(con, staff_id: str) -> None:
    # The same lock as pm.start_timer: a person's hours change one at a time.
    await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"timer:{staff_id}")


async def _no_overlap(con, staff_id: str, started: datetime, stopped: datetime, but: Optional[str],
                      message: str = OVERLAP) -> None:
    if await con.fetchval(
            "select 1 from job_time_logs where staff_id = $1::uuid and started_at < $3 "
            "and coalesce(stopped_at, now()) > $2 and ($4::uuid is null or id <> $4::uuid) limit 1",
            staff_id, started, stopped, but):
        raise Overlap(message)


async def add_entry(pro_id: str, staff_id: str, job_id: str, *, client_id: str,
                    started: datetime, stopped: datetime, note: Optional[str],
                    billable: bool = True, any_job: bool = False) -> Optional[dict]:
    """Hours worked, entered afterwards or timed offline. The same client_id
    twice is one entry, whatever became of it since. `any_job`: office staff
    may book on every job of the business, not only their own."""
    if not any_job and not await has_job(pro_id, staff_id, job_id):
        return None
    async with pg.bound_transaction() as con:
        await _locked(con, staff_id)
        if not await con.fetchval("select 1 from job_time_logs where id = $1::uuid", client_id):
            check_interval(started, stopped)
            await _no_overlap(con, staff_id, started, stopped, None)
            await pm.add_time_log(pro_id, job_id, {
                "client_id": client_id, "started_at": started, "stopped_at": stopped,
                "note": note, "billable": billable, "staff_id": staff_id})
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
            "update job_time_logs set started_at = $2, stopped_at = $3, note = $4, "
            "end_set_by = case when stopped_at = $3 then end_set_by end where id = $1::uuid",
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
