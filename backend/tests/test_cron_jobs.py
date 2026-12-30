"""The nightly jobs, split: one endpoint per job, each with its own budget and
report, and /api/me/purge-due as the dispatcher that runs them all.

No database: every job's work is replaced (the DB half, with idempotence on
a second run, is test_cron_jobs_db.py).
Run with: python -m pytest -q backend/tests/test_cron_jobs.py
"""
import asyncio
import json
import logging
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "backend"))

import index  # noqa: E402
from services import cron_jobs, plans  # noqa: E402

AUTH = {"Authorization": "Bearer s3cret"}


def _ok(result):
    async def run(_budget):
        return dict(result)
    return run


@pytest.fixture
def jobs(monkeypatch):
    """Every job replaced by one that records its call and returns a count."""
    calls: list[str] = []
    fake = []
    for j in cron_jobs.JOBS:
        def make(name):
            async def run(_budget):
                calls.append(name)
                return {f"{name}_done": 1}
            return run
        fake.append(cron_jobs.Job(j.name, make(j.name), j.budget_s, j.what))
    _install(monkeypatch, fake)
    return calls


def _install(monkeypatch, fake):
    monkeypatch.setattr(cron_jobs, "JOBS", tuple(fake))
    monkeypatch.setattr(cron_jobs, "BY_NAME", {j.name: j for j in fake})


def _replace(monkeypatch, name, run, budget_s=None):
    fake = [cron_jobs.Job(j.name, run if j.name == name else j.run,
                          budget_s if (budget_s and j.name == name) else j.budget_s, j.what)
            for j in cron_jobs.JOBS]
    _install(monkeypatch, fake)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("PURGE_SECRET", "s3cret")
    return TestClient(index._build_app())


# ── secret ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/api/cron/quote_expiry", "/api/cron", "/api/me/purge-due",
                                  "/api/cron/no_such_job"])
def test_secret_required(client, jobs, path):
    assert client.get(path).status_code == 403
    assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 403
    assert client.post(path, headers={"x-purge-secret": "nope"}).status_code in (403, 405)
    assert jobs == [], "nothing ran without the secret"


def test_without_a_configured_secret_nothing_runs(monkeypatch, jobs):
    monkeypatch.delenv("PURGE_SECRET", raising=False)
    c = TestClient(index._build_app())
    assert c.get("/api/cron/erasure", headers=AUTH).status_code == 503
    assert c.get("/api/me/purge-due", headers=AUTH).status_code == 503
    assert jobs == []


def test_both_headers_and_methods(client, jobs):
    assert client.get("/api/cron/quote_expiry", headers=AUTH).status_code == 200
    assert client.post("/api/cron/quote_expiry", headers={"x-purge-secret": "s3cret"}).status_code == 200
    assert jobs == ["quote_expiry", "quote_expiry"]


def test_unknown_job_is_404_only_with_the_secret(client, jobs):
    assert client.get("/api/cron/no_such_job", headers=AUTH).status_code == 404
    assert client.get("/api/cron/no_such_job").status_code == 403


# ── one job alone ──────────────────────────────────────────────────────

def test_one_job_runs_alone_and_reports(client, jobs):
    r = client.get("/api/cron/held_enquiries", headers=AUTH)
    assert r.status_code == 200, r.text
    body = r.json()
    assert jobs == ["held_enquiries"], "only that job ran"
    assert body["job"] == "held_enquiries" and body["ok"] is True
    assert body["result"] == {"held_enquiries_done": 1}
    assert body["seconds"] >= 0 and body["budget_s"] > 0
    assert "error" not in body


def test_failing_job_is_500_with_its_error(client, jobs, monkeypatch, caplog):
    async def boom(_budget):
        raise RuntimeError("table locked, postgresql://u:pw@host/db")
    _replace(monkeypatch, "quote_expiry", boom)
    caplog.set_level(logging.ERROR)
    r = client.get("/api/cron/quote_expiry", headers=AUTH)
    assert r.status_code == 500
    body = r.json()
    assert body["ok"] is False and body["error"].startswith("RuntimeError: table locked")
    assert "pw@" not in body["error"], "no credentials in a report"
    assert "cron: job quote_expiry failed" in caplog.text


def test_a_job_that_overruns_its_budget_is_stopped_and_reported(client, jobs, monkeypatch):
    async def slow(_budget):
        await asyncio.sleep(5)
        return {"never": 1}
    _replace(monkeypatch, "build_expiry", slow, budget_s=0.2)
    r = client.get("/api/cron/build_expiry", headers=AUTH)
    assert r.status_code == 500
    body = r.json()
    assert body["timed_out"] is True and body["ok"] is False
    assert body["seconds"] < 2, "stopped at its budget, not after the job's own time"


def test_a_jobs_own_timeout_is_a_failure_not_a_budget_overrun(client, jobs, monkeypatch):
    async def connect_timeout(_budget):
        raise asyncio.TimeoutError()
    _replace(monkeypatch, "quote_expiry", connect_timeout)
    body = client.get("/api/cron/quote_expiry", headers=AUTH).json()
    assert body["ok"] is False and "timed_out" not in body
    assert body["error"].startswith("TimeoutError")


def test_postponed_erasure_fails_the_erasure_job(client, jobs, monkeypatch):
    _replace(monkeypatch, "erasure", _ok({"deleted": 0, "postponed": [{"user_id": "u1"}]}))
    r = client.get("/api/cron/erasure", headers=AUTH)
    assert r.status_code == 500
    assert r.json()["error"] == "1 postponed"


def test_every_budget_fits_the_function_limit():
    limit = json.loads((ROOT / "vercel.json").read_text())["functions"]["api/index.py"]["maxDuration"]
    for j in cron_jobs.JOBS:
        assert 0 < j.budget_s < limit, j.name
    assert cron_jobs.DISPATCH_BUDGET_S < limit


def test_campaign_tick_soft_budget_leaves_room(monkeypatch):
    """The tick stops starting sends well inside the job's hard budget."""
    from db import pg
    from routes import campaign_routes
    seen = {}

    async def fetchval(sql, *a):
        return True if "to_regclass" in sql else 0

    async def tick(**kw):
        seen.update(kw)
        return {"sent": 0}
    monkeypatch.setattr(pg, "fetchval", fetchval)
    monkeypatch.setattr(campaign_routes, "tick", tick)
    asyncio.run(cron_jobs.BY_NAME["campaign_tick"].run(50.0))
    # Hourly now (migration 105): the steps go from their send time on, so
    # the job no longer asks for the old nightly mode.
    assert not seen.get("nightly") and seen["budget_s"] <= 35.0
    # The send-time floor holds on every day for the hourly job: an overdue
    # step never goes out in the night.
    assert seen.get("hourly") is True
    asyncio.run(cron_jobs.BY_NAME["campaign_tick"].run(5.0))
    assert seen["budget_s"] == 1.0


# ── the dispatcher ─────────────────────────────────────────────────────

def test_dispatcher_runs_every_job_in_order(client, jobs):
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 200, r.text
    body = r.json()
    names = [j.name for j in cron_jobs.JOBS]
    assert jobs == names
    assert [rep["job"] for rep in body["jobs"]] == names
    assert all(rep["ok"] for rep in body["jobs"])
    # The old flat shape: every job's keys at the top level.
    for n in names:
        assert body[f"{n}_done"] == 1
    assert "failures" not in body


def test_one_failing_job_does_not_stop_the_others(client, jobs, monkeypatch):
    async def boom(_budget):
        raise RuntimeError("price index broke")
    _replace(monkeypatch, "price_index", boom)
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 500
    body = r.json()
    names = [j.name for j in cron_jobs.JOBS]
    assert jobs == [n for n in names if n != "price_index"], "every other job still ran"
    assert body["failures"] == [{"step": "price_index", "error": "RuntimeError: price index broke"}]
    rep = {x["job"]: x for x in body["jobs"]}
    assert rep["price_index"]["ok"] is False
    assert all(rep[n]["ok"] for n in names if n != "price_index")
    assert body["held_enquiries_done"] == 1, "the last job ran after the failure"


def test_dispatcher_reports_jobs_it_had_no_time_for(client, jobs, monkeypatch):
    async def slow(_budget):
        await asyncio.sleep(5)
    _replace(monkeypatch, "erasure", slow)
    monkeypatch.setattr(cron_jobs, "DISPATCH_BUDGET_S", 0.3)
    monkeypatch.setattr(cron_jobs, "MIN_JOB_S", 0.2)
    r = client.get("/api/me/purge-due", headers=AUTH)
    assert r.status_code == 500
    body = r.json()
    rep = {x["job"]: x for x in body["jobs"]}
    assert rep["erasure"]["timed_out"] is True
    later = [j.name for j in cron_jobs.JOBS][1:]
    assert all(rep[n]["error"].startswith("not started") for n in later)
    assert {f["step"] for f in body["failures"]} == {"erasure", *later}
    assert jobs == [], "no later job started after the budget was used up"
    for x in body["jobs"]:
        assert {"job", "ok", "seconds", "budget_s", "result", "error"} <= set(x), x


# ── schedule and routing ───────────────────────────────────────────────

# Jobs that run more often than once a day (migration 105): the campaign
# tick every hour, the preview-build queue every ten minutes.
OFTEN = {"/api/cron/campaign_tick": ("7", "*"), "/api/cron/demo_build_queue": ("*/10", "*")}


def test_vercel_schedules_every_job_once_in_dispatcher_order():
    crons = json.loads((ROOT / "vercel.json").read_text())["crons"]
    paths = [c["path"] for c in crons]
    assert paths == [f"/api/cron/{j.name}" for j in cron_jobs.JOBS]
    minutes = []
    for c in crons:
        minute, hour, dom, month, dow = c["schedule"].split()
        assert (dom, month, dow) == ("*", "*", "*"), "every day"
        if c["path"] in OFTEN:
            assert (minute, hour) == OFTEN[c["path"]], c
            continue
        minutes.append(int(hour) * 60 + int(minute))
    assert minutes == sorted(minutes) and len(set(minutes)) == len(minutes), \
        "one after the other, in order, never two at the same minute"


def test_cron_routes_are_not_tenant_routes():
    assert "/api/cron/erasure".startswith(plans.NOT_TENANT_PREFIXES)
    assert plans.route_allowed_when_read_only("POST", "/api/cron/{job}")


def test_list_of_jobs(client, jobs):
    r = client.get("/api/cron", headers=AUTH)
    assert r.status_code == 200
    assert [j["job"] for j in r.json()["jobs"]] == [j.name for j in cron_jobs.JOBS]
    assert jobs == []


# ── review fixes: report what was done, secrets, the tick's hour ───────

def test_a_non_ascii_secret_header_is_403_not_500(client, jobs):
    for path in ("/api/cron/erasure", "/api/cron", "/api/me/purge-due", "/api/recurring/top-up"):
        r = client.get(path, headers={"x-purge-secret": "\u00e4".encode("latin-1")})
        assert r.status_code == 403, (path, r.status_code)
        r = client.get(path, headers={"Authorization": "Bearer \u00e4\u00f6".encode("latin-1")})
        assert r.status_code == 403, (path, r.status_code)
    assert jobs == []


def test_a_timed_out_job_reports_what_it_had_done(client, jobs, monkeypatch):
    async def slow(_budget):
        cron_jobs.progress()["things_done"] = 3
        await asyncio.sleep(5)
    _replace(monkeypatch, "quote_expiry", slow, budget_s=0.3)
    r = client.get("/api/cron/quote_expiry", headers=AUTH)
    body = r.json()
    assert r.status_code == 500 and body["timed_out"] is True
    assert body["result"] == {"things_done": 3, "partial": True}


def test_a_timed_out_job_without_progress_reports_nothing(client, jobs, monkeypatch):
    async def slow(_budget):
        await asyncio.sleep(5)
    _replace(monkeypatch, "quote_expiry", slow, budget_s=0.2)
    body = client.get("/api/cron/quote_expiry", headers=AUTH).json()
    assert body["timed_out"] is True and body["result"] == {}


def test_progress_outside_a_job_is_a_throwaway():
    cron_jobs.progress()["x"] = 1
    assert cron_jobs.progress() == {}


def _stalled(monkeypatch, module, name, writes):
    """Replace a repository call by one that records progress, then hangs."""
    async def fake(*_a, progress=None, **_kw):
        assert progress is not None, "the job passes its progress record"
        progress.update(writes)
        await asyncio.sleep(5)
    monkeypatch.setattr(module, name, fake)


def test_erasure_stopped_at_its_budget_reports_who_was_erased(monkeypatch):
    from repositories import privacy
    _stalled(monkeypatch, privacy, "purge_due", {"deleted": 1, "user_ids": ["u1"]})
    rep = asyncio.run(cron_jobs.run_job("erasure", budget_s=0.3))
    assert rep["timed_out"] is True and rep["ok"] is False
    assert rep["result"] == {"deleted": 1, "user_ids": ["u1"], "partial": True}


def test_build_expiry_stopped_during_interrupts_reports_the_closed_builds(monkeypatch):
    from services import site_builder
    _stalled(monkeypatch, site_builder, "expire_stuck", {"prospect_builds_expired": 2})
    rep = asyncio.run(cron_jobs.run_job("build_expiry", budget_s=0.3))
    assert rep["timed_out"] is True
    assert rep["result"] == {"prospect_builds_expired": 2, "partial": True}


def _fake_tick(monkeypatch, answer, writes=None, hang=False):
    from db import pg
    from routes import campaign_routes

    async def fetchval(sql, *a):
        return True if "to_regclass" in sql else 0

    async def tick(*, progress=None, **_kw):
        if writes:
            progress.update(writes)
        if hang:
            await asyncio.sleep(5)
        return answer
    monkeypatch.setattr(pg, "fetchval", fetchval)
    monkeypatch.setattr(campaign_routes, "tick", tick)


def test_campaign_tick_with_mail_left_over_fails_and_says_so(monkeypatch, caplog):
    _fake_tick(monkeypatch, {"sent": 4, "unclear": 0, "more": True})
    caplog.set_level(logging.ERROR)
    rep = asyncio.run(cron_jobs.run_job("campaign_tick"))
    assert rep["ok"] is False and "left unsent" in rep["error"]
    assert rep["result"]["campaign_emails_left"] is True
    assert rep["result"]["campaign_emails_sent"] == 4
    assert "campaign_tick" in caplog.text


def test_campaign_tick_without_mail_left_over_is_ok(monkeypatch):
    _fake_tick(monkeypatch, {"sent": 2, "unclear": 0, "more": False})
    rep = asyncio.run(cron_jobs.run_job("campaign_tick"))
    assert rep["ok"] is True and rep["result"]["campaign_emails_left"] is False


def test_campaign_tick_stopped_at_its_budget_reports_what_went_out(monkeypatch):
    _fake_tick(monkeypatch, {"sent": 9}, writes={"campaign_emails_sent": 1}, hang=True)
    rep = asyncio.run(cron_jobs.run_job("campaign_tick", budget_s=0.3))
    assert rep["timed_out"] is True
    assert rep["result"] == {"campaign_emails_sent": 1, "partial": True}


def test_campaign_tick_runs_every_hour():
    """Go-live W2: the tick runs hourly, so a step goes out from its send
    time on (the screens name the time per step), not once a night. One
    send per business and step stays guaranteed by the unique claim
    (migration 096), however often it runs."""
    crons = {c["path"]: c["schedule"] for c in json.loads((ROOT / "vercel.json").read_text())["crons"]}
    minute, hour, *_ = crons["/api/cron/campaign_tick"].split()
    assert hour == "*" and minute.isdigit() and 0 <= int(minute) < 60
    names = [j.name for j in cron_jobs.JOBS]
    assert names.index("objection_erasure") == names.index("erasure") + 1
    assert names.index("erasure") < names.index("price_index"), "the index after the erasure"
