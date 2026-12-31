"""Asking a customer for a review (package B5-JOBS, migration 114).

The business saves its own review link in the settings. Once a job is
finished and the acceptance (Abnahme) is recorded, it can ask that customer
with a prepared, editable message: copied, by WhatsApp or by e-mail.

Nothing is ever sent by itself. An e-mail that asks for a review counts as
advertising in Austria and Germany and needs the customer's consent, so the
app mails one only when the business ticks that the customer agreed; when and
by whom is stored. Every request is logged, at most one per job unless the
business repeats it on purpose. The prepared text offers no reward and asks
for an honest opinion, and the app lists every accepted job alike: it does
not ask how satisfied the customer was first.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import asyncpg

from db import pg
from services import document_mail as dm
from services import mailer

FINISHED = ("completed", "invoiced", "closed")
CHANNELS = ("copy", "whatsapp", "email")
# How long after the acceptance Heute still offers it.
OFFER_DAYS = 30
_KEY = re.compile(r"^[A-Za-z0-9_-]{8,100}$")

_ready = False


async def ready() -> bool:
    """Whether migration 114 is applied."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval("select to_regclass('review_requests') is not null"))
        except Exception:  # noqa: BLE001
            return False
    return _ready


def message(title: Optional[str], name: Optional[str], url: str, business: str) -> tuple[str, str]:
    """(subject, text). The same for every customer."""
    what = f" „{dm.one_line(title, 120)}“" if dm.one_line(title) else ""
    lines = [dm.greeting(name), "",
             f"unser Auftrag{what} ist abgeschlossen. Danke für Ihr Vertrauen.", "",
             "Wenn Sie möchten, schreiben Sie uns eine ehrliche Bewertung. "
             "Auch Kritik hilft uns weiter:",
             url, "", "Mit freundlichen Grüßen", business or ""]
    return "Ihre Meinung zu unserer Arbeit", "\n".join(lines).rstrip()


async def _job(pro_id: str, job_id: str) -> dict:
    row = await pg.fetchrow(
        """
        select j.id::text as id, j.job_number, j.title, j.status::text as status, j.abnahme_at,
               p.review_url, cu.name as customer_name, cu.phone as customer_phone,
               cu.email::text as customer_email, cu.country as customer_country
          from jobs j join pro_profiles p on p.id = j.pro_id
          left join customers cu on cu.id = j.customer_id and cu.pro_id = j.pro_id
               and cu.deleted_at is null
         where j.id::text = $1 and j.pro_id = $2 and j.deleted_at is null
        """, str(job_id), pro_id)
    if not row:
        raise LookupError("Job not found")
    return dict(row)


def not_yet(job: dict) -> Optional[dm.Refused]:
    """Why the customer cannot be asked at all."""
    if job["status"] not in FINISHED:
        return dm.Refused(409, "not_finished", "Der Auftrag ist noch nicht fertig.")
    if not job["abnahme_at"]:
        return dm.Refused(409, "not_accepted",
                          "Um eine Bewertung können Sie bitten, sobald die Abnahme erfasst ist.")
    if not job["review_url"]:
        return dm.Refused(409, "no_link",
                          "Bitte zuerst den Bewertungslink in den Einstellungen speichern.")
    return None


async def history(pro_id: str, job_id: str) -> list[dict]:
    return await pg.fetch(
        f"""
        select r.id::text as id, r.channel, r.is_repeat, r.failed, r.consent_at, r.created_at,
               u.name as requested_by_name, d.recipient,
               case when d.id is null then null else {dm.STATUS_SQL} end as mail_status, d.error
          from review_requests r
          left join users u on u.id = r.requested_by
          left join document_deliveries d on d.id = r.delivery_id
         where r.pro_id = $1 and r.job_id::text = $2
         order by r.created_at desc limit 50
        """, pro_id, str(job_id))


async def _doc(pro_id: str, job: dict) -> dm.Doc:
    biz = await dm.business_of(pro_id)
    subject, text = message(job["title"], job["customer_name"], job["review_url"] or "",
                            biz.get("name") or "")
    to = mailer.clean_reply_to(job["customer_email"])
    return dm.Doc(kind="review", pro_id=pro_id, doc_id=job["id"], label="Bitte um Bewertung",
                  number=job["job_number"], to=to, business=biz.get("name") or "",
                  reply_to=biz.get("confirmed"), subject=subject, text=text,
                  attachment_name=None, row=job, refusal=dm.job_refusal(to, biz))


async def draft(pro_id: str, job_id: str) -> dict:
    """The prepared message, what is possible, and what was asked before."""
    job = await _job(pro_id, job_id)
    refusal = not_yet(job)
    log = await history(pro_id, job_id)
    out: dict[str, Any] = {
        "can_ask": refusal is None, "refusal": refusal.body() if refusal else None,
        "review_url": job["review_url"], "requests": log,
        "asked": any(not r["failed"] for r in log),
    }
    if refusal:
        return out
    doc = await _doc(pro_id, job)
    return {**out, "subject": doc.subject, "text": doc.text,
            "phone": job["customer_phone"], "country": job["customer_country"],
            "to": doc.to, "reply_to": doc.reply_to, "footer": dm.footer(doc.business, doc.reply_to),
            "can_mail": doc.refusal is None,
            "mail_refusal": doc.refusal.body() if doc.refusal else None}


async def ask(pro_id: str, job_id: str, *, channel: str, key: str, user_id: Optional[str],
              again: bool = False, consent: bool = False, subject: str = "",
              text: str = "") -> dict:
    """Log one request; for `email` also send it. Raises dm.Refused."""
    if not _KEY.match(str(key or "")):
        raise dm.Refused(422, "bad_key", "Bitte das Fenster schließen und erneut öffnen.")
    job = await _job(pro_id, job_id)
    same = await pg.fetchrow(
        "select id, job_id::text as job_id, channel from review_requests "
        "where pro_id = $1 and idempotency_key = $2", pro_id, key)
    if same:
        # The same press again: nothing is logged or sent twice.
        if same["job_id"] != job["id"] or same["channel"] != channel:
            raise dm.Refused(409, "key_reused", "Bitte das Fenster schließen und erneut öffnen.")
        return {"duplicate": True, "requests": await history(pro_id, job_id)}
    refusal = not_yet(job)
    if refusal:
        raise refusal
    doc = None
    if channel == "email":
        if not consent:
            raise dm.Refused(422, "consent_required",
                             "Bitte bestätigen, dass der Kunde mit einer E-Mail mit der Bitte um "
                             "Bewertung einverstanden ist.")
        doc = await _doc(pro_id, job)
        if doc.refusal:
            raise doc.refusal
        subject, text = dm.clean_subject(subject), dm.clean_text(text)
    asked = await pg.fetchval(
        "select 1 from review_requests where job_id = $1 and pro_id = $2 and not failed limit 1",
        job["id"], pro_id)
    already = dm.Refused(409, "already_asked",
                         "Für diesen Auftrag wurde schon um eine Bewertung gebeten.")
    if asked and not again:
        raise already
    try:
        row = await pg.fetchrow(
            """
            insert into review_requests
              (pro_id, job_id, channel, is_repeat, consent_at, consent_by, requested_by,
               idempotency_key)
            values ($1, $2, $3, $4, case when $5 then now() end, case when $5 then $6::uuid end,
                    $6::uuid, $7)
            returning id
            """, pro_id, job["id"], channel, bool(asked), channel == "email", user_id, key)
    except asyncpg.UniqueViolationError:
        # Two windows at once: the first one counts.
        raise already from None
    if doc:
        try:
            sent, _ = await dm.send(doc, subject=subject, text=text, key=f"review-{row['id']}",
                                    base_url="", user_id=user_id)
        except dm.Refused:
            # Nothing went out and nothing was tried: not a request.
            await pg.execute("delete from review_requests where id = $1 and pro_id = $2",
                             row["id"], pro_id)
            raise
        await pg.execute(
            "update review_requests set delivery_id = $3, failed = $4 where id = $1 and pro_id = $2",
            row["id"], pro_id, sent["id"], sent["status"] == "failed")
    return {"duplicate": False, "requests": await history(pro_id, job_id)}


async def open_jobs(pro_id: str, limit: int = 5) -> list[dict]:
    """Finished and accepted jobs of the last weeks nobody was asked about,
    newest first: what Heute offers. Nothing without a saved link."""
    if not await ready():
        return []
    return await pg.fetch(
        """
        select j.id::text as id, j.job_number, j.title, j.abnahme_at, cu.name as customer_name
          from jobs j join pro_profiles p on p.id = j.pro_id
          join customers cu on cu.id = j.customer_id and cu.pro_id = j.pro_id
               and cu.deleted_at is null
         where j.pro_id = $1 and j.deleted_at is null and p.review_url is not null
           and j.status::text = any($2::text[])
           and j.abnahme_at > now() - make_interval(days => $3)
           and not exists (select 1 from review_requests r where r.job_id = j.id and not r.failed)
         order by j.abnahme_at desc limit $4
        """, pro_id, list(FINISHED), OFFER_DAYS, limit)
