"""Billing by period, the pure rules (services/period_billing.py): what is
due, what it costs, and the Abo's earliest end."""
import sys
from datetime import date as D
from datetime import timedelta
from decimal import Decimal as M
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import contract_pdf  # noqa: E402
from services import period_billing as pb  # noqa: E402
from services.period_billing import Term  # noqa: E402


def T(day, price="60.00", billing="monthly", **kw):
    return Term(day, billing, None if price is None else M(price), **kw)


def spans(ps):
    return [(p.start, p.end, p.amount) for p in ps]


# ── what is due ────────────────────────────────────────────────────────

def test_a_month_is_due_only_once_it_is_over():
    ts = [T(D(2027, 1, 1))]
    assert pb.periods(ts, today=D(2027, 1, 31)) == []
    assert spans(pb.periods(ts, today=D(2027, 2, 1))) == [(D(2027, 1, 1), D(2027, 1, 31), M("60.00"))]


def test_a_backlog_comes_oldest_first_and_once():
    ts = [T(D(2027, 1, 1))]
    due = pb.periods(ts, today=D(2027, 5, 10))
    assert [p.start for p in due] == [D(2027, m, 1) for m in (1, 2, 3, 4)]
    assert pb.periods(ts, today=D(2027, 5, 10), limit=1) == due[:1]
    rec = [(p.start, p.end) for p in due]
    assert pb.periods(ts, today=D(2027, 5, 10), recorded=rec) == []
    assert [p.start for p in pb.periods(ts, today=D(2027, 5, 10), recorded=rec[1:3])] \
        == [D(2027, 1, 1), D(2027, 4, 1)]


def test_the_running_period_is_shown_but_not_due():
    ps = pb.periods([T(D(2027, 1, 1))], today=D(2027, 2, 10), due_only=False)
    assert [p.start for p in ps] == [D(2027, 1, 1), D(2027, 2, 1)]
    ps = pb.periods([T(D(2027, 6, 1))], today=D(2027, 2, 10), due_only=False)
    assert [p.start for p in ps] == [D(2027, 6, 1)], "one that starts later is announced"


def test_start_in_the_middle_of_a_month_is_charged_by_the_day():
    p = pb.periods([T(D(2027, 1, 15), "100.00")], today=D(2027, 2, 1))[0]
    s = p.segments[0]
    assert (s.start, s.end, s.days, s.days_in_month) == (D(2027, 1, 15), D(2027, 1, 31), 17, 31)
    assert p.amount == M("54.84")          # 100 x 17 / 31 = 54.838...


@pytest.mark.parametrize("y,m,days", [(2027, 2, 28), (2028, 2, 29), (2027, 4, 30), (2027, 12, 31)])
def test_months_of_every_length_cost_the_same_when_full(y, m, days):
    p = pb.periods([T(D(y, m, 1), "33.33")], today=D(y + 1, 6, 1), limit=1)[0]
    assert p.end.day == days and p.amount == M("33.33") and p.segments[0].months == 1


def test_a_quarter_is_one_invoice_of_three_months():
    p, = pb.periods([T(D(2027, 1, 1), "60.00", "quarterly")], today=D(2027, 4, 1))
    assert (p.start, p.end, p.amount) == (D(2027, 1, 1), D(2027, 3, 31), M("180.00"))
    assert len(p.segments) == 1 and p.segments[0].months == 3
    assert pb.periods([T(D(2027, 1, 1), "60.00", "quarterly")], today=D(2027, 3, 31)) == []


def test_a_quarter_that_starts_inside_runs_to_the_calendar_quarter():
    p = pb.periods([T(D(2027, 2, 15), "28.00", "quarterly")], today=D(2027, 7, 1))
    assert spans(p) == [(D(2027, 2, 1), D(2027, 3, 31), M("42.00")),      # 14/28 + 1 month
                        (D(2027, 4, 1), D(2027, 6, 30), M("84.00"))]


def test_an_end_inside_a_period_bills_to_that_day_and_no_further():
    ts = [T(D(2027, 1, 1), "31.00")]
    due = pb.periods(ts, last=D(2027, 3, 10), today=D(2027, 3, 11))
    assert spans(due)[-1] == (D(2027, 3, 1), D(2027, 3, 31), M("10.00"))
    assert due[-1].service_end == D(2027, 3, 10)
    assert len(pb.periods(ts, last=D(2027, 3, 10), today=D(2027, 3, 10))) == 2, "not before the last day is over"
    assert len(pb.periods(ts, last=D(2027, 3, 10), today=D(2030, 1, 1))) == 3
    assert pb.periods(ts, last=D(2026, 12, 31), today=D(2030, 1, 1)) == [], "never began"


def test_a_price_change_inside_a_month_splits_it():
    ts = [T(D(2027, 4, 1), "30.00"), T(D(2027, 4, 11), "60.00")]
    p = pb.periods(ts, today=D(2027, 5, 1))[0]
    assert [(s.days, s.amount) for s in p.segments] == [(10, M("10.00")), (20, M("40.00"))]
    same = [T(D(2027, 4, 1), "30.00"), T(D(2027, 4, 11), "30.00")]
    p = pb.periods(same, today=D(2027, 5, 1))[0]
    assert len(p.segments) == 1 and p.segments[0].months == 1 and p.amount == M("30.00"), \
        "the same price agreed again costs a full month"


def test_a_price_change_inside_a_quarter():
    ts = [T(D(2027, 1, 1), "50.00", "quarterly"), T(D(2027, 3, 1), "70.00", "quarterly")]
    p, = pb.periods(ts, today=D(2027, 4, 2))
    assert [(s.months, s.amount) for s in p.segments] == [(2, M("100.00")), (1, M("70.00"))]


def test_a_change_of_rhythm_leaves_no_gap_and_no_overlap():
    ts = [T(D(2027, 1, 1), "10.00"), T(D(2027, 2, 1), "10.00", "quarterly"), T(D(2027, 5, 1), "10.00")]
    ps = pb.periods(ts, today=D(2027, 9, 1))
    assert [(p.start, p.end) for p in ps] == [
        (D(2027, 1, 1), D(2027, 1, 31)), (D(2027, 2, 1), D(2027, 3, 31)),
        (D(2027, 4, 1), D(2027, 6, 30)), (D(2027, 7, 1), D(2027, 7, 31)), (D(2027, 8, 1), D(2027, 8, 31))]
    assert sum(p.amount for p in ps) == M("80.00")


def test_a_pause_costs_nothing_and_does_not_close_the_month_early():
    paused = [T(D(2027, 1, 1), "31.00"), T(D(2027, 1, 11), "31.00", paused=True)]
    assert pb.periods(paused, today=D(2027, 1, 20)) == [], "it may go on before the month is out"
    ts = paused + [T(D(2027, 1, 22), "31.00")]
    p, = pb.periods(ts, today=D(2027, 2, 1))
    assert [(s.start.day, s.end.day, s.amount) for s in p.segments] == \
        [(1, 10, M("10.00")), (22, 31, M("10.00"))]
    assert len(pb.periods(paused, today=D(2029, 1, 1))) == 1, "a long pause makes no periods"


def test_nothing_is_billed_for_per_visit_free_or_unpriced_terms():
    for ts in ([], [T(D(2027, 1, 1), None, "per_visit")], [T(D(2027, 1, 1), "0.00")],
               [T(D(2027, 1, 1), None, "monthly", paused=True)]):
        assert pb.periods(ts, today=D(2027, 6, 1)) == []


def test_switching_to_per_visit_inside_a_month():
    ts = [T(D(2027, 6, 1), "30.00"), T(D(2027, 6, 16), None, "per_visit")]
    p, = pb.periods(ts, today=D(2027, 8, 1))
    assert p.amount == M("15.00") and p.service_end == D(2027, 6, 15)
    assert pb.visit_billing(ts, D(2027, 6, 15), "x") == "monthly"
    assert pb.visit_billing(ts, D(2027, 6, 16), "x") == "per_visit"
    assert pb.visit_billing(ts, D(2027, 1, 1), "x") == "monthly", "before the first: as the first"
    assert pb.visit_billing([], D(2027, 1, 1), "quarterly") == "quarterly"


def test_first_day_of_billing_bounds_an_older_contract():
    ts = [T(D(2020, 3, 5))]
    ps = pb.periods(ts, first=D(2027, 1, 1), today=D(2027, 3, 1))
    assert [p.start for p in ps] == [D(2027, 1, 1), D(2027, 2, 1)]


def test_every_day_is_billed_exactly_once_over_two_years():
    ts = [T(D(2027, 1, 17), "10.00", "quarterly"), T(D(2027, 5, 9), "11.00"),
          T(D(2027, 8, 31), "11.00", paused=True), T(D(2027, 11, 3), "12.00", "quarterly"),
          T(D(2028, 2, 29), "13.00", "quarterly")]
    end = D(2028, 9, 14)
    rec, seen, day = [], [], D(2027, 1, 1)
    while day < D(2028, 12, 31):          # a run every night, as the cron does
        for p in pb.periods(ts, last=end, today=day, recorded=rec):
            rec.append((p.start, p.end))
            for s in p.segments:
                seen += [s.start + timedelta(days=i) for i in range((s.end - s.start).days + 1)]
        day += timedelta(days=1)
    want = [d for i in range(800) if (d := D(2027, 1, 17) + timedelta(days=i)) <= end
            and not D(2027, 8, 31) <= d < D(2027, 11, 3)]
    assert sorted(seen) == want and len(set(seen)) == len(seen)


# ── the earliest end ───────────────────────────────────────────────────

def test_minimum_then_monthly_with_one_month_notice():
    start = D(2027, 1, 15)
    e = lambda day: pb.earliest_end(start, 12, 1, day)  # noqa: E731
    assert pb.minimum_end(start, 12) == D(2028, 1, 14)
    assert e(D(2027, 3, 1)) == D(2028, 1, 14)
    assert e(D(2027, 12, 14)) == D(2028, 1, 14)
    assert e(D(2027, 12, 15)) == D(2028, 2, 14), "one day late: the next contract month"
    assert e(D(2028, 6, 20)) == D(2028, 8, 14)


def test_no_minimum_and_open_notice():
    assert pb.minimum_end(D(2027, 1, 1), None) is None
    assert pb.earliest_end(D(2027, 1, 1), None, 1, D(2027, 1, 1)) == D(2027, 2, 28)
    assert pb.earliest_end(D(2027, 1, 1), None, 0, D(2027, 1, 10)) == D(2027, 1, 31)
    # Cancelled monthly, begun on a 15th: the calendar month's end, not the 14th.
    mid = D(2027, 1, 15)
    assert pb.earliest_end(mid, None, 0, D(2027, 1, 20)) == D(2027, 1, 31)
    assert pb.earliest_end(mid, None, 0, D(2027, 2, 28)) == D(2027, 2, 28), "on the last day still this month"
    assert pb.earliest_end(mid, None, 0, D(2027, 3, 1)) == D(2027, 3, 31)
    assert pb.earliest_end(mid, None, 0, D(2026, 12, 1)) == D(2027, 1, 31), "before it begins"
    assert pb.earliest_end(D(2027, 1, 1), 12, None, D(2027, 1, 10)) is None, "open notice: no date is made up"
    assert pb.earliest_end(D(2027, 6, 1), None, 1, D(2027, 1, 10)) == D(2027, 7, 31), "before it begins"


@pytest.mark.parametrize("n,want", [(1, D(2027, 2, 28)), (2, D(2027, 3, 30)), (3, D(2027, 4, 30)),
                                    (12, D(2028, 1, 30)), (13, D(2028, 2, 29))])
def test_contract_months_from_the_31st(n, want):
    assert pb.contract_month_end(D(2027, 1, 31), n) == want


# ── the words ──────────────────────────────────────────────────────────

def test_invoice_lines_say_what_was_reckoned():
    p, = pb.periods([T(D(2027, 1, 15), "100.00", "quarterly")], today=D(2027, 4, 1))
    a, b = pb.invoice_lines("Wartungsvertrag Therme", p.segments, kind="labor")
    assert a["description"] == ("Wartungsvertrag Therme, 15.01.2027 bis 31.01.2027 "
                                "(anteilig 17 von 31 Tagen, Monatspreis 100,00 €)")
    assert (a["qty"], a["unit_price"], a["kind"]) == (1, M("54.84"), "labor")
    assert b["description"] == "Wartungsvertrag Therme, Februar bis März 2027"
    assert (b["qty"], b["unit"], b["unit_price"]) == (2, "Monat", M("100.00"))
    assert sum(l["qty"] * l["unit_price"] for l in (a, b)) == p.amount
    assert pb.span_de(D(2027, 1, 1), D(2027, 1, 31), "DE") == "Januar 2027"
    assert pb.span_de(D(2027, 1, 1), D(2027, 1, 31), "AT") == "Jänner 2027"
    x, = pb.invoice_lines("Abo", pb.segments([T(D(2027, 1, 1), plan="solo")], D(2027, 5, 1), D(2027, 5, 31)),
                          kind="other", plan_names={"solo": "Solo"})
    assert x["description"] == "Abo Solo, Mai 2027"
    long = pb.invoice_lines("x" * 200, p.segments, kind="labor")[0]["description"]
    assert len(long) <= 300 and "anteilig" in long


def test_contract_overview_prints_the_price_that_counts():
    c = {"title": "T", "cadence": "monthly", "billing": "quarterly", "price_per_visit": 80,
         "price_per_month": M("45.00")}
    assert ("Preis pro Monat", "45,00 € netto") in contract_pdf.rows(c)
    assert ("Preis pro Termin", "80,00 € netto") in contract_pdf.rows({**c, "billing": "per_visit"})
