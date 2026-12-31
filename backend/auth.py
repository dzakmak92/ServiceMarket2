"""JWT auth against Postgres.

Stateless by design, which is what makes it work on serverless: there is no
session store to warm and nothing to share between invocations. The token is
verified with a secret and the user row is one indexed lookup.

Cookies are `secure` outside development — the app is served over HTTPS on
Vercel, and a non-secure auth cookie there is a session waiting to be lifted
off a café network.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import HTTPException, Request

from db import pg

JWT_ALGORITHM = "HS256"
ACCESS_TTL = timedelta(minutes=60)
REFRESH_TTL = timedelta(days=7)
# However often it is refreshed, a session ends this long after the password
# was last typed. Without a ceiling a refresh token renewed itself for ever,
# so a stolen laptop stayed signed in for as long as anyone kept using it.
SESSION_MAX_AGE = timedelta(days=30)

# Columns a caller may see. password_hash is never among them — the previous
# implementation fetched the whole document and popped it afterwards, which
# only works as long as nobody forgets.
# `id` is selected as text, not as the uuid the column holds, and that is
# load-bearing rather than cosmetic. /api/auth/login already returned
# `id::text as id`, so the same key arrived as a str from one code path and a
# uuid.UUID from the other. asyncpg accepts either against a uuid column, but
# raises DataError when a UUID is handed to a parameter the query casts with
# `::text` — which is how `/api/auth/me` came to 500 for every tradesperson
# while login looked fine.
USER_COLUMNS = (
    "id::text as id, legacy_id, email, name, given_name, family_name, role, country, lang, "
    "phone, address, postal_code, city, onboarding_complete, is_email_verified, "
    "banned, notif_email, notif_email_marketing, notif_new_message, "
    "notif_job_status, notif_payment_receipt, policy_version_accepted, "
    "policy_accepted_at, created_at"
)


def get_jwt_secret() -> str:
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET is not set")
    return secret


def _is_production() -> bool:
    return (os.environ.get("VERCEL_ENV") == "production"
            or os.environ.get("ENVIRONMENT", "").lower() in ("production", "prod"))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


# A real bcrypt hash of nothing in particular, at the default cost. Checked
# against when there is no usable hash, so "no such account" and "imported
# account without a password" take as long as a wrong password does — a login
# that answered in 5 ms for unknown addresses and 250 ms for known ones told
# anyone with a stopwatch who has an account. A literal, at the same cost as
# hash_password (12), rather than hashed at import: that cost every cold
# start of the function a quarter of a second.
_DUMMY_HASH = "$2b$12$/HuIiEUolDXA642YpIPfsuH1jOz3UhtL3Dwl8/ETkjcqZoWPCPgPm"


def verify_password(plain: str, hashed: str) -> bool:
    try:
        if hashed:
            return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        # An imported placeholder hash ("!") is not a valid bcrypt string.
        # Treat it as "no password set" rather than letting it raise.
        pass
    bcrypt.checkpw(plain.encode("utf-8"), _DUMMY_HASH.encode("utf-8"))
    return False


# Both tokens carry `tv`, the user's token_version when they were issued.
# Changing or resetting the password, or "log out everywhere", bumps the
# column, and every token minted before that stops being accepted — the only
# way a stateless JWT can be ended early. A token without `tv` predates the
# column and counts as version 0.
#
# `mfa: 1` marks a session whose sign-in was confirmed with a second factor
# (services/admin_mfa). It is carried through every refresh like auth_time,
# and only a session that has it passes require_admin for an admin with
# two-factor switched on.
def create_access_token(user_id: str, email: str, tv: int = 0, mfa: bool = False,
                        auth_time: Optional[int] = None) -> str:
    claims = {"sub": str(user_id), "email": email, "tv": int(tv or 0),
              "exp": datetime.now(timezone.utc) + ACCESS_TTL, "type": "access"}
    if mfa:
        claims["mfa"] = 1
    # When the password was typed, as in the refresh token: a route that
    # starts a new session (the two-factor confirmation) carries it over
    # instead of restarting the SESSION_MAX_AGE clock.
    if auth_time is not None:
        claims["auth_time"] = int(auth_time)
    return jwt.encode(claims, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str, tv: int = 0,
                         auth_time: Optional[int] = None, mfa: bool = False) -> str:
    """`auth_time` is when the password was typed, carried unchanged through
    every refresh so SESSION_MAX_AGE can be enforced against it."""
    now = datetime.now(timezone.utc)
    at = int(auth_time if auth_time is not None else now.timestamp())
    exp = min(now + REFRESH_TTL,
              datetime.fromtimestamp(at, timezone.utc) + SESSION_MAX_AGE)
    claims = {"sub": str(user_id), "exp": exp, "type": "refresh",
              "tv": int(tv or 0), "auth_time": at}
    if mfa:
        claims["mfa"] = 1
    return jwt.encode(claims, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def session_expired(auth_time: Optional[int]) -> bool:
    if auth_time is None:
        return False
    started = datetime.fromtimestamp(int(auth_time), timezone.utc)
    return datetime.now(timezone.utc) - started > SESSION_MAX_AGE


def start_session(response, user_id: str, email: str, tv: int = 0,
                  auth_time: Optional[int] = None, mfa: bool = False) -> None:
    at = int(auth_time if auth_time is not None else datetime.now(timezone.utc).timestamp())
    set_auth_cookies(response, create_access_token(user_id, email, tv, mfa, at),
                     create_refresh_token(user_id, tv, at, mfa))


def set_auth_cookies(response, access_token: str, refresh_token: str) -> None:
    secure = _is_production()
    response.set_cookie("access_token", access_token, httponly=True, secure=secure,
                        samesite="lax", max_age=int(ACCESS_TTL.total_seconds()), path="/")
    response.set_cookie("refresh_token", refresh_token, httponly=True, secure=secure,
                        samesite="lax", max_age=int(REFRESH_TTL.total_seconds()), path="/")


def clear_auth_cookies(response) -> None:
    for name in ("access_token", "refresh_token"):
        response.delete_cookie(name, path="/")


def _token_from(request: Request) -> Optional[str]:
    token = request.cookies.get("access_token")
    if token:
        return token
    header = request.headers.get("Authorization", "")
    return header[7:] if header.startswith("Bearer ") else None


def id_or_legacy(user_id) -> tuple[Optional[uuid.UUID], str]:
    """Arguments for `where id = $1 or legacy_id = $2`: the uuid (None when
    the value is not one, a legacy Mongo id) and the text.

    The lookup by `id::text = $1` that this replaces could use no index, so
    every authenticated request read the whole users table, twice (here and
    in routes/_pro.require_pro_id). By uuid it is a primary-key lookup; the
    legacy column has its own unique index (W3 performance)."""
    text = str(user_id or "")
    try:
        return uuid.UUID(text), text
    except ValueError:
        return None, text


async def load_user_and_version(user_id: str) -> tuple[Optional[dict], int]:
    """Fetch by uuid, falling back to legacy_id, plus the token version.

    During the migration a token issued before the import still carries the
    old Mongo ObjectId. The fallback keeps those sessions alive; it goes when
    the legacy columns do.

    The version is returned beside the user rather than in it, so it never
    ends up in a response body.
    """
    row = await pg.fetchrow(
        f"select {USER_COLUMNS}, token_version from users "
        f"where (id = $1 or legacy_id = $2) and deleted_at is null",
        *id_or_legacy(user_id))
    if not row:
        return None, 0
    tv = int(row.pop("token_version", 0) or 0)
    # `_id` is kept as an alias so the existing route code keeps working
    # while the remaining modules are ported.
    row["_id"] = str(row["id"])
    return row, tv


async def load_user(user_id: str) -> Optional[dict]:
    return (await load_user_and_version(user_id))[0]


async def get_current_user(request: Request) -> dict:
    token = _token_from(request)
    if not token:
        raise HTTPException(401, "Not authenticated")

    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid token")

    if payload.get("type") != "access":
        raise HTTPException(401, "Invalid token type")

    user, tv = await load_user_and_version(payload.get("sub", ""))
    if not user:
        raise HTTPException(401, "User not found")
    if int(payload.get("tv") or 0) != tv:
        raise HTTPException(401, "Session ended")
    if user.get("banned"):
        raise HTTPException(403, "This account has been suspended.")
    # What a phone kept while offline names the account that recorded it
    # (offline/queue.js). Somebody else may have signed in on the same phone
    # since, the owner too; the entry then waits for its own account.
    recorded_by = request.headers.get("x-account")
    if recorded_by and recorded_by != str(user["id"]):
        from services import staff_access
        raise HTTPException(403, {"code": "other_account", "message": staff_access.OTHER_ACCOUNT})
    # Only a business owner and an admin are known here. Everybody else, an
    # employee's login or a kind of account added later, passes through the
    # one allow-list for employees, which refuses what it does not name
    # (services/staff_access).
    if user.get("role") not in ("tradesperson", "admin"):
        from services import staff_access
        await staff_access.admit(request, user)
    # For require_admin: was this session's sign-in confirmed with a code?
    request.state.session_mfa = bool(payload.get("mfa"))
    request.state.auth_time = payload.get("auth_time")
    return user


async def get_current_user_optional(request: Request) -> Optional[dict]:
    try:
        return await get_current_user(request)
    except HTTPException:
        return None


# Owners who run the platform from their own tradesperson login. An account has
# one role, and the owner works in the app as a pro; this list adds the admin
# panel on top instead of forcing a second login. Comma-separated.
#
# The owner's address is admin in every environment, by the owner's decision,
# whatever ADMIN_EMAILS says; ADMIN_EMAILS can add more addresses but not
# remove this one. It still counts only for a verified account (is_admin), so
# on a fresh environment nobody can claim it by registering the address.
OWNER_ADMIN_EMAIL = "dzakmak92@gmail.com"


def _admin_emails() -> frozenset[str]:
    extra = (e.strip().lower()
             for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip())
    return frozenset({OWNER_ADMIN_EMAIL, *extra})


ADMIN_EMAILS = _admin_emails()


def is_admin(user: Optional[dict]) -> bool:
    """`role = 'admin'` is set out of band and stands on its own. An address on
    ADMIN_EMAILS counts only once the account has proved it owns that address
    (`is_email_verified`): registration does not check the mailbox, so the
    string alone is something anyone can type. An employee's login
    (role 'staff', migration 113) is never an admin, whatever its address."""
    if not user or user.get("role") == "staff":
        return False
    if user.get("role") == "admin":
        return True
    return (str(user.get("email") or "").lower() in ADMIN_EMAILS
            and bool(user.get("is_email_verified")))


async def admin_mfa_gate(request: Request, user: dict) -> None:
    """Two-factor for the admin routes (services/admin_mfa, migration 106).

    An admin with two-factor switched on needs a session confirmed with a
    code (403 mfa_step_up otherwise). With ADMIN_MFA_REQUIRED=1 an admin
    without it is sent to set it up (403 mfa_setup_required, "Zwei-Faktor
    einrichten"); the set-up routes (/api/auth/mfa) do not pass through
    here, so they stay reachable."""
    from services import admin_mfa
    if await admin_mfa.enabled(str(user["id"])):
        if not getattr(request.state, "session_mfa", False):
            raise HTTPException(403, {"code": "mfa_step_up", "message": admin_mfa.MFA_STEP_UP})
    elif admin_mfa.required():
        raise HTTPException(403, {"code": "mfa_setup_required",
                                  "message": admin_mfa.MFA_SETUP_REQUIRED})


async def require_admin(request: Request):
    """The guard of every admin and owner route, and where their audit trail
    is written (services/admin_audit, migration 106).

    A dependency with `yield`: the route runs at the yield; when it returns
    without an error and its method changes something, one admin_audit row
    is written before the answer is sent. A route that raises writes none.
    Tests that replace this dependency replace the audit with it."""
    user = await get_current_user(request)
    if not is_admin(user):
        raise HTTPException(403, "Admin access required")
    await admin_mfa_gate(request, user)
    from services import admin_audit
    token = admin_audit.begin()
    try:
        yield user
    except BaseException:
        admin_audit.end(token)
        raise
    await admin_audit.write_for_request(request, user)
    admin_audit.end(token)


async def require_pro(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "tradesperson":
        raise HTTPException(403, "Pro access required")
    return user
