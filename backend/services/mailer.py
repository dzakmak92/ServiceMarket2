"""Sending email, when there is somewhere to send it.

This deployment has no email rail at all — no provider, no SMTP credentials,
no dependency. That is a real gap and it blocks password reset, which is why
this module exists rather than the reset flow simply not being built: the
machinery around the email is the part with the security decisions in it, and
it can be finished and tested now. Delivery is one environment variable away.

Two backends, tried in order, and neither adds a dependency:

  · **Resend** — set `RESEND_API_KEY`. Called over `httpx`, which the project
    already ships.
  · **SMTP** — set `SMTP_HOST` (plus `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`,
    `SMTP_STARTTLS`). `smtplib` is standard library.

With neither configured `send` returns False and logs the fact. It does not
raise: a caller that fails loudly on a missing mailer turns "we could not
email you" into a 500, and the endpoint above this one deliberately answers
identically whether or not the address exists.
"""
from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

logger = logging.getLogger(__name__)


def _sender() -> str:
    return os.environ.get("MAIL_FROM") or "no-reply@servicemarket.at"


def greeting(name: object) -> str:
    """The salutation line. An account without a name got "Hallo ," with
    the comma hanging off nothing; a neutral greeting reads as intended."""
    n = str(name or "").strip()
    return f"Hallo {n}," if n else "Guten Tag,"


def configured() -> bool:
    """Whether anything would actually be delivered."""
    return bool(os.environ.get("RESEND_API_KEY") or os.environ.get("SMTP_HOST"))


def clean_reply_to(reply_to: Optional[str]) -> Optional[str]:
    """A usable Reply-To address, or None. One address, no line breaks (a
    header value with CR/LF in it could add headers of its own)."""
    v = str(reply_to or "").strip()
    if not v or any(ch in v for ch in "\r\n,;<>") or v.count("@") != 1:
        return None
    local, _, domain = v.partition("@")
    if not local or "." not in domain or " " in v:
        return None
    return v


async def send(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> bool:
    """Best-effort delivery. Returns whether it went out.

    Plain text only. A password-reset mail is one sentence and a link; HTML
    would add a rendering surface and a spam signal for no benefit.

    `reply_to` (optional) sets the Reply-To header: an answer then goes to
    that address instead of the sending address. An address that does not
    look like one is left out, not sent.
    """
    rt = clean_reply_to(reply_to)
    if os.environ.get("RESEND_API_KEY"):
        return await _send_resend(to=to, subject=subject, text=text, reply_to=rt)
    if os.environ.get("SMTP_HOST"):
        return _send_smtp(to=to, subject=subject, text=text, reply_to=rt)

    # Deliberately loud, so an unconfigured mailer gets noticed. Only the
    # subject: neither the recipient nor the body (which may carry a reset
    # link) belongs in a log.
    logger.warning(
        "No mailer configured (set RESEND_API_KEY or SMTP_HOST). "
        "Message NOT sent — subject %r.", subject)
    return False


def resend_payload(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> dict:
    out = {"from": _sender(), "to": [to], "subject": subject, "text": text}
    if reply_to:
        out["reply_to"] = [reply_to]
    return out


async def _send_resend(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> bool:
    import httpx
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}"},
                json=resend_payload(to=to, subject=subject, text=text, reply_to=reply_to),
            )
        if r.status_code >= 400:
            # Only Resend's error name, not its message: the message can quote
            # the recipient or the account's own address ("you can only send
            # testing emails to ..."), and neither belongs in a log.
            try:
                name = str((r.json() or {}).get("name") or "")[:60]
            except ValueError:
                name = ""
            logger.error("Resend refused the message (%s %s)", r.status_code, name)
            return False
        return True
    except Exception as exc:  # noqa: BLE001 — delivery must never 500 the caller
        logger.error("Resend request failed: %s", type(exc).__name__)
        return False


def smtp_message(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = _sender()
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text)
    return msg


def _send_smtp(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> bool:
    try:
        msg = smtp_message(to=to, subject=subject, text=text, reply_to=reply_to)
        host = os.environ["SMTP_HOST"]
        port = int(os.environ.get("SMTP_PORT") or 587)
        with smtplib.SMTP(host, port, timeout=10) as s:
            if (os.environ.get("SMTP_STARTTLS") or "1") not in ("0", "false", "no"):
                s.starttls()
            user, password = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASS")
            if user and password:
                s.login(user, password)
            s.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001
        # The type only: SMTPRecipientsRefused and friends spell out the
        # recipient's address in their text.
        logger.error("SMTP delivery failed: %s", type(exc).__name__)
        return False
