"""The DATEV EXTF Buchungsstapel, checked against the documented layout.

No database: services/datev.py is pure. Runs under pytest and as a script.

What is checked is the structure DATEV documents for format 700 / category
21 / version 13 — header field count and positions, the column list,
encoding, decimal comma, Belegdatum as DDMM, a positive Umsatz with the
Soll/Haben flag carrying the sign — and the bookings themselves: one per
invoice and tax class, Storno as the mirror booking, a Schlussrechnung net of
its Abschläge. A real import into DATEV is not something this can run.
"""
import sys
from datetime import date, datetime
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import datev  # noqa: E402

DE = datev.normalise_settings({"skr": "03", "berater": 29098, "mandant": 55003})


def _inv(**kw):
    inv = {"invoice_number": "RG-2026-0001", "type": "standard",
           "issue_date": date(2026, 3, 5), "service_date_start": date(2026, 3, 2),
           "due_date": date(2026, 3, 19), "invoice_country": "DE",
           "discount_pct": D("0"), "prior_payments_gross": D("0"),
           "customer": "Müller Bau GmbH",
           "lines": [
               {"tax_treatment": "standard", "vat_rate": D("19"),
                "net_amount": D("1000.00"), "vat_amount": D("190.00")},
               {"tax_treatment": "reduced", "vat_rate": D("7"),
                "net_amount": D("100.00"), "vat_amount": D("7.00")}]}
    inv.update(kw)
    return inv


def _parse(data: bytes):
    text = data.decode("cp1252")
    assert not text.startswith("\ufeff") and not data.startswith(b"\xef\xbb\xbf")
    assert "\r\n" in text
    rows = [r.split(";") for r in text.split("\r\n") if r]
    return rows


def _file(invoices, settings=DE):
    rows = datev.bookings(invoices, settings)
    return datev.render(rows, settings=settings, start=date(2026, 1, 1),
                        end=date(2026, 12, 31), label="Rechnungsausgang 2026",
                        created=datetime(2026, 12, 22, 10, 30, 0, 123000))


def test_header_follows_the_extf_layout():
    rows = _parse(_file([_inv()]))
    h = rows[0]
    assert len(h) == datev.HEADER_FIELDS == 31
    assert h[0] == '"EXTF"' and h[1] == "700" and h[2] == "21"
    assert h[3] == '"Buchungsstapel"' and h[4] == "13"
    assert h[5] == "20261222103000123"           # erzeugt am, with milliseconds
    assert h[10] == "29098" and h[11] == "55003"  # Berater, Mandant
    assert h[12] == "20260101" and h[13] == "4"   # WJ-Beginn, Sachkontenlänge
    assert h[14] == "20260101" and h[15] == "20261231"
    assert h[20] == "0"                           # not festgeschrieben
    assert h[21] == '"EUR"' and h[26] == '"03"'


def test_sachkontenlaenge_follows_the_debtor_account():
    # Personal accounts are one digit longer than G/L accounts; a six-digit
    # debtor under a header saying 4 is not importable.
    s = datev.normalise_settings({"skr": "03", "debitor": "100000"})
    assert datev.account_length(s) == 5
    rows = _parse(_file([_inv()], settings=s))
    assert rows[0][13] == "5"
    assert rows[2][6] == "100000" and rows[2][7] == "84000"   # SKR03 8400, extended
    assert datev.account_length(DE) == 4


def test_column_line_and_every_row_have_the_same_width():
    rows = _parse(_file([_inv()]))
    assert rows[1][0] == "Umsatz (ohne Soll/Haben-Kz)"
    assert rows[1][6] == "Konto" and rows[1][7] == "Gegenkonto (ohne BU-Schlüssel)"
    assert rows[1][8] == "BU-Schlüssel" and rows[1][9] == "Belegdatum"
    assert rows[1][10] == "Belegfeld 1" and rows[1][13] == "Buchungstext"
    assert rows[1][datev.COL["Leistungsdatum"]] == "Leistungsdatum"
    assert len(rows[1]) == len(datev.COLUMNS) == 125
    assert all(len(r) == len(datev.COLUMNS) for r in rows[1:])


def test_one_booking_per_rate_with_skr03_automatic_accounts():
    rows = _parse(_file([_inv()]))[2:]
    assert len(rows) == 2
    a, b = rows
    assert a[0] == "1190,00" and a[1] == '"S"' and a[2] == '"EUR"'
    assert a[6] == "10000" and a[7] == "8400" and a[8] == ""
    assert a[9] == "0503" and a[10] == '"RG-2026-0001"'
    assert a[13] == '"Rechnung Müller Bau GmbH"'
    assert a[datev.COL["Leistungsdatum"]] == "02032026"
    assert a[datev.COL["Fälligkeit"]] == "19032026"
    assert b[0] == "107,00" and b[7] == "8300"


def test_skr04_uses_its_own_accounts():
    s = datev.normalise_settings({"skr": "04"})
    rows = datev.bookings([_inv()], s)
    assert [r["Gegenkonto (ohne BU-Schlüssel)"] for r in rows] == ["4400", "4300"]


def test_storno_is_the_mirror_booking():
    st = _inv(invoice_number="RG-2026-0002", type="storno", storno_of_number="RG-2026-0001",
              lines=[{"tax_treatment": "standard", "vat_rate": D("19"),
                      "net_amount": D("-1000.00"), "vat_amount": D("-190.00")}])
    row = datev.bookings([st], DE)[0]
    assert row["Umsatz (ohne Soll/Haben-Kz)"] == "1190,00"
    assert row["Soll/Haben-Kennzeichen"] == "H"
    assert row["Buchungstext"].startswith("Storno zu RG-2026-0001")


def test_schluss_is_booked_net_of_its_abschlaege():
    schluss = _inv(type="schluss", prior_payments_gross=D("595.00"),
                   prior_abschlaege=[{"invoice_number": "RG-2026-0001", "gross": "595.00",
                                      "rates": [{"vat_rate": "19", "net": "500.00",
                                                 "vat": "95.00"}]}])
    amounts = datev.invoice_amounts(schluss)
    assert amounts == {"DE:standard": D("595.00"), "DE:reduced": D("107.00")}


def test_storno_of_a_schluss_gives_the_abschlaege_back():
    # The Storno mirrors every line of the Schluss; the Abschläge it had
    # deducted stay valid and paid. Schluss + Storno must net to zero.
    abschl = [{"invoice_number": "RG-2026-0001", "gross": "595.00",
               "rates": [{"vat_rate": "19", "net": "500.00", "vat": "95.00"}]}]
    schluss = _inv(type="schluss", prior_payments_gross=D("595.00"), prior_abschlaege=abschl)
    st = _inv(type="storno", storno_of_number="RG-2026-0002", storno_of_type="schluss",
              storno_of_prior_gross=D("595.00"), storno_of_prior_abschlaege=abschl,
              lines=[{"tax_treatment": "standard", "vat_rate": D("19"),
                      "net_amount": D("-1000.00"), "vat_amount": D("-190.00")},
                     {"tax_treatment": "reduced", "vat_rate": D("7"),
                      "net_amount": D("-100.00"), "vat_amount": D("-7.00")}])
    a, b = datev.invoice_amounts(schluss), datev.invoice_amounts(st)
    assert b == {"DE:standard": D("-595.00"), "DE:reduced": D("-107.00")}
    assert all(a[k] + b[k] == 0 for k in a)
    # Legacy lump, no per-rate split: still nets to zero overall.
    legacy = datev.invoice_amounts({**st, "storno_of_prior_abschlaege": []})
    assert sum(legacy.values()) == -(sum(datev.invoice_amounts(
        {**schluss, "prior_abschlaege": []}).values()))
    # A Storno of a plain invoice is untouched by any of this.
    plain = datev.invoice_amounts({**st, "storno_of_type": "standard"})
    assert sum(plain.values()) == D("-1297.00")


def test_older_storno_uses_the_originals_discount():
    # Before 2026-12-22 a Storno did not copy discount_pct; its lines must be
    # read with the original's 10 % or it books more than the invoice did.
    inv = _inv(discount_pct=D("10"))
    st = _inv(type="storno", discount_pct=D("0"), storno_of_discount_pct=D("10"),
              lines=[{**l, "net_amount": -l["net_amount"], "vat_amount": -l["vat_amount"]}
                     for l in _inv()["lines"]])
    a, b = datev.invoice_amounts(inv), datev.invoice_amounts(st)
    assert all(a[k] + b[k] == 0 for k in a)


def test_legacy_schluss_without_split_spreads_the_lump():
    schluss = _inv(type="schluss", prior_payments_gross=D("297.00"), prior_abschlaege=[])
    amounts = datev.invoice_amounts(schluss)
    assert sum(amounts.values()) == D("1297.00") - D("297.00")


def test_document_discount_applies_per_line_like_issue():
    amounts = datev.invoice_amounts(_inv(discount_pct=D("10")))
    assert amounts == {"DE:standard": D("1071.00"), "DE:reduced": D("96.30")}


def test_austrian_invoices_need_accounts_from_the_accountant():
    at = _inv(invoice_country="AT", lines=[
        {"tax_treatment": "standard", "vat_rate": D("20"),
         "net_amount": D("100.00"), "vat_amount": D("20.00")}])
    try:
        datev.bookings([at], DE)
        raise AssertionError("an AT booking without an account must be refused")
    except datev.MissingAccounts as exc:
        assert exc.classes == ["AT:standard"]
        assert "Erlöse 20 % USt" in str(exc)
    s = datev.normalise_settings({"accounts": {"AT:standard": "4000"}})
    assert datev.bookings([at], s)[0]["Gegenkonto (ohne BU-Schlüssel)"] == "4000"


def test_text_survives_windows_1252():
    inv = _inv(customer='Kovačević "Bau"', invoice_number="RG 2026/0003_x")
    data = _file([inv])
    row = _parse(data)[2]
    assert row[13] == '"Rechnung Kovacevic ""Bau"""'
    assert row[10] == '"RG2026/0003x"'          # Belegfeld 1: DATEV's character set


def test_zero_amount_classes_are_left_out():
    inv = _inv(lines=[{"tax_treatment": "standard", "vat_rate": D("19"),
                       "net_amount": D("0"), "vat_amount": D("0")}])
    assert datev.bookings([inv], DE) == []


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("  FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
