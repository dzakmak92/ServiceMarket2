"""/api/my-work: an employee's own work (migration 113).

The only business routes a worker's login reaches (services/staff_access).
Appointments and jobs assigned to the caller, with address, customer name
and phone, notes and tasks; the own hours; a diary note; photos. No prices,
quotes or invoices (repositories/my_work). A job that is not assigned to
the caller is a 404, like one that does not exist.

Everything a person records can arrive late: the phone keeps it while there
is no connection (frontend/src/offline/queue.js) and sends it in order
afterwards, perhaps twice. So every write names its row (client_id) or sets
a state, and carries its own time.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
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


SentAt = Annotated[Optional[AwareDatetime], Header(alias="X-Sent-At")]


def _when(moment: Optional[datetime], sent_at: Optional[datetime]) -> Optional[datetime]:
    """When something the phone recorded really happened. Its clock may be
    wrong, so what counts is how long before sending it was."""
    if not moment or not sent_at or sent_at < moment:
        return moment
    return datetime.now(timezone.utc) - (sent_at - moment)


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
    at: Optional[AwareDatetime] = None


@router.patch("/jobs/{job_id}/tasks/{task_id}")
async def tick_task(job_id: str, task_id: str, body: TaskTick, sent_at: SentAt = None, m: dict = Depends(me)):
    """Tick a task off, or open it again."""
    await _job_or_404(m, job_id)
    row = await repo.tick(m["pro_id"], job_id, staff_repo.as_uuid(task_id), body.done, _when(body.at, sent_at))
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
                    kind: Literal["photo_before", "job_photo", "photo_after"] = Form(default="job_photo"),
                    caption: Optional[str] = Form(default=None, max_length=500),
                    client_id: Optional[str] = Form(default=None, pattern=UUID_RE),
                    taken_at: Optional[AwareDatetime] = Form(default=None),
                    sent_at: SentAt = None, m: dict = Depends(me)):
    """A photo before, during or after the work. The same client_id twice is
    one photo and one stored file."""
    await _job_or_404(m, job_id)
    jid = staff_repo.as_uuid(job_id)
    doc = await repo.photo(m["pro_id"], m["user_id"], jid, client_id) if client_id else None
    if doc:
        url = None
        try:
            url = await storage.signed_url_for(doc["storage_ref"])
        except storage.StorageError:
            pass
    else:
        taken = _when(taken_at, sent_at)
        out = await upload_routes.store(
            m["pro_id"], file, kind=kind, job_id=jid, caption=(caption or "").strip() or None,
            created_by=m["user_id"], client_id=client_id,
            taken_at=min(taken, datetime.now(timezone.utc)) if taken else None)
        doc, url = out["document"], out["url"]
        if not doc or str(doc["created_by"]) != str(m["user_id"]):
            raise HTTPException(409, "Dieses Foto konnte nicht gespeichert werden.")
    return {**{k: doc[k] for k in ("kind", "filename", "caption", "taken_at", "created_at")},
            "id": str(doc["id"]), "by_name": m["name"], "mine": True, "url": url}


# ── hours ──────────────────────────────────────────────────────────────

class TimerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: Optional[str] = Field(default=None, pattern=UUID_RE)
    started_at: Optional[AwareDatetime] = None
    note: Optional[str] = Field(default=None, max_length=1000)


@router.post("/jobs/{job_id}/timer/start", status_code=201)
async def start(job_id: str, body: TimerIn = TimerIn(), sent_at: SentAt = None, m: dict = Depends(me)):
    """Starting stops the person's own timer on another job; a second tap on
    the same job keeps the one that runs. `started_at`: when it was tapped,
    for a start that waited for a connection."""
    try:
        row = await repo.start_clock(m["pro_id"], m["id"], job_id, client_id=body.client_id,
                                     started=_when(body.started_at, sent_at), note=body.note)
    except repo.EntryError as e:
        raise _refused(e) from None
    if not row:
        raise HTTPException(404, NO_JOB)
    return row


class StopIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    log_id: Optional[str] = Field(default=None, pattern=UUID_RE)
    job_id: Optional[str] = Field(default=None, pattern=UUID_RE)
    stopped_at: Optional[AwareDatetime] = None


@router.post("/timer/stop")
async def stop(body: StopIn = StopIn(), sent_at: SentAt = None, m: dict = Depends(me)):
    """Works also when the person was taken off the job meanwhile."""
    try:
        row = await repo.stop_clock(m["pro_id"], m["id"], log_id=body.log_id, job_id=body.job_id,
                                    stopped=_when(body.stopped_at, sent_at))
    except repo.EntryError as e:
        raise _refused(e) from None
    if not row:
        raise HTTPException(404, "Es läuft gerade keine Zeit.")
    return row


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
