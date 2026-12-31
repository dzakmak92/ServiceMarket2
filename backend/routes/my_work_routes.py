"""/api/my-work: an employee's own work (migration 113).

The only business routes a worker's login reaches (services/staff_access).
Appointments and jobs assigned to the caller, with address, customer name
and phone, notes and tasks; the own hours; a diary note; photos. No prices,
quotes or invoices (repositories/my_work). A job that is not assigned to
the caller is a 404, like one that does not exist.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from auth import get_current_user
from repositories import my_work as repo
from repositories import ownership, pm
from repositories import staff as staff_repo
from routes import upload_routes
from services import local_time, storage

router = APIRouter(prefix="/my-work", tags=["my-work"])

UUID_RE = r"^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$"
NO_JOB = "Diesen Auftrag gibt es nicht, oder er ist Ihnen nicht zugeteilt."
NO_ENTRY = "Diesen Eintrag gibt es nicht."
STAFF_ONLY = "Diese Seite ist für Mitarbeiter."


def me(user: dict = Depends(get_current_user)) -> dict:
    """The caller's place in the business, as services/staff_access read it
    for this request. The owner has no own list here."""
    member = user.get("staff")
    if not member:
        raise HTTPException(403, STAFF_ONLY)
    return {**member, "user_id": user["id"]}


async def _job_or_404(m: dict, job_id: str) -> None:
    if not await repo.has_job(m["pro_id"], m["id"], job_id):
        raise HTTPException(404, NO_JOB)


def _refused(e: repo.EntryError) -> HTTPException:
    return HTTPException(409 if isinstance(e, repo.Overlap) else 400, str(e))


@router.get("")
async def my_day(m: dict = Depends(me)):
    country = await staff_repo.country_of(m["pro_id"])
    return {**await repo.day_plan(m["pro_id"], m["id"], country),
            "me": {"name": m["name"], "business_name": m["business_name"], "color": m["color"]}}


@router.get("/jobs/{job_id}")
async def my_job(job_id: str, m: dict = Depends(me)):
    job = await repo.job(m["pro_id"], m["id"], job_id)
    if not job:
        raise HTTPException(404, NO_JOB)
    return job


class TaskTick(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done: bool


@router.patch("/jobs/{job_id}/tasks/{task_id}")
async def tick_task(job_id: str, task_id: str, body: TaskTick, m: dict = Depends(me)):
    """Tick a task off, or open it again."""
    await _job_or_404(m, job_id)
    row = await pm.update_task(m["pro_id"], job_id, staff_repo.as_uuid(task_id),
                               {"column_key": "done" if body.done else "todo"})
    if not row:
        raise HTTPException(404, "Diese Aufgabe gibt es nicht.")
    return {"id": str(row["id"]), "title": row["title"], "done": row["column_key"] == "done",
            "column_key": row["column_key"], "done_at": row["done_at"]}


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Chosen on the phone, so a note sent twice after a dead spot is one.
    client_id: Optional[str] = Field(default=None, pattern=UUID_RE)
    text: str = Field(min_length=1, max_length=5000)
    entry_date: Optional[date] = None


@router.post("/jobs/{job_id}/diary", status_code=201)
async def add_note(job_id: str, body: NoteIn, m: dict = Depends(me)):
    """A note in the job's diary, under the person's name. Internal: only
    the office publishes an entry on the customer's page."""
    await _job_or_404(m, job_id)
    if not body.text.strip():
        raise HTTPException(400, "Bitte schreiben Sie eine Notiz.")
    country = await staff_repo.country_of(m["pro_id"])
    row = await pm.add_diary(m["pro_id"], job_id, {
        "client_id": body.client_id, "text": body.text.strip(), "author": m["name"],
        "entry_date": body.entry_date or local_time.today(country), "created_by": m["user_id"]})
    if not row:
        raise HTTPException(409, "Diese Notiz konnte nicht gespeichert werden.")
    return {k: row[k] for k in ("id", "entry_date", "text", "author", "created_at")}


# ── photos ─────────────────────────────────────────────────────────────

@router.get("/jobs/{job_id}/photos")
async def my_photos(job_id: str, m: dict = Depends(me)):
    rows = await repo.photos(m["pro_id"], m["id"], job_id)
    if rows is None:
        raise HTTPException(404, NO_JOB)
    out = []
    for r in rows:
        r = dict(r)
        ref = r.pop("storage_ref")
        r["url"] = None
        if ownership.storage_ref_owned(m["pro_id"], ref, (storage.BUCKET_JOB_PHOTOS,)):
            try:
                r["url"] = await storage.signed_url_for(ref)
            except storage.StorageError:
                pass
        out.append(r)
    return {"photos": out}


@router.post("/jobs/{job_id}/photos", status_code=201)
async def add_photo(job_id: str, file: UploadFile = File(...),
                    caption: Optional[str] = Form(default=None, max_length=500),
                    m: dict = Depends(me)):
    await _job_or_404(m, job_id)
    out = await upload_routes.store(m["pro_id"], file, kind="job_photo", job_id=staff_repo.as_uuid(job_id),
                                    caption=(caption or "").strip() or None, created_by=m["user_id"])
    doc = out["document"]
    return {"id": str(doc["id"]), "filename": doc["filename"], "caption": doc["caption"],
            "created_at": doc["created_at"], "by_name": m["name"], "mine": True, "url": out["url"]}


# ── hours ──────────────────────────────────────────────────────────────

class TimerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: Optional[str] = Field(default=None, max_length=1000)


@router.post("/jobs/{job_id}/timer/start", status_code=201)
async def start(job_id: str, body: TimerIn = TimerIn(), m: dict = Depends(me)):
    """Starting stops the person's own timer on another job; a second tap on
    the same job keeps the one that runs."""
    await _job_or_404(m, job_id)
    cur = await repo.running(m["pro_id"], m["id"])
    if cur and cur["job_id"] == staff_repo.as_uuid(job_id):
        return cur
    await pm.start_timer(m["pro_id"], job_id, note=body.note, staff_id=m["id"])
    return await repo.running(m["pro_id"], m["id"])


@router.post("/timer/stop")
async def stop(m: dict = Depends(me)):
    """Works also when the person was taken off the job meanwhile."""
    cur = await repo.running(m["pro_id"], m["id"])
    if not cur:
        raise HTTPException(404, "Es läuft gerade keine Zeit.")
    await pm.stop_timer(m["pro_id"], cur["job_id"], m["id"])
    return await repo.entry(m["pro_id"], m["id"], cur["id"])


@router.get("/time")
async def my_time(start: Optional[date] = None, end: Optional[date] = None, m: dict = Depends(me)):
    """Own entries of a period, at most a quarter; without dates the last 7 days."""
    country = await staff_repo.country_of(m["pro_id"])
    last = end or local_time.today(country)
    first = start or last - timedelta(days=repo.EDIT_DAYS - 1)
    if first > last or (last - first).days > 92:
        raise HTTPException(400, "Bitte einen Zeitraum von höchstens drei Monaten wählen.")
    return {**await repo.entries(m["pro_id"], m["id"], first, last, country),
            "running": await repo.running(m["pro_id"], m["id"]), "edit_days": repo.EDIT_DAYS}


class EntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: str = Field(pattern=UUID_RE)
    # With their offset: "08:00" alone is not a moment.
    started_at: AwareDatetime
    stopped_at: AwareDatetime
    note: Optional[str] = Field(default=None, max_length=1000)


@router.post("/jobs/{job_id}/time", status_code=201)
async def add_time(job_id: str, body: EntryIn, m: dict = Depends(me)):
    try:
        row = await repo.add_entry(m["pro_id"], m["id"], job_id, client_id=body.client_id,
                                   started=body.started_at, stopped=body.stopped_at, note=body.note)
    except repo.EntryError as e:
        raise _refused(e) from None
    if not row:
        raise HTTPException(404, NO_JOB)
    return row


class EntryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    started_at: Optional[AwareDatetime] = None
    stopped_at: Optional[AwareDatetime] = None
    note: Optional[str] = Field(default=None, max_length=1000)


@router.patch("/time/{log_id}")
async def change_time(log_id: str, body: EntryPatch, m: dict = Depends(me)):
    try:
        row = await repo.change_entry(m["pro_id"], m["id"], log_id, body.model_dump(exclude_unset=True))
    except repo.EntryError as e:
        raise _refused(e) from None
    if not row:
        raise HTTPException(404, NO_ENTRY)
    return row


@router.delete("/time/{log_id}")
async def delete_time(log_id: str, m: dict = Depends(me)):
    try:
        ok = await repo.delete_entry(m["pro_id"], m["id"], log_id)
    except repo.EntryError as e:
        raise _refused(e) from None
    if not ok:
        raise HTTPException(404, NO_ENTRY)
    return {"deleted": True}
