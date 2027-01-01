"""Documents sent by the platform: "Per E-Mail senden" for a quote, an
invoice (also a Storno or a Schlussrechnung) and a payment reminder
(go-live Wave 2, package W2-DOCS; migration 101).

The mail goes to the customer's e-mail address with the document's PDF
attached (the same PDF the download serves: services/quote_pdf.build_for_pro,
the archived copy of an issued invoice), a short German text the business can
edit, and a fixed line under it that says who sent it through ServiceMarket.

    From      the platform sender, with the business name as display name
              (MAIL_FROM stays the address: SPF and DKIM keep matching)
    Reply-To  the business's confirmed address: its login address, only
              while users.is_email_verified (the rule of the enquirer
              confirmation, services/enquirer_confirmation.business_reply_to:
              an unconfirmed address is never used)

Refused, with a code and a German message (`Refused`):

    wrong_state        a draft quote or invoice; a reminder the ladder does
    reminder_refused   not allow (repositories/invoices.check_reminder) or
    not_due            for an invoice not yet due
    cancelled          an invoice a Storno cancelled (the Storno itself
                       may be mailed)
    no_customer_email  the customer has no e-mail address, or the customer
                       was deleted
    not_confirmed      the business has not confirmed its own address
    mailer_off         no mailer configured (503)
    rate_limited       more than MAX_PER_HOUR mails of this business in the
                       last hour (429)
    in_flight          the same document is being sent right now

Every attempt is a row in document_deliveries ("Gesendet am … an …" on the
quote, invoice and reminder screens). One press of "Senden" carries an
idempotency key from the browser: a double click or a retried request finds
the row of the first and sends nothing (unique index, and the reservation
runs under a lock per business, which also makes the hourly count exact).
Sending again is a new press, a new key, a new row. A key that comes back
with another subject or text is refused (key_reused): an edited message is
never answered with the row of the earlier one.

A row leaves 'sending' in a finally block, also when the request is
cancelled ('unclear', the mail may have gone). A row still 'sending' after
IN_FLIGHT (the process died) reads as 'unclear' in the log and is turned
into 'unclear' by the business's next send.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional

from db import pg
from services import mailer

logger = logging.getLogger(__name__)

KINDS = ("quote", "invoice", "reminder", "visit")
# Mails about a job, without a PDF (migration 114): the appointment of a
# maintenance visit, and a request for a review. 'review' is not in KINDS:
# it goes out only through services/review_request, which asks for the
# customer's consent first.
JOB_KINDS = ("visit", "review")
# The column of document_deliveries a mail of each kind points at.
_COL = {"quote": "quote_id", "visit": "job_id", "review": "job_id"}


def _col(kind: str) -> str:
    return _COL.get(kind, "invoice_id")


# A quote goes out by mail once it is on the customer's page.
QUOTE_SENDABLE = ("sent", "viewed", "negotiating", "accepted")
MAX_SUBJECT = 200
MAX_TEXT = 8000
IN_FLIGHT = timedelta(minutes=2)
# The provider call; the browser waits for the answer.
SEND_TIMEOUT = 25.0
_KEY = re.compile(r"^[A-Za-z0-9_-]{8,100}$")

INVOICE_LABELS = {"standard": "Rechnung", "abschlag": "Abschlagsrechnung",
                  "schluss": "Schlussrechnung", "storno": "Stornorechnung",
                  "correction": "Rechnungskorrektur"}
REMINDER_SUBJECTS = {"reminder": "Zahlungserinnerung", "first": "1. Mahnung",
                     "second": "2. Mahnung"}
# The dunning texts the app already offers (translations overdue_body_*, de).
REMINDER_BODIES = {
    "reminder": ("unsere Rechnung {number} über {amount} war am {due} fällig. Möglicherweise "
                 "ist sie untergegangen — bitte prüfen Sie das kurz. Sollte die Zahlung bereits "
                 "unterwegs sein, betrachten Sie diese Nachricht als gegenstandslos."),
    "first": ("unsere Rechnung {number} über {amount} ist seit {days} Tagen überfällig. Wir "
              "bitten Sie, den Betrag innerhalb der nächsten 7 Tage zu überweisen."),
    "second": ("unsere Rechnung {number} über {amount} ist seit {days} Tagen überfällig und "
               "wurde bereits angemahnt. Wir bitten Sie um Zahlung innerhalb von 7 Tagen. "
               "Andernfalls behalten wir uns weitere Schritte vor."),
}

# Shown in the log; the codes are what the screen translates.
STATUSES = ("sending", "sent", "delivered", "failed", "unclear", "bounced", "complained")


def max_per_hour() -> int:
    """Mails of one business per sliding hour (DOC_MAIL_MAX_PER_HOUR)."""
    try:
        return max(1, int(os.environ.get("DOC_MAIL_MAX_PER_HOUR") or 30))
    except ValueError:
        return 30


class Refused(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message

    def body(self) -> dict:
        return {"code": self.code, "message": self.message}


@dataclass
class Doc:
    kind: str
    pro_id: str
    doc_id: str
    label: str
    number: Optional[str]
    to: Optional[str]
    business: str
    reply_to: Optional[str]
    subject: str
    text: str
    attachment_name: Optional[str]
    level: Optional[str] = None
    portal_url: Optional[str] = None
    row: dict = field(default_factory=dict)
    refusal: Optional[Refused] = None


# ── formatting ─────────────────────────────────────────────────────────

def eur(v: Any) -> str:
    """1.234,56 €"""
    d = Decimal(str(v or 0))
    return f"{d:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def de_date(v: Any) -> str:
    if isinstance(v, datetime):
        v = v.date()
    return v.strftime("%d.%m.%Y") if isinstance(v, date) else ""


def one_line(v: Any, limit: int = 120) -> str:
    return " ".join(str(v or "").split())[:limit]


def footer(business: str, reply_to: Optional[str]) -> str:
    """The fixed lines under every document mail (not editable)."""
    who = one_line(business, 80) or "dem Betrieb"
    out = f"Gesendet über ServiceMarket im Auftrag von {who}."
    if reply_to:
        out += f" Antworten auf diese E-Mail gehen an {reply_to}."
    return "-- \n" + out


def compose(doc: Doc, subject: str, text: str) -> dict:
    """Exactly what goes out: the preview shows this, the send sends it."""
    return {
        "from": mailer.from_header(mailer.clean_display_name(doc.business) or None),
        "reply_to": doc.reply_to,
        "to": doc.to,
        "subject": subject,
        "text": text.rstrip() + "\n\n" + footer(doc.business, doc.reply_to) + "\n",
        "attachment": ({"filename": doc.attachment_name, "content_type": "application/pdf"}
                       if doc.attachment_name else None),
    }


def clean_subject(v: Any) -> str:
    # One line of printable characters: whitespace runs become one space,
    # anything else that is not printable (NUL, ESC, U+2028) is dropped.
    s = " ".join("".join(ch if ch.isprintable() else " " if ch.isspace() else ""
                         for ch in str(v or "")).split())
    if not s:
        raise Refused(422, "bad_subject", "Bitte einen Betreff eingeben.")
    if len(s) > MAX_SUBJECT:
        raise Refused(422, "bad_subject", f"Der Betreff ist zu lang (höchstens {MAX_SUBJECT} Zeichen).")
    return s


def clean_text(v: Any) -> str:
    t = str(v or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    t = "".join(ch for ch in t if ch == "\n" or ch == "\t" or ch.isprintable())
    if not t:
        raise Refused(422, "bad_text", "Bitte einen Text eingeben.")
    if len(t) > MAX_TEXT:
        raise Refused(422, "bad_text", f"Der Text ist zu lang (höchstens {MAX_TEXT} Zeichen).")
    return t


def greeting(name: Optional[str], formal: bool = False) -> str:
    n = one_line(name, 80)
    if formal:
        return f"Sehr geehrte/r {n}," if n else "Sehr geehrte Damen und Herren,"
    return f"Guten Tag {n}," if n else "Guten Tag,"


def file_part(number: Optional[str]) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(number or "")).strip("-") or "entwurf"


# ── loading a document ─────────────────────────────────────────────────

async def ready() -> bool:
    """Whether migration 101 is applied."""
    try:
        return bool(await pg.fetchval("select to_regclass('document_deliveries') is not null"))
    except Exception:  # noqa: BLE001
        return False


async def jobs_ready() -> bool:
    """Whether migration 114 is applied: mails about a job have a column."""
    try:
        return bool(await pg.fetchval(
            "select exists (select 1 from information_schema.columns where table_schema = 'public' "
            "and table_name = 'document_deliveries' and column_name = 'job_id')"))
    except Exception:  # noqa: BLE001
        return False


async def business_of(pro_id: str) -> dict:
    """Name, IBAN and the confirmed address (or None) of the business."""
    row = await pg.fetchrow(
        "select p.business_name, p.bank_iban, p.bank_bic, p.bank_account_holder, "
        "u.name as owner_name, lower(u.email::text) as email, "
        "coalesce(u.is_email_verified, false) as verified "
        "from pro_profiles p join users u on u.id = p.user_id "
        "where p.id = $1 and u.deleted_at is null", pro_id) or {}
    row = dict(row)
    row["confirmed"] = mailer.clean_reply_to(row.get("email")) if row.get("verified") else None
    row["name"] = one_line(row.get("business_name"), 120) or one_line(row.get("owner_name"), 120)
    return row


def _common_refusal(to: Optional[str], biz: dict) -> Optional[Refused]:
    if not to:
        return Refused(409, "no_customer_email",
                       "Für diesen Kunden ist keine E-Mail-Adresse gespeichert. Bitte zuerst "
                       "beim Kunden eine E-Mail-Adresse eintragen.")
    if not biz.get("confirmed"):
        return Refused(409, "not_confirmed",
                       "Bitte zuerst Ihre eigene E-Mail-Adresse bestätigen (Link in der "
                       "Bestätigungs-Mail). Antworten Ihrer Kunden gehen an diese Adresse.")
    if not mailer.configured():
        return Refused(503, "mailer_off",
                       "Der E-Mail-Versand ist auf dieser Plattform noch nicht eingerichtet. "
                       "Bitte das PDF herunterladen und selbst senden.")
    return None


def job_refusal(to: Optional[str], biz: dict) -> Optional[Refused]:
    """_common_refusal for a mail about a job, which has no PDF to send
    oneself: the text can be copied."""
    r = _common_refusal(to, biz)
    if r and r.code == "mailer_off":
        return Refused(r.status, r.code,
                       "Der E-Mail-Versand ist auf dieser Plattform noch nicht eingerichtet. "
                       "Bitte den Text kopieren und selbst senden.")
    return r


def _portal(base_url: str, token: Optional[str]) -> Optional[str]:
    return f"{base_url.rstrip('/')}/p/{token}" if token and base_url else None


async def _quote(pro_id: str, quote_id: str, base_url: str, biz: dict) -> Doc:
    from repositories import quotes as quotes_repo
    # The mailed quote links to the page where it can be accepted only while
    # it can be (the PDF's QR code uses the same set, PORTAL_STATUSES): an
    # accepted quote's mail carries no "ansehen und annehmen" line.
    from services.quote_pdf import PORTAL_STATUSES, file_name
    q = await quotes_repo.get(pro_id, quote_id)
    if not q:
        raise LookupError("Quote not found")
    # The address of a customer the business has not deleted (quotes_repo
    # joins deleted customers too, for the editor's history).
    to = mailer.clean_reply_to(await pg.fetchval(
        "select c.email::text from quotes q join customers c on c.id = q.customer_id "
        "and c.pro_id = q.pro_id and c.deleted_at is null where q.id = $1 and q.pro_id = $2",
        quote_id, pro_id))
    portal = _portal(base_url, q.get("share_token")) if q.get("status") in PORTAL_STATUSES else None
    number = q.get("quote_number")
    title = one_line(q.get("title") or q.get("job_title"), 120)
    subject = " · ".join(x for x in (" ".join(x for x in ("Angebot", number) if x), title) if x)
    lines = [greeting(q.get("customer_name")), "",
             "anbei erhalten Sie unser Angebot"
             + (f" {number}" if number else "") + (f" „{title}“" if title else "")
             + f" über {eur(q.get('gross_total'))}."]
    if portal:
        lines += ["", "Hier können Sie es auch online ansehen und annehmen:", portal]
    lines += ["", "Mit freundlichen Grüßen", biz.get("name") or ""]
    doc = Doc(kind="quote", pro_id=pro_id, doc_id=str(q["id"]), label="Angebot", number=number,
              to=to, business=biz.get("name") or "", reply_to=biz.get("confirmed"),
              subject=subject, text="\n".join(lines).rstrip(), attachment_name=file_name(q),
              portal_url=portal, row=q)
    if q.get("status") not in QUOTE_SENDABLE:
        doc.refusal = Refused(409, "wrong_state",
                              "Ein Angebot kann per E-Mail gesendet werden, sobald es gesendet "
                              "ist. Bitte zuerst „Senden“ wählen.")
    else:
        doc.refusal = _common_refusal(to, biz)
    return doc


async def _invoice_row(pro_id: str, invoice_id: str) -> tuple[dict, dict]:
    from repositories import invoices as inv_repo
    inv = await inv_repo.get(pro_id, invoice_id)
    if not inv:
        raise LookupError("Invoice not found")
    extra = await pg.fetchrow(
        """
        select c.email::text as customer_email, c.name as customer_name,
               j.share_token, o.invoice_number as storno_of_number
          from invoices i
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
                and c.deleted_at is null
          left join jobs j on j.id = i.job_id and j.pro_id = i.pro_id and j.deleted_at is null
          left join invoices o on o.id = i.storno_of_id and o.pro_id = i.pro_id
         where i.id = $1 and i.pro_id = $2
        """, invoice_id, pro_id) or {}
    snap = inv.get("customer_snapshot")
    if isinstance(snap, str):
        import json
        try:
            snap = json.loads(snap or "{}")
        except ValueError:
            snap = {}
    name = ((snap or {}).get("name") if isinstance(snap, dict) else None) or extra.get("customer_name")
    return inv, {**dict(extra), "name": name}


async def _invoice(pro_id: str, invoice_id: str, base_url: str, biz: dict) -> Doc:
    inv, extra = await _invoice_row(pro_id, invoice_id)
    label = INVOICE_LABELS.get(str(inv.get("type")), "Rechnung")
    number = inv.get("invoice_number")
    to = mailer.clean_reply_to(extra.get("customer_email"))
    issued = inv.get("status") != "draft"
    cancelled = inv.get("status") == "cancelled" or bool(inv.get("cancelled_at"))
    portal = _portal(base_url, extra.get("share_token")) if issued and not cancelled else None
    lines = [greeting(extra.get("name")), ""]
    if inv.get("type") == "storno":
        lines.append(f"anbei erhalten Sie unsere Stornorechnung {number or ''}".rstrip() + "."
                     + (f" Sie storniert unsere Rechnung {extra['storno_of_number']}."
                        if extra.get("storno_of_number") else ""))
    else:
        lines.append(f"anbei erhalten Sie unsere {label} {number or ''}".rstrip()
                     + f" über {eur(inv.get('gross_total'))}.")
        if (not cancelled and inv.get("due_date")
                and Decimal(str(inv.get("outstanding") or 0)) > 0):
            lines.append(f"Bitte überweisen Sie den offenen Betrag bis {de_date(inv['due_date'])}.")
    if portal:
        lines += ["", "Ihre Unterlagen und die Zahlungsdetails finden Sie auch hier:", portal]
    lines += ["", "Mit freundlichen Grüßen", biz.get("name") or ""]
    doc = Doc(kind="invoice", pro_id=pro_id, doc_id=str(inv["id"]), label=label, number=number,
              to=to, business=biz.get("name") or "", reply_to=biz.get("confirmed"),
              subject=" ".join(x for x in (label, number) if x),
              text="\n".join(lines).rstrip(),
              attachment_name=f"{label}-{file_part(number)}.pdf", portal_url=portal, row=inv)
    if not issued:
        doc.refusal = Refused(409, "wrong_state",
                              "Eine Rechnung kann erst nach dem Ausstellen per E-Mail gesendet werden.")
    elif cancelled:
        doc.refusal = Refused(409, "cancelled",
                              "Diese Rechnung ist storniert. Bitte stattdessen die Stornorechnung "
                              "senden.")
    else:
        doc.refusal = _common_refusal(to, biz)
    return doc


async def _reminder(pro_id: str, invoice_id: str, level: Optional[str], base_url: str,
                    biz: dict) -> Doc:
    from repositories import invoices as inv_repo
    from services import local_time
    inv, extra = await _invoice_row(pro_id, invoice_id)
    if level is None:
        level = await inv_repo.reminder_level_now(pro_id, invoice_id)
    if level not in REMINDER_SUBJECTS:
        raise Refused(422, "bad_level", "Unbekannte Mahnstufe.")
    number = inv.get("invoice_number")
    to = mailer.clean_reply_to(extra.get("customer_email"))
    today = local_time.today(inv.get("invoice_country"))
    due = inv.get("due_date")
    days = (today - due).days if isinstance(due, date) else 0
    portal = _portal(base_url, extra.get("share_token"))
    body = REMINDER_BODIES[level].format(number=number or "", amount=eur(inv.get("outstanding")),
                                         due=de_date(due), days=days)
    lines = [greeting(extra.get("name"), formal=True), "", body]
    if biz.get("bank_iban"):
        lines += ["", f"Bankverbindung: {biz['bank_iban']}"
                  + (f" ({one_line(biz.get('bank_account_holder'), 80)})"
                     if biz.get("bank_account_holder") else "")]
        if biz.get("bank_bic"):
            lines.append(f"BIC: {biz['bank_bic']}")
        lines.append(f"Verwendungszweck: {number or ''}")
    if portal:
        lines += ["", f"Zahlungsdetails und QR-Code: {portal}"]
    lines += ["", "Mit freundlichen Grüßen", biz.get("name") or ""]
    doc = Doc(kind="reminder", pro_id=pro_id, doc_id=str(inv["id"]),
              label=REMINDER_SUBJECTS[level], number=number, to=to,
              business=biz.get("name") or "", reply_to=biz.get("confirmed"),
              subject=f"{REMINDER_SUBJECTS[level]}: {number or ''}".rstrip(": "),
              text="\n".join(lines).rstrip(),
              attachment_name=f"{INVOICE_LABELS.get(str(inv.get('type')), 'Rechnung')}-{file_part(number)}.pdf",
              level=level, portal_url=portal, row=inv)
    try:
        await inv_repo.check_reminder(pro_id, invoice_id, level)
    except ValueError as e:
        doc.refusal = Refused(409, "reminder_refused", str(e))
        return doc
    if not isinstance(due, date) or due >= today:
        doc.refusal = Refused(409, "not_due", "Diese Rechnung ist noch nicht überfällig.")
        return doc
    doc.refusal = _common_refusal(to, biz)
    return doc


async def load(pro_id: str, kind: str, doc_id: str, *, level: Optional[str] = None,
               base_url: str = "") -> Doc:
    """The document of this business, with its default subject and text and
    the first reason it may not be sent (doc.refusal). LookupError when it
    is not this business's document."""
    if kind not in KINDS:
        raise LookupError("Unknown document")
    biz = await business_of(pro_id)
    if kind == "quote":
        return await _quote(pro_id, doc_id, base_url, biz)
    if kind == "invoice":
        return await _invoice(pro_id, doc_id, base_url, biz)
    if kind == "visit":
        from services import visit_reminders
        return await visit_reminders.document(pro_id, doc_id, biz)
    return await _reminder(pro_id, doc_id, level, base_url, biz)


async def render_pdf(doc: Doc, *, base_url: str, user_id: Optional[str]) -> bytes:
    """The document's PDF: the quote as the download renders it, the
    archived copy of the issued invoice (a reminder carries its invoice)."""
    if doc.kind == "quote":
        from services.quote_pdf import build_for_pro
        pdf, _ = await build_for_pro(doc.pro_id, doc.row, base_url=base_url)
        return pdf
    from services import invoice_archive as archive
    pdf, _ = await archive.document(doc.row, "pdf", archive.pdf_renderer(doc.row), user_id=user_id)
    return pdf


# ── the log ────────────────────────────────────────────────────────────

_STALE = f"interval '{int(IN_FLIGHT.total_seconds())} seconds'"
# A row still 'sending' after IN_FLIGHT lost its request (the process died):
# whether the mail went out is not known, so the log says 'unclear'.
STATUS_SQL = (f"case when d.status = 'sending' and d.created_at < now() - {_STALE} "
              "then 'unclear' else d.status end")
LOG_COLUMNS = ("d.id::text as id, d.doc_type, d.reminder_level, d.doc_number, d.recipient, "
               f"d.reply_to, d.subject, d.attachment_name, {STATUS_SQL} as status, d.error, "
               "d.created_at, d.finished_at, d.event_at, u.name as sent_by_name")


async def deliveries(pro_id: str, kind: str, doc_id: str) -> list[dict]:
    """The log of one document, newest first: a quote's mails, or an
    invoice's (its reminders included)."""
    col = _col(kind)
    # A job has mails of two kinds; a visit's log lists only its own.
    only = f"and d.doc_type = '{kind}' " if kind in JOB_KINDS else ""
    return await pg.fetch(
        f"select {LOG_COLUMNS} from document_deliveries d "
        "left join users u on u.id = d.sent_by "
        f"where d.pro_id = $1 and d.{col}::text = $2 {only}order by d.created_at desc limit 100",
        pro_id, str(doc_id))


def _same_press(row: dict, doc: Doc, msg: dict) -> None:
    """The row of an earlier request with this key belongs to this press
    only for the same document and the same message; otherwise the key was
    reused (an edited text must be sent, not answered with the old row)."""
    col = _col(doc.kind)
    if str(row.get(col) or "") != doc.doc_id or row.get("doc_type") != doc.kind:
        raise Refused(409, "key_reused", "Bitte das Fenster schließen und erneut öffnen.")
    if row.get("subject") != msg["subject"] or row.get("body") != msg["text"]:
        raise Refused(409, "key_reused",
                      "Betreff oder Text wurden nach dem Senden geändert. Bitte das Fenster "
                      "schließen und erneut öffnen.")


async def _reserve(doc: Doc, msg: dict, *, key: str, user_id: Optional[str]) -> tuple[dict, bool]:
    """Insert the 'sending' row, or find the row of the same press. Under a
    lock per business: the in-flight check and the hourly count cannot be
    passed by parallel requests."""
    col = _col(doc.kind)
    async with pg.transaction() as con:
        await con.execute("select pg_advisory_xact_lock(hashtext($1))", f"docmail:{doc.pro_id}")
        # Rows whose request died while 'sending' (see the module text).
        await con.execute(
            "update document_deliveries set status = 'unclear', "
            "error = coalesce(error, 'no answer recorded'), finished_at = now() "
            f"where pro_id = $1 and status = 'sending' and created_at < now() - {_STALE}",
            doc.pro_id)
        same = await con.fetchrow(
            "select * from document_deliveries where pro_id = $1 and idempotency_key = $2",
            doc.pro_id, key)
        if same:
            same = dict(same)
            _same_press(same, doc, msg)
            return same, True
        busy = await con.fetchval(
            f"select 1 from document_deliveries where pro_id = $1 and {col} = $2 "
            "and doc_type = $3 and status = 'sending' and created_at > now() - $4::interval limit 1",
            doc.pro_id, doc.doc_id, doc.kind, IN_FLIGHT)
        if busy:
            raise Refused(409, "in_flight",
                          "Diese E-Mail wird gerade gesendet. Bitte einen Moment warten.")
        n = await con.fetchval(
            "select count(*) from document_deliveries where pro_id = $1 "
            "and created_at > now() - interval '1 hour'", doc.pro_id)
        limit = max_per_hour()
        if int(n or 0) >= limit:
            raise Refused(429, "rate_limited",
                          f"Höchstens {limit} E-Mails pro Stunde. Bitte später erneut versuchen.")
        row = await con.fetchrow(
            f"""
            insert into document_deliveries
              (pro_id, doc_type, {col}, reminder_level, doc_number, recipient, reply_to,
               subject, body, attachment_name, sent_by, idempotency_key)
            values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            returning *
            """, doc.pro_id, doc.kind, doc.doc_id, doc.level, doc.number, msg["to"],
            msg["reply_to"], msg["subject"], msg["text"], doc.attachment_name, user_id, key)
    return dict(row), False


_OUTCOME = {mailer.SENT: "sent", mailer.REFUSED: "failed", mailer.OFF: "failed",
            mailer.UNCLEAR: "unclear"}


async def _log_row(pro_id: str, delivery_id: Any) -> dict:
    out = await pg.fetchrow(
        f"select {LOG_COLUMNS} from document_deliveries d left join users u on u.id = d.sent_by "
        "where d.id = $1 and d.pro_id = $2", delivery_id, pro_id)
    return dict(out or {})


async def _finish(row: dict, doc: Doc, result: "mailer.Result") -> str:
    status = _OUTCOME.get(result.status, "failed")
    await pg.execute(
        "update document_deliveries set status = $3, error = $4, provider = $5, "
        "provider_message_id = $6, message_id = $7, finished_at = now() "
        "where id = $1 and pro_id = $2 and status = 'sending'",
        row["id"], doc.pro_id, status, (result.error or None) and str(result.error)[:200],
        result.provider, result.provider_id, result.message_id)
    return status


async def send(doc: Doc, *, subject: Any, text: Any, key: Any, base_url: str,
               user_id: Optional[str]) -> tuple[dict, bool]:
    """Send `doc` with the business's subject and text. Returns (the log
    row, whether it is the row of an earlier press with the same key).
    Raises Refused."""
    key = str(key or "")
    if not _KEY.match(key):
        raise Refused(422, "bad_key", "Bitte das Fenster schließen und erneut öffnen.")
    msg = compose(doc, clean_subject(subject), clean_text(text))
    existing = await pg.fetchrow(
        "select d.* from document_deliveries d where d.pro_id = $1 and d.idempotency_key = $2", doc.pro_id, key)
    if existing:
        # The same press again: nothing is checked or sent a second time.
        _same_press(dict(existing), doc, msg)
        return await _log_row(doc.pro_id, existing["id"]), True
    if doc.refusal:
        raise doc.refusal
    # Reserve first: a business over its hourly limit, or a second press
    # while one is in flight, makes the server render no PDF.
    row, dup = await _reserve(doc, msg, key=key, user_id=user_id)
    if dup:
        return await _log_row(doc.pro_id, row["id"]), True
    result: Optional[mailer.Result] = None
    finished = False
    try:
        try:
            pdf = (await render_pdf(doc, base_url=base_url, user_id=user_id)
                   if doc.attachment_name else None)
        except Exception as exc:  # noqa: BLE001 — recorded as a failed send
            logger.exception("document mail %s: PDF failed", row["id"])
            result = mailer.Result(mailer.REFUSED, error=f"pdf: {type(exc).__name__}")
        else:
            try:
                result = await asyncio.wait_for(mailer.deliver(
                    to=msg["to"], subject=msg["subject"], text=msg["text"],
                    reply_to=msg["reply_to"], idempotency_key=f"doc-{row['id']}",
                    attachments=([mailer.Attachment(doc.attachment_name, pdf, "application/pdf")]
                                 if doc.attachment_name else None),
                    from_name=mailer.clean_display_name(doc.business) or None),
                    timeout=SEND_TIMEOUT)
            except asyncio.TimeoutError:
                result = mailer.Result(mailer.UNCLEAR, error="timeout")
            except Exception as exc:  # noqa: BLE001 — the row must not stay 'sending'
                logger.exception("document mail %s failed", row["id"])
                result = mailer.Result(mailer.UNCLEAR, error=type(exc).__name__)
        status = await _finish(row, doc, result)
        finished = True
    finally:
        if not finished:
            # Cancelled (the client went away, the worker stopped) or the
            # update itself failed: the mail may have gone, so 'unclear',
            # never a row that stays 'sending'.
            try:
                await asyncio.shield(_finish(
                    row, doc, result or mailer.Result(mailer.UNCLEAR, error="interrupted")))
            except BaseException:  # noqa: BLE001 — the first error is the one raised
                logger.exception("document mail %s: could not record the outcome", row["id"])
    if doc.kind == "reminder" and status == "sent":
        # The ladder moves as with "Als gesendet markieren".
        from repositories import invoices as inv_repo
        try:
            await inv_repo.record_reminder(doc.pro_id, doc.doc_id, level=doc.level, channel="email")
        except (LookupError, ValueError) as e:
            logger.warning("reminder mailed but not recorded (%s): %s", doc.doc_id, e)
    return await _log_row(doc.pro_id, row["id"]), False


# ── provider events (bounces, complaints) ──────────────────────────────

# What a provider event makes of a row; None leaves the status.
EVENT_STATUS = {"email.delivered": "delivered", "email.bounced": "bounced",
                "email.complained": "complained", "email.failed": "failed",
                "email.delivery_delayed": None, "email.sent": None}
# A row never moves back from these.
FINAL = ("bounced", "complained")


async def apply_event(event_type: str, provider_id: str, *, detail: Optional[str] = None,
                      at: Optional[datetime] = None) -> int:
    """Mark the row the provider's message id belongs to. Returns how many
    rows changed (0 for an id that is not a document mail)."""
    if event_type not in EVENT_STATUS or not provider_id:
        return 0
    status = EVENT_STATUS[event_type]
    at = at or datetime.now(timezone.utc)
    if status is None:
        r = await pg.execute(
            "update document_deliveries set event_at = $2, error = coalesce($3, error) "
            "where provider_message_id = $1", provider_id, at, detail)
    elif status == "delivered":
        r = await pg.execute(
            "update document_deliveries set status = 'delivered', event_at = $2 "
            "where provider_message_id = $1 and status in ('sending', 'sent', 'unclear')",
            provider_id, at)
    else:
        r = await pg.execute(
            "update document_deliveries set status = $2, event_at = $3, "
            "error = coalesce($4, error) "
            "where provider_message_id = $1 and status <> all($5::text[])",
            provider_id, status, at, detail, list(FINAL) if status != "complained" else ["complained"])
    try:
        return int(str(r).rsplit(" ", 1)[-1])
    except ValueError:
        return 0


# A mail whose provider id is not stored yet: the provider answered, the
# row's UPDATE has not run. An event for it in that moment matches nothing.
EVENT_GRACE = timedelta(minutes=1)


async def sending_recently() -> bool:
    """Whether some document mail is between the provider's answer and its
    UPDATE (a 'sending' row younger than EVENT_GRACE). The webhook then
    answers an unmatched event with a status the provider retries."""
    return bool(await pg.fetchval(
        "select 1 from document_deliveries where status = 'sending' "
        "and created_at > now() - $1::interval limit 1", EVENT_GRACE))
