"""Speed to lead (go-live W2, migration 100) without a database: the pure
rules and the public routes with storage replaced in memory.

  * e-mail confirmation: who needs it, what the mail says;
  * the enquirer's confirmation mail: spam heuristic, what it repeats (never
    the visitor's free text), a price only when one was shown;
  * the widget's switch-on clearance (licence, confirmed rates, confirmed
    address) and that a running widget is never refused for it;
  * the snippet carries data-api;
  * origins: a site builder's iframe on its own host is refused like any
    other foreign origin (403 origin_forbidden, the host can be added); a
    sandboxed frame (`Origin: null`) is refused with origin_opaque before
    anything is stored, even when its Referer names an allowed site.

The same against a real database: tests/test_speed_to_lead_db.py.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "api"))
os.environ.setdefault("JWT_SECRET", "speed-test-only-not-a-secret")

from services import calculator_public as cp  # noqa: E402
from services import email_verification as ev  # noqa: E402
from services import enquirer_confirmation as ec  # noqa: E402


# ── E-mail confirmation ────────────────────────────────────────────────
def test_who_needs_to_confirm():
    assert ev.needs_verification({"role": "tradesperson", "email": "a@b.test", "is_email_verified": False})
    assert not ev.needs_verification({"role": "tradesperson", "email": "a@b.test", "is_email_verified": True})
    assert not ev.needs_verification({"role": "admin", "email": "a@b.test", "is_email_verified": False})
    assert not ev.needs_verification(None)


def test_confirmation_mail_text():
    text = ev.mail_text("Anna", "https://app.test/verify?token=abc")
    assert "https://app.test/verify?token=abc" in text and "48 Stunden" in text
    assert "nur einmal" in text and "ignorieren" in text
    assert ev.hash_token("abc") != "abc" and len(ev.hash_token("abc")) == 64


# ── Enquirer confirmation ──────────────────────────────────────────────
@pytest.mark.parametrize("contact,spam", [
    ({"name": "Anna Muster", "message": "Bitte um Rückruf"}, False),
    ({"name": "Anna", "message": "Cheap pills https://spam.test"}, True),
    ({"name": "Anna", "message": "visit www.spam.test now"}, True),
    ({"name": "Anna", "message": "<a href=x>click</a>"}, True),
    ({"name": "[url=x]Anna[/url]"}, True),
    ({"name": "12345"}, True),
    ({"name": "A" * 90}, True),
    ({"name": "Josef Müller-Lüdenscheidt", "city": "Wien"}, False),
])
def test_spam_heuristic(contact, spam):
    assert ec.looks_like_spam(contact) is spam


def test_confirmation_body_repeats_only_safe_parts():
    text = ec.body(visitor_name="Anna", business="Malerei Muster", reference="A-ABCDEF",
                   label="Innenanstrich", via_contact=False,
                   answers=[{"label": "Wandfläche", "value_label": "80 m²"}],
                   shown={"low_gross": 1200, "high_gross": 1500}, vat_note="inkl. 20 % USt",
                   validity_note=cp.validity_note("de"),
                   public_contact={"phone": "+43 1 999", "email": None})
    assert "Guten Tag Anna," in text and "Malerei Muster" in text and "A-ABCDEF" in text
    assert "Innenanstrich" in text and "Wandfläche: 80 m²" in text
    assert "1.200 € – 1.500 €" in text and "inkl. 20 % USt" in text and "Unverbindliche" in text
    assert "meldet sich bei Ihnen" in text and "Telefon +43 1 999" in text
    # No range shown in the widget: no price in the mail either.
    text = ec.body(visitor_name="Anna", business="Malerei Muster", reference="A-ABCDEF",
                   label="Innenanstrich", via_contact=False, shown=None)
    assert "€" not in text and "Schätzung" not in text
    # Contact form: the visitor's message is never repeated.
    text = ec.body(visitor_name="Anna", business="Malerei Muster", reference="A-XYZ234",
                   label=None, via_contact=True)
    assert "Kontaktformular" in text and "A-XYZ234" in text
    assert ec.subject("Malerei\r\nBetrieb") == "Ihre Anfrage bei Malerei Betrieb"
    assert ec.subject("Malerei\r\nBcc: x@y.test") == "Ihre Anfrage ist angekommen"


# The mail goes to any address a visitor types: nothing a stranger chose.
@pytest.mark.parametrize("name,shown", [
    ("Anna Muster", "Anna Muster"),
    ("Josef Müller-Lüdenscheidt", "Josef Müller-Lüdenscheidt"),
    ("Seán O'Brien", "Seán O'Brien"),
    ("Konto gesperrt! Jetzt entsperren: sicher-login.example/x", ""),
    ("Anna bit.ly/abc", ""),
    ("Anna 0664 1234567", ""),
    ("Dr. Anna Muster", ""),
    ("a" * 61, ""),
])
def test_greeting_echoes_only_a_plain_name(name, shown):
    assert ec.greeting_name(name) == shown
    text = ec.body(visitor_name=name, business="Malerei Muster", reference="A-ABCDEF",
                   label=None, via_contact=True)
    assert text.startswith(f"Guten Tag {shown}," if shown else "Guten Tag,\n")
    if not shown:
        assert name not in text


@pytest.mark.parametrize("business", [
    "PayPal Sicherheit: Konto bestaetigen unter pp-sicher.example",
    "Bank www.example.test", "Hilfe https://x.test", "Konto: support@bank.test",
    "Rückruf 0800 123 456 789", "x" * 81,
])
def test_business_name_with_a_link_is_not_used(business):
    assert ec.safe_business_name(business) == ""
    assert ec.subject(business) == "Ihre Anfrage ist angekommen"
    text = ec.body(visitor_name="Anna", business=business, reference="A-ABCDEF",
                   label=None, via_contact=True)
    assert business not in text and "Der Betrieb meldet sich" in text
    assert "im Auftrag des Betriebs" in text


def test_ordinary_business_names_are_kept():
    for b in ("Malerei Muster GmbH", "Bau 2000", "Müller & Co. KG", "Fliesen-Profi Wien"):
        assert ec.safe_business_name(b) == b and ec.subject(b) == f"Ihre Anfrage bei {b}"


def test_recipient_limit_counts_the_mailbox_not_the_spelling():
    h = ec.recipient_hash("s", "anna@example.com")
    assert ec.recipient_hash("s", "Anna+1@Example.com") == h
    assert ec.recipient_hash("s", "anna+promo@example.com") == h
    g = ec.recipient_hash("s", "anna.muster@gmail.com")
    assert ec.recipient_hash("s", "AnnaMuster+x@googlemail.com") == g
    # Dots matter outside Gmail.
    assert ec.recipient_hash("s", "anna.m@example.com") != ec.recipient_hash("s", "annam@example.com")


def test_confirmation_skips_without_sending(monkeypatch):
    import asyncio
    sent = []

    async def send_status(**kw):
        sent.append(kw)
        return "sent"

    monkeypatch.setattr(ec.mailer, "send_status", send_status)
    monkeypatch.setattr(ec.mailer, "configured", lambda: True)
    common = dict(secret="s", pro_id="p", business="B", reference="A-ABCDEF", label="L",
                  via_contact=False)
    assert asyncio.run(ec.send(contact={"name": "Anna", "phone": "+43 1"}, **common)) == "no_email"
    assert asyncio.run(ec.send(contact={"name": "Anna", "email": "a@b.test",
                                        "message": "https://x.test"}, **common)) == "spam"
    monkeypatch.setattr(ec.mailer, "configured", lambda: False)
    assert asyncio.run(ec.send(contact={"name": "Anna", "email": "a@b.test"}, **common)) == "off"
    assert not sent


def test_recipient_hash_is_salted_and_case_blind():
    a = ec.recipient_hash("s1", "Anna@Example.com")
    assert a == ec.recipient_hash("s1", " anna@example.com ")
    assert a != ec.recipient_hash("s2", "anna@example.com") and "anna" not in a


# ── Clearance for switching the widget on ──────────────────────────────
def _facts(**kw):
    base = {"role": "tradesperson", "email": "m@b.test", "is_email_verified": True,
            "licence_status": "verified", "rates_confirmed_at": datetime.now(timezone.utc)}
    return {**base, **kw}


def test_clearance_missing():
    from routes import calculator_routes as cr
    assert cr.clearance_missing(_facts(), "calculator") == []
    assert cr.clearance_missing(_facts(is_email_verified=False, licence_status="pending",
                                       rates_confirmed_at=None), "both") == \
        ["email_verified", "licence", "rates"]
    # A contact form shows no prices: no licence or rates needed.
    assert cr.clearance_missing(_facts(licence_status="missing", rates_confirmed_at=None),
                                "contact") == []
    assert cr.clearance_missing(_facts(is_email_verified=False), "contact") == ["email_verified"]
    # An admin account needs no confirmation, but licence and rates still.
    assert cr.clearance_missing(_facts(role="admin", is_email_verified=False,
                                       rates_confirmed_at=None), "calculator") == ["rates"]


def test_running_widget_is_never_refused_for_clearance():
    from routes import calculator_routes as cr
    bad = _facts(is_email_verified=False, licence_status="rejected", rates_confirmed_at=None)
    off = {"enabled": False, "mode": "calculator"}
    on = {"enabled": True, "mode": "calculator"}
    assert cr.blocking_clearance(off, on, bad) == ["email_verified", "licence", "rates"]
    assert cr.blocking_clearance(on, {**on, "headline": "x"}, bad) == []
    assert cr.blocking_clearance(on, {**on, "enabled": False}, bad) == []
    # A running contact form that starts showing prices needs licence and rates.
    contact_on = {"enabled": True, "mode": "contact"}
    assert cr.blocking_clearance(contact_on, {**contact_on, "mode": "both"}, bad) == ["licence", "rates"]
    assert cr.blocking_clearance(off, {**off, "enabled": True, "mode": "contact"}, bad) == ["email_verified"]


def test_clearance_message_names_only_what_is_missing():
    from routes import calculator_routes as cr
    assert cr.clearance_message(["email_verified"], "contact") == \
        "Das Kontaktformular kann erst eingeschaltet werden, wenn Ihre E-Mail-Adresse bestätigt ist."
    assert cr.clearance_message(["rates"], "calculator") == \
        "Der Rechner kann erst eingeschaltet werden, wenn Ihre Preise bestätigt sind."
    assert cr.clearance_message(["licence", "rates"], "calculator") == \
        ("Der Rechner kann erst eingeschaltet werden, wenn Ihr Gewerbeschein geprüft und "
         "Ihre Preise bestätigt sind.")
    m = cr.clearance_message(["email_verified", "licence", "rates"], "both")
    assert m.startswith("Das Widget kann erst") and "E-Mail-Adresse bestätigt, Ihr Gewerbeschein" in m


def test_snippet_carries_data_api(monkeypatch):
    from routes import calculator_routes as cr
    monkeypatch.setenv("FRONTEND_URL", "https://app.servicemarket.test/")
    snip = cr.embed_snippet("K" * 24, {"name": "Malerei"})
    assert 'data-api="https://app.servicemarket.test"' in snip
    assert 'src="https://app.servicemarket.test/widget/anfragen.js"' in snip


# ── Origins: site builders' frames ─────────────────────────────────────
def test_opaque_origin():
    assert cp.opaque_origin({"origin": "null"}) and cp.opaque_origin({"origin": " NULL "})
    assert not cp.opaque_origin({"origin": "https://a.test"}) and not cp.opaque_origin({})


M = "M" * 24


@pytest.fixture
def world(monkeypatch):
    import index
    from db import pg
    from repositories import calculators as repo

    monkeypatch.setenv("FRONTEND_URL", "https://app.servicemarket.test")
    calc = {"id": "11111111-1111-1111-1111-111111111111", "pro_id": "p-maler",
            "public_key": M, "enabled": True, "mode": "both",
            "allowed_origins": ["https://maler.test", "https://www.maler.test"], "job_keys": [],
            "headline": None, "privacy_url": "https://maler.test/ds", "accent": None,
            "contact_email": None, "contact_phone": None}
    touched = []

    async def by_key(k):
        return calc if k == M else None

    async def fetchrow(sql, *a):
        touched.append(sql)
        if "from pro_profiles p join users u" in sql:
            return {"business_name": "Malerei Muster", "invoice_country": "AT",
                    "enabled_trades": ["maler"], "hourly_rate": None, "business_city": "Wien",
                    "name": "M"}
        return None

    async def nothing(*_a, **_k):
        touched.append("write")
        raise AssertionError("nothing may be stored")

    monkeypatch.setattr(repo, "by_key", by_key)
    monkeypatch.setattr(repo, "hits_since", nothing)
    monkeypatch.setattr(repo, "take_hit", nothing)
    monkeypatch.setattr(pg, "fetchrow", fetchrow)
    from fastapi.testclient import TestClient
    client = TestClient(index._build_app())
    client.touched = touched
    return client


def test_builder_frame_on_its_own_host_is_a_foreign_origin(world):
    r = world.get(f"/api/site-open/{M}/config",
                  headers={"Origin": "https://maler-test.sitebuilder-usercontent.test"})
    assert r.status_code == 403 and r.json()["code"] == "origin_forbidden"
    assert "access-control-allow-origin" not in r.headers
    r = world.get(f"/api/site-open/{M}/config", headers={"Origin": "https://www.maler.test"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "https://www.maler.test"


@pytest.mark.parametrize("path,method", [("config", "get"), ("inquiry", "post"),
                                         ("contact", "post"), ("estimate", "post")])
def test_sandboxed_frame_is_refused_before_anything_is_stored(world, path, method):
    headers = {"Origin": "null", "Referer": "https://maler.test/kontakt",
               "Content-Type": "text/plain;charset=UTF-8"}
    body = json.dumps({"submission_id": "s" * 20, "name": "Anna", "email": "anna@example.com",
                       "message": "Hallo", "consent": True, "job_key": "maler.innenanstrich",
                       "answers": {"wandflaeche": 80}})
    if method == "get":
        r = world.get(f"/api/site-open/{M}/{path}", headers=headers)
    else:
        r = world.post(f"/api/site-open/{M}/{path}", content=body, headers=headers)
    assert r.status_code == 403 and r.json()["code"] == "origin_opaque", r.text
    assert "access-control-allow-origin" not in r.headers
    assert "write" not in world.touched


def test_widget_explains_both_frame_cases():
    js = (ROOT.parent / "frontend" / "public" / "widget" / "anfragen.js").read_text(encoding="utf-8")
    assert "origin_opaque" in js or "'null'" in js
    assert "window.top" in js or "window.self" in js


def test_clearance_before_migration_100(monkeypatch):
    """Deployed before 100 has run: the settings page still answers, prices
    count as not confirmed (DEPLOY.md)."""
    import asyncio
    from db import pg
    from routes import calculator_routes as cr

    seen = []

    async def no_table(sql, *a):
        return False

    async def fetchrow(sql, *a):
        seen.append(sql)
        return {"role": "tradesperson", "email": "x@betrieb.example", "is_email_verified": True,
                "licence_status": "verified", "rates_confirmed_at": None, "hourly_rate": None}

    monkeypatch.setattr(ev, "_ready", False)
    monkeypatch.setattr(pg, "fetchval", no_table)
    monkeypatch.setattr(pg, "fetchrow", fetchrow)
    facts = asyncio.run(cr.clearance_facts("00000000-0000-0000-0000-000000000001"))
    assert "rates_confirmed_at" not in seen[0].replace("as rates_confirmed_at", "")
    assert cr.clearance_missing(facts, "calculator") == ["rates"]
