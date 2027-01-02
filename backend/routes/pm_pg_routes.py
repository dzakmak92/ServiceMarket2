"""Project-mode endpoints (Postgres): tasks, materials, diary, timer,
documents and Nachträge — all hung off a job."""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from auth import get_current_user
from db import pg
from repositories import my_work, ownership
from repositories import pm as repo
from routes._pro import require_owner_id, require_pro_id, staff_id, user_uuid
from services.numbers_de import de_num

router = APIRouter(prefix="/jobs", tags=["project"])


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    column_key: str = Field(default="todo", pattern="^(todo|doing|done)$")
    sort_order: Optional[int] = None
    assignee: Optional[str] = None
    due_date: Optional[date] = None
    # The task this one waits on; "" and null both mean none.
    depends_on: Optional[UUID] = None

    @field_validator("depends_on", mode="before")
    @classmethod
    def _none(cls, v):
        return None if v == "" else v


class TaskPatch(TaskIn):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    column_key: Optional[str] = Field(default=None, pattern="^(todo|doing|done)$")


class MaterialIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: Optional[str] = None
    barcode: Optional[str] = None
    qty: float = 1
    unit: str = "Stk"
    planned_cost: float = 0
    actual_cost: Optional[float] = None
    supplier: Optional[str] = None
    # Lead time drives the customer-facing order timeline, which is what
    # stops the weekly "where are my tiles?" call.
    expected_at: Optional[date] = None
    ordered_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    photos: Optional[list[str]] = None


class MaterialPatch(MaterialIn):
    """Every field optional, because a PATCH sends one.

    Reusing `MaterialIn` meant `name` was required and `qty`/`unit`/
    `planned_cost` carried defaults, so the inline edits the Materials tab
    makes one key at a time — a quantity, an actual cost, an attached photo —
    all 422'd before they reached the database.
    """
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    qty: Optional[float] = None
    unit: Optional[str] = None
    planned_cost: Optional[float] = None


class CalculatedIn(BaseModel):
    # Rows of GET …/materials/calculated by `id`; absent means everything the
    # business buys itself.
    ids: Optional[list[str]] = Field(default=None, max_length=400)


class DiaryIn(BaseModel):
    # Supplied by the offline queue so a replayed entry lands once. Without an
    # id chosen before the request leaves the device, a retry after a flaky
    # cellar connection cannot be told apart from a genuine second entry.
    client_id: Optional[str] = Field(default=None, pattern=r"^[0-9a-fA-F-]{36}$")
    entry_date: Optional[date] = None
    text: str = ""
    hours: Optional[float] = None
    weather: Optional[str] = None
    author: Optional[str] = None
    photos: Optional[list[str]] = None
    # Shown on the customer page only when true (migration 077). Left out,
    # the entry is internal.
    customer_visible: Optional[bool] = None


class DiaryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_visible: bool


class DocumentIn(BaseModel):
    kind: str = Field(default="photo",
                      pattern="^(photo_before|photo_after|photo|receipt|plan|signature|abnahme|other)$")
    storage_ref: str
    filename: Optional[str] = None
    content_type: Optional[str] = None
    size_bytes: Optional[int] = None
    caption: Optional[str] = None
    customer_visible: bool = False


class DocumentPatch(BaseModel):
    # An unknown field is an error, not a save that did nothing.
    model_config = ConfigDict(extra="forbid")

    kind: Optional[str] = Field(default=None, pattern="^(photo_before|photo|photo_after)$")
    caption: Optional[str] = Field(default=None, max_length=300)   # null or "" clears it
    customer_visible: Optional[bool] = None


class ChangeOrderItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    qty: float = 1
    unit_net: float = 0


class ChangeOrderIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    net_amount: Optional[float] = None
    # Optional and advisory: the server resolves the rate from the pro's
    # country and status (tax_rules.change_order_rate). Defaulting to 20 put
    # Austrian VAT on every German Nachtrag.
    vat_rate: Optional[float] = Field(default=None, ge=0, le=100)
    kind: str = Field(default="labor", pattern="^(labor|material|travel|other)$")
    # The Billing tab builds a Nachtrag from positions, not from one figure.
    # This model did not declare `items`, Pydantic drops unknown fields
    # without complaint, and `net_amount` fell to its default — so every
    # Nachtrag raised from that screen was worth EUR 0, the customer approved
    # EUR 0 in the portal, and a EUR 0 line went onto the invoice. That is
    # exactly the silent margin leak change orders exist to close.
    items: list[ChangeOrderItemIn] = []

    def amount(self) -> float:
        """What the Nachtrag is worth: the positions if there are any,
        otherwise the figure that was sent directly."""
        if self.items:
            return round(sum(i.qty * i.unit_net for i in self.items), 2)
        return float(self.net_amount or 0)


class ChangeOrderPatch(ChangeOrderIn):
    """Same reason as MaterialPatch: a title is mandatory to create a
    Nachtrag and meaningless to require when correcting its amount."""
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    vat_rate: Optional[float] = None
    kind: Optional[str] = Field(default=None,
                                pattern="^(labor|material|travel|other)$")


class TimeLogIn(BaseModel):
    """A completed interval, timed on the device.

    Queuing timer start/stop would be wrong rather than merely late: the
    server would stamp the moment the replay arrived, so an hour logged in a
    cellar at 09:00 would land as an hour at 17:00 when signal returned. The
    device knows when the work happened, so it sends both ends.
    """
    client_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")
    started_at: datetime
    stopped_at: datetime
    note: Optional[str] = None
    billable: bool = True


class TimerIn(BaseModel):
    note: Optional[str] = None


NO_TIME_LOG = "Diesen Eintrag gibt es nicht."


def _nf(e):        # LookupError -> 404
    return HTTPException(404, str(e))


# ── Tasks ──────────────────────────────────────────────────────────────
@router.get("/{job_id}/tasks")
async def tasks(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return {"tasks": await repo.list_tasks(await require_pro_id(user), job_id)}
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/tasks", status_code=201)
async def add_task(job_id: str, body: TaskIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.create_task(await require_pro_id(user), job_id,
                                      body.model_dump(exclude_none=True))
    except repo.BadDependency as e:
        raise HTTPException(400, str(e))
    except LookupError as e:
        raise _nf(e)


@router.patch("/{job_id}/tasks/{task_id}")
async def patch_task(job_id: str, task_id: str, body: TaskPatch,
                     user: dict = Depends(get_current_user)):
    try:
        # due_date and depends_on sent as null are removed; other nulls change nothing.
        clear = tuple(f for f in ("due_date", "depends_on")
                      if f in body.model_fields_set and getattr(body, f) is None)
        row = await repo.update_task(await require_pro_id(user), job_id, task_id,
                                     body.model_dump(exclude_none=True), clear=clear)
    except repo.BadDependency as e:
        raise HTTPException(400, str(e))
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(404, "Task not found")
    return row


@router.delete("/{job_id}/tasks/{task_id}")
async def remove_task(job_id: str, task_id: str, user: dict = Depends(get_current_user)):
    try:
        if not await repo.delete_task(await require_pro_id(user), job_id, task_id):
            raise HTTPException(404, "Task not found")
    except LookupError as e:
        raise _nf(e)
    return {"deleted": True}


# ── Materials ──────────────────────────────────────────────────────────
@router.get("/{job_id}/materials")
async def materials(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return await repo.list_materials(await require_pro_id(user), job_id)
    except LookupError as e:
        raise _nf(e)


@router.get("/{job_id}/materials/calculated")
async def calculated_materials(job_id: str, user: dict = Depends(get_current_user)):
    """The material list of the job's calculation, with what is already on the
    job's own list marked (`added`)."""
    try:
        return await repo.calculated_materials(await require_pro_id(user), job_id)
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/materials/calculated", status_code=201)
async def take_calculated_materials(job_id: str, body: CalculatedIn,
                                    user: dict = Depends(get_current_user)):
    try:
        return await repo.take_calculated(await require_pro_id(user), job_id, body.ids)
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/materials", status_code=201)
async def add_material(job_id: str, body: MaterialIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.create_material(await require_pro_id(user), job_id,
                                          body.model_dump(exclude_none=True))
    except LookupError as e:
        raise _nf(e)


@router.patch("/{job_id}/materials/{material_id}")
async def patch_material(job_id: str, material_id: str, body: MaterialPatch,
                         user: dict = Depends(get_current_user)):
    try:
        row = await repo.update_material(await require_pro_id(user), job_id, material_id,
                                         body.model_dump(exclude_unset=True))
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(404, "Material not found")
    return row


@router.delete("/{job_id}/materials/{material_id}")
async def remove_material(job_id: str, material_id: str, user: dict = Depends(get_current_user)):
    try:
        if not await repo.delete_material(await require_pro_id(user), job_id, material_id):
            raise HTTPException(404, "Material not found")
    except LookupError as e:
        raise _nf(e)
    return {"deleted": True}


# ── Diary ──────────────────────────────────────────────────────────────
@router.get("/{job_id}/diary")
async def diary(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return await repo.list_diary(await require_pro_id(user), job_id)
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/diary", status_code=201)
async def add_diary(job_id: str, body: DiaryIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.add_diary(await require_pro_id(user), job_id,
                                    {**body.model_dump(exclude_none=True),
                                     "created_by": await user_uuid(user)})
    except LookupError as e:
        raise _nf(e)


@router.patch("/{job_id}/diary/{entry_id}")
async def patch_diary(job_id: str, entry_id: str, body: DiaryPatch,
                      user: dict = Depends(get_current_user)):
    """Publish an entry on the customer page, or take it off again."""
    try:
        row = await repo.set_diary_visibility(
            await require_pro_id(user), job_id, entry_id, body.customer_visible)
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(404, "Entry not found")
    return row


@router.delete("/{job_id}/diary/{entry_id}")
async def remove_diary(job_id: str, entry_id: str, user: dict = Depends(get_current_user)):
    try:
        if not await repo.delete_diary(await require_pro_id(user), job_id, entry_id):
            raise HTTPException(404, "Entry not found")
    except LookupError as e:
        raise _nf(e)
    return {"deleted": True}


# ── Timer ──────────────────────────────────────────────────────────────
timer_router = APIRouter(prefix="/timer", tags=["project"])


@timer_router.get("")
async def current_timer(user: dict = Depends(get_current_user)):
    return {"running": await repo.running_timer(await require_pro_id(user), staff_id(user))}


@router.post("/{job_id}/timer/start", status_code=201)
async def start_timer(job_id: str, body: TimerIn = TimerIn(),
                      user: dict = Depends(get_current_user)):
    """Starting a timer stops any other running one, so the tradesperson can
    tap start on the next job without remembering to stop the last."""
    try:
        return await repo.start_timer(await require_pro_id(user), job_id, note=body.note,
                                      staff_id=staff_id(user))
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/timer/stop")
async def stop_timer(job_id: str, user: dict = Depends(get_current_user)):
    try:
        row = await repo.stop_timer(await require_pro_id(user), job_id, staff_id(user))
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(404, "No running timer on this job")
    return row


@router.post("/{job_id}/time-logs", status_code=201)
async def add_time_log(job_id: str, body: TimeLogIn,
                       user: dict = Depends(get_current_user)):
    """Record an interval that was timed offline. Idempotent on client_id."""
    pro_id = await require_pro_id(user)
    if body.stopped_at <= body.started_at:
        raise HTTPException(400, "stopped_at must be after started_at")
    me = staff_id(user)
    try:
        if not me:
            return await repo.add_time_log(pro_id, job_id, body.model_dump())
        # Office staff: the rules of the own hours (/api/my-work) hold here too.
        aware = [v if v.tzinfo else v.replace(tzinfo=timezone.utc) for v in (body.started_at, body.stopped_at)]
        row = await my_work.add_entry(pro_id, me, job_id, client_id=body.client_id, started=aware[0],
                                      stopped=aware[1], note=body.note, billable=body.billable, any_job=True)
    except LookupError as e:
        raise _nf(e)
    except my_work.EntryError as e:
        raise _entry_refused(e) from None
    if not row:
        raise HTTPException(409, "Dieser Eintrag konnte nicht gespeichert werden.")
    return row


def _entry_refused(e: my_work.EntryError) -> HTTPException:
    return HTTPException(409 if isinstance(e, my_work.Overlap) else 400, str(e))


@router.post("/{job_id}/time-logs/{log_id}/stop")
async def stop_time_log(job_id: str, log_id: str, user: dict = Depends(get_current_user)):
    """The owner stops a timer an employee forgot (services/staff_access
    keeps this from the employees)."""
    try:
        row = await repo.stop_log(await require_owner_id(user), job_id, log_id)
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(404, "No running timer")
    return row


class TimeLogPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    started_at: Optional[AwareDatetime] = None
    stopped_at: Optional[AwareDatetime] = None
    note: Optional[str] = Field(default=None, max_length=1000)


@router.patch("/{job_id}/time-logs/{log_id}")
async def change_time_log(job_id: str, log_id: str, body: TimeLogPatch, user: dict = Depends(get_current_user)):
    """The owner corrects hours, the own or an employee's, however old. An
    end for a running clock stops it at that time."""
    pro_id = await require_owner_id(user)
    try:
        row = await repo.change_log(pro_id, job_id, log_id, body.model_dump(exclude_unset=True))
    except LookupError as e:
        raise _nf(e)
    except my_work.EntryError as e:
        raise _entry_refused(e) from None
    if not row:
        raise HTTPException(404, NO_TIME_LOG)
    return row


@router.delete("/{job_id}/time-logs/{log_id}")
async def delete_time_log(job_id: str, log_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_owner_id(user)
    try:
        if not await repo.delete_log(pro_id, job_id, log_id):
            raise HTTPException(404, NO_TIME_LOG)
    except LookupError as e:
        raise _nf(e)
    return {"deleted": True}


@router.get("/{job_id}/time-logs")
async def time_logs(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return await repo.list_time_logs(await require_pro_id(user), job_id)
    except LookupError as e:
        raise _nf(e)


# ── Documents ──────────────────────────────────────────────────────────
@router.get("/{job_id}/documents")
async def documents(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return {"documents": await repo.list_documents(await require_pro_id(user), job_id)}
    except LookupError as e:
        raise _nf(e)


@router.post("/{job_id}/documents", status_code=201)
async def add_document(job_id: str, body: DocumentIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.add_document(await require_pro_id(user), job_id,
                                       {**body.model_dump(exclude_none=True),
                                        "created_by": await user_uuid(user)})
    except LookupError as e:
        raise _nf(e)


@router.patch("/{job_id}/documents/{doc_id}")
async def edit_document(job_id: str, doc_id: str, body: DocumentPatch,
                        user: dict = Depends(get_current_user)):
    """A photo's caption, its phase (before, during, after) and whether the
    customer sees it on their page."""
    data = body.model_dump(exclude_none=True)
    if "caption" in body.model_fields_set:
        data["caption"] = " ".join((body.caption or "").split()) or None
    try:
        row = await repo.update_document(await require_pro_id(user), job_id, doc_id, data)
    except LookupError as e:
        raise _nf(e)
    except ValueError as e:
        raise HTTPException(409, str(e))
    if not row:
        raise HTTPException(404, "Document not found")
    return row


@router.delete("/{job_id}/documents/{doc_id}")
async def remove_document(job_id: str, doc_id: str, user: dict = Depends(get_current_user)):
    from services import storage
    try:
        if not await repo.delete_document(await require_pro_id(user), job_id, doc_id):
            raise HTTPException(404, "Document not found")
    except LookupError as e:
        raise _nf(e)
    except storage.StorageError:
        raise HTTPException(502, "Das Foto konnte gerade nicht gelöscht werden. "
                                 "Bitte später erneut versuchen.") from None
    return {"deleted": True}


# ── Change orders ──────────────────────────────────────────────────────
@router.get("/{job_id}/change-orders")
async def change_orders(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return {"change_orders": await repo.list_change_orders(await require_pro_id(user), job_id)}
    except LookupError as e:
        raise _nf(e)


# A Nachtrag of nothing is a margin leak with a signature on it. German
# decimals typed into the job screens ("450,50") were read as NaN and sent as
# 0, the Nachtrag saved at EUR 0, went to the customer, was approved in the
# portal, and a EUR 0 line went onto the Schlussrechnung. Refused here on
# create, on correction and on send, whatever the screen sent.
CO_ZERO = ("Ein Nachtrag braucht einen Betrag über 0 €. Bitte tragen Sie den "
           "Nettobetrag ein (z. B. 450,50).")


@router.post("/{job_id}/change-orders", status_code=201)
async def add_change_order(job_id: str, body: ChangeOrderIn,
                           user: dict = Depends(get_current_user)):
    if body.amount() <= 0:
        raise HTTPException(422, CO_ZERO)
    try:
        data = body.model_dump(exclude_none=True, exclude={"items"})
        data["net_amount"] = body.amount()
        # The positions go into the description so the customer approving it
        # in the portal sees what they are approving, not just a total. There
        # is no change_order_lines table and inventing one to hold four words
        # per Nachtrag would be worse than this.
        if body.items:
            breakdown = "\n".join(
                f"{de_num(i.qty)} x {i.description} à € {de_num(i.unit_net, 2)}"
                for i in body.items)
            data["description"] = "\n".join(
                filter(None, [body.description, breakdown]))
        return await repo.create_change_order(
            await require_pro_id(user), job_id, data)
    except LookupError as e:
        raise _nf(e)


@router.patch("/{job_id}/change-orders/{co_id}")
async def patch_change_order(job_id: str, co_id: str, body: ChangeOrderPatch,
                             user: dict = Depends(get_current_user)):
    try:
        data = body.model_dump(exclude_none=True, exclude={"items"})
        if body.items or body.net_amount is not None:
            data["net_amount"] = body.amount()
            if data["net_amount"] <= 0:
                raise HTTPException(422, CO_ZERO)
        row = await repo.update_change_order(
            await require_pro_id(user), job_id, co_id, data)
    except LookupError as e:
        raise _nf(e)
    if not row:
        raise HTTPException(409, "Change order not found, or already sent/invoiced")
    return row


@router.post("/{job_id}/change-orders/{co_id}/send")
async def send_change_order(job_id: str, co_id: str, user: dict = Depends(get_current_user)):
    try:
        row = await repo.send_change_order(await require_pro_id(user), job_id, co_id)
    except LookupError as e:
        raise _nf(e)
    except repo.ZeroChangeOrder:
        raise HTTPException(422, CO_ZERO)
    if not row:
        raise HTTPException(409, "Change order not found or already sent")
    return row


@router.delete("/{job_id}/change-orders/{co_id}", status_code=204)
async def delete_change_order(job_id: str, co_id: str, user: dict = Depends(get_current_user)):
    try:
        ok = await repo.delete_change_order(await require_pro_id(user), job_id, co_id)
    except LookupError as e:
        raise _nf(e)
    if not ok:
        raise HTTPException(409, "Only a draft change order can be deleted")


# ── Overview ───────────────────────────────────────────────────────────
class AbnahmeIn(BaseModel):
    """Formal handover. §634 BGB / §1167 ABGB start running from acceptance,
    and a dispute two years later turns on whether it happened and who said
    so — which is why the name is required rather than optional."""
    signed_by: str = Field(min_length=2, max_length=200)
    note: Optional[str] = None
    signature_ref: Optional[str] = None


@router.post("/{job_id}/abnahme")
async def record_abnahme(job_id: str, body: AbnahmeIn,
                         user: dict = Depends(get_current_user)):
    """Pro-side record of an on-site handover."""
    pro_id = await require_pro_id(user)
    if body.signature_ref:
        # Shown in the Jobakte as the customer's signature: only this
        # business's upload to the signatures bucket can stand in for one.
        try:
            await ownership.require_stored_file(pro_id, body.signature_ref, ("signatures",))
        except LookupError as e:
            raise _nf(e)
    row = await pg.fetchrow(
        """
        update jobs
           set abnahme_at = coalesce(abnahme_at, now()),
               abnahme_signed_by = $3,
               abnahme_note = $4,
               abnahme_signature_ref = coalesce($5, abnahme_signature_ref),
               status = case when status in ('closed','cancelled','invoiced')
                             then status else 'completed'::job_status end,
               completed_at = coalesce(completed_at, now()),
               updated_at = now()
         where id = $1 and pro_id = $2 and deleted_at is null
        returning id::text, abnahme_at, abnahme_signed_by, abnahme_note, status
        """,
        job_id, pro_id, body.signed_by.strip(), body.note, body.signature_ref)
    if not row:
        raise HTTPException(404, "Job not found")
    return row


@router.get("/{job_id}/overview")
async def overview(job_id: str, user: dict = Depends(get_current_user)):
    try:
        return await repo.overview(await require_pro_id(user), job_id)
    except LookupError as e:
        raise _nf(e)


# ══════════════════════════════════════════════════════════════════════
# Customer portal — Nachtrag approval, no account required
# ══════════════════════════════════════════════════════════════════════
portal_router = APIRouter(prefix="/portal", tags=["customer-portal"])


class CoDecisionIn(BaseModel):
    # A typed name is the e-signature. It is what turns a verbal "yes, go
    # ahead" into something that survives a later dispute about whether the
    # extra was ever agreed. Stripped before the length check, or three
    # spaces passed as a name and the approval recorded nobody.
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=200)


class CoRejectIn(CoDecisionIn):
    # Why not, in the customer's words; goes to the business with the notice.
    reason: str = Field(default="", max_length=500)


async def _co_in_job(share_token: str, co_id: str) -> bool:
    """The Nachtrag belongs to this link, and its job still takes decisions."""
    from db import pg
    from services.decisions import CLOSED_JOB, MSG_JOB_CLOSED
    try:
        status = await pg.fetchval(
            """
            select j.status::text from change_orders co
              join jobs j on j.id = co.job_id
             where co.id = $1::uuid and j.share_token = $2 and j.deleted_at is null
            """, co_id, share_token)
    except Exception:  # a malformed id is a 404, not a 500
        status = None
    if status in CLOSED_JOB:
        raise HTTPException(409, MSG_JOB_CLOSED)
    return status is not None


def _co_evidence(request: Request, decision: str, name: str):
    from services.decisions import change_order_document, evidence

    def make(c: dict) -> dict:
        return evidence(request, subject="change_order", subject_id=str(c["id"]),
                        job_id=str(c["job_id"]), decision=decision, typed_name=name,
                        document=change_order_document(c), document_ref=c.get("co_number"))
    return make


@portal_router.get("/{share_token}/change-orders")
async def portal_change_orders(share_token: str):
    from db import pg
    rows = await pg.fetch(
        """
        select co.id, co.co_number, co.title, co.description, co.net_amount,
               co.vat_rate,
               round(co.net_amount * (1 + coalesce(co.vat_rate, 0) / 100), 2) as gross_amount,
               co.status, co.sent_at, co.decided_at
          from change_orders co
          join jobs j on j.id = co.job_id
         where j.share_token = $1 and j.deleted_at is null
           and co.status in ('sent','approved','rejected','invoiced')
         order by co.created_at
        """, share_token)
    return {"change_orders": rows}


async def _tell_pro_about_co(row: dict, *, approved: bool, reason: str = "") -> None:
    """In-app notice and mail to the pro; see services/notify."""
    from db import pg
    from services.notify import NEUTRAL_HINT, eur, notify_pro
    job = await pg.fetchrow("select id, pro_id, title from jobs where id = $1", row["job_id"])
    if not job:
        return
    verb = "freigegeben" if approved else "abgelehnt"
    title = f"Nachtrag {row.get('co_number') or ''} {verb}".replace("  ", " ")
    await notify_pro(
        str(job["pro_id"]), kind="change_order_approved" if approved else "change_order_rejected",
        title=title,
        body=(f"{row.get('approved_by') or 'Ihr Kunde'} hat den Nachtrag "
              f"„{row.get('title') or ''}“ ({eur(row.get('net_amount'))} netto) für "
              f"„{job['title'] or ''}“ {verb}."
              + (f"\nBegründung: {reason}" if reason else "")),
        link_to=f"/projects/{job['id']}", job_id=str(job["id"]),
        # Unconfirmed address: no name, title, amount or reason (services/notify).
        mail_without_pii=(title, f"Ein Nachtrag wurde {verb}. Die Einzelheiten sehen Sie in der App."
                                 + NEUTRAL_HINT))


@portal_router.post("/{share_token}/change-orders/{co_id}/approve")
async def portal_approve_co(share_token: str, co_id: str, body: CoDecisionIn,
                            request: Request):
    if not await _co_in_job(share_token, co_id):
        raise HTTPException(404, "This link is no longer valid.")
    row = await repo.decide_change_order(co_id, approve=True, signed_by=body.name,
                                         make_evidence=_co_evidence(request, "approved", body.name))
    if not row:
        raise HTTPException(409, "This change order has already been decided.")
    await _tell_pro_about_co(dict(row), approved=True)
    return row


@portal_router.post("/{share_token}/change-orders/{co_id}/reject")
async def portal_reject_co(share_token: str, co_id: str, body: CoRejectIn,
                           request: Request):
    if not await _co_in_job(share_token, co_id):
        raise HTTPException(404, "This link is no longer valid.")
    row = await repo.decide_change_order(co_id, approve=False, signed_by=body.name,
                                         make_evidence=_co_evidence(request, "rejected", body.name))
    if not row:
        raise HTTPException(409, "This change order has already been decided.")
    await _tell_pro_about_co(dict(row), approved=False, reason=body.reason)
    return row


class PortalAbnahmeIn(BaseModel):
    """The customer's own sign-off. A typed name is the e-signature."""
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=200)
    note: Optional[str] = None


@portal_router.post("/{share_token}/abnahme")
async def portal_abnahme(share_token: str, body: PortalAbnahmeIn, request: Request):
    """Customer signs off completion from the share link.

    Recorded once and never overwritten: a second submission returns the
    existing record rather than moving the date. The acceptance date starts
    the warranty period, so letting a later click push it forward would
    quietly extend the pro's liability.
    """
    from services.decisions import (ABNAHME_JOB, MSG_ABNAHME_TOO_EARLY, MSG_JOB_CLOSED,
                                    CLOSED_JOB, evidence, record)
    current = await pg.fetchrow(
        "select id::text, status::text as status, abnahme_at from jobs "
        "where share_token = $1 and deleted_at is null", share_token)
    if not current:
        raise HTTPException(404, "Not found")
    # Only on work that is under way or done. Signing it on a job that never
    # started — even right after rejecting its only quote — forced the job to
    # "completed" and fixed the warranty start for good.
    if current["abnahme_at"] is None:
        if current["status"] in CLOSED_JOB:
            raise HTTPException(409, MSG_JOB_CLOSED)
        if current["status"] not in ABNAHME_JOB:
            raise HTTPException(409, MSG_ABNAHME_TOO_EARLY)
    async with pg.transaction() as con:
        row = await con.fetchrow(
            """
            update jobs
               set abnahme_at = now(),
                   abnahme_signed_by = $2,
                   abnahme_note = $3,
                   status = case when status in ('closed','cancelled','invoiced')
                                 then status else 'completed'::job_status end,
                   completed_at = coalesce(completed_at, now()),
                   updated_at = now()
             where share_token = $1 and deleted_at is null and abnahme_at is null
               and status::text = any($4::text[])
            returning id::text, abnahme_at, abnahme_signed_by, pro_id::text, title
            """,
            share_token, body.name.strip(), body.note, list(ABNAHME_JOB))
        if row:
            await record(con, evidence(
                request, subject="abnahme", subject_id=row["id"], job_id=row["id"],
                decision="signed", typed_name=body.name,
                document={"job_id": row["id"], "title": row["title"],
                          "note": (body.note or "").strip() or None},
                document_ref=row["title"]))
    if row:
        from services.notify import NEUTRAL_HINT, notify_pro
        await notify_pro(
            row["pro_id"], kind="abnahme_signed",
            title=f"Abnahme unterschrieben: {row['title'] or ''}",
            body=(f"{row['abnahme_signed_by']} hat die Abnahme für „{row['title'] or ''}“ "
                  f"bestätigt." + (f"\nAnmerkung: {body.note.strip()}" if (body.note or "").strip() else "")),
            link_to=f"/projects/{row['id']}", job_id=row["id"],
            # Unconfirmed address: no name, project title or note (services/notify).
            mail_without_pii=("Abnahme unterschrieben",
                              "Ihr Kunde hat eine Abnahme unterschrieben. Die Einzelheiten sehen Sie "
                              "in der App." + NEUTRAL_HINT))
        return {"abnahme": {k: row[k] for k in ("id", "abnahme_at", "abnahme_signed_by")},
                "recorded": True}

    existing = await pg.fetchrow(
        "select id::text, abnahme_at, abnahme_signed_by from jobs "
        "where share_token = $1 and deleted_at is null", share_token)
    if not existing:
        raise HTTPException(404, "Not found")
    return {"abnahme": existing, "recorded": False}
