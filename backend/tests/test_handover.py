"""From prospect to customer, the rules without a database (migration 102):
the pre-fill a prospect offers, what onboarding records about it, which
trades wait for the admin, the returned-letter stop and the invite mail.
The routes are covered by tests/test_handover_db.py."""
from __future__ import annotations

from datetime import date, datetime, timezone

from services import campaigns as cmp
from services import prospect_sales as sales


def test_prefill_offers_plain_business_data_only():
    p = {"name": "  Malerei   Muster ", "street": "Hauptstraße 1", "address": "Hauptstraße 1, 1100 Wien",
         "postal_code": "1100", "city": "Wien", "country": "AT", "phone": "+43 1 555 0101",
         "website": "https://www.muster.example.com", "vat_id": "ATU12345678", "tax_number": "12 345/6789",
         "legal_form": "GmbH", "email": "office@muster.example.com", "owner_name": "Erika Muster"}
    out = sales.prefill_of(p)
    assert out == {"company_name": "Malerei Muster", "address": "Hauptstraße 1", "postal_code": "1100",
                   "city": "Wien", "country": "AT", "phone": "+43 1 555 0101",
                   "website": "https://www.muster.example.com"}
    assert set(out) <= set(sales.PREFILL_FIELDS)


def test_prefill_leaves_out_what_the_prospect_does_not_know():
    out = sales.prefill_of({"name": "Betrieb", "address": "Gasse 2, 8010 Graz", "country": "CH"})
    assert out == {"company_name": "Betrieb", "address": "Gasse 2"}


def test_prefill_result_per_field():
    pre = {"company_name": "Malerei Muster", "address": "Hauptstraße 1", "city": "Wien", "phone": "+43 1"}
    sent = {"company_name": "Malerei Muster GmbH", "address": " hauptstraße  1 ",
            "city": "Wien", "phone": None, "website": "x.example.com"}
    got = sales.prefill_result(pre, sent, ["address", "city", "company_name"])
    assert got == {"company_name": "edited", "address": "accepted", "city": "accepted", "phone": "cleared",
                   "changed_to": {"company_name": "Malerei Muster GmbH"}}


def test_an_unchanged_field_without_its_confirmation_is_not_accepted():
    """An API client or an older app sends the pre-fill back unchanged without
    the per-field confirmation: recorded as unconfirmed, never as accepted."""
    pre = {"company_name": "Malerei Muster", "city": "Wien"}
    sent = {"company_name": "Malerei Muster", "city": "Wien"}
    assert sales.prefill_result(pre, sent) == {"company_name": "unconfirmed", "city": "unconfirmed"}
    assert sales.prefill_result(pre, sent, ["city"]) == {"company_name": "unconfirmed", "city": "accepted"}


def test_trades_from_the_prospect_wait_for_the_admin():
    assert sales.prospect_trades("maler") == ["maler"]
    assert sales.prospect_trades("hausmeister") == ["montage"]
    assert sales.prospect_trades("werbetechnik") == []
    assert sales.prospect_trades("folierung") == []   # only an admin switches Folierung on
    assert sales.prospect_trades(None) == []
    own, pending = sales.split_trades(["fliesen", "maler", "maler"], ["maler"])
    assert (own, pending) == (["fliesen"], ["maler"])
    assert sales.split_trades(["maler"], []) == (["maler"], [])


STEP = {"n": 2, "channel": "postcard", "day_offset": 0, "audience": "all", "enabled": True}
RULES = {"letter": {"allowed": True}, "email": {"allowed": False, "code": "at_email"},
         "phone": {"allowed": False, "code": "at_phone"}}
START = datetime(2027, 1, 4, 8, 0, tzinfo=timezone.utc)


def _decide(prospect, step=STEP, done=()):
    rec = {"state": "active", "visits": 0}
    return cmp.decide(step=step, rec=rec, prospect=prospect, rules=RULES, end_on=["customer"],
                      today=date(2027, 1, 10), start_at=START, done_steps=done, has_demo=True)


def test_returned_letter_stops_later_postal_steps():
    addr = {"street": "Hauptstraße 1", "postal_code": "1100", "city": "Wien"}
    assert _decide(addr)["state"] == "due"
    back = {**addr, "letter_returned_at": START}
    assert _decide(back) == {"state": "skip", "reason": "letter_returned"}
    assert _decide(back, step={**STEP, "channel": "letter"})["reason"] == "letter_returned"
    # A step that already went out stays done; a call is not a postal step.
    assert _decide(back, done=(2,))["state"] == "done"
    call = {**STEP, "channel": "call"}
    assert _decide({**back, "phone": "+43 1"}, step=call)["reason"] == "at_phone"
    assert "letter_returned" in cmp.readiness(back, RULES, True)["hints"]


def test_invite_mail_has_the_link_and_no_price():
    m = cmp.invite_mail(name="Malerei Muster", owner_name=None, url="https://app.example.com/auth?invite=abc",
                        until=date(2027, 3, 1), settings={"sender_name": "Max Muster"},
                        footer="Widerspruch: https://app.example.com/v/abc/stop")
    assert "https://app.example.com/auth?invite=abc" in m["text"]
    assert "01.03.2027" in m["text"] and "Max Muster" in m["text"]
    assert m["text"].startswith("Sehr geehrte Damen und Herren,")
    assert "€" not in m["text"] and "Malerei Muster" in m["subject"]
    assert m["text"].rstrip().endswith("/v/abc/stop")
    # Nothing may claim a conversation that did not happen (a call-back
    # request alone is no "wie besprochen").
    assert "besprochen" not in m["text"]

