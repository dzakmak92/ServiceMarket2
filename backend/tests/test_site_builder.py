"""pytest tests/test_site_builder.py   (or: python3 tests/test_site_builder.py)

The "Build website" backend without the network: the page check, the
research (httpx.MockTransport stands in for treg and the business website),
the one-time agent/environment/skill setup, the session start and the job
state machine (a fake AsyncAnthropic client and an in-memory job store that
mirrors PgJobStore), and the three routes with the admin check overridden.
No call leaves the machine and no key is needed.
"""
import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import anthropic  # noqa: E402

from services import site_builder as sb  # noqa: E402
from services.site_builder_qa import check_html  # noqa: E402

PID = "11111111-1111-1111-1111-111111111111"

GOOD_PAGE = """<!doctype html><html lang="de-AT"><head><meta charset="utf-8">
<meta name="robots" content="noindex, nofollow"><title>Dach Muster</title>
<style>@media (prefers-reduced-motion: reduce){*{animation:none}}</style></head>
<body><div class="badge">Entwurf von ServiceMarket für Dach Muster · nicht öffentlich</div>
<h1>Dach Muster – Ihr Dachdecker in Graz</h1><a href="tel:+433161234">0316 1234</a>
<p>[[BITTE ERGÄNZEN: Gründungsjahr]]</p>
<footer>Impressum · Umsetzung: ServiceMarket (Demo-Entwurf)</footer>
<script>new IntersectionObserver(function(){})</script></body></html>"""

BAD_PAGE = """<!doctype html><html lang="de"><head><title>x</title>
<script src="https://cdn.example.com/x.js"></script></head>
<body><h1>A</h1><h1>B</h1><iframe src="https://maps.google.com"></iframe></body></html>"""

PROSPECT = {"id": PID, "name": "Dach Muster", "category_key": "dach", "city": "Graz", "country": "AT",
            "street": "Hauptstraße 1", "postal_code": "8010", "phone": "+43 316 1234",
            "website": "https://www.dach-muster.at", "place_id": "ChIJ_test", "rating": 4.8,
            "review_count": 31, "gmaps_category": "Dachdecker"}


def run(coro):
    return asyncio.run(coro)


def _now():
    return datetime.now(timezone.utc)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "TREG_TOKEN", "SITE_BUILDER_BUDGET_USD", "SITE_BUILDER_MAX_MINUTES"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(sb, "OUTPUT_RETRY_PAUSE_S", 0)
    # A small stand-in skill, so the hashes do not depend on the real files.
    monkeypatch.setattr(sb, "skill_files", lambda: [("hosting-manager/SKILL.md", b"# skill v1", "text/markdown")])


# ── In-memory job store (same contract as PgJobStore) ───────────────────

class MemoryJobStore:
    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.research: dict[str, dict] = {}
        self.cfg: dict = {}
        self.locked = False
        self.demos: list[dict] = []
        self.activities: list[dict] = []
        self.names = {PID: "Dach Muster"}
        self._n = 0

    async def latest(self, pid):
        rows = [j for j in self.jobs.values() if j["prospect_id"] == pid]
        return dict(max(rows, key=lambda j: j["started_at"])) if rows else None

    async def get(self, jid):
        return dict(self.jobs[jid]) if jid in self.jobs else None

    async def create(self, pid, by, budget):
        if any(j["prospect_id"] == pid and j["status"] in sb.ACTIVE for j in self.jobs.values()):
            return None
        self._n += 1
        jid = f"job-{self._n}"
        t = _now()
        self.jobs[jid] = {"id": jid, "prospect_id": pid, "status": "researching", "stage": "Recherche läuft",
                          "error": None, "session_id": None, "agent_id": None, "agent_version": None,
                          "demo_id": None, "cost_usd": None, "budget_usd": budget, "research_summary": None,
                          "repair_attempts": 0, "finish_attempts": 0, "summary": None, "created_by": by,
                          "started_at": t, "updated_at": t, "polled_at": None, "finished_at": None}
        return dict(self.jobs[jid])

    async def research_of(self, jid):
        return self.research.get(jid)

    async def update(self, jid, **f):
        j = self.jobs[jid]
        for k, v in f.items():
            if k == "research":
                self.research[jid] = v
            elif k == "qa":
                j["qa"] = v
            elif k in ("finished_at", "polled_at") and v == "now":
                j[k] = _now()
            else:
                j[k] = v
        j["updated_at"] = _now()
        return dict(j)

    async def claim(self, jid, frm, to, stale_s=0):
        j = self.jobs[jid]
        stale = j["status"] == to and stale_s > 0 and (_now() - j["updated_at"]).total_seconds() > stale_s
        if j["status"] not in frm and not stale:
            return None
        j["status"] = to
        j["updated_at"] = _now()
        if to == "finishing":
            j["finish_attempts"] += 1
        return dict(j)

    async def mark_polled(self, jid, min_interval_s):
        j = self.jobs[jid]
        if j["polled_at"] and (_now() - j["polled_at"]).total_seconds() < min_interval_s:
            return False
        j["polled_at"] = _now()
        return True

    async def store_demo(self, job, title, html, note):
        did = f"demo-{len(self.demos) + 1}"
        self.demos.append({"id": did, "prospect_id": job["prospect_id"], "kind": "site", "title": title,
                           "html": html})
        self.activities.append({"prospect_id": job["prospect_id"], "kind": "note", "outcome": "demo_built",
                                "body": note, "created_by": self.jobs[job["id"]].get("created_by")})
        return did

    async def prospect_name(self, pid):
        return self.names.get(pid)

    async def settings(self):
        return dict(self.cfg)

    async def save_settings(self, value):
        self.cfg = dict(value)

    async def try_lock(self, ttl_s=120):
        if self.locked:
            return False
        self.locked = True
        return True

    async def unlock(self):
        self.locked = False

    def set_job(self, jid, **f):
        self.jobs[jid].update(f)


# ── Fake AsyncAnthropic ──────────────────────────────────────────────────

def _api_error(cls, status, message):
    req = httpx.Request("POST", "https://api.anthropic.invalid/v1/x")
    return cls(message, response=httpx.Response(status, request=req), body={"error": {"message": message}})


class FakeClient:
    """Records every call; `session` / `events` / `files` drive what the
    session looks like to `inspect` and `fetch_output`."""

    def __init__(self):
        self.calls: list[tuple] = []
        self.session = {"id": "sesn_1", "status": "running", "usage": {"list_cost": {"amount": "123"}},
                        "outcome_evaluations": []}
        self.events: list[dict] = []          # newest first, as events.list(order="desc") returns
        self.files: list[dict] = []
        self.blobs: dict[str, bytes] = {}
        self.reject_async_tools = False
        self.missing_session = False
        rec = self._rec

        async def skills_create(**kw):
            rec("skills.create", kw)
            return SimpleNamespace(id="skill_1", latest_version_id="v1")

        async def skills_version(skill_id, **kw):
            rec("skills.versions.create", skill_id, kw)
            return SimpleNamespace(id="v2")

        async def env_create(**kw):
            rec("environments.create", kw)
            return SimpleNamespace(id="env_1")

        async def env_update(eid, **kw):
            rec("environments.update", eid, kw)
            return SimpleNamespace(id=eid)

        async def agent_create(**kw):
            rec("agents.create", kw)
            return SimpleNamespace(id="agent_1", version=1)

        async def agent_update(aid, **kw):
            rec("agents.update", aid, kw)
            return SimpleNamespace(id=aid, version=2)

        async def files_upload(file):
            rec("files.upload", file[0])
            return SimpleNamespace(id=f"file_{file[0]}")

        async def files_list(**kw):
            rec("files.list", kw)
            return SimpleNamespace(data=list(self.files))

        async def files_download(fid):
            rec("files.download", fid)

            async def read():
                return self.blobs[fid]
            return SimpleNamespace(read=read)

        async def sess_create(**kw):
            rec("sessions.create", kw)
            if self.reject_async_tools and "async_tools" in kw:
                raise _api_error(anthropic.BadRequestError, 400, "async_tools_unsupported for this model")
            return SimpleNamespace(id="sesn_1")

        async def sess_retrieve(sid):
            rec("sessions.retrieve", sid)
            if self.missing_session:
                raise _api_error(anthropic.NotFoundError, 404, "session not found")
            return self.session

        async def ev_list(sid, **kw):
            rec("events.list", sid, kw)
            evs = self.events
            if kw.get("types"):
                evs = [e for e in evs if e["type"] in kw["types"]]
            return SimpleNamespace(data=evs[: kw.get("limit", 30)])

        async def ev_send(sid, events):
            rec("events.send", sid, events)
            for e in events:
                self.events.insert(0, dict(e))

        self.skills = SimpleNamespace(create=skills_create, versions=SimpleNamespace(create=skills_version))
        self.beta = SimpleNamespace(
            environments=SimpleNamespace(create=env_create, update=env_update),
            agents=SimpleNamespace(create=agent_create, update=agent_update),
            files=SimpleNamespace(upload=files_upload, list=files_list, download=files_download),
            sessions=SimpleNamespace(create=sess_create, retrieve=sess_retrieve,
                                     events=SimpleNamespace(list=ev_list, send=ev_send)),
        )

    def _rec(self, name, *args):
        self.calls.append((name, *args))

    def names(self):
        return [c[0] for c in self.calls]

    def put_output(self, html: str, fid: str = "file_out"):
        self.files = [{"id": fid, "filename": "index.html", "downloadable": True, "created_at": "2026-12-17"}]
        self.blobs[fid] = html.encode()

    def go_idle(self, stop="end_turn", message=None, **stop_extra):
        self.session["status"] = "idle"
        if message:
            self.events.insert(0, {"type": "agent.message", "content": [{"type": "text", "text": message}]})
        self.events.insert(0, {"type": "session.status_idle", "stop_reason": {"type": stop, **stop_extra}})


def building_job(store, **f):
    job = run(store.create(PID, "admin-1", 8.0))
    return run(store.update(job["id"], status="building", session_id="sesn_1", agent_id="agent_1",
                            agent_version=1, **f))


def adv(store, client, job, **kw):
    return run(sb.advance(store, lambda: client, job, force=kw.pop("force", True), **kw))


# ── The page check ──────────────────────────────────────────────────────

def test_qa_accepts_a_compliant_page():
    r = check_html(GOOD_PAGE)
    assert r["ok"], r["errors"]
    assert r["stats"]["placeholders"] == 1 and r["stats"]["tel_links"] == 1


def test_qa_lists_every_hard_failure():
    r = check_html(BAD_PAGE)
    assert not r["ok"]
    blob = " | ".join(r["errors"])
    for needle in ("robots", "Demo-Hinweis", "Impressum", "Genau eine H1", "tel:", "iframe",
                   "cdn.example.com", "prefers-reduced-motion"):
        assert needle in blob, needle


def test_qa_rejects_css_url_and_oversize():
    page = GOOD_PAGE.replace("</style>", "body{background:url(https://x.example/bg.jpg)}</style>")
    assert any("CSS url" in e for e in check_html(page)["errors"])
    page = GOOD_PAGE.replace("</style>", "body{background:url(data:image/png;base64,AAAA)}</style>")
    assert check_html(page)["ok"]
    assert any("MB" in e for e in check_html(GOOD_PAGE + " " * 4_000_000)["errors"])


# ── Research ────────────────────────────────────────────────────────────

HOME = """<html><head><title>Dach Muster – Dachdecker Graz</title>
<meta name="description" content="Steildach, Flachdach, Spenglerei"><meta name="theme-color" content="#b23a1d"></head>
<body><h1>Dach Muster</h1><h2>Unsere Leistungen</h2><a href="/leistungen">Leistungen</a>
<a href="tel:+433161234">Anrufen</a><a href="https://www.facebook.com/dachmuster">Facebook</a>
<p>Schreiben Sie an office@dach-muster.at</p><p>Mo–Fr 7:00–17:00</p>
<style>.a{color:#b23a1d}.b{color:#b23a1d}</style></body></html>"""

SERVICES = "<html><head><title>Leistungen</title></head><body><h2>Steildach</h2><a href='tel:+43664111'>Handy</a></body></html>"


def test_qa_refuses_embedded_photos():
    import base64
    photo = base64.b64encode(b"\xff\xd8\xff" + b"x" * 40_000).decode()
    page = GOOD_PAGE.replace("</style>", "</style>").replace(
        "</body>", f'<img alt="" src="data:image/jpeg;base64,{photo}"></body>')
    r = check_html(page)
    assert not r["ok"] and any("Foto" in e for e in r["errors"])
    tiny = base64.b64encode(b"\x89PNG" + b"x" * 200).decode()
    r = check_html(GOOD_PAGE.replace("</body>", f'<img alt="" src="data:image/png;base64,{tiny}"></body>'))
    assert r["ok"] and any("Rasterbild" in w for w in r["warnings"])


def mock_http(calls, serp_status=200):
    def handler(request: httpx.Request):
        url = str(request.url)
        calls.append(url)
        if url.startswith("https://treg.to/"):
            assert request.headers["X-Treg-Token"] == "tok"
            body = json.loads(request.content)
            cost = {"X-Treg-Cost-Micro": "140"}
            if url == sb.TREG_PLACES:
                assert "Dach Muster" in body["query"]
                return httpx.Response(200, headers=cost, json={"rows": [
                    {"name": "Anderer Betrieb", "place_id": "x"},
                    {"name": "Dach Muster", "place_id": "ChIJ_test", "hours": {"Mo": "7–17"},
                     "categories": ["Dachdecker"], "rating": 4.8, "review_count": 31}]})
            if url == sb.TREG_REVIEWS:
                assert body["place"] == "ChIJ_test"
                return httpx.Response(200, headers=cost, json={"rows": [
                    {"author": "Maria Huber", "rating": 5, "date": "2026-10-03T10:00:00Z",
                     "text": "Sehr  sauber\n gearbeitet, pünktlich.", "owner_reply": "Danke!"},
                    {"author": "Leer", "rating": None, "text": ""}]})
            if url == sb.TREG_SERP:
                if serp_status != 200:
                    return httpx.Response(serp_status, json={})
                return httpx.Response(200, headers=cost, json={"rows": [
                    {"url": "https://www.instagram.com/dachmuster/", "title": "Dach Muster (@dachmuster)"},
                    {"url": "https://firmen.wko.at/dach-muster/steiermark/", "title": "WKO Firmen A-Z"},
                    {"url": "https://www.dach-muster.at/kontakt", "title": "own site"},
                    {"url": "https://news.example.at/artikel", "title": "Bericht"}]})
        if url.rstrip("/") == "https://www.dach-muster.at":
            return httpx.Response(200, text=HOME)
        if url.startswith("https://www.dach-muster.at/leistungen"):
            return httpx.Response(200, text=SERVICES)
        return httpx.Response(404, text="")
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_page_facts():
    f = sb.page_facts(HOME, "https://www.dach-muster.at/")
    assert f["title"].startswith("Dach Muster")
    assert f["theme_color"] == "#b23a1d" and f["colors"][0] == "#b23a1d"
    assert "Unsere Leistungen" in f["headings"]
    assert f["phones"] == ["+433161234"]
    assert f["social_links"] == ["https://www.facebook.com/dachmuster"]
    assert "office@dach-muster.at" in f["emails"]


def test_research_collects_everything_and_drops_reviewer_names():
    calls: list[str] = []

    async def go():
        async with mock_http(calls) as http:
            return await sb.research(PROSPECT, "Dachdecker", http=http, token="tok")
    r = run(go())
    assert r["missing"] == []
    assert r["prospect"]["name"] == "Dach Muster" and r["prospect"]["google_category"] == "Dachdecker"
    assert r["google_place"]["place_id"] == "ChIJ_test" and r["google_place"]["hours"] == {"Mo": "7–17"}
    assert r["reviews"] == [{"rating": 5, "date": "2026-10-03", "text": "Sehr sauber gearbeitet, pünktlich.",
                             "owner_replied": True}]
    assert "Maria" not in json.dumps(r, ensure_ascii=False)
    wm = r["web_mentions"]
    assert [s["url"] for s in wm["socials"]] == ["https://www.instagram.com/dachmuster/"]
    assert [s["url"] for s in wm["references"]] == ["https://firmen.wko.at/dach-muster/steiermark/"]
    assert [s["url"] for s in wm["other"]] == ["https://news.example.at/artikel"]   # own site left out
    assert r["website"]["pages"] and "+43664111" in r["website"]["phones"]
    assert r["treg_cost_usd"] == pytest.approx(0.00042)
    s = sb.research_summary(r)
    assert s == {"website": True, "reviews": 1,
                 "socials": ["https://www.facebook.com/dachmuster", "https://www.instagram.com/dachmuster/"]}
    json.dumps(r, ensure_ascii=False)               # what gets uploaded must serialise


def test_research_without_treg_token_still_reads_the_website():
    calls: list[str] = []

    async def go():
        async with mock_http(calls) as http:
            return await sb.research(PROSPECT, "Dachdecker", http=http, token="")
    r = run(go())
    assert not any(c.startswith("https://treg.to/") for c in calls)
    assert any("TREG_TOKEN" in m for m in r["missing"])
    assert r["website"]["title"].startswith("Dach Muster") and r["reviews"] == []


def test_one_failing_source_does_not_sink_the_others():
    async def go():
        async with mock_http([], serp_status=500) as http:
            return await sb.research(PROSPECT, "Dachdecker", http=http, token="tok")
    r = run(go())
    assert any(m.startswith("web_mentions: TregError") for m in r["missing"])
    assert len(r["reviews"]) == 1 and r["website"] and r["google_place"]


def test_research_summary_and_public_shape():
    assert sb.research_summary(None) == {"website": False, "reviews": 0, "socials": []}
    assert sb.research_summary({"website": {"error": "HTTP 500"}})["website"] is False
    store = MemoryJobStore()
    job = run(store.create(PID, None, 8.0))
    pub = sb.public(job)
    assert set(pub) == {"id", "status", "stage", "error", "demo_id", "started_at", "finished_at",
                        "cost_usd", "research_summary", "mode", "session_url", "summary"}
    assert pub["status"] == "researching" and pub["research_summary"]["reviews"] == 0
    assert sb.public(None) is None


# ── Configuration ───────────────────────────────────────────────────────

def test_status_names_what_is_missing(monkeypatch):
    st = sb.status()
    assert st["configured"] is False and "ANTHROPIC_API_KEY" in st["missing"]
    assert st["has_treg"] is False and st["budget_usd"] == 8.0 and st["estimate_usd"] == "3–8"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    monkeypatch.setenv("TREG_TOKEN", "t")
    st = sb.status()
    assert "ANTHROPIC_API_KEY" not in st["missing"] and st["has_treg"] is True
    assert "sk-test" not in json.dumps(st)
    monkeypatch.setenv("SITE_BUILDER_BUDGET_USD", "500")
    assert sb.budget_usd() == 50.0
    monkeypatch.setenv("SITE_BUILDER_BUDGET_USD", "abc")
    assert sb.budget_usd() == 8.0


def test_agent_config_is_locked_down():
    params = sb.agent_params("skill_1", "h")
    assert params["model"] == {"id": "claude-opus-5-5", "effort": "high"}
    tools = params["tools"][0]
    assert tools["type"] == "agent_toolset_20260401"
    assert {c["name"] for c in tools["configs"] if c["enabled"] is False} == {"web_fetch", "web_search"}
    assert params["skills"] == [{"type": "custom", "skill_id": "skill_1", "version": "latest"}]
    net = sb.ENV_CONFIG["networking"]
    assert net == {"type": "limited", "allow_package_managers": True, "allow_mcp_servers": False}


# ── One-time setup ──────────────────────────────────────────────────────

def test_setup_creates_once_then_reuses(monkeypatch):
    store, client = MemoryJobStore(), FakeClient()
    cfg = run(sb.ensure_setup(client, store))
    assert client.names() == ["skills.create", "environments.create", "agents.create"]
    assert cfg["agent_id"] == "agent_1" and cfg["environment_id"] == "env_1" and cfg["skill_id"] == "skill_1"
    assert client.calls[0][1]["files"][0][0] == "hosting-manager/SKILL.md"
    assert not store.locked

    client.calls.clear()
    run(sb.ensure_setup(client, store))
    assert client.calls == []                                   # nothing changed: no API call

    monkeypatch.setattr(sb, "SYSTEM_PROMPT", sb.SYSTEM_PROMPT + "\nOne more rule.")
    cfg = run(sb.ensure_setup(client, store))
    assert client.names() == ["agents.update"] and cfg["agent_version"] == 2

    client.calls.clear()
    monkeypatch.setattr(sb, "skill_files", lambda: [("hosting-manager/SKILL.md", b"# skill v2", "text/markdown")])
    run(sb.ensure_setup(client, store))
    # A new skill version changes the agent's config hash too, so the agent follows.
    assert client.names() == ["skills.versions.create", "agents.update"]
    assert client.calls[0][1] == "skill_1"


def test_setup_waits_when_another_request_holds_the_lock():
    store, client = MemoryJobStore(), FakeClient()
    store.locked = True
    with pytest.raises(sb.SetupBusy) as e:
        run(sb.ensure_setup(client, store))
    assert client.calls == [] and "eingerichtet" in sb.describe_error(e.value)


# ── Session start ───────────────────────────────────────────────────────

def test_start_session_sends_budget_outcome_and_mounts():
    store, client = MemoryJobStore(), FakeClient()
    job = run(store.create(PID, "admin-1", 8.0))
    job = run(sb.begin(store, client, PROSPECT, "Dachdecker", job, {"prospect": {"name": "Dach Muster"}}))
    assert job["status"] == "building" and job["session_id"] == "sesn_1" and job["agent_version"] == 1
    create = next(c[1] for c in client.calls if c[0] == "sessions.create")
    assert create["budget"] == {"type": "limit", "max_list_cost": {"amount": "800", "currency": "USD"}}
    assert create["agent"] == {"type": "agent", "id": "agent_1", "version": 1}
    assert create["environment_id"] == "env_1" and create["async_tools"] == {"type": "enabled"}
    assert [r["mount_path"] for r in create["resources"]] == ["/research.json", "/site_qa.py"]
    assert [r["file_id"] for r in create["resources"]] == ["file_research.json", "file_site_qa.py"]
    ev = create["initial_events"][0]
    assert ev["type"] == "user.define_outcome" and ev["rubric"]["type"] == "text"
    assert ev["rubric"]["content"] == sb.RUBRIC and ev["max_iterations"] == 3
    assert sb.OUTPUT_PATH in ev["description"] and "Dach Muster" in ev["description"]
    assert create["metadata"] == {"prospect_id": PID, "build_id": job["id"]}


def test_start_session_retries_without_async_tools(monkeypatch):
    monkeypatch.setenv("SITE_BUILDER_BUDGET_USD", "3.5")
    store, client = MemoryJobStore(), FakeClient()
    client.reject_async_tools = True
    out = run(sb.start_session(client, store, PROSPECT, "Dachdecker", {}, "job-x"))
    creates = [c[1] for c in client.calls if c[0] == "sessions.create"]
    assert len(creates) == 2 and "async_tools" in creates[0] and "async_tools" not in creates[1]
    assert creates[1]["budget"]["max_list_cost"]["amount"] == "350"
    assert out["session_id"] == "sesn_1"


def test_failed_start_is_recorded_readably():
    store, client = MemoryJobStore(), FakeClient()

    async def boom(**kw):
        raise _api_error(anthropic.AuthenticationError, 401, "invalid x-api-key")
    client.skills.create = boom
    job = run(store.create(PID, None, 8.0))
    job = run(sb.begin(store, client, PROSPECT, "Dachdecker", job, {}))
    assert job["status"] == "failed" and "ANTHROPIC_API_KEY" in job["error"] and job["finished_at"]


# ── State machine ───────────────────────────────────────────────────────

def test_running_session_updates_stage_and_cost():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.events = [{"type": "agent.tool_use", "name": "bash",
                      "input": {"command": "python3 /mnt/session/uploads/site_qa.py out.html"}}]
    job = adv(store, client, job)
    assert job["status"] == "building" and job["stage"] == "Prüft die Seite (Selbsttest)"
    assert job["cost_usd"] == 1.23


def test_finished_session_becomes_a_demo():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.session["outcome_evaluations"] = [{"result": "satisfied", "explanation": "ok"}]
    client.put_output(GOOD_PAGE)
    client.go_idle(message="Seite fertig. Platzhalter: Gründungsjahr.")
    job = adv(store, client, job)
    assert job["status"] == "done" and job["demo_id"] == "demo-1" and job["finished_at"]
    demo = store.demos[0]
    assert demo["title"] == "Demo-Website Dach Muster" and demo["kind"] == "site" and "<h1>" in demo["html"]
    act = store.activities[0]
    assert act["kind"] == "note" and act["outcome"] == "demo_built" and act["created_by"] == "admin-1"
    for needle in ("Qualitätsprüfung bestanden", "1.23 USD", "1 Stellen [[BITTE ERGÄNZEN]]", "Seite fertig"):
        assert needle in act["body"], needle
    assert sb.public(job)["demo_id"] == "demo-1"
    assert adv(store, client, job) == job                  # done jobs are left alone


def test_failed_check_gets_one_repair_round_then_fails():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.put_output(BAD_PAGE)
    client.go_idle(message="Erste Fassung fertig.")
    job = adv(store, client, job)
    assert job["status"] == "building" and job["repair_attempts"] == 1
    sent = [c for c in client.calls if c[0] == "events.send"][-1][2][0]
    assert sent["type"] == "user.message" and "iframe" in sent["content"][0]["text"]
    assert job["summary"] == "Erste Fassung fertig."

    # The repair request is newer than the old idle: still running.
    job = adv(store, client, job)
    assert job["status"] == "building"

    client.go_idle(message="Behoben.")
    job = adv(store, client, job)
    assert job["status"] == "failed" and "Prüfung nicht bestanden" in job["error"] and "iframe" in job["error"]
    assert job["summary"] == "Erste Fassung fertig."        # the repair reply does not replace it
    assert store.demos == []


def test_repair_that_works_stores_the_demo():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.put_output(BAD_PAGE)
    client.go_idle()
    job = adv(store, client, job)
    client.put_output(GOOD_PAGE, fid="file_out2")
    client.go_idle(message="Behoben.")
    job = adv(store, client, job)
    assert job["status"] == "done" and store.demos[0]["html"] == GOOD_PAGE


def test_budget_used_up_without_a_page_fails():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.go_idle(stop="budget_reached")
    job = adv(store, client, job)
    assert job["status"] == "failed" and "Budget" in job["error"] and "8 USD" in job["error"]


def test_missing_output_waits_then_recovers_after_a_stale_finish():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.go_idle()
    job = adv(store, client, job)
    assert job["status"] == "finishing" and job["stage"] == "Warte auf die Ausgabedatei"
    assert adv(store, client, job)["status"] == "finishing"   # a fresh claim is not taken over
    store.set_job(job["id"], updated_at=_now() - timedelta(seconds=sb.FINISH_STALE_S + 5))
    client.put_output(GOOD_PAGE)
    job = adv(store, client, store.jobs[job["id"]])
    assert job["status"] == "done" and job["finish_attempts"] == 2


def test_held_tool_call_is_denied():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.go_idle(stop="requires_action", event_ids=["sevt_1", "sevt_2"])
    job = adv(store, client, job)
    assert job["status"] == "building"
    sent = [c for c in client.calls if c[0] == "events.send"][-1][2]
    assert [e["tool_use_id"] for e in sent] == ["sevt_1", "sevt_2"]
    assert {e["type"] for e in sent} == {"user.tool_confirmation"} and {e["result"] for e in sent} == {"deny"}


def test_poll_is_throttled():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    made = []
    adv(store, client, job, force=False)                    # sets polled_at
    job = run(sb.advance(store, lambda: made.append(1) or client, store.jobs[job["id"]]))
    assert made == [] and job["status"] == "building"


def test_vanished_session_fails_the_job():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    client.missing_session = True
    job = adv(store, client, job)
    assert job["status"] == "failed" and "existiert nicht mehr" in job["error"]


def test_run_past_the_time_limit_is_interrupted():
    store, client = MemoryJobStore(), FakeClient()
    job = building_job(store)
    store.set_job(job["id"], started_at=_now() - timedelta(minutes=sb.max_minutes() + 1))
    job = adv(store, client, store.jobs[job["id"]])
    assert job["status"] == "failed" and "Zeitüberschreitung" in job["error"]
    assert [c for c in client.calls if c[0] == "events.send"][-1][2] == [{"type": "user.interrupt"}]


def test_abandoned_start_fails_and_researched_start_is_handed_over():
    store, client = MemoryJobStore(), FakeClient()
    job = run(store.create(PID, None, 8.0))
    store.set_job(job["id"], updated_at=_now() - timedelta(seconds=sb.START_STALE_S + 5))
    job = adv(store, client, store.jobs[job["id"]], force=False)
    assert job["status"] == "failed" and "Zeitlimit" in job["error"] and client.calls == []

    job = run(store.create(PID, None, 8.0))
    store.set_job(job["id"], research_summary={"website": True, "reviews": 0, "socials": []})
    started = []

    async def starter(j):
        started.append(j["id"])
        return await sb.begin(store, client, PROSPECT, "Dachdecker", j, {})
    assert adv(store, client, store.jobs[job["id"]], starter=starter)["status"] == "researching"
    assert started == []                                    # the POST may still be starting it
    store.set_job(job["id"], updated_at=_now() - timedelta(seconds=sb.START_HANDOVER_S + 5))
    job = adv(store, client, store.jobs[job["id"]], starter=starter)
    assert started == [job["id"]] and job["status"] == "building"


# ── Routes ──────────────────────────────────────────────────────────────

@pytest.fixture
def api(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from auth import require_admin
    from routes import prospector_routes as pr

    app = FastAPI()
    app.include_router(pr.router, prefix="/api")
    app.dependency_overrides[require_admin] = lambda: {"id": "admin-1", "role": "admin"}
    store, client = MemoryJobStore(), FakeClient()

    async def load(pid):
        return dict(PROSPECT)

    async def fake_research(p, label, **kw):
        return {"prospect": {"name": p["name"]}, "website": {"title": "x"}, "reviews": [{"rating": 5}],
                "web_mentions": {"socials": [{"url": "https://www.instagram.com/dachmuster/"}]}}

    async def fetchval(sql, *a):
        return True
    monkeypatch.setattr(pr, "_load", load)
    monkeypatch.setattr(pr.pg, "fetchval", fetchval)
    monkeypatch.setattr(sb, "PgJobStore", lambda pg: store)
    monkeypatch.setattr(sb, "research", fake_research)
    monkeypatch.setattr(sb, "make_client", lambda: client)
    return SimpleNamespace(http=TestClient(app), store=store, client=client, pr=pr)


def test_routes_report_missing_setup(api, monkeypatch):
    r = api.http.get("/api/prospector/builder/status")
    assert r.status_code == 200 and r.json()["configured"] is False
    assert "ANTHROPIC_API_KEY" in r.json()["missing"]
    r = api.http.post(f"/api/prospector/{PID}/build")
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["detail"]
    assert api.client.calls == []

    async def no_table(sql, *a):
        return False
    monkeypatch.setattr(api.pr.pg, "fetchval", no_table)
    r = api.http.get("/api/prospector/builder/status").json()
    assert "database migration 023_prospect_builds.sql" in r["missing"]

    async def broken(pid):
        raise RuntimeError('relation "prospect_builds" does not exist')
    api.store.latest = broken
    assert api.http.get(f"/api/prospector/{PID}/build").json() is None


def test_routes_build_poll_and_conflict(api, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    monkeypatch.setattr(sb, "missing_config", lambda: [])
    r = api.http.post(f"/api/prospector/{PID}/build")
    assert r.status_code == 200, r.text
    job = r.json()
    assert job["status"] == "building" and job["research_summary"] == {
        "website": True, "reviews": 1, "socials": ["https://www.instagram.com/dachmuster/"]}
    assert "sk-test" not in r.text
    assert api.http.post(f"/api/prospector/{PID}/build").status_code == 409

    api.client.put_output(GOOD_PAGE)
    api.client.go_idle(message="Fertig.")
    r = api.http.get(f"/api/prospector/{PID}/build")
    assert r.json()["status"] == "done" and r.json()["demo_id"] == "demo-1"
    assert api.store.demos[0]["title"] == "Demo-Website Dach Muster"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))


def test_bundled_skill_matches_master():
    """backend/skills/hosting-manager must equal .claude/skills/hosting-manager.
    Re-sync with: rm -rf backend/skills/hosting-manager && cp -R .claude/skills/hosting-manager backend/skills/"""
    import hashlib
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    master, bundled = root / ".claude/skills/hosting-manager", root / "backend/skills/hosting-manager"
    def digest(d):
        return {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.rglob("*")) if p.is_file()}
    assert digest(bundled) == digest(master)


def test_capacity_limits(monkeypatch):
    """Monthly spend and concurrency ceilings from platform_settings."""
    import asyncio
    from services import site_builder as sb

    class FakePg:
        def __init__(self, setting, month_usd, running):
            self.setting, self.row = setting, {"month_usd": month_usd, "running": running}

        async def fetchval(self, sql, *a):
            return self.setting

        async def fetchrow(self, sql, *a):
            return self.row

    monkeypatch.setenv("SITE_BUILDER_BUDGET_USD", "8")
    run = asyncio.run
    assert run(sb.capacity_error(FakePg(None, 0, 0), paid=True)) is None
    assert "Website-Builds" in run(sb.capacity_error(FakePg(None, 0, 3), paid=False))   # default 3
    assert "Monatsbudget" in run(sb.capacity_error(FakePg(None, 95, 0), paid=True))     # default 100
    assert run(sb.capacity_error(FakePg(None, 95, 0), paid=False)) is None              # chat costs nothing here
    assert run(sb.capacity_error(FakePg({"monthly_usd": 500, "max_concurrent": 5}, 95, 4), paid=True)) is None
    assert "ausgeschaltet" in run(sb.capacity_error(FakePg('{"max_concurrent": 0}', 0, 0), paid=False))
