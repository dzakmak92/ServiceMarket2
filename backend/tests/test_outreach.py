"""Outreach hardening (go-live Wave 2, migration 105): the rules without a
database. The database side is in test_outreach_db.py."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from services import mailer, outreach  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in ("CAMPAIGN_MAIL_FROM", "OBJECTION_GRACE_DAYS", "PROSPECT_RETENTION_DAYS", "MAIL_FROM"):
        monkeypatch.delenv(k, raising=False)


# ── campaign sender ────────────────────────────────────────────────────

def test_campaign_sender_unset_blocks_campaign_email(monkeypatch):
    monkeypatch.setenv("MAIL_FROM", "System <system@platform-local.example.com>")
    assert mailer.campaign_sender() is None, "never falls back to the system sender"
    assert outreach.email_block_reason() == outreach.NO_SENDER_REASON
    assert "CAMPAIGN_MAIL_FROM" in outreach.NO_SENDER_REASON
    assert outreach.email_on({"email_enabled": True}) is False


def test_campaign_sender_set(monkeypatch):
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", "Kampagne <versand@kampagne-local.example.com>")
    assert mailer.campaign_sender() == "versand@kampagne-local.example.com"
    assert outreach.email_block_reason() is None
    assert outreach.email_on({"email_enabled": True}) is True
    assert outreach.email_on({"email_enabled": False}) is False


def test_campaign_sender_on_the_system_domain_is_refused(monkeypatch):
    """The separation is the point: the same domain as MAIL_FROM is not a
    campaign sender (unset MAIL_FROM: the platform's default domain)."""
    monkeypatch.setenv("MAIL_FROM", "System <system@platform-local.example.com>")
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", "kampagne@platform-local.example.com")
    assert mailer.campaign_sender() is None and mailer.campaign_sender_problem() == "same_domain"
    assert outreach.email_block_reason() == outreach.SAME_DOMAIN_REASON
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", "Kampagne <kampagne@mail.platform-local.example.com>")
    assert mailer.campaign_sender() == "kampagne@mail.platform-local.example.com"
    assert mailer.campaign_sender_name() == "Kampagne", "the display name is used in front of the address"
    monkeypatch.delenv("MAIL_FROM")
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", "kampagne@" + mailer._sender_address().rpartition("@")[2])
    assert mailer.campaign_sender_problem() == "same_domain"


def test_campaign_sender_invalid_says_so(monkeypatch):
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", "kein-absender")
    assert mailer.campaign_sender_problem() == "invalid"
    assert outreach.email_block_reason() == outreach.BAD_SENDER_REASON
    assert mailer.campaign_sender_name() is None


@pytest.mark.parametrize("raw", ["kein-absender", "a@b\nBcc: x@y.at", "   "])
def test_campaign_sender_garbage_is_unset(monkeypatch, raw):
    monkeypatch.setenv("CAMPAIGN_MAIL_FROM", raw)
    assert mailer.campaign_sender() is None


def test_from_header_uses_the_given_sender(monkeypatch):
    monkeypatch.setenv("MAIL_FROM", "System <system@platform-local.example.com>")
    h = mailer.from_header("Muster Web", sender="versand@kampagne-local.example.com")
    assert "versand@kampagne-local.example.com" in h and "system@" not in h


def test_deliver_refuses_a_bad_sender():
    import asyncio
    res = asyncio.run(mailer.deliver(to="x@empfaenger-local.example.com", subject="s", text="t",
                                     sender="nicht gueltig"))
    assert res.status == mailer.REFUSED and res.error == "bad_sender"


# ── opt-in token and wording ───────────────────────────────────────────

def test_token_is_random_and_stored_hashed():
    a, b = outreach.new_token(), outreach.new_token()
    assert a != b and outreach.valid_token(a)
    h = outreach.token_hash(a)
    assert len(h) == 64 and a not in h and outreach.token_hash(a) == h


@pytest.mark.parametrize("bad", ["", "kurz", "x" * 101, "abc def ghi jkl mno pqr", "../../etc/passwd/xxxxxxxxxxxx"])
def test_malformed_tokens_are_invalid(bad):
    assert not outreach.valid_token(bad)


def test_wording_versions():
    assert outreach.wording(None) == ("v1", outreach.CONSENT_WORDING["v1"]), "old pages send no version"
    assert outreach.wording(outreach.CURRENT_WORDING)[1] == outreach.CONSENT_WORDING[outreach.CURRENT_WORDING]
    v, text = outreach.wording("v99")
    assert v.startswith("unknown:") and text is None, "an unknown version is kept as such, never guessed"


def test_optin_mail_names_the_address_link_and_expiry():
    m = outreach.optin_mail(business="Malerei Alpha", address="chef@alpha-local.example.com",
                            url="https://app.example.test/einwilligung/TOKEN", until_text="02.01.2027 10:00 Uhr",
                            settings={"sender_name": "Max Muster", "sender_company": "Muster Web",
                                      "sender_address": "Musterweg 1\n1010 Wien"},
                            objection_url="https://app.example.test/v/ABC/stop")
    assert "Malerei Alpha" in m["subject"]
    for part in ("chef@alpha-local.example.com", "/einwilligung/TOKEN", "02.01.2027 10:00", "/v/ABC/stop"):
        assert part in m["text"]
    assert "€" not in m["text"]


def test_optin_url():
    assert outreach.optin_url("https://app.example.test/", "T") == "https://app.example.test/einwilligung/T"


# ── owner decisions as environment variables: off when unset ───────────

@pytest.mark.parametrize("raw,want", [(None, None), ("", None), ("0", None), ("-3", None), ("abc", None),
                                      ("14", 14), (" 30 ", 30), ("99999", None)])
def test_env_days(monkeypatch, raw, want):
    if raw is not None:
        monkeypatch.setenv("OBJECTION_GRACE_DAYS", raw)
        monkeypatch.setenv("PROSPECT_RETENTION_DAYS", raw)
    assert outreach.objection_grace_days() == want
    assert outreach.retention_days() == want


def test_erase_on():
    assert outreach.erase_on(date(2027, 1, 1), None) is None
    assert outreach.erase_on(date(2027, 1, 1), 14) == date(2027, 1, 15)


# ── objection: who is kept for the owner ───────────────────────────────

def test_keep_reason():
    assert outreach.keep_reason(user_id=None, status="contacted", has_site=False) is None
    assert "Kundenkonto" in outreach.keep_reason(user_id="u", status=None, has_site=False)
    assert "Kunde" in outreach.keep_reason(user_id=None, status="customer", has_site=False)
    assert "Kunde" in outreach.keep_reason(user_id=None, status="new", has_site=False,
                                           recipient_states=["customer"])
    note = outreach.keep_reason(user_id=None, status=None, has_site=True)
    assert "Kunden-Register" in note and "gesperrt" in note


# ── bulk builds: money only from figures the code has ──────────────────

def test_build_cost_chat_mode_is_counts_only():
    c = outreach.build_cost(n=5, paid=False, per_build_usd=8, monthly_usd=100, month_used_usd=10,
                            avg_cost_usd=3.0, finished=4)
    assert c["n"] == 5 and all(c[k] is None for k in ("max_usd", "expected_usd", "left_usd", "fit"))


def test_build_cost_without_finished_builds_has_no_expected_cost():
    c = outreach.build_cost(n=4, paid=True, per_build_usd=8, monthly_usd=100, month_used_usd=20,
                            avg_cost_usd=None, finished=0)
    assert c["max_usd"] == 32 and c["expected_usd"] is None and c["avg_usd"] is None
    assert c["left_usd"] == 80 and c["fit"] == 4


def test_build_cost_cap():
    c = outreach.build_cost(n=20, paid=True, per_build_usd=8, monthly_usd=100, month_used_usd=60,
                            avg_cost_usd=3.5, finished=2)
    assert c["expected_usd"] == 70 and c["left_usd"] == 40 and c["fit"] == 5
    c = outreach.build_cost(n=3, paid=True, per_build_usd=8, monthly_usd=100, month_used_usd=120,
                            avg_cost_usd=None, finished=0)
    assert c["left_usd"] == 0 and c["fit"] == 0
