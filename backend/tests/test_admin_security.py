"""Admin two-factor login and audit trail, without a database (W3-ADMINSEC).

- TOTP against the RFC 6238 test vectors (SHA1, SHA256, SHA512), the
  one-step window, replay refusal, the otpauth URI and the QR code.
- Recovery codes: format, hashing per account.
- The audit coverage walk: every mutating admin/owner route is in
  services/admin_audit.ACTIONS and guarded by require_admin (which writes
  the row), and ACTIONS names no route that no longer exists.
- require_admin writes one row after a successful change, none after a
  failure or a read; ADMIN_MFA_REQUIRED and an enrolled admin's session
  without a code are refused; tenants never meet the two-factor gate.
- Details are stripped of secrets and personal data.

The flows against a real database are tests/test_admin_security_db.py.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("JWT_SECRET", "w3a-unit-not-a-secret")

from services import admin_audit, admin_mfa, totp  # noqa: E402


# ── TOTP (RFC 6238 appendix B) ──────────────────────────────────────────

SEED = {"sha1": b"12345678901234567890",
        "sha256": b"12345678901234567890123456789012",
        "sha512": b"1234567890123456789012345678901234567890123456789012345678901234"}
VECTORS = [
    (59, "94287082", "46119246", "90693936"),
    (1111111109, "07081804", "68084774", "25091201"),
    (1111111111, "14050471", "67062674", "99943326"),
    (1234567890, "89005924", "91819424", "93441116"),
    (2000000000, "69279037", "90698825", "38618901"),
    (20000000000, "65353130", "77737706", "47863826"),
]


@pytest.mark.parametrize("t,sha1,sha256,sha512", VECTORS)
def test_rfc6238_vectors(t, sha1, sha256, sha512):
    assert totp.code_for_key(SEED["sha1"], t, digits=8, algo="sha1") == sha1
    assert totp.code_for_key(SEED["sha256"], t, digits=8, algo="sha256") == sha256
    assert totp.code_for_key(SEED["sha512"], t, digits=8, algo="sha512") == sha512


def test_base32_secret_matches_raw_key_and_six_digits():
    import base64
    secret = base64.b32encode(SEED["sha1"]).decode()
    # Six digits are the last six of the eight-digit vector.
    assert totp.code_at(secret, 59) == "287082"
    assert totp.code_at(secret.lower().rstrip("="), 1111111109) == "081804"


def test_window_and_replay():
    s = totp.new_secret()
    assert len(s) == 32 and s.isalnum()
    now = 1_700_000_000.0
    here = totp.step_at(now)
    assert totp.match_step(s, totp.code_at(s, now), now=now) == here
    assert totp.match_step(s, totp.code_at(s, now - 30), now=now) == here - 1
    assert totp.match_step(s, totp.code_at(s, now + 30), now=now) == here + 1
    assert totp.match_step(s, totp.code_at(s, now - 60), now=now) is None, "two steps old"
    code = totp.code_at(s, now)
    assert totp.match_step(s, code, now=now, after_step=here) is None, "used once already"
    assert totp.match_step(s, code, now=now, after_step=here - 1) == here
    assert totp.match_step(s, code[:3] + " " + code[3:], now=now) == here, "spaces are ignored"
    assert totp.match_step(s, "12345", now=now) is None
    assert totp.match_step("not base32 !", "123456", now=now) is None


def test_otpauth_uri_and_qr():
    uri = totp.otpauth_uri("JBSWY3DPEHPK3PXP", "admin@example.com")
    assert uri.startswith("otpauth://totp/ServiceMarket:admin@example.com?")
    for part in ("secret=JBSWY3DPEHPK3PXP", "issuer=ServiceMarket", "digits=6", "period=30",
                 "algorithm=SHA1"):
        assert part in uri
    qr = totp.qr_svg_data_uri(uri)
    assert qr and qr.startswith("data:image/svg+xml")


def test_recovery_codes():
    codes = admin_mfa.new_recovery_codes()
    assert len(codes) == 10 and len(set(codes)) == 10
    for c in codes:
        assert len(c) == 11 and c[5] == "-" and admin_mfa.looks_like_recovery(c)
        assert not set(c.replace("-", "")) & set("01ILO")
    c = codes[0]
    assert admin_mfa.recovery_hash("u1", c) == admin_mfa.recovery_hash("u1", c.lower().replace("-", " "))
    assert admin_mfa.recovery_hash("u1", c) != admin_mfa.recovery_hash("u2", c)
    assert not admin_mfa.looks_like_recovery("123456")


def test_required_reads_the_environment(monkeypatch):
    monkeypatch.delenv("ADMIN_MFA_REQUIRED", raising=False)
    assert not admin_mfa.required()
    for v in ("1", "true", "YES", "on"):
        monkeypatch.setenv("ADMIN_MFA_REQUIRED", v)
        assert admin_mfa.required()
    monkeypatch.setenv("ADMIN_MFA_REQUIRED", "0")
    assert not admin_mfa.required()


# ── details: no secrets, no personal data ──────────────────────────────

def test_details_strip_secrets_and_personal_data():
    body = {"status": "interested", "priority": 2, "banned": True, "name": "Maria Muster",
            "email": "maria@example.com", "phone": "+43 1 234", "notes": "ruft morgen an",
            "password": "hunter2", "code": "123456", "mfa_token": "abc", "category_key": "maler",
            "ids": ["a", "b", "c"], "trades": ["maler", "fliesen"], "address": {"city": "Wien"},
            "outcome": "Rückruf bei Frau Muster"}
    out = admin_audit.clean_body(body)
    flat = repr(out)
    for leaked in ("Maria", "maria@", "+43", "ruft", "hunter2", "123456", "abc", "Wien", "Muster"):
        assert leaked not in flat, leaked
    assert out["status"] == "interested" and out["priority"] == 2 and out["banned"] is True
    assert out["category_key"] == "maler" and out["trades"] == ["maler", "fliesen"]
    assert out["ids"] == {"count": 3}
    for k in ("name", "email", "phone", "notes", "password", "code", "mfa_token", "outcome"):
        assert k in out["_sent"], k
    assert admin_audit.clean_body(None) == {} and admin_audit.clean_body([1, 2]) == {"items": 2}


def test_ip_is_hashed():
    h = admin_audit.ip_hash("203.0.113.9")
    assert h and "203" not in h and len(h) == 32
    assert h == admin_audit.ip_hash("203.0.113.9") != admin_audit.ip_hash("203.0.113.10")
    assert admin_audit.ip_hash(None) is None


def test_retention_setting(monkeypatch):
    monkeypatch.delenv("AUDIT_RETENTION_DAYS", raising=False)
    assert admin_audit.retention_days() is None
    monkeypatch.setenv("AUDIT_RETENTION_DAYS", "365")
    assert admin_audit.retention_days() == 365
    for v in ("0", "-3", "abc", " "):
        monkeypatch.setenv("AUDIT_RETENTION_DAYS", v)
        assert admin_audit.retention_days() is None


# ── the coverage walk ──────────────────────────────────────────────────

ADMIN_PREFIXES = ("/api/admin/", "/api/owner/", "/api/campaigns", "/api/privacy/admin/")


def _app():
    spec = importlib.util.spec_from_file_location("w3a_entry", ROOT / "api" / "index.py")
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    return entry.app


def _deps(dependant):
    for d in dependant.dependencies:
        yield d.call
        yield from _deps(d)


def _admin_area(path: str) -> bool:
    if path.startswith(ADMIN_PREFIXES):
        return True
    # The Prospector's admin routes; its chat callback and public pages
    # have their own token checks and are not admin routes.
    return path == "/api/prospector" or path.startswith("/api/prospector/")


def test_every_mutating_admin_route_is_audited():
    from fastapi.routing import APIRoute
    import auth
    app = _app()
    seen, missing, unguarded = set(), [], []
    for r in app.routes:
        if not isinstance(r, APIRoute):
            continue
        guarded = auth.require_admin in set(_deps(r.dependant))
        for m in r.methods - {"GET", "HEAD", "OPTIONS"}:
            key = admin_audit.route_key(m, r.path)
            if not (guarded or _admin_area(r.path)):
                continue
            seen.add(key)
            if key not in admin_audit.ACTIONS:
                missing.append(key)
            if not guarded:
                unguarded.append(key)
    assert not missing, f"mutating admin routes without an audit action: {sorted(missing)}"
    assert not unguarded, f"admin-area routes not behind require_admin (no audit row): {sorted(unguarded)}"
    stale = set(admin_audit.ACTIONS) - seen
    assert not stale, f"ACTIONS names routes that no longer exist: {sorted(stale)}"
    assert len(seen) >= 60


def test_action_names_are_unique_and_dotted():
    names = [a for a, _ in admin_audit.ACTIONS.values()]
    assert len(names) == len(set(names))
    assert all("." in n and n == n.lower() for n in names)
    assert admin_audit.action_for("POST", "/api/admin/new-thing") == ("post /api/admin/new-thing", None)


def test_audit_view_is_admin_only():
    from fastapi.routing import APIRoute
    import auth
    app = _app()
    views = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/admin/audit")]
    assert {r.path for r in views} == {"/api/admin/audit", "/api/admin/audit/facets",
                                       "/api/admin/audit/export.csv"}
    for r in views:
        assert auth.require_admin in set(_deps(r.dependant)), r.path


def test_mfa_routes_are_not_behind_require_admin():
    """Set-up must stay reachable while ADMIN_MFA_REQUIRED refuses the
    admin routes."""
    from fastapi.routing import APIRoute
    import auth
    app = _app()
    mfa = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/auth/mfa/")]
    assert len(mfa) == 7
    for r in mfa:
        assert auth.require_admin not in set(_deps(r.dependant)), r.path


# ── require_admin: the gate and the row, with the database stubbed ─────

@pytest.fixture()
def harness(monkeypatch):
    """A tiny app behind the real require_admin, with the user lookup,
    the MFA state and the audit write replaced."""
    from fastapi import FastAPI, Depends, HTTPException
    from fastapi.testclient import TestClient
    import auth

    state = {"user": {"id": "00000000-0000-0000-0000-0000000000a1", "_id": "x", "role": "admin",
                      "email": "ops@example.com"},
             "enabled": False, "session_mfa": False, "rows": []}

    async def fake_user(request):
        request.state.session_mfa = state["session_mfa"]
        return dict(state["user"])

    async def fake_enabled(_uid):
        return state["enabled"]

    async def fake_record(**kw):
        state["rows"].append(kw)

    monkeypatch.setattr(auth, "get_current_user", fake_user)
    monkeypatch.setattr(admin_mfa, "enabled", fake_enabled)
    monkeypatch.setattr(admin_audit, "record", fake_record)
    monkeypatch.delenv("ADMIN_MFA_REQUIRED", raising=False)

    app = FastAPI()

    @app.patch("/api/admin/users/{user_id}/ban")
    async def ok(user_id: str, body: dict, _: dict = Depends(auth.require_admin)):
        admin_audit.note(extra_flag=True)
        return {"ok": True}

    @app.post("/api/admin/fails/{x}")
    async def fails(x: str, _: dict = Depends(auth.require_admin)):
        raise HTTPException(409, "no")

    @app.get("/api/admin/read")
    async def read(_: dict = Depends(auth.require_admin)):
        return {"ok": True}

    state["client"] = TestClient(app)
    return state


def test_success_writes_one_row(harness):
    c = harness["client"]
    r = c.patch("/api/admin/users/u-77/ban", json={"banned": True, "name": "Maria Muster"},
               headers={"X-Forwarded-For": "198.51.100.4"})
    assert r.status_code == 200, r.text
    assert len(harness["rows"]) == 1
    row = harness["rows"][0]
    assert row["action"] == "user.ban" and row["target_type"] == "user" and row["target_id"] == "u-77"
    assert row["actor_id"] == harness["user"]["id"] and row["method"] == "PATCH"
    assert row["ip"] == "198.51.100.4"
    assert row["details"]["body"]["banned"] is True and "Maria" not in repr(row["details"])
    assert row["details"]["note"] == {"extra_flag": True}


def test_failure_and_reads_write_nothing(harness):
    c = harness["client"]
    assert c.post("/api/admin/fails/1").status_code == 409
    assert c.get("/api/admin/read").status_code == 200
    assert harness["rows"] == []


def test_enrolled_admin_needs_a_confirmed_session(harness):
    c = harness["client"]
    harness["enabled"] = True
    r = c.get("/api/admin/read")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "mfa_step_up"
    assert c.patch("/api/admin/users/u/ban", json={}).status_code == 403
    assert harness["rows"] == [], "a refused change writes nothing"
    harness["session_mfa"] = True
    assert c.get("/api/admin/read").status_code == 200


def test_required_mode(harness, monkeypatch):
    c = harness["client"]
    monkeypatch.setenv("ADMIN_MFA_REQUIRED", "1")
    r = c.get("/api/admin/read")
    assert r.status_code == 403
    assert r.json()["detail"] == {"code": "mfa_setup_required", "message": "Zwei-Faktor einrichten"}
    harness["enabled"], harness["session_mfa"] = True, True
    assert c.get("/api/admin/read").status_code == 200
    monkeypatch.delenv("ADMIN_MFA_REQUIRED")
    harness["enabled"], harness["session_mfa"] = False, False
    assert c.get("/api/admin/read").status_code == 200, "unset: optional"


def test_tenant_is_refused_before_any_mfa_question(harness, monkeypatch):
    c = harness["client"]
    harness["user"] = {"id": "t1", "role": "tradesperson", "email": "pro@example.com",
                       "is_email_verified": True}
    monkeypatch.setenv("ADMIN_MFA_REQUIRED", "1")
    r = c.get("/api/admin/read")
    assert r.status_code == 403 and r.json()["detail"] == "Admin access required"


def test_tokens_carry_the_mfa_mark():
    import jwt
    import auth
    a = jwt.decode(auth.create_access_token("u1", "a@b.at", 2, mfa=True),
                   os.environ["JWT_SECRET"], algorithms=["HS256"])
    assert a["mfa"] == 1 and a["type"] == "access"
    r = jwt.decode(auth.create_refresh_token("u1", 2, mfa=True),
                   os.environ["JWT_SECRET"], algorithms=["HS256"])
    assert r["mfa"] == 1 and r["type"] == "refresh"
    plain = jwt.decode(auth.create_access_token("u1", "a@b.at"), os.environ["JWT_SECRET"],
                       algorithms=["HS256"])
    assert "mfa" not in plain


def test_pending_ticket_is_not_a_session():
    import jwt
    from routes import mfa_routes
    t = mfa_routes.pending_ticket("u1", 3)
    p = jwt.decode(t, os.environ["JWT_SECRET"], algorithms=["HS256"])
    assert p["type"] == "mfa_pending" and p["tv"] == 3 and p["exp"] - p["auth_time"] <= 300


def test_owner_address_untouched():
    import auth
    # The owner's address stays the hard-coded admin; this package adds a
    # second factor on top and changes nothing about who is an admin.
    assert auth.OWNER_ADMIN_EMAIL in auth._admin_emails()
