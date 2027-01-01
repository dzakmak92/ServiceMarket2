"""Reminders about maintenance visits (package B5-JOBS, migration 114).

A contract lays its visits out 90 days ahead (repositories/recurring), each
with a time nobody has agreed yet. A visit counts as scheduled once the
business confirms it ("Termin steht") or sets its time by hand: then
jobs.visit_confirmed_at is set. A contract change that moves the visit takes
the confirmation back (recurring.sync).

* The business gets one notice in the app per visit, `remind_days` before a
  visit that is not scheduled yet (0: none). No e-mail.
* The customer gets a prepared message the business sends by a click
  (document_mail kind 'visit'; also by WhatsApp or copied): a proposal
  while the date is open, a reminder once it is fixed.
* Only where the contract says so ("Kunden automatisch erinnern", off by
  default) the nightly job mails the customer about a scheduled visit
  `remind_customer_days` before, once per visit.

The nightly job is `maintenance_reminders` in services/cron_jobs.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from time import monotonic
from typing import Optional

from db import pg
from services import local_time, mailer
from services import document_mail as dm

log = logging.getLogger(__name__)

# A mail that certainly did not go out is tried again on later nights, at
# most this often per visit.
MAIL_ATTEMPTS = 3
WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")

_ready = False


async def ready() -> bool:
    """Whether migration 114 is applied. Until then nobody is reminded."""
    global _ready
    if not _ready:
        _ready = await dm.jobs_ready()
    return _ready


COUNTRY_SQL = "coalesce(nullif(p.invoice_country, ''), nullif(p.business_country, ''), 'AT')"

# One planned visit with what the messages need. The customer only while the
# business has not deleted them.
VISIT_SQL = f"""
    select j.id::text as id, j.pro_id::text as pro_id, j.job_number, j.title,
           j.status::text as status, j.visit_date, j.scheduled_start, j.scheduled_end,
           j.visit_confirmed_at, j.visit_notice_at,
           c.id::text as contract_id, c.title as contract_title, c.active,
           c.remind_days, c.remind_customer, c.remind_customer_days,
           cu.name as customer_name, cu.phone as customer_phone,
           cu.email::text as customer_email, cu.country as customer_country,
           {COUNTRY_SQL} as country
      from jobs j
      join recurring_contracts c on c.id = j.recurring_contract_id and c.pro_id = j.pro_id
      join pro_profiles p on p.id = j.pro_id
      left join customers cu on cu.id = j.customer_id and cu.pro_id = j.pro_id
           and cu.deleted_at is null
"""


def local_start(v: dict) -> Optional[datetime]:
    s = v.get("scheduled_start")
    return s.astimezone(local_time.zone(v.get("country"))) if s else None


def day_of(v: dict) -> Optional[date]:
    """The day the visit is planned for, where the business is."""
    s = local_start(v)
    return s.date() if s else v.get("visit_date")


def when_text(v: dict) -> str:
    """Montag, 04.01.2027, um 08:00 Uhr"""
    s = local_start(v)
    d = s.date() if s else v.get("visit_date")
    if not d:
        return ""
    out = f"{WEEKDAYS[d.weekday()]}, {d.strftime('%d.%m.%Y')}"
    return out + (f", um {s.strftime('%H:%M')} Uhr" if s else "")


def message(v: dict, business: str) -> tuple[str, str]:
    """(subject, text): a proposal while the date is open, a reminder of it
    once it is fixed. About the appointment only, no advertising."""
    title = dm.one_line(v.get("contract_title") or v.get("title"), 120)
    what = f" „{title}“" if title else ""
    lines = [dm.greeting(v.get("customer_name")), ""]
    if v.get("visit_confirmed_at"):
        subject = "Erinnerung an Ihren Termin"
        lines += [f"wir erinnern Sie an Ihren Termin{what} am {when_text(v)}.", "",
                  "Sollte etwas dazwischenkommen, geben Sie uns bitte kurz Bescheid."]
    else:
        subject = "Terminvorschlag"
        lines += [f"der nächste Termin{what} steht an. Unser Vorschlag: {when_text(v)}.", "",
                  "Bitte geben Sie uns kurz Bescheid, ob Ihnen das passt."]
    if title:
        subject += f": {title}"
    lines += ["", "Mit freundlichen Grüßen", business or ""]
    return subject, "\n".join(lines).rstrip()


def _document(pro_id: str, v: dict, biz: dict) -> dm.Doc:
    subject, text = message(v, biz.get("name") or "")
    to = mailer.clean_reply_to(v.get("customer_email"))
    doc = dm.Doc(kind="visit", pro_id=pro_id, doc_id=v["id"], label="Wartungstermin",
                 number=v.get("job_number"), to=to, business=biz.get("name") or "",
                 reply_to=biz.get("confirmed"), subject=subject, text=text,
                 attachment_name=None, row=v)
    day = day_of(v)
    if v["status"] != "scheduled" or not day or day < local_time.today(v["country"]):
        doc.refusal = dm.Refused(409, "wrong_state",
                                 "Dieser Termin ist vorbei, abgesagt oder schon erledigt.")
    else:
        doc.refusal = dm.job_refusal(to, biz)
    return doc


async def document(pro_id: str, job_id: str, biz: dict) -> dm.Doc:
    """The appointment message of one maintenance visit of this business
    (document_mail.load, kind 'visit'). LookupError otherwise."""
    v = await pg.fetchrow(
        VISIT_SQL + " where j.id = $1 and j.pro_id = $2 and j.deleted_at is null", job_id, pro_id)
    if not v:
        raise LookupError("Visit not found")
    return _document(pro_id, dict(v), biz)


async def confirm(pro_id: str, contract_id: str, job_id: str) -> Optional[dict]:
    """The date is agreed. Pressed twice it keeps the first time. None when
    it is not a planned visit of this contract and business."""
    return await pg.fetchrow(
        "update jobs j set visit_confirmed_at = coalesce(j.visit_confirmed_at, now()) "
        "where j.id = $1 and j.recurring_contract_id = $2 and j.pro_id = $3 "
        "and j.deleted_at is null and j.status = 'scheduled' "
        "returning j.id::text as id, j.visit_date, j.scheduled_start, j.visit_confirmed_at",
        job_id, contract_id, pro_id)


async def due(pro_id: str, limit: int = 20) -> list[dict]:
    """Visits within their contract's notice period and not scheduled yet:
    what Heute lists."""
    if not await ready():
        return []
    rows = await pg.fetch(
        VISIT_SQL + """
         where j.pro_id = $1 and j.deleted_at is null and j.status = 'scheduled'
           and j.visit_confirmed_at is null and c.active and c.remind_days > 0
           and j.visit_date between current_date - 1 and current_date + 61
         order by j.scheduled_start nulls last, j.visit_date
        """, pro_id)
    out = []
    for r in map(dict, rows):
        if in_window(r, r["remind_days"]):
            out.append({k: r[k] for k in (
                "id", "contract_id", "contract_title", "visit_date", "scheduled_start",
                "customer_name", "customer_phone", "customer_country")}
                | {"has_email": bool(r["customer_email"])})
    return out[:limit]


def in_window(v: dict, days: int, *, today: Optional[date] = None) -> bool:
    day = day_of(v)
    today = today or local_time.today(v.get("country"))
    return bool(day) and today <= day <= today + timedelta(days=days)


# ── the nightly job ────────────────────────────────────────────────────

async def _notify(v: dict, user_id: str) -> bool:
    """The notice and its mark in one statement: two runs at once write one."""
    who = dm.one_line(v.get("customer_name"), 80)
    title = "Wartung einplanen"
    body = (f"{dm.one_line(v.get('contract_title'), 120)}"
            + (f" bei {who}" if who else "")
            + f": vorgesehen am {when_text(v)}. Der Termin ist noch nicht bestätigt.")
    return bool(await pg.fetchval(
        """
        with claimed as (
          update jobs set visit_notice_at = now()
           where id = $1::uuid and pro_id = $2::uuid and visit_notice_at is null
             and visit_confirmed_at is null and deleted_at is null and status = 'scheduled'
          returning id)
        insert into notifications (user_id, kind, title, body, link_to, job_id)
        select $3::uuid, 'maintenance_due', $4, $5, $6, id from claimed
        returning 1
        """, v["id"], v["pro_id"], user_id, title, body[:1000],
        f"/recurring?c={v['contract_id']}&view=akte&tab=besuche"))


# Businesses whose account is live: nobody is reminded for one that was
# deleted or is waiting for its deletion.
_LIVE = """
     join users u on u.id = p.user_id and u.deleted_at is null
           and u.deletion_scheduled_for is null
"""


async def _mail_key(v: dict) -> Optional[str]:
    """The key of the next try, or None when the customer has already had a
    mail about this visit in its reminder period, or the tries are used up."""
    rows = await pg.fetch(
        f"select {dm.STATUS_SQL} as status, d.idempotency_key as key, d.created_at "
        "from document_deliveries d where d.pro_id = $1 and d.job_id = $2 and d.doc_type = 'visit'",
        v["pro_id"], v["id"])
    prefix = f"auto-visit-{v['id']}-"
    auto = [r for r in rows if str(r["key"]).startswith(prefix)]
    if any(r["status"] != "failed" for r in auto):
        return None
    # The business has just written to the customer itself.
    since = local_start(v) - timedelta(days=int(v["remind_customer_days"]))
    if any(r["status"] != "failed" and r["created_at"] >= since for r in rows):
        return None
    return f"{prefix}{len(auto) + 1}" if len(auto) < MAIL_ATTEMPTS else None


async def _mail_customer(v: dict) -> Optional[str]:
    """Remind the customer of one scheduled visit. The outcome, or None when
    there was nothing to send."""
    from services import plan_guard
    key = await _mail_key(v)
    if not key:
        return None
    eff = await plan_guard.effective_for(v["pro_id"], await plan_guard.owner_is_admin(v["pro_id"]))
    if eff.read_only:
        return None
    biz = await dm.business_of(v["pro_id"])
    doc = _document(v["pro_id"], v, biz)
    if doc.refusal:
        # No address, the business's own address not confirmed: skipped.
        return "skipped"
    row, duplicate = await dm.send(doc, subject=doc.subject, text=doc.text, key=key,
                                   base_url="", user_id=None)
    return None if duplicate else str(row.get("status"))


async def run(progress: dict, budget_s: float) -> dict:
    """Both reminders. Every visit commits on its own, so a run cut off goes
    on the next night, and a second run finds nothing left to do."""
    if not await ready():
        return {}
    end = monotonic() + budget_s
    progress.update({"visit_notices": 0, "visit_mails": 0, "visit_mails_failed": 0,
                     "visit_failed": 0, "visits_left": False})
    rows = await pg.fetch(
        VISIT_SQL.replace("from jobs j", ", u.id::text as user_id from jobs j", 1) + _LIVE + """
         where j.deleted_at is null and j.status = 'scheduled' and c.active
           and c.remind_days > 0 and j.visit_confirmed_at is null and j.visit_notice_at is null
           and j.visit_date between current_date - 1 and current_date + 61
         order by j.visit_date, j.id
        """)
    for v in map(dict, rows):
        if monotonic() > end:
            progress["visits_left"] = True
            return progress
        if not in_window(v, v["remind_days"]):
            continue
        try:
            progress["visit_notices"] += int(await _notify(v, v["user_id"]))
        except Exception:  # noqa: BLE001 — one visit must not stop the rest
            progress["visit_failed"] += 1
            log.exception("maintenance notice failed for visit %s", v["id"])

    if not mailer.configured():
        return progress
    rows = await pg.fetch(
        VISIT_SQL + _LIVE + """
         where j.deleted_at is null and j.status = 'scheduled' and c.active
           and c.remind_customer and j.visit_confirmed_at is not null
           and cu.email is not null and j.scheduled_start > now()
           and j.scheduled_start < now() + interval '32 days'
         order by j.scheduled_start, j.id
        """)
    for v in map(dict, rows):
        if not in_window(v, v["remind_customer_days"]):
            continue
        # A send may take up to dm.SEND_TIMEOUT; it must not be cut off.
        if monotonic() + dm.SEND_TIMEOUT > end:
            progress["visits_left"] = True
            return progress
        try:
            outcome = await _mail_customer(v)
        except dm.Refused as e:
            # The hourly limit, or a send in flight: the next night.
            log.info("visit reminder %s not sent: %s", v["id"], e.code)
            continue
        except Exception:  # noqa: BLE001
            progress["visit_failed"] += 1
            log.exception("visit reminder failed for %s", v["id"])
            continue
        if outcome == "failed":
            progress["visit_mails_failed"] += 1
        elif outcome and outcome != "skipped":
            progress["visit_mails"] += 1
    return progress
