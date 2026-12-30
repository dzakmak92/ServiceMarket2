"""Contact-only enquiry on the website widget (migration 095, plan item B8),
without a database: the pure rules in services/calculator_public.py, the
settings' switch-on rule per mode, the inbox's form marker, and the public
routes with their storage replaced in memory.

The same flow against a real database: tests/test_contact_enquiry_db.py.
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


# ── Pure rules ─────────────────────────────────────────────────────────
def test_mode_of_defaults_to_the_calculator():
    assert cp.mode_of(None) == "calculator"
    assert cp.mode_of({}) == "calculator"                    # a row read before 095
    assert cp.mode_of({"mode": "contact"}) == "contact"
    assert cp.mode_of({"mode": "both"}) == "both"
    assert cp.mode_of({"mode": "anything"}) == "calculator"
    assert [m for m in cp.MODES if cp.offers_calculator(m)] == ["calculator", "both"]
    assert [m for m in cp.MODES if cp.offers_contact(m)] == ["contact", "both"]


BASE = {"name": " Anna  Muster ", "email": "Anna@Example.com", "message": "  Tür klemmt.  ",
        "consent": True}


def test_read_contact_message_takes_only_the_form_fields():
    c = cp.read_contact_message({**BASE, "zip": " 1100 ", "street": "Gasse 1", "city": "Wien",
                                 "job_key": "maler.innenanstrich", "answers": {"x": 1}})
    assert c == {"name": "Anna Muster", "email": "anna@example.com", "message": "Tür klemmt.",
                 "zip": "1100"}
    assert cp.read_contact_message({"name": "Bo", "phone": "+43 660 123 45 67",
                                    "message": "Hallo", "consent": True})["phone"]


@pytest.mark.parametrize("patch,code,field", [
    ({"message": None}, "message_required", "message"),
    ({"message": "   "}, "message_required", "message"),
    ({"message": 5}, "invalid_contact", "message"),
    ({"message": "x" * (cp.CONTACT_MESSAGE_MAX + 1)}, "invalid_contact", "message"),
    ({"message": "x" * 5000}, "invalid_contact", "message"),
    ({"email": None}, "contact_required", "contact"),
    ({"name": ""}, "contact_required", "name"),
    ({"email": "kein-at"}, "invalid_contact", "email"),
    ({"email": None, "phone": "abc"}, "invalid_contact", "phone"),
    ({"zip": "!!"}, "invalid_contact", "zip"),
    ({"consent": "true"}, "consent_required", "consent"),
    # Postgres refuses NUL in text, a lone surrogate is not UTF-8: a bad
    # field (422), never a 500.
    ({"message": "Hallo\u0000Welt"}, "invalid_contact", "message"),
    ({"message": "Hallo \ud800"}, "invalid_contact", "message"),
    ({"name": "An\u0000na"}, "invalid_contact", "name"),
    ({"name": "\ud800"}, "invalid_contact", "name"),
    ({"zip": "40\u000720"}, "invalid_contact", "zip"),
])
def test_read_contact_message_refuses(patch, code, field):
    with pytest.raises(cp.AnswerError) as e:
        cp.read_contact_message({**BASE, **patch})
    assert (e.value.code, e.value.field) == (code, field)


def test_line_breaks_and_tabs_stay_allowed():
    c = cp.read_contact_message({**BASE, "message": "Zeile 1\r\nZeile 2\tTab"})
    assert c["message"] == "Zeile 1\r\nZeile 2\tTab"


def test_control_characters_are_refused_on_the_calculator_enquiry_too():
    with pytest.raises(cp.AnswerError) as e:
        cp.read_contact({"name": "Anna", "email": "a@example.com", "city": "Wi\u0000en",
                         "consent": True})
    assert (e.value.code, e.value.field) == ("invalid_contact", "city")


def test_message_at_the_cap_is_accepted():
    c = cp.read_contact_message({**BASE, "message": "x" * cp.CONTACT_MESSAGE_MAX})
    assert len(c["message"]) == cp.CONTACT_MESSAGE_MAX


def test_contact_title():
    assert cp.contact_title("Anna Muster") == "Kontaktanfrage – Anna Muster"
    assert len(cp.contact_title("x" * 500)) == 200


def test_missing_per_mode():
    from routes import calculator_routes as cr
    ok = {"privacy_url": "https://x.at/ds", "allowed_origins": ["https://x.at"], "job_keys": []}
    assert cr._missing(ok, [], "AT") == ["trades"]
    # The contact form needs no trade and no Leistung …
    assert cr._missing({**ok, "mode": "contact"}, [], "AT") == []
    assert cr._missing({**ok, "mode": "both"}, [], "AT") == []
    # … but still a privacy URL and a website.
    assert cr._missing({"mode": "contact", "job_keys": []}, [], "AT") == ["privacy_url", "allowed_origins"]


def test_web_form_of_a_lead():
    from routes import lead_routes as lr
    assert lr.web_form("rechner:abc") == "calculator"
    assert lr.web_form("kontakt:abc") == "contact"
    assert lr.web_form(None) is None and lr.web_form("myhammer:1") is None
    row = lr._row({"id": "j", "job_number": "A-1", "title": "Kontaktanfrage – Anna", "status": "lead",
                   "source": "web", "source_ref": "kontakt:c1", "created_at": None,
                   "lead_payload": {"kind": "website_contact", "reference": "A-ABCDEF",
                                    "contact": {"name": "Anna"}}})
    assert row["via_contact_form"] is True and row["via_calculator"] is False
    assert row["web_form"] == "contact" and row["range"] is None and row["leistung"] is None


def test_migration_095_is_additive_and_idempotent():
    sql = (ROOT / "db" / "migrations" / "095_contact_enquiry.sql").read_text(encoding="utf-8")
    low = sql.lower()
    assert "drop table" not in low and "drop column" not in low
    assert "add column if not exists mode" in low
    assert "if not exists (select 1 from pg_constraint" in low
    assert "'calculator', 'contact', 'both'" in low


# ── Public routes, storage in memory ───────────────────────────────────
C, B, M = "C" * 24, "B" * 24, "M" * 24


@pytest.fixture
def world(monkeypatch):
    """Three keys: a Schlüsseldienst with no offered trade in contact mode
    (C), a painter in "both" mode (B), and the same painter's plain
    calculator (M)."""
    import index
    from db import pg
    from repositories import calculators as repo
    from routes import site_open_routes as so
    from services import web_leads

    monkeypatch.setenv("FRONTEND_URL", "https://app.servicemarket.test")
    monkeypatch.delenv("TURNSTILE_SITE_KEY", raising=False)
    base = {"enabled": True, "job_keys": [], "headline": None, "accent": None,
            "contact_email": None, "contact_phone": None}
    calcs = {
        C: {**base, "id": "c0000000-0000-0000-0000-000000000001", "pro_id": "p-schluessel",
            "public_key": C, "mode": "contact", "allowed_origins": ["https://schluessel.test"],
            "privacy_url": "https://schluessel.test/ds"},
        B: {**base, "id": "c0000000-0000-0000-0000-000000000002", "pro_id": "p-maler",
            "public_key": B, "mode": "both", "allowed_origins": ["https://maler.test"],
            "privacy_url": "https://maler.test/ds"},
        M: {**base, "id": "c0000000-0000-0000-0000-000000000003", "pro_id": "p-maler",
            "public_key": M, "allowed_origins": ["https://maler.test"],
            "privacy_url": "https://maler.test/ds"},
    }
    profiles = {
        "p-schluessel": {"business_name": "Schlüssel Sofort", "invoice_country": "AT",
                         "enabled_trades": [], "hourly_rate": None, "business_city": "Linz",
                         "name": "S"},
        "p-maler": {"business_name": "Malerei Muster", "invoice_country": "AT",
                    "enabled_trades": ["maler"], "hourly_rate": None, "business_city": "Wien",
                    "name": "M"},
    }
    hits: list[tuple] = []
    made: list[dict] = []
    trades_read: list[str] = []

    async def by_key(k):
        return calcs.get(k)

    async def fetchrow(sql, *a):
        if "from pro_profiles p join users u" in sql:
            return profiles[a[0]]
        raise AssertionError(sql)

    real_enabled = so._Ctx.enabled_trades

    async def enabled_trades(self):
        trades_read.append(self.pro_id)
        return await real_enabled(self)

    async def hits_since(cid, kind, secs, iph=None):
        n = sum(1 for c, k, h in hits if c == cid and k == kind and (iph is None or h == iph))
        return n, 60.0

    async def take_hit(cid, kind, iph, limits, con=None):
        for limit, _window, per_address in limits:
            n = sum(1 for c, k, h in hits if c == cid and k == kind and (not per_address or h == iph))
            if n >= limit:
                raise repo.RateLimited(60.0)
        hits.append((cid, kind, iph))

    async def existing_reference(pro_id, sid):
        for m in made:
            if m["pro_id"] == pro_id and m["submission_id"] == sid:
                return {"id": "j", "reference": m["reference"]}
        return None

    async def merge_suggestion(*_a, **_k):
        return None

    async def create(**kw):
        await so.repo.take_hit(kw["calculator_id"], "inquiry", kw["rate"]["ip_hash"],
                               kw["rate"]["limits"])
        kw["reference"] = web_leads.new_reference()
        made.append(kw)
        return {"job_id": "j", "job_number": "A-2026-0001", "reference": kw["reference"],
                "customer_id": "c", "estimate_id": None}

    async def notify(*a, **k):
        made[-1]["notified"] = (a, k)

    monkeypatch.setattr(repo, "by_key", by_key)
    monkeypatch.setattr(repo, "hits_since", hits_since)
    monkeypatch.setattr(repo, "take_hit", take_hit)
    monkeypatch.setattr(pg, "fetchrow", fetchrow)
    monkeypatch.setattr(web_leads, "existing_reference", existing_reference)
    monkeypatch.setattr(web_leads, "merge_suggestion", merge_suggestion)
    monkeypatch.setattr(web_leads, "create", create)
    monkeypatch.setattr(so, "_notify", notify)
    monkeypatch.setattr(so._Ctx, "enabled_trades", enabled_trades)

    async def enquiry_route(_pro_id):
        return "accept", None     # the plan takes it (held ones: tests/test_plans_db.py)

    from services import plan_guard
    monkeypatch.setattr(plan_guard, "enquiry_route", enquiry_route)
    from fastapi.testclient import TestClient
    client = TestClient(index._build_app())
    client.hits, client.made, client.trades_read, client.so = hits, made, trades_read, so
    return client


def _post(c, key, path, body, origin, ip="203.0.113.7"):
    return c.post(f"/api/site-open/{key}/{path}", content=json.dumps(body),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": ip})


def _form(i=0, **patch):
    return {"submission_id": f"kontakt-{i:04d}-abcdefgh", "name": f"Kunde {i}",
            "email": f"k{i}@example.com", "zip": "4020", "message": "Schloss defekt, bitte rasch.",
            "consent": True, "website": "", **patch}


SO = "https://schluessel.test"


def test_config_in_contact_mode_needs_no_trade(world):
    r = world.get(f"/api/site-open/{C}/config", headers={"Origin": SO})
    assert world.trades_read == []
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["mode"] == "contact" and j["contact_form"] is True and j["available"] is True
    assert j["jobs"] == [] and j["unavailable_reason"] is None
    assert j["message_max"] == cp.CONTACT_MESSAGE_MAX and "ServiceMarket" in j["consent_text"]
    assert j["business"]["name"] == "Schlüssel Sofort" and "p-schluessel" not in r.text


def test_config_in_both_mode_lists_jobs_and_the_form(world):
    j = world.get(f"/api/site-open/{B}/config", headers={"Origin": "https://maler.test"}).json()
    assert j["mode"] == "both" and j["contact_form"] and j["jobs"]
    j = world.get(f"/api/site-open/{M}/config", headers={"Origin": "https://maler.test"}).json()
    assert j["mode"] == "calculator" and j["contact_form"] is False


def test_contact_mode_offers_no_job(world):
    r = world.get(f"/api/site-open/{C}/jobs/maler.innenanstrich", headers={"Origin": SO})
    assert r.status_code == 404 and r.json()["code"] == "job_not_offered"
    r = _post(world, C, "estimate", {"job_key": "maler.innenanstrich", "answers": {}}, SO)
    assert r.status_code == 404
    r = _post(world, C, "inquiry", {**_form(), "job_key": "maler.innenanstrich", "answers": {}}, SO)
    assert r.status_code == 404 and not world.made


def test_contact_enquiry_is_accepted(world):
    r = _post(world, C, "contact", _form(1), SO)
    assert r.status_code == 200, r.text
    assert r.headers["access-control-allow-origin"] == SO
    ref = r.json()["reference"]
    assert r.json()["ok"] and ref.startswith("A-") and len(ref) == 8
    m = world.made[0]
    assert m["pro_id"] == "p-schluessel" and m["job"] is None and m["estimate"] is None
    assert m["job_label_de"] == "Kontaktanfrage" and m["contact"]["zip"] == "4020"
    p = m["payload"]
    assert p["kind"] == "website_contact" and p["estimate"] is None and p["job_key"] is None
    assert p["consent"]["given"] and p["consent"]["version"] == cp.CONSENT_VERSION
    assert p["consent"]["calculator_id"] == "c0000000-0000-0000-0000-000000000001"
    assert p["message"] == "Schloss defekt, bitte rasch."
    assert "203.0.113.7" not in json.dumps(p)
    # The trade lock is never consulted: there is no trade.
    assert world.trades_read == []
    assert m["notified"][1].get("via_contact") is True


def test_contact_enquiry_resubmit_is_idempotent(world):
    first = _post(world, C, "contact", _form(2), SO).json()["reference"]
    again = _post(world, C, "contact", _form(2), SO)
    assert again.status_code == 200 and again.json()["reference"] == first
    assert len(world.made) == 1 and len(world.hits) == 1


def test_contact_enquiry_refusals(world):
    assert _post(world, C, "contact", {**_form(3), "website": "http://spam"}, SO).json() == \
        {"ok": True, "reference": None}
    r = _post(world, C, "contact", {**_form(3), "email": None}, SO)
    assert r.status_code == 422 and r.json()["code"] == "contact_required"
    r = _post(world, C, "contact", {**_form(3), "message": "x" * (cp.CONTACT_MESSAGE_MAX + 1)}, SO)
    assert r.status_code == 422 and r.json()["field"] == "message"
    r = _post(world, C, "contact", {**_form(3), "message": ""}, SO)
    assert r.status_code == 422 and r.json()["code"] == "message_required"
    r = _post(world, C, "contact", {**_form(3), "consent": False}, SO)
    assert r.status_code == 422 and r.json()["code"] == "consent_required"
    r = _post(world, C, "contact", {**_form(3), "submission_id": "kurz"}, SO)
    assert r.status_code == 400 and r.json()["field"] == "submission_id"
    r = _post(world, C, "contact", _form(3), "https://maler.test")
    assert r.status_code == 403 and "access-control-allow-origin" not in r.headers
    r = _post(world, "X" * 24, "contact", _form(3), SO)
    assert r.status_code == 404
    # A plain calculator does not take contact-form enquiries.
    r = _post(world, M, "contact", _form(3), "https://maler.test")
    assert r.status_code == 404 and r.json()["code"] == "contact_not_offered"
    assert world.made == [] and world.hits == []


def test_contact_enquiry_shares_the_enquiry_rate_limit(world):
    codes = [_post(world, C, "contact", _form(10 + i), SO, ip="203.0.113.99").status_code
             for i in range(6)]
    assert codes == [200] * 5 + [429]
    assert all(k == "inquiry" for _c, k, _h in world.hits)


def test_contact_enquiry_needs_turnstile_when_configured(world, monkeypatch):
    monkeypatch.setenv("TURNSTILE_SITE_KEY", "1x00000000000000000000AA")
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
    r = _post(world, C, "contact", _form(20), SO)
    assert r.status_code == 400 and r.json()["code"] == "captcha_failed" and not world.made


def test_both_mode_takes_both_kinds(world):
    o = "https://maler.test"
    assert _post(world, B, "contact", _form(30), o).status_code == 200
    r = _post(world, B, "estimate", {"job_key": "maler.innenanstrich",
                                     "answers": {"wandflaeche": 80, "untergrund": "raufaser"}}, o)
    # The estimator's lookups are not wired here: "price after a visit", but offered.
    assert r.status_code == 200 and r.json()["price_available"] is False


def test_control_characters_answer_422_with_cors(world):
    for patch in ({"message": "Hallo\u0000Welt"}, {"name": "\ud800"}):
        r = _post(world, C, "contact", {**_form(40), **patch}, SO)
        assert r.status_code == 422, r.text
        assert r.json()["code"] == "invalid_contact"
        assert r.headers["access-control-allow-origin"] == SO
    assert world.made == [] and world.hits == []


def test_an_unexpected_error_still_carries_the_cors_header(world, monkeypatch):
    from services import web_leads

    async def boom(**_kw):
        raise RuntimeError("database gone")
    monkeypatch.setattr(web_leads, "create", boom)
    r = _post(world, C, "contact", _form(41), SO)
    assert r.status_code == 500
    assert r.headers["access-control-allow-origin"] == SO
    assert r.json()["code"] == "error" and "database" not in r.text
