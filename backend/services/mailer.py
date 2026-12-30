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

`deliver` is the full form (go-live W2, documents sent by the platform):
attachments (bytes, file name, content type), Reply-To, a display name in
front of the platform sender, a small allowlist of extra headers
(SAFE_HEADERS; List-Unsubscribe only where a caller passes it: campaign
e-mails do, with the recipient's objection link; documents to a customer
never do), and a `Result` with the provider's
message id (Resend's email id) or the Message-ID header we set (SMTP), so a
delivery record can be matched to a later bounce. `send` and `send_status`
are thin wrappers and keep their old answers.

Nothing here blocks the event loop: Resend is called with httpx's async
client, and the SMTP conversation (smtplib is blocking) runs in a worker
thread.
"""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import re
import smtplib
from dataclasses import dataclass, field
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr
from typing import Optional, Sequence

logger = logging.getLogger(__name__)


def _sender() -> str:
    return os.environ.get("MAIL_FROM") or "no-reply@servicemarket.at"


def _sender_address() -> str:
    """The bare address of MAIL_FROM, also when it was set as
    "Name <address>"."""
    raw = _sender()
    return parseaddr(raw)[1] or raw


def clean_display_name(name: object, limit: int = 70) -> str:
    """A display name for the From header: one line, no control characters,
    no quotes or angle brackets (Address() quotes what remains), short."""
    v = "".join(ch if ch.isprintable() else " " for ch in str(name or ""))
    v = " ".join(v.replace('"', " ").replace("<", " ").replace(">", " ").split())
    return v[:limit].strip()


def campaign_sender() -> Optional[str]:
    """CAMPAIGN_MAIL_FROM: the sending address of campaign mail (campaign
    steps, the opt-in confirmation, the invite from a campaign file), on its
    own subdomain so complaints about campaign mail cannot hurt the delivery
    of password resets and documents (go-live plan, section 6). None when it
    is unset or not one plain address: campaign e-mail then cannot be
    switched on, and nothing falls back to MAIL_FROM."""
    if campaign_sender_problem():
        return None
    raw = (os.environ.get("CAMPAIGN_MAIL_FROM") or "").strip()
    return parseaddr(raw)[1] or raw


def campaign_sender_problem() -> Optional[str]:
    """Why CAMPAIGN_MAIL_FROM cannot be used, as a code, or None: 'unset',
    'invalid' (not one plain address), 'same_domain' (the domain of
    MAIL_FROM, which defeats the separation it exists for)."""
    raw = (os.environ.get("CAMPAIGN_MAIL_FROM") or "").strip()
    if not raw:
        return "unset"
    addr = parseaddr(raw)[1] or raw
    if not clean_reply_to(addr):
        return "invalid"
    if addr.rpartition("@")[2].lower() == _sender_address().rpartition("@")[2].lower():
        return "same_domain"
    return None


def campaign_sender_name() -> Optional[str]:
    """The display name given in CAMPAIGN_MAIL_FROM ("Name <address>"), or
    None. Shown in front of the campaign sender's address."""
    if campaign_sender_problem():
        return None
    name = clean_display_name(parseaddr((os.environ.get("CAMPAIGN_MAIL_FROM") or "").strip())[0])
    return name or None


def from_header(display_name: Optional[str] = None, sender: Optional[str] = None) -> str:
    """The From value: the platform sender (or `sender`, a bare address such
    as campaign_sender()), with a display name in front when one is given
    ("Malerei Muster <no-reply@...>")."""
    if sender:
        if not display_name:
            return sender
        addr = sender
    elif not display_name:
        return _sender()
    else:
        addr = _sender_address()
    local, _, domain = addr.partition("@")
    try:
        return str(Address(display_name=display_name, username=local, domain=domain))
    except (ValueError, TypeError):
        return sender or _sender()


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
    # No whitespace or control character anywhere (a tab, NUL or U+2028
    # inside an address only gets the mail refused by the provider).
    if any(ch.isspace() or not ch.isprintable() for ch in v):
        return None
    local, _, domain = v.partition("@")
    if not local or "." not in domain or " " in v:
        return None
    return v


# What a delivery attempt came to (send_status):
SENT = "sent"          # the provider accepted the message
REFUSED = "refused"    # it certainly did not go out (no connection, a 4xx, a refused recipient)
UNCLEAR = "unclear"    # it may have gone out (a timeout after sending, a 5xx): do not simply retry
OFF = "off"            # no mailer configured

# Extra headers a caller may set. Anything else is dropped: a header is a
# place where a stray CR/LF or a forged From/To/Bcc would do real harm.
SAFE_HEADERS = {h.lower(): h for h in (
    "List-Unsubscribe", "List-Unsubscribe-Post", "Auto-Submitted", "X-Entity-Ref-ID")}
# Per message, all attachments together. Resend's own limit is higher; a
# document PDF is far below this.
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024


@dataclass
class Attachment:
    filename: str
    content: bytes
    content_type: str = "application/pdf"


@dataclass
class Result:
    """What a delivery attempt came to. `provider_id` is the provider's own
    id for the message (Resend: the email id its webhooks name), and
    `message_id` the Message-ID header we set (SMTP). `error` is a short
    reason without any address in it."""
    status: str
    provider: Optional[str] = None
    provider_id: Optional[str] = None
    message_id: Optional[str] = None
    error: Optional[str] = None
    extra: dict = field(default_factory=dict)


def clean_headers(headers: Optional[dict]) -> dict:
    """Only SAFE_HEADERS, each a single printable line of sane length."""
    out = {}
    for k, v in (headers or {}).items():
        name = SAFE_HEADERS.get(str(k).strip().lower())
        val = str(v if v is not None else "")
        if not name or not val or len(val) > 900 or any(ch in val for ch in "\r\n\x00"):
            continue
        out[name] = val
    return out


def clean_attachments(attachments: Optional[Sequence[Attachment]]) -> list[Attachment]:
    """Attachments with a plain file name (no path, no line breaks) and a
    type/subtype content type. Raises ValueError past MAX_ATTACHMENT_BYTES."""
    out = []
    total = 0
    for a in attachments or ():
        name = str(a.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        name = "".join(ch for ch in name if ch.isprintable() and ch not in '"\r\n').strip() or "dokument.pdf"
        ctype = str(a.content_type or "application/octet-stream").strip().lower()
        if not re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", ctype):
            ctype = "application/octet-stream"
        data = bytes(a.content or b"")
        total += len(data)
        out.append(Attachment(filename=name[:120], content=data, content_type=ctype))
    if total > MAX_ATTACHMENT_BYTES:
        raise ValueError("attachments too large")
    return out


def idempotent() -> bool:
    """Whether a retry under the same idempotency key cannot deliver twice
    (Resend honours the key for 24 hours; SMTP has nothing like it)."""
    return bool(os.environ.get("RESEND_API_KEY"))


async def send(*, to: str, subject: str, text: str, reply_to: Optional[str] = None) -> bool:
    """Best-effort delivery. Returns whether it went out.

    Plain text only. A password-reset mail is one sentence and a link; HTML
    would add a rendering surface and a spam signal for no benefit.

    `reply_to` (optional) sets the Reply-To header: an answer then goes to
    that address instead of the sending address. An address that does not
    look like one is left out, not sent.
    """
    return await send_status(to=to, subject=subject, text=text, reply_to=reply_to) == SENT


async def send_status(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
                      idempotency_key: Optional[str] = None, **extra) -> str:
    """Like send(), but says whether a failure was certain (REFUSED) or may
    have delivered the message after all (UNCLEAR). A caller that must not
    send twice keeps its record on UNCLEAR and retries only under the same
    `idempotency_key` (sent to Resend as the Idempotency-Key header).
    Further keyword arguments are deliver()'s."""
    return (await deliver(to=to, subject=subject, text=text, reply_to=reply_to,
                          idempotency_key=idempotency_key, **extra)).status


async def deliver(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
                  idempotency_key: Optional[str] = None,
                  attachments: Optional[Sequence[Attachment]] = None,
                  headers: Optional[dict] = None,
                  from_name: Optional[str] = None,
                  sender: Optional[str] = None) -> Result:
    """Send one message and say what came of it (Result). Never raises.

    `attachments`: Attachment(filename, content bytes, content_type).
    `headers`: extra headers, only SAFE_HEADERS pass. `from_name`: the
    display name in front of the platform sender (MAIL_FROM stays the
    address, so SPF/DKIM keep matching the verified domain). `sender`: a
    different sending address (campaign mail: campaign_sender()); one that
    is not a plain address refuses the message instead of falling back."""
    if sender is not None and not clean_reply_to(sender):
        logger.error("Message NOT sent: the sending address is not usable — subject %r.", subject)
        return Result(REFUSED, error="bad_sender")
    rt = clean_reply_to(reply_to)
    hdrs = clean_headers(headers)
    name = clean_display_name(from_name) if from_name else ""
    try:
        atts = clean_attachments(attachments)
    except ValueError:
        logger.error("Message NOT sent: attachments over %s bytes — subject %r.",
                     MAX_ATTACHMENT_BYTES, subject)
        return Result(REFUSED, error="attachments_too_large")
    if os.environ.get("RESEND_API_KEY"):
        return await _send_resend(to=to, subject=subject, text=text, reply_to=rt,
                                  idempotency_key=idempotency_key, attachments=atts,
                                  headers=hdrs, from_name=name, sender=sender)
    if os.environ.get("SMTP_HOST"):
        # smtplib blocks for the whole conversation (connect, TLS, transfer):
        # in a worker thread, so other requests on this loop keep running.
        return await asyncio.to_thread(_send_smtp, to=to, subject=subject, text=text, reply_to=rt,
                                       attachments=atts, headers=hdrs, from_name=name, sender=sender)

    # Deliberately loud, so an unconfigured mailer gets noticed. Only the
    # subject: neither the recipient nor the body (which may carry a reset
    # link) belongs in a log.
    logger.warning(
        "No mailer configured (set RESEND_API_KEY or SMTP_HOST). "
        "Message NOT sent — subject %r.", subject)
    return Result(OFF, error="no_mailer")


def resend_payload(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
                   attachments: Optional[Sequence[Attachment]] = None,
                   headers: Optional[dict] = None, from_name: Optional[str] = None,
                   sender: Optional[str] = None) -> dict:
    out = {"from": from_header(from_name, sender), "to": [to], "subject": subject, "text": text}
    if reply_to:
        out["reply_to"] = [reply_to]
    if attachments:
        out["attachments"] = [{"filename": a.filename,
                               "content": base64.b64encode(a.content).decode("ascii"),
                               "content_type": a.content_type} for a in attachments]
    if headers:
        out["headers"] = dict(headers)
    return out


async def _send_resend(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
                       idempotency_key: Optional[str] = None,
                       attachments: Optional[Sequence[Attachment]] = None,
                       headers: Optional[dict] = None, from_name: Optional[str] = None,
                       sender: Optional[str] = None) -> Result:
    import httpx
    req_headers = {"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}"}
    if idempotency_key:
        req_headers["Idempotency-Key"] = str(idempotency_key)[:256]
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                "https://api.resend.com/emails",
                headers=req_headers,
                json=resend_payload(to=to, subject=subject, text=text, reply_to=reply_to,
                                    attachments=attachments, headers=headers,
                                    from_name=from_name, sender=sender),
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
            return Result(resend_outcome(r.status_code), provider="resend",
                          error=f"resend {r.status_code} {name}".strip())
        try:
            pid = str((r.json() or {}).get("id") or "")[:200] or None
        except (ValueError, AttributeError):
            pid = None
        return Result(SENT, provider="resend", provider_id=pid)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        # No connection: nothing reached the provider.
        logger.error("Resend request failed: %s", type(exc).__name__)
        return Result(REFUSED, provider="resend", error=type(exc).__name__)
    except Exception as exc:  # noqa: BLE001 — delivery must never 500 the caller
        # A read timeout or a dropped connection after the request went out:
        # Resend may have accepted the message.
        logger.error("Resend request failed: %s", type(exc).__name__)
        return Result(UNCLEAR, provider="resend", error=type(exc).__name__)


def resend_outcome(status: int) -> str:
    """A Resend error status as REFUSED or UNCLEAR. A 4xx is a definite no,
    except 408 (timed out, may have been processed) and 409 (the same
    idempotency key is in flight or was used for other content)."""
    if status in (408, 409) or status >= 500:
        return UNCLEAR
    return REFUSED


def smtp_message(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
                 attachments: Optional[Sequence[Attachment]] = None,
                 headers: Optional[dict] = None, from_name: Optional[str] = None,
                 message_id: Optional[str] = None, sender: Optional[str] = None) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = from_header(from_name, sender)
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    if message_id:
        msg["Message-ID"] = message_id
    for k, v in (headers or {}).items():
        msg[k] = v
    msg.set_content(text)
    for a in attachments or ():
        main, _, sub = a.content_type.partition("/")
        msg.add_attachment(a.content, maintype=main, subtype=sub or "octet-stream",
                           filename=a.filename)
    return msg


def new_message_id(sender: Optional[str] = None) -> str:
    """A Message-ID on the sending domain, kept with the delivery record."""
    domain = (sender or _sender_address()).rpartition("@")[2] or "servicemarket.at"
    return make_msgid(domain=domain)


def _send_smtp(*, to: str, subject: str, text: str, reply_to: Optional[str] = None,
               attachments: Optional[Sequence[Attachment]] = None,
               headers: Optional[dict] = None, from_name: Optional[str] = None,
               sender: Optional[str] = None) -> Result:
    """Blocking: called through asyncio.to_thread (deliver)."""
    stage = "connect"
    mid = None
    try:
        mid = new_message_id(sender)
        msg = smtp_message(to=to, subject=subject, text=text, reply_to=reply_to,
                           attachments=attachments, headers=headers, from_name=from_name,
                           message_id=mid, sender=sender)
        host = os.environ["SMTP_HOST"]
        port = int(os.environ.get("SMTP_PORT") or 587)
        with smtplib.SMTP(host, port, timeout=10) as s:
            if (os.environ.get("SMTP_STARTTLS") or "1") not in ("0", "false", "no"):
                s.starttls()
            user, password = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASS")
            if user and password:
                s.login(user, password)
            stage = "transfer"
            s.send_message(msg)
            stage = "done"
        return Result(SENT, provider="smtp", message_id=mid)
    except Exception as exc:  # noqa: BLE001
        # The type only: SMTPRecipientsRefused and friends spell out the
        # recipient's address in their text.
        logger.error("SMTP delivery failed: %s", type(exc).__name__)
        err = type(exc).__name__
        code = getattr(exc, "smtp_code", None)
        if isinstance(code, int):
            err = f"{err} {code}"
        if stage == "done":
            return Result(SENT, provider="smtp", message_id=mid)  # accepted; only closing failed
        if stage == "transfer" and not isinstance(
                exc, (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError)):
            # lost during the transfer: the server may have queued it
            return Result(UNCLEAR, provider="smtp", message_id=mid, error=err)
        return Result(REFUSED, provider="smtp", message_id=mid, error=err)
