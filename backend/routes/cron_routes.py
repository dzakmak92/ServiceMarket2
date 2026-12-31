"""The scheduled jobs, one endpoint each: GET/POST /api/cron/{job}.

Vercel Cron calls every job on its own (vercel.json, one entry per job), so
each gets its own function call and its own 60 seconds; services/cron_jobs
holds the jobs and their time budgets. /api/me/purge-due still runs them all
in order (routes/privacy_pg_routes.py).

Same secret as purge-due (PURGE_SECRET, sent by Vercel as CRON_SECRET in
`Authorization: Bearer`), checked before anything else, so an unknown job
name is not told apart from a known one without it. Not a tenant route: no
session is read, and plans.NOT_TENANT_PREFIXES lists /api/cron/.

The answer is the job's report ({job, ok, seconds, budget_s, result} and
{error} when not ok); a failed job answers 500 so the cron log shows it,
and is in the error log as its own group (services/error_log,
record_job_failure). Every run, and the last call refused for its secret, is
kept per job in cron_job_runs (services/cron_runs, migration 112).
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from services import cron_jobs, cron_runs

router = APIRouter(prefix="/cron", tags=["cron"])


@router.api_route("", methods=["GET"])
async def list_jobs(request: Request):
    """The jobs in dispatcher order, with their budgets. Secret required."""
    refused = cron_jobs.check_secret(request.headers)
    if refused:
        raise HTTPException(*refused)
    return {"jobs": [{"job": j.name, "budget_s": j.budget_s, "what": j.what}
                     for j in cron_jobs.JOBS]}


@router.api_route("/{job}", methods=["GET", "POST"])
async def run_job(job: str, request: Request):
    refused = cron_jobs.check_secret(request.headers)
    if refused:
        # Visible under Admin → Einrichtung; bounded, since anyone can call
        # this (services/cron_runs), and the answer does not depend on it.
        await cron_runs.note_refusal(job, cron_jobs.refusal_reason(request.headers))
        raise HTTPException(*refused)
    if job not in cron_jobs.BY_NAME:
        raise HTTPException(404, "Unknown job")
    report = await cron_jobs.run_job(job)
    if not report["ok"]:
        # run_job recorded the failure with the job's name and error; the
        # 500 below is not recorded again as a bare "HTTP 500".
        from services import error_log
        request.scope[error_log.RECORDED_FLAG] = True
    return JSONResponse(report, status_code=200 if report["ok"] else 500)
