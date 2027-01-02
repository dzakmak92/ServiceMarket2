"""Nachlass per position: the calculator's total is the document's.

Items 45, 50, 51 and 201 of the phone check: a discounted quote came out a
cent beside the screen, an amount of EUR 50 was stored as 1,63 %, and a
Nachtrag on the same site was created below the price shown. No database:
`stored` is the generated column's arithmetic (Decimal, half up).
"""
import random
import sys
from decimal import ROUND_HALF_UP, Decimal as D
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes.estimate_routes import AppendIn, PositionIn, check_total  # noqa: E402
from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402

JOB = "maler.innenanstrich"
QTY = next(q["key"] for q in E.survey(JOB)["form"] if q.get("is_quantity"))


def stored(ln):
    """quote_lines.net_amount, as Postgres computes it."""
    d = D(str(ln.get("discount_pct") or 0)).quantize(D("0.01"), ROUND_HALF_UP)
    return (D(str(ln["qty"])) * (1 + D(str(ln.get("waste_factor") or 0)))
            * D(str(ln["unit_price"])) * (1 - d / 100)).quantize(D("0.01"), ROUND_HALF_UP)


def lines(m2, job=JOB, qty=QTY):
    return [{**ln, "_pos": 0} for ln in E.estimate(job, {qty: m2}, country="AT")["lines"]
            if ln.get("line_role") != E.ROLE_MIN_CALLOUT]


def test_net_after_is_what_the_columns_add_up_to():
    rnd = random.Random(5)
    for _ in range(300):
        ls = [{"qty": rnd.randint(1, 200000) / 1000, "unit_price": rnd.randint(1, 9000) / 100,
               "waste_factor": rnd.choice([0, 0.1, 0.05]), "_pos": 0} for _ in range(rnd.randint(1, 6))]
        M.apply_nachlass(ls, [(rnd.randint(0, 10000) / 100, 0)])
        assert D(str(M.net_after(ls))) == sum(stored(ln) for ln in ls)


@pytest.mark.parametrize("m2", [17.77, 33.33, 83.4, 300])
def test_an_amount_off_stays_that_amount(m2):
    ls = lines(m2)
    before = sum(stored(ln) for ln in ls)
    M.apply_nachlass(ls, [(0, 50)])
    assert before - sum(stored(ln) for ln in ls) == D("50.00")
    assert all("_pos" not in ln for ln in ls)


def test_percentage_first_then_the_amount():
    ls = lines(33.33)
    M.apply_nachlass(ls, [(10, 0)])
    ten = sum(stored(ln) for ln in ls)
    both = lines(33.33)
    M.apply_nachlass(both, [(10, 20)])
    assert ten - sum(stored(ln) for ln in both) == D("20.00")


def test_only_the_position_s_own_lines():
    ls = lines(20) + [{**ln, "_pos": 1} for ln in lines(20)] + [
        {"qty": 1, "unit_price": 40, "line_role": E.ROLE_MIN_CALLOUT}]
    M.apply_nachlass(ls, [(0, 0), (10, 0)])
    n = len(ls) // 2
    assert not any(ln.get("discount_pct") for ln in ls[:n])
    assert all(ln["discount_pct"] == 10 for ln in ls[n:-1])
    assert "discount_pct" not in ls[-1]


def test_zero_total_and_another_price_are_refused():
    body = AppendIn(positions=[PositionIn(job_key=JOB, discount_pct=100)], expected_net=0)
    ls = lines(20)
    M.apply_nachlass(ls, [(100, 0)])
    with pytest.raises(HTTPException) as e:
        check_total(body, ls)
    assert e.value.status_code == 422
    ls = lines(20)
    M.apply_nachlass(ls, [(10, 0)])
    with pytest.raises(HTTPException) as e:
        check_total(AppendIn(positions=body.positions, expected_net=M.net_after(ls) + 0.01), ls)
    assert e.value.status_code == 409 and e.value.detail["code"] == "price_changed"
    check_total(AppendIn(positions=body.positions, expected_net=M.net_after(ls)), ls)


def test_an_amount_reads_as_an_amount_on_the_documents():
    from services.invoice_pdf import _position
    from services.quote_model import bottom_discounts, discount_eur
    ls = lines(83.4)
    M.apply_nachlass(ls, [(0, 50)])
    off = [discount_eur(ln, ls) for ln in ls]
    assert all(off) and sum(off) == D("50.00")
    # One "Rabatt −50,00 €" under the table, not a note on every position.
    assert "Rabatt" not in _position(ls[0], ls)
    assert bottom_discounts(ls)["off"] == D("50.00")
    for pct in (7.5, 10, 12.25):
        ls = lines(83.4)
        M.apply_nachlass(ls, [(pct, 0)])
        assert [discount_eur(ln, ls) for ln in ls] == [None] * len(ls)
    assert discount_eur({"qty": 1, "unit_price": 40}) is None
