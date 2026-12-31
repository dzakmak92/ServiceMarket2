"""Admin → Einrichtung without a database: settings, secrets, checks, uploads (B4-SETUP).

Run with: python -m pytest -q backend/tests/test_setup_check.py
"""
import asyncio
import json
import logging
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from auth import get_current_user, require_admin  # noqa: E402
from routes import cron_routes, profile_routes, setup_routes, upload_routes  # noqa: E402
from services import admin_mfa, cron_jobs, cron_runs, mailer, setup_check, storage  # noqa: E402

# One distinctive value per variable, so a leak names its source.
VALUES = {n: f"geheim-{n.lower().replace('_', '-')}-w3rt9x" for i in setup_check.ITEMS for n in i.names}
VALUES.update({n: f"geheim-{n.lower().replace('_', '-')}-w3rt9x" for n in setup_check.SECRETS})
VALUES["DATABASE_URL"] = "postgresql://nutzer:db-pass-w3rt9x@db.example.invalid:6543/postgres"
ADMIN = {"id": "00000000-0000-0000-0000-0000000000aa", "email": "chefin@example.com", "role": "admin"}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for n in VALUES:
        monkeypatch.delenv(n, raising=False)
    cron_runs.reset_state()
    yield
    cron_runs.reset_state()


def _items(out):
    return {i["key"]: i for g in out["groups"] for i in g["items"]}


@pytest.fixture
def client(monkeypatch):
    async def none(*_a):
        return False
    monkeypatch.setattr(admin_mfa, "enabled", none)
    monkeypatch.setattr(setup_routes, "_count_attempt", none)

    async def jobs():
        return {"ready": False, "problems": 0, "items": []}
    monkeypatch.setattr(cron_runs, "overview", jobs)
    app = FastAPI()
    app.include_router(setup_routes.router, prefix="/api")
    app.dependency_overrides[require_admin] = lambda: ADMIN
    return TestClient(app)


# ── settings ───────────────────────────────────────────────────────────

def test_every_variable_of_deploy_md_is_checked_or_excused():
    md = (ROOT / "DEPLOY.md").read_text(encoding="utf-8")
    table = md.split("## 2 · Environment variables", 1)[1].split("REACT_APP_BACKEND_URL", 1)[0]
    listed = set()
    for line in table.splitlines():
        if line.startswith("| `"):
            listed.update(re.findall(r"`([A-Z][A-Z0-9_]+)`", line.split("|")[1]))
    assert len(listed) > 30
    known = {n for i in setup_check.ITEMS for n in i.names} | set(setup_check.NOT_CHECKED)
    assert listed - known == set(), "in DEPLOY.md, but neither in ITEMS nor in NOT_CHECKED"
    assert known - listed == set(), "checked, but not in DEPLOY.md"


def test_the_bare_server_of_the_incident_is_reported(monkeypatch):
    """Nothing set for jobs, mail or storage: every one of them is named."""
    monkeypatch.setenv("DATABASE_URL", "x")
    monkeypatch.setenv("JWT_SECRET", "x")
    out = setup_check.settings(False)
    it = _items(out)
    for k in ("purge_secret", "cron_secret", "mail_provider", "storage_url", "storage_key", "frontend_url"):
        assert it[k]["state"] == "missing" and it[k]["level"] == "required", k
    assert out["missing_required"] == 6
    assert it["secrets_equal"]["state"] == "unknown", "not counted twice while one is missing"
    assert it["mfa_self"]["state"] == "missing"
    for k in ("campaign_from", "error_alerts", "audit_retention"):
        assert it[k]["state"] == "open", "an owner decision is open, not an error"


def test_everything_set(monkeypatch):
    for n, v in VALUES.items():
        monkeypatch.setenv(n, v)
    monkeypatch.setenv("CRON_SECRET", VALUES["PURGE_SECRET"])
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_MFA_REQUIRED", "1")
    monkeypatch.setenv("AI_QUOTE_ENABLED", "1")
    monkeypatch.setenv("AI_QUOTE_TOKEN_PRICES", "1,5")
    out = setup_check.settings(True)
    assert {i["state"] for i in _items(out).values()} == {"ok"}
    assert out["missing_required"] == out["missing_recommended"] == out["open_owner"] == 0


@pytest.mark.parametrize("purge,cron,state", [
    ("s3cret-long", "s3cret-long", "ok"), ("s3cret-long", "s3cret-long\n", "ok"),
    ("s3cret-long\n", "s3cret-long", "different"), ("s3cret-long", "other", "different"),
    ("s3cret-long", "", "unknown"), ("ä-secret", "ä-secret", "ok"), ("   ", "x", "unknown")])
def test_equal_means_the_call_would_pass(monkeypatch, purge, cron, state):
    monkeypatch.setenv("PURGE_SECRET", purge)
    monkeypatch.setenv("CRON_SECRET", cron)
    assert _items(setup_check.settings(False))["secrets_equal"]["state"] == state
    if state != "unknown":
        # The same verdict as the check Vercel's call has to pass.
        passes = cron_jobs.check_secret({"authorization": f"Bearer {cron}"}) is None
        assert passes == (state == "ok")


def test_pairs_and_white_space(monkeypatch):
    monkeypatch.setenv("TURNSTILE_SITE_KEY", "a")
    it = _items(setup_check.settings(False))["turnstile"]
    assert it["state"] == "half" and it["level"] == "required"
    assert [v["set"] for v in it["vars"]] == [True, False]
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "  \n")
    assert _items(setup_check.settings(False))["turnstile"]["state"] == "half", "white space is not a value"
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "b")
    assert _items(setup_check.settings(False))["turnstile"]["state"] == "ok"
    assert "smtp_login" not in _items(setup_check.settings(False)), "only with SMTP"
    monkeypatch.setenv("SMTP_HOST", "mail.example.com")
    it = _items(setup_check.settings(False))
    assert it["mail_provider"]["state"] == "ok" and it["smtp_login"]["state"] == "missing"
    monkeypatch.setenv("CLOUDE_ROUTINE_URL", "u")
    monkeypatch.setenv("CLAUDE_ROUTINE_TOKEN", "t")
    assert _items(setup_check.settings(False))["site_chat"]["state"] == "ok", "the accepted misspelling"


def test_the_ai_quote_says_what_is_missing(monkeypatch):
    def look():
        it = _items(setup_check.settings(False))
        return it["ai_quote"], it.get("ai_quote_model")
    it, m = look()
    assert (it["state"], it["level"]) == ("open", "owner") and m is None, "off is a choice, not a fault"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert look()[0]["state"] == "open", "the key alone is for the site builder"
    monkeypatch.setenv("AI_QUOTE_ENABLED", "1")
    assert look()[0]["state"] == "ok"
    monkeypatch.setenv("AI_QUOTE_ENABLED", "true")
    it = look()[0]
    assert it["state"] == "half" and it["level"] == "required" and it["vars"][0]["set"] is False
    monkeypatch.setenv("AI_QUOTE_ENABLED", "1")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    it = look()[0]
    assert it["state"] == "half" and [v["set"] for v in it["vars"]] == [True, False]
    monkeypatch.setenv("AI_QUOTE_MODEL", "another")
    for prices, state in ((None, "half"), ("cheap", "half"), ("1,5", "ok")):
        if prices:
            monkeypatch.setenv("AI_QUOTE_TOKEN_PRICES", prices)
        assert look()[1]["state"] == state, prices


# ── no secret in any answer ────────────────────────────────────────────

def _assert_clean(text, where):
    for n, v in VALUES.items():
        for part in (v, v[:12], v[-12:], "w3rt9x"):
            assert part not in text, f"{n} in {where}"


def _is_flat(body):
    """Nothing but names, states and booleans: no length, no fragment."""
    for g in body["groups"]:
        assert set(g) == {"key", "items"}
        for i in g["items"]:
            assert set(i) == {"key", "level", "state", "either", "vars"} and isinstance(i["either"], bool)
            for v in i["vars"]:
                assert set(v) == {"name", "set"} and isinstance(v["set"], bool)


def test_no_secret_value_in_any_answer_or_log(client, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    for n, v in VALUES.items():
        monkeypatch.setenv(n, v)
    r = client.get("/api/admin/setup")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    _is_flat(r.json())
    _assert_clean(r.text, "GET setup")

    # A provider and a store that echo every key back in their errors.
    words = {"REGISTRATION_MODE", "ENVIRONMENT", "VERCEL_ENV"}
    everything = " ".join(v for n, v in VALUES.items() if n not in words)

    async def deliver(**_kw):
        return mailer.Result(mailer.REFUSED, provider="resend", error=f"resend 401 {everything}")

    async def upload(*_a, **_kw):
        raise storage.StorageError(f"upload failed (403): {everything}")
    monkeypatch.setattr(mailer, "deliver", deliver)
    monkeypatch.setattr(storage, "upload", upload)
    m = client.post("/api/admin/setup/test-mail")
    s = client.post("/api/admin/setup/test-storage")
    assert m.status_code == s.status_code == 200
    assert m.json()["ok"] is False and s.json() == {
        "ok": False, "step": "write", "detail": "HTTP 403", "cleaned": True}
    _assert_clean(m.text + s.text, "the checks")
    _assert_clean(caplog.text, "the log")


def test_redact_takes_the_database_password_too(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p%40ssw0rt@h/db")
    assert setup_check.redact("auth failed for p@ssw0rt / p%40ssw0rt") == "auth failed for *** / ***"


def test_admin_only():
    app = FastAPI()
    app.include_router(setup_routes.router, prefix="/api")

    # Signed in, but a tradesperson: the real guard refuses.
    import auth

    async def tenant(_request):
        return {"id": "t", "role": "tradesperson", "email": "t@example.com"}
    old, auth.get_current_user = auth.get_current_user, tenant
    try:
        c = TestClient(app)
        assert c.get("/api/admin/setup").status_code == 403
        assert c.post("/api/admin/setup/test-mail").status_code == 403
        assert c.post("/api/admin/setup/test-storage").status_code == 403
    finally:
        auth.get_current_user = old


# ── active checks ──────────────────────────────────────────────────────

def test_mail_goes_only_to_the_signed_in_admin(client, monkeypatch):
    sent = []

    async def deliver(**kw):
        sent.append(kw)
        return mailer.Result(mailer.SENT, provider="resend", provider_id="x")
    monkeypatch.setattr(mailer, "deliver", deliver)
    r = client.post("/api/admin/setup/test-mail?to=fremd@example.com", json={"to": "fremd@example.com"})
    assert r.json()["ok"] is True and r.json()["to"] == ADMIN["email"]
    assert [m["to"] for m in sent] == [ADMIN["email"]]


def test_mail_without_a_provider_says_so(client):
    body = client.post("/api/admin/setup/test-mail").json()
    assert body["ok"] is False and body["status"] == "off"


def test_checks_are_limited(client, monkeypatch):
    keys = []

    async def over(k):
        keys.extend(k)
        return True
    monkeypatch.setattr(setup_routes, "_count_attempt", over)
    for p in ("mail", "storage"):
        r = client.post(f"/api/admin/setup/test-{p}")
        assert r.status_code == 429 and "15 Minuten" in r.json()["detail"]
    assert len({k for k, _ in keys}) == 2 and all(ADMIN["id"] in k for k, _ in keys)
    assert all(k.startswith("login_attempt:") for k, _ in keys), "swept nightly"


class Store:
    def __init__(self, monkeypatch, **broken):
        self.files, self.broken = {}, broken
        monkeypatch.setattr(storage, "is_configured", lambda: True)
        for n in ("upload", "download", "delete"):
            monkeypatch.setattr(storage, n, getattr(self, n))

    def _fail(self, what):
        if what in self.broken:
            raise self.broken[what]

    async def upload(self, bucket, key, data, *, content_type):
        storage.validate(bucket, content_type, len(data))
        self._fail("upload")
        self.files[key] = data
        self._fail("after_upload")

    async def download(self, bucket, key):
        self._fail("download")
        return self.broken.get("content", self.files[key])

    async def delete(self, bucket, key):
        self._fail("delete")
        return self.files.pop(key, None) is not None and not self.broken.get("keep")


@pytest.mark.parametrize("broken,step,cleaned,left", [
    ({}, None, True, 0),
    ({"upload": storage.StorageError("upload failed (404): no bucket")}, "write", True, 0),
    ({"after_upload": TimeoutError()}, "write", True, 0),
    ({"download": storage.StorageError("download failed (403)")}, "read", True, 0),
    ({"content": b"other"}, "compare", True, 0),
    ({"delete": storage.StorageError("x (500)")}, "delete", False, 1),
])
def test_storage_check_names_the_step_and_cleans_up(monkeypatch, broken, step, cleaned, left):
    st = Store(monkeypatch, **broken)
    res = asyncio.run(setup_check.check_storage())
    assert (res["ok"], res["step"], res["cleaned"]) == (step is None, step, cleaned), res
    assert len(st.files) == left


def test_storage_check_without_configuration():
    assert asyncio.run(setup_check.check_storage())["step"] == "config"


# ── job states ─────────────────────────────────────────────────────────

def test_job_states():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    h = lambda n: now - timedelta(hours=n)  # noqa: E731

    def st(row, scheduled=True, since=h(500)):
        return cron_runs.job_state(row, scheduled=scheduled, since=since, now=now)
    assert st({"last_ok": True, "last_ok_at": h(25)}) == "ok"
    assert st({"last_ok": True, "last_ok_at": h(26)}) == "ok", "more than 26 hours"
    assert st({"last_ok": True, "last_ok_at": h(26.1)}) == "late"
    assert st({"last_ok": False, "last_ok_at": h(24)}) == "failed"
    assert st({"last_ok": False, "last_ok_at": h(48)}) == "late"
    assert st(None) == "never" and st({}, since=h(3)) == "waiting"
    assert st({"last_ok": False}, since=h(3)) == "never", "it ran and failed: no reason to wait"
    for row in (None, {"last_ok": False}, {"last_ok": True, "last_ok_at": h(900)}):
        assert st(row, scheduled=False) == "unscheduled"
    assert "unscheduled" not in cron_runs.PROBLEMS and "waiting" not in cron_runs.PROBLEMS


def test_refusals_are_bounded(monkeypatch):
    """A flood of anonymous calls: at most one write a minute per known job
    and reason, none for an unknown name, and the answer stays the same."""
    writes = []

    async def write(sql, *args):
        writes.append(args[:2])
        return True
    monkeypatch.setattr(cron_runs, "_write", write)
    app = FastAPI()
    app.include_router(cron_routes.router, prefix="/api")
    c = TestClient(app)
    for _ in range(20):
        assert c.get("/api/cron/erasure").status_code == 503
        assert c.get("/api/cron/nope").status_code == 503
        assert c.get("/api/cron/_since").status_code == 503
    assert writes == [("erasure", "not_configured")]
    monkeypatch.setenv("PURGE_SECRET", "s3cret")
    for _ in range(20):
        assert c.get("/api/cron/erasure").status_code == 403
        assert c.get("/api/cron/erasure", headers={"Authorization": "Bearer x"}).status_code == 403
        assert c.get("/api/cron/nope").status_code == 403
    assert writes[1:] == [("erasure", "no_secret"), ("erasure", "wrong_secret")]


def test_recording_never_breaks_a_job(monkeypatch):
    from db import pg
    calls = []

    async def boom(*_a):
        calls.append(1)
        raise RuntimeError("no database")
    monkeypatch.setattr(pg, "execute", boom)

    async def fine(_b):
        return {"n": 1}
    monkeypatch.setitem(cron_jobs.BY_NAME, "quote_expiry", cron_jobs.Job("quote_expiry", fine, 5.0, ""))
    for _ in range(3):
        assert asyncio.run(cron_jobs.run_job("quote_expiry"))["ok"] is True
    assert len(calls) == 1, "rests after a failed write"


# ── uploads: what the file is, not what it is called ───────────────────

PNG = setup_check.TEST_OBJECT
JPG = b"\xff\xd8\xff\xe0" + b"0" * 40
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"0" * 20
PDF = b"%PDF-1.7\n" + b"0" * 40
HEIC = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"0" * 20
MIF1 = b"\x00\x00\x00\x18ftypmif1\x00\x00\x00\x00mif1heic" + b"0" * 20
SVG = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def test_sniff():
    for data, want in ((PNG, "image/png"), (JPG, "image/jpeg"), (WEBP, "image/webp"), (HEIC, "image/heic"),
                       (MIF1, "image/heic"), (PDF, "application/pdf"), (b"\x00\x00scan" + PDF, "application/pdf"),
                       (SVG, None), (b"<html>%PDF-1.4", None), (b"\n <!--%PDF-1.4-->", None), (b"MZ\x90", None),
                       (b"GIF89a" + b"0" * 20, None), (b"", None), (b"\xff\xd8", None), (b"RIFF1234WAVE", None),
                       (b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom", None),
                       (b"\x00\x00\x00\x18ftypavif\x00\x00\x00\x00mif1avif", None)):
        assert storage.sniff_type(data) == want, data[:20]


def test_no_bucket_takes_svg_or_html():
    for b in storage.ALL_BUCKETS:
        assert not storage.ALLOWED[b] & {"image/svg+xml", "text/html"}
        for bad in (SVG, b"<html><script>1</script>"):
            with pytest.raises(storage.StorageError, match="Bitte laden Sie die Datei als"):
                storage.check_upload(b, bad)
    assert storage.check_upload(storage.BUCKET_SIGNATURES, PNG) == "image/png"
    with pytest.raises(storage.StorageError, match="PDF-Dateien werden hier nicht angenommen.*JPG, PNG oder WebP"):
        storage.check_upload(storage.BUCKET_LOGOS, PDF)
    with pytest.raises(storage.StorageError, match="2,1 MB; erlaubt sind hier höchstens 2 MB"):
        storage.check_upload(storage.BUCKET_LOGOS, PNG + b"0" * int(2.1 * 1048576))


@pytest.fixture
def upload_client(monkeypatch):
    stored = []

    async def upload(bucket, key, data, *, content_type="application/octet-stream", upsert=False):
        stored.append((bucket, key, content_type))
        return f"{bucket}/{key}"

    async def same(*_a, **_kw):
        return "00000000-0000-0000-0000-000000000001"

    async def nothing(*_a, **_kw):
        return None
    monkeypatch.setattr(storage, "is_configured", lambda: True)
    monkeypatch.setattr(storage, "upload", upload)
    monkeypatch.setattr(storage, "signed_url", same)
    for mod in (upload_routes, profile_routes):
        monkeypatch.setattr(mod, "require_pro_id", same)
        monkeypatch.setattr(mod.pg, "fetchval", nothing)
        monkeypatch.setattr(mod.pg, "execute", nothing)
    monkeypatch.setattr(profile_routes, "_payload", nothing)
    app = FastAPI()
    app.include_router(upload_routes.router, prefix="/api")
    app.include_router(profile_routes.router, prefix="/api")
    app.dependency_overrides[get_current_user] = lambda: {"id": "u", "role": "tradesperson"}
    return TestClient(app), stored


@pytest.mark.parametrize("path,kind", [("/api/uploads", "logo"), ("/api/uploads", "signature"),
                                       ("/api/uploads", "document"), ("/api/uploads", "job_photo"),
                                       ("/api/uploads/file", "receipt"), ("/api/profile/pro/logo", None)])
def test_routes_refuse_a_lie_and_store_the_truth(upload_client, path, kind):
    client, stored = upload_client
    data = {"kind": kind} if kind else {}
    for name, body, declared in (("logo.svg", SVG, "image/svg+xml"), ("logo.png", SVG, "image/png"),
                                 ("scan.png", b"<html>x</html>", "image/png")):
        r = client.post(path, files={"file": (name, body, declared)}, data=data)
        assert r.status_code == 400 and "Bitte laden Sie" in r.json()["detail"], (name, r.text)
    assert stored == []
    # A real PNG under a wrong name and type is a PNG.
    r = client.post(path, files={"file": ("bild.html", PNG, "text/html")}, data=data)
    assert r.status_code == 201, r.text
    assert stored[0][2] == "image/png" and stored[0][1].endswith(".png")


def test_the_answer_is_json_serialisable(client):
    json.dumps(client.get("/api/admin/setup").json())
