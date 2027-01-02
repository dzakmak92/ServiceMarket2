"""Project-mode children of a job: tasks, materials, diary, timer, documents,
and Nachträge.

Everything is reached through the job, and the job is pro-scoped, so a
caller cannot address another tradesperson's task by guessing an id.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from db import pg
from repositories import ownership
from repositories import staff as staff_repo
from services import local_time, materials


async def _own_job(pro_id: str, job_id: str) -> bool:
    return bool(await pg.fetchval(
        "select 1 from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id))


async def _guard(pro_id: str, job_id: str) -> None:
    if not await _own_job(pro_id, job_id):
        raise LookupError("Job not found")


# ── Tasks ──────────────────────────────────────────────────────────────
TASK_FIELDS = {"title", "description", "column_key", "sort_order",
               "assignee", "due_date", "depends_on"}


async def list_tasks(pro_id: str, job_id: str) -> list[dict]:
    await _guard(pro_id, job_id)
    return await pg.fetch(
        "select * from job_tasks where job_id = $1 order by column_key, sort_order", job_id)


class BadDependency(ValueError):
    """depends_on names no task of this job, the task itself, or a circle."""


async def _check_dependency(con, job_id: str, task_id: Optional[str], depends_on) -> None:
    if depends_on is None:
        return
    chain = [str(r["id"]) for r in await con.fetch(
        "with recursive up as ("
        "  select id, depends_on from job_tasks where id = $1 and job_id = $2"
        "  union select t.id, t.depends_on from job_tasks t join up on t.id = up.depends_on"
        "   where t.job_id = $2) select id from up", depends_on, job_id)]
    if not chain:
        raise BadDependency("Task not found")
    if task_id and str(task_id) in chain:
        raise BadDependency("A task cannot depend on itself")


# Everything that waits on a task, directly or further down. What is done
# stays where it was.
_SHIFT_DEPENDENTS = """
with recursive dep as (
  select id from job_tasks where depends_on = $1 and job_id = $2
  union select t.id from job_tasks t join dep on t.depends_on = dep.id where t.job_id = $2
)
update job_tasks t set due_date = t.due_date + $3::int
  from dep
 where t.id = dep.id and t.id <> $1 and t.due_date is not null and t.column_key <> 'done'
returning t.id
"""


async def create_task(pro_id: str, job_id: str, data: dict) -> dict:
    await _guard(pro_id, job_id)
    await _check_dependency(pg, job_id, None, data.get("depends_on"))
    payload = {k: v for k, v in data.items() if k in TASK_FIELDS and v is not None}
    payload["job_id"] = job_id
    if "sort_order" not in payload:
        payload["sort_order"] = int(await pg.fetchval(
            "select coalesce(max(sort_order), 0) + 1 from job_tasks "
            "where job_id = $1 and column_key = $2",
            job_id, payload.get("column_key", "todo")) or 1)
    sql, args = pg.build_insert("job_tasks", payload)
    return await pg.fetchrow(sql, *args)


async def update_task(pro_id: str, job_id: str, task_id: str, data: dict,
                      clear: tuple = ()) -> Optional[dict]:
    """`clear`: fields sent as null on purpose (e.g. a phase without a date
    any more); everything else that is None is left alone.

    A new date moves the tasks that wait on this one by the same number of
    days, in the same transaction; `moved` says how many."""
    await _guard(pro_id, job_id)
    payload = {k: v for k, v in data.items() if k in TASK_FIELDS and v is not None}
    payload.update({k: None for k in clear if k in TASK_FIELDS})
    if not payload:
        return await pg.fetchrow(
            "select * from job_tasks where id = $1 and job_id = $2", task_id, job_id)
    # Moving a card to Done stamps it; moving it back clears the stamp, so
    # "when was this finished" never lies after a card bounces.
    extra = ""
    if payload.get("column_key") == "done":
        extra = ", done_at = coalesce(done_at, now())"
    elif "column_key" in payload:
        extra = ", done_at = null"
    sql, args = pg.build_update("job_tasks", payload, "id = $1 and job_id = $2",
                                [task_id, job_id])
    sql = sql.replace(" where ", extra + " where ", 1)
    if not payload.get("due_date") and not payload.get("depends_on"):
        # Nothing waits on a title or a tick.
        return await pg.fetchrow(sql, *args)
    async with pg.transaction() as con:
        # One change of the chain at a time per job: two moves at once would
        # both shift from the same old date.
        await con.fetchrow("select id from jobs where id = $1 for update", job_id)
        await _check_dependency(con, job_id, task_id, payload.get("depends_on"))
        old = await con.fetchval(
            "select due_date from job_tasks where id = $1 and job_id = $2", task_id, job_id)
        row = await con.fetchrow(sql, *args)
        if row is None:
            return None
        new = payload.get("due_date")
        moved = []
        if old and new and new != old:
            moved = await con.fetch(_SHIFT_DEPENDENTS, task_id, job_id, (new - old).days)
        return {**dict(row), "moved": len(moved)}


async def delete_task(pro_id: str, job_id: str, task_id: str) -> bool:
    await _guard(pro_id, job_id)
    return bool(await pg.fetchrow(
        "delete from job_tasks where id = $1 and job_id = $2 returning id", task_id, job_id))


# ── Materials ──────────────────────────────────────────────────────────
MATERIAL_FIELDS = {"name", "brand", "barcode", "qty", "unit", "planned_cost",
                   "actual_cost", "supplier", "ordered_at", "expected_at",
                   "received_at", "photos"}


async def list_materials(pro_id: str, job_id: str) -> dict:
    """The positions and what they add up to.

    The totals used to be absent and the screen showed three tiles reading
    € 0,00 above five priced positions — the route returned `{materials}` and
    nothing else, so the client's `data.totals || {planned: 0, …}` fallback
    was the only thing that ever ran. They are summed here rather than in the
    browser because the same three figures belong on the chain, on the billing
    step and in an export, and three places summing the same column is three
    chances to disagree.

    `actual_cost` is null until something is actually bought, which is not the
    same as zero: `variance` therefore compares against what has been bought,
    and `planned_open` says how much of the plan is still ahead. A single
    "actual" figure without that split reads as a saving when it is only an
    errand not yet run.
    """
    await _guard(pro_id, job_id)
    rows = await pg.fetch(
        "select * from job_materials where job_id = $1 order by created_at", job_id)
    planned = actual = planned_bought = 0.0
    bought = 0
    for r in rows:
        qty = float(r["qty"] or 0)
        p = float(r["planned_cost"] or 0) * qty
        planned += p
        if r["actual_cost"] is not None:
            actual += float(r["actual_cost"]) * qty
            planned_bought += p
            bought += 1
    return {
        "materials": rows,
        "totals": {
            "planned": round(planned, 2),
            "actual": round(actual, 2),
            # Against the plan for what is bought, so the number means
            # "over or under on what I have actually paid for".
            "variance": round(actual - planned_bought, 2),
            "planned_open": round(planned - planned_bought, 2),
            "count": len(rows),
            "bought": bought,
        },
    }


def _check_photos(pro_id: str, photos, keep=()) -> None:
    """Material photos are storage refs signed later through /uploads/signed;
    only this business's job photos may be added as one. Refs already on the
    row (`keep`) pass as they are, so an old entry cannot block adding the
    next photo."""
    for ref in photos or []:
        if ref not in keep:
            ownership.require_storage_ref(pro_id, ref, ("job-photos",))


async def create_material(pro_id: str, job_id: str, data: dict) -> dict:
    await _guard(pro_id, job_id)
    _check_photos(pro_id, data.get("photos"))
    payload = {k: v for k, v in data.items() if k in MATERIAL_FIELDS and v is not None}
    payload["job_id"] = job_id
    sql, args = pg.build_insert("job_materials", payload)
    return await pg.fetchrow(sql, *args)


async def _calculated(pro_id: str, job_id: str) -> dict:
    """The material list of what the job was calculated as.

    Which calculation: the accepted quotes', else the newest quote still open,
    else (no quote at all) the newest estimate on the job. Tiers and revisions
    of a quote share `group_id` and one set of snapshots. What was taken off
    the quote afterwards is off the list, and an optional position counts once
    the customer picked it.
    """
    quotes = await pg.fetch(
        "select id, group_id, status::text as status from quotes "
        "where job_id = $1 and pro_id = $2 "
        "and status::text not in ('rejected', 'expired', 'superseded') "
        "order by created_at desc, version desc", job_id, pro_id)
    chosen = [q for q in quotes if q["status"] == "accepted"] or quotes[:1]
    found: list[dict] = []
    for q in chosen:
        on_quote = await pg.fetch(
            "select job_key, rate_key, description, qty, is_optional, is_selected "
            "from quote_lines where quote_id = $1", q["id"])
        keys = {ln["rate_key"] for ln in on_quote
                if ln["rate_key"] and (ln["is_selected"] or not ln["is_optional"])}
        jobs = {ln["job_key"] for ln in on_quote if ln["job_key"]}
        for r in await pg.fetch(
                "select e.job_key, e.answers, e.qty, e.lines from job_estimates e "
                "join quotes g on g.id = e.quote_id "
                "where e.pro_id = $1 and g.group_id = $2 order by e.created_at",
                pro_id, q["group_id"]):
            if r["job_key"] not in jobs:
                continue
            est = {**r, "answers": _json(r["answers"], {}), "lines": _json(r["lines"], [])}
            prefix = r["job_key"] + "."
            own = {k for k in keys if k.startswith(prefix)}
            if own:
                est["lines"] = [ln for ln in est["lines"]
                                if not str(ln.get("rate_key") or "").startswith(prefix)
                                or ln["rate_key"] in own]
                have = {ln.get("rate_key") for ln in est["lines"]}
                est["lines"] += [dict(ln) for ln in on_quote
                                 if ln["is_optional"] and ln["is_selected"]
                                 and ln["rate_key"] in own - have]
            found.append(est)
    if not quotes:
        r = await pg.fetchrow(
            "select job_key, answers, qty, lines from job_estimates "
            "where job_id = $1 and pro_id = $2 and quote_id is null "
            "order by created_at desc limit 1", job_id, pro_id)
        if r:
            found = [{**r, "answers": _json(r["answers"], {}), "lines": _json(r["lines"], [])}]
    return materials.material_list(found)


def _json(value, empty):
    return json.loads(value) if isinstance(value, str) else (value or empty)


async def calculated_materials(pro_id: str, job_id: str) -> dict:
    await _guard(pro_id, job_id)
    out = await _calculated(pro_id, job_id)
    names = {r["name"] for r in await pg.fetch(
        "select name from job_materials where job_id = $1", job_id)}
    for row in out["lines"]:
        row["added"] = all(m["name"] in names for m in materials.as_job_materials([row]))
    return out


async def take_calculated(pro_id: str, job_id: str, ids: Optional[list[str]]) -> dict:
    """Put calculated material on the job's list. What is there by name stays
    as it is, so a second press (or a second tap) adds nothing twice."""
    await _guard(pro_id, job_id)
    rows = (await _calculated(pro_id, job_id))["lines"]
    if ids is None:
        rows = [r for r in rows if r["supply"] != "kunde"]
    else:
        rows = [r for r in rows if r["id"] in set(ids)]
    added = 0
    async with pg.transaction() as conn:
        # One press at a time per job.
        await conn.fetchrow("select id from jobs where id = $1 for update", job_id)
        names = {r["name"] for r in await conn.fetch(
            "select name from job_materials where job_id = $1", job_id)}
        todo = [m for m in materials.as_job_materials(rows) if m["name"] not in names]
        for m in todo:
            sql, args = pg.build_insert("job_materials", {**m, "job_id": job_id})
            await conn.fetchrow(sql, *args)
            added += 1
    return {"added": added, "present": len(materials.as_job_materials(rows)) - added}


async def update_material(pro_id: str, job_id: str, material_id: str,
                          data: dict) -> Optional[dict]:
    await _guard(pro_id, job_id)
    if data.get("photos"):
        current = await pg.fetchval(
            "select photos from job_materials where id = $1 and job_id = $2",
            material_id, job_id)
        _check_photos(pro_id, data["photos"], keep=set(current or []))
    # A null actual_cost is an answer ("not bought after all"); any other null
    # is a field the caller did not fill in.
    payload = {k: v for k, v in data.items()
               if k in MATERIAL_FIELDS and (v is not None or k == "actual_cost")}
    if not payload:
        return None
    sql, args = pg.build_update("job_materials", payload, "id = $1 and job_id = $2",
                                [material_id, job_id])
    return await pg.fetchrow(sql, *args)


async def delete_material(pro_id: str, job_id: str, material_id: str) -> bool:
    await _guard(pro_id, job_id)
    return bool(await pg.fetchrow(
        "delete from job_materials where id = $1 and job_id = $2 returning id",
        material_id, job_id))


# ── Diary ──────────────────────────────────────────────────────────────
async def list_diary(pro_id: str, job_id: str) -> dict:
    """The entries and the hours they add up to.

    Same shape of hole as the materials totals: the route returned `{entries}`
    with no `total_hours`, so the screen printed "Stunden gesamt 0.0 h" above
    entries of 4.5 h and 7.5 h. Summed here for the same reason — the figure
    is wanted on the chain and in the export as well.
    """
    await _guard(pro_id, job_id)
    rows = await pg.fetch(
        "select * from job_diary where job_id = $1 order by entry_date desc, created_at desc",
        job_id)
    return {
        "entries": rows,
        "total_hours": round(sum(float(r["hours"] or 0) for r in rows), 2),
    }


async def add_diary(pro_id: str, job_id: str, data: dict) -> dict:
    """Insert a diary entry, idempotently when the caller names the row.

    Field capture happens where the signal does not reach — Sanitaer cellars,
    new-build sites — so a write is retried by the offline queue and the same
    entry can arrive twice. When the client supplies the id it chose before
    going offline, a replay is a no-op returning the row that already exists.
    Without it a retry is indistinguishable from a genuine second entry.
    """
    await _guard(pro_id, job_id)
    payload = {k: v for k, v in data.items()
               if k in {"entry_date", "text", "hours", "weather", "author", "photos",
                        "customer_visible"}
               and v is not None}
    payload["job_id"] = job_id
    if "entry_date" not in payload:
        # The column default is the server's UTC day, yesterday until 1 or 2 h.
        payload["entry_date"] = local_time.today(await pg.fetchval(
            "select business_country from pro_profiles where id = $1", pro_id))
    if data.get("created_by") and await staff_repo.ready():
        payload["created_by"] = data["created_by"]

    client_id = data.get("client_id")
    if not client_id:
        sql, args = pg.build_insert("job_diary", payload)
        return await pg.fetchrow(sql, *args)

    payload["id"] = client_id
    cols = list(payload)
    sql = (f"insert into job_diary ({', '.join(cols)}) "
           f"values ({pg.placeholders(len(cols))}) "
           f"on conflict (id) do nothing returning *")
    row = await pg.fetchrow(sql, *payload.values())
    if row:
        return row
    # Already stored by an earlier attempt — scoped to this job so a guessed
    # id cannot read someone else's entry.
    return await pg.fetchrow(
        "select * from job_diary where id = $1 and job_id = $2", client_id, job_id)


async def set_diary_visibility(pro_id: str, job_id: str, entry_id: str,
                               visible: bool) -> Optional[dict]:
    """Show one entry on the customer page /p/:token, or hide it again."""
    await _guard(pro_id, job_id)
    return await pg.fetchrow(
        "update job_diary set customer_visible = $3 "
        "where id = $1 and job_id = $2 returning *", entry_id, job_id, visible)


async def delete_diary(pro_id: str, job_id: str, entry_id: str) -> bool:
    await _guard(pro_id, job_id)
    return bool(await pg.fetchrow(
        "delete from job_diary where id = $1 and job_id = $2 returning id", entry_id, job_id))


# ── Timer ──────────────────────────────────────────────────────────────
# A time log belongs to a person: staff_id (migration 113), null for the
# owner. Several people can have a timer running on one job, each person one
# at a time. Before 113 there is only the owner and no such column.
async def _whose(staff_id: Optional[str]) -> str:
    """The condition for one person's rows of job_time_logs t; the id is
    interpolated only after it parsed as a uuid."""
    if not await staff_repo.ready():
        return "true"
    if staff_id is None:
        return "t.staff_id is null"
    return f"t.staff_id = '{uuid.UUID(str(staff_id))}'::uuid"


async def running_timer(pro_id: str, staff_id: Optional[str] = None) -> Optional[dict]:
    return await pg.fetchrow(
        f"""
        select t.*, j.title as job_title, j.job_number
          from job_time_logs t join jobs j on j.id = t.job_id
         where j.pro_id = $1 and t.stopped_at is null and {await _whose(staff_id)}
         limit 1
        """, pro_id)


async def start_timer(pro_id: str, job_id: str, *, note: Optional[str] = None,
                      staff_id: Optional[str] = None) -> dict:
    await _guard(pro_id, job_id)
    # Partial unique indexes enforce one running timer per person; stopping
    # the person's other running timer first is what makes "start" idempotent
    # from the tradesperson's point of view — they tap start on the next job
    # without remembering to stop the last one. The lock makes two taps at
    # once one after the other.
    whose = await _whose(staff_id)
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))",
                          f"timer:{staff_id or pro_id}")
        await con.execute(
            f"""
            update job_time_logs t set stopped_at = greatest(clock_timestamp(), t.started_at)
              from jobs j
             where j.id = t.job_id and j.pro_id = $1 and t.stopped_at is null and {whose}
            """, pro_id)
        # The database's clock, read after the lock: with the app server's a
        # second tap could end the first timer before it began.
        data = {"job_id": job_id, "started_at": await con.fetchval("select clock_timestamp()"), "note": note}
        if staff_id:
            data["staff_id"] = staff_id
        sql, args = pg.build_insert("job_time_logs", data)
        row = await con.fetchrow(sql, *args)
    return dict(row)


async def stop_timer(pro_id: str, job_id: str, staff_id: Optional[str] = None) -> Optional[dict]:
    """Stop the person's own timer on this job; nobody else's."""
    await _guard(pro_id, job_id)
    return await pg.fetchrow(
        "update job_time_logs t set stopped_at = greatest(now(), t.started_at) "
        f"where t.job_id = $1 and t.stopped_at is null and {await _whose(staff_id)} returning *", job_id)


async def stop_log(pro_id: str, job_id: str, log_id: str) -> Optional[dict]:
    """Stop one running timer, whoever's it is: the owner ends the one an
    employee forgot. The end is provisional: an earlier stop the employee's
    phone still holds replaces it (my_work.stop_clock)."""
    await _guard(pro_id, job_id)
    auto = ", end_set_by = case when staff_id is null then null else 'auto' end" if await staff_repo.ready() else ""
    return await pg.fetchrow(
        f"update job_time_logs set stopped_at = greatest(now(), started_at){auto} "
        "where id = $1::uuid and job_id = $2 and stopped_at is null returning *",
        staff_repo.as_uuid(log_id), job_id)


async def change_log(pro_id: str, job_id: str, log_id: str, data: dict) -> Optional[dict]:
    """The owner corrects hours, anybody's and however old: begin, end, note.
    An end given for a running clock stops it. None: no such entry. Raises
    my_work.EntryError with the reason when the times cannot be."""
    from repositories import my_work
    await _guard(pro_id, job_id)
    lid = staff_repo.as_uuid(log_id)
    async with pg.transaction() as con:
        cur = await con.fetchrow("select * from job_time_logs where id = $1::uuid and job_id = $2", lid, job_id)
        if not cur:
            return None
        whose = str(cur["staff_id"]) if cur.get("staff_id") else None
        await my_work._locked(con, whose or pro_id)
        cur = await con.fetchrow("select * from job_time_logs where id = $1::uuid for update", lid)
        if not cur:
            return None
        started = data.get("started_at") or cur["started_at"]
        stopped = data.get("stopped_at") or cur["stopped_at"]
        if not stopped:
            raise my_work.EntryError("Bitte geben Sie auch das Ende ein.")
        if (started, stopped) != (cur["started_at"], cur["stopped_at"]):
            my_work.check_interval(started, stopped, days=None)
            if whose:
                await my_work._no_overlap(con, whose, started, stopped, lid, my_work.OVERLAP_OF)
        by = ", end_set_by = 'owner'" if whose and stopped != cur["stopped_at"] else ""
        return dict(await con.fetchrow(
            f"update job_time_logs set started_at = $2, stopped_at = $3, note = $4{by} "
            "where id = $1::uuid returning *",
            lid, started, stopped, data["note"] if "note" in data else cur["note"]))


async def delete_log(pro_id: str, job_id: str, log_id: str) -> bool:
    await _guard(pro_id, job_id)
    return bool(await pg.fetchval(
        "delete from job_time_logs where id = $1::uuid and job_id = $2 returning true",
        staff_repo.as_uuid(log_id), job_id))


async def list_time_logs(pro_id: str, job_id: str) -> dict:
    await _guard(pro_id, job_id)
    if await staff_repo.ready():
        rows = await pg.fetch(
            "select l.*, s.display_name as staff_name, s.color as staff_color "
            "  from job_time_logs l left join staff_members s on s.id = l.staff_id "
            " where l.job_id = $1 order by l.started_at desc", job_id)
    else:
        rows = await pg.fetch(
            "select * from job_time_logs where job_id = $1 order by started_at desc", job_id)
    total = sum(int(r["seconds"] or 0) for r in rows)
    billable = sum(int(r["seconds"] or 0) for r in rows if r["billable"])
    return {"logs": rows, "total_seconds": total, "billable_seconds": billable,
            "total_hours": round(total / 3600, 2), "billable_hours": round(billable / 3600, 2)}


# ── Documents ──────────────────────────────────────────────────────────
# Buckets a job document can live in: what POST /api/uploads writes for the
# kinds a job takes. A logo or a licence scan is not a job document.
JOB_DOC_BUCKETS = ("job-photos", "documents", "receipts", "signatures")


async def add_document(pro_id: str, job_id: str, data: dict, *,
                       just_uploaded: bool = False) -> dict:
    await _guard(pro_id, job_id)
    # The ref is signed into a URL later (portal, Jobakte), so it must name a
    # file this business uploaded, not one it merely knows the key of — and
    # one that exists. The upload route has just written it, so it skips the
    # round trip to storage.
    if not data.get("storage_ref"):
        raise ownership.NotOwned("File not found")
    if just_uploaded:
        ownership.require_storage_ref(pro_id, data["storage_ref"], JOB_DOC_BUCKETS)
    else:
        await ownership.require_stored_file(pro_id, data["storage_ref"], JOB_DOC_BUCKETS)
    payload = {k: v for k, v in data.items()
               if k in {"kind", "storage_ref", "filename", "content_type",
                        "size_bytes", "caption", "taken_at", "customer_visible"}
               and v is not None}
    payload["job_id"] = job_id
    if data.get("created_by") and await staff_repo.ready():
        payload["created_by"] = data["created_by"]
    client_id = data.get("client_id")
    if not client_id:
        sql, args = pg.build_insert("job_documents", payload)
        return await pg.fetchrow(sql, *args)
    # As add_diary: a photo sent twice after a dead spot is one row.
    payload["id"] = client_id
    cols = list(payload)
    row = await pg.fetchrow(
        f"insert into job_documents ({', '.join(cols)}) values ({pg.placeholders(len(cols))}) "
        f"on conflict (id) do nothing returning *", *payload.values())
    return row or await pg.fetchrow(
        "select * from job_documents where id = $1 and job_id = $2", client_id, job_id)


async def list_documents(pro_id: str, job_id: str) -> list[dict]:
    await _guard(pro_id, job_id)
    return await pg.fetch(
        "select * from job_documents where job_id = $1 order by created_at", job_id)


# Before, during and after the work: what the photo screen shows.
PHOTO_KINDS = ("photo_before", "photo", "photo_after")


async def update_document(pro_id: str, job_id: str, doc_id: str, data: dict) -> Optional[dict]:
    """Caption (null clears it), whether the customer sees it, and for a
    photo the phase it belongs to. A photo stays a photo and any other
    document keeps its kind (ValueError)."""
    await _guard(pro_id, job_id)
    cur = await pg.fetchrow(
        "select kind from job_documents where id = $1 and job_id = $2", doc_id, job_id)
    if not cur:
        return None
    if data.get("kind") and cur["kind"] not in PHOTO_KINDS:
        raise ValueError("Nur Fotos können als vorher, während oder nachher eingeordnet werden.")
    payload = {k: v for k, v in data.items() if k in {"kind", "caption", "customer_visible"}}
    if not payload:
        return await pg.fetchrow(
            "select * from job_documents where id = $1 and job_id = $2", doc_id, job_id)
    sql, args = pg.build_update("job_documents", payload,
                                "id = $1 and job_id = $2", [doc_id, job_id])
    return await pg.fetchrow(sql, *args)


async def delete_document(pro_id: str, job_id: str, doc_id: str) -> bool:
    """Remove a document from the job. A photo's file goes with it, unless
    another row still shows the same file; the file first, so a store that
    refuses leaves the photo listed instead of a file nothing points at
    (raises storage.StorageError). Receipts and signatures keep their file."""
    from services import storage
    await _guard(pro_id, job_id)
    row = await pg.fetchrow(
        "select kind, storage_ref from job_documents where id = $1 and job_id = $2",
        doc_id, job_id)
    if not row:
        return False
    ref = row["storage_ref"]
    if row["kind"] in PHOTO_KINDS and storage.is_configured() \
            and ownership.storage_ref_owned(pro_id, ref):
        shared = await pg.fetchval(
            """
            select exists (select 1 from job_documents d join jobs j on j.id = d.job_id
                            where j.pro_id = $1 and d.storage_ref = $2 and d.id <> $3)
                or exists (select 1 from job_diary d join jobs j on j.id = d.job_id
                            where j.pro_id = $1 and $2 = any(d.photos))
                or exists (select 1 from job_materials m join jobs j on j.id = m.job_id
                            where j.pro_id = $1 and $2 = any(m.photos))
            """, pro_id, ref, doc_id)
        if not shared:
            bucket, key = storage.parse_ref(ref)
            await storage.delete_keys(bucket, [key])
    return bool(await pg.fetchrow(
        "delete from job_documents where id = $1 and job_id = $2 returning id", doc_id, job_id))


# ── Change orders (Nachträge) ──────────────────────────────────────────
CO_FIELDS = {"title", "description", "net_amount", "vat_rate", "kind"}


async def list_change_orders(pro_id: str, job_id: str) -> list[dict]:
    await _guard(pro_id, job_id)
    return await pg.fetch(
        "select * from change_orders where job_id = $1 order by created_at", job_id)


async def _co_rate(pro_id: str, job_id: str, requested) -> float:
    """The Nachtrag's VAT rate under the pro's country rules — see
    tax_rules.change_order_rate. Resolved here, never taken from the client."""
    from repositories import invoices as invoices_repo
    from services import tax_rules
    cust = await pg.fetchval("select customer_id from jobs where id = $1", job_id)
    ctx = await invoices_repo._tax_context(pro_id, str(cust) if cust else None)
    return tax_rules.change_order_rate(ctx, requested)


async def create_change_order(pro_id: str, job_id: str, data: dict) -> dict:
    await _guard(pro_id, job_id)
    payload = {k: v for k, v in data.items() if k in CO_FIELDS and v is not None}
    payload["vat_rate"] = await _co_rate(pro_id, job_id, payload.get("vat_rate"))
    payload["job_id"] = job_id
    n = int(await pg.fetchval(
        "select count(*) from change_orders where job_id = $1", job_id) or 0)
    payload["co_number"] = f"CO-{n + 1:02d}"
    sql, args = pg.build_insert("change_orders", payload)
    return await pg.fetchrow(sql, *args)


# Wave E P02 (migration 089): a Nachtrag priced from the catalogue keeps its
# positions. The fields a change_order_lines row takes.
CO_LINE_FIELDS = ("position", "kind", "description", "qty", "unit", "unit_price",
                  "waste_factor", "discount_pct", "rate_key", "job_key", "trade")


async def create_priced_change_order(pro_id: str, job_id: str, data: dict,
                                     lines: list[dict]) -> dict:
    """A Nachtrag with its positions (POST /api/estimate/change-order).

    `net_amount` is written as the lines' sum, each to the cent as the
    generated column rounds it, in the same transaction as the lines, so the
    figure the customer approves is the figure the positions add up to."""
    await _guard(pro_id, job_id)
    if not lines:
        raise ValueError("Ein Nachtrag braucht mindestens eine Position.")
    payload = {k: v for k, v in data.items() if k in CO_FIELDS and v is not None}
    payload["net_amount"] = sum((co_line_net(ln) for ln in lines), Decimal("0"))
    if payload["net_amount"] <= 0:
        raise ValueError("Ein Nachtrag braucht einen Betrag über 0 €.")
    payload["vat_rate"] = await _co_rate(pro_id, job_id, payload.get("vat_rate"))
    payload["job_id"] = job_id
    async with pg.transaction() as con:
        n = int(await con.fetchval(
            "select count(*) from change_orders where job_id = $1", job_id) or 0)
        payload["co_number"] = f"CO-{n + 1:02d}"
        sql, args = pg.build_insert("change_orders", payload)
        co = dict(await con.fetchrow(sql, *args))
        for i, ln in enumerate(lines, start=1):
            row = {k: ln.get(k) for k in CO_LINE_FIELDS if ln.get(k) is not None}
            row["position"] = i
            row["change_order_id"] = co["id"]
            sql, args = pg.build_insert("change_order_lines", row)
            await con.execute(sql, *args)
    co["lines"] = await change_order_lines(str(co["id"]))
    return co


def co_line_net(ln: dict) -> Decimal:
    """A change_order_lines row's net_amount as the generated column computes
    it: round(qty x (1 + waste) x unit price x (1 - discount), 2), half up
    (numeric round), from the values as stored (qty to 3, price to 2 places)."""
    D = Decimal
    qty = D(str(ln.get("qty") or 0)).quantize(D("0.001"), ROUND_HALF_UP)
    up = D(str(ln.get("unit_price") or 0)).quantize(D("0.01"), ROUND_HALF_UP)
    w = D(str(ln.get("waste_factor") or 0)).quantize(D("0.0001"), ROUND_HALF_UP)
    d = D(str(ln.get("discount_pct") or 0)).quantize(D("0.01"), ROUND_HALF_UP)
    return (qty * (1 + w) * up * (1 - d / 100)).quantize(D("0.01"), ROUND_HALF_UP)


async def change_order_lines(co_id: str) -> list[dict]:
    return [dict(r) for r in await pg.fetch(
        "select * from change_order_lines where change_order_id = $1 order by position", co_id)]


async def update_change_order(pro_id: str, job_id: str, co_id: str,
                              data: dict) -> Optional[dict]:
    await _guard(pro_id, job_id)
    payload = {k: v for k, v in data.items() if k in CO_FIELDS and v is not None}
    if not payload:
        return None
    if "vat_rate" in payload:
        payload["vat_rate"] = await _co_rate(pro_id, job_id, payload["vat_rate"])
    # An invoiced Nachtrag is part of an issued invoice; changing its amount
    # afterwards would silently desync the two.
    sql, args = pg.build_update(
        "change_orders", payload,
        "id = $1 and job_id = $2 and status in ('draft','sent')", [co_id, job_id])
    return await pg.fetchrow(sql, *args)


class ZeroChangeOrder(ValueError):
    """send_change_order refused: the Nachtrag is worth nothing."""


async def send_change_order(pro_id: str, job_id: str, co_id: str) -> Optional[dict]:
    """Draft → sent. A Nachtrag of EUR 0 or less is refused: the customer
    would approve nothing in the portal and the Schlussrechnung would carry
    a EUR 0 line for work that was done (see pm_pg_routes.CO_ZERO). The
    amount is checked in the same statement that sends, so a correction
    racing the send cannot slip a zero through."""
    await _guard(pro_id, job_id)
    row = await pg.fetchrow(
        "update change_orders set status = 'sent', sent_at = now() "
        "where id = $1 and job_id = $2 and status = 'draft' "
        "and coalesce(net_amount, 0) > 0 returning *", co_id, job_id)
    if row is None and await pg.fetchval(
            "select 1 from change_orders where id = $1 and job_id = $2 "
            "and status = 'draft' and coalesce(net_amount, 0) <= 0", co_id, job_id):
        raise ZeroChangeOrder(co_id)
    if row:
        # An extra agreed after the job was paid off and closed: the job is
        # open again (invoiced), or the customer's portal would refuse the
        # decision on a closed job.
        from repositories import jobs as jobs_repo
        await jobs_repo.sync_billing_status(pg, job_id)
    return row


async def delete_change_order(pro_id: str, job_id: str, co_id: str) -> bool:
    """Drafts only. Once sent, the customer has seen it; once decided, it is
    part of the record the invoice and any dispute rely on."""
    await _guard(pro_id, job_id)
    return bool(await pg.fetchval(
        "delete from change_orders where id = $1 and job_id = $2 and status = 'draft' "
        "returning id", co_id, job_id))


async def decide_change_order(co_id: str, *, approve: bool, signed_by: str = "",
                              signature_ref: Optional[str] = None,
                              make_evidence=None) -> Optional[dict]:
    """Customer decision, taken from the portal — hence no pro scope.

    The signature is what turns a verbal "yes, go ahead" into something that
    survives a later dispute about whether the extra was ever agreed; the
    evidence row (migration 045) is written in the same transaction, so a
    decision never exists without it.
    """
    async with pg.transaction() as con:
        row = await con.fetchrow(
            """
            update change_orders
               set status = $2, decided_at = now(), approved_by = $3, signature_ref = $4
             where id = $1 and status = 'sent'
            returning *
            """,
            co_id, "approved" if approve else "rejected",
            (signed_by or "").strip()[:200] or None, signature_ref)
        if row and make_evidence:
            from services.decisions import record
            await record(con, make_evidence(dict(row)))
        if row:
            # A rejection can leave a paid-off job with nothing pending: closed.
            from repositories import jobs as jobs_repo
            await jobs_repo.sync_billing_status(con, row["job_id"])
    if row and approve:
        # The invoice draft that is already there gets the Nachtrag too.
        from repositories import quotes as quotes_repo
        await quotes_repo.catch_up_draft(str(row["job_id"]), str(row["id"]))
    return dict(row) if row else None


# ── Project overview ───────────────────────────────────────────────────
async def overview(pro_id: str, job_id: str) -> dict:
    """Progress plus a live P&L, which is what makes the project view worth
    opening rather than just a task list."""
    await _guard(pro_id, job_id)

    tasks = await pg.fetchrow(
        """
        select count(*) as total,
               count(*) filter (where column_key = 'done') as done
          from job_tasks where job_id = $1
        """, job_id)
    mat = await pg.fetchrow(
        """
        select coalesce(sum(planned_cost * qty), 0) as planned,
               coalesce(sum(actual_cost * qty), 0) as actual,
               -- What the job will have cost in material: the price paid, and
               -- the planned one for what is still to buy. Only the profit
               -- counts with it; "costs so far" must not.
               coalesce(sum(coalesce(actual_cost, planned_cost) * qty), 0) as expected,
               -- Counted here as well as summed, so the shut step card on the
               -- chain can say "3 of 5 bought" without mounting the whole
               -- material list to find out.
               count(*) as count,
               count(*) filter (where actual_cost is not null) as bought
          from job_materials where job_id = $1
        """, job_id)
    time = await pg.fetchrow(
        "select coalesce(sum(seconds), 0) as s from job_time_logs "
        "where job_id = $1 and billable", job_id)
    # Diary hours are not timer hours: one is what somebody wrote down at the
    # end of a day, the other what a stopwatch measured. The chain shows the
    # first on the notes step, so it has to come back separately rather than
    # be read off `pl.labour_hours`.
    diary = await pg.fetchrow(
        "select coalesce(sum(hours), 0) as h, count(*) as n "
        "from job_diary where job_id = $1", job_id)
    co = await pg.fetchrow(
        """
        select coalesce(sum(net_amount) filter (where status = 'approved'), 0) as approved,
               coalesce(sum(net_amount) filter (where status = 'invoiced'), 0) as invoiced,
               count(*) filter (where status = 'sent') as pending,
               count(*) as n
          from change_orders where job_id = $1
        """, job_id)
    inv = await pg.fetchrow(
        """
        -- Two different predicates on purpose. What was invoiced and paid
        -- includes cancelled documents, because the Storno that cancels one
        -- is already in the sum with a negative total and the pair has to
        -- net to zero — excluding the original subtracted the amount twice.
        -- Outstanding is a receivable, and neither a cancelled invoice nor a
        -- credit note is one.
        -- A Schlussrechnung states the whole job again and deducts its
        -- Abschläge, which are in this sum themselves: counted once.
        select coalesce(sum(net_total - prior_payments_net), 0) as invoiced_net,
               coalesce(sum(paid_total), 0) as paid,
               coalesce(sum(outstanding) filter (
                   where cancelled_at is null and type <> 'storno'), 0) as outstanding
          from invoices
         where job_id = $1 and status <> 'draft'
        """, job_id)

    # The job, its customer, the accepted quote and the invoices raised
    # against it. All four were already on the screen and none of them were in
    # this response — the Overview tab read `data.pl`, `data.job`,
    # `data.customer`, `data.quote` and `data.invoices`, got undefined for
    # every one, and threw on render. Since it is the default tab of the job
    # detail page, every route into a job landed on a blank screen.
    from repositories import jobs as jobs_repo
    job = await pg.fetchrow(
        "select id, job_number, title, description, status::text as status, "
        "category, site_address, site_postal_code, site_city, site_lat, "
        "site_lng, urgency, scheduled_start, scheduled_end, started_at, "
        "completed_at, abnahme_at, contract_amount, share_token, created_at, "
        f"{jobs_repo.CHANGES_GROSS} as changes_gross "
        "from jobs j where id = $1", job_id)
    job = jobs_repo.with_order_value(job)
    customer = None
    cust_id = await pg.fetchval("select customer_id from jobs where id = $1", job_id)
    if cust_id:
        customer = await pg.fetchrow(
            "select id, name, email, phone, address, postal_code, city, country "
            "from customers where id = $1 and pro_id = $2", cust_id, pro_id)
    quote = await pg.fetchrow(
        "select id, quote_number, title, intro, net_total, gross_total, "
        "status::text as status, decided_at, sent_at, valid_until "
        "from quotes where job_id = $1 and status = 'accepted' "
        "order by decided_at desc nulls last limit 1", job_id)
    # `cancelled_at` and `net_total` are on the list because the billing step
    # settles the contract against what has already been invoiced: without the
    # first, a cancelled Abschlag still counts as paid-for and locks the part
    # of the contract it was meant to cover.
    invoices = await pg.fetch(
        "select id, invoice_number, type::text as type, status::text as status, "
        "payment_state::text as payment_state, net_total, gross_total, outstanding, "
        "cancelled_at, issue_date, due_date from invoices "
        "where job_id = $1 and status <> 'draft' order by issue_date, invoice_number",
        job_id)

    total, done = int(tasks["total"] or 0), int(tasks["done"] or 0)
    # Labour is valued at the business's own hourly rate. Stated on the
    # response rather than assumed by the screen, so a pro who has not set one
    # sees a zero labour cost they can explain instead of a silent default.
    rate = float(await pg.fetchval(
        "select hourly_rate from pro_profiles where id = $1", pro_id) or 0)
    hours = round(int(time["s"] or 0) / 3600, 2)
    revenue = float(inv["invoiced_net"] or 0) or float(quote["net_total"] if quote else 0)
    labour_cost = round(hours * rate, 2)
    profit = round(revenue - float(mat["expected"] or 0) - labour_cost, 2)
    return {
        "job": dict(job) if job else {},
        "customer": dict(customer) if customer else {},
        "quote": dict(quote) if quote else {},
        "invoices": [dict(i) for i in invoices],
        # The single number the project view exists for: what this job is
        # actually earning once the hours and the material are counted. It is
        # a live figure, not a forecast — the hours come from the timer.
        "pl": {
            "revenue_eur": revenue,
            "revenue_basis": "invoiced" if float(inv["invoiced_net"] or 0) else "quoted",
            "materials_planned_eur": float(mat["planned"]),
            "materials_actual_eur": float(mat["actual"]),
            "labour_hours": hours,
            "labour_rate_eur": rate,
            "labour_cost_eur": labour_cost,
            "profit_eur": profit,
            "margin_pct": round(profit / revenue * 100, 1) if revenue else 0.0,
        },
        "progress_pct": round(done / total * 100) if total else 0,
        "materials_count": int(mat["count"] or 0),
        "materials_bought": int(mat["bought"] or 0),
        "diary_hours": float(diary["h"] or 0),
        "diary_entries": int(diary["n"] or 0),
        "tasks_total": total,
        "tasks_done": done,
        "tasks": {"total": total, "done": done,
                  "progress_pct": round(done / total * 100) if total else 0},
        "materials": {"planned": float(mat["planned"]), "actual": float(mat["actual"])},
        "time": {"billable_seconds": int(time["s"] or 0),
                 "billable_hours": round(int(time["s"] or 0) / 3600, 2)},
        "change_orders_count": int(co["n"] or 0),
        "change_orders": {"approved_net": float(co["approved"]),
                          "invoiced_net": float(co["invoiced"]),
                          "pending": int(co["pending"])},
        "financials": {
            "invoiced_net": float(inv["invoiced_net"]),
            "paid": float(inv["paid"]),
            "outstanding": float(inv["outstanding"]),
            "material_cost": float(mat["actual"]),
            "margin_net": float(inv["invoiced_net"] or 0) - float(mat["actual"] or 0),
        },
    }


async def add_time_log(pro_id: str, job_id: str, data: dict) -> dict:
    """Insert a device-timed interval, idempotently on the client's id.

    seconds is not sent: the column is generated from the two timestamps, so
    the database derives it. That is the right place for it — this figure
    reaches an invoice, and a device with a drifted clock cannot inflate it
    independently of the interval it claims to have worked.
    """
    await _guard(pro_id, job_id)
    started, stopped = data["started_at"], data["stopped_at"]
    payload = {
        "id": data["client_id"],
        "job_id": job_id,
        "started_at": started,
        "stopped_at": stopped,
        "note": data.get("note"),
        "billable": data.get("billable", True),
        # Whose hours: migration 113. The owner's name nobody.
        "staff_id": data.get("staff_id"),
    }
    cols = [k for k, v in payload.items() if v is not None]
    vals = [payload[k] for k in cols]
    row = await pg.fetchrow(
        f"insert into job_time_logs ({', '.join(cols)}) "
        f"values ({pg.placeholders(len(cols))}) "
        f"on conflict (id) do nothing returning *", *vals)
    if row:
        return row
    return await pg.fetchrow(
        "select * from job_time_logs where id = $1 and job_id = $2",
        data["client_id"], job_id)
