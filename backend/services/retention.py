"""Retention of declined enquiries (go-live plan, Wave 2 "engineering safety").

A website or phone enquiry the business declined ("Ablehnen") stays under
"Abgelehnt" with what the enquirer typed (lead_payload, with the consent
record) until it is deleted. How long that may be is the owner's decision,
not the code's: DECLINED_ENQUIRY_RETENTION_DAYS, a whole number of days
after the decline. Unset, empty, 0 or not a number means keep: the nightly
declined_enquiries job then does nothing (DEPLOY.md, "Owner decisions
pending"). No default period is assumed.

What goes, once the period is over: the enquiry's job row (status
'cancelled', lead_declined_at set, an enquiry that came in, lead_captured_at
set), not filed as spam (a spam row keeps its sender so a new message from
them lands in Spam), with nothing attached that is a business record of its
own: no quote, no invoice, no document, no job filed under it as a project.
Its history (lead_events) and its notifications in the bell go with it
through their foreign keys; its estimate (job_estimates: the calculator's
answers and price range, no contact data) stays for the price learning,
without the link to the job. The website enquiry's own
customer record was already deleted at the decline when nothing else used
it (routes/lead_routes.decline); a customer the business keeps is not
touched.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

log = logging.getLogger(__name__)

ENV = "DECLINED_ENQUIRY_RETENTION_DAYS"
MAX_DAYS = 36500


def retention_days() -> Optional[int]:
    """The configured period, or None for keep."""
    raw = (os.environ.get(ENV) or "").strip()
    if not raw:
        return None
    try:
        days = int(raw)
    except ValueError:
        log.warning("%s=%r is not a whole number of days; declined enquiries are kept", ENV, raw)
        return None
    if days <= 0:
        return None
    return min(days, MAX_DAYS)


_DUE = """
  j.status = 'cancelled'
  and j.lead_declined_at is not null
  and j.lead_declined_at < now() - make_interval(days => $1)
  and j.lead_captured_at is not null
  {spam}
  and not exists (select 1 from quotes q where q.job_id = j.id)
  and not exists (select 1 from invoices i where i.job_id = j.id)
  and not exists (select 1 from job_documents d where d.job_id = j.id)
  and not exists (select 1 from jobs c where c.project_id = j.id)
"""


async def purge_declined() -> dict:
    """Delete the declined enquiries whose period is over. {} without the
    tables; {"declined_enquiries": "kept"} when no period is set."""
    from db import pg
    days = retention_days()
    if days is None:
        return {"declined_enquiries": "kept"}
    cols = {r["column_name"] for r in await pg.fetch(
        "select column_name from information_schema.columns "
        "where table_name = 'jobs' and column_name in "
        "('lead_declined_at', 'lead_captured_at', 'lead_spam_at', 'project_id')")}
    if not {"lead_declined_at", "lead_captured_at", "project_id"} <= cols:
        return {}
    due = _DUE.format(spam="and j.lead_spam_at is null" if "lead_spam_at" in cols else "")
    async with pg.transaction() as con:
        ids = [r["id"] for r in await con.fetch(
            f"select j.id from jobs j where {due} for update of j skip locked", days)]
        if not ids:
            return {"declined_enquiries_deleted": 0}
        n = await con.fetchval(
            "with d as (delete from jobs where id = any($1::uuid[]) returning 1) "
            "select count(*) from d", ids)
    return {"declined_enquiries_deleted": int(n or 0)}
