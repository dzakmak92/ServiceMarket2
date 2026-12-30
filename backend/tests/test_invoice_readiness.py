"""The "Bereit zum Rechnungen schreiben" rules and the registration mode,
without a database (the routes are covered by test_signup_invite_db.py)."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("JWT_SECRET", "readiness-local-only-not-a-secret")

from services import invoice_readiness as ir  # noqa: E402

COMPLETE = {
    "business_name": "Maler Muster", "business_address": "Werkgasse 4",
    "business_postal_code": "1100", "business_city": "Wien",
    "invoice_country": "AT", "is_kleinunternehmer": False, "vat_id": "ATU12345678",
    "bank_iban": "AT611904300234573201", "licence_status": "verified",
    "tax_status_confirmed_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
    "logo_file_id": "logos/x.png",
}


def keys(p):
    return [m["key"] for m in ir.readiness(p)["missing"]]


def test_complete_profile_is_ready():
    r = ir.readiness(COMPLETE)
    assert r["ready"] is True and r["missing"] == []
    assert [i["key"] for i in r["items"]] == list(ir.ITEMS)


def test_empty_profile_lists_everything_in_order():
    r = ir.readiness({})
    assert r["ready"] is False
    assert keys({}) == ["tax_status", "address", "tax_id", "iban", "licence", "logo"]


def test_logo_is_optional():
    p = {**COMPLETE, "logo_file_id": None}
    r = ir.readiness(p)
    assert r["ready"] is True and keys(p) == ["logo"]
    assert r["missing"][0]["optional"] is True


def test_unconfirmed_tax_status_is_missing():
    assert keys({**COMPLETE, "tax_status_confirmed_at": None}) == ["tax_status"]


def test_address_needs_every_part():
    for k in ("business_name", "business_address", "business_postal_code", "business_city"):
        assert keys({**COMPLETE, k: "  "}) == ["address"], k


def test_tax_id_follows_the_issue_rule():
    at_no_uid = {**COMPLETE, "vat_id": "", "tax_number": "12 345/6789"}
    assert keys(at_no_uid) == ["tax_id"]                       # AT: UID required
    assert keys({**at_no_uid, "is_kleinunternehmer": True}) == []  # Kleinunternehmer: Steuernummer will do
    assert keys({**at_no_uid, "invoice_country": "DE"}) == []      # DE: either one
    assert keys({**at_no_uid, "invoice_country": "DE", "tax_number": ""}) == ["tax_id"]


def test_iban_must_pass_the_check():
    assert keys({**COMPLETE, "bank_iban": "AT611904300234573200"}) == ["iban"]
    assert keys({**COMPLETE, "bank_iban": "AT61 1904 3002 3457 3201"}) == []


def test_licence_pending_is_reported_with_its_status():
    r = ir.readiness({**COMPLETE, "licence_status": "pending"})
    assert r["ready"] is False
    assert r["missing"] == [{"key": "licence", "ok": False, "status": "pending",
                             "to": ir.DOCUMENTS_SETTINGS, "optional": False}]


def test_registration_mode_defaults_to_open(monkeypatch):
    """Open by default since go-live package P5; REGISTRATION_MODE=invite
    still closes it, and a misspelt value closes it too."""
    from routes import auth_routes
    monkeypatch.delenv("REGISTRATION_MODE", raising=False)
    assert auth_routes.registration_mode() == "open"
    for v, want in (("open", "open"), (" OPEN ", "open"), ("", "open"), ("  ", "open"),
                    ("invite", "invite"), (" Invite ", "invite"),
                    ("opne", "invite"), ("closed", "invite")):
        monkeypatch.setenv("REGISTRATION_MODE", v)
        assert auth_routes.registration_mode() == want, v


class _NoDatabase:
    """Stands in for the pool: any use of it fails the test."""
    def __getattr__(self, name):
        raise AssertionError(f"the database was touched ({name}) before the invite check")


def _register_without_invite(monkeypatch, email):
    import asyncio
    from fastapi import HTTPException
    from routes import auth_routes
    monkeypatch.setattr(auth_routes, "pg", _NoDatabase())
    data = auth_routes.RegisterIn(email=email, password="Sichergenug!23", name="Inhaberin Test",
                                  accepted_terms=True, accepted_privacy=True)
    try:
        asyncio.run(auth_routes.register(data, None, None))
    except HTTPException as e:
        return e
    raise AssertionError("register() returned without an invite")


def test_invite_mode_refuses_a_sign_up_without_token_before_the_database(monkeypatch):
    from routes import auth_routes
    monkeypatch.setenv("REGISTRATION_MODE", "invite")
    e = _register_without_invite(monkeypatch, "neu@signup-local.example.com")
    assert e.status_code == 403 and e.detail == auth_routes.INVITE_REQUIRED


def test_invite_mode_has_no_exemption_for_admin_addresses(monkeypatch):
    """The admin addresses are known; one without an account must not be
    open to anyone who types it (review finding)."""
    import auth
    from routes import auth_routes
    monkeypatch.setenv("REGISTRATION_MODE", "invite")
    for email in sorted(auth.ADMIN_EMAILS):
        e = _register_without_invite(monkeypatch, email)
        assert e.status_code == 403 and e.detail == auth_routes.INVITE_REQUIRED, email
