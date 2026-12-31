"""The BMD and RZL import files against the vendors' published descriptions.

No database: services/fibu_at.py, bmd.py and rzl.py are pure. The expected
RZL lines are the manual's own examples (sources in the services), the BMD
sign rules are the ones of BMD's PR08 description. A real import into either
program is not something this can run.
"""
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import bmd, rzl  # noqa: E402
from services import fibu_at as f  # noqa: E402

REVENUE = {"standard": "4120", "reduced": "4100", "reduced_alt": "4011",
           "reverse_charge_13b": "4106", "kleinunternehmer": "4105", "export": "4101",
           "intra_eu": "4155"}


def _s(**kw):
    return f.normalise({"revenue": REVENUE, "bank": "2800", "cash": "2700",
                        "expense": {"Material": "5100", "Fahrzeug": "7270"}, **kw})


BMD, PR08, RZL = _s(), _s(layout="pr08"), _s(system="rzl")


def _rate(t, r, net, vat):
    return {"treatment": t, "vat_rate": D(r), "net": D(net), "vat": D(vat)}


def _inv(**kw):
    return {"id": "1", "invoice_number": "RG-2026-0001", "type": "standard",
            "issue_date": date(2026, 1, 15), "invoice_country": "AT", "account": 20100,
            "payment_terms_days": 14, "customer": "Müller Bau GmbH", "customer_vat_id": None,
            "storno_of_number": None, "rates": [_rate("standard", "20", "10000", "2000")], **kw}


def _bmd(data):
    text = data.decode("cp1252")
    assert text.endswith("\r\n") and not text.startswith("\ufeff")
    head, *rows = text[:-2].split("\r\n")
    cols = head.split(";")
    assert all(len(r.split(";")) == len(cols) for r in rows)
    return [dict(zip(cols, r.split(";"))) for r in rows]


def _rzl(data):
    text = data.decode("cp1252")
    assert text.endswith("\r\n")
    rows = [r.split(";") for r in text[:-2].split("\r\n")]
    assert all(len(r) == rzl.BOOKING_FIELDS for r in rows)
    return rows


def _inv_file(fmt, s, *invs):
    return fmt.invoices(f.invoice_bookings(invs, s), s)


# ── BMD ─────────────────────────────────────────────────────────────────

def test_bmd_invoice_customer_leads_gross_in_debit_vat_negative():
    r, = _bmd(_inv_file(bmd, BMD, _inv()))
    assert r == {
        "satzart": "0", "konto": "20100", "gkonto": "4120", "belegnr": "20260001",
        "belegdatum": "15.01.2026", "buchdatum": "15.01.2026", "buchsymbol": "AR",
        "buchcode": "1", "prozent": "20", "steuercode": "3", "betrag": "12000,00",
        "steuer": "-2000,00", "text": "RG-2026-0001 Mülle", "extbelegnr": "RG-2026-0001",
        "gegenbuchkz": "E", "verbuchkz": "A"}


def test_bmd_storno_flips_only_the_signs():
    st = _inv(type="storno", invoice_number="RG-2026-0002", storno_of_number="RG-2026-0001",
              rates=[_rate("standard", "20", "-10000", "-2000")])
    r, = _bmd(_inv_file(bmd, BMD, st))
    assert (r["konto"], r["buchcode"], r["betrag"], r["steuer"]) == \
        ("20100", "1", "-12000,00", "2000,00")


def test_bmd_two_rates_are_a_split_booking():
    """BMD joins consecutive lines with the same Konto, Belegnummer and date."""
    a, b = _bmd(_inv_file(bmd, BMD, _inv(rates=[_rate("standard", "20", "100", "20"),
                                                _rate("reduced", "10", "100", "10")])))
    assert all(a[k] == b[k] for k in ("konto", "belegnr", "belegdatum"))
    assert (a["gkonto"], b["gkonto"]) == ("4120", "4100")
    assert (a["prozent"], b["prozent"]) == ("20", "10")


def test_pr08_uses_bmds_own_headings_and_dates():
    data = _inv_file(bmd, PR08, _inv())
    assert data.split(b"\r\n")[0] == (
        b"satzart;konto;gkto;belegnr;belegdat;buchdat;symbol;bucod;mwst;steucod;betrag;"
        b"steuer;text;extbelegnr;zziel;kost;gegenbuchkz;verbuchkz")
    r, = _bmd(data)
    assert r["belegdat"] == "20260115" and r["zziel"] == "14" and r["kost"] == ""


def test_bmd_construction_reverse_charge_is_code_17_without_vat():
    r, = _bmd(_inv_file(bmd, BMD, _inv(rates=[_rate("reverse_charge_13b", "0", "500", "0")])))
    assert (r["steuercode"], r["prozent"], r["betrag"], r["steuer"]) == ("17", "0", "500,00", "0,00")


@pytest.mark.parametrize("t", ["kleinunternehmer", "intra_eu", "export", "zero"])
def test_bmd_codes_the_description_does_not_name_are_asked_for(t):
    s = _s(revenue={**REVENUE, "zero": "4050"})
    inv = _inv(rates=[_rate(t, "0", "500", "0")])
    with pytest.raises(f.SettingsMissing, match="BMD-Steuercode"):
        f.invoice_bookings([inv], s)
    r, = _bmd(_inv_file(bmd, {**s, "bmd_codes": {t: "0"}}, inv))
    assert r["steuercode"] == "0"


def test_bmd_payment_names_the_invoice_it_settles():
    p = {"invoice_id": "1", "invoice_number": "RG-2026-0001", "paid_on": date(2026, 2, 3),
         "gross": D("1200"), "method": "transfer", "account": 20100}
    r, = _bmd(bmd.payments(f.payment_bookings([p], PR08), PR08))
    assert (r["konto"], r["gkto"], r["bucod"], r["betrag"], r["kost"], r["symbol"]) == \
        ("20100", "2800", "2", "-1200,00", "20260001", "BK")
    refund, = _bmd(bmd.payments(f.payment_bookings(
        [{**p, "gross": D("-50"), "method": "cash"}], BMD), BMD))
    assert (refund["gkonto"], refund["buchcode"], refund["betrag"]) == ("2700", "2", "50,00")
    assert "kost" not in refund      # not documented for NTCS


def _exp(**kw):
    return {"id": "e", "expense_date": date(2026, 1, 27), "vendor": "Baumarkt",
            "category": "Material", "description": "", "gross_amount": D("1200"),
            "vat_amount": D("200"), "vat_rate": D("20.00"), "vat_deductible": True,
            "payment_method": "card", **kw}


def test_bmd_expenses_net_with_input_tax_and_gross_without():
    b = f.expense_bookings([_exp(), _exp(vat_deductible=False)], BMD, input_tax=True)
    a, n = _bmd(bmd.expenses(b, BMD))
    assert (a["konto"], a["gkonto"], a["buchcode"], a["betrag"], a["steuer"], a["steuercode"]) == \
        ("5100", "2800", "1", "1000,00", "200,00", "2")
    assert (n["betrag"], n["steuer"], n["steuercode"], n["prozent"]) == ("1200,00", "0,00", "0", "0")
    # BMD 5.5 has input tax under code 0.
    assert _bmd(bmd.expenses(b, PR08))[0]["steucod"] == "0"
    # A Kleinunternehmer reclaims nothing.
    k = f.expense_bookings([_exp()], BMD, input_tax=False)
    assert (k[0]["net"], k[0]["vat"]) == (D("1200"), D("0"))


# ── RZL: the manual's examples, line by line ────────────────────────────

def _num(row, *idx):
    return [row[i] for i in idx]


def test_rzl_example_1_invoice_with_counter_entry():
    a, b = _rzl(_inv_file(rzl, RZL, _inv(invoice_number="100", issue_date=date(2025, 1, 15),
                                         payment_terms_days=None)))
    assert ";".join(a[:23]) == \
        "20100;4120;100;15012025;;EUR;12000,00;0,00;0,00;;0,00;0,00;0;AR;100;1;20;2;0;1;;;"
    assert ";".join(b[:23]) == \
        "4120;20100;100;15012025;;EUR;0,00;10000,00;2000,00;;0,00;0,00;0;AR;100;1;20;2;0;1;;;"


def test_rzl_example_14b_split_with_two_rates():
    c, a, b = _rzl(_inv_file(rzl, RZL, _inv(rates=[
        _rate("standard", "20", "10000", "2000"), _rate("reduced", "10", "11818.18", "1181.82")])))
    assert _num(c, 0, 1, 6, 7, 16, 17, 18, 19) == ["20100", "0", "25000,00", "0,00", "0", "0", "0", "4"]
    assert _num(a, 0, 1, 7, 8, 16, 17, 19) == ["4120", "20100", "10000,00", "2000,00", "20", "2", "3"]
    assert _num(b, 0, 1, 7, 8, 16, 17, 19) == ["4100", "20100", "11818,18", "1181,82", "10", "2", "3"]


def test_rzl_example_6_construction_needs_the_customers_uid():
    inv = _inv(rates=[_rate("reverse_charge_13b", "0", "10000", "0")])
    with pytest.raises(f.NotExportable, match="RG-2026-0001"):
        _inv_file(rzl, RZL, inv)
    a, b = _rzl(_inv_file(rzl, RZL, {**inv, "customer_vat_id": "ATU 1234 5675"}))
    for r in (a, b):
        assert _num(r, 15, 16, 17, 18, 25) == ["1", "1", "2", "14", "ATU12345675"]


def test_rzl_example_11_storno_same_sides_negative_and_closes_the_original():
    st = _inv(type="storno", invoice_number="RG-2026-0002", storno_of_number="RG-2026-0001",
              rates=[_rate("standard", "20", "-10000", "-2000")])
    a, b = _rzl(_inv_file(rzl, RZL, st))
    assert _num(a, 6, 7, 8) == ["-12000,00", "0,00", "0,00"]
    assert _num(b, 6, 7, 8) == ["0,00", "-10000,00", "-2000,00"]
    assert a[2] == b[2] == "20260001"            # the open item of the cancelled invoice
    assert a[14] == "RG-2026-0002"


def test_rzl_example_18_kleinunternehmer_and_4_export():
    a, _ = _rzl(_inv_file(rzl, RZL, _inv(rates=[_rate("kleinunternehmer", "0", "1000", "0")])))
    assert _num(a, 16, 17, 18) == ["1", "2", "22"]
    a, _ = _rzl(_inv_file(rzl, RZL, _inv(rates=[_rate("export", "0", "1000", "0")])))
    assert _num(a, 16, 17, 18) == ["1", "2", "0"]


def test_rzl_eu_customers_need_the_choice_between_goods_and_services():
    inv = _inv(rates=[_rate("intra_eu", "0", "1000", "0")], customer_vat_id="DE123456788")
    with pytest.raises(f.SettingsMissing, match="RZL-USt-Schlüssel"):
        f.invoice_bookings([inv], RZL)
    a, _ = _rzl(_inv_file(rzl, _s(system="rzl", rzl_keys={"intra_eu": "3"}), inv))
    assert _num(a, 16, 17, 18, 25) == ["3", "2", "0", "DE123456788"]


def test_rzl_example_12_payment_and_19_expense():
    p = {"invoice_id": "1", "invoice_number": "123", "paid_on": date(2025, 1, 27),
         "gross": D("1800"), "method": "transfer", "account": 20000}
    a, b = _rzl(rzl.payments(f.payment_bookings([p], RZL), RZL))
    assert ";".join(a[:14]) == "2800;20000;;27012025;;EUR;1800,00;0,00;0,00;;0,00;0,00;0;BA"
    assert ";".join(b[:14]) == "20000;2800;123;27012025;;EUR;0,00;1800,00;0,00;;0,00;0,00;0;BA"
    assert a[15:20] == b[15:20] == ["1", "", "", "99", "1"]

    e = _exp(category="Fahrzeug", expense_date=date(2025, 1, 27))
    a, b = _rzl(rzl.expenses(f.expense_bookings([e], RZL, input_tax=True), RZL))
    assert ";".join(a[:14]) == "7270;2800;0;27012025;;EUR;1000,00;0,00;200,00;;0,00;0,00;0;BA"
    assert ";".join(b[:14]) == "2800;7270;0;27012025;;EUR;0,00;1200,00;0,00;;0,00;0,00;0;BA"
    assert a[15:20] == ["1", "20", "1", "", "1"]


def test_rzl_person_accounts():
    row = rzl.customers([{"account": 20001, "name": "Bau; Söhne", "address": "Weg 1",
                          "city": "Wien", "postal_code": "1010", "country": "AT",
                          "vat_id": "ATU12345675"}], RZL).decode("cp1252")
    assert row == "20001;5;;ATU12345675;;Bau, Söhne;Weg 1;Wien;;;;;A;1010;;;;;\r\n"
    assert len(row.split(";")) == rzl.CUSTOMER_FIELDS
    assert [f.rzl_kind(a) for a in (20000, 299999, 40000, 60000, 80000, 33000, 2000)] == \
        [5, 5, 6, 9, 10, None, None]


# ── both ────────────────────────────────────────────────────────────────

def test_free_text_cannot_break_the_line_or_start_a_formula():
    evil = '=HYPERLINK("http://x";"y")\r\n@SUM(A1)'
    out = f.text(evil, 60)
    assert not out.startswith(("=", "+", "-", "@", "'")) and ";" not in out and '"' not in out
    assert "\n" not in out and "\r" not in out
    row, = _bmd(bmd.customers([{"account": 20000, "name": evil, "country": "AT"}], BMD))
    assert row["Konto"] == "20000"
    _rzl(_inv_file(rzl, RZL, _inv(customer=evil)))
    _bmd(_inv_file(bmd, BMD, _inv(customer=evil)))


def test_every_missing_entry_is_named_at_once():
    with pytest.raises(f.SettingsMissing) as e:
        f.invoice_bookings([_inv(account=None, rates=[_rate("reduced", "10", "1", "0.1"),
                                                      _rate("zero", "0", "1", "0")])], f.normalise({}))
    assert len(e.value.missing) == 4 and "Sammelkonto" in str(e.value)
    with pytest.raises(f.SettingsMissing, match="Kassakonto"):
        f.expense_bookings([_exp(payment_method="cash")], f.normalise({}), input_tax=True)


def test_german_vat_is_refused_not_relabelled():
    with pytest.raises(f.NotExportable, match="RG-2026-0001"):
        f.invoice_bookings([_inv(invoice_country="DE")], BMD)


def test_numbers_for_numeric_fields():
    assert f.digits("RG-2026-0001", 9) == "20260001"
    assert f.digits("RG-2026-0012345", 9) == "260012345"
    assert f.digits("X", 9) == "1"
    assert f.rate(D("4.90")) == "4,9" and f.rate(D("20.00")) == "20" and f.rate(D("0")) == "0"


def test_settings_that_cannot_be_right_are_refused():
    assert f.problems(BMD) is None and f.problems(RZL) is None
    assert "Ziffern" in f.problems(_s(bank="28a"))
    assert "Ziffern" in f.problems(_s(bmd_codes={"zero": "123"}))
    assert "eigenes Erlöskonto" in f.problems(_s(revenue={"standard": "4000", "reduced": "4000"}))
    assert f.problems(_s(revenue={"export": "4000", "intra_eu": "4000"})) is None
    assert "Nummernkreis" in f.problems(_s(system="rzl", customer_start="30000"))
    assert "Nummernkreis" in f.problems(_s(collective="20005"))
    assert f.problems(_s(customer_start="20010", collective="20000")) is None
    assert "Unbekannt" in f.problems(_s(revenue={"x": "1"}))
    assert f.range_of(20000) == (20000, 29999) and f.range_of(230500) == (200000, 299999)
    with pytest.raises(f.NotExportable):
        f.check_rzl_accounts([200000000])
