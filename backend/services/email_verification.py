"""Confirming that a business owns the e-mail address it signed up with.

Registration never checked the mailbox, so `users.is_email_verified` stayed
false for everyone it did not set by hand. Until it is true:

  * the app works as before (the trial is not shortened or paused);
  * mail that carries an enquirer's personal data is not sent to the address
    (services/notify.py: the notice stays in the app, and a mail without
    personal data says that one is waiting);
  * the website widget cannot be switched on (routes/calculator_routes.py).

Admin accounts (`role = 'admin'`) are never held back. An address on
ADMIN_EMAILS counts as admin only once verified (auth.is_admin). Because
that makes the confirmation the step that grants admin, a link for an
ADMIN_EMAILS address is redeemed only from a signed-in session of that same
account (`redeem(..., session_user_id=...)`): otherwise someone who
registered the address with their own password would become admin the
moment the mailbox's owner clicked the link (DEPLOY.md).

The token works like the password-reset token (routes/auth_routes.py): 32
random bytes, only the SHA-256 kept (migration 100), single use and expiring,
both checked in the statement that redeems it. It is bound to the address it
was sent to, so it verifies nothing once the account's address is different.

With no mailer configured the link cannot reach anyone: that is logged
(without the link) and the account stays unverified, as before.
"""
from __future__ import annotations

import hashlib
import logging
import os
import secrets
from datetime import timedelta
from typing import Optional

from auth import is_admin
from db import pg
from services import mailer

logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(hours=48)
# Per account: a few resends for a mail that went to spam, not a mail cannon.
MAX_PER_HOUR = 3
MAX_PER_DAY = 10

SUBJECT = "Bitte bestätigen Sie Ihre E-Mail-Adresse"


_ready = False


async def ready() -> bool:
    """Whether migration 100 is applied. Code deployed before it must not
    turn the widget settings page into a 500 (DEPLOY.md: apply 100 with the
    deploy); until then prices count as not confirmed."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval("select to_regclass('enquiry_confirmations') is not null"))
        except Exception:  # noqa: BLE001 — no database: the route's own query answers
            return False
    return _ready


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def needs_verification(user: Optional[dict]) -> bool:
    """True for an account whose address is not confirmed yet. Admin
    accounts never need it; an account already verified neither."""
    if not user:
        return False
    if user.get("role") in ("admin", "staff") or is_admin(user):
        return False
    return not bool(user.get("is_email_verified"))


def mail_text(name: object, link: str) -> str:
    hours = int(TOKEN_TTL.total_seconds() // 3600)
    return (f"{mailer.greeting(name)}\n\n"
            f"bitte bestätigen Sie mit diesem Link, dass diese E-Mail-Adresse zu Ihrem "
            f"ServiceMarket-Konto gehört:\n\n{link}\n\n"
            f"Der Link gilt {hours} Stunden und kann nur einmal verwendet werden.\n\n"
            f"Erst nach der Bestätigung senden wir Ihnen Anfragen mit den Kontaktdaten "
            f"Ihrer Kunden auch per E-Mail, und Sie können den Anfragen-Rechner auf Ihrer "
            f"Website einschalten. Bis dahin finden Sie alles in der App.\n\n"
            f"Wenn Sie kein Konto angelegt haben, ignorieren Sie diese E-Mail.\n")


class TooMany(Exception):
    """Over the per-account resend limit."""


class NeedsSession(Exception):
    """A link for an ADMIN_EMAILS address, opened without a session of its
    own account (see the module docstring). Nothing was spent."""


_COUNT_SQL = ("select count(*) filter (where created_at > now() - interval '1 hour') as hour, "
              "       count(*) filter (where created_at > now() - interval '1 day') as day "
              "  from email_verification_tokens where user_id = $1::uuid")


async def recent_count(user_id: str) -> tuple[int, int]:
    row = await pg.fetchrow(_COUNT_SQL, str(user_id))
    return int(row["hour"] or 0), int(row["day"] or 0)


async def send_link(*, user_id: str, email: str, name: object, base_url: str,
                    ip: Optional[str] = None, enforce_limit: bool = True) -> str:
    """Issue a token and mail the link. Returns the mailer's status
    (mailer.SENT, REFUSED, UNCLEAR, OFF). Raises TooMany past the limit
    when `enforce_limit` (the resend button); the first mail after sign-up
    is sent without asking."""
    token = secrets.token_urlsafe(32)
    # Count and insert as one step, under a per-account lock: counted and
    # inserted separately, fifteen parallel clicks all saw "under the limit"
    # and sent fifteen mails to an address nobody has confirmed yet.
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"email-verify:{user_id}")
        if enforce_limit:
            row = await con.fetchrow(_COUNT_SQL, str(user_id))
            if int(row["hour"] or 0) >= MAX_PER_HOUR or int(row["day"] or 0) >= MAX_PER_DAY:
                raise TooMany()
        await con.execute(
            "insert into email_verification_tokens (user_id, email, token_hash, expires_at, requested_ip) "
            "values ($1::uuid, $2, $3, now() + $4, $5::inet)",
            str(user_id), email.lower().strip(), hash_token(token), TOKEN_TTL, ip)
    link = f"{base_url.rstrip('/')}/verify?token={token}"
    status = await mailer.send_status(to=email, subject=SUBJECT, text=mail_text(name, link))
    if status != mailer.SENT:
        # Never the link: in a log it would be the confirmation itself.
        logger.warning("verification mail for user %s not sent (%s, mailer configured: %s)",
                       user_id, status, mailer.configured())
    return status


def _admin_address(email: str) -> bool:
    from auth import ADMIN_EMAILS
    return str(email or "").strip().lower() in ADMIN_EMAILS


async def redeem(token: str, *, session_user_id: Optional[str] = None) -> Optional[dict]:
    """Spend a token and mark its account verified. None for an unknown,
    used or expired token, and for one whose account has another address
    now. Every other open token of the account is spent with it.

    A token that no longer works but whose account is verified with the
    address it was sent to answers `{"already": True, ...}`: the link was
    opened a second time (a reload, a mail scanner, another device), and
    the honest answer to that is "confirmed", not "invalid".

    Raises NeedsSession for an ADMIN_EMAILS address unless
    `session_user_id` is the token's own account (module docstring)."""
    h = hash_token(token)
    async with pg.transaction() as con:
        row = await con.fetchrow(
            """
            select id, user_id::text as user_id, email
              from email_verification_tokens
             where token_hash = $1 and used_at is null and expires_at > now()
             for update
            """, h)
        if not row:
            done = await con.fetchrow(
                """
                select u.id::text as id, u.email::text as email
                  from email_verification_tokens t join users u on u.id = t.user_id
                 where t.token_hash = $1 and u.deleted_at is null
                   and coalesce(u.is_email_verified, false)
                   and lower(u.email::text) = t.email
                """, h)
            return {**dict(done), "already": True} if done else None
        if _admin_address(row["email"]) and str(session_user_id or "") != row["user_id"]:
            raise NeedsSession()
        await con.execute("update email_verification_tokens set used_at = now() where id = $1", row["id"])
        user = await con.fetchrow(
            """
            update users set is_email_verified = true, updated_at = now()
             where id = $1::uuid and deleted_at is null and lower(email::text) = $2
            returning id::text as id, email::text as email
            """, row["user_id"], row["email"])
        if not user:
            return None
        await con.execute(
            "update email_verification_tokens set used_at = now() "
            "where user_id = $1::uuid and used_at is null", row["user_id"])
    return dict(user)


def base_url(request) -> str:
    return (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")


async def purge() -> int:
    """Spent or expired tokens older than a week (daily run)."""
    return int(await pg.fetchval(
        "with d as (delete from email_verification_tokens "
        " where coalesce(used_at, expires_at) < now() - interval '7 days' returning 1) "
        "select count(*) from d") or 0)
