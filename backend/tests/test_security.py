"""Security checks that need no database or server.

Run with: python -m pytest -q backend/tests/test_security.py
"""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import ownership  # noqa: E402

PRO = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"


# ── #22 tenant ownership ───────────────────────────────────────────────
def test_storage_ref_must_sit_under_own_prefix():
    assert ownership.storage_ref_owned(PRO, f"documents/{PRO}/a.pdf")
    assert ownership.storage_ref_owned(PRO, f"job-photos/{PRO}/job/x.jpg")
    assert ownership.storage_ref_owned(PRO, None)          # nothing to check
    assert not ownership.storage_ref_owned(PRO, f"documents/{OTHER}/a.pdf")
    assert not ownership.storage_ref_owned(PRO, f"documents/{PRO}")      # no slash after id
    assert not ownership.storage_ref_owned(PRO, f"documents/{PRO}/../{OTHER}/a.pdf")
    assert not ownership.storage_ref_owned(PRO, f"{PRO}/a.pdf")           # bucket missing


def _fake_pg(monkeypatch, owned: set):
    calls = []

    async def fetchval(sql, *args):
        calls.append((sql, args))
        return 1 if args[0] in owned and args[1] == PRO else None

    monkeypatch.setattr(ownership.pg, "fetchval", fetchval)
    return calls


def test_require_refuses_foreign_and_malformed_ids(monkeypatch):
    mine, theirs = "33333333-3333-3333-3333-333333333333", "44444444-4444-4444-4444-444444444444"
    calls = _fake_pg(monkeypatch, {mine})
    asyncio.run(ownership.require(PRO, customer_id=mine, job_id=None))
    assert "pro_id = $2" in calls[0][0] and "deleted_at is null" in calls[0][0]
    with pytest.raises(ownership.NotOwned, match="Customer not found"):
        asyncio.run(ownership.require(PRO, customer_id=theirs))
    with pytest.raises(ownership.NotOwned, match="Job not found"):
        asyncio.run(ownership.require(PRO, job_id="not-a-uuid"))
    # A LookupError, so every route that already maps those to 404 keeps doing so.
    assert issubclass(ownership.NotOwned, LookupError)


def test_line_sources_are_checked_as_a_set(monkeypatch):
    seen = []

    async def fetchval(sql, *args):
        seen.append(sql)
        return 1                      # only one of the two ids is this pro's

    monkeypatch.setattr(ownership.pg, "fetchval", fetchval)
    lines = [{"source_quote_line_id": "55555555-5555-5555-5555-555555555555"},
             {"source_quote_line_id": "66666666-6666-6666-6666-666666666666"}]
    with pytest.raises(ownership.NotOwned):
        asyncio.run(ownership.require_line_sources(PRO, lines))
    assert "q.pro_id = $2" in seen[0]
    asyncio.run(ownership.require_line_sources(PRO, [{"description": "no source"}]))
