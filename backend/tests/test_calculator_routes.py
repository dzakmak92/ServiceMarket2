"""Anfragen-Rechner without a database: the pure rules
(services/calculator_public.py) and the public routes with their storage
replaced in memory (origin check, CORS headers, text/plain parsing, honeypot,
rate limit, disabled key, trade lock, estimate_ref).

The same routes against a real database: tests/test_calculator_db.py.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "api"))
os.environ.setdefault("JWT_SECRET", "rechner-test-only-not-a-secret")

from services import calculator_public as cp  # noqa: E402
from services import estimator  # noqa: E402

SECRET = "s3cret-for-tests"


# ── Origins ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("raw,want", [
    ("example.at", "https://example.at"),
    ("  https://Example.AT/kontakt?x=1 ", "https://example.at"),
    ("www.example.at/", "https://www.example.at"),
    ("http://example.at", "http://example.at"),
    ("https://example.at:443", "https://example.at"),
    ("https://example.at:8443", "https://example.at:8443"),
    ("http://localhost:8080", "http://localhost:8080"),
    ("müller-maler.at", "https://" + "müller-maler.at".encode("idna").decode()),
])
def test_normalise_origin(raw, want):
    assert cp.normalise_origin(raw) == want


@pytest.mark.parametrize("raw", ["", "nohost", "ftp://example.at", "https://user:pw@example.at",
                                 "exa mple.at", "https://-bad-.at", "javascript:alert(1)", 42,
                                 "https://example.at:99999"])
def test_normalise_origin_refuses(raw):
    with pytest.raises(ValueError):
        cp.normalise_origin(raw)


def test_www_twin():
    assert cp.with_www_twin(["https://example.at"]) == ["https://example.at", "https://www.example.at"]
    assert cp.with_www_twin(["https://www.example.at"]) == ["https://www.example.at", "https://example.at"]
    # Any name without www gets one, multi-part suffixes and subdomains too.
    assert cp.with_www_twin(["https://meinbetrieb.co.at"]) == \
        ["https://meinbetrieb.co.at", "https://www.meinbetrieb.co.at"]
    assert cp.with_www_twin(["https://www.meinbetrieb.co.at"]) == \
        ["https://www.meinbetrieb.co.at", "https://meinbetrieb.co.at"]
    assert cp.with_www_twin(["https://shop.example.at:8443"]) == \
        ["https://shop.example.at:8443", "https://www.shop.example.at:8443"]
    # Addresses and localhost get no twin.
    assert cp.with_www_twin(["http://localhost:3000"]) == ["http://localhost:3000"]
    assert cp.with_www_twin(["http://192.168.1.20:8080"]) == ["http://192.168.1.20:8080"]
    assert cp.with_www_twin(["http://[2001:db8::1]:8080"]) == ["http://[2001:db8::1]:8080"]
    assert cp.with_www_twin(["https://example.at", "https://www.example.at"]) == \
        ["https://example.at", "https://www.example.at"]


def test_request_origin_prefers_origin_then_referer():
    assert cp.request_origin({"origin": "https://a.at", "referer": "https://b.at/x"}) == "https://a.at"
    assert cp.request_origin({"referer": "https://b.at/seite?x=1"}) == "https://b.at"
    assert cp.request_origin({"origin": "null"}) is None
    assert cp.request_origin({}) is None


# ── Trade lock ─────────────────────────────────────────────────────────
def test_offered_jobs_follow_the_current_trades_only():
    maler = cp.offered_jobs(["maler"], [], "AT")
    assert maler and {j["trade"] for j in maler} == {"maler"}
    assert cp.offered_jobs([], [], "AT") == []
    # Folierung is not a catalogue trade.
    assert cp.offered_jobs(["folierung"], [], "AT") == []
    elektrik_key = cp.offered_jobs(["elektrik"], [], "AT")[0]["key"]
    # A selection cannot widen the lock: an Elektrik key in a painter's
    # selection is not offered.
    assert cp.job_offered(elektrik_key, ["maler"], [elektrik_key], "AT") is None
    assert cp.job_offered("maler.innenanstrich", ["maler"], [], "AT")
    # A selection narrows it.
    assert cp.job_offered("maler.innenanstrich", ["maler"], ["maler.fassade"], "AT") is None
    assert cp.job_offered(None, ["maler"], [], "AT") is None


# ── Questions and answers ──────────────────────────────────────────────
def test_questions_are_public_safe():
    job = estimator.get_job("maler.innenanstrich")
    qs = cp.questions(job, "AT", "de")
    pub = cp.public_questions(qs)
    allowed = {"key", "label", "type", "unit", "scope", "required", "default", "help",
               "options", "min", "max"}
    for q in pub:
        assert set(q) == allowed, q
        assert q["type"] in ("number", "choice", "bool")
        for o in q["options"]:
            assert set(o) == {"value", "label"}
    req = [q for q in pub if q["required"]]
    assert [q["key"] for q in req] == ["wandflaeche"]
    assert {q["key"] for q in pub if q["scope"] == "customer"} == {"auftraggeber", "baujahr_gebaeude"}
    # No price or rate key text anywhere in the question set.
    blob = json.dumps(pub, ensure_ascii=False)
    assert "rate_key" not in blob and "unit_price" not in blob and "uplift" not in blob


def test_survey_fallback_for_jobs_without_a_lead_form():
    job = next(j for j in estimator.jobs() if not j.get("buyer_questions")
               and j["trade"] in estimator.OFFERED_TRADES)
    qs = cp.public_questions(cp.questions(job, "AT", "en"))
    assert qs and all(q["scope"] == "job" for q in qs)


def test_read_answers_is_strict():
    job = estimator.get_job("maler.innenanstrich")
    qs = cp.questions(job, "AT", "de")
    clean, est, cust = cp.read_answers(qs, {
        "wandflaeche": "80,5", "untergrund": "raufaser", "auftraggeber": "mieter",
        "baujahr_gebaeude": 1965, "unbekannt": "x"})
    assert clean["wandflaeche"] == 80.5 and est["wandflaeche"] == 80.5
    assert "unbekannt" not in clean and "unbekannt" not in est
    assert cust == {"auftraggeber": "mieter", "baujahr_gebaeude": 1965}
    assert "auftraggeber" not in est          # customer.type: not priced
    with pytest.raises(cp.AnswerError) as e:
        cp.read_answers(qs, {"wandflaeche": 80, "untergrund": "erfunden"})
    assert e.value.code == "invalid_answers" and e.value.field == "untergrund"
    with pytest.raises(cp.AnswerError) as e:
        cp.read_answers(qs, {"untergrund": "raufaser"})
    assert e.value.code == "missing_answers" and e.value.field == "wandflaeche"
    for bad in (-1, 0, 10**9, "abc", True, float("nan")):
        with pytest.raises(cp.AnswerError):
            cp.read_answers(qs, {"wandflaeche": bad})
    with pytest.raises(cp.AnswerError):
        cp.read_answers(qs, "nicht ein objekt")


def test_readable_answers_are_plain_words():
    job = estimator.get_job("maler.innenanstrich")
    qs = cp.questions(job, "AT", "de")
    clean, _e, _c = cp.read_answers(qs, {"wandflaeche": 1200.5, "untergrund": "raufaser"})
    rows = {r["key"]: r for r in cp.readable_answers(qs, clean)}
    assert rows["wandflaeche"]["value_label"] == "1.200,5 m2"
    assert rows["untergrund"]["value_label"] == "Raufasertapete"
    # A year is not an amount: no thousands separator.
    clean, _e, _c = cp.read_answers(qs, {"wandflaeche": 80, "baujahr_gebaeude": 1975})
    rows = {r["key"]: r for r in cp.readable_answers(qs, clean)}
    assert rows["baujahr_gebaeude"]["value_label"] == "1975"


# ── The range ──────────────────────────────────────────────────────────
def test_gross_range_applies_vat_and_rounds_outward():
    assert cp.gross_range([468.75, 838.18], 20.0) == (560, 1010)
    assert cp.gross_range([468.75, 838.18], 0.0) == (460, 840)
    # No spread from the estimator: ±15 % around the single figure.
    assert cp.gross_range([1000, 1000], 20.0) == (1020, 1380)
    assert cp.gross_range([0, 0], 20.0) is None
    assert cp.gross_range(None, 20.0) is None


def test_vat_note():
    assert cp.vat_note({"rate": 20.0, "treatment": "standard"}, "de") == "inkl. 20 % USt"
    assert cp.vat_note({"rate": 19.0, "treatment": "standard"}, "en") == "incl. 19% VAT"
    assert "Kleinunternehmer" in cp.vat_note({"rate": 0, "treatment": "kleinunternehmer"}, "de")


def test_includes_carries_no_prices():
    r = estimator.estimate("maler.innenanstrich", {"wandflaeche": 80}, country="AT")
    inc = cp.includes(r["lines"])
    assert inc and all(isinstance(x, str) for x in inc)
    blob = json.dumps(inc)
    for ln in r["lines"]:
        assert ln["rate_key"] not in blob


def test_includes_name_a_position_once():
    # The façade: "Fenster, Türen und Boden abdecken" and its "— Material"
    # line are one entry.
    r = estimator.estimate("maler.fassade", {}, country="AT")
    inc = cp.includes(r["lines"])
    assert len(inc) == len({x.split(" — ")[0].casefold() for x in inc})
    assert sum(x.startswith("Fenster, Türen und Boden abdecken") for x in inc) == 1


def test_plausibility_cap():
    assert cp.plausible((100, 900)) and cp.plausible((40_000, cp.PRICE_CAP_GROSS))
    assert not cp.plausible((40_000, cp.PRICE_CAP_GROSS + 10)) and not cp.plausible(None)


def test_consent_text_names_the_policy_once_and_one_full_stop():
    de = cp.consent_text("Elektro Strom e.U.", "de")
    assert "e.U.." not in de and "im Auftrag von Elektro Strom e.U. Mehr" in de
    assert de.count("Datenschutzerklärung") == 1 and de.endswith("Datenschutzerklärung.")
    en = cp.consent_text("Malerei Muster", "en")
    assert "on behalf of Malerei Muster. More" in en and en.count("privacy policy") == 1
    assert cp.sentence_end("A. B.") == "A. B." and cp.sentence_end("Muster") == "Muster."


# ── estimate_ref ───────────────────────────────────────────────────────
def test_estimate_ref_binds_everything():
    h = cp.answers_hash({"wandflaeche": 80})
    tok = cp.sign_ref(SECRET, calculator_id="c1", job_key="maler.innenanstrich", ahash=h,
                      low=500, high=900, now=1_000_000)
    ok = cp.read_ref(SECRET, tok, calculator_id="c1", job_key="maler.innenanstrich", ahash=h,
                     now=1_000_100)
    assert ok == {"low_gross": 500, "high_gross": 900, "iat": 1_000_000}
    kw = dict(calculator_id="c1", job_key="maler.innenanstrich", ahash=h, now=1_000_100)
    assert cp.read_ref(SECRET, tok, **{**kw, "calculator_id": "c2"}) is None
    assert cp.read_ref(SECRET, tok, **{**kw, "job_key": "maler.fassade"}) is None
    assert cp.read_ref(SECRET, tok, **{**kw, "ahash": cp.answers_hash({"wandflaeche": 81})}) is None
    assert cp.read_ref(SECRET, tok, **{**kw, "now": 1_000_000 + cp.REF_TTL_S + 1}) is None
    assert cp.read_ref("another-secret", tok, **kw) is None
    # A changed range with the old signature.
    body, sig = tok.split(".")
    p = json.loads(cp._unb64(body))
    p["lo"] = 1
    forged = cp._b64(json.dumps(p, separators=(",", ":")).encode()) + "." + sig
    assert cp.read_ref(SECRET, forged, **kw) is None
    for junk in (None, "", "a.b.c", "x" * 2000, 5):
        assert cp.read_ref(SECRET, junk, **kw) is None


def test_ip_hash_is_salted_and_never_the_address():
    a = cp.ip_hash(SECRET, "203.0.113.7")
    assert a == cp.ip_hash(SECRET, "203.0.113.7")
    assert a != cp.ip_hash("other", "203.0.113.7")
    assert "203.0.113.7" not in a and len(a) == 64
    assert cp.client_ip({"x-forwarded-for": "203.0.113.7, 10.0.0.1"}, None) == "203.0.113.7"
    assert cp.client_ip({"x-forwarded-for": "nonsense"}, None) is None


def test_ipv6_counts_by_its_64():
    a = cp.ip_hash(SECRET, "2001:db8:1:2:aaaa::1")
    # Another address in the same /64: the same bucket.
    assert a == cp.ip_hash(SECRET, "2001:db8:1:2:ffff:ffff:ffff:ffff")
    assert a == cp.ip_hash(SECRET, "2001:0db8:0001:0002::7")
    # The neighbouring /64 is someone else.
    assert a != cp.ip_hash(SECRET, "2001:db8:1:3::1")
    assert cp.rate_subject("2001:db8:1:2:aaaa::1") == "2001:db8:1:2::/64"
    # IPv4 stays per address; an IPv4-mapped address counts as the IPv4 one.
    assert cp.rate_subject("203.0.113.7") == "203.0.113.7"
    assert cp.ip_hash(SECRET, "::ffff:203.0.113.7") == cp.ip_hash(SECRET, "203.0.113.7")
    assert cp.ip_hash(SECRET, "203.0.113.7") != cp.ip_hash(SECRET, "203.0.113.8")
    assert cp.rate_subject(None) == cp.rate_subject("junk") == "unknown"


def test_take_hit_locks_counts_then_records():
    """The check and the record are one unit: the advisory lock first, then
    the counts, then the insert — on the same connection."""
    import asyncio
    from repositories import calculators as repo

    class Con:
        def __init__(self, counts):
            self.calls, self.counts = [], list(counts)

        async def execute(self, sql, *a):
            self.calls.append(("execute", sql.split()[0] + " " + sql.split()[1], a))

        async def fetchrow(self, sql, *a):
            self.calls.append(("count", a[3]))
            return {"n": self.counts.pop(0), "wait": 120.0}

    con = Con([4, 99])
    asyncio.run(repo.take_hit("c1", "inquiry", "h1", [(5, 3600, True), (100, 86400, False)], con=con))
    assert con.calls[0][0] == "execute" and "pg_advisory_xact_lock" in con.calls[0][1]
    assert con.calls[0][2] == (repo.lock_key("c1", "inquiry", "h1"),)
    assert con.calls[1] == ("count", "h1") and con.calls[2] == ("count", None)
    assert con.calls[3][1].startswith("insert into")

    full = Con([5])
    with pytest.raises(repo.RateLimited) as e:
        asyncio.run(repo.take_hit("c1", "inquiry", "h1", [(5, 3600, True)], con=full))
    assert e.value.wait == 120.0
    assert not any(c[1].startswith("insert") for c in full.calls if c[0] == "execute")
    day = Con([0, 100])
    with pytest.raises(repo.RateLimited):
        asyncio.run(repo.take_hit("c1", "inquiry", "h2", [(5, 3600, True), (100, 86400, False)], con=day))


def test_reference_is_short_random_and_unambiguous():
    from services import web_leads
    refs = {web_leads.new_reference() for _ in range(200)}
    assert len(refs) > 190
    for r in refs:
        assert r.startswith("A-") and len(r) == 8
        assert all(ch in web_leads.REFERENCE_ALPHABET for ch in r[2:])
        assert not set(r[2:]) & set("01OIL")


def test_embed_snippet_carries_only_the_saved_visitor_contact():
    from routes import calculator_routes as cr
    row = {"contact_email": "anfragen@maler.at", "contact_phone": "+43 1 234"}
    snip = cr.embed_snippet("K" * 24, cr.public_contact(row, "Malerei Muster"))
    assert 'data-name="Malerei Muster"' in snip and 'data-mail="anfragen@maler.at"' in snip
    assert 'data-tel="+43 1 234"' in snip
    snip = cr.embed_snippet("K" * 24, cr.public_contact({"contact_email": None}, "Malerei Muster"))
    assert "data-mail" not in snip and "data-tel" not in snip and 'data-name="Malerei Muster"' in snip


def test_missing_names_no_jobs():
    from routes import calculator_routes as cr
    ok = {"privacy_url": "https://x.at/ds", "allowed_origins": ["https://x.at"], "job_keys": []}
    assert cr._missing(ok, ["maler"], "AT") == []
    assert cr._missing(ok, [], "AT") == ["trades"]
    # A selection that no longer holds an offered job (the trade changed).
    el_key = cp.offered_jobs(["elektrik"], [], "AT")[0]["key"]
    assert cr._missing({**ok, "job_keys": [el_key]}, ["maler"], "AT") == ["no_jobs"]
    assert cr._missing({"job_keys": []}, ["maler"], "AT") == ["privacy_url", "allowed_origins"]


def test_merge_suggestion_hidden_when_the_customer_is_locked():
    from routes import lead_routes as lr
    r = {"merge_customer_id": "c-old", "merge_name": "Anna", "merge_company": None,
         "lead_payload": {"merge_suggestion": {"match": ["email"]}}}
    assert lr._merge(r)["customer_id"] == "c-old"
    assert lr._merge({**r, "customer_locked": True}) is None


def test_read_contact():
    base = {"name": " Anna  Muster ", "email": "Anna@Example.com", "consent": True}
    c = cp.read_contact(base)
    assert c["name"] == "Anna Muster" and c["email"] == "anna@example.com"
    cases = [({**base, "name": ""}, "contact_required"),
             ({"name": "A", "consent": True}, "contact_required"),
             ({**base, "email": "kein-at"}, "invalid_contact"),
             ({**base, "phone": "abc"}, "invalid_contact"),
             ({**base, "consent": "true"}, "consent_required"),
             ({**base, "message": "x" * 3001}, "invalid_contact"),
             ({**base, "city": 5}, "invalid_contact")]
    for body, code in cases:
        with pytest.raises(cp.AnswerError) as e:
            cp.read_contact(body)
        assert e.value.code == code, body
    assert cp.read_contact({"name": "B", "phone": "+43 660 123 45 67", "consent": True})["phone"]


def test_migration_is_additive():
    sql = (ROOT / "db" / "migrations" / "093_website_calculators.sql").read_text(encoding="utf-8")
    low = sql.lower()
    assert "drop table" not in low and "drop column" not in low
    assert low.count("create table if not exists") == 2
    assert "enable row level security" in low and "revoke all on website_calculators" in low


# ── Public routes, storage in memory ───────────────────────────────────
@pytest.fixture
def world(monkeypatch):
    """Two Betriebe: a painter (key MALER…) and an electrician (ELEKTRIK…)."""
    import index
    from db import pg
    from repositories import calculators as repo
    from routes import estimate_routes as er
    from routes import site_open_routes as so

    monkeypatch.setenv("FRONTEND_URL", "https://app.servicemarket.test")
    calcs = {
        "M" * 24: {"id": "11111111-1111-1111-1111-111111111111", "pro_id": "p-maler",
                   "public_key": "M" * 24, "enabled": True,
                   "allowed_origins": ["https://maler.test"], "job_keys": [],
                   "headline": None, "privacy_url": "https://maler.test/ds", "accent": None,
                   "contact_email": "office@maler.test", "contact_phone": "+43 1 999"},
        "E" * 24: {"id": "22222222-2222-2222-2222-222222222222", "pro_id": "p-elektrik",
                   "public_key": "E" * 24, "enabled": True,
                   "allowed_origins": ["https://elektrik.test"], "job_keys": [],
                   "headline": None, "privacy_url": "https://elektrik.test/ds", "accent": None,
                   "contact_email": None, "contact_phone": None},
        "D" * 24: {"id": "33333333-3333-3333-3333-333333333333", "pro_id": "p-maler",
                   "public_key": "D" * 24, "enabled": False,
                   "allowed_origins": ["https://maler.test"], "job_keys": [],
                   "headline": None, "privacy_url": None, "accent": None},
    }
    profiles = {"p-maler": {"business_name": "Malerei Muster", "invoice_country": "AT",
                            "enabled_trades": ["maler"], "hourly_rate": None, "phone": "+43 1",
                            "email": "m@maler.test", "business_city": "Wien", "name": "M"},
                "p-elektrik": {"business_name": "Elektro Blitz", "invoice_country": "AT",
                               "enabled_trades": ["elektrik"], "hourly_rate": 80,
                               "phone": None, "email": "e@el.test", "business_city": "Graz",
                               "name": "E"}}
    hits: list[tuple] = []

    async def by_key(k):
        return calcs.get(k)

    async def fetchrow(sql, *a):
        if "from pro_profiles p join users u" in sql:
            return profiles[a[0]]
        if "lead_submission_id" in sql or "from held_enquiries" in sql:
            return None                       # no earlier submission
        raise AssertionError(sql)

    async def enquiry_route(_pro_id):
        return "accept", None                 # the plan takes it (tests/test_plans_db.py holds)

    async def hits_since(cid, kind, secs, iph=None):
        n = sum(1 for c, k, h in hits if c == cid and k == kind and (iph is None or h == iph))
        return n, 60.0

    async def take_hit(cid, kind, iph, limits, con=None):
        for limit, _window, per_address in limits:
            n = sum(1 for c, k, h in hits if c == cid and k == kind and (not per_address or h == iph))
            if n >= limit:
                raise repo.RateLimited(60.0)
        hits.append((cid, kind, iph))

    async def fake_estimate(pro_id, body, **_):
        # The pricing the routes reuse, without the database lookups.
        r = estimator.estimate(body.job_key, body.answers, country="AT",
                               hourly=(body.hourly_rate, body.hourly_rate) if body.hourly_rate else None)
        r["vat"] = {"rate": 20.0, "treatment": "standard", "country": "AT", "final": False}
        r["priced_for"] = pro_id
        return r

    monkeypatch.setattr(repo, "by_key", by_key)
    monkeypatch.setattr(repo, "hits_since", hits_since)
    monkeypatch.setattr(repo, "take_hit", take_hit)
    monkeypatch.setattr(pg, "fetchrow", fetchrow)
    monkeypatch.setattr(er, "_estimate", fake_estimate)
    from services import plan_guard
    monkeypatch.setattr(plan_guard, "enquiry_route", enquiry_route)
    from fastapi.testclient import TestClient
    client = TestClient(index._build_app())
    client.hits = hits
    client.so = so
    return client


def _post(c, key, path, body, origin="https://maler.test", ctype="text/plain;charset=UTF-8"):
    data = body if isinstance(body, (bytes, str)) else json.dumps(body)
    return c.post(f"/api/site-open/{key}/{path}", content=data,
                  headers={"Origin": origin, "Content-Type": ctype})


M, E, D = "M" * 24, "E" * 24, "D" * 24


def test_config_from_an_allowed_origin(world):
    r = world.get(f"/api/site-open/{M}/config", headers={"Origin": "https://maler.test"})
    assert r.status_code == 200, r.text
    assert r.headers["access-control-allow-origin"] == "https://maler.test"
    assert "access-control-allow-credentials" not in r.headers
    # W3: a website's /config may be reused for a minute by the browser
    # (shared caches only with `o=`; tests/test_widget_cache.py).
    assert r.headers["cache-control"] == "private, max-age=60" and r.headers["x-robots-tag"] == "noindex"
    assert r.headers["etag"] and r.headers["vary"] == "Origin"
    assert "Origin" in r.headers["vary"]
    j = r.json()
    assert j["business"]["name"] == "Malerei Muster" and j["available"] is True
    assert j["jobs"] and {x["trade"] for x in j["jobs"]} == {"maler"}
    assert set(j["jobs"][0]) == {"key", "label", "trade", "group"}
    assert j["consent_version"] and "ServiceMarket" in j["consent_text"]
    assert "p-maler" not in r.text
    # Only the saved "Kontakt für Besucher", never the login e-mail / user phone.
    assert j["business"]["email"] == "office@maler.test" and j["business"]["phone"] == "+43 1 999"
    assert "m@maler.test" not in r.text


def test_config_without_a_saved_contact_shows_none(world):
    r = world.get(f"/api/site-open/{E}/config", headers={"Origin": "https://elektrik.test"})
    j = r.json()
    assert r.status_code == 200 and j["business"]["name"] == "Elektro Blitz"
    assert j["business"]["email"] is None and j["business"]["phone"] is None
    assert "e@el.test" not in r.text


def test_origin_of_one_betrieb_is_refused_on_the_other(world):
    r = world.get(f"/api/site-open/{E}/config", headers={"Origin": "https://maler.test"})
    assert r.status_code == 403 and r.json()["code"] == "origin_forbidden"
    assert "access-control-allow-origin" not in r.headers
    r = world.get(f"/api/site-open/{M}/config")
    assert r.status_code == 403                                  # no origin at all
    r = world.get(f"/api/site-open/{M}/config", headers={"Referer": "https://maler.test/preise"})
    assert r.status_code == 200                                  # same-origin GET carries a Referer


def test_unknown_and_disabled_keys_are_404(world):
    r = world.get(f"/api/site-open/{'X' * 24}/config", headers={"Origin": "https://maler.test"})
    assert r.status_code == 404 and "access-control-allow-origin" not in r.headers
    r = world.get("/api/site-open/kurz/config", headers={"Origin": "https://maler.test"})
    assert r.status_code == 404
    r = world.get(f"/api/site-open/{D}/config", headers={"Origin": "https://maler.test"})
    assert r.status_code == 404 and r.json()["code"] == "not_found"
    # The app's own settings page previews a switched-off calculator …
    r = world.get(f"/api/site-open/{D}/config",
                  headers={"Origin": "https://app.servicemarket.test"})
    assert r.status_code == 200 and r.json()["preview"] is True
    # … but it takes no enquiries.
    r = _post(world, D, "inquiry", {"submission_id": "a" * 20}, origin="https://app.servicemarket.test")
    assert r.status_code == 404


def test_trade_lock_on_questions_and_estimate(world):
    ok = world.get(f"/api/site-open/{M}/jobs/maler.innenanstrich",
                   headers={"Origin": "https://maler.test"})
    assert ok.status_code == 200 and ok.json()["job"]["trade"] == "maler"
    el_key = cp.offered_jobs(["elektrik"], [], "AT")[0]["key"]
    r = world.get(f"/api/site-open/{M}/jobs/{el_key}", headers={"Origin": "https://maler.test"})
    assert r.status_code == 404 and r.json()["code"] == "job_not_offered"
    r = _post(world, M, "estimate", {"job_key": el_key, "answers": {}})
    assert r.status_code == 404 and r.json()["code"] == "job_not_offered"


def test_estimate_simple_request(world):
    r = _post(world, M, "estimate", {"job_key": "maler.innenanstrich",
                                     "answers": {"wandflaeche": 80, "untergrund": "raufaser"},
                                     "website": ""})
    assert r.status_code == 200, r.text
    assert r.headers["access-control-allow-origin"] == "https://maler.test"
    j = r.json()
    assert set(j) == {"price_available", "low_gross", "high_gross", "currency", "vat_note",
                      "includes", "validity_note", "site_visit_required", "estimate_ref"}
    assert j["price_available"] and j["low_gross"] % 10 == 0 and j["high_gross"] % 10 == 0
    assert j["low_gross"] < j["high_gross"] and j["currency"] == "EUR"
    assert j["vat_note"] == "inkl. 20 % USt" and j["validity_note"].startswith("Unverbindliche")
    for word in ("rate_key", "unit_price", "markup", "p-maler", "hourly"):
        assert word not in r.text
    # application/json is read too; a body that is not a JSON object is not.
    assert _post(world, M, "estimate", {"job_key": "maler.innenanstrich",
                                        "answers": {"wandflaeche": 80}},
                 ctype="application/json").status_code == 200
    bad = _post(world, M, "estimate", "das ist kein json")
    assert bad.status_code == 400 and bad.json()["code"] == "invalid_body"
    assert bad.headers["access-control-allow-origin"] == "https://maler.test"
    assert _post(world, M, "estimate", "[1,2]").status_code == 400
    assert _post(world, M, "estimate", "x" * (cp.MAX_BODY_BYTES + 1)).status_code == 413
    inv = _post(world, M, "estimate", {"job_key": "maler.innenanstrich",
                                       "answers": {"wandflaeche": 80, "untergrund": "gold"}})
    assert inv.status_code == 422 and inv.json()["field"] == "untergrund"


def test_estimate_past_the_cap_is_price_after_a_visit(world):
    # 100 000 m² of wall: no "estimate" a visitor should see.
    r = _post(world, M, "estimate", {"job_key": "maler.innenanstrich",
                                     "answers": {"wandflaeche": 100_000, "untergrund": "raufaser"}})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["price_available"] is False and j["low_gross"] is None and j["high_gross"] is None
    assert j["estimate_ref"] is None and j["includes"] == [] and j["vat_note"] is None
    # A façade is priced, but flagged: the widget shows it as a rough guide.
    f = _post(world, M, "estimate", {"job_key": "maler.fassade", "answers": {"qty": 120}})
    assert f.status_code == 200, f.text
    assert f.json()["price_available"] is True and f.json()["site_visit_required"] is True


def test_estimate_honeypot(world):
    r = _post(world, M, "estimate", {"job_key": "maler.innenanstrich",
                                     "answers": {"wandflaeche": 80}, "website": "http://spam"})
    assert r.status_code == 400 and r.json()["code"] == "spam"


def test_estimate_rate_limit(world):
    body = {"job_key": "maler.innenanstrich", "answers": {"wandflaeche": 80}}
    for _ in range(30):
        assert _post(world, M, "estimate", body).status_code == 200
    r = _post(world, M, "estimate", body)
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert int(r.headers["retry-after"]) > 0 and r.json()["retry_after"] > 0
    # The other Betrieb's calculator is not affected.
    el_key = cp.offered_jobs(["elektrik"], [], "AT")[0]["key"]
    assert _post(world, E, "estimate", {"job_key": el_key, "answers": {}},
                 origin="https://elektrik.test").status_code in (200, 422)


def test_inquiry_honeypot_and_validation(world):
    r = _post(world, M, "inquiry", {"website": "x", "submission_id": "a" * 20})
    assert r.status_code == 200 and r.json() == {"ok": True, "reference": None}
    r = _post(world, M, "inquiry", {"job_key": "maler.innenanstrich"})
    assert r.status_code == 400 and r.json()["field"] == "submission_id"


def test_inquiry_needs_turnstile_when_configured(world, monkeypatch):
    monkeypatch.setenv("TURNSTILE_SITE_KEY", "1x00000000000000000000AA")
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
    r = world.get(f"/api/site-open/{M}/config", headers={"Origin": "https://maler.test"})
    assert r.json()["turnstile_site_key"] == "1x00000000000000000000AA"
    r = _post(world, M, "inquiry", {"submission_id": "b" * 20, "job_key": "maler.innenanstrich",
                                    "answers": {"wandflaeche": 80}, "name": "Anna",
                                    "email": "anna@example.com", "consent": True})
    assert r.status_code == 400 and r.json()["code"] == "captcha_failed"
    monkeypatch.delenv("TURNSTILE_SITE_KEY")
    r = world.get(f"/api/site-open/{M}/config", headers={"Origin": "https://maler.test"})
    assert r.json()["turnstile_site_key"] is None


def test_inquiry_limits_count_accepted_enquiries(world, monkeypatch):
    """The hit is taken inside the lead's write (web_leads.create): a refused
    enquiry writes nothing and costs nothing; the per-key daily cap answers
    429 rate_limited (the widget then shows the Betrieb's contact); the
    visitor's reference is random, never the job number."""
    from services import web_leads
    so = world.so
    monkeypatch.setattr(so, "INQUIRY_KEY_LIMIT", (3, 86400))
    made = []

    async def merge_suggestion(*_a, **_k):
        return None

    async def create(**kw):
        await so.repo.take_hit(kw["calculator_id"], "inquiry", kw["rate"]["ip_hash"],
                               kw["rate"]["limits"])
        made.append(kw)
        return {"job_id": "j", "job_number": "A-2026-0042", "reference": web_leads.new_reference(),
                "customer_id": "c", "estimate_id": None}

    async def notify(*_a, **_k):
        return None

    monkeypatch.setattr(web_leads, "merge_suggestion", merge_suggestion)
    monkeypatch.setattr(web_leads, "create", create)
    monkeypatch.setattr(so, "_notify", notify)

    def send(i, ip):
        return world.post(f"/api/site-open/{M}/inquiry", content=json.dumps({
            "submission_id": f"sub-{i:04d}-abcdefghijkl", "job_key": "maler.innenanstrich",
            "answers": {"wandflaeche": 80}, "name": f"Kunde {i}", "email": f"k{i}@example.com",
            "consent": True}), headers={"Origin": "https://maler.test", "X-Forwarded-For": ip,
                                        "Content-Type": "text/plain;charset=UTF-8"})

    r = send(0, "203.0.113.1")
    assert r.status_code == 200, r.text
    ref = r.json()["reference"]
    assert ref != "A-2026-0042" and len(ref) == 8 and ref.startswith("A-")
    # Invalid enquiries are refused before the limit and do not count.
    bad = world.post(f"/api/site-open/{M}/inquiry", content=json.dumps({
        "submission_id": "bad-0000-abcdefghijkl", "job_key": "maler.innenanstrich",
        "answers": {"wandflaeche": 80}, "name": "X", "consent": True}),
        headers={"Origin": "https://maler.test", "X-Forwarded-For": "203.0.113.9",
                 "Content-Type": "text/plain;charset=UTF-8"})
    assert bad.status_code == 422
    assert [send(i, f"203.0.113.{i + 1}").status_code for i in (1, 2)] == [200, 200]
    r = send(3, "203.0.113.50")
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert r.json()["retry_after"] > 0 and int(r.headers["retry-after"]) > 0
    assert len(made) == 3
