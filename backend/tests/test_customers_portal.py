"""Customer data, de-duplication and portal rules that need no database.

Run with: python -m pytest -q backend/tests/test_customers_portal.py
"""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import eu_vat, phone, tax_rules  # noqa: E402


# ── Major #4: UID format per country ───────────────────────────────────
@pytest.mark.parametrize("vat_id,country", [
    ("ATU12345678", "AT"), ("atu 1234-5678", "AT"), ("DE123456789", "DE"),
    ("DE 123 456 789", "DE"), ("IT12345678901", "IT"), ("NL123456789B01", "NL"),
    ("EL123456789", "GR"), ("FRXX123456789", "FR"), ("", "AT"), (None, "DE"),
    # Outside the EU there is no UID in this sense: nothing to check.
    ("CHE-123.456.789", "CH"),
])
def test_vat_id_accepted(vat_id, country):
    assert eu_vat.problem(vat_id, country) is None


@pytest.mark.parametrize("vat_id,country,word", [
    ("ATU1234", "AT", "keine gültige"),
    ("AT12345678", "AT", "keine gültige"),     # the U is part of it
    ("DE12345678", "DE", "keine gültige"),     # eight digits, needs nine
    ("DE123456789", "AT", "nicht zum gewählten Land"),
    ("ATU12345678", "DE", "nicht zum gewählten Land"),
])
def test_vat_id_refused(vat_id, country, word):
    assert word in eu_vat.problem(vat_id, country)


def test_vat_id_normalised():
    assert eu_vat.normalise(" atu 1234.56-78 ") == "ATU12345678"


class _Resp:
    def __init__(self, status, data):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


def _fake_client(resp=None, exc=None):
    class C:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **k):
            if exc:
                raise exc
            return resp
    return C


def test_vies_valid(monkeypatch):
    monkeypatch.setattr(eu_vat.httpx, "AsyncClient", _fake_client(_Resp(200, {
        "valid": True, "name": "Muster GmbH", "address": "Hauptstr. 1\n1010 Wien",
        "requestDate": "2026-12-22", "userError": "VALID"})))
    r = asyncio.run(eu_vat.vies_check("ATU12345678"))
    assert r["status"] == "valid" and r["name"] == "Muster GmbH"


def test_vies_register_down_is_not_invalid(monkeypatch):
    monkeypatch.setattr(eu_vat.httpx, "AsyncClient", _fake_client(_Resp(200, {
        "valid": False, "userError": "MS_UNAVAILABLE"})))
    assert asyncio.run(eu_vat.vies_check("DE123456789"))["status"] == "unavailable"


def test_vies_offline_is_unavailable(monkeypatch):
    monkeypatch.setattr(eu_vat.httpx, "AsyncClient", _fake_client(exc=OSError("down")))
    assert asyncio.run(eu_vat.vies_check("ATU12345678"))["status"] == "unavailable"


def test_vies_invalid(monkeypatch):
    monkeypatch.setattr(eu_vat.httpx, "AsyncClient", _fake_client(_Resp(200, {
        "valid": False, "name": "---", "userError": "INVALID"})))
    r = asyncio.run(eu_vat.vies_check("ATU12345678"))
    assert r["status"] == "invalid" and r["name"] is None


# ── Major #42 / #43: phone numbers compared as dialled from abroad ─────
@pytest.mark.parametrize("raw,country,want", [
    ("0151 2345678", "DE", "491512345678"),     # German mobile stays German
    ("0664 1112233", "AT", "436641112233"),
    ("+49 151 2345678", "AT", "491512345678"),  # explicit code wins
    ("0049 151 2345678", "AT", "491512345678"),  # 00 is international
    ("(0)664/111 22 33", "AT", "436641112233"),
    ("+43 (0) 664 111 22 33", "DE", "436641112233"),  # letterhead style
    ("+49 (0)151 2345678", "AT", "491512345678"),
    ("06 1234 5678", "IT", "390612345678"),     # Italy keeps its 0
    ("612 345 678", "ES", "34612345678"),        # no trunk prefix
    ("4366412345678", "AT", "4366412345678"),   # typed without the +
    ("123", "AT", None),
    ("", "AT", None),
])
def test_e164(raw, country, want):
    assert phone.e164_digits(raw, country) == want


def test_same_last_digits_are_not_the_same_number():
    a = phone.e164_digits("0316 1112233", "AT")
    b = phone.e164_digits("089 1112233", "DE")
    assert a[-7:] == b[-7:] and a != b


# ── Major #3: a draft re-taxed for its new customer ────────────────────
def test_carried_line_drops_context_treatment_and_forced_zero():
    line = {"description": "x", "tax_treatment": "intra_eu", "vat_rate": 0}
    out = tax_rules.carried_line(line)
    assert "tax_treatment" not in out and "vat_rate" not in out
    ctx = tax_rules.TaxContext(supplier_country="AT", customer_country="AT")
    assert tax_rules.resolve_treatment(ctx, requested=out.get("tax_treatment")) == "standard"


def test_carried_line_keeps_explicit_reduced_rate():
    out = tax_rules.carried_line({"tax_treatment": "reduced", "vat_rate": 10})
    assert out["tax_treatment"] == "reduced" and out["vat_rate"] == 10


def test_resolve_carried_never_refuses():
    # A Bauleistung line moved to a private customer cannot stay §13b; the
    # draft is re-resolved rather than the customer change being blocked.
    ctx = tax_rules.TaxContext(supplier_country="AT", customer_country="AT")
    out = tax_rules.resolve_carried(ctx, tax_rules.carried_line(
        {"tax_treatment": "reverse_charge_13b", "vat_rate": 0}))
    assert "tax_treatment" not in out
    assert tax_rules.resolve_treatment(ctx, requested=out.get("tax_treatment")) == "standard"


# ── Major #4: a UID stored before the check must not block other edits ──
def test_unchanged_legacy_uid_does_not_block_an_edit():
    from fastapi import HTTPException
    from routes.customer_routes import _check_vat
    cur = {"vat_id": "ATU 1234", "country": "AT"}
    data = {"phone": "0664 1", "vat_id": "ATU 1234", "country": "AT"}
    _check_vat(data, cur)                       # the whole edit form, UID untouched
    assert "vat_id" not in data
    _check_vat({"phone": "0664 2"}, cur)        # a phone-only PATCH
    with pytest.raises(HTTPException):
        _check_vat({"vat_id": "ATU 12345"}, cur)  # touching it is checked
    with pytest.raises(HTTPException):
        _check_vat({"country": "DE"}, {"vat_id": "ATU12345678", "country": "AT"})
    created = {"vat_id": "atu 1234 5678", "country": "AT"}
    _check_vat(created)                         # a new record is always checked
    assert created["vat_id"] == "ATU12345678"
