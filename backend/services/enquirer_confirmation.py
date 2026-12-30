"""The short mail to someone who just enquired through a business's website
(calculator or contact form): your enquiry arrived, this is what you asked,
the business will get in touch.

Sent only when all of these hold (`should_send` says which failed):

  * the enquiry became a lead. A held enquiry (services/plans: past the
    trial's limit, no plan, no widget in the plan) gets nothing, so a mail
    cannot tell the visitor anything about the business's plan;
  * the visitor gave an e-mail address;
  * the enquiry does not look like spam (`looks_like_spam`). The honeypot
    never gets this far: the routes answer a filled honeypot before anything
    is stored;
  * the address has had fewer than MAX_PER_RECIPIENT of these mails in the
    last RECIPIENT_WINDOW, counted across all businesses, so the widget
    cannot be used to flood one mailbox. The address is normalised first
    (`normalise_address`: a "+tag" and, for Gmail, dots do not make a new
    mailbox). Only a salted hash is kept for that (migration 100,
    `enquiry_confirmations`);
  * the business has sent fewer than MAX_PER_BUSINESS_DAY of them in the
    last day, well under the widget's own enquiry cap, so one widget cannot
    be turned into a mailer for many addresses;
  * a mailer is configured (otherwise logged, and nothing else happens).

The mail goes to whatever address the visitor typed, so nothing in it is
text a stranger chose. It is built only from what the business and the
catalogue control: the Leistung's catalogue label, the answers in catalogue
words, the reference, and a price only if the visitor was shown one (the
signed estimate_ref), with the same "unverbindlich" note the widget shows.
The visitor's free-text message is never repeated. Their name is echoed in
the greeting only when it looks like a name (`greeting_name`: letters,
spaces, hyphen, apostrophe, short); anything else ("Konto gesperrt! ...")
gets "Guten Tag,". The business name is free text too, so a name that
carries a link, domain, address or phone number (`safe_business_name`) is
not used: the subject is then the neutral one and the body says "der
Betrieb".

Reply-To: only the business's saved contact address for visitors ("Kontakt
für Besucher", which the widget and the mail already show), and only when
it is the account's confirmed login address. The login address is never
shown to a visitor otherwise (routes/site_open_routes.public_contact), so a
business with a separate public address gets no Reply-To; answers then go
to the platform's sender, and the body names the public contact.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import re
from datetime import timedelta
from typing import Optional

from db import pg
from services import mailer

logger = logging.getLogger(__name__)

MAX_PER_RECIPIENT = 3
RECIPIENT_WINDOW = timedelta(hours=24)
# Per business and day; the widget takes up to 100 enquiries a day
# (site_open_routes), most of which need no confirmation to stay useful.
MAX_PER_BUSINESS_DAY = 30
MAX_ANSWER_LINES = 12
# The mail runs after the answer to the visitor (site_open_routes); a
# provider that hangs still must not hold a serverless worker for long.
SEND_TIMEOUT = 5.0

# Links or markup in a name or message: the usual shape of form spam, and
# never needed to ask a tradesperson for a price.
_SPAMMY = re.compile(r"(https?://|www\.|\[url|<\s*/?\s*[a-z][^>]*>)", re.I)


def looks_like_spam(contact: dict) -> bool:
    """True when a free-text field the visitor typed carries a link or
    markup, or the name is far from a name (digits only, very long)."""
    for k in ("name", "message", "street", "city"):
        v = str(contact.get(k) or "")
        if v and _SPAMMY.search(v):
            return True
    name = str(contact.get("name") or "").strip()
    if not name or len(name) > 80 or not any(ch.isalpha() for ch in name):
        return True
    return False


_GMAIL = {"gmail.com", "googlemail.com"}


def normalise_address(email: str) -> str:
    """The mailbox an address reaches, for the per-recipient limit: lower
    case, without a "+tag", and for Gmail without dots in the local part
    (name+1@, n.a.m.e@ and name@googlemail.com are all one mailbox)."""
    e = str(email or "").strip().lower()
    local, at, domain = e.rpartition("@")
    if not at:
        return e
    local = local.split("+", 1)[0]
    if domain in _GMAIL:
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def recipient_hash(secret: str, email: str) -> str:
    key = hmac.new(secret.encode("utf-8"), b"enquirer-confirmation-v1", hashlib.sha256).digest()
    return hmac.new(key, normalise_address(email).encode("utf-8"), hashlib.sha256).hexdigest()


# A name as people write it: letters (any script), single spaces, hyphens,
# apostrophes. No digits, dots, slashes, colons or "@".
_NAME = re.compile(r"^[^\W\d_]+(?:[ '’-][^\W\d_]+){0,5}$")
MAX_NAME = 60


def greeting_name(name: object) -> str:
    """The visitor's name for "Guten Tag <name>,", or "" when it does not
    look like a name (the mail goes to an address the visitor chose, so it
    must not carry their text)."""
    n = " ".join(str(name or "").split())
    return n if n and len(n) <= MAX_NAME and _NAME.match(n) else ""


_LINKISH = re.compile(
    r"(://|www\.|@|\b[a-z0-9][a-z0-9-]*\.[a-z]{2,}\b|\d[\d /()+-]{5,}\d)", re.I)


def safe_business_name(business: object) -> str:
    """The business name for the subject and body, or "" when it carries a
    link, a domain, an address or a phone number (or is long): free text
    that would otherwise reach any address a visitor types."""
    b = " ".join(str(business or "").split())
    if not b or len(b) > 80 or _LINKISH.search(b):
        return ""
    return b


def _one_line(v: object, limit: int = 120) -> str:
    return " ".join(str(v or "").split())[:limit]


def eur_whole(v) -> str:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return ""
    return f"{n:,}".replace(",", ".") + " €"


def subject(business: str) -> str:
    biz = safe_business_name(business)
    return f"Ihre Anfrage bei {biz}" if biz else "Ihre Anfrage ist angekommen"


def body(*, visitor_name: str, business: str, reference: str, label: Optional[str],
         via_contact: bool, answers: Optional[list[dict]] = None,
         shown: Optional[dict] = None, vat_note: Optional[str] = None,
         validity_note: Optional[str] = None, public_contact: Optional[dict] = None) -> str:
    named = safe_business_name(business)
    # Each phrase with the name, or its neutral form when the name is not used.
    w = {
        "bei": f" bei {named}" if named else "",
        "subj": named or "Der Betrieb",
        "acc": named or "den Betrieb",
        "website": f"die Website von {named}" if named else "die Website eines Betriebs",
        "für": named or "den Betrieb",
    }
    name = greeting_name(visitor_name)
    lines = [f"Guten Tag {name}," if name else "Guten Tag,", "",
             f"vielen Dank für Ihre Anfrage{w['bei']}. Sie ist angekommen.", ""]
    if via_contact:
        lines.append("Ihre Anfrage: Nachricht über das Kontaktformular")
    else:
        lines.append(f"Ihre Anfrage: {_one_line(label)}")
    lines.append(f"Ihre Anfragenummer: {reference}")
    shown_answers = [a for a in (answers or []) if a.get("label") and a.get("value_label") not in (None, "")]
    if shown_answers:
        lines += ["", "Ihre Angaben:"]
        for a in shown_answers[:MAX_ANSWER_LINES]:
            lines.append(f"- {_one_line(a['label'], 80)}: {_one_line(a['value_label'], 60)}")
    if shown and shown.get("low_gross") is not None and shown.get("high_gross") is not None:
        lo, hi = eur_whole(shown["low_gross"]), eur_whole(shown["high_gross"])
        lines += ["", f"Im Rechner angezeigte Schätzung: {lo} – {hi}"
                  + (f" ({vat_note})" if vat_note else "") + "."]
        if validity_note:
            lines.append(validity_note)
    lines += ["", f"{w['subj']} meldet sich bei Ihnen, um die Details zu klären."]
    pc = public_contact or {}
    reach = [x for x in (f"Telefon {_one_line(pc.get('phone'), 40)}" if pc.get("phone") else "",
                         f"E-Mail {_one_line(pc.get('email'), 120)}" if pc.get("email") else "") if x]
    if reach:
        lines.append(f"So erreichen Sie {w['acc']}: " + ", ".join(reach) + ".")
    lines += ["", f"Diese E-Mail wurde automatisch gesendet, weil über {w['website']} eine "
              "Anfrage mit dieser E-Mail-Adresse gestellt wurde. Wenn Sie das nicht "
              "waren, können Sie diese E-Mail ignorieren.",
              f"Gesendet über ServiceMarket im Auftrag von {w['für']}." if named
              else "Gesendet über ServiceMarket im Auftrag des Betriebs."]
    return "\n".join(lines) + "\n"


async def _reserve(pro_id: str, rhash: str) -> tuple[Optional[str], str]:
    """Count and record one mail for this recipient and business,
    atomically. Returns (row id, "") or (None, reason) with reason
    'rate_limited' (the recipient) or 'business_limited' (nothing recorded
    then). The two locks are always taken in this order: business, then
    recipient."""
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"enq-confirm-pro:{pro_id}")
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"enq-confirm:{rhash}")
        n = await con.fetchval(
            "select count(*) from enquiry_confirmations "
            "where pro_id = $1 and created_at > now() - interval '1 day'", pro_id)
        if int(n or 0) >= MAX_PER_BUSINESS_DAY:
            return None, "business_limited"
        n = await con.fetchval(
            "select count(*) from enquiry_confirmations "
            "where recipient_hash = $1 and created_at > now() - $2::interval",
            rhash, RECIPIENT_WINDOW)
        if int(n or 0) >= MAX_PER_RECIPIENT:
            return None, "rate_limited"
        rid = await con.fetchval(
            "insert into enquiry_confirmations (pro_id, recipient_hash) values ($1, $2) returning id",
            pro_id, rhash)
    return str(rid), ""


async def _release(rid: str, pro_id: str) -> None:
    """Give a slot back: the mail certainly did not go out."""
    await pg.execute("delete from enquiry_confirmations where id = $1 and pro_id = $2", rid, pro_id)


async def business_reply_to(pro_id: str, public_email: Optional[str]) -> Optional[str]:
    """The Reply-To: the public contact address, only when it is the
    account's confirmed login address; else None (module docstring)."""
    pub = str(public_email or "").strip().lower()
    if not pub:
        return None
    row = await pg.fetchrow(
        "select lower(u.email::text) as email, coalesce(u.is_email_verified, false) as verified "
        "from pro_profiles p join users u on u.id = p.user_id "
        "where p.id = $1 and u.deleted_at is null", pro_id)
    if row and row["verified"] and row["email"] == pub:
        return pub
    return None


async def send(*, secret: str, pro_id: str, contact: dict, business: str, reference: str,
               label: Optional[str], via_contact: bool, answers: Optional[list[dict]] = None,
               shown: Optional[dict] = None, vat_note: Optional[str] = None,
               validity_note: Optional[str] = None,
               public_contact: Optional[dict] = None) -> str:
    """Send the confirmation if it may be sent. Returns what happened:
    'sent', 'no_email', 'spam', 'rate_limited', 'business_limited', 'off'
    (no mailer) or the mailer's failure status. A send that certainly did
    not go out (REFUSED) gives its slot back. Never raises: the enquiry is
    stored either way."""
    try:
        email = str(contact.get("email") or "").strip().lower()
        if not email:
            return "no_email"
        if looks_like_spam(contact):
            return "spam"
        if not mailer.configured():
            logger.info("enquirer confirmation not sent: no mailer configured")
            return "off"
        rid, refused = await _reserve(pro_id, recipient_hash(secret, email))
        if not rid:
            logger.info("enquirer confirmation not sent: %s (business %s)", refused, pro_id)
            return refused
        text = body(visitor_name=contact.get("name") or "", business=business,
                    reference=reference, label=label, via_contact=via_contact,
                    answers=answers, shown=shown, vat_note=vat_note,
                    validity_note=validity_note, public_contact=public_contact)
        reply_to = await business_reply_to(pro_id, (public_contact or {}).get("email"))
        try:
            status = await asyncio.wait_for(
                mailer.send_status(to=email, subject=subject(business), text=text, reply_to=reply_to),
                timeout=SEND_TIMEOUT)
        except asyncio.TimeoutError:
            status = mailer.UNCLEAR  # it may have gone out: keep the slot
        if status in (mailer.REFUSED, mailer.OFF):
            await _release(rid, pro_id)
        return status
    except Exception:  # noqa: BLE001 — never undo or fail the enquiry
        logger.exception("enquirer confirmation failed (business %s)", pro_id)
        return "error"


async def purge(days: int = 2) -> int:
    """Rate-limit rows older than `days` (daily run)."""
    return int(await pg.fetchval(
        "with d as (delete from enquiry_confirmations "
        "where created_at < now() - make_interval(days => $1) returning 1) "
        "select count(*) from d", days) or 0)
