"""A website enquiry is mailed whenever the Betrieb has e-mails on, even with
job-status mails switched off; other kinds still follow notif_job_status."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services import notify  # noqa: E402


def _run(monkeypatch, *, kind, notif_email, notif_job_status):
    sent = []

    async def fetchrow(*_a, **_k):
        return {"id": "u1", "email": "owner@example.test", "name": "Anna",
                "notif_email": notif_email, "notif_job_status": notif_job_status}

    async def execute(*_a, **_k):
        return None

    async def send(**kw):
        sent.append(kw)
        return True

    monkeypatch.setattr(notify.pg, "fetchrow", fetchrow)
    monkeypatch.setattr(notify.pg, "execute", execute)
    monkeypatch.setattr(notify.mailer, "configured", lambda: True)
    monkeypatch.setattr(notify.mailer, "send", send)
    monkeypatch.setattr(notify.mailer, "greeting", lambda n: f"Hallo {n}")
    out = asyncio.run(notify.notify_pro("p1", kind=kind, title="T", body="B",
                                        link_to="/anfragen/x"))
    return out, sent


def test_web_inquiry_mailed_with_job_status_mails_off(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=True, notif_job_status=False)
    assert out == {"in_app": True, "mailed": True} and len(sent) == 1


def test_web_inquiry_not_mailed_when_emails_off(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=False, notif_job_status=True)
    assert out["in_app"] and not out["mailed"] and not sent


def test_other_kinds_still_follow_job_status(monkeypatch):
    out, sent = _run(monkeypatch, kind="job_status", notif_email=True, notif_job_status=False)
    assert out["in_app"] and not out["mailed"] and not sent
