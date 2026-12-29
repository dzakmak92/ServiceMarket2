"""The contact rules carry a stable code, so the app can word them in the
user's language instead of showing the server's English reason."""
from backend.routes.prospector_routes import channels


def test_austria_without_consent_blocks_calls_and_mail():
    ch = channels({"country": "AT"})
    assert ch["letter"] == {"allowed": True, "code": "letter_ok", "why": ch["letter"]["why"]}
    assert ch["phone"]["allowed"] is False and ch["phone"]["code"] == "at_phone"
    assert ch["email"]["allowed"] is False and ch["email"]["code"] == "at_email"


def test_germany_calls_with_care_and_mail_blocked():
    ch = channels({"country": "DE"})
    assert ch["phone"]["allowed"] is True and ch["phone"]["caution"] is True
    assert ch["phone"]["code"] == "de_phone"
    assert ch["email"]["code"] == "de_email"


def test_consent_and_objection():
    ch = channels({"country": "AT", "consent_phone_at": "2026-01-01", "consent_email_at": "2026-01-01"})
    assert ch["phone"]["code"] == ch["email"]["code"] == "consent"
    blocked = channels({"country": "AT", "do_not_contact": True})
    assert {c["code"] for c in blocked.values()} == {"objected"}
    assert not any(c["allowed"] for c in blocked.values())
