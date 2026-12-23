"""jobs-03 / jobs-05, without a database.

The database half is test_job_billing_status_db.py. This half pins the parts
that need no rows: a Nachtrag of EUR 0 never reaches the repository, and the
rule that moves a job along with its invoices is the same in the API and in
the repair migration.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("JWT_SECRET", "job-billing-rules-local-only")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from auth import get_current_user  # noqa: E402
from repositories import invoices, jobs  # noqa: E402
from routes import pm_pg_routes as routes  # noqa: E402

MIGRATION = ROOT / "db" / "migrations" / "079_job_status_follows_invoices.sql"


def _client(monkeypatch):
    calls = []

    async def create(*a, **kw):  # pragma: no cover - must not be reached
        calls.append(a)
        return {"id": "x", "net_amount": a[2]["net_amount"]}

    async def pro_id(user):
        return "pro-1"

    monkeypatch.setattr(routes.repo, "create_change_order", create)
    monkeypatch.setattr(routes, "require_pro_id", pro_id)
    app = FastAPI()
    app.include_router(routes.router, prefix="/api")
    app.dependency_overrides[get_current_user] = lambda: {"id": "u1", "role": "pro"}
    return TestClient(app), calls


def test_zero_nachtrag_is_refused_before_the_repository(monkeypatch):
    c, calls = _client(monkeypatch)
    # What NotesStep sent for "450,50": Number("450,50") || 0.
    for body in (
        {"title": "Steckdosen", "items": [{"description": "Steckdosen", "qty": 1, "unit_net": 0}]},
        {"title": "ohne Betrag"},
        {"title": "negativ", "net_amount": -1},
        {"title": "Gutschrift", "items": [{"description": "x", "qty": 2, "unit_net": -5}]},
    ):
        r = c.post("/api/jobs/j1/change-orders", json=body)
        assert r.status_code == 422, (body, r.status_code)
        assert r.json()["detail"] == routes.CO_ZERO
    assert calls == []


def test_a_real_amount_goes_through(monkeypatch):
    c, calls = _client(monkeypatch)
    r = c.post("/api/jobs/j1/change-orders", json={
        "title": "Steckdosen", "items": [{"description": "Steckdosen", "qty": 1, "unit_net": 450.5}]})
    assert r.status_code == 201
    assert len(calls) == 1 and calls[0][2]["net_amount"] == 450.5


def test_the_frontend_translates_the_refusal():
    client = (ROOT.parent / "frontend" / "src" / "api" / "client.js").read_text(encoding="utf-8")
    assert f"'{routes.CO_ZERO}': 'job_co_zero'" in client
    tr = (ROOT.parent / "frontend" / "src" / "translations" / "index.js").read_text(encoding="utf-8")
    assert tr.count("job_co_zero:") == 4 and tr.count("job_num_bad:") == 4
    assert tr.count("proinv_already_billed:") == 4


def _norm(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def test_billing_status_counts_what_every_offen_counts():
    """'Owed' is the receivable definition the tiles use, not a third copy."""
    assert _norm(invoices.RECEIVABLE_SQL) in _norm(jobs.BILLING_STATUS_SQL)


def test_the_repair_migration_applies_the_same_rule():
    api = _norm(jobs.BILLING_STATUS_SQL)
    mig = _norm(MIGRATION.read_text(encoding="utf-8"))
    for piece in (
        "i.type in ('standard', 'schluss') and i.status <> 'draft' and i.cancelled_at is null",
        "c.status in ('sent', 'approved')",
        "when billed and not owed and not pending then 'closed'",
        "when billed then 'invoiced'",
    ):
        assert piece in api, piece
        assert piece in mig, piece
    # Each receivable condition, written out in the migration (it cannot
    # import Python).
    for cond in ("status <> 'draft'", "payment_state in ('unpaid', 'partial', 'overdue')",
                 "outstanding > 0", "cancelled_at is null", "type <> 'storno'"):
        assert cond in _norm(invoices.RECEIVABLE_SQL).replace("','", "', '")
        assert cond in mig.replace("i.", ""), cond


def test_the_migration_only_moves_jobs_forward_and_is_idempotent():
    mig = _norm(MIGRATION.read_text(encoding="utf-8"))
    assert "j.status in ('completed', 'invoiced')" in mig      # never reopens a closed job
    assert "t.status <> t.target" in mig                        # a second run matches nothing
    assert "'completed' end" not in mig                         # never moves a job back
