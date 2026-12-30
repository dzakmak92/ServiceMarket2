"""A website enquiry is mailed whenever the Betrieb has e-mails on, even with
job-status mails switched off; other kinds still follow notif_job_status.
Mail with personal data goes only to a confirmed address (migration 100)."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services import notify  # noqa: E402


def _run(monkeypatch, *, kind, notif_email, notif_job_status, verified=True, role="tradesperson",
         **extra):
    sent = []

    async def fetchrow(*_a, **_k):
        return {"id": "u1", "email": "owner@example.test", "name": "Anna", "role": role,
                "is_email_verified": verified,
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
                                        link_to="/anfragen/x", **extra))
    return out, sent


def test_web_inquiry_mailed_with_job_status_mails_off(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=True, notif_job_status=False)
    assert out["in_app"] and out["mailed"] and len(sent) == 1


def test_web_inquiry_not_mailed_when_emails_off(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=False, notif_job_status=True)
    assert out["in_app"] and not out["mailed"] and not sent


def test_other_kinds_still_follow_job_status(monkeypatch):
    out, sent = _run(monkeypatch, kind="job_status", notif_email=True, notif_job_status=False)
    assert out["in_app"] and not out["mailed"] and not sent


def test_unverified_address_gets_no_personal_data(monkeypatch):
    """No caller text without personal data: the neutral mail goes out, so
    no notice is silently dropped (quote accepted, Abnahme, ...)."""
    for kind in ("web_inquiry", "quote_accepted", "change_order_approved", "abnahme_signed"):
        out, sent = _run(monkeypatch, kind=kind, notif_email=True, notif_job_status=True,
                         verified=False)
        assert out["in_app"] and out["mail_withheld"] and out["mailed"] and len(sent) == 1
        assert sent[0]["subject"] == notify.NEUTRAL_MAIL[0]
        assert "B" not in sent[0]["text"].split("\n\n") and sent[0]["subject"] != "T"


def test_unverified_address_gets_the_mail_without_personal_data(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=True, notif_job_status=True,
                     verified=False, mail_without_pii=("Neue Anfrage", "Details in der App"))
    assert out["mail_withheld"] and out["mailed"] and len(sent) == 1
    assert sent[0]["subject"] == "Neue Anfrage" and "Details in der App" in sent[0]["text"]
    assert "B" not in sent[0]["text"].split("\n\n")[1]


def test_admin_and_notices_without_personal_data_are_mailed(monkeypatch):
    out, sent = _run(monkeypatch, kind="web_inquiry", notif_email=True, notif_job_status=True,
                     verified=False, role="admin")
    assert out["mailed"] and not out["mail_withheld"] and sent[0]["subject"] == "T"
    out, sent = _run(monkeypatch, kind="plan_active", notif_email=True, notif_job_status=True,
                     verified=False, personal_data=False)
    assert out["mailed"] and sent[0]["subject"] == "T"
