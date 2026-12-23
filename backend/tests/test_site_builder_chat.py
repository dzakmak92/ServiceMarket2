import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import site_builder_chat as chat  # noqa: E402

URL = "https://api.anthropic.com/v1/claude_code/routines/trig_abc123/fire"


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("CLAUDE_ROUTINE_URL", URL)
    monkeypatch.setenv("CLAUDE_ROUTINE_TOKEN", "tok-test")


def test_missing_config(monkeypatch):
    monkeypatch.delenv("CLAUDE_ROUTINE_URL", raising=False)
    monkeypatch.delenv("CLAUDE_ROUTINE_TOKEN", raising=False)
    assert chat.missing_config() == ["CLAUDE_ROUTINE_URL", "CLAUDE_ROUTINE_TOKEN"]
    monkeypatch.setenv("CLAUDE_ROUTINE_URL", "https://evil.example/fire")
    monkeypatch.setenv("CLAUDE_ROUTINE_TOKEN", "x")
    assert chat.missing_config()[0].startswith("CLAUDE_ROUTINE_URL (must be")


def test_configured(env):
    assert chat.configured()


def test_fire_sends_only_ids(env):
    seen = {}

    def handler(req: httpx.Request):
        seen["url"] = str(req.url)
        seen["headers"] = dict(req.headers)
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"type": "routine_fire", "claude_code_session_id": "session_1",
                                         "claude_code_session_url": "https://claude.ai/code/session_1"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await chat.fire("b-1", "p-1", http=http)
    out = asyncio.run(go())
    assert out == {"session_id": "session_1", "session_url": "https://claude.ai/code/session_1"}
    assert seen["url"] == URL
    assert seen["headers"]["authorization"] == "Bearer tok-test"
    assert seen["headers"]["anthropic-beta"] == chat.BETA
    assert json.loads(seen["body"]["text"]) == {"build_id": "b-1", "prospect_id": "p-1"}


def _fire_with(resp):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: resp)) as http:
            return await chat.fire("b", "p", http=http)
    return asyncio.run(go())


@pytest.mark.parametrize("code,word", [(401, "Token"), (404, "nicht gefunden"), (429, "Zu viele"), (500, "HTTP 500")])
def test_fire_errors(env, code, word):
    with pytest.raises(RuntimeError, match=word):
        _fire_with(httpx.Response(code, text="x"))


def test_fire_rejects_foreign_link(env):
    resp = {"claude_code_session_id": "s", "claude_code_session_url": "https://evil.example/s"}
    with pytest.raises(RuntimeError):
        _fire_with(httpx.Response(200, json=resp))


def test_stale():
    now = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
    assert not chat.is_stale({"started_at": now - timedelta(hours=2)}, now)
    assert chat.is_stale({"started_at": now - timedelta(hours=7)}, now)


def test_prompt_keeps_house_rules():
    text = (Path(chat.__file__).parent / "site_builder_chat_prompt.md").read_text()
    for must in ("noindex", "nicht öffentlich", "BITTE ERGÄNZEN", "No people and no animals", "never a head or face",
                 "routine-fire-payload", "Never", "No photos and no stock", "site_builder_qa.py"):
        assert must in text
    assert "free-licence stock" not in text


def test_routes_chat_mode(monkeypatch):
    """With a Claude Code trigger set up, the button starts a chat, stores its
    link, refuses a second start and never calls the paid API."""
    from tests.test_site_builder import PID, MemoryJobStore, FakeClient, _now  # noqa: F401
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from auth import require_admin
    from routes import prospector_routes as pr
    from services import site_builder as sb

    monkeypatch.setenv("CLAUDE_ROUTINE_URL", URL)
    monkeypatch.setenv("CLAUDE_ROUTINE_TOKEN", "tok-test")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    store, client, fired, fired_kw = MemoryJobStore(), FakeClient(), [], []

    async def load(pid):
        return {"id": pid, "name": "Dach Muster", "category_key": "dach", "do_not_contact": False}

    async def fetchval(sql, *a):
        return True

    async def execute(sql, *a):
        return "UPDATE 0"

    async def fetchrow(sql, pid, by):
        job = await store.create(pid, by, None)
        if job is None:
            return None
        store.jobs[job["id"]].update(status="building", mode="chat", stage="Claude-Code-Chat wird gestartet")
        return {"id": job["id"]}

    async def fake_fire(build_id, prospect_id, **kw):
        fired.append((build_id, prospect_id))
        fired_kw.append(kw)
        return {"session_id": "session_9", "session_url": "https://claude.ai/code/session_9"}

    monkeypatch.setattr(pr, "_load", load)
    monkeypatch.setattr(pr.pg, "fetchval", fetchval)
    monkeypatch.setattr(pr.pg, "execute", execute)
    monkeypatch.setattr(pr.pg, "fetchrow", fetchrow)
    monkeypatch.setattr(sb, "PgJobStore", lambda pg: store)
    monkeypatch.setattr(sb, "make_client", lambda: client)
    monkeypatch.setattr(chat, "fire", fake_fire)

    app = FastAPI()
    app.include_router(pr.router, prefix="/api")
    app.dependency_overrides[require_admin] = lambda: {"id": "admin-1", "role": "admin"}
    http = TestClient(app)

    st = http.get("/api/prospector/builder/status").json()
    assert st["configured"] is True and st["mode"] == "chat"
    r = http.post(f"/api/prospector/{PID}/build")
    assert r.status_code == 200, r.text
    job = r.json()
    assert job["mode"] == "chat" and job["status"] == "building"
    assert job["session_url"] == "https://claude.ai/code/session_9"
    assert fired and fired[0][1] == PID
    # The chat gets a token for this build; only its hash is kept.
    import hashlib
    tok = fired_kw[0]["token"]
    assert len(tok) >= 40 and fired_kw[0]["api"].endswith("/api")
    stored = store.jobs[job["id"]]
    assert stored["callback_hash"] == hashlib.sha256(tok.encode()).hexdigest()
    assert stored["callback_expires_at"] > datetime.now(timezone.utc) + timedelta(days=13)
    assert http.post(f"/api/prospector/{PID}/build").status_code == 409
    polled = http.get(f"/api/prospector/{PID}/build").json()
    assert polled["status"] == "building" and polled["session_url"].endswith("session_9")
    assert client.calls == []


def test_chat_title_starts_with_number_then_name():
    from services.site_builder_chat import chat_title
    assert chat_title("Weitzer Parkett", "43/VI/00001") == "43/VI/00001 · Weitzer Parkett"
    assert chat_title("A\n<b>B</b>", "49/DE/134065") == "49/DE/134065 · A bB/b"
    assert chat_title(None, None) == "ServiceMarket Demo-Website"


def test_prompt_names_the_chat():
    text = (Path(__file__).resolve().parents[1] / "services" / "site_builder_chat_prompt.md").read_text()
    assert "set_session_title" in text and "ref_code" in text


def test_accepts_cloude_spelling(monkeypatch):
    for k in ("CLAUDE_ROUTINE_URL", "CLAUDE_ROUTINE_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("CLOUDE_ROUTINE_URL", URL)
    monkeypatch.setenv("CLOUDE_ROUTINE_TOKEN", "tok")
    assert chat.configured()


def test_fire_passes_the_build_token(env):
    seen = {}

    def handler(req: httpx.Request):
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"claude_code_session_id": "s",
                                         "claude_code_session_url": "https://claude.ai/code/s"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await chat.fire("b", "p", api="https://x.at/api", token="t0k", http=http)
    asyncio.run(go())
    assert json.loads(seen["body"]["text"]) == {"build_id": "b", "prospect_id": "p",
                                                "api": "https://x.at/api", "token": "t0k"}


def test_prompt_has_no_database_access():
    """The chat reads scraped pages; it must not be told to run SQL or be
    pointed at one fixed (production) project."""
    text = (Path(chat.__file__).parent / "site_builder_chat_prompt.md").read_text()
    low = text.lower()
    for banned in ("execute_sql", "supabase project", "insert into", "update prospect", "$sm_"):
        assert banned not in low, banned
    assert "prospector-chat" in text and "Authorization: Bearer" in text
