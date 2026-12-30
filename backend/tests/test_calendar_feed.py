"""The ICS feed (services/calendar_feed.py): RFC 5545 shape, folding and
escaping, details only when switched on, holidays as all-day events; the
Vertragsübersicht PDF (services/contract_pdf.py); the invoice number format
check (services/invoice_numbers.py)."""
from __future__ import annotations

import re
import sys
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import calendar_feed as feed  # noqa: E402
from services import holidays as hol  # noqa: E402

STAMP = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)

JOBS = [
    {"id": "11111111-1111-1111-1111-111111111111", "job_number": "A-2026-0007",
     "title": "Bad, Fliesen; Fugen\\neu", "status": "scheduled",
     "scheduled_start": datetime(2027, 1, 4, 7, 0, tzinfo=timezone.utc),
     "scheduled_end": datetime(2027, 1, 4, 11, 30, tzinfo=timezone.utc),
     "recurring_contract_id": None,
     "site_address": "Hauptstraße 1", "site_postal_code": "1010", "site_city": "Wien",
     "customer_name": "Anna Huber", "customer_company": None,
     "customer_address": "Privatweg 2", "customer_postal_code": "1020", "customer_city": "Wien"},
    {"id": "22222222-2222-2222-2222-222222222222", "job_number": None,
     "title": "Thermenwartung " + "sehr lang " * 12, "status": "lead",
     "scheduled_start": datetime(2027, 2, 1, 8, 0, tzinfo=timezone.utc), "scheduled_end": None,
     "recurring_contract_id": "33333333-3333-3333-3333-333333333333",
     "site_address": None, "site_postal_code": None, "site_city": None,
     "customer_name": "Bernd Maier", "customer_company": "Maier Hausverwaltung GmbH",
     "customer_address": "Ringstraße 9", "customer_postal_code": "8010", "customer_city": "Graz"},
]


def unfold(body: str) -> list[str]:
    return body.replace("\r\n ", "").split("\r\n")


def validate(body: str) -> list[dict]:
    """A strict reading of what calendar apps rely on; returns the events."""
    assert body.endswith("\r\n")
    assert "\n" not in body.replace("\r\n", "")          # CRLF only
    for raw in body.split("\r\n"):
        assert len(raw.encode("utf-8")) <= 75, raw       # folded at 75 octets
    lines = [ln for ln in unfold(body) if ln]
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-1] == "END:VCALENDAR"
    assert "VERSION:2.0" in lines and any(ln.startswith("PRODID:") for ln in lines)
    stack, events, cur = [], [], None
    for ln in lines:
        assert re.match(r"^[A-Z-]+(;[A-Z-]+=[^:;]+)*:", ln), ln
        name, _, value = ln.partition(":")
        if name == "BEGIN":
            stack.append(value)
            if value == "VEVENT":
                cur = {}
        elif name == "END":
            assert stack.pop() == value
            if value == "VEVENT":
                events.append(cur)
                cur = None
        elif cur is not None:
            key = name.split(";")[0]
            assert key not in cur, f"{key} twice"
            cur[key] = (name, value)
    assert not stack
    uids = [e["UID"][1] for e in events]
    assert len(uids) == len(set(uids))
    for e in events:
        assert {"UID", "DTSTAMP", "DTSTART", "SUMMARY"} <= set(e)
        n, v = e["DTSTART"]
        assert re.fullmatch(r"\d{8}T\d{6}Z", v) or (n == "DTSTART;VALUE=DATE" and re.fullmatch(r"\d{8}", v))
    return events


def test_feed_without_details():
    body = feed.build_ics(calendar_name="Malerei Ilić, Wien", jobs=JOBS, include_details=False, stamp=STAMP)
    events = validate(body)
    assert len(events) == 2
    assert "X-WR-CALNAME:Malerei Ilić\\, Wien" in unfold(body)
    e0, e1 = events
    assert e0["SUMMARY"][1] == "Bad\\, Fliesen\\; Fugen\\\\neu (A-2026-0007)"
    assert e0["DTSTART"][1] == "20270104T070000Z" and e0["DTEND"][1] == "20270104T113000Z"
    assert e0["STATUS"][1] == "CONFIRMED" and e1["STATUS"][1] == "TENTATIVE"
    assert e1["SUMMARY"][1].startswith("Wartung: Thermenwartung")
    assert e1["DTEND"][1] == "20270201T090000Z"           # no end: one hour
    for e in events:
        assert "LOCATION" not in e and "DESCRIPTION" not in e
    for secret in ("Anna Huber", "Hauptstraße", "Maier Hausverwaltung", "Ringstraße", "Graz"):
        assert secret not in body


def test_feed_with_details():
    body = feed.build_ics(calendar_name="X", jobs=JOBS, include_details=True, stamp=STAMP)
    e0, e1 = validate(body)
    assert e0["LOCATION"][1] == "Hauptstraße 1\\, 1010 Wien"        # the site first
    assert e0["DESCRIPTION"][1] == "Kunde: Anna Huber\\nAdresse: Hauptstraße 1\\, 1010 Wien"
    assert e1["LOCATION"][1] == "Ringstraße 9\\, 8010 Graz"         # else the customer's
    assert "Kunde: Maier Hausverwaltung GmbH\\nKontakt: Bernd Maier" in e1["DESCRIPTION"][1]


def test_holidays_are_all_day_and_marked():
    days = hol.between(date(2026, 11, 1), date(2026, 12, 31), "AT", "AT-9")
    body = feed.build_ics(calendar_name="X", jobs=[], include_details=False, holidays=days, stamp=STAMP)
    events = validate(body)
    assert len(events) == len(days) == 5
    leo = next(e for e in events if e["DTSTART"][1] == "20261115")
    assert leo["DTSTART"][0] == "DTSTART;VALUE=DATE" and leo["DTEND"][1] == "20261116"
    assert "kein gesetzlicher Feiertag" in leo["SUMMARY"][1]
    xmas = next(e for e in events if e["DTSTART"][1] == "20261225")
    assert xmas["SUMMARY"][1] == "Christtag" and xmas["TRANSP"][1] == "TRANSPARENT"


def test_fold_never_splits_a_character():
    line = "SUMMARY:" + "ä€😀" * 40
    folded = feed.fold(line)
    parts = folded.split("\r\n")
    assert all(len(p.encode("utf-8")) <= 75 for p in parts)
    assert "".join(p[1:] if i else p for i, p in enumerate(parts)) == line


def test_escape_text_removes_control_characters():
    assert feed.escape_text("a\r\nb\x07c;d,e\\") == "a\\nbc\\;d\\,e\\\\"


def test_tokens():
    a, b = feed.new_token(), feed.new_token()
    assert a != b and feed.looks_like_token(a)
    assert feed.token_hash(a) != a and len(feed.token_hash(a)) == 64
    assert not feed.looks_like_token("../etc/passwd") and not feed.looks_like_token("short")


def test_window():
    first, last = feed.window(date(2026, 12, 30))
    assert first == date(2026, 12, 30) - timedelta(days=60)
    assert last == date(2026, 12, 30) + timedelta(days=400)


# ── Vertragsübersicht ──────────────────────────────────────────────────

def _text(pdf: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)


def test_contract_overview_pdf_prints_only_what_was_entered():
    from services import contract_pdf
    c = {"title": "Thermenwartung", "cadence": "every_n_months", "interval_months": 18,
         "price_per_visit": "129.5", "billing": "per_visit", "starts_on": date(2026, 3, 1),
         "ends_on": date(2028, 2, 29), "visit_time": time(9, 30), "visit_minutes": 90,
         "notice_terms": "Drei Monate zum Ende des Vertragsjahres", "active": True,
         "checklist": ["Brenner reinigen", {"label": "Abgasmessung"}, 5]}
    pdf = contract_pdf.render(c, {"name": "Anna Ilić", "company_name": None, "address": "Gasse 1",
                                  "postal_code": "1010", "city": "Wien"},
                              {"business_name": "Installateur Kovačević", "vat_id": "ATU12345678"})
    assert pdf.startswith(b"%PDF-")
    text = _text(pdf)
    for s in ("Vertragsübersicht", "Thermenwartung", "alle 18 Monate", "09:30 Uhr, 90 Minuten",
              "129,50 € netto", "pro Termin", "01.03.2026", "29.02.2028",
              "Drei Monate zum Ende des Vertragsjahres", "Brenner reinigen", "Abgasmessung",
              "Anna Ilić", "Installateur Kovačević", "nicht der Vertrag"):
        assert s in text, s


def test_contract_overview_pdf_with_empty_fields_invents_nothing():
    from services import contract_pdf
    pdf = contract_pdf.render({"title": "Rasen", "cadence": "weekly", "weekday": 2,
                               "starts_on": "2026-04-01"}, {}, {})
    text = _text(pdf)
    assert "wöchentlich, Mittwoch" in text
    assert "unbefristet (kein Enddatum erfasst)" in text
    assert text.count("nicht angegeben") == 4    # Termin, Preis, Abrechnung, Kündigung
    assert "Kündigungsfrist" not in text and "§" not in text


def test_contract_rows():
    from services import contract_pdf
    r = dict(contract_pdf.rows({"title": "T", "cadence": "on_demand", "billing": "monthly",
                                "price_per_visit": 0, "active": False}))
    assert r["Intervall"] == "nach Bedarf" and r["Abrechnung"] == "monatlich"
    assert r["Preis pro Termin"] == "0,00 € netto" and r["Status"] == "beendet / pausiert"


# ── invoice number format ──────────────────────────────────────────────

def test_invoice_number_format_check():
    from services import invoice_numbers as num
    assert num.problem("RE-", 4) is None and num.problem("", 4) is None
    assert num.problem(None, 4) is None and num.problem("2026/RE_", 6) is None
    assert "Ziffer" in num.problem("RE1", 4)
    assert "12 Zeichen" in num.problem("RE 2026", 4)
    assert "12 Zeichen" in num.problem("ABCDEFGHIJKLM", 4)
    assert "12 Zeichen" in num.problem("RE#", 4)
    assert "Stellenzahl" in num.problem("RE-", 2) and "Stellenzahl" in num.problem("RE-", 9)
    assert num.normalise_prefix("RG-") is None and num.normalise_prefix(" RE- ") == "RE-"
    assert num.normalise_prefix("") == ""
