"""Mitarbeiter (migration 113): the owner's list of employees with their own
login, inviting them, their hours, and who is on which job.

  /api/staff...                the owner only (services/staff_access lists
                               none of it for an employee, and require_owner_id
                               refuses them again)
  /api/assignments...          the owner and the office
  /api/auth/staff-invite/...   public: the person who was invited opens the
                               link and sets a password

The link is shown to the owner once, to pass on in whatever way suits, and
mailed when an address was entered and mail is configured. Only its hash is
stored.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, field_validator

from auth import get_current_user, hash_password, load_user, start_session
from db import pg
from repositories import staff as repo
from routes import auth_routes
from routes._pro import require_owner_id, require_pro_id, user_uuid
from services import email_verification, local_time, mailer, plan_guard, staff_access
from services.enquirer_confirmation import looks_like_spam

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/staff", tags=["staff"])
assignments_router = APIRouter(prefix="/assignments", tags=["staff"])
public_router = APIRouter(prefix="/auth/staff-invite", tags=["staff"])

NOT_FOUND = "Diesen Mitarbeiter gibt es nicht."
NOT_READY = "Die Mitarbeiter-Verwaltung ist noch nicht eingerichtet."


async def _owner(user: dict = Depends(get_current_user)) -> dict:
    """The business owner, with the business: {pro_id, user_id, user}."""
    pro_id = await require_owner_id(user)
    if not await repo.ready():
        raise HTTPException(503, NOT_READY)
    return {"pro_id": pro_id, "user_id": await user_uuid(user), "user": user}


def _name(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError("Bitte einen Namen eingeben.")
    return v


class StaffIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(default="worker", pattern="^(office|worker)$")
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=40)

    _clean = field_validator("name")(lambda v: _name(v))


class StaffPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    role: Optional[str] = Field(default=None, pattern="^(office|worker)$")
    phone: Optional[str] = Field(default=None, max_length=40)
    color: Optional[str] = Field(default=None, pattern="^#[0-9A-Fa-f]{6}$")

    _clean = field_validator("name")(lambda v: _name(v) if v is not None else v)


def _refused(e: repo.StaffError) -> HTTPException:
    return HTTPException(429 if isinstance(e, repo.TooMany) else 409, str(e))


async def _hand_out(request: Request, o: dict, staff_id: str, token: str) -> dict:
    """The person, the link to copy, and the mail when it can be sent. A mail
    that fails never takes the invitation back: the link is there.

    Mailed only for an owner who confirmed the own address, as every other
    mail of a business (services/document_mail), and only a few times a day
    to one address: the business and the person's name are free text, and
    nobody should reach strangers with it from the platform's sender."""
    pro_id = o["pro_id"]
    member = await repo.member(pro_id, staff_id)
    link = f"{email_verification.base_url(request)}/einladung?token={token}"
    business = await pg.fetchval("select business_name from pro_profiles where id = $1", pro_id)
    business = " ".join(str(business or "Ihr Betrieb").split())
    if not member["email"]:
        mail = "no_address"
    elif not mailer.configured():
        mail = "not_configured"
    elif not o["user"].get("is_email_verified"):
        mail = "not_confirmed"
    elif (looks_like_spam({"name": f"{business} {member['name']}"})
          or not await repo.reserve_mail(pro_id, staff_id, member["email"])):
        mail = "limited"
    else:
        try:
            status = await mailer.send_status(
                to=member["email"], subject=f"Ihr Zugang bei {business}",
                text=(f"{mailer.greeting(member['name'])}\n\n"
                      f"{business} hat einen Zugang für Sie angelegt. Mit diesem Link legen Sie Ihr "
                      f"Passwort fest:\n\n{link}\n\n"
                      f"Der Link gilt {repo.INVITE_TTL.days} Tage und kann nur einmal verwendet werden. "
                      "Wenn Sie damit nichts anfangen können, ignorieren Sie diese E-Mail bitte.\n"))
            mail = "sent" if status == mailer.SENT else "failed"
        except Exception as e:  # noqa: BLE001 - never the link in a log line
            logger.error("staff invitation mail failed: %s", type(e).__name__)
            mail = "failed"
    return {"member": member, "link": link, "mail": mail}


@router.get("")
async def list_staff(o: dict = Depends(_owner)):
    refused = None
    try:
        await plan_guard.require_feature(o["user"], o["pro_id"], "team")
    except plan_guard.PlanRefused:
        refused = "plan"
    return {"staff": await repo.members(o["pro_id"]), "max": repo.MAX_STAFF,
            "available": refused is None, "mail_configured": mailer.configured() and bool(o["user"].get("is_email_verified")),
            "invite_days": repo.INVITE_TTL.days, "colors": repo.COLORS}


@router.post("", status_code=201)
async def invite(body: StaffIn, request: Request, o: dict = Depends(_owner)):
    await plan_guard.require_feature(o["user"], o["pro_id"], "team")
    email = str(body.email).strip().lower() if body.email else None
    phone = (body.phone or "").strip() or None
    if not email and not phone:
        raise HTTPException(400, "Bitte eine E-Mail-Adresse oder eine Telefonnummer eingeben.")
    try:
        sid, token = await repo.invite(o["pro_id"], name=body.name, role=body.role, email=email,
                                       phone=phone, by=o["user_id"])
    except repo.StaffError as e:
        raise _refused(e) from None
    return await _hand_out(request, o, sid, token)


# ── hours ──────────────────────────────────────────────────────────────
# Before /{staff_id}, or "hours" would be read as a person.

async def _period(pro_id: str, start: Optional[date], end: Optional[date]) -> tuple[date, date]:
    """The dates asked for, or the current week, Monday to Sunday."""
    if not start:
        today = local_time.today(await repo.country_of(pro_id))
        start = today - timedelta(days=today.weekday())
    end = end or start + timedelta(days=6)
    if end < start or (end - start).days > 366:
        raise HTTPException(400, "Bitte einen Zeitraum von höchstens einem Jahr wählen.")
    return start, end


@router.get("/hours")
async def hours(start: Optional[date] = None, end: Optional[date] = None, o: dict = Depends(_owner)):
    return await repo.hours(o["pro_id"], *await _period(o["pro_id"], start, end))


@router.get("/hours.csv")
async def hours_csv(start: Optional[date] = None, end: Optional[date] = None, o: dict = Depends(_owner)):
    first, last = await _period(o["pro_id"], start, end)
    body = await repo.hours_csv(o["pro_id"], first, last)
    return Response(content=body.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="Stunden-{first}-{last}.csv"'})


# ── one person ─────────────────────────────────────────────────────────

@router.patch("/{staff_id}")
async def change(staff_id: str, body: StaffPatch, o: dict = Depends(_owner)):
    data = body.model_dump(exclude_unset=True)
    data = {("display_name" if k == "name" else k): v for k, v in data.items()
            if v is not None or k == "phone"}
    if "phone" in data:
        data["phone"] = (data["phone"] or "").strip() or None
    member = await repo.update(o["pro_id"], staff_id, data)
    if not member:
        raise HTTPException(404, NOT_FOUND)
    return member


@router.post("/{staff_id}/link")
async def new_link(staff_id: str, request: Request, o: dict = Depends(_owner)):
    """A new link for somebody who has not accepted yet; the old one ends."""
    await plan_guard.require_feature(o["user"], o["pro_id"], "team")
    try:
        token = await repo.new_link(o["pro_id"], staff_id, o["user_id"])
    except repo.StaffError as e:
        raise _refused(e) from None
    if not token:
        raise HTTPException(404, "Diese Einladung gibt es nicht mehr.")
    return await _hand_out(request, o, staff_id, token)


@router.delete("/{staff_id}")
async def withdraw(staff_id: str, o: dict = Depends(_owner)):
    """Take an open invitation back. Somebody who accepted is deactivated
    instead, so their hours keep their name."""
    if not await repo.withdraw(o["pro_id"], staff_id):
        if await repo.member(o["pro_id"], staff_id):
            raise HTTPException(409, "Die Einladung wurde schon angenommen. "
                                     "Sie können den Zugang stattdessen beenden.")
        raise HTTPException(404, NOT_FOUND)
    return {"deleted": True}


@router.post("/{staff_id}/deactivate")
async def deactivate(staff_id: str, o: dict = Depends(_owner)):
    member = await repo.deactivate(o["pro_id"], staff_id)
    if not member:
        raise HTTPException(404, NOT_FOUND)
    return member


class RemoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # False: the hours and notes lose the name as well.
    keep_name: bool = True


@router.post("/{staff_id}/remove")
async def remove(staff_id: str, body: RemoveIn = RemoveIn(), o: dict = Depends(_owner)):
    """Take a person out for good: the login is anonymised, the address is
    free again. The hours stay, with or without the name."""
    if not await repo.remove(o["pro_id"], staff_id, keep_name=body.keep_name):
        raise HTTPException(404, NOT_FOUND)
    return {"removed": True}


@router.post("/{staff_id}/reactivate")
async def reactivate(staff_id: str, o: dict = Depends(_owner)):
    await plan_guard.require_feature(o["user"], o["pro_id"], "team")
    try:
        member = await repo.reactivate(o["pro_id"], staff_id)
    except repo.StaffError as e:
        raise _refused(e) from None
    if not member:
        raise HTTPException(404, NOT_FOUND)
    return member


# ── who is on which job ────────────────────────────────────────────────

class AssignmentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: str = Field(max_length=40)
    staff_id: str = Field(max_length=40)
    task_id: Optional[str] = Field(default=None, max_length=40)
    # Nothing: the whole job, whenever it is planned. Otherwise a day, or an
    # own start (and end).
    day: Optional[date] = None
    starts_at: Optional[AwareDatetime] = None
    ends_at: Optional[AwareDatetime] = None


@assignments_router.get("")
async def assignments(job_id: Optional[str] = None, start: Optional[date] = None,
                      days: int = 7, user: dict = Depends(get_current_user)):
    """Of one job (`job_id`), or of a calendar range (`start`, `days` up to 45)."""
    pro_id = await require_pro_id(user)
    if not await repo.ready():
        return {"assignments": []}
    if job_id:
        rows = await repo.assignments_for_job(pro_id, job_id)
        if rows is None:
            raise HTTPException(404, "Job not found")
        return {"assignments": rows}
    if not start or not 1 <= days <= 45:
        raise HTTPException(400, "job_id, or start with days between 1 and 45")
    country = await repo.country_of(pro_id)
    last = start + timedelta(days=days - 1)
    return {"assignments": await repo.assignments_between(
        pro_id, repo.day_start(start, country), repo.day_start(last + timedelta(days=1), country),
        start, last)}


@assignments_router.get("/people")
async def people(user: dict = Depends(get_current_user)):
    """Names and colours for choosing and filtering. No contact data."""
    pro_id = await require_pro_id(user)
    return {"people": await repo.people(pro_id) if await repo.ready() else []}


@assignments_router.post("", status_code=201)
async def assign(body: AssignmentIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.ready():
        raise HTTPException(503, NOT_READY)
    await plan_guard.require_feature(user, pro_id, "team")
    if body.ends_at and (not body.starts_at or body.ends_at <= body.starts_at):
        raise HTTPException(400, "Das Ende muss nach dem Beginn liegen.")
    if body.day and body.starts_at:
        raise HTTPException(400, "Bitte entweder einen Tag oder eine Uhrzeit angeben.")
    row = await repo.assign(pro_id, job_id=body.job_id, staff_id=body.staff_id, task_id=body.task_id,
                            on_day=body.day, starts_at=body.starts_at, ends_at=body.ends_at,
                            by=await user_uuid(user))
    if not row:
        raise HTTPException(404, "Auftrag oder Mitarbeiter nicht gefunden.")
    return row


@assignments_router.delete("/{assignment_id}")
async def unassign(assignment_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.ready() or not await repo.unassign(pro_id, assignment_id):
        raise HTTPException(404, "Diese Zuteilung gibt es nicht.")
    return {"deleted": True}


# ── the invited person ─────────────────────────────────────────────────

INVITE_INVALID = ("Dieser Link ist abgelaufen oder wurde bereits verwendet. "
                  "Bitte lassen Sie sich von Ihrem Betrieb einen neuen Link schicken.")
TOO_MANY = "Zu viele Versuche. Bitte versuchen Sie es in 15 Minuten erneut."
MAX_TRIES_PER_IP = 20


class InviteToken(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class InviteAccept(InviteToken):
    # The same rule as sign-up and password reset.
    password: str = Field(min_length=8)
    # Asked only when the invitation has no address.
    email: Optional[EmailStr] = None
    lang: Optional[str] = Field(default=None, pattern="^(de|en|tr|es)$")


async def _limited(request: Request) -> list[tuple[str, int]]:
    """Wrong links per caller address, in the sign-in counters' window."""
    keys = [(f"login_attempt:staff-invite:{auth_routes._client_ip(request) or 'unknown'}", MAX_TRIES_PER_IP)]
    if await auth_routes._is_locked_out(keys):
        raise HTTPException(429, TOO_MANY)
    return keys


async def _open(token: str, keys) -> dict:
    row = await repo.open_invitation(token) if await repo.ready() else None
    if row and not (await plan_guard.effective_for(
            row["pro_id"], await plan_guard.owner_is_admin(row["pro_id"]))).feature("team"):
        row = None
    if not row:
        await auth_routes._record_failure(keys)
        raise HTTPException(400, INVITE_INVALID)
    return row


@public_router.post("/check")
async def check_invite(body: InviteToken, request: Request):
    """Whose invitation this link is. Only the holder of the link asks."""
    row = await _open(body.token.strip(), await _limited(request))
    return {"name": row["name"], "business_name": row["business_name"], "role": row["role"],
            "email": row["email"]}


@public_router.post("/accept", status_code=201)
async def accept_invite(body: InviteAccept, request: Request, response: Response):
    """Set the password, open the account and sign in. The link is spent."""
    keys = await _limited(request)
    row = await _open(body.token.strip(), keys)
    if not row["email"] and not body.email:
        raise HTTPException(400, "Bitte geben Sie Ihre E-Mail-Adresse ein.")
    try:
        done = await repo.accept(body.token.strip(), email=str(body.email or ""),
                                 password_hash=hash_password(body.password), lang=body.lang)
    except repo.EmailTaken:
        # Counted, so an open link is not a way to try out many addresses.
        await auth_routes._record_failure(keys)
        raise HTTPException(409, "Diese E-Mail-Adresse kann nicht verwendet werden. "
                                 "Bitte verwenden Sie eine andere Adresse oder wenden Sie sich an Ihren Betrieb."
                            ) from None
    if not done:
        await auth_routes._record_failure(keys)
        raise HTTPException(400, INVITE_INVALID)
    start_session(response, done["user_id"], done["email"])
    user = await load_user(done["user_id"]) or {}
    user["is_admin"] = False
    user["staff"] = await staff_access.member_of(done["user_id"])
    return user
