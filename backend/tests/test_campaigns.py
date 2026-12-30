"""Kampagnen: the per-step contact rules, the texts and the figures.

Every step is decided per business (services.campaigns.decide) with the
Prospector's own contact rules (prospector_routes.channels). These tests pin
the rules the owner set in Mein Katalog › Outreach: the letter is the first
contact; e-mail only when the owner switched it on, with recorded consent,
and only to the consented address; a call only with consent, in Austria and
in Germany, unless presumed consent for German businesses is switched on;
nothing at all after an objection.
"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from routes.prospector_routes import channels
from services import campaigns as cmp

MIGRATION = Path(__file__).resolve().parent.parent / "db" / "migrations" / "094_campaigns.sql"

START = datetime(2027, 3, 1, 7, 30, tzinfo=timezone.utc)  # 08:30 in Vienna
DAY0 = date(2027, 3, 1)


def biz(**kw):
    p = {"name": "Malerei Huber", "street": "Hauptstraße 1", "postal_code": "1010", "city": "Wien",
         "country": "AT", "phone": "+4311234567", "email": "office@huber.example", "status": "researched",
         "do_not_contact": False, "consent_email_at": None, "consent_phone_at": None, "owner_name": None}
    p.update(kw)
    return p


def rec(**kw):
    r = {"id": "r1", "code": "abcdefgh23", "state": "active", "visits": 0, "replied_at": None, "callback_at": None}
    r.update(kw)
    return r


def step(n=1, channel="letter", day=0, audience="all", enabled=True):
    return {"n": n, "channel": channel, "day_offset": day, "audience": audience, "enabled": enabled}


def decide(st, r=None, p=None, *, today=DAY0, done=(), demo=True, start=START, end_on=cmp.END_OPTIONS,
           email_on=True, presumed=False):
    p = p or biz()
    r = r or rec()
    return cmp.decide(step=st, rec=r, prospect=p, rules=channels(p, presumed), end_on=end_on, today=today,
                      start_at=start, done_steps=set(done), has_demo=demo, country=p["country"],
                      email_enabled=email_on)


def consented(**kw):
    """A business that ticked e-mail consent for its stored address and
    confirmed it through the link (double opt-in, migration 105)."""
    kw.setdefault("email_optin_confirmed_at", START)
    return biz(consent_email_at=START, email_consent_address="office@huber.example", **kw)


# ── Who gets which step ────────────────────────────────────────────────

def test_letter_is_due_on_its_day_with_a_preview_page():
    assert decide(step())["state"] == "due"


def test_letter_waits_without_a_preview_page():
    d = decide(step(), demo=False)
    assert d == {"state": "wait", "reason": "no_demo"}


def test_letter_needs_a_full_postal_address():
    assert decide(step(), p=biz(street=None, address=None))["reason"] == "no_address"
    assert decide(step(), p=biz(postal_code=None))["reason"] == "no_address"


def test_step_before_its_day_is_later():
    d = decide(step(n=2, channel="postcard", day=14, audience="no_visit"))
    assert d["state"] == "later" and d["day"] == DAY0 + timedelta(days=14)


def test_no_start_means_later():
    assert decide(step(), start=None)["state"] == "later"


def test_email_is_off_unless_the_owner_switches_it_on():
    st = step(channel="email")
    # Even with consent and its address: the default is no campaign e-mail.
    assert decide(st, p=consented(), email_on=False) == {"state": "skip", "reason": "email_off"}
    assert cmp.decide(step=st, rec=rec(), prospect=consented(), rules=channels(consented()),
                      end_on=cmp.END_OPTIONS, today=DAY0, start_at=START, done_steps=set(),
                      has_demo=True)["reason"] == "email_off"
    assert decide(st, p=consented())["state"] == "due"


def test_email_needs_consent_in_austria_and_germany():
    st = step(channel="email")
    assert decide(st) == {"state": "skip", "reason": "at_email"}
    assert decide(st, p=biz(country="DE")) == {"state": "skip", "reason": "de_email"}
    assert decide(st, p=consented())["state"] == "due"


def test_email_goes_only_to_the_consented_address():
    st = step(channel="email")
    # Consent recorded before addresses were kept: nobody knows for which one.
    assert decide(st, p=biz(consent_email_at=START))["reason"] == "no_consent_address"
    # The stored address differs from the consented one: the consented one wins.
    p = consented(email="info@other.example")
    assert decide(st, p=p)["state"] == "due"
    assert cmp.email_to(p) == "office@huber.example"
    # No stored address at all, but a consented one: that is where it goes.
    assert cmp.email_to(consented(email=None)) == "office@huber.example"
    assert cmp.email_to(biz(email_consent_address="office@huber.example")) is None   # no consent


def test_email_waits_for_the_confirmation_of_the_consent():
    st = step(channel="email")
    pending = consented(email_optin_confirmed_at=None)
    assert decide(st, p=pending) == {"state": "skip", "reason": "optin_pending"}
    assert cmp.email_to(pending) is None
    assert cmp.consent_address(pending) == "office@huber.example"
    # A confirmation without a consent on record allows nothing.
    assert cmp.email_to(biz(email_optin_confirmed_at=START, email_consent_address="office@huber.example")) is None


def test_email_does_not_wait_for_a_preview_page():
    assert decide(step(channel="email"), p=consented(), demo=False)["state"] == "due"


def test_cold_call_rule_per_country():
    st = step(n=3, channel="call", day=21, audience="no_reply")
    later = DAY0 + timedelta(days=21)
    assert decide(st, today=later) == {"state": "skip", "reason": "at_phone"}
    # Germany: consent like Austria, by default.
    assert decide(st, p=biz(country="DE"), today=later) == {"state": "skip", "reason": "de_phone_consent"}
    assert decide(st, p=biz(consent_phone_at=START), today=later) == {"state": "due", "reason": "due"}
    assert decide(st, p=biz(country="DE", consent_phone_at=START), today=later) == {"state": "due", "reason": "due"}


def test_presumed_consent_for_german_calls_only_when_switched_on():
    st = step(n=3, channel="call", day=21, audience="no_reply")
    later = DAY0 + timedelta(days=21)
    d = decide(st, p=biz(country="DE"), today=later, presumed=True)
    assert d == {"state": "due", "reason": "due", "basis": "presumed"}
    # The setting is about Germany: Austria still needs consent.
    assert decide(st, today=later, presumed=True)["reason"] == "at_phone"
    # With consent on record the call does not rest on presumed consent.
    assert "basis" not in decide(st, p=biz(country="DE", consent_phone_at=START), today=later, presumed=True)


def test_call_needs_a_number():
    st = step(channel="call")
    assert decide(st, p=biz(country="DE", phone=None), presumed=True)["reason"] == "no_phone"
    assert decide(st, p=biz(consent_phone_at=START, phone=None))["reason"] == "no_phone"


def test_business_that_asked_for_a_call_back_may_be_called():
    # Austria, no consent tick: the call-back request itself is the reason.
    st = step(channel="call", audience="all")
    assert decide(st, r=rec(state="callback", callback_at=START))["state"] == "due"


def test_objection_blocks_every_channel():
    p = biz(do_not_contact=True, status="do_not_contact", consent_email_at=START, consent_phone_at=START)
    for ch in cmp.CHANNELS:
        assert decide(step(channel=ch), p=p) == {"state": "blocked", "reason": "objected"}


def test_done_step_stays_done_even_after_an_objection():
    p = biz(do_not_contact=True, status="do_not_contact")
    assert decide(step(), p=p, done={1})["state"] == "done"


def test_audiences():
    post = step(n=2, channel="postcard", day=0, audience="no_visit")
    assert decide(post)["state"] == "due"
    assert decide(post, r=rec(visits=1)) == {"state": "skip", "reason": "visited"}
    call = step(n=3, channel="call", audience="no_reply")
    de = biz(country="DE", consent_phone_at=START)
    assert decide(call, p=de)["state"] == "due"
    assert decide(call, p=de, r=rec(replied_at=START))["reason"] == "answered"
    assert decide(call, p=de, r=rec(state="callback", callback_at=START))["reason"] == "answered"


def test_outcomes_end_the_campaign_only_when_chosen():
    r = rec(state="termin")
    assert decide(step(), r=r) == {"state": "ended", "reason": "termin"}
    assert decide(step(), r=r, end_on=("customer",))["state"] == "due"
    assert decide(step(), r=rec(state="removed"), end_on=())["state"] == "ended"


def test_switched_off_step():
    assert decide(step(enabled=False)) == {"state": "skip", "reason": "step_off"}


def test_day_follows_local_time():
    # 23:30 UTC on 28 Feb is already 1 March in Vienna.
    late = datetime(2027, 2, 28, 23, 30, tzinfo=timezone.utc)
    assert cmp.step_day(late, 0, "AT") == DAY0
    assert cmp.campaign_day(late, DAY0, "AT") == 0
    assert cmp.campaign_day(late, DAY0 - timedelta(days=1), "AT") is None


def test_display_status():
    now = START - timedelta(days=1)
    assert cmp.display_status("running", START, now) == "scheduled"
    assert cmp.display_status("running", START, START + timedelta(hours=1)) == "running"
    assert cmp.display_status("draft", None, now) == "draft"


# ── Draft check ────────────────────────────────────────────────────────

def test_readiness():
    p = biz(owner_name="Anna Huber")
    assert cmp.readiness(p, channels(p), True) == {"state": "ready", "hints": []}
    assert cmp.readiness(biz(), channels(biz()), False)["hints"] == ["no_demo", "no_owner"]
    blocked = biz(do_not_contact=True)
    assert cmp.readiness(blocked, channels(blocked), True)["state"] == "blocked"


# ── Texts ──────────────────────────────────────────────────────────────

def values(**kw):
    p = biz(**kw)
    return cmp.variables(prospect=p, rec=rec(), settings={"sender_name": "Max Muster", "sender_company": "ServiceMarket"},
                         prices={"website": 49, "solo_plus": 99.5}, site="https://sm.example",
                         demo_until=date(2027, 4, 30), trade_label="Maler")


def test_variables():
    v = values()
    assert v["anrede"] == "Sehr geehrte Damen und Herren"
    assert values(owner_name="Anna Huber")["anrede"] == "Guten Tag Anna Huber"
    assert v["demo_url"] == "https://sm.example/v/abcdefgh23"
    assert v["gueltig_bis"] == "30.04.2027"
    assert v["preis_website"] == "49" and v["preis_solo_plus"] == "99,50"
    assert v["absender"] == "Max Muster\nServiceMarket"
    assert set(v) == set(cmp.VARIABLES)


def test_render_keeps_unknown_variables_visible():
    out = cmp.render("{{anrede}}, {{firma}} in {{ort}} – {{tippfehler}}", values())
    assert out == "Sehr geehrte Damen und Herren, Malerei Huber in Wien – {{tippfehler}}"
    assert cmp.missing("{{firma}} {{tippfehler}}", values()) == ["tippfehler"]


def test_empty_required_value_counts_as_missing():
    assert "gueltig_bis" in cmp.missing("bis {{gueltig_bis}}", {**values(), "gueltig_bis": ""})


def test_used_variables():
    assert cmp.used_variables("Hallo {{firma}}", "{{ demo_url }} {{firma}}") == ["firma", "demo_url"]


def test_privacy_note_names_the_objection_link():
    note = cmp.privacy_note("Widerspruch: {{widerspruch_url}}", "https://sm.example", "abcdefgh23")
    assert note == "Widerspruch: https://sm.example/v/abcdefgh23/stop"


def test_codes():
    c = cmp.new_code()
    assert len(c) == 10 and cmp.valid_code(c)
    assert not cmp.valid_code("abc0O1l") and not cmp.valid_code("") and not cmp.valid_code("../x")


# ── Figures ────────────────────────────────────────────────────────────

def test_funnel_counts_each_business_once():
    rs = [rec(id="a", visits=3, replied_at=START, state="termin"),
          rec(id="b", visits=1, state="callback", callback_at=START),
          rec(id="c", state="customer"),
          rec(id="d"),
          rec(id="e", state="removed")]
    f = cmp.funnel(rs, {"a", "b", "c", "d", "e"})
    assert f["recipients"] == 4  # a removed business is not counted
    assert f["contacted"] == 4
    assert f["visited"] == 2
    assert f["answered"] == 2
    assert f["termin"] == 1 and f["customer"] == 1
    assert f["callbacks_open"] == 1
    assert cmp.pct(1, 4) == 25.0 and cmp.pct(1, 0) is None


# ── Migration ──────────────────────────────────────────────────────────

def test_migration_shape():
    sql = MIGRATION.read_text(encoding="utf-8")
    for t in ("campaigns", "campaign_steps", "campaign_recipients", "campaign_events",
              "campaign_templates", "campaign_settings"):
        assert f"create table if not exists {t}" in sql
        assert f"alter table {t} enable row level security" in sql
    assert "add column if not exists owner_name" in sql
    # A business's campaign rows go with its erasure.
    assert "references prospects(id) on delete cascade" in sql
    # Every standard text a default step uses is seeded.
    for key in ("letter_a", "postcard", "call_first"):
        assert f"'{key}'" in sql
    # The letter's standard text points to the preview page.
    assert "{{demo_url}}" in sql
