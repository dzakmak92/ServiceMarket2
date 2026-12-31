"""Auth endpoints (Postgres).

Single-sided: the only self-service role is the tradesperson. Admins are
created out of band.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from pydantic_core import PydanticCustomError

from auth import (JWT_ALGORITHM, clear_auth_cookies, get_current_user,
                  get_current_user_optional,
                  get_jwt_secret, hash_password, is_admin, load_user,
                  load_user_and_version, session_expired, start_session,
                  verify_password)
from db import pg
from repositories import customer_sites, ownership
from routes.profile_routes import clean_vat_id, clean_website
from services import email_verification, mailer, prospect_sales, staff_access, trades
from services.epc_qr import is_valid_iban, normalize_iban

logger = logging.getLogger(__name__)


def _client_ip(request: Request):
    """The caller's address, or None if it is not one.

    `password_reset_tokens.requested_ip` is `inet`, and X-Forwarded-For is
    client-supplied — an unparseable value would make the insert raise and
    lose the reset request itself. Losing a line of provenance is the lesser
    failure.
    """
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    candidate = fwd or (request.client.host if request.client else None)
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None

router = APIRouter(prefix="/auth", tags=["auth"])

# Three counters, each a sliding 15-minute window that restarts after 15
# quiet minutes. The ip+email pair stops one attacker guessing one password;
# the address alone stops guesses spread over many addresses (a botnet); the
# address of the caller alone stops one machine sweeping many accounts. The
# per-address limit is high on purpose: anyone can trip it for someone else's
# account, so it is a ceiling on distributed guessing, not the first line.
MAX_FAILED_LOGINS = 5          # per ip + email
MAX_FAILED_PER_EMAIL = 20      # per email, from anywhere
MAX_FAILED_PER_IP = 50         # per ip, across all addresses
LOCKOUT = timedelta(minutes=15)

# Open registration (the default since P5) had no limit at all: one machine
# could open any number of accounts, each with its own 30-day trial. This
# caps new accounts per caller address in a sliding hour. Every attempt
# counts, refused ones too, so the limit also slows probing which addresses
# have accounts. REGISTER_MAX_PER_IP=0 switches it off. The counter lives in
# platform_settings under `login_attempt:` so the daily sweep removes it.
REGISTER_WINDOW = timedelta(hours=1)
REGISTER_TOO_MANY = ("Von dieser Verbindung wurden in der letzten Stunde zu viele Konten angelegt. "
                     "Bitte versuchen Sie es später erneut.")


def _register_max_per_ip() -> int:
    try:
        return max(0, int(os.environ.get("REGISTER_MAX_PER_IP", "5")))
    except ValueError:
        return 5


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=2, max_length=200)
    accepted_terms: bool = False
    accepted_privacy: bool = False
    policy_version: Optional[str] = None
    marketing_opt_in: bool = False
    # A Prospector invite link (/auth?invite=…): links the new account to the
    # business it was sent to.
    invite: Optional[str] = Field(default=None, max_length=100)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    # Same floor as registration. A change-password form that accepts a weaker
    # password than sign-up did is a downgrade path.
    new_password: str = Field(min_length=8)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8)


# The seven the estimator offers, mapped onto the vocabulary
# `pro_profiles.service_categories` has held since the first migration. Every
# one of the seven has a home there already, which is why this step needs no
# new column: the marketplace's word for the trade and the estimator's word for
# it are the same trade.
TRADE_TO_CATEGORY = {
    "maler": "painting", "fliesen": "tiling", "elektrik": "electrical",
    "sanitaer": "plumbing", "garten": "gardening", "reinigung": "home_cleaning",
    "montage": "handyman",
    "boden": "flooring", "fenster": "windows", "dach": "roofing", "heizung": "hvac",
    # On the picker since catalogue Wave D (newbuild). `carpentry` and
    # `moving` were older marketplace words read as Montage while these two
    # trades had no calculator; they now name their own trade.
    "trockenbau": "drywall", "maurer": "masonry", "abriss": "demolition",
    "tischler": "carpentry", "umzug": "moving",
    # On the picker since catalogue Wave E.
    "geruest": "scaffolding", "solar": "solar", "gutachter": "surveying",
    # Work the catalogue has no calculator for. It is a profile entry only:
    # the estimator never offers a trade it cannot price, so quotes for this
    # work are written by hand.
    "sonstiges": "other",
}
ONBOARDING_TRADES = frozenset(TRADE_TO_CATEGORY.values())


class OnboardingIn(BaseModel):
    country: str = Field(default="AT", pattern="^[A-Z]{2}$")
    name: Optional[str] = None
    surname: Optional[str] = None
    # Name, surname and phone are no longer asked during onboarding — the
    # business step carries only what an invoice must show. Kept optional so
    # an older client, or a later profile edit, can still send them.
    phone: Optional[str] = None
    address: str = Field(min_length=2)
    postal_code: str = Field(min_length=2)
    city: str = Field(min_length=2)
    contact_person: str = Field(min_length=2)
    company_name: str = Field(min_length=2)
    # Optional: the form lets a pro finish without the Gewerbeschein, and a
    # required field here turned that into a 422 that left the account stuck
    # in onboarding for good. A missing licence is recorded as 'missing' and
    # can be uploaded later from Settings.
    licence_file_id: Optional[str] = None
    insurance_file_id: Optional[str] = None
    # The Meisterbrief is a different claim from the trade licence — see
    # migration 017. Optional because which trades require it varies.
    meister_file_id: Optional[str] = None
    # Chosen on the first onboarding step, so the account keeps it on any
    # device rather than only in the browser that signed up.
    lang: Optional[str] = Field(default=None, pattern="^(de|en|tr|es)$")
    # Where the business actually is. Optional because a pro can decline the
    # browser's location prompt and still finish signing up — the address they
    # typed is enough to resolve a town from later.
    service_center_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    service_center_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    # The trades the pro works in, chosen on the third step. Stored in the
    # column that already exists for this — `pro_profiles.service_categories`,
    # which the settings page has always read and written — rather than in a
    # new one. Optional so a client that predates the step still finishes.
    trades: Optional[list[str]] = None
    # The business's own website (migration 102). Asked only when the invite
    # pre-filled one; optional like the phone.
    website: Optional[str] = Field(default=None, max_length=500)
    # The pre-filled fields (migration 102) the business confirmed one by
    # one. A field sent back unchanged without its confirmation is recorded
    # as "unconfirmed", not as accepted.
    prefill_confirmed: Optional[list[str]] = Field(default=None, max_length=20)
    turnstile_token: Optional[str] = None
    # The tax-status step (migration 097). The form requires the answer;
    # the API keeps it optional, like the documents above, so an older
    # client still finishes. Unanswered stays unconfirmed, and the Heute
    # checklist asks again until it is answered in Settings.
    is_kleinunternehmer: Optional[bool] = None
    vat_id: Optional[str] = Field(default=None, max_length=40)
    tax_number: Optional[str] = Field(default=None, max_length=40)
    bank_iban: Optional[str] = Field(default=None, max_length=50)

    @field_validator("vat_id")
    @classmethod
    def _vat_id(cls, v: Optional[str]) -> Optional[str]:
        return clean_vat_id(v) or None

    @field_validator("website")
    @classmethod
    def _website(cls, v: Optional[str]) -> Optional[str]:
        return clean_website(v) or None

    @field_validator("tax_number")
    @classmethod
    def _tax_number(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip()[:40] or None

    @field_validator("bank_iban")
    @classmethod
    def _iban(cls, v: Optional[str]) -> Optional[str]:
        """Optional, but never a wrong one: an IBAN that fails the check
        draws a payment QR that scans to nothing (services/epc_qr)."""
        clean = normalize_iban(v or "")
        if not clean:
            return None
        if not is_valid_iban(clean):
            raise PydanticCustomError(
                "iban_format",
                "Die IBAN ist nicht gültig. Bitte prüfen oder leer lassen. "
                "(The IBAN is not valid.)")
        return clean


async def _record_consent(user_id: str, kind: str, data: dict, request: Request) -> None:
    """Audit-grade consent record. Separate from the user row on purpose:
    consent is a point-in-time fact and must survive later profile edits."""
    await pg.execute(
        """
        insert into audit_log (user_id, entity, entity_id, action, detail, ip)
        values ($1, 'consent', $1, $2, $3::jsonb, $4)
        """,
        user_id, kind,
        __import__("json").dumps(data, default=str),
        request.client.host if request.client else None)


def registration_mode() -> str:
    """'open' (the default) or 'invite', from REGISTRATION_MODE.

    Read per request, so a changed setting needs no code path of its own.
    Unset or empty is 'open' (the owner's decision for the trial, go-live
    package P5); 'open' is 'open'; anything else is 'invite', so a misspelt
    value closes the door rather than opening it.
    """
    raw = (os.environ.get("REGISTRATION_MODE") or "").strip().lower()
    return "open" if raw in ("", "open") else "invite"


INVITE_REQUIRED = ("Die Registrierung ist nur mit einer Einladung möglich. "
                   "(Registration is by invitation only.)")
INVITE_INVALID = ("Diese Einladung ist nicht mehr gültig. "
                  "(This invitation is no longer valid.)")

# Claims the invite in the same transaction that creates the account, and
# only while it is still unused, unexpired and not objected to. Two sign-ups
# racing with one token: the second finds no row and its account is rolled
# back. prospect_sales.handover (through link) then clears the hash, so the
# token is spent.
_CLAIM = ("select id::text from prospects where invite_hash = $1 "
          "and invite_expires_at > now() and user_id is null "
          "and not coalesce(do_not_contact, false) for update")


@router.get("/registration")
async def registration_info():
    """Whether the sign-up form is open to anyone or needs an invite link.
    Public: the sign-in page reads it before anyone is logged in."""
    return {"mode": registration_mode()}


@router.post("/register", status_code=201)
async def register(data: RegisterIn, response: Response, request: Request):
    email = data.email.lower().strip()

    # GDPR consent gate — both must be affirmative, and the record is kept.
    if not (data.accepted_terms and data.accepted_privacy):
        raise HTTPException(
            400, "You must accept the Terms of Service and Privacy Policy to create an account.")

    if await _register_throttled(_client_ip(request) if request is not None else None):
        raise HTTPException(429, REGISTER_TOO_MANY)

    # Invite-only (B10): the token is checked before anything is written and
    # before the address is looked up, so a caller without an invite learns
    # nothing about which addresses have accounts. There is no exemption for
    # the admin addresses: they are public knowledge (the owner's is in
    # auth.py), so an exemption let anyone who knew one that had no account
    # yet open it, and DEPLOY.md then tells the owner to mark exactly that
    # address verified, which makes it an admin. The owner's first account
    # is opened with REGISTRATION_MODE=open or with an invite (DEPLOY.md).
    invite = (data.invite or "").strip()
    invite_only = registration_mode() == "invite"
    if invite_only:
        if not invite:
            raise HTTPException(403, INVITE_REQUIRED)
        target = await prospect_sales.invite_target(pg, invite)
        if not target or target["user_id"] or target["do_not_contact"]:
            raise HTTPException(403, INVITE_INVALID)

    # Hashed before asking whether the address is taken, so both answers cost
    # one bcrypt round. The refusal itself still differs from a success —
    # see DEPLOY.md, "Account enumeration", for the open decision.
    password_hash = hash_password(data.password)
    if await pg.fetchval("select 1 from users where email = $1", email):
        raise HTTPException(400, "Email already registered")

    policy_version = data.policy_version or "1.0"
    async with pg.transaction() as con:
        row = await con.fetchrow(
            """
            insert into users (email, password_hash, name, role,
                               notif_email_marketing, policy_version_accepted, policy_accepted_at)
            values ($1, $2, $3, 'tradesperson', $4, $5, now())
            returning id::text as id, email, name, role
            """,
            email, password_hash, data.name.strip(),
            bool(data.marketing_opt_in), policy_version)
        if invite_only:
            pid = await con.fetchval(_CLAIM, prospect_sales.token_hash(invite))
            if not pid:
                # Spent between the check above and now. Raising rolls the
                # new account back with the transaction.
                raise HTTPException(403, INVITE_INVALID)
            await prospect_sales.handover(con, pid, row["id"], email)

    await _record_consent(row["id"], "registration", {
        # The AVV is part of the AGB and is accepted with them (AGB § 6).
        "accepted_terms": True, "accepted_privacy": True, "accepted_dpa": True,
        "marketing_emails": bool(data.marketing_opt_in),
        "policy_version": policy_version,
        "user_agent": request.headers.get("user-agent", ""),
    }, request)

    # Open registration: the invite is a bonus that links the prospect
    # exactly as in invite mode. An invalid, used or expired one does not
    # stop the sign-up: the account is opened without the link, and the
    # answer says so (`invite_status`), so the page can show a short note.
    invite_status = None
    if invite_only:
        invite_status = "linked"
    elif invite:
        try:
            linked = await prospect_sales.claim_invite(pg, invite, row["id"], email)
        except Exception:  # noqa: BLE001 — the account exists either way
            logger.exception("invite claim failed for user %s", row["id"])
            linked = False
        invite_status = "linked" if linked else "invalid"

    # The confirmation link (migration 100). Never allowed to stop the
    # sign-up: without it the account works, only enquiry mails with
    # personal data and the website widget wait for the confirmation.
    try:
        await email_verification.send_link(
            user_id=row["id"], email=email, name=row["name"],
            base_url=email_verification.base_url(request),
            ip=_client_ip(request), enforce_limit=False)
    except Exception:  # noqa: BLE001
        logger.exception("verification mail after sign-up failed for user %s", row["id"])

    start_session(response, row["id"], email)
    out = await load_user(row["id"])
    if out is not None and invite_status:
        out["invite_status"] = invite_status
    return out


class VerifyEmailIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


VERIFY_INVALID = ("Dieser Bestätigungslink ist abgelaufen oder wurde bereits verwendet. "
                  "Sie können in der App eine neue Bestätigungs-Mail anfordern.")
RESEND_TOO_MANY = ("Es wurden gerade mehrere Bestätigungs-Mails gesendet. Bitte sehen Sie auch "
                   "im Spam-Ordner nach und versuchen Sie es später erneut.")


VERIFY_NEEDS_SESSION = ("Bitte melden Sie sich mit dem Konto an, zu dem diese E-Mail-Adresse gehört, "
                        "und öffnen Sie den Link dann erneut.")


@router.post("/verify-email")
async def verify_email(data: VerifyEmailIn, request: Request):
    """Redeem the link from the confirmation mail. Public: the link is
    opened from a mailbox, often on another device than the session.
    Single use and expiring (services/email_verification.redeem). A link
    opened again for an account that is confirmed answers
    `{verified: true, already: true}`. A link for an ADMIN_EMAILS address
    needs a session of that account (403 `needs_session`, nothing spent)."""
    session = await get_current_user_optional(request)
    try:
        user = await email_verification.redeem(
            data.token.strip(), session_user_id=str(session["id"]) if session else None)
    except email_verification.NeedsSession:
        raise HTTPException(403, detail={"message": VERIFY_NEEDS_SESSION,
                                         "code": "needs_session"}) from None
    if not user:
        raise HTTPException(400, VERIFY_INVALID)
    return {"verified": True, "already": True} if user.get("already") else {"verified": True}


@router.post("/resend-verification")
async def resend_verification(request: Request, user: dict = Depends(get_current_user)):
    """"Bestätigungs-Mail erneut senden". At most
    email_verification.MAX_PER_HOUR an hour (and MAX_PER_DAY a day) per
    account; the caller is signed in, so saying so reveals nothing."""
    if not email_verification.needs_verification(user):
        return {"sent": False, "already_verified": True}
    try:
        status = await email_verification.send_link(
            user_id=user["id"], email=user["email"], name=user.get("name"),
            base_url=email_verification.base_url(request), ip=_client_ip(request))
    except email_verification.TooMany:
        raise HTTPException(429, RESEND_TOO_MANY) from None
    return {"sent": status == mailer.SENT, "already_verified": False,
            "mailer": status}


async def _register_throttled(ip: Optional[str]) -> bool:
    """Count this sign-up attempt for the caller's address; True when over the limit.

    Without a usable address (local runs and tests, where the caller is not
    an IP) there is nothing to count by, except on Vercel, where the address
    is always forwarded: there an unparseable one is counted as one shared
    'unknown' caller rather than let through.
    """
    limit = _register_max_per_ip()
    if not limit:
        return False
    if ip is None:
        if not os.environ.get("VERCEL"):
            return False
        ip = "unknown"
    count = await pg.fetchval(
        """
        insert into platform_settings (key, value)
        values ($1, jsonb_build_object('count', 1, 'last', now()::text))
        on conflict (key) do update
          set value = jsonb_build_object(
                'count', case
                    when (platform_settings.value->>'last')::timestamptz < now() - $2::interval then 1
                    else coalesce((platform_settings.value->>'count')::int, 0) + 1 end,
                'last', now()::text),
              updated_at = now()
        returning (value->>'count')::int
        """,
        f"login_attempt:register:{ip}", REGISTER_WINDOW)
    return int(count or 0) > limit


def _throttle_keys(ip: Optional[str], email: str) -> list[tuple[str, int]]:
    """(platform_settings key, limit) for each counter a failure feeds.

    All start with `login_attempt:` so the daily sweep
    (repositories.privacy.sweep_security_traces) removes them, and the pair
    and the per-address key both end in `:{email}` so a password reset or an
    account deletion clears them with one pattern.
    """
    ip = ip or "unknown"
    return [(f"login_attempt:{ip}:{email}", MAX_FAILED_LOGINS),
            (f"login_attempt:email:{email}", MAX_FAILED_PER_EMAIL),
            (f"login_attempt:ip:{ip}", MAX_FAILED_PER_IP)]


async def _is_locked_out(keys: list[tuple[str, int]]) -> bool:
    """True while any of the counters is at its limit inside the window."""
    rows = await pg.fetch(
        "select key, (value->>'count')::int as count, "
        "       (value->>'last')::timestamptz as last "
        "  from platform_settings where key = any($1::text[])",
        [k for k, _ in keys])
    limits = dict(keys)
    now = datetime.now(timezone.utc)
    return any(int(r["count"] or 0) >= limits[r["key"]]
               and r["last"] is not None and now - r["last"] < LOCKOUT
               for r in rows)


async def _record_failure(keys: list[tuple[str, int]]) -> None:
    # A failure after a quiet window starts the count again. Without that a
    # typo a month ago and four today locked the account on the fifth.
    now = datetime.now(timezone.utc).isoformat()
    for key, _limit in keys:
        await pg.execute(
            """
            insert into platform_settings (key, value)
            values ($1, jsonb_build_object('count', 1, 'last', $2::text))
            on conflict (key) do update
              set value = jsonb_build_object(
                    'count', case
                        when (platform_settings.value->>'last')::timestamptz
                             < $2::timestamptz - $3::interval then 1
                        else coalesce((platform_settings.value->>'count')::int, 0) + 1 end,
                    'last', $2::text),
                  updated_at = now()
            """,
            key, now, LOCKOUT)


@router.post("/login")
async def login(data: LoginIn, response: Response, request: Request):
    email = data.email.lower().strip()
    keys = _throttle_keys(_client_ip(request), email)

    if await _is_locked_out(keys):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")

    row = await pg.fetchrow(
        "select id::text as id, email, password_hash, banned, token_version, role::text as role from users "
        "where email = $1 and deleted_at is null", email)

    # verify_password runs a full bcrypt check even without a row, so an
    # unknown address costs what a wrong password costs.
    if not verify_password(data.password, (row["password_hash"] if row else "") or "") or not row:
        await _record_failure(keys)
        raise HTTPException(401, "Invalid email or password")

    if row["banned"]:
        raise HTTPException(403, "This account has been suspended.")

    # The owner got in: their pair and address counters go. The per-ip
    # counter stays — a valid login of one's own must not reset a sweep.
    await pg.execute("delete from platform_settings where key = any($1::text[])",
                     [k for k, _ in keys[:2]])

    # An admin with two-factor (migration 106): the password was right, but
    # there is no session yet. The answer carries a short-lived ticket for
    # the second step, POST /api/auth/mfa/login with the code
    # (routes/mfa_routes.py), which starts the session.
    from services import admin_mfa
    if await admin_mfa.enabled(row["id"]):
        from routes.mfa_routes import pending_ticket
        return {"mfa_required": True, "mfa_token": pending_ticket(row["id"], row["token_version"])}

    # An employee whose access has ended (services/staff_access): said only
    # now, after the right password.
    member = None
    if row["role"] == staff_access.STAFF_ROLE:
        member = await staff_access.member_of(row["id"])
        if not member:
            raise HTTPException(403, staff_access.ENDED)

    # For the admin user list. Never allowed to stop a sign-in (migration 074
    # may not be applied yet).
    try:
        await pg.execute("update users set last_login_at = now() where id = $1::uuid", row["id"])
    except Exception:  # noqa: BLE001
        logger.warning("last_login_at not recorded (migration 074 applied?)")
    start_session(response, row["id"], row["email"], row["token_version"])

    user = await load_user(row["id"])
    if user and user.get("role") == "tradesperson":
        user["plan_tier"] = await pg.fetchval(
            "select plan_tier from pro_profiles where user_id = $1::uuid", row["id"]) or "standard"
    if user:
        user["is_admin"] = is_admin(user)
        if member:
            user["staff"] = member
    return user


# One hour. Long enough to find the mail, short enough to bound the window in
# which a forwarded link is still a working credential.
RESET_TTL = timedelta(hours=1)
# Per address, per hour. Enough for someone who mistypes their email twice,
# few enough that this cannot be used to mailbomb a customer.
MAX_RESETS_PER_HOUR = 5


def _hash_token(token: str) -> str:
    """SHA-256, because what is stored must not be usable.

    A reset token is a bearer credential: whoever holds it becomes the
    account. Storing it in the clear would mean any read of the table — a
    leaked backup, an over-broad support query — hands over every account
    with an outstanding reset. bcrypt is the wrong tool here: the value is
    128 bits of `secrets` output, not a guessable human password, so there is
    nothing for a slow hash to buy, and the redemption path has to look it up
    by exact value.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@router.post("/forgot-password")
async def forgot_password(data: ForgotPasswordIn, request: Request):
    """Start a reset. Always answers the same way.

    Deliberately identical whether or not the address has an account: any
    difference — a different message, a different status, a measurably
    different response time — turns this endpoint into a way to find out who
    is registered, and the addresses here belong to tradespeople whose
    business email is their livelihood.

    So it never says whether it found anything. The only observable
    difference is that an email arrives, and only the owner of the mailbox
    can observe that.
    """
    email = data.email.lower().strip()
    ip = _client_ip(request)
    same = {"sent": True,
            "note": "Falls ein Konto mit dieser Adresse besteht, ist eine "
                    "E-Mail unterwegs."}

    row = await pg.fetchrow(
        "select id::text as id, email, name from users "
        "where email = $1 and deleted_at is null", email)
    if not row:
        return same

    recent = await pg.fetchval(
        "select count(*) from password_reset_tokens "
        "where user_id = $1::uuid and created_at > now() - interval '1 hour'",
        row["id"])
    if int(recent or 0) >= MAX_RESETS_PER_HOUR:
        # Still the same answer. Telling the caller they have been throttled
        # would confirm the address exists.
        logger.warning("password reset throttled for user %s", row["id"])
        return same

    token = secrets.token_urlsafe(32)
    await pg.execute(
        """
        insert into password_reset_tokens
               (user_id, token_hash, expires_at, requested_ip, user_agent)
        values ($1::uuid, $2, now() + $3, $4::inet, $5)
        """,
        # A timedelta, not a string: asyncpg encodes it straight to `interval`
        # and rejects the text form outright.
        row["id"], _hash_token(token), RESET_TTL,
        ip, (request.headers.get("user-agent") or "")[:400])

    base = (os.environ.get("FRONTEND_URL")
            or str(request.base_url).rstrip("/"))
    link = f"{base}/reset-password?token={token}"
    delivered = await mailer.send(
        to=row["email"],
        subject="Passwort zurücksetzen",
        text=(f"{mailer.greeting(row['name'])}\n\n"
              f"mit diesem Link setzen Sie Ihr Passwort neu:\n\n{link}\n\n"
              f"Der Link gilt eine Stunde und kann nur einmal verwendet "
              f"werden. Wenn Sie das nicht angefordert haben, ignorieren Sie "
              f"diese E-Mail — Ihr Passwort bleibt unverändert.\n"))
    if not delivered:
        # Never the link or the token: a log line is read by everyone with
        # access to the Vercel dashboard and kept by every log drain, and a
        # reset link in it is the account. Without a working mailer a reset
        # cannot be completed — configure Resend (DEPLOY.md, "Email").
        logger.error("password reset mail for user %s could not be sent "
                     "(mailer configured: %s)", row["id"], mailer.configured())
    return same


@router.post("/reset-password")
async def reset_password(data: ResetPasswordIn, response: Response):
    """Redeem a token and set a new password.

    Single use and time limited, both checked in the same statement that
    marks it used — so two requests racing with the same token cannot both
    succeed. Every other outstanding token for the account is invalidated
    too: if the reset was prompted by a compromise, leaving a second live
    link would defeat the point.
    """
    row = await pg.fetchrow(
        """
        update password_reset_tokens
           set used_at = now()
         where token_hash = $1
           and used_at is null
           and expires_at > now()
        returning user_id::text as user_id
        """, _hash_token(data.token))
    if not row:
        raise HTTPException(400, "Dieser Link ist abgelaufen oder wurde bereits verwendet.")

    async with pg.transaction() as con:
        # The version bump signs out every existing session: a reset is
        # often the answer to "someone else is in my account".
        user = await con.fetchrow(
            "update users set password_hash = $2, token_version = token_version + 1, "
            "updated_at = now() "
            "where id = $1::uuid and deleted_at is null "
            "returning id::text as id, email, token_version, role::text as role",
            row["user_id"], hash_password(data.new_password))
        if not user:
            raise HTTPException(400, "Dieses Konto besteht nicht mehr.")
        await con.execute(
            "update password_reset_tokens set used_at = now() "
            "where user_id = $1::uuid and used_at is null", row["user_id"])

    # The failed-login counter is keyed on ip+email and would otherwise keep
    # someone locked out of the password they have just legitimately set.
    await pg.execute(
        "delete from platform_settings where key like $1",
        f"login_attempt:%:{user['email']}")

    # A new password does not replace the second factor: an admin with
    # two-factor signs in again, with the code (no session from the link).
    from services import admin_mfa
    if await admin_mfa.enabled(user["id"]):
        return {"reset": True, "email": user["email"], "mfa_required": True}

    # An employee whose access has ended gets a new password but no session.
    if user["role"] == staff_access.STAFF_ROLE and not await staff_access.member_of(user["id"]):
        return {"reset": True, "email": user["email"]}

    start_session(response, user["id"], user["email"], user["token_version"])
    return {"reset": True, "email": user["email"]}


@router.post("/change-password")
async def change_password(data: ChangePasswordIn, response: Response,
                          request: Request,
                          user: dict = Depends(get_current_user)):
    """Change your own password.

    There was no way to do this, and no way to reset a forgotten one either:
    no endpoint, no token, nothing in the UI. So a password could never be
    rotated after a leak, and anyone who forgot theirs was permanently locked
    out of their own business — its invoices, its tax year, its customers.

    Requires the current password even though the session already proves who
    you are: a session can be a borrowed laptop, and re-authenticating is what
    stops a walk-up from taking the account. Throttled on the same ip+email
    counter as login, because an endpoint that verifies a password is an
    endpoint that can be used to guess one.
    """
    email = (user.get("email") or "").lower().strip()
    keys = _throttle_keys(_client_ip(request), email)

    if await _is_locked_out(keys):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")

    row = await pg.fetchrow(
        "select id::text as id, password_hash from users "
        "where id = $1::uuid and deleted_at is null", user["id"])
    if not row or not verify_password(data.current_password, row["password_hash"] or ""):
        await _record_failure(keys)
        raise HTTPException(401, "The current password is not correct.")

    if data.new_password == data.current_password:
        raise HTTPException(400, "The new password must differ from the current one.")

    # Bumping the version ends every other session — the reason to change a
    # password is usually that someone else may know it. This device gets
    # fresh cookies at the new version and stays signed in.
    tv = await pg.fetchval(
        "update users set password_hash = $2, token_version = token_version + 1, "
        "updated_at = now() where id = $1::uuid returning token_version",
        row["id"], hash_password(data.new_password))
    await pg.execute("delete from platform_settings where key = any($1::text[])",
                     [k for k, _ in keys[:2]])

    # This device keeps whatever second-factor confirmation it had.
    start_session(response, row["id"], email, tv,
                  mfa=bool(getattr(request.state, "session_mfa", False)))
    return {"changed": True, "other_sessions_ended": True,
            "note": "Alle anderen Geräte wurden abgemeldet."}


@router.post("/logout")
async def logout(response: Response):
    clear_auth_cookies(response)
    return {"message": "Logged out"}


@router.post("/logout-all")
async def logout_all(response: Response, user: dict = Depends(get_current_user)):
    """End every session of this account, this one included.

    For the lost phone or the shared computer: a JWT cannot be recalled, but
    one minted at an older token_version is no longer accepted anywhere.
    """
    await pg.execute(
        "update users set token_version = token_version + 1, updated_at = now() "
        "where id = $1::uuid", user["id"])
    clear_auth_cookies(response)
    return {"message": "Logged out everywhere"}


@router.get("/me")
async def me(user: dict = Depends(get_current_user)):
    if user.get("role") == "tradesperson":
        user["plan_tier"] = await pg.fetchval(
            "select plan_tier from pro_profiles where user_id = $1::uuid", user["id"]) or "standard"
    user["is_admin"] = is_admin(user)
    return user


class LanguageIn(BaseModel):
    lang: str = Field(pattern="^(de|en|tr|es)$")


@router.patch("/language")
async def set_language(data: LanguageIn, user: dict = Depends(get_current_user)):
    """The caller's own language, so another device shows it too. Of the own
    account an employee can change this and the password, nothing else."""
    await pg.execute("update users set lang = $2, updated_at = now() where id = $1::uuid",
                     user["id"], data.lang)
    return {"lang": data.lang}


@router.post("/refresh")
async def refresh(request: Request, response: Response):
    token = request.cookies.get("refresh_token")
    if not token:
        raise HTTPException(401, "No refresh token")
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Refresh token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid refresh token")
    if payload.get("type") != "refresh":
        raise HTTPException(401, "Invalid token type")

    user, tv = await load_user_and_version(payload.get("sub", ""))
    if not user:
        raise HTTPException(401, "User not found")
    if int(payload.get("tv") or 0) != tv:
        raise HTTPException(401, "Session ended")
    if user.get("banned"):
        raise HTTPException(403, "This account has been suspended.")
    if user.get("role") == staff_access.STAFF_ROLE and not await staff_access.member_of(user["id"]):
        raise HTTPException(401, staff_access.ENDED)
    # A token from before auth_time existed starts its clock now: still
    # bounded, without signing everyone out on the day this ships.
    auth_time = payload.get("auth_time")
    if session_expired(auth_time):
        raise HTTPException(401, "Session expired")
    # Rotate both: a refresh token that outlives its use is a stolen session
    # with a seven-day lifetime. auth_time is carried over, not renewed, and
    # so is the second-factor mark (`mfa`, services/admin_mfa).
    start_session(response, user["id"], user["email"], tv, auth_time,
                  mfa=bool(payload.get("mfa")))
    return {"message": "Token refreshed"}


@router.get("/handover")
async def my_handover(user: dict = Depends(get_current_user)):
    """The pre-fill for the onboarding of an account opened through a
    Prospector invite (migration 102): only the caller's own, and only plain
    business data (prospect_sales.PREFILL_FIELDS). `trades` are the catalogue
    trades taken from the prospect: chosen again at onboarding, they wait for
    the admin's confirmation. Null for every other account, and before
    migration 102; any other failure is a 500, so the page can say so and not
    pretend there was no invite."""
    if not await prospect_sales.ready(pg):
        return {"handover": None}
    h = await prospect_sales.handover_for(pg, user["id"])
    if not h:
        return {"handover": None}
    return {"handover": {
        "prefill": h["prefill"] or {},
        "trades": h["trades"],
        "categories": [TRADE_TO_CATEGORY[t] for t in h["trades"] if t in TRADE_TO_CATEGORY],
        "confirmed": h.get("confirmed_at") is not None,
    }}


async def _apply_handover(con, user_id: str, pro_id, data: "OnboardingIn",
                          chosen: list[str], licence_ref: Optional[str]) -> tuple[Optional[list[str]], list[str]]:
    """The onboarding of an account opened through an invite (migration 102):
    records what the business did with each pre-filled field and keeps the
    trades taken from the prospect off until the admin confirms them, as a
    trade_change_requests row (source 'invite') in the existing approval
    flow. Returns the trades to switch on now (None when nothing differs
    from an ordinary onboarding) and the trades left waiting."""
    if not await prospect_sales.ready(con):
        return None, []
    h = await con.fetchrow(
        "select id, prospect_id::text as prospect_id, prefill, trades from account_handovers "
        "where user_id = $1::uuid and confirmed_at is null for update", user_id)
    if not h:
        return None, []
    prefill = h["prefill"] if isinstance(h["prefill"], dict) else json.loads(h["prefill"] or "{}")
    own, pending = prospect_sales.split_trades(chosen, h["trades"] or [])
    result = prospect_sales.prefill_result(prefill, {
        "company_name": data.company_name, "address": data.address, "postal_code": data.postal_code,
        "city": data.city, "country": data.country, "phone": data.phone, "website": data.website},
        data.prefill_confirmed)
    result["trades"] = {"offered": list(h["trades"] or []), "pending": pending, "own": own}
    await con.execute(
        "update account_handovers set result = $2::jsonb, confirmed_at = now() where id = $1",
        h["id"], json.dumps(result))
    if pending:
        await prospect_sales.request_invite_trades(con, pro_id, own, pending, licence_ref)
    if h["prospect_id"]:
        fields = [k for k in prospect_sales.PREFILL_FIELDS if k in result]
        kept = sum(1 for k in fields if result[k] == "accepted")
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body) "
            "values ($1::uuid, 'status', 'onboarding_done', $2)", h["prospect_id"],
            f"Onboarding finished: {kept} of {len(fields)} pre-filled fields confirmed as offered"
            + (f"; trade waiting for the admin: {', '.join(pending)}" if pending else ""))
    return (own if pending else None), pending


@router.post("/onboarding")
async def onboarding(data: OnboardingIn, request: Request,
                     user: dict = Depends(get_current_user)):
    if user.get("onboarding_complete"):
        raise HTTPException(400, "Onboarding already complete")

    # No challenge here any more — the step was removed from onboarding.
    #
    # Worth knowing: this was the only bot protection anywhere on the signup
    # path. /auth/register has no challenge; it is rate limited per caller
    # address (REGISTER_MAX_PER_IP, default 5 an hour). In open mode, the
    # default since go-live package P5, an account can still be created and
    # activated unattended; what it can do is bounded by the trial's limits
    # (services/plans.py), and the admin plan list flags a business that
    # looks like one that already had a trial.

    licence_file_id = (data.licence_file_id or "").strip() or None

    # A document ref is shown to the admin as a signed URL, so it must be a
    # file this account uploaded. The documents step uploads under a bare
    # profile row that /api/uploads creates for a pro still in onboarding
    # (upload_routes._ensure_onboarding_profile), so the prefix check below
    # holds; with no row at all nothing can have been uploaded, and a ref
    # sent then is someone else's. Dropped rather than refused: a 4xx here
    # is what once left accounts stuck in onboarding, and the documents can
    # be added from Settings.
    existing_pro = await pg.fetchval(
        "select id::text from pro_profiles where user_id = $1::uuid", user["id"])

    def _own_ref(ref):
        ref = (ref or "").strip() or None
        return ref if ref and existing_pro and ownership.storage_ref_owned(
            existing_pro, ref, ("documents",)) else None

    licence_file_id = _own_ref(licence_file_id)
    data.insurance_file_id = _own_ref(data.insurance_file_id)
    data.meister_file_id = _own_ref(data.meister_file_id)

    full_name = " ".join(filter(None, [(data.name or "").strip(),
                                       (data.surname or "").strip()])) or user.get("name", "")

    async with pg.transaction() as con:
        await con.execute(
            """
            update users set country=$2, name=$3, given_name=$4, family_name=$5,
              phone=$6, address=$7, postal_code=$8, city=$9, onboarding_complete=true,
              lang = coalesce($10, lang)
            where id::text = $1
            """,
            user["id"], data.country, full_name,
            (data.name or "").strip() or None, (data.surname or "").strip() or None,
            (data.phone or "").strip() or None, data.address.strip(),
            data.postal_code.strip(), data.city.strip(), data.lang)

        # The business address goes onto the profile as well as the user.
        # It was only ever written to `users`, so every pro finished onboarding
        # with an empty business_city — and anything reading the profile for a
        # location (the forecast, the service radius) found nothing, despite
        # the pro having typed the address two steps earlier.
        await con.execute(
            """
            insert into pro_profiles (user_id, business_name, contact_person,
                                      licence_file_id, licence_status,
                                      insurance_file_id, insurance_status,
                                      invoice_country, business_country,
                                      business_address, business_postal_code,
                                      business_city,
                                      service_center_lat, service_center_lng,
                                      meister_file_id, meister_status,
                                      service_categories)
            values ($1::uuid, $2, $3, $4, $16, $5, $6, $7, $7,
                    $8, $9, $10, $11, $12, $13, $14, $15)
            on conflict (user_id) do update
              set business_name = excluded.business_name,
                  contact_person = excluded.contact_person,
                  -- Finishing without a licence must not wipe one that is
                  -- already on file (an import, or an upload from Settings).
                  licence_file_id = coalesce(excluded.licence_file_id,
                                             pro_profiles.licence_file_id),
                  licence_status = case
                    when excluded.licence_file_id is null
                         and pro_profiles.licence_file_id is not null
                      then pro_profiles.licence_status
                    else excluded.licence_status end,
                  insurance_file_id = excluded.insurance_file_id,
                  insurance_status = excluded.insurance_status,
                  -- The country picked on the "where" step is what the VAT
                  -- rate is read from. On the conflict path it was left
                  -- behind, so a profile row that existed before onboarding
                  -- (an import, say) kept whatever country it came with and
                  -- a German pro was invoiced at 20 %.
                  invoice_country = excluded.invoice_country,
                  business_country = excluded.business_country,
                  business_address = excluded.business_address,
                  business_postal_code = excluded.business_postal_code,
                  business_city = excluded.business_city,
                  service_center_lat = coalesce(excluded.service_center_lat,
                                                pro_profiles.service_center_lat),
                  service_center_lng = coalesce(excluded.service_center_lng,
                                                pro_profiles.service_center_lng),
                  meister_file_id = excluded.meister_file_id,
                  meister_status = excluded.meister_status,
                  -- Never emptied by a client that does not send the field:
                  -- an older app finishing onboarding must not wipe a choice
                  -- the pro made in Settings.
                  service_categories = case
                    when array_length(excluded.service_categories, 1) is null
                      then pro_profiles.service_categories
                    else excluded.service_categories end
            """,
            user["id"], data.company_name.strip(), data.contact_person.strip(),
            licence_file_id, data.insurance_file_id,
            "pending" if data.insurance_file_id else "missing", data.country,
            data.address.strip(), data.postal_code.strip(), data.city.strip(),
            data.service_center_lat, data.service_center_lng,
            data.meister_file_id,
            "pending" if data.meister_file_id else "missing",
            # Only the trades the estimator knows about. A client is not
            # trusted to name a category the catalogue has never heard of.
            [t for t in (data.trades or []) if t in ONBOARDING_TRADES],
            "pending" if licence_file_id else "missing")

        # The trade lock (migration 091): the trades chosen here are the
        # catalogues the business sees. Set once — a profile whose trades are
        # already set keeps them, and its categories may not claim others
        # (a change is a request with the Gewerbeschein).
        prof = await con.fetchrow(
            "select id, enabled_trades, service_categories from pro_profiles "
            "where user_id = $1::uuid", user["id"])
        # The tax-status step (migration 097). An answer, given or not, is
        # recorded with its time; a UID, Steuernummer or IBAN that is not
        # sent leaves one already on file (an import, Settings) alone.
        await con.execute(
            """
            update pro_profiles
               set is_kleinunternehmer = coalesce($2::boolean, is_kleinunternehmer),
                   tax_status_confirmed_at = case when $2::boolean is null
                                                  then tax_status_confirmed_at else now() end,
                   vat_id = coalesce($3, vat_id),
                   tax_number = coalesce($4, tax_number),
                   bank_iban = coalesce($5, bank_iban)
             where id = $1
            """,
            prof["id"], data.is_kleinunternehmer, data.vat_id, data.tax_number,
            data.bank_iban)

        # The website (migration 102): only written when sent, so an older
        # client never empties one already on file.
        if data.website and await prospect_sales.ready(con):
            await con.execute("update pro_profiles set website = $2 where id = $1",
                              prof["id"], data.website)

        # An account opened through an invite: the trades taken from the
        # prospect wait for the admin (trade_change_requests, source
        # 'invite'); only the business's own choice is switched on now.
        # A profile whose trades are already set keeps them: then nothing is
        # taken from the prospect at all.
        invited, waiting = await _apply_handover(
            con, user["id"], prof["id"], data,
            trades.chosen(prof["service_categories"]) if prof["enabled_trades"] is None else [],
            licence_file_id)
        if invited is not None:
            await con.execute(
                "update pro_profiles set enabled_trades = $2, service_categories = $3 where id = $1",
                prof["id"], invited, trades.categories_for(invited, prof["service_categories"]))
        elif prof["enabled_trades"] is None:
            first = trades.chosen(prof["service_categories"])
            if first:
                await con.execute(
                    "update pro_profiles set enabled_trades = $2 where id = $1",
                    prof["id"], first)
        else:
            fixed = trades.categories_for(trades.effective(prof["enabled_trades"]),
                                          prof["service_categories"])
            if fixed != list(prof["service_categories"] or []):
                await con.execute(
                    "update pro_profiles set service_categories = $2 where id = $1",
                    prof["id"], fixed)

        # A website registered for the Prospector business this account was
        # linked to (migration 103) now names the business profile.
        await customer_sites.adopt_for_user(con, user["id"])

    if waiting:
        await prospect_sales.notify_invite_trade(pg, user["id"], waiting)
    return await load_user(user["id"])
