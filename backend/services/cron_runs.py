"""When each scheduled job last ran, and whether it worked (migration 112).

One row per job in cron_job_runs, written by services/cron_jobs after every
run and by routes/cron_routes when a call is refused for its secret. The
admin reads it under Admin → Einrichtung (services/setup_check, routes/
setup_routes): the last successful run per job, and a warning for a scheduled
job without one for more than MAX_AGE.

Recording never raises and never waits long: a job's report matters more than
its record. After a failed write (no database, migration 112 not applied) it
rests for BREAKER_S.

A refusal is written for anyone who calls a job without the right secret, so
it is bounded: only for a known job name, at most once per REFUSAL_EVERY_S
and reason in this process, and again in the statement itself across
instances. The table cannot grow beyond one row per job.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from time import monotonic
from typing import Optional

log = logging.getLogger(__name__)

# The jobs run once a day, and on the Hobby plan Vercel may start one up to
# an hour late: 25 hours between two good runs is normal, 26 is not.
MAX_AGE = timedelta(hours=26)
RECORD_TIMEOUT_S = 2.0
BREAKER_S = 30.0
REFUSAL_EVERY_S = 60.0
MAX_ERROR = 300
SINCE = "_since"
REASONS = ("not_configured", "no_secret", "wrong_secret")

_BREAKER_UNTIL = 0.0
_REFUSED: dict[tuple[str, str], float] = {}


def reset_state() -> None:
    """For tests: forget the breaker and the refusal throttle."""
    global _BREAKER_UNTIL
    _BREAKER_UNTIL = 0.0
    _REFUSED.clear()


async def _write(sql: str, *args) -> bool:
    global _BREAKER_UNTIL
    if monotonic() < _BREAKER_UNTIL:
        return False
    try:
        from db import pg
        await asyncio.wait_for(pg.execute(sql, *args), RECORD_TIMEOUT_S)
        return True
    except Exception as exc:  # noqa: BLE001 — see the module docstring
        _BREAKER_UNTIL = monotonic() + BREAKER_S
        log.warning("cron: could not record a run (%s)", type(exc).__name__)
        return False


def _known(job: str) -> bool:
    from services import cron_jobs
    return job in cron_jobs.BY_NAME


async def record(report: dict) -> bool:
    """The run described by a cron_jobs.run_job report. Never raises."""
    from services import error_log, setup_check
    job = str(report.get("job") or "")
    if not _known(job):
        return False
    ok = bool(report.get("ok"))
    error = None if ok else (
        error_log.scrub(setup_check.redact(str(report.get("error") or "")), MAX_ERROR) or "unknown")
    return await _write(
        "insert into cron_job_runs (job, last_run_at, last_ok, last_ok_at, last_error, last_seconds) "
        "values ($1, now(), $2, case when $2 then now() end, $3, $4::float8) "
        "on conflict (job) do update set last_run_at = excluded.last_run_at, last_ok = excluded.last_ok, "
        "last_ok_at = coalesce(excluded.last_ok_at, cron_job_runs.last_ok_at), "
        "last_error = excluded.last_error, last_seconds = excluded.last_seconds",
        job, ok, error, float(report.get("seconds") or 0.0))


async def note_refusal(job: str, reason: str) -> bool:
    """A call of `job` that was refused for its secret. Never raises."""
    if reason not in REASONS or not _known(job):
        return False
    now = monotonic()
    last = _REFUSED.get((job, reason))
    if last is not None and now - last < REFUSAL_EVERY_S:
        return False
    _REFUSED[(job, reason)] = now
    return await _write(
        "insert into cron_job_runs (job, refused_at, refused_reason) values ($1, now(), $2) "
        "on conflict (job) do update set refused_at = excluded.refused_at, "
        "refused_reason = excluded.refused_reason "
        "where cron_job_runs.refused_at is null "
        "or cron_job_runs.refused_at < now() - make_interval(secs => $3::float8)",
        job, reason, REFUSAL_EVERY_S)


# ── reading ────────────────────────────────────────────────────────────

def job_state(row: Optional[dict], *, scheduled: bool, since: Optional[datetime],
              now: datetime) -> str:
    """'unscheduled' (never a failure: nothing calls it on its own),
    'waiting' (no good run yet, the recording is younger than MAX_AGE),
    'never' (no good run although it is older), 'late' (the last good run is
    more than MAX_AGE ago), 'failed' (a good run within MAX_AGE, but the
    latest one failed) or 'ok'."""
    if not scheduled:
        return "unscheduled"
    row = row or {}
    good = row.get("last_ok_at")
    if good is None:
        if row.get("last_ok") is False:
            return "never"
        return "never" if since is not None and now - since > MAX_AGE else "waiting"
    if now - good > MAX_AGE:
        return "late"
    return "failed" if row.get("last_ok") is False else "ok"


PROBLEMS = frozenset({"never", "late", "failed"})


async def overview(now: Optional[datetime] = None) -> dict:
    """Every job with its state, in dispatcher order. `ready` is false while
    migration 112 has not run: nothing is known then, which is not the same
    as nothing being wrong."""
    from db import pg
    from services import cron_jobs, setup_check
    out = {"ready": False, "max_age_hours": int(MAX_AGE.total_seconds() // 3600),
           "since": None, "problems": 0, "items": []}
    if not await pg.fetchval("select to_regclass('cron_job_runs') is not null"):
        return out
    now = now or datetime.now(timezone.utc)
    rows = {r["job"]: dict(r) for r in await pg.fetch(
        "select job, created_at, last_run_at, last_ok, last_ok_at, last_error, refused_at, "
        "refused_reason from cron_job_runs")}
    since = (rows.get(SINCE) or {}).get("created_at")
    out.update(ready=True, since=since)
    for j in cron_jobs.JOBS:
        r = rows.get(j.name) or {}
        scheduled = j.name not in cron_jobs.UNSCHEDULED
        state = job_state(r, scheduled=scheduled, since=since, now=now)
        refused = r.get("refused_at")
        ran = r.get("last_run_at")
        # Only a refusal newer than the latest run says something about now.
        fresh = refused is not None and (ran is None or refused > ran)
        out["items"].append({
            "job": j.name, "scheduled": scheduled, "state": state,
            "last_ok_at": r.get("last_ok_at"), "last_run_at": ran, "last_ok": r.get("last_ok"),
            "last_error": setup_check.redact(r["last_error"]) if r.get("last_error") else None,
            "refused_at": refused if fresh else None,
            "refused_reason": r.get("refused_reason") if fresh else None,
        })
        out["problems"] += state in PROBLEMS
    return out
