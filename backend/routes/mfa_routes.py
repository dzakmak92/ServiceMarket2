"""Two-factor login for admin accounts (services/admin_mfa, migration 106).

    GET    /api/auth/mfa/status            what the settings screen shows
    POST   /api/auth/mfa/setup             a new secret, its otpauth URI and QR code
    POST   /api/auth/mfa/enable            {code}: switch on; answers the ten recovery codes, once
    POST   /api/auth/mfa/disable           {password, code}: switch off
    POST   /api/auth/mfa/recovery-codes    {code}: a new set of ten; the old ones stop working
    POST   /api/auth/mfa/login             {mfa_token, code}: the second step of the login
    POST   /api/auth/mfa/verify            {code}: confirm a signed-in session (step-up)

Set-up and step-up are for admins only and need just a signed-in session,
not require_admin: with ADMIN_MFA_REQUIRED=1 the admin routes refuse an
admin without two-factor, and these are how one gets it. Status, switching
off and new recovery codes also answer an account that has two-factor on but
no longer counts as admin (taken off ADMIN_EMAILS, say): its login still asks
for the code, so it must be able to manage it.

Every code check counts toward a lockout like a wrong password: five codes
for one account in 15 minutes (or 50 from one address) and the next answer
is 429 for the rest of the window. The attempt is counted before the code is
looked at, in one statement that returns the new count, so requests sent in
parallel cannot all pass the check before any failure is stored; a right
code clears the account's count. The login ticket works once.

Switching on, switching off, new recovery codes and a login with a recovery
code each write an admin_audit row (services/admin_audit).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from auth import (JWT_ALGORITHM, get_current_user, get_jwt_secret, is_admin,
                  load_user, load_user_and_version, start_session, verify_password)
from db import pg
from routes.auth_routes import (LOCKOUT, _client_ip, _is_locked_out, _record_failure,
                                _throttle_keys)
from services import admin_audit, admin_mfa, totp

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/mfa", tags=["auth"])

PENDING_TTL = timedelta(minutes=5)
MAX_FAILED_CODES = 5        # per account
MAX_FAILED_CODES_IP = 50    # per caller address

TOO_MANY = "Zu viele falsche Codes. Bitte versuchen Sie es in 15 Minuten erneut."
WRONG_CODE = "Der Code stimmt nicht. Bitte den aktuellen Code aus der App eingeben."
ADMINS_ONLY = "Zwei-Faktor-Anmeldung gibt es nur für Admin-Konten."
NOT_READY = "Zwei-Faktor ist noch nicht eingerichtet (Migration 106 fehlt)."
TICKET_INVALID = "Die Anmeldung ist abgelaufen. Bitte erneut mit Passwort anmelden."


def pending_ticket(user_id: str, tv: int) -> str:
    """The login's half-way state: password right, code still missing.
    Five minutes, its own type, so it is never accepted as a session.
    `iat_ms` makes it single use (admin_mfa.last_ticket_ms)."""
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "type": "mfa_pending", "tv": int(tv or 0),
                       "auth_time": int(now.timestamp()),
                       "iat_ms": int(now.timestamp() * 1000), "exp": now + PENDING_TTL},
                      get_jwt_secret(), algorithm=JWT_ALGORITHM)


def _code_keys(request: Request, user_id: str) -> list[tuple[str, int]]:
    # Under login_attempt: so the daily sweep removes them.
    ip = _client_ip(request) or "unknown"
    return [(f"login_attempt:mfa:{user_id}", MAX_FAILED_CODES),
            (f"login_attempt:mfa-ip:{ip}", MAX_FAILED_CODES_IP)]


async def _count_attempt(keys: list[tuple[str, int]]) -> bool:
    """Count this attempt on every counter, before the code is looked at,
    and say whether any is now over its limit. One statement per counter
    (insert ... on conflict do update ... returning): parallel requests are
    counted one after the other by the row lock, so at most `limit` of them
    get their code evaluated per window. Once over the limit the window is
    not prolonged ('last' stays), so the lock ends 15 minutes after the
    attempt that reached it."""
    now = datetime.now(timezone.utc).isoformat()
    over = False
    for key, limit in keys:
        count = await pg.fetchval(
            """
            insert into platform_settings (key, value)
            values ($1, jsonb_build_object('count', 1, 'last', $2::text))
            on conflict (key) do update
              set value = case
                    when (platform_settings.value->>'last')::timestamptz
                         < $2::timestamptz - $3::interval
                      then jsonb_build_object('count', 1, 'last', $2::text)
                    else jsonb_build_object(
                      'count', coalesce((platform_settings.value->>'count')::int, 0) + 1,
                      'last', case when coalesce((platform_settings.value->>'count')::int, 0) >= $4
                                   then platform_settings.value->>'last' else $2::text end)
                  end,
                  updated_at = now()
            returning (value->>'count')::int
            """,
            key, now, LOCKOUT, limit)
        if int(count or 0) > limit:
            over = True
    return over


async def _attempt_ok(keys: list[tuple[str, int]]) -> None:
    """A right code: the account's count goes, and this attempt is taken
    back off the address's count (it was no guess)."""
    await pg.execute("delete from platform_settings where key = $1", keys[0][0])
    for key, _limit in keys[1:]:
        await pg.execute(
            "update platform_settings set value = jsonb_set(value, '{count}', "
            "to_jsonb(greatest(coalesce((value->>'count')::int, 0) - 1, 0))) where key = $1", key)


async def _check_code(request: Request, user_id: str, code: str, *,
                      allow_recovery: bool = True) -> str:
    """'totp' or 'recovery', or raises 429 (locked out) / 401 (wrong).
    Counted first, then checked (see _count_attempt)."""
    keys = _code_keys(request, user_id)
    if await _count_attempt(keys):
        raise HTTPException(429, TOO_MANY)
    kind = await admin_mfa.check(user_id, code, allow_recovery=allow_recovery)
    if not kind:
        raise HTTPException(401, WRONG_CODE)
    await _attempt_ok(keys)
    return kind


async def _admin(user: dict) -> dict:
    if not is_admin(user):
        raise HTTPException(403, ADMINS_ONLY)
    if not await admin_mfa.ready():
        raise HTTPException(503, NOT_READY)
    return user


async def _admin_or_enrolled(user: dict) -> dict:
    """An admin, or an account that has two-factor on without being admin
    any longer: its login asks for the code, so it may switch it off and
    get new recovery codes (set-up stays admin only)."""
    if is_admin(user):
        return await _admin(user)
    if await admin_mfa.enabled(user["id"]):
        return user
    raise HTTPException(403, ADMINS_ONLY)


def _session_auth_time(request: Request):
    """When this session's password was typed: from the access token, else
    from the refresh cookie (tokens issued before the access token carried
    it). None only for such an old token without a refresh cookie."""
    at = getattr(request.state, "auth_time", None)
    if at is not None:
        return int(at)
    raw = request.cookies.get("refresh_token")
    if raw:
        try:
            p = jwt.decode(raw, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
            if p.get("type") == "refresh" and p.get("auth_time") is not None:
                return int(p["auth_time"])
        except jwt.InvalidTokenError:
            pass
    return None


async def _audit(request: Request, user_id: str, action: str, **details) -> None:
    # Never raises; falls back to a minimal row (services/admin_audit).
    await admin_audit.record_or_minimal(
        actor_id=user_id, action=action, method=request.method, route=request.url.path,
        target_type="user", target_id=user_id, details=details,
        ip=admin_audit.client_ip(request))


async def _fresh_session(request: Request, response: Response, user: dict) -> None:
    """End every other session (a security change) and give this device a
    new one at the new version, confirmed with the code. The password's
    time is carried over: a code does not restart the session clock."""
    tv = await pg.fetchval(
        "update users set token_version = token_version + 1, updated_at = now() "
        "where id = $1::uuid returning token_version", user["id"])
    start_session(response, user["id"], user["email"], tv, _session_auth_time(request), mfa=True)


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class DisableIn(BaseModel):
    password: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=6, max_length=20)


class LoginCodeIn(BaseModel):
    mfa_token: str = Field(min_length=20, max_length=2000)
    code: str = Field(min_length=6, max_length=20)


@router.get("/status")
async def status(request: Request, user: dict = Depends(get_current_user)):
    """`available`: this account may use two-factor (an admin, or one that
    still has it on). `server_ready`: migration 106 is applied; an admin
    with server_ready false is told it is not set up on the server yet."""
    admin = is_admin(user)
    enrolled = (not admin) and await admin_mfa.enabled(user["id"])
    st = (await admin_mfa.state(user["id"]) if admin or enrolled
          else admin_mfa.State(False, False, False, 0))
    return {"available": (admin or enrolled) and st.ready, "enabled": st.enabled,
            "pending": st.pending, "is_admin": admin,
            "server_ready": st.ready if admin else bool(enrolled),
            "required": admin_mfa.required() if admin else False,
            "recovery_codes_left": st.recovery_left if st.enabled else 0,
            "session_verified": bool(getattr(request.state, "session_mfa", False))}


@router.post("/setup")
async def setup(user: dict = Depends(get_current_user)):
    await _admin(user)
    try:
        secret = await admin_mfa.begin_setup(user["id"])
    except admin_mfa.AlreadyEnabled:
        raise HTTPException(409, "Zwei-Faktor ist bereits eingeschaltet.") from None
    uri = totp.otpauth_uri(secret, user.get("email") or "admin")
    return {"secret": secret, "otpauth_uri": uri, "qr_svg": totp.qr_svg_data_uri(uri),
            "digits": totp.DIGITS, "period": totp.STEP_S}


@router.post("/enable")
async def enable(body: CodeIn, request: Request, response: Response,
                 user: dict = Depends(get_current_user)):
    await _admin(user)
    keys = _code_keys(request, user["id"])
    if await _count_attempt(keys):
        raise HTTPException(429, TOO_MANY)
    try:
        codes = await admin_mfa.confirm_setup(user["id"], body.code)
    except admin_mfa.AlreadyEnabled:
        raise HTTPException(409, "Zwei-Faktor ist bereits eingeschaltet.") from None
    except admin_mfa.NotPending:
        raise HTTPException(400, "Bitte die Einrichtung neu starten.") from None
    if codes is None:
        raise HTTPException(401, WRONG_CODE)
    await _attempt_ok(keys)
    await _fresh_session(request, response, user)
    await _audit(request, user["id"], "mfa.enable")
    return {"enabled": True, "recovery_codes": codes,
            "note": "Bewahren Sie die Wiederherstellungscodes sicher auf. Sie werden nur jetzt angezeigt."}


@router.post("/disable")
async def disable(body: DisableIn, request: Request, response: Response,
                  user: dict = Depends(get_current_user)):
    await _admin_or_enrolled(user)
    if not await admin_mfa.enabled(user["id"]):
        return {"enabled": False}
    email = (user.get("email") or "").lower().strip()
    pw_keys = _throttle_keys(_client_ip(request), email)
    if await _is_locked_out(pw_keys):
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
    pw_hash = await pg.fetchval("select password_hash from users where id = $1::uuid", user["id"])
    if not verify_password(body.password, pw_hash or ""):
        await _record_failure(pw_keys)
        raise HTTPException(401, "The current password is not correct.")
    await _check_code(request, user["id"], body.code)
    await admin_mfa.disable(user["id"])
    tv = await pg.fetchval(
        "update users set token_version = token_version + 1, updated_at = now() "
        "where id = $1::uuid returning token_version", user["id"])
    start_session(response, user["id"], user["email"], tv, _session_auth_time(request))
    await _audit(request, user["id"], "mfa.disable")
    return {"enabled": False}


@router.post("/recovery-codes")
async def regenerate(body: CodeIn, request: Request, user: dict = Depends(get_current_user)):
    """A new set; needs a code from the app (a recovery code is not enough
    to mint ten more)."""
    await _admin_or_enrolled(user)
    if not await admin_mfa.enabled(user["id"]):
        raise HTTPException(400, "Zwei-Faktor ist nicht eingeschaltet.")
    await _check_code(request, user["id"], body.code, allow_recovery=False)
    codes = await admin_mfa.regenerate_recovery(user["id"])
    await _audit(request, user["id"], "mfa.recovery_regenerate")
    return {"recovery_codes": codes}


@router.post("/login")
async def login_code(body: LoginCodeIn, request: Request, response: Response):
    """The second step of an admin's login: the ticket from /api/auth/login
    and a code from the app, or a recovery code."""
    try:
        payload = jwt.decode(body.mfa_token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(401, TICKET_INVALID) from None
    if payload.get("type") != "mfa_pending":
        raise HTTPException(401, TICKET_INVALID)
    user, tv = await load_user_and_version(payload.get("sub", ""))
    if not user or int(payload.get("tv") or 0) != tv:
        raise HTTPException(401, TICKET_INVALID)
    if user.get("banned"):
        raise HTTPException(403, "This account has been suspended.")
    issued_ms = int(payload.get("iat_ms") or int(payload.get("auth_time") or 0) * 1000)
    spent = await pg.fetchval("select last_ticket_ms from admin_mfa where user_id = $1::uuid",
                              user["id"])
    if spent is not None and issued_ms <= int(spent):
        raise HTTPException(401, TICKET_INVALID)
    kind = await _check_code(request, user["id"], body.code)
    # The ticket is spent with its first success; a ticket issued earlier
    # than one already spent is refused too.
    taken = await pg.fetchval(
        "update admin_mfa set last_ticket_ms = $2 where user_id = $1::uuid "
        "and (last_ticket_ms is null or last_ticket_ms < $2) returning 1", user["id"], issued_ms)
    if not taken:
        raise HTTPException(401, TICKET_INVALID)
    try:
        await pg.execute("update users set last_login_at = now() where id = $1::uuid", user["id"])
    except Exception:  # noqa: BLE001
        logger.warning("last_login_at not recorded (migration 074 applied?)")
    start_session(response, user["id"], user["email"], tv, payload.get("auth_time"), mfa=True)
    if kind == "recovery":
        left = (await admin_mfa.state(user["id"])).recovery_left
        await _audit(request, user["id"], "mfa.recovery_login", recovery_codes_left=left)
    out = await load_user(user["id"]) or {}
    if out.get("role") == "tradesperson":
        out["plan_tier"] = await pg.fetchval(
            "select plan_tier from pro_profiles where user_id::text = $1", user["id"]) or "standard"
    out["is_admin"] = is_admin(out)
    if kind == "recovery":
        out["mfa_recovery_used"] = True
    return out


@router.post("/verify")
async def verify(body: CodeIn, request: Request, response: Response,
                 user: dict = Depends(get_current_user)):
    """Confirm a session that is signed in but was not confirmed with a code
    (one from before two-factor was switched on on another device, say)."""
    await _admin(user)
    if not await admin_mfa.enabled(user["id"]):
        raise HTTPException(400, "Zwei-Faktor ist nicht eingeschaltet.")
    await _check_code(request, user["id"], body.code)
    _, tv = await load_user_and_version(user["id"])
    # The password's time is carried over: confirming with a code never
    # extends a session past SESSION_MAX_AGE.
    start_session(response, user["id"], user["email"], tv, _session_auth_time(request), mfa=True)
    return {"verified": True}
