"""The website widget's read-only answers from a short cache (W3 performance):
services/widget_cache.py and the Cache-Control / ETag of /config and /jobs
in routes/site_open_routes.py. Storage in memory; the database side is in
tests/test_widget_cache_db.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "api"))

from services import widget_cache  # noqa: E402

M, E, D = "M" * 24, "E" * 24, "D" * 24
APP = "https://app.servicemarket.test"
SITE = "https://maler.test"


@pytest.fixture
def w(monkeypatch):
    import index
    from db import pg
    from repositories import calculators as repo
    from services import plan_guard

    monkeypatch.setenv("FRONTEND_URL", APP)
    calcs = {
        M: {"id": "11111111-1111-1111-1111-111111111111", "pro_id": "p-maler", "public_key": M,
            "enabled": True, "allowed_origins": [SITE, "https://www.maler.test"], "job_keys": [],
            "headline": "Alt", "privacy_url": "https://maler.test/ds", "accent": None,
            "contact_email": "office@maler.test", "contact_phone": None, "mode": "contact"},
        E: {"id": "22222222-2222-2222-2222-222222222222", "pro_id": "p-elektrik", "public_key": E,
            "enabled": True, "allowed_origins": ["https://elektrik.test"], "job_keys": [],
            "headline": "Blitz", "privacy_url": "https://elektrik.test/ds", "accent": None,
            "contact_email": None, "contact_phone": None, "mode": "contact"},
        D: {"id": "33333333-3333-3333-3333-333333333333", "pro_id": "p-aus", "public_key": D,
            "enabled": False, "allowed_origins": [SITE], "job_keys": [], "headline": None,
            "privacy_url": None, "accent": None, "mode": "contact"},
    }
    profiles = {
        "p-maler": {"business_name": "Malerei Muster", "invoice_country": "AT",
                    "enabled_trades": ["maler"], "hourly_rate": None, "business_city": "Wien",
                    "name": "M"},
        "p-elektrik": {"business_name": "Elektro Blitz", "invoice_country": "AT",
                       "enabled_trades": ["elektrik"], "hourly_rate": 80, "business_city": "Graz",
                       "name": "E"},
        "p-aus": {"business_name": "Aus", "invoice_country": "AT", "enabled_trades": [],
                  "hourly_rate": None, "business_city": None, "name": "A"},
    }
    reads = {"by_key": 0, "profile": 0}

    async def by_key(k):
        reads["by_key"] += 1
        c = calcs.get(k)
        return dict(c) if c else None

    async def fetchrow(sql, *a):
        if "from pro_profiles p join users u" in sql:
            reads["profile"] += 1
            return dict(profiles[a[0]])
        if "lead_submission_id" in sql or "from held_enquiries" in sql:
            return None
        raise AssertionError(sql)

    async def hits_since(*_a, **_k):
        return 0, 60.0

    async def enquiry_route(_pro_id):
        return "accept", None

    monkeypatch.setattr(repo, "by_key", by_key)
    monkeypatch.setattr(repo, "hits_since", hits_since)
    monkeypatch.setattr(pg, "fetchrow", fetchrow)
    monkeypatch.setattr(plan_guard, "enquiry_route", enquiry_route)
    now = [1000.0]
    monkeypatch.setattr(widget_cache, "_clock", lambda: now[0])
    widget_cache.clear()
    from fastapi.testclient import TestClient
    client = TestClient(index._build_app())
    client.calcs, client.profiles, client.reads, client.now = calcs, profiles, reads, now
    return client


def cfg(c, key=M, origin=SITE, o=None, **headers):
    q = "?lang=de" + (f"&o={o}" if o else "")
    h = {"Origin": origin} if origin else {}
    h.update(headers)
    return c.get(f"/api/site-open/{key}/config{q}", headers=h)


# ── In-process cache ───────────────────────────────────────────────────
def test_second_config_is_served_without_database_reads(w):
    r1 = cfg(w)
    assert r1.status_code == 200 and r1.json()["headline"] == "Alt"
    assert w.reads == {"by_key": 1, "profile": 1}
    r2 = cfg(w)
    assert r2.status_code == 200 and r2.json() == r1.json()
    assert w.reads == {"by_key": 1, "profile": 1}
    assert widget_cache.stats()["hits"] == 1


def test_saving_the_calculator_or_profile_clears_the_entry(w):
    cfg(w)
    w.calcs[M]["headline"] = "Neu"
    assert cfg(w).json()["headline"] == "Alt"            # cached
    widget_cache.invalidate_pro("p-maler")               # what repo.update / profile save call
    assert cfg(w).json()["headline"] == "Neu"
    w.profiles["p-maler"]["business_name"] = "Malerei Neu"
    widget_cache.invalidate_pro("p-maler")
    assert cfg(w).json()["business"]["name"] == "Malerei Neu"


def test_invalidating_one_business_leaves_the_other_cached(w):
    cfg(w)
    cfg(w, key=E, origin="https://elektrik.test")
    widget_cache.invalidate_pro("p-elektrik")
    before = dict(w.reads)
    cfg(w)                                               # still cached
    assert w.reads == before
    cfg(w, key=E, origin="https://elektrik.test")        # read again
    assert w.reads["by_key"] == before["by_key"] + 1


def test_live_entries_expire_after_the_ttl(w):
    cfg(w)
    w.calcs[M]["headline"] = "Später"
    w.now[0] += widget_cache.TTL_LIVE - 1
    assert cfg(w).json()["headline"] == "Alt"
    w.now[0] += 2
    assert cfg(w).json()["headline"] == "Später"


def test_unknown_and_switched_off_keys_are_kept_only_seconds(w):
    unknown = "Z" * 24
    assert cfg(w, key=unknown).status_code == 404
    assert cfg(w, key=D).status_code == 404
    n = w.reads["by_key"]
    cfg(w, key=unknown), cfg(w, key=D)
    assert w.reads["by_key"] == n                        # within TTL_SHORT: no new read
    # Switched on (and a key created) elsewhere: visible after a few seconds.
    w.calcs[D]["enabled"] = True
    w.calcs[D]["privacy_url"] = "https://maler.test/ds"
    w.now[0] += widget_cache.TTL_SHORT + 0.1
    r = cfg(w, key=D)
    assert r.status_code == 200
    assert widget_cache.TTL_SHORT <= 5


def test_errors_and_disabled_answers_are_never_cacheable(w):
    for r in (cfg(w, key=D), cfg(w, key="Z" * 24), cfg(w, origin="https://fremd.test"),
              cfg(w, origin="null")):
        assert r.status_code in (403, 404)
        assert r.headers["cache-control"] == "no-store"
        assert "etag" not in r.headers


def test_enquiries_never_use_the_cache(w):
    """A calculator switched off is refused at once, even while /config is
    still cached in this process."""
    assert cfg(w).status_code == 200
    w.calcs[M]["enabled"] = False
    assert cfg(w).status_code == 200                     # cached read-only answer
    body = {"submission_id": "a" * 32, "name": "Eva", "email": "eva@kunde.test",
            "message": "Bitte um Rückruf", "consent": True}
    r = w.post(f"/api/site-open/{M}/contact", content=json.dumps(body),
               headers={"Origin": SITE, "Content-Type": "text/plain;charset=UTF-8"})
    assert r.status_code == 404


def test_the_app_preview_reads_fresh_every_time(w):
    cfg(w, origin=APP)
    cfg(w, origin=APP)
    assert w.reads["by_key"] == 2
    w.calcs[M]["headline"] = "Sofort"
    r = cfg(w, origin=APP)
    assert r.json()["headline"] == "Sofort"
    assert r.headers["cache-control"] == "no-cache"
    assert r.headers["access-control-allow-origin"] == APP


# ── Origin checks stay exact with a cached row ─────────────────────────
def test_origin_checks_are_made_per_request(w):
    assert cfg(w).headers["access-control-allow-origin"] == SITE
    r = cfg(w, origin="https://www.maler.test")
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "https://www.maler.test"
    r = cfg(w, origin="https://maler.test.evil.test")
    assert r.status_code == 403 and "access-control-allow-origin" not in r.headers
    r = cfg(w, origin="https://elektrik.test")           # the other business's site
    assert r.status_code == 403 and "access-control-allow-origin" not in r.headers
    r = cfg(w, origin="null")
    assert r.status_code == 403 and r.json()["code"] == "origin_opaque"
    # A cached row is not changed by being served.
    assert w.calcs[M]["allowed_origins"] == [SITE, "https://www.maler.test"]
    assert cfg(w).headers["vary"] == "Origin"


def test_a_removed_website_is_refused_after_the_save(w):
    cfg(w, origin="https://www.maler.test")
    w.calcs[M]["allowed_origins"] = [SITE]
    widget_cache.invalidate_pro("p-maler")
    assert cfg(w, origin="https://www.maler.test").status_code == 403


# ── HTTP caching ───────────────────────────────────────────────────────
def test_cache_control_for_a_website(w):
    r = cfg(w)
    assert r.headers["cache-control"] == f"private, max-age={int(widget_cache.TTL_LIVE)}"
    # The widget names the page origin: then a shared cache may keep it.
    r = cfg(w, o="https%3A%2F%2Fmaler.test")
    assert r.headers["cache-control"] == (
        f"public, max-age={int(widget_cache.TTL_LIVE)}, s-maxage={int(widget_cache.TTL_LIVE)}")
    # A URL naming another origin than the one asking is not shareable.
    r = cfg(w, origin="https://www.maler.test", o="https%3A%2F%2Fmaler.test")
    assert r.status_code == 200
    assert r.headers["cache-control"].startswith("private")
    assert r.headers["access-control-allow-origin"] == "https://www.maler.test"
    r = cfg(w, o="not%20an%20origin")
    assert r.headers["cache-control"].startswith("private")


def test_etag_and_304(w):
    r = cfg(w)
    tag = r.headers["etag"]
    assert tag.startswith('"') and len(tag) == 34
    r2 = cfg(w, **{"If-None-Match": tag})
    assert r2.status_code == 304 and r2.content == b""
    assert r2.headers["etag"] == tag
    assert r2.headers["access-control-allow-origin"] == SITE
    assert r2.headers["cache-control"].startswith("private")
    assert cfg(w, **{"If-None-Match": "W/" + tag}).status_code == 304
    assert cfg(w, **{"If-None-Match": '"other", ' + tag}).status_code == 304
    # A changed answer has another tag, so the stale copy is replaced.
    w.calcs[M]["headline"] = "Neu"
    widget_cache.invalidate_pro("p-maler")
    r3 = cfg(w, **{"If-None-Match": tag})
    assert r3.status_code == 200 and r3.headers["etag"] != tag
    # Another language is another body, another tag.
    r_en = w.get(f"/api/site-open/{M}/config?lang=en", headers={"Origin": SITE})
    assert r_en.headers["etag"] != r3.headers["etag"]


def test_a_304_is_refused_to_a_foreign_origin(w):
    tag = cfg(w).headers["etag"]
    r = cfg(w, origin="https://fremd.test", **{"If-None-Match": tag})
    assert r.status_code == 403


def test_jobs_answer_is_cached_too(w):
    w.calcs[E]["mode"] = "calculator"
    url = f"/api/site-open/{E}/jobs/elektrik.aussensteckdose?lang=de"
    h = {"Origin": "https://elektrik.test"}
    r = w.get(url, headers=h)
    assert r.status_code == 200, r.text
    assert r.headers["cache-control"].startswith("private") and r.headers["etag"]
    n = dict(w.reads)
    assert w.get(url, headers={**h, "If-None-Match": r.headers["etag"]}).status_code == 304
    assert w.reads == n
    # A job the business does not offer: 404, never cacheable.
    r = w.get(f"/api/site-open/{E}/jobs/maler.innenanstrich?lang=de", headers=h)
    assert r.status_code == 404 and r.headers["cache-control"] == "no-store"


def test_evict_keeps_the_cache_bounded(w, monkeypatch):
    monkeypatch.setattr(widget_cache, "MAX_ENTRIES", 4)
    for i in range(10):
        cfg(w, key=f"{i:0>24}")
    assert widget_cache.stats()["entries"] <= 4


# ── Review fixes ───────────────────────────────────────────────────────
def test_a_read_overtaken_by_an_invalidation_is_not_stored(w, monkeypatch):
    """A save that commits and invalidates between the calculator read and
    the profile read must not leave the old row cached for TTL_LIVE."""
    from repositories import calculators as repo
    real = repo.by_key

    async def by_key_then_save(k):
        row = await real(k)                    # the old row: enabled
        w.calcs[M]["enabled"] = False          # the owner switches it off ...
        widget_cache.invalidate_pro("p-maler")  # ... and the save invalidates
        return row

    monkeypatch.setattr(repo, "by_key", by_key_then_save)
    assert cfg(w).status_code == 200          # this one request saw the old row
    monkeypatch.setattr(repo, "by_key", real)
    assert widget_cache.stats()["entries"] == 0
    assert cfg(w).status_code == 404          # the next one reads the new row


def test_generation_bumps_on_every_kind_of_invalidation(w):
    for fn in (lambda: widget_cache.invalidate_pro("p-x"), lambda: widget_cache.invalidate_key(M),
               widget_cache.clear):
        g = widget_cache._generation
        fn()
        assert widget_cache._generation == g + 1


def test_an_unavailable_answer_is_kept_only_seconds(w):
    # Calculator mode with no trade the estimator offers: available false.
    w.calcs[M]["mode"] = "calculator"
    w.profiles["p-maler"]["enabled_trades"] = []
    r = cfg(w, o="https%3A%2F%2Fmaler.test")
    assert r.status_code == 200 and r.json()["available"] is False
    assert r.json()["unavailable_reason"] == "no_trades"
    # No max-age for browsers, none for the CDN: revalidated every time.
    assert r.headers["cache-control"] == "no-cache" and r.headers["etag"]
    assert "age" not in r.headers
    # In this process only TTL_SHORT seconds, then the approved trade shows.
    w.profiles["p-maler"]["enabled_trades"] = ["maler"]
    n = w.reads["by_key"]
    w.now[0] += widget_cache.TTL_SHORT - 1
    assert cfg(w).json()["available"] is False and w.reads["by_key"] == n
    w.now[0] += 1.1
    r2 = cfg(w, o="https%3A%2F%2Fmaler.test")
    assert w.reads["by_key"] == n + 1
    assert r2.status_code == 200 and r2.json()["available"] is True, r2.json()
    assert r2.headers["cache-control"].startswith("public, max-age=")


def test_age_header_counts_the_time_in_the_process_cache(w):
    r = cfg(w)
    assert "age" not in r.headers                       # read fresh
    w.now[0] += 25
    r = cfg(w)
    assert r.headers["age"] == "25"
    assert r.headers["cache-control"] == f"private, max-age={int(widget_cache.TTL_LIVE)}"
    tag = r.headers["etag"]
    r304 = cfg(w, **{"If-None-Match": tag})
    assert r304.status_code == 304 and r304.headers["age"] == "25"
    # The app's preview never carries one (no-cache, read fresh).
    assert "age" not in cfg(w, origin=APP).headers
