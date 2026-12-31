"""Admin → Einrichtung: what this server is missing, whether the nightly jobs
run, and two checks the admin starts by hand.

GET  /api/admin/setup               settings (set or not, never a value) and
                                    the last run of every job
POST /api/admin/setup/test-mail     one mail to the signed-in admin's own
                                    address; the request names no recipient
POST /api/admin/setup/test-storage  write, read and delete a small object

Both checks answer 200 with {ok: false, ...} when what they test does not
work: the check itself did its job, and it is written to the audit trail
(auth.require_admin, services/admin_audit) with its outcome. Limited to
MAX_CHECKS each per admin, then 429 for 15 minutes; the counters share the
sign-in counters' table and nightly sweep.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response

from auth import require_admin
from routes.mfa_routes import _count_attempt
from services import admin_audit, admin_mfa, cron_runs, mailer, setup_check

router = APIRouter(prefix="/admin/setup", tags=["admin"])

MAX_CHECKS = 5
TOO_MANY = "Zu viele Tests hintereinander. Bitte warten Sie 15 Minuten."


async def _limit(kind: str, admin: dict) -> None:
    if await _count_attempt([(f"login_attempt:setup-{kind}:{admin['id']}", MAX_CHECKS)]):
        raise HTTPException(429, TOO_MANY)


@router.get("")
async def setup(response: Response, admin: dict = Depends(require_admin)):
    response.headers["Cache-Control"] = "no-store"
    out = setup_check.settings(await admin_mfa.enabled(str(admin["id"])))
    out["jobs"] = await cron_runs.overview()
    return out


@router.post("/test-mail")
async def test_mail(admin: dict = Depends(require_admin)):
    await _limit("mail", admin)
    to = mailer.clean_reply_to(admin.get("email"))
    if not to:
        raise HTTPException(400, "Ihr Admin-Konto hat keine gültige E-Mail-Adresse.")
    res = await setup_check.send_test_mail(to)
    admin_audit.note(status=res["status"])
    return {**res, "to": to}


@router.post("/test-storage")
async def test_storage(admin: dict = Depends(require_admin)):
    await _limit("storage", admin)
    res = await setup_check.check_storage()
    admin_audit.note(status="ok" if res["ok"] else "failed", step=res["step"] or "done")
    return res
