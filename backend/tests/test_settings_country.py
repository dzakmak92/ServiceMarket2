"""The business country sets the tax country (settings), and a bank account,
BIC or UID that cannot be right is refused instead of saved."""
import asyncio
from decimal import Decimal

import pytest
from pydantic import ValidationError

from routes import profile_routes as pr
from services import tax_rules


@pytest.mark.parametrize("treatment,given,country,rate", [
    ("standard", Decimal("20"), "DE", 19), ("standard", Decimal("19"), "AT", 20),
    ("reduced", 10, "DE", 7), ("reduced_alt", 13, "DE", 7), ("reduced", 7, "AT", 10),
    ("standard", 20, "AT", 20), ("reduced_alt", 13, "AT", 13), ("standard", 19, "DE", 19),
    ("standard", None, "DE", 19), ("kleinunternehmer", 20, "DE", 0), ("zero", 0, "AT", 0),
    ("standard", 0, "DE", 0), ("standard", 5, "AT", 5), ("standard", 20, None, 20)])
def test_a_line_takes_the_rate_of_its_invoices_country(treatment, given, country, rate):
    assert float(tax_rules.line_rate(treatment, given, country)) == rate


class FakePg:
    def __init__(self, country="AT", region="AT-9"):
        self.row = {"invoice_country": country, "holiday_region": region}
        self.sql, self.args = "", ()

    async def fetchrow(self, sql, *args):
        return self.row

    async def execute(self, sql, *args):
        self.sql, self.args = sql, args


def _patch(monkeypatch, body, **row):
    fake, retaxed = FakePg(**row), []

    async def pid(user):
        return "p1"

    async def payload(pro_id):
        return {}

    async def retax(pro_id):
        retaxed.append(pro_id)

    from repositories import quotes
    monkeypatch.setattr(pr, "pg", fake)
    monkeypatch.setattr(pr, "require_pro_id", pid)
    monkeypatch.setattr(pr, "_payload", payload)
    monkeypatch.setattr(pr.widget_cache, "invalidate_pro", lambda p: None)
    monkeypatch.setattr(quotes, "retax_drafts", retax)
    asyncio.run(pr.patch_pro_profile(pr.ProfilePatch(**body), user={"id": "u"}))
    cols = [c.split(" = ")[0].strip() for c in fake.sql.split(" set ")[1].split(",") if "$" in c]
    return dict(zip(cols, fake.args[1:])), fake.sql, retaxed


@pytest.mark.parametrize("old,new", [("AT", "DE"), ("DE", "AT")])
def test_the_tax_country_follows_the_business_country(monkeypatch, old, new):
    data, sql, retaxed = _patch(monkeypatch, {"business_country": new}, country=old,
                                region=f"{old}-BY" if old == "DE" else "AT-9")
    assert data == {"business_country": new, "invoice_country": new}
    assert retaxed == ["p1"] and "holiday_region = null" in sql


def test_another_country_leaves_the_tax_country(monkeypatch):
    data, sql, retaxed = _patch(monkeypatch, {"business_country": "CH"})
    assert data == {"business_country": "CH"} and not retaxed and "holiday_region" not in sql


def test_an_unchanged_country_retaxes_nothing(monkeypatch):
    _, sql, retaxed = _patch(monkeypatch, {"business_country": "AT"})
    assert not retaxed and "holiday_region" not in sql


@pytest.mark.parametrize("field,bad", [
    ("bank_iban", "AT00 1234 5678 9012 3456"), ("bank_bic", "ABC"), ("bank_bic", "12345678"),
    ("vat_id", "ATU123"), ("vat_id", "U123"), ("vat_id", "DE12345678")])
def test_wrong_bank_and_tax_numbers_are_refused(field, bad):
    with pytest.raises(ValidationError) as e:
        pr.ProfilePatch(**{field: bad})
    assert e.value.errors()[0]["loc"] == (field,)


@pytest.mark.parametrize("field,given,kept", [
    ("bank_iban", "at61 1904 3002 3457  3201", "AT61 1904 3002 3457 3201"), ("bank_iban", "", ""),
    ("bank_bic", "bkau atww", "BKAUATWW"), ("bank_bic", "", ""),
    ("vat_id", "atu 12345678", "ATU12345678"), ("vat_id", "FR12345678901", "FR12345678901")])
def test_right_ones_are_kept(field, given, kept):
    assert getattr(pr.ProfilePatch(**{field: given}), field) == kept
