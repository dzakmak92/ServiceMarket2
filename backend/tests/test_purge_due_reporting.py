"""purge-due reports a failing step as a 500 instead of a green run.

No database: every step's repository call is replaced.
Run with: python -m pytest -q backend/tests/test_purge_due_reporting.py
"""
import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import index  # noqa: E402
from db import pg  # noqa: E402
from repositories import invoices, privacy, quotes, recurring  # noqa: E402
from services import site_builder  # noqa: E402

AUTH = {"Authorization": "Bearer s3cret"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("PURGE_SECRET", "s3cret")

    async def purge_due(**_):
        return {"deleted": 0, "user_ids": [], "postponed": [], "files_deleted": 0, "files_kept": 0}

    async def expire_stale():
        return 2

    async def sweep():
        return {"reset_tokens_deleted": 1, "login_attempts_deleted": 3}

    async def top_up_all():
        return {"contracts": 0, "visits_created": 0, "failed": 0}

    async def mark_overdue():
        return 0

    async def expire_stuck(_pg, progress=None):
        return 0

    async def fetchval(sql, *a):
        return False            # no prospect tables in this database

    monkeypatch.setattr(privacy, "purge_due", purge_due)
    monkeypatch.setattr(quotes, "expire_stale", expire_stale)
    monkeypatch.setattr(privacy, "sweep_security_traces", sweep)
    monkeypatch.setattr(recurring, "top_up_all", top_up_all)
    monkeypatch.setattr(invoices, "mark_overdue", mark_overdue)
    monkeypatch.setattr(site_builder, "expire_stuck", expire_stuck)
    monkeypatch.setattr(pg, "fetchval", fetchval)
    return TestClient(index._build_app())


def test_clean_run_is_200(client):
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 200, r.text
    assert r.json()["quotes_expired"] == 2 and r.json()["login_attempts_deleted"] == 3
    assert "failures" not in r.json()


def test_failing_step_is_500_and_logged(client, monkeypatch, caplog):
    async def boom():
        raise RuntimeError("quotes table locked")

    monkeypatch.setattr(quotes, "expire_stale", boom)
    caplog.set_level(logging.ERROR)
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 500
    body = r.json()
    assert body["failures"] == [{"step": "quote_expiry",
                                 "error": "RuntimeError: quotes table locked"}]
    # The other steps still ran.
    assert body["login_attempts_deleted"] == 3 and body["deleted"] == 0
    assert "cron: job quote_expiry failed" in caplog.text


def test_postponed_erasure_is_a_failure(client, monkeypatch):
    async def purge_due(**_):
        return {"deleted": 0, "user_ids": [], "files_deleted": 0, "files_kept": 0,
                "postponed": [{"user_id": "u1", "error": "storage down"}]}

    monkeypatch.setattr(privacy, "purge_due", purge_due)
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 500
    assert r.json()["failures"][0]["step"] == "erasure"


def test_still_refuses_without_the_secret(client):
    assert client.get("/api/me/purge-due").status_code == 403
