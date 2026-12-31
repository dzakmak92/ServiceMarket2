"""Two-factor login for admin accounts (migration 106).

An admin can switch on an authenticator app (TOTP, services/totp.py):
set-up shows a secret and its QR code, the first correct code switches it
on and hands out ten recovery codes, shown once. From then on the admin's
login needs a code after the password (routes/mfa_routes.py), the session
carries `mfa: 1`, and every admin route refuses a session without it
(auth.require_admin → gate()).

ADMIN_MFA_REQUIRED=1 makes two-factor compulsory for the admin routes: an
admin without it is answered "Zwei-Faktor einrichten" (403, code
mfa_setup_required) until it is set up. The set-up routes are under
/api/auth/mfa and only need a signed-in admin, so they stay reachable.
Unset: optional.

Nothing here can lock the owner out of their account: two-factor guards the
admin routes and the admin's sign-in, and the way back without the phone is
a recovery code, or the one-off SQL reset in DEPLOY.md ("Two-factor login").

Codes are rate limited like passwords (the login_attempt: counters of
routes/auth_routes, five wrong codes per account in 15 minutes), and a code
is accepted once: the step it belongs to is stored, and a code for that
step or an earlier one is refused.
"""
from __future__ import annotations

import hashlib
import os
import secrets
from dataclasses import dataclass
from typing import Optional

from services import totp

RECOVERY_COUNT = 10
# Unambiguous letters and digits (no 0/O, 1/I/L): read off paper.
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
PENDING_TTL_S = 30 * 60

MFA_SETUP_REQUIRED = "Zwei-Faktor einrichten"
MFA_STEP_UP = ("Für den Admin-Bereich ist der Code aus Ihrer Authenticator-App nötig. "
               "Bitte bestätigen Sie die Anmeldung mit dem Code.")


def required() -> bool:
    """ADMIN_MFA_REQUIRED=1 (or true/yes/on): compulsory for admin routes."""
    return (os.environ.get("ADMIN_MFA_REQUIRED") or "").strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class State:
    ready: bool            # migration 106 applied
    enabled: bool
    pending: bool
    recovery_left: int


async def ready(con=None) -> bool:
    from db import pg
    run = con.fetchval if con is not None else pg.fetchval
    return bool(await run("select to_regclass('admin_mfa') is not null"))


async def state(user_id: str) -> State:
    from db import pg
    if not await ready():
        return State(False, False, False, 0)
    row = await pg.fetchrow(
        "select enabled_at is not null as enabled, pending_secret is not null as pending, "
        "(select count(*) from admin_mfa_recovery_codes c "
        "  where c.user_id = m.user_id and c.used_at is null)::int as left_ "
        "from admin_mfa m where m.user_id = $1::uuid", str(user_id))
    if not row:
        return State(True, False, False, 0)
    return State(True, bool(row["enabled"]), bool(row["pending"]), int(row["left_"] or 0))


async def enabled(user_id: str) -> bool:
    """Cheap check for the login and the admin guard; False before 106."""
    from db import pg
    try:
        return bool(await pg.fetchval(
            "select enabled_at is not null from admin_mfa where user_id = $1::uuid", str(user_id)))
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ == "UndefinedTableError":
            return False
        raise


# ── recovery codes ─────────────────────────────────────────────────────

_LETTERS = "".join(ch for ch in _ALPHABET if ch.isalpha())


def new_recovery_codes(n: int = RECOVERY_COUNT) -> list[str]:
    """Ten characters, always starting with a letter: a code that began
    with six or more digits was read as an app code while being typed, and
    one of digits only was never taken for a recovery code."""
    def one() -> str:
        raw = secrets.choice(_LETTERS) + "".join(secrets.choice(_ALPHABET) for _ in range(9))
        return f"{raw[:5]}-{raw[5:]}"
    return [one() for _ in range(n)]


def clean_recovery(code: str) -> str:
    return "".join(ch for ch in str(code or "").upper() if ch.isalnum())


def recovery_hash(user_id: str, code: str) -> str:
    """SHA-256 salted with the account: 50 random bits per code, so a slow
    hash buys nothing, and the same code on two accounts hashes apart."""
    return hashlib.sha256(f"{user_id}:{clean_recovery(code)}".encode("utf-8")).hexdigest()


def looks_like_recovery(code: str) -> bool:
    c = clean_recovery(code)
    return len(c) == 10 and not c.isdigit()


async def _store_recovery(con, user_id: str) -> list[str]:
    codes = new_recovery_codes()
    await con.execute("delete from admin_mfa_recovery_codes where user_id = $1::uuid", user_id)
    for c in codes:
        await con.execute(
            "insert into admin_mfa_recovery_codes (user_id, code_hash) values ($1::uuid, $2)",
            user_id, recovery_hash(user_id, c))
    return codes


# ── set-up ─────────────────────────────────────────────────────────────

class AlreadyEnabled(Exception):
    pass


class NotPending(Exception):
    pass


async def begin_setup(user_id: str) -> str:
    """A new secret, kept as pending until the first code confirms it.
    Starting again replaces an unconfirmed one."""
    from db import pg
    secret = totp.new_secret()
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "select enabled_at from admin_mfa where user_id = $1::uuid for update", user_id)
        if row and row["enabled_at"]:
            raise AlreadyEnabled()
        await con.execute(
            "insert into admin_mfa (user_id, pending_secret, pending_created_at) "
            "values ($1::uuid, $2, now()) on conflict (user_id) do update "
            "set pending_secret = excluded.pending_secret, pending_created_at = now()",
            user_id, secret)
    return secret


async def confirm_setup(user_id: str, code: str, *, now: Optional[float] = None) -> Optional[list[str]]:
    """Switch on with the first code. The recovery codes, or None when the
    code is wrong. Raises NotPending without a set-up in progress."""
    from db import pg
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "select pending_secret, extract(epoch from now() - pending_created_at)::int as age, "
            "enabled_at from admin_mfa where user_id = $1::uuid for update", user_id)
        if row and row["enabled_at"]:
            raise AlreadyEnabled()
        if not row or not row["pending_secret"] or (row["age"] or 0) > PENDING_TTL_S:
            raise NotPending()
        step = totp.match_step(row["pending_secret"], code, now=now)
        if step is None:
            return None
        await con.execute(
            "update admin_mfa set secret = pending_secret, pending_secret = null, "
            "pending_created_at = null, enabled_at = now(), last_step = $2 where user_id = $1::uuid",
            user_id, step)
        return await _store_recovery(con, user_id)


# ── checking a code ────────────────────────────────────────────────────

async def check(user_id: str, code: str, *, allow_recovery: bool = True,
                now: Optional[float] = None) -> Optional[str]:
    """'totp' or 'recovery' when the code is good (and spends it), else None.

    A TOTP code is accepted once: the step is stored in the same statement
    that checks it was not used, so two requests racing with one code cannot
    both pass. A recovery code is spent the same way (used_at)."""
    from db import pg
    code = str(code or "").strip()
    if not code:
        return None
    if allow_recovery and looks_like_recovery(code):
        hit = await pg.fetchval(
            "update admin_mfa_recovery_codes set used_at = now() "
            "where user_id = $1::uuid and code_hash = $2 and used_at is null "
            "and exists (select 1 from admin_mfa m where m.user_id = $1::uuid and m.enabled_at is not null) "
            "returning 1", user_id, recovery_hash(user_id, code))
        return "recovery" if hit else None
    row = await pg.fetchrow(
        "select secret, last_step from admin_mfa where user_id = $1::uuid and enabled_at is not null",
        user_id)
    if not row or not row["secret"]:
        return None
    step = totp.match_step(row["secret"], code, now=now, after_step=row["last_step"])
    if step is None:
        return None
    taken = await pg.fetchval(
        "update admin_mfa set last_step = $2 where user_id = $1::uuid "
        "and (last_step is null or last_step < $2) returning 1", user_id, step)
    return "totp" if taken else None


async def disable(user_id: str) -> None:
    from db import pg
    async with pg.transaction() as con:
        await con.execute("delete from admin_mfa_recovery_codes where user_id = $1::uuid", user_id)
        await con.execute("delete from admin_mfa where user_id = $1::uuid", user_id)


async def regenerate_recovery(user_id: str) -> list[str]:
    from db import pg
    async with pg.transaction() as con:
        return await _store_recovery(con, user_id)
