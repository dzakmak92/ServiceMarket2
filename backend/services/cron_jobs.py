"""The scheduled jobs, each callable on its own.

Until this module the nightly work was one endpoint (/api/me/purge-due) that
ran every job in sequence inside one 60-second function call: a slow erasure
or a slow campaign tick ate the time of every job after it, and Vercel
killed the call without a word about which jobs had run.

Now every job is a named entry in JOBS with its own time budget. Each one
can be called alone (GET/POST /api/cron/{name}, routes/cron_routes.py, one
Vercel cron entry each) and answers with a report: ok or not, how long it
took, what it did. /api/me/purge-due stays as the dispatcher: it runs them
all in the order below, carries on after one fails, and reports each.

The jobs themselves are what the old endpoint did, unchanged; every one of
them is idempotent (a second run finds nothing left to do) and skips itself
until the migration that creates its table has run.

Order matters in the dispatcher: the price index is rebuilt after the
erasure, so an account erased tonight is out of the index tonight; the
objection erasure (migration 105) right after it, so a business whose grace
period ended is gone before anything else reads it. The Vercel schedule
keeps this order, five minutes apart. Two jobs are not scheduled at all
(UNSCHEDULED): the owner sends campaign e-mail by hand ("E-Mails jetzt
senden"), and the bulk preview-build queue needs runs every few minutes,
which the Hobby plan does not allow. Both stay callable with the secret.
"""
from __future__ import annotations

import asyncio
import contextvars
import hmac
import logging
import os
import re
from dataclasses import dataclass
from time import monotonic
from typing import Awaitable, Callable, Optional

log = logging.getLogger(__name__)

# The function limit is 60 s (vercel.json maxDuration). A job called alone
# may use up to its own budget; the dispatcher gives all of them together
# DISPATCH_BUDGET_S and never starts a job it cannot give at least
# MIN_JOB_S. What is left when a budget runs out is reported, not lost in a
# killed function: a job stopped at its budget reports what it had already
# committed (see progress()), and the campaign tick reports mail left over.
DISPATCH_BUDGET_S = 55.0
MIN_JOB_S = 1.0


@dataclass(frozen=True)
class Job:
    name: str
    run: Callable[[float], Awaitable[Optional[dict]]]
    budget_s: float
    what: str


def check_secret(headers) -> Optional[tuple[int, str]]:
    """The shared-secret check every scheduled endpoint makes.

    Returns None when the caller may run jobs, else (status, detail). Fails
    closed: without PURGE_SECRET nothing runs (503). Vercel Cron sends
    CRON_SECRET (set to the same value) as `Authorization: Bearer`; the
    `x-purge-secret` header is for a manual call. compare_digest because a
    bare `==` on a str leaks its length and prefix through timing.
    """
    secret = os.environ.get("PURGE_SECRET")
    if not secret:
        return 503, "PURGE_SECRET is not configured."
    supplied = (headers.get("x-purge-secret")
                or (headers.get("authorization") or "").removeprefix("Bearer ").strip())
    # Bytes, not str: compare_digest raises TypeError on a non-ASCII str, and
    # a stray header would answer 500 with a traceback instead of 403.
    if not hmac.compare_digest((supplied or "").encode("utf-8", "surrogatepass"),
                               secret.encode("utf-8", "surrogatepass")):
        return 403, "Forbidden"
    return None


def refusal_reason(headers) -> str:
    """Why check_secret refused, for the admin's Einrichtung page:
    'not_configured' (no PURGE_SECRET here), 'no_secret' (the call carried
    none, which is what Vercel sends while CRON_SECRET is unset) or
    'wrong_secret'."""
    if not os.environ.get("PURGE_SECRET"):
        return "not_configured"
    supplied = (headers.get("x-purge-secret")
                or (headers.get("authorization") or "").removeprefix("Bearer ").strip())
    return "wrong_secret" if supplied else "no_secret"


_PROGRESS: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar(
    "cron_job_progress", default=None)


def progress() -> dict:
    """The running job's progress record. A job whose work commits in steps
    writes its counts here as it goes; when its budget runs out, run_job
    reports these as the partial result instead of nothing. Outside run_job
    a throwaway dict."""
    p = _PROGRESS.get()
    return p if p is not None else {}


def _scrub(text: str) -> str:
    """No credentials from a connection string in a report or a log line."""
    return re.sub(r"://[^@\s/]+@", "://***@", text)


# ── the jobs ───────────────────────────────────────────────────────────
# Every repository is imported inside its job, at call time: a job whose
# module cannot load fails alone, and tests can replace a repository
# function without rebuilding anything.

async def _erasure(_budget: float) -> dict:
    """Art. 17: carry out the deletions whose grace period expired. An
    account whose files could not be erased is retried on the next run, but
    tonight's run did not do its job for that person: a failure (below)."""
    from repositories import privacy
    return await privacy.purge_due(progress=progress())


async def _price_index(_budget: float) -> dict:
    """The pooled price index (migration 086), rebuilt from scratch in one
    transaction, after the erasure."""
    from db import pg
    from services import price_index
    if not await pg.fetchval("select to_regclass('price_index_cells') is not null"):
        return {}
    return await price_index.recompute()


async def _quote_expiry(_budget: float) -> dict:
    """Offers past their validity date close themselves."""
    from repositories import quotes
    return {"quotes_expired": await quotes.expire_stale()}


async def _recurring_top_up(_budget: float) -> dict:
    """Recurring contracts' visits are kept 90 days ahead."""
    from repositories import recurring
    return {"recurring": await recurring.top_up_all()}


async def _overdue_marking(_budget: float) -> dict:
    """Unpaid invoices past their due date become 'overdue'."""
    from repositories import invoices
    return {"invoices_marked_overdue": await invoices.mark_overdue()}


async def _security_traces(_budget: float) -> dict:
    """Spent reset tokens and old lockout counters hold IP addresses. The
    admin audit trail (migration 106) is kept for AUDIT_RETENTION_DAYS when
    that is set; unset, it is kept."""
    from repositories import privacy
    from services import admin_audit
    out = await privacy.sweep_security_traces()
    out["admin_audit_deleted"] = await admin_audit.purge_expired()
    return out


async def _prospect_purge(_budget: float) -> dict:
    """Prospect demo drafts are kept 60 days, website-build research as long.
    A demo of a business that bought is never purged: it may be the only
    copy of the website that was sold, and neither is one of a business with
    a site in the customer-sites registry (migration 103)."""
    from db import pg
    from services import prospect_sales
    # Asked here, not through the cached read-path flag: if this question
    # fails the job fails (and runs again the next night) rather than
    # deleting without the registry's exemption.
    has_sites = bool(await pg.fetchval("select to_regclass('customer_sites') is not null"))
    res = {}
    if await pg.fetchval("select to_regclass('prospect_demos') is not null"):
        res["prospect_demos_deleted"] = await pg.fetchval(
            "with d as (delete from prospect_demos dm where dm.delete_after < current_date "
            "and not " + prospect_sales.demo_kept_sql("dm", sites=has_sites)
            + " returning 1) select count(*) from d")
    if await pg.fetchval("select to_regclass('prospect_builds') is not null"):
        res["prospect_builds_deleted"] = await pg.fetchval(
            "with d as (delete from prospect_builds where status in ('done', 'failed') "
            "and started_at < now() - interval '60 days' returning 1) select count(*) from d")
    return res


async def _build_expiry(_budget: float) -> dict:
    """Builds nobody polled any more stay "running" and hold a slot."""
    from db import pg
    from services import site_builder
    return {"prospect_builds_expired": await site_builder.expire_stuck(pg, progress=progress())}


async def _calculator_hits(_budget: float) -> dict:
    """The Anfragen-Rechner's rate-limit rows (salted address hashes) have no
    use after two days (migration 093)."""
    from db import pg
    if not await pg.fetchval("select to_regclass('calculator_hits') is not null"):
        return {}
    from repositories import calculators
    return {"calculator_hits_deleted": await calculators.purge_hits(2)}


async def _held_enquiries(_budget: float) -> dict:
    """Held website enquiries (migration 098) of a business without a plan
    for 30 days go, with their consent record (services/plans.held_purge_due
    decides)."""
    from db import pg
    if not await pg.fetchval("select to_regclass('held_enquiries') is not null"):
        return {}
    from services import plan_guard
    return {"held_enquiries_deleted": await plan_guard.purge_held()}


async def _speed_to_lead(_budget: float) -> dict:
    """Speed to lead (migration 100): spent or expired e-mail confirmation
    tokens after a week, and the per-recipient counter of enquiry
    confirmations (salted address hashes) after two days."""
    from db import pg
    if not await pg.fetchval("select to_regclass('enquiry_confirmations') is not null"):
        return {}
    from services import email_verification, enquirer_confirmation
    out = {"email_verification_tokens_deleted": await email_verification.purge(),
           "enquiry_confirmations_deleted": await enquirer_confirmation.purge(2)}
    # Migration 113: links of employee invitations, a week after their end.
    from repositories import staff
    if await staff.ready():
        out["staff_invitations_deleted"] = await staff.purge_invitations()
        out["staff_clocks_stopped"] = await staff.stop_clocks_without_plan()
    return out


async def _declined_enquiries(_budget: float) -> dict:
    """Declined enquiries are deleted DECLINED_ENQUIRY_RETENTION_DAYS after
    the decline (services/retention.py). Unset: kept, nothing to do."""
    from services import retention
    return await retention.purge_declined()


async def _error_digest(_budget: float) -> dict:
    """Own error tracking (migration 104): errors not seen for 90 days go;
    new or reopened ones since the last digest are mailed once each to
    ERROR_ALERT_EMAIL (unset: no mail). Last, so it reports tonight's
    failed jobs too."""
    from services import error_log
    return await error_log.digest()


async def _campaign_tick(budget: float) -> dict:
    """Kampagnen: e-mail steps that came due (only with the owner's switch
    on, only from the campaign sender, only to a consented and confirmed
    address, only with a mail provider). Runs every hour: a step goes from
    its send time on, on its day or (overdue) on a later one, never in the
    night. Pending opt-in confirmation links go out first, a few per run. The send claim is unique per business and
    step (migration 096), so overlapping runs cannot send twice. The tick
    stops starting new sends well before this job's budget ends, so an
    in-flight send is not cut off by the hard limit."""
    from db import pg
    if not await pg.fetchval("select to_regclass('campaigns') is not null"):
        return {}
    from routes import campaign_routes
    soft = max(1.0, min(campaign_routes.TICK_BUDGET_S, budget - 15.0))
    res = await campaign_routes.tick(hourly=True, budget_s=soft, progress=progress())
    # The salted address hash only serves the public form's hourly limit.
    cleared = await pg.fetchval(
        "with u as (update campaign_events set ip_hash = null where ip_hash is not null "
        "and created_at < now() - interval '2 days' returning 1) select count(*) from u")
    # `more`: the soft budget ended with due mail unsent. It waits for the
    # next run, so the night did not do all its work (_job_failure).
    return {"campaign_emails_sent": res.get("sent", 0),
            "campaign_emails_unclear": res.get("unclear", 0),
            "campaign_emails_left": bool(res.get("more")),
            "campaign_ip_hashes_cleared": cleared}


async def _objection_erasure(budget: float) -> dict:
    """Businesses that objected through their campaign link are erased once
    their grace period (OBJECTION_GRACE_DAYS, migration 105) is over; one
    with an account or that is a customer is flagged for the owner instead.
    Without the variable an objection erases at once and this finds
    nothing."""
    from routes import outreach_routes
    return await outreach_routes.erase_due_objections(max(1.0, budget - 10.0), progress=progress())


async def _prospect_retention(budget: float) -> dict:
    """Prospects who never answered, gave no consent and have no account or
    site are deleted PROSPECT_RETENTION_DAYS after the last contact. Off
    (deletes nothing) while the variable is unset."""
    from routes import outreach_routes
    return await outreach_routes.purge_retention(max(1.0, budget - 10.0), progress=progress())


async def _demo_build_queue(budget: float) -> dict:
    """Preview builds queued from a campaign file start within the monthly
    build budget and the concurrency limit; running ones are polled."""
    from routes import outreach_routes
    return await outreach_routes.process_build_queue(max(1.0, budget - 8.0), progress=progress())


# In dispatcher order. vercel.json schedules each under /api/cron/<name> in
# the same order, except the UNSCHEDULED ones; test_cron_jobs checks the two
# agree.
async def _period_billing(_budget: float) -> dict:
    """The Abos that start, change plan or end today are written into the
    plans, then every due period of a Wartungsvertrag or an Abo gets its
    draft invoice (migration 110). Nothing is issued or sent. Each period
    commits on its own, so a run cut off goes on the next night."""
    from repositories import period_billing
    from services import abo
    p = progress()
    if not await period_billing.ready():
        return {}
    await abo.sync_all(p)
    await period_billing.run_due(p)
    return dict(p)


async def _maintenance_reminders(budget: float) -> dict:
    """Migration 114: one notice in the app per maintenance visit that is
    due soon and not scheduled yet; and, only for contracts with the switch
    on, one e-mail to the customer about a scheduled visit. After
    recurring_top_up, so tonight's new visits are seen."""
    from services import visit_reminders
    return dict(await visit_reminders.run(progress(), max(1.0, budget - 5.0)))


JOBS: tuple[Job, ...] = (
    Job("erasure", _erasure, 45.0, "Art. 17 deletions whose grace period expired"),
    Job("objection_erasure", _objection_erasure, 40.0, "erase prospects whose objection grace period is over"),
    Job("campaign_tick", _campaign_tick, 50.0, "send due campaign e-mail steps (not scheduled: the owner sends by hand)"),
    Job("price_index", _price_index, 40.0, "rebuild the pooled price index"),
    Job("quote_expiry", _quote_expiry, 20.0, "close offers past their validity"),
    Job("recurring_top_up", _recurring_top_up, 45.0, "keep recurring visits 90 days ahead"),
    Job("overdue_marking", _overdue_marking, 20.0, "mark unpaid invoices overdue"),
    Job("security_traces", _security_traces, 20.0,
        "delete spent reset tokens, lockout counters and audit rows past AUDIT_RETENTION_DAYS"),
    Job("prospect_purge", _prospect_purge, 30.0, "purge old prospect demos and builds"),
    Job("build_expiry", _build_expiry, 30.0, "close website builds nobody polls"),
    Job("calculator_hits", _calculator_hits, 20.0, "delete old Anfragen-Rechner rate-limit rows"),
    Job("held_enquiries", _held_enquiries, 30.0, "delete held enquiries that are due"),
    Job("speed_to_lead", _speed_to_lead, 20.0, "delete spent confirmation tokens and old enquirer-mail counters"),
    Job("prospect_retention", _prospect_retention, 40.0, "delete prospects past PROSPECT_RETENTION_DAYS without an answer"),
    Job("demo_build_queue", _demo_build_queue, 55.0, "start and poll queued preview builds (not scheduled: needs Vercel Pro)"),
    Job("declined_enquiries", _declined_enquiries, 20.0,
        "delete declined enquiries after DECLINED_ENQUIRY_RETENTION_DAYS (unset: keep)"),
    Job("period_billing", _period_billing, 50.0,
        "apply Abo starts and ends, draft the invoices of due periods (drafts only)"),
    Job("maintenance_reminders", _maintenance_reminders, 50.0,
        "notices for maintenance visits not scheduled yet; reminders to customers where switched on"),
    Job("error_digest", _error_digest, 20.0, "mail new or reopened errors, delete errors unseen for 90 days"),
)

BY_NAME: dict[str, Job] = {j.name: j for j in JOBS}

# Not in vercel.json. campaign_tick: the owner sends campaign e-mail by hand
# (POST /api/campaigns/tick). demo_build_queue: it must run every few
# minutes, which needs Vercel Pro; the queue button is hidden until then.
UNSCHEDULED: frozenset[str] = frozenset({"campaign_tick", "demo_build_queue"})


def _job_failure(job: Job, result: dict) -> Optional[str]:
    """A job can finish and still not have done its work."""
    if job.name == "erasure" and result.get("postponed"):
        return f"{len(result['postponed'])} postponed"
    if job.name == "campaign_tick" and result.get("campaign_emails_left"):
        return "due campaign e-mails left unsent when the time ran out; they wait for the next run"
    if job.name == "objection_erasure" and result.get("objections_failed"):
        return (f"{result['objections_failed']} objection erasure(s) failed; the others went through, "
                "the failed ones are tried again next run")
    if job.name == "objection_erasure" and result.get("objections_left"):
        return "objections due for erasure left when the time ran out; they wait for the next run"
    if job.name == "period_billing" and (result.get("period_failed") or result.get("abo_failed")):
        return (f"{result.get('period_failed', 0)} contract(s) could not be billed and "
                f"{result.get('abo_failed', 0)} Abo(s) not updated; the others went through")
    if job.name == "maintenance_reminders" and result.get("visit_failed"):
        return f"{result['visit_failed']} visit(s) failed; the others went through"
    if job.name == "maintenance_reminders" and result.get("visits_left"):
        return "maintenance visits left when the time ran out; they wait for the next run"
    return None


async def run_job(name: str, budget_s: Optional[float] = None) -> dict:
    """Run one job within its budget and report.

    The report: {job, ok, seconds, budget_s, result} and, when not ok,
    {error} (and {timed_out: true} when the budget ran out; `result` is then
    what the job recorded in progress() before it was stopped, with
    `partial: true`). Never raises for the job's own failure; an unknown
    name raises KeyError.
    """
    job = BY_NAME[name]
    budget = job.budget_s if budget_s is None else min(job.budget_s, budget_s)
    started = monotonic()
    report: dict = {"job": name, "ok": True, "budget_s": round(budget, 1)}
    done_so_far: dict = {}
    token = _PROGRESS.set(done_so_far)
    try:
        try:
            result = await asyncio.wait_for(job.run(budget), timeout=budget)
        except asyncio.TimeoutError:
            # The job's own timeout (a connect timeout, say) is an ordinary
            # failure; only the budget running out is reported as one.
            if monotonic() - started < budget - 0.05:
                raise
            partial = {k: (list(v) if isinstance(v, list) else v) for k, v in done_so_far.items()}
            log.error("cron: job %s stopped after its %.1f s budget (done so far: %s)",
                      name, budget, partial or "nothing recorded")
            report.update(ok=False, timed_out=True,
                          result={**partial, "partial": True} if partial else {},
                          error=f"stopped after its {budget:.1f} s budget")
            result = None
    except Exception as exc:  # noqa: BLE001 — recorded, reported to the caller
        log.exception("cron: job %s failed", name)
        report.update(ok=False, result={},
                      error=_scrub(f"{type(exc).__name__}: {exc}")[:300])
    else:
        if report.get("timed_out"):
            report["seconds"] = round(monotonic() - started, 3)
            await _record(report)
            return report
        result = result if isinstance(result, dict) else {}
        report["result"] = result
        problem = _job_failure(job, result)
        if problem:
            log.error("cron: job %s: %s: %s", name, problem, result.get("postponed") or "")
            report.update(ok=False, error=problem)
    finally:
        _PROGRESS.reset(token)
    report["seconds"] = round(monotonic() - started, 3)
    await _record(report)
    return report


async def _record(report: dict) -> None:
    """Every run, good or bad, is the job's last run (services/cron_runs,
    migration 112); a failed one also goes to the error log. Never raises."""
    try:
        from services import cron_runs
        await cron_runs.record(report)
    except Exception:  # noqa: BLE001 — the report is what matters here
        log.warning("cron: could not record the run of %s", report.get("job"))
    await _record_failure(report)


async def _record_failure(report: dict) -> None:
    """A failed job goes to the error log as its own group (route
    /api/cron/<job>, the report's error as the message), whoever ran it:
    Vercel's entry, the dispatcher or a manual call. Never raises."""
    if report.get("ok"):
        return
    try:
        from services import error_log
        await error_log.record_job_failure(report["job"], report.get("error"),
                                           timed_out=bool(report.get("timed_out")))
    except Exception:  # noqa: BLE001 — the report is what matters here
        log.warning("cron: could not record the failure of %s", report.get("job"))


async def run_all(budget_s: Optional[float] = None) -> dict:
    """The dispatcher: every job in order, each within its own budget and
    what is left of the total, continuing after one fails.

    Returns the old purge-due shape (every job's result keys merged at the
    top level, `failures` when any job failed) plus `jobs`, one report each.
    A job the total budget left no time for is reported as not started and
    counts as a failure: it did not run tonight.
    """
    budget_s = DISPATCH_BUDGET_S if budget_s is None else budget_s
    started = monotonic()
    out: dict = {}
    reports: list[dict] = []
    failures: list[dict] = []
    for job in JOBS:
        left = budget_s - (monotonic() - started)
        if left < MIN_JOB_S:
            log.error("purge-due: no time left for job %s", job.name)
            report = {"job": job.name, "ok": False, "seconds": 0.0, "budget_s": 0.0, "result": {},
                      "error": "not started: the run's time budget was used up"}
            await _record(report)
        else:
            report = await run_job(job.name, budget_s=left)
        reports.append(report)
        out.update(report.get("result") or {})
        if not report["ok"]:
            failures.append({"step": job.name, "error": report["error"]})
    out["jobs"] = reports
    if failures:
        out["failures"] = failures
    return out
