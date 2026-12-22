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


def test_update_checks_only_links_that_change():
    """An edit resends the links a row already has; one of them may since
    have been soft-deleted, and re-checking it refused the whole edit."""
    old, new = "77777777-7777-7777-7777-777777777777", "88888888-8888-8888-8888-888888888888"
    cur = {"job_id": __import__("uuid").UUID(old), "storage_ref": None}
    assert ownership.changed(cur, job_id=old, storage_ref=None) == {}
    assert ownership.changed(cur, job_id=new) == {"job_id": new}
    assert ownership.changed(None, customer_id=old) == {"customer_id": old}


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


# ── #23 user text in reportlab Paragraphs ──────────────────────────────
HOSTILE = '<Nord> & Söhne <img src="http://127.0.0.1:9/x.png"/> <b'


def _pdf_text(pdf: bytes) -> str:
    from io import BytesIO
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)


def _no_fetch(monkeypatch):
    """Fail the test if reportlab tries to open any URL or file for an <img>."""
    import reportlab.lib.utils as rl_utils
    real = rl_utils.open_for_read

    def refuse(name, *a, **k):
        # In-memory images (the GiroCode) are fine; a path or URL is not.
        if isinstance(name, str):
            raise AssertionError(f"reportlab tried to open {name}")
        return real(name, *a, **k)

    monkeypatch.setattr(rl_utils, "open_for_read", refuse)


def test_invoice_pdf_prints_markup_as_text(monkeypatch):
    import copy
    from tests.test_invoice_pdf import INVOICE
    from services.invoice_pdf import render_invoice_pdf
    _no_fetch(monkeypatch)
    inv = copy.deepcopy(INVOICE)
    inv["customer_snapshot"]["name"] = HOSTILE
    inv["pro_snapshot"]["business_name"] = HOSTILE
    inv["note"] = HOSTILE
    inv["pro_snapshot"]["invoice_footer"] = HOSTILE
    text = _pdf_text(render_invoice_pdf(inv))
    assert "<Nord> & Söhne" in text
    assert 'src="http' in text          # printed, not interpreted


def test_job_file_pdf_prints_markup_as_text(monkeypatch):
    from services import job_file_layout as layout
    _no_fetch(monkeypatch)
    L = layout._L("de")
    pdf = layout.render(
        lang="de", L=L,
        proj={"title": HOSTILE, "status": "done", "job_category": HOSTILE},
        pro_snap={"business_name": HOSTILE}, cust={"name": HOSTILE, "city": "<Wien>"},
        tasks_by_col={"done": [{"title": HOSTILE, "assignee": HOSTILE}]},
        materials=[{"name": HOSTILE, "qty": 1, "unit": "<m>", "supplier": HOSTILE}],
        diary=[{"entry_date": None, "hours": 1, "note": "[Sub] " + HOSTILE}],
        total_hours=1, change_orders=[{"number": 1, "title": HOSTILE, "status": "approved"}],
        payments=[], hourly_rate=50, quote_total=100, approved_extras=0, new_total=100,
        materials_actual=0, labour_cost=50, profit=50, margin=50.0,
        photo_flowables=[], logo_bytes=None)
    text = _pdf_text(pdf)
    assert "[Sub] <Nord> & Söhne" in text
    assert "<Wien>" in text


def test_quote_pdf_still_escapes():
    from services.quote_pdf import _esc
    assert _esc("<b>") == "&lt;b&gt;"


# ── #25 sessions end ───────────────────────────────────────────────────
def test_refresh_token_never_outlives_the_session(monkeypatch):
    import time
    import jwt
    import auth
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    now = int(time.time())
    fresh = jwt.decode(auth.create_refresh_token("u1", tv=3), "test-secret", algorithms=["HS256"])
    assert fresh["tv"] == 3 and abs(fresh["auth_time"] - now) < 5
    assert fresh["exp"] - now <= auth.REFRESH_TTL.total_seconds() + 5
    # Signed in 29 days ago: the 7-day refresh window is cut to the 30-day cap.
    old = now - 29 * 86400
    tok = jwt.decode(auth.create_refresh_token("u1", auth_time=old), "test-secret",
                     algorithms=["HS256"])
    assert tok["auth_time"] == old
    assert tok["exp"] <= old + auth.SESSION_MAX_AGE.total_seconds() + 1
    assert not auth.session_expired(old)
    assert auth.session_expired(now - 31 * 86400)


def test_access_token_carries_the_version(monkeypatch):
    import jwt
    import auth
    monkeypatch.setenv("JWT_SECRET", "test-secret")
    p = jwt.decode(auth.create_access_token("u1", "a@b.at", 7), "test-secret", algorithms=["HS256"])
    assert p["tv"] == 7 and p["type"] == "access"


# ── #26 admin rights ───────────────────────────────────────────────────
def test_owner_is_the_only_admin_by_default(monkeypatch):
    import auth
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    assert auth._admin_emails() == frozenset({auth.OWNER_ADMIN_EMAIL})
    monkeypatch.setenv("ADMIN_EMAILS", "Second@Example.at, ")
    assert auth._admin_emails() == frozenset({auth.OWNER_ADMIN_EMAIL, "second@example.at"})
    monkeypatch.setenv("ADMIN_EMAILS", "")
    assert auth.OWNER_ADMIN_EMAIL in auth._admin_emails()


def test_owner_address_needs_a_verified_account(monkeypatch):
    import auth
    monkeypatch.setattr(auth, "ADMIN_EMAILS", auth._admin_emails())
    owner = auth.OWNER_ADMIN_EMAIL
    assert auth.is_admin({"email": owner, "role": "tradesperson", "is_email_verified": True})
    assert not auth.is_admin({"email": owner, "role": "tradesperson", "is_email_verified": False})


def test_admin_email_needs_a_verified_account(monkeypatch):
    import auth
    monkeypatch.setattr(auth, "ADMIN_EMAILS", frozenset({"owner@example.at"}))
    assert not auth.is_admin({"email": "owner@example.at", "role": "tradesperson",
                              "is_email_verified": False})
    assert auth.is_admin({"email": "Owner@Example.at", "role": "tradesperson",
                          "is_email_verified": True})
    assert not auth.is_admin({"email": "someone@example.at", "role": "tradesperson",
                              "is_email_verified": True})
    assert auth.is_admin({"email": "x@y.at", "role": "admin"})
    assert not auth.is_admin(None)


# ── #28 chat build callback ────────────────────────────────────────────
def test_chat_callback_refuses_wrong_and_expired_tokens(monkeypatch):
    import asyncio
    from datetime import datetime, timedelta, timezone
    from fastapi import HTTPException
    from routes import prospector_chat_routes as cr

    good = "a" * 43
    row = {"id": "b1", "prospect_id": "p1", "status": "building", "mode": "chat", "demo_id": None,
           "callback_hash": cr.token_hash(good),
           "callback_expires_at": datetime.now(timezone.utc) + timedelta(days=1)}

    async def fetchrow(sql, bid):
        return dict(row)
    monkeypatch.setattr(cr.pg, "fetchrow", fetchrow)

    def status(auth):
        try:
            asyncio.run(cr._build("b1", auth))
            return 200
        except HTTPException as e:
            return e.status_code

    assert status(f"Bearer {good}") == 200
    assert status(None) == 401
    assert status("Bearer " + "b" * 43) == 404
    row["mode"] = "api"
    assert status(f"Bearer {good}") == 404
    row.update(mode="chat", callback_expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    assert status(f"Bearer {good}") == 404
    row.update(callback_expires_at=datetime.now(timezone.utc) + timedelta(days=1), callback_hash=None)
    assert status(f"Bearer {good}") == 404


def test_chat_save_refused_while_another_is_in_flight(monkeypatch):
    """Two /done calls at once: the second finds the build in "finishing"
    and must not store a second demo."""
    from fastapi import HTTPException
    from routes import prospector_chat_routes as cr

    build = {"id": "b1", "prospect_id": "p1", "status": "finishing", "mode": "chat", "demo_id": None}
    claims, stored = [], []

    async def fake_build(bid, auth):
        return dict(build)

    async def fetchrow(sql, *a):
        return {"name": "Muster", "do_not_contact": False}

    class Store:
        def __init__(self, _pg):
            pass

        async def claim(self, jid, frm, to, stale_s=0):
            claims.append((frm, stale_s))
            return build if build["status"] in frm else None

        async def store_demo(self, *a):
            stored.append(a)
            return "d1"

        async def update(self, *a, **k):
            return {}

    monkeypatch.setattr(cr, "_build", fake_build)
    monkeypatch.setattr(cr.pg, "fetchrow", fetchrow)
    monkeypatch.setattr(cr.site_builder, "PgJobStore", Store)
    monkeypatch.setattr(cr, "check_html", lambda html: {"ok": True, "warnings": []})
    with pytest.raises(HTTPException) as e:
        asyncio.run(cr.save_page("b1", cr.PageIn(html="<html>" + "x" * 30), "Bearer t"))
    assert e.value.status_code == 409 and not stored
    assert "finishing" not in claims[0][0] and claims[0][1] > 0
