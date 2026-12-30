"""The contact rules carry a stable code, so the app can word them in the
user's language instead of showing the server's English reason."""
from backend.routes.prospector_routes import channels


def test_austria_without_consent_blocks_calls_and_mail():
    ch = channels({"country": "AT"})
    assert ch["letter"] == {"allowed": True, "code": "letter_ok", "why": ch["letter"]["why"]}
    assert ch["phone"]["allowed"] is False and ch["phone"]["code"] == "at_phone"
    assert ch["email"]["allowed"] is False and ch["email"]["code"] == "at_email"


def test_germany_needs_consent_for_calls_by_default_and_mail_blocked():
    ch = channels({"country": "DE"})
    assert ch["phone"]["allowed"] is False and ch["phone"]["code"] == "de_phone_consent"
    assert ch["email"]["allowed"] is False and ch["email"]["code"] == "de_email"


def test_germany_presumed_consent_only_when_the_owner_switches_it_on():
    ch = channels({"country": "DE"}, de_presumed_phone=True)
    assert ch["phone"]["allowed"] is True and ch["phone"]["caution"] is True
    assert ch["phone"]["presumed"] is True and ch["phone"]["code"] == "de_phone"
    # Austria is not affected by the setting, and e-mail never is.
    assert channels({"country": "AT"}, de_presumed_phone=True)["phone"]["code"] == "at_phone"
    assert channels({"country": "DE"}, de_presumed_phone=True)["email"]["allowed"] is False
    # Consent on record is consent, not presumed.
    ch = channels({"country": "DE", "consent_phone_at": "2026-01-01"}, de_presumed_phone=True)
    assert ch["phone"]["code"] == "consent" and "presumed" not in ch["phone"]


def test_consent_and_objection():
    ch = channels({"country": "AT", "consent_phone_at": "2026-01-01", "consent_email_at": "2026-01-01",
                   "email_optin_confirmed_at": "2026-01-02"})
    assert ch["phone"]["code"] == ch["email"]["code"] == "consent"
    # An e-mail consent that the business has not confirmed yet (double
    # opt-in, migration 105) does not allow e-mail.
    ch = channels({"country": "AT", "consent_email_at": "2026-01-01", "email_consent_address": "a@b.example"})
    assert ch["email"] == {**ch["email"], "allowed": False, "code": "optin_pending"}
    blocked = channels({"country": "AT", "do_not_contact": True})
    assert {c["code"] for c in blocked.values()} == {"objected"}
    assert not any(c["allowed"] for c in blocked.values())
