"""What the customer link shows for an invoice: payable or not, and how to pay.

Runs under pytest and as a script.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories.quotes import portal_invoice  # noqa: E402

SNAP = {"bank_iban": "AT611904300234573201", "bank_bic": "BKAUATWW",
        "bank_account_holder": "Muster Installationen", "business_name": "Muster GmbH"}


def _row(**kw):
    r = {"id": "00000000-0000-0000-0000-000000000001", "invoice_number": "RG-2026-0001",
         "type": "standard", "status": "issued", "payment_state": "unpaid",
         "issue_date": date(2026, 1, 1), "due_date": date(2026, 1, 15),
         "gross_total": 1200, "paid_total": 0, "outstanding": 1200,
         "cancelled_by_storno_id": None, "pro_snapshot": SNAP}
    r.update(kw)
    return r


def test_open_invoice_carries_account_and_qr():
    r = portal_invoice(_row())
    assert r["payable"] and not r["cancelled"]
    assert r["payment"]["iban"] == SNAP["bank_iban"]
    assert r["payment"]["account_holder"] == "Muster Installationen"
    assert r["payment"]["reference"] == "RG-2026-0001"
    assert r["payment"]["qr"].startswith("data:image/png;base64,")
    assert "pro_snapshot" not in r


def test_partly_paid_invoice_asks_for_the_rest():
    r = portal_invoice(_row(paid_total=200, outstanding=1000, payment_state="partial"))
    assert r["payment"]["amount"] == 1000


def test_cancelled_invoice_and_storno_are_not_payable():
    c = portal_invoice(_row(cancelled_by_storno_id="x"))
    s = portal_invoice(_row(type="storno", gross_total=-1200, outstanding=-1200))
    for r in (c, s):
        assert not r["payable"] and r["payment"] is None
    assert c["cancelled"]


def test_paid_invoice_has_no_payment_box():
    r = portal_invoice(_row(outstanding=0, paid_total=1200, payment_state="paid"))
    assert not r["payable"] and r["payment"] is None


def test_invalid_iban_gives_account_but_no_qr():
    r = portal_invoice(_row(pro_snapshot={**SNAP, "bank_iban": "AT000000000000000000"}))
    assert r["payment"]["iban"] and r["payment"]["qr"] is None


def test_snapshot_as_json_text():
    import json
    r = portal_invoice(_row(pro_snapshot=json.dumps(SNAP)))
    assert r["payment"]["iban"] == SNAP["bank_iban"]


NOW = {"bank_iban": "DE89370400440532013000", "bank_bic": "COBADEFFXXX",
       "bank_account_holder": "Dieter Elektro", "bank_name": "Commerzbank",
       "business_name": "Dieter Elektro e.K."}


def test_invoice_issued_without_iban_offers_the_account_on_file_now():
    # Issued before the pro entered an IBAN: the PDF stays as issued, but the
    # customer's page must still say where to pay.
    r = portal_invoice(_row(pro_snapshot={"business_name": "Dieter Elektro e.K."}),
                       current_bank=NOW)
    assert r["payment"]["iban"] == NOW["bank_iban"]
    assert r["payment"]["account_holder"] == "Dieter Elektro"
    assert r["payment"]["from_profile"] is True
    assert r["payment"]["qr"].startswith("data:image/png;base64,")


def test_iban_frozen_at_issue_is_never_replaced():
    r = portal_invoice(_row(), current_bank=NOW)
    assert r["payment"]["iban"] == SNAP["bank_iban"]
    assert r["payment"]["from_profile"] is False


def test_no_account_anywhere_still_no_payment_box():
    r = portal_invoice(_row(pro_snapshot={}), current_bank={"bank_iban": "  "})
    assert r["payable"] and r["payment"] is None


def test_paid_or_cancelled_invoice_gets_no_account_from_profile():
    paid = portal_invoice(_row(pro_snapshot={}, outstanding=0, payment_state="paid"),
                          current_bank=NOW)
    gone = portal_invoice(_row(pro_snapshot={}, cancelled_by_storno_id="x"),
                          current_bank=NOW)
    assert paid["payment"] is None and gone["payment"] is None


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("  FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
