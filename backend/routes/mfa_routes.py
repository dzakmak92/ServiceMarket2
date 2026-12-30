"""Two-factor login for admin accounts (services/admin_mfa, migration 106).

    GET    /api/auth/mfa/status            what the settings screen shows
    POST   /api/auth/mfa/setup             a new secret, its otpauth URI and QR code
    POST   /api/auth/mfa/enable            {code}: switch on; answers the ten recovery codes, once
    POST   /api/auth/mfa/disable           {password, code}: switch off
    POST   /api/auth/mfa/recovery-codes    {code}: a new set of ten; the old ones stop working
    POST   /api/auth/mfa/login             {mfa_token, code}: the second step of the login
    POST   /api/auth/mfa/verify            {code}: confirm a signed-in session (step-up)

Set-up, switching off and new recovery codes are for admins only and need
just a signed-in session, not require_admin: with ADMIN_MFA_REQUIRED=1 the
admin routes refuse an admin without two-factor, and these are how one gets
it. Every code check counts toward a lockout like a wrong password: five
wrong codes for one account in 15 minutes (or 50 from one address) and the
next answer is 429 for the rest of the window.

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
from routes.auth_routes import (_client_ip, _is_locked_out, _record_failure,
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
    Five minutes, its own type, so it is never accepted as a session."""
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "type": "mfa_pending", "tv": int(tv or 0),
                       "auth_time": int(now.timestamp()), "exp": now + PENDING_TTL},
                      get_jwt_secret(), algorithm=JWT_ALGORITHM)


def _code_keys(request: Request, user_id: str) -> list[tuple[str, int]]:
    # Under login_attempt: so the daily sweep removes them.
    ip = _client_ip(request) or "unknown"
    return [(f"login_attempt:mfa:{user_id}", MAX_FAILED_CODES),
            (f"login_attempt:mfa-ip:{ip}", MAX_FAILED_CODES_IP)]


async def _check_code(request: Request, user_id: str, code: str, *,
                      allow_recovery: bool = True) -> str:
    """'totp' or 'recovery', or raises 429 (locked out) / 401 (wrong)."""
    keys = _code_keys(request, user_id)
    if await _is_locked_out(keys):
        raise HTTPException(429, TOO_MANY)
    kind = await admin_mfa.check(user_id, code, allow_recovery=allow_recovery)
    if not kind:
        await _record_failure(keys)
        raise HTTPException(401, WRONG_CODE)
    await pg.execute("delete from platform_settings where key = $1", keys[0][0])
    return kind


async def _admin(user: dict) -> dict:
    if not is_admin(user):
        raise HTTPException(403, ADMINS_ONLY)
    if not await admin_mfa.ready():
        raise HTTPException(503, NOT_READY)
    return user


async def _audit(request: Request, user_id: str, action: str, **details) -> None:
    try:
        await admin_audit.record(actor_id=user_id, action=action, method=request.method,
                                 route=request.url.path, target_type="user",
                                 target_id=user_id, details=details,
                                 ip=admin_audit.client_ip(request))
    except Exception:  # noqa: BLE001 — the change is made; say so loudly
        logger.error("admin audit row NOT written for %s by %s", action, user_id, exc_info=True)


async def _fresh_session(response: Response, user: dict) -> None:
    """End every other session (a security change) and give this device a
    new one at the new version, confirmed with the code."""
    tv = await pg.fetchval(
        "update users set token_version = token_version + 1, updated_at = now() "
        "where id = $1::uuid returning token_version", user["id"])
    start_session(response, user["id"], user["email"], tv, mfa=True)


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
    admin = is_admin(user)
    st = await admin_mfa.state(user["id"]) if admin else admin_mfa.State(False, False, False, 0)
    return {"available": admin and st.ready, "enabled": st.enabled, "pending": st.pending,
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
    if await _is_locked_out(keys):
        raise HTTPException(429, TOO_MANY)
    try:
        codes = await admin_mfa.confirm_setup(user["id"], body.code)
    except admin_mfa.AlreadyEnabled:
        raise HTTPException(409, "Zwei-Faktor ist bereits eingeschaltet.") from None
    except admin_mfa.NotPending:
        raise HTTPException(400, "Bitte die Einrichtung neu starten.") from None
    if codes is None:
        await _record_failure(keys)
        raise HTTPException(401, WRONG_CODE)
    await pg.execute("delete from platform_settings where key = $1", keys[0][0])
    await _fresh_session(response, user)
    await _audit(request, user["id"], "mfa.enable")
    return {"enabled": True, "recovery_codes": codes,
            "note": "Bewahren Sie die Wiederherstellungscodes sicher auf. Sie werden nur jetzt angezeigt."}


@router.post("/disable")
async def disable(body: DisableIn, request: Request, response: Response,
                  user: dict = Depends(get_current_user)):
    await _admin(user)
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
    start_session(response, user["id"], user["email"], tv)
    await _audit(request, user["id"], "mfa.disable")
    return {"enabled": False}


@router.post("/recovery-codes")
async def regenerate(body: CodeIn, request: Request, user: dict = Depends(get_current_user)):
    """A new set; needs a code from the app (a recovery code is not enough
    to mint ten more)."""
    await _admin(user)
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
    kind = await _check_code(request, user["id"], body.code)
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
    start_session(response, user["id"], user["email"], tv, mfa=True)
    return {"verified": True}
