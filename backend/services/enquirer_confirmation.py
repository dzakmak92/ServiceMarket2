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
    cannot be used to flood one mailbox. Only a salted hash of the address
    is kept for that (migration 100, `enquiry_confirmations`);
  * a mailer is configured (otherwise logged, and nothing else happens).

What it says is built only from what the business and the catalogue
control, plus the visitor's own name: the Leistung's catalogue label, the
answers in catalogue words, the reference, and a price only if the visitor
was shown one (the signed estimate_ref), with the same "unverbindlich" note
the widget shows. The visitor's free-text message is never repeated, so the
mail cannot be used to deliver someone else's text to a stranger.

Reply-To is the business's login address, only once that address is
confirmed (services/email_verification); otherwise answers go to the
platform's sender, and the body names the business's public contact.
"""
from __future__ import annotations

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
MAX_ANSWER_LINES = 12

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


def recipient_hash(secret: str, email: str) -> str:
    key = hmac.new(secret.encode("utf-8"), b"enquirer-confirmation-v1", hashlib.sha256).digest()
    return hmac.new(key, email.strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()


def _one_line(v: object, limit: int = 120) -> str:
    return " ".join(str(v or "").split())[:limit]


def eur_whole(v) -> str:
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return ""
    return f"{n:,}".replace(",", ".") + " €"


def subject(business: str) -> str:
    biz = _one_line(business, 80)
    return f"Ihre Anfrage bei {biz}" if biz else "Ihre Anfrage ist angekommen"


def body(*, visitor_name: str, business: str, reference: str, label: Optional[str],
         via_contact: bool, answers: Optional[list[dict]] = None,
         shown: Optional[dict] = None, vat_note: Optional[str] = None,
         validity_note: Optional[str] = None, public_contact: Optional[dict] = None) -> str:
    biz = _one_line(business, 120) or "der Betrieb"
    name = _one_line(visitor_name, 80)
    lines = [f"Guten Tag {name}," if name else "Guten Tag,", "",
             f"vielen Dank für Ihre Anfrage bei {biz}. Sie ist angekommen.", ""]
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
    lines += ["", f"{biz} meldet sich bei Ihnen, um die Details zu klären."]
    pc = public_contact or {}
    reach = [x for x in (f"Telefon {_one_line(pc.get('phone'), 40)}" if pc.get("phone") else "",
                         f"E-Mail {_one_line(pc.get('email'), 120)}" if pc.get("email") else "") if x]
    if reach:
        lines.append(f"So erreichen Sie {biz}: " + ", ".join(reach) + ".")
    lines += ["", "Diese E-Mail wurde automatisch gesendet, weil über die Website von "
              f"{biz} eine Anfrage mit dieser E-Mail-Adresse gestellt wurde. Wenn Sie das nicht "
              "waren, können Sie diese E-Mail ignorieren.",
              f"Gesendet über ServiceMarket im Auftrag von {biz}."]
    return "\n".join(lines) + "\n"


async def _reserve(pro_id: str, rhash: str) -> bool:
    """Count and record one mail for this recipient, atomically. False when
    the recipient is at the limit (nothing recorded then)."""
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"enq-confirm:{rhash}")
        n = await con.fetchval(
            "select count(*) from enquiry_confirmations "
            "where recipient_hash = $1 and created_at > now() - $2::interval",
            rhash, RECIPIENT_WINDOW)
        if int(n or 0) >= MAX_PER_RECIPIENT:
            return False
        await con.execute(
            "insert into enquiry_confirmations (pro_id, recipient_hash) values ($1, $2)",
            pro_id, rhash)
    return True


async def business_reply_to(pro_id: str) -> Optional[str]:
    """The business's login address, if it is confirmed; else None."""
    row = await pg.fetchrow(
        "select u.email::text as email, coalesce(u.is_email_verified, false) as verified "
        "from pro_profiles p join users u on u.id = p.user_id "
        "where p.id = $1 and u.deleted_at is null", pro_id)
    if row and row["verified"]:
        return row["email"]
    return None


async def send(*, secret: str, pro_id: str, contact: dict, business: str, reference: str,
               label: Optional[str], via_contact: bool, answers: Optional[list[dict]] = None,
               shown: Optional[dict] = None, vat_note: Optional[str] = None,
               validity_note: Optional[str] = None,
               public_contact: Optional[dict] = None) -> str:
    """Send the confirmation if it may be sent. Returns what happened:
    'sent', 'no_email', 'spam', 'rate_limited', 'off' (no mailer) or the
    mailer's failure status. Never raises: the enquiry is stored either
    way."""
    try:
        email = str(contact.get("email") or "").strip().lower()
        if not email:
            return "no_email"
        if looks_like_spam(contact):
            return "spam"
        if not mailer.configured():
            logger.info("enquirer confirmation not sent: no mailer configured")
            return "off"
        if not await _reserve(pro_id, recipient_hash(secret, email)):
            logger.info("enquirer confirmation not sent: recipient limit reached (business %s)", pro_id)
            return "rate_limited"
        status = await mailer.send_status(
            to=email, subject=subject(business),
            text=body(visitor_name=contact.get("name") or "", business=business,
                      reference=reference, label=label, via_contact=via_contact,
                      answers=answers, shown=shown, vat_note=vat_note,
                      validity_note=validity_note, public_contact=public_contact),
            reply_to=await business_reply_to(pro_id))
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
