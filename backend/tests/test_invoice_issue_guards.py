"""Issue guards without a database: a job billed twice, a draft that follows
the pro's tax status, and the bank warning.

The connection is a fake that answers the few queries these helpers send.
The real thing runs end to end in test_issue_guards_db.py. Runs under pytest
and as a script.
"""
import asyncio
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import invoices  # noqa: E402

JOB = "00000000-0000-0000-0000-00000000000a"
INV = "00000000-0000-0000-0000-00000000000b"
PRO = "00000000-0000-0000-0000-00000000000c"
EXISTING = {"id": "00000000-0000-0000-0000-00000000000d", "invoice_number": "RG-2026-0002",
            "issue_date": date(2026, 12, 1), "gross_total": Decimal("177.91")}


class FakeCon:
    """Answers by the table a query reads; records what it writes."""

    def __init__(self, *, pro=None, existing=None, lines=()):
        self.pro = pro or {"invoice_country": "AT", "is_kleinunternehmer": False}
        self.existing = existing
        self.lines = list(lines)
        self.executed: list[tuple[str, tuple]] = []

    async def fetchrow(self, sql, *args):
        if "from pro_profiles" in sql:
            return self.pro
        if "from customers" in sql:
            return {"country": "AT", "type": "private", "vat_id": None,
                    "vat_id_validated_at": None, "is_bauleister": False}
        if "from invoices" in sql:
            return self.existing
        raise AssertionError(sql)

    async def fetch(self, sql, *args):
        assert "from invoice_lines" in sql, sql
        return self.lines

    async def execute(self, sql, *args):
        self.executed.append((sql, args))


def _inv(**kw):
    r = {"id": INV, "job_id": JOB, "type": "standard", "status": "draft",
         "customer_id": "00000000-0000-0000-0000-00000000000e",
         "invoice_country": "AT", "is_kleinunternehmer": False}
    r.update(kw)
    return r


def _line(**kw):
    r = {"id": "l1", "invoice_id": INV, "position": 1, "kind": "labor",
         "description": "Prüfung", "qty": 1, "unit": "Stk", "unit_price": Decimal("149.50"),
         "discount_pct": 0, "tax_treatment": "standard", "vat_rate": Decimal("20"),
         "source_quote_line_id": None, "source_change_order_id": None,
         "net_amount": Decimal("149.50"), "vat_amount": Decimal("29.90")}
    r.update(kw)
    return r


def run(coro):
    return asyncio.run(coro)


# ── jrn-01: the same job invoiced twice ─────────────────────────────────
def test_second_standard_invoice_on_an_invoiced_job_is_caught():
    con = FakeCon(existing=EXISTING)
    found = run(invoices._already_invoiced(con, _inv(), [_line()]))
    assert found["invoice_number"] == "RG-2026-0002"


def test_nothing_to_catch_without_a_live_invoice():
    con = FakeCon(existing=None)
    assert run(invoices._already_invoiced(con, _inv(), [_line()])) is None


def test_a_nachtrag_only_invoice_needs_no_confirmation():
    # Extras approved after the final invoice are billed on their own; the
    # Nachtrag check in issue() already stops them being billed twice.
    con = FakeCon(existing=EXISTING)
    lines = [_line(source_change_order_id="co-1"), _line(source_change_order_id="co-2")]
    assert run(invoices._already_invoiced(con, _inv(), lines)) is None
    # One hand-typed line beside them and it is a second invoice again.
    assert run(invoices._already_invoiced(con, _inv(), lines + [_line()])) is not None


def test_abschlag_schluss_and_jobless_invoices_are_not_this_guards_business():
    con = FakeCon(existing=EXISTING)
    for inv in (_inv(type="abschlag"), _inv(type="schluss"), _inv(job_id=None)):
        assert run(invoices._already_invoiced(con, inv, [_line()])) is None


def test_refusal_names_the_existing_invoice_in_german():
    e = invoices.AlreadyInvoiced(EXISTING)
    assert "RG-2026-0002" in str(e) and "01.12.2026" in str(e) and "177,91 €" in str(e)
    assert "bestätigen Sie" in str(e)
    d = e.detail()
    assert d["code"] == "job_already_invoiced"
    assert d["invoice_number"] == "RG-2026-0002" and d["invoice_id"] == EXISTING["id"]
    assert d["gross_total"] == "177.91" and d["issue_date"] == "2026-12-01"
    # A ValueError still, so any caller that only knows ValueError refuses too.
    assert isinstance(e, ValueError)


# ── inv-02: a draft follows the pro's current tax status ────────────────
def test_draft_follows_a_switch_to_kleinunternehmer():
    con = FakeCon(pro={"invoice_country": "AT", "is_kleinunternehmer": True},
                  lines=[_line()])
    assert run(invoices._follow_profile(con, PRO, _inv())) is True
    header = [a for s, a in con.executed if s.startswith("update invoices")]
    assert header == [(INV, "AT", True)]
    inserted = [s for s, a in con.executed if s.startswith("insert into invoice_lines")]
    assert len(inserted) == 1
    sql, args = [(s, a) for s, a in con.executed if s.startswith("insert into invoice_lines")][0]
    cols = sql.split("(", 1)[1].split(")", 1)[0].split(", ")
    line = dict(zip(cols, args))
    assert line["tax_treatment"] == "kleinunternehmer" and line["vat_rate"] == 0
    assert line["unit_price"] == Decimal("149.50") and line["description"] == "Prüfung"


def test_draft_follows_a_switch_back_to_vat():
    con = FakeCon(pro={"invoice_country": "AT", "is_kleinunternehmer": False},
                  lines=[_line(tax_treatment="kleinunternehmer", vat_rate=Decimal("0"))])
    assert run(invoices._follow_profile(con, PRO, _inv(is_kleinunternehmer=True))) is True
    sql, args = [(s, a) for s, a in con.executed if s.startswith("insert into invoice_lines")][0]
    line = dict(zip(sql.split("(", 1)[1].split(")", 1)[0].split(", "), args))
    assert line["tax_treatment"] == "standard" and line["vat_rate"] == 20


def test_a_draft_that_matches_is_left_alone():
    con = FakeCon(lines=[_line()])
    assert run(invoices._follow_profile(con, PRO, _inv())) is False
    assert con.executed == []


def test_issued_invoices_and_stornos_never_follow():
    con = FakeCon(pro={"invoice_country": "AT", "is_kleinunternehmer": True}, lines=[_line()])
    assert run(invoices._follow_profile(con, PRO, _inv(status="issued"))) is False
    assert run(invoices._follow_profile(con, PRO, _inv(type="storno"))) is False
    assert con.executed == []


# ── inv-01: the bank warning text ───────────────────────────────────────
def test_bank_warning_says_what_happens():
    de, en = invoices.BANK_WARNING
    assert "IBAN" in de and "QR-Code" in de and "überweisen" in de
    assert "IBAN" in en


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("  FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
