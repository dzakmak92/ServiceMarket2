"""Bookkeeping safety without a database (W3-BOOKS): period arithmetic, the
German lock sentence, the accountant ZIP's layout and CSV rules, the route
classification for the plan gate, and the migration's shape.

The database half (triggers, every write path, totals against the tax
screens, cross-tenant) is tests/test_books_safety_db.py.
"""
from __future__ import annotations

import asyncio
import csv
import io
import re
import sys
import time
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from repositories import books  # noqa: E402
from services import accountant_export as ax  # noqa: E402
from services import plans  # noqa: E402
from services import storage  # noqa: E402

MIGRATION = ROOT / "backend" / "db" / "migrations" / "108_books_safety.sql"


# ── periods ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind,year,n,start,end,label", [
    ("month", 2026, 1, date(2026, 1, 1), date(2026, 2, 1), "01/2026"),
    ("month", 2026, 12, date(2026, 12, 1), date(2027, 1, 1), "12/2026"),
    ("quarter", 2026, 1, date(2026, 1, 1), date(2026, 4, 1), "Q1/2026"),
    ("quarter", 2026, 4, date(2026, 10, 1), date(2027, 1, 1), "Q4/2026"),
])
def test_bounds_and_labels(kind, year, n, start, end, label):
    assert books.bounds(kind, year, n) == (start, end)
    assert books.label(kind, start) == label


@pytest.mark.parametrize("kind,n", [("month", 0), ("month", 13), ("quarter", 5), ("year", 1)])
def test_bounds_refuse_nonsense(kind, n):
    with pytest.raises(ValueError):
        books.bounds(kind, 2026, n)


def test_lock_message_is_german_and_names_period_and_day():
    m = books.message("Die Zahlung", date(2026, 3, 9), "Q1/2026")
    assert m.startswith("Die Zahlung vom 09.03.2026 fällt in den gesperrten Zeitraum Q1/2026.")
    assert "Storno oder neuer Eintrag" in m
    err = books.PeriodLocked(m, "Q1/2026")
    assert err.body() == {"code": "period_locked", "detail": m, "period": "Q1/2026"}


def test_database_sentence_matches_the_api_sentence():
    """The trigger and the repository say the same thing."""
    sql = MIGRATION.read_text()
    py = books.message("X", date(2026, 1, 2), "01/2026")
    tail = py.split("01/2026. ", 1)[1]
    flat = re.sub(r"'\s*\n\s*'", "", sql)
    assert tail in flat


# ── the migration ───────────────────────────────────────────────────────

def test_migration_covers_every_booked_table_and_is_idempotent():
    sql = MIGRATION.read_text()
    for table in ("invoices", "invoice_payments", "expenses"):
        assert re.search(rf"before insert or update or delete on {table}\b", sql), table
    assert "after insert or update or delete on expenses" in sql
    assert "errcode = 'SMLCK'" in sql and books.LOCK_SQLSTATE == "SMLCK"
    # every create is guarded, every trigger dropped first
    assert not re.search(r"create table (?!if not exists)", sql)
    assert not re.search(r"create (unique )?index (?!if not exists)", sql)
    for trig in re.findall(r"create trigger (\w+)", sql):
        assert f"drop trigger if exists {trig}" in sql, trig
    # the moving columns of an issued invoice are the immutability set
    m004 = (ROOT / "backend/db/migrations/004_invoices.sql").read_text()
    imm = re.search(r"mutable text\[\] := array\[(.*?)\];", m004, re.S).group(1)
    mov = re.search(r"moving text\[\] := array\[(.*?)\];", sql, re.S).group(1)
    norm = lambda s: sorted(re.findall(r"'(\w+)'", s))  # noqa: E731
    assert norm(imm) == norm(mov)
    assert "108" in MIGRATION.name


# ── routes and the plan gate ────────────────────────────────────────────

def _mounted():
    sys.path.insert(0, str(ROOT / "api"))
    import index
    out = set()
    for r in index._build_app().routes:
        for m in getattr(r, "methods", None) or ():
            out.add(f"{m} {r.path}")
    return out


def test_routes_are_mounted_and_classified():
    mounted = _mounted()
    for k in ("GET /api/tax/period-locks", "POST /api/tax/period-locks",
              "POST /api/tax/period-locks/{lock_id}/unlock",
              "GET /api/tax/expenses/{expense_id}/history", "GET /api/tax/expenses-deleted",
              "GET /api/tax/exports/accountant.zip", "GET /api/tax/exports/accountant"):
        assert k in mounted, k
    # Closing a period is allowed without a plan; opening one is an edit.
    assert "POST /api/tax/period-locks" in plans.NEVER_LIMITED
    assert "POST /api/tax/period-locks/{lock_id}/unlock" not in plans.NEVER_LIMITED


# ── the ZIP ─────────────────────────────────────────────────────────────

def _records():
    inv = [{
        "id": "11111111-1111-1111-1111-111111111111", "invoice_number": "RG-2026-0001",
        "type": "standard", "status": "issued", "issue_date": date(2026, 3, 2),
        "service_date_start": date(2026, 3, 1), "service_date_end": None,
        "due_date": date(2026, 3, 16), "gross_total": Decimal("120.00"),
        "prior_payments_gross": Decimal("0"), "storno_of_number": None,
        "customer": "=cmd|' /C calc'!A0", "customer_country": "AT",
        "rates": [{"vat_rate": Decimal("20.00"), "treatment": "standard",
                   "net": Decimal("100.00"), "vat": Decimal("20.00")}],
        "net": Decimal("100.00"), "vat": Decimal("20.00"),
    }, {
        "id": "22222222-2222-2222-2222-222222222222", "invoice_number": "RG-2026-0002",
        "type": "storno", "status": "issued", "issue_date": date(2026, 3, 5),
        "service_date_start": date(2026, 3, 1), "service_date_end": None, "due_date": None,
        "gross_total": Decimal("-120.00"), "prior_payments_gross": Decimal("0"),
        "storno_of_number": "RG-2026-0001", "customer": "Müller & Söhne", "customer_country": "AT",
        "rates": [{"vat_rate": Decimal("20.00"), "treatment": "standard",
                   "net": Decimal("-100.00"), "vat": Decimal("-20.00")}],
        "net": Decimal("-100.00"), "vat": Decimal("-20.00"),
    }]
    pay = [{"id": "p1", "invoice_number": "RG-2026-0001", "paid_on": date(2026, 3, 3),
            "gross": Decimal("120.00"), "net": Decimal("100.00"), "method": "transfer",
            "reference": "+43 Ref", "note": None},
           {"id": "p2", "invoice_number": "RG-2026-0001", "paid_on": date(2026, 3, 6),
            "gross": Decimal("-120.00"), "net": Decimal("-100.00"), "method": "transfer",
            "reference": None, "note": "Rückzahlung"}]
    exp = [{"id": "33333333-3333-3333-3333-333333333333", "expense_date": date(2026, 3, 4),
            "vendor": "Bau/Markt", "category": "Material", "description": None,
            "net_amount": Decimal("10.00"), "vat_rate": Decimal("20.00"),
            "vat_amount": Decimal("2.00"), "gross_amount": Decimal("12.00"),
            "vat_deductible": True, "payment_method": "card",
            "storage_ref": "receipts/p/x.JPG", "filename": "Kassa Bon.JPG"},
           {"id": "44444444-4444-4444-4444-444444444444", "expense_date": date(2026, 3, 8),
            "vendor": "@home", "category": "Büro", "description": "Toner",
            "net_amount": Decimal("5.50"), "vat_rate": Decimal("10.00"),
            "vat_amount": Decimal("0.55"), "gross_amount": Decimal("6.05"),
            "vat_deductible": False, "payment_method": None,
            "storage_ref": "receipts/p/gone.pdf", "filename": "gone.pdf"},
           {"id": "55555555-5555-5555-5555-555555555555", "expense_date": date(2026, 3, 9),
            "vendor": None, "category": "Sonstige", "description": None,
            "net_amount": Decimal("1.00"), "vat_rate": Decimal("0"),
            "vat_amount": Decimal("0"), "gross_amount": Decimal("1.00"),
            "vat_deductible": True, "payment_method": "cash",
            "storage_ref": None, "filename": None}]
    return {"invoices": inv, "payments": pay, "expenses": exp}


def _zip():
    rec = _records()
    used: set[str] = set()
    pdfs = {str(i["id"]): (ax.pdf_name(i, used), b"%PDF-" + i["invoice_number"].encode())
            for i in rec["invoices"]}
    used = set()
    receipts = {rec["expenses"][0]["id"]: (ax.receipt_name(rec["expenses"][0], used), b"jpeg")}
    ust = {"output_net": 0, "output_vat": 0, "input_vat": 2, "payable": -2}
    summary = ax.totals(rec, ust, (Decimal("0"), Decimal("0")))
    text = ax.readme(business="Anna e.U.", period_label="03/2026", start=date(2026, 3, 1),
                     end_incl=date(2026, 3, 31),
                     generated=datetime(2026, 4, 2, 8, 0, tzinfo=timezone.utc),
                     locks=[{"label": "03/2026", "start": "2026-03-01", "end": "2026-03-31",
                             "locked_at": datetime(2026, 4, 1, tzinfo=timezone.utc),
                             "kleinunternehmer": False}],
                     missing_pdfs=[], missing_receipts=["08.03.2026 @home (44444444)"],
                     kleinunternehmer=False)
    return zipfile.ZipFile(io.BytesIO(ax.build_zip(
        records=rec, summary=summary, pdfs=pdfs, receipts=receipts, readme_text=text)))


def _rows(z, name):
    raw = z.read(name)
    assert raw.startswith("\ufeff".encode("utf-8")), name
    text = raw.decode("utf-8")[1:]
    assert "\r\n" in text
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def test_zip_layout():
    z = _zip()
    names = set(z.namelist())
    assert {"LIESMICH.txt", "summen.csv", "rechnungen.csv", "rechnungen_steuersaetze.csv",
            "zahlungen.csv", "ausgaben.csv", "rechnungen/RG-2026-0001.pdf",
            "rechnungen/RG-2026-0002.pdf", "belege/2026-03-04_Bau-Markt_33333333.jpg"} <= names
    assert z.read("rechnungen/RG-2026-0001.pdf") == b"%PDF-RG-2026-0001"


def test_every_header_is_documented():
    z = _zip()
    readme = z.read("LIESMICH.txt").decode("utf-8")
    for name, cols in ax.COLUMNS.items():
        rows = _rows(z, name)
        assert rows[0] == [c for c, _ in cols], name
        for c, text in cols:
            assert f"  {c}: {text}" in readme
    assert "KEIN BMD-, RZL- oder DATEV-Importformat" in readme
    assert "03/2026 gesperrt seit 01.04.2026" in readme
    assert "@home (44444444)" in readme


def test_invoice_journal():
    rows = _rows(_zip(), "rechnungen.csv")
    head, first, storno = rows[0], rows[1], rows[2]
    r = dict(zip(head, first))
    assert r["Belegdatum"] == "02.03.2026" and r["Netto"] == "100,00" and r["USt"] == "20,00"
    assert r["Brutto"] == "120,00" and r["PDF"] == "rechnungen/RG-2026-0001.pdf"
    # A customer name that a spreadsheet would run as a formula is text.
    assert r["Kunde"].startswith("'=")
    s = dict(zip(head, storno))
    assert s["Art"] == "Stornorechnung" and s["Storno zu"] == "RG-2026-0001"
    assert s["Netto"] == "-100,00"          # a negative number stays a number
    rates = _rows(_zip(), "rechnungen_steuersaetze.csv")
    assert rates[1][3:] == ["20", "Normalsatz", "100,00", "20,00"]


def test_payment_and_expense_journals():
    z = _zip()
    prow = _rows(z, "zahlungen.csv")
    pays = [dict(zip(prow[0], x)) for x in prow[1:]]
    assert pays[0]["Art"] == "Zahlung" and pays[0]["davon USt"] == "20,00"
    assert pays[0]["Referenz"] == "'+43 Ref"
    assert pays[1]["Art"] == "Rückzahlung" and pays[1]["Betrag brutto"] == "-120,00"
    rows = _rows(z, "ausgaben.csv")
    exps = [dict(zip(rows[0], x)) for x in rows[1:]]
    assert exps[0]["Beleg"] == "belege/2026-03-04_Bau-Markt_33333333.jpg"
    assert exps[1]["Beleg"] == "fehlt" and exps[1]["Lieferant"] == "'@home"
    assert exps[1]["Vorsteuerabzug"] == "nein" and exps[1]["USt-Satz"] == "10"
    assert exps[2]["Beleg"] == "" and exps[2]["Zahlungsart"] == "bar"


def test_summary():
    rows = _rows(_zip(), "summen.csv")
    s = {r[0]: r[1] for r in rows[1:]}
    assert s["Ausgaben netto"] == "16,50" and s["Ausgaben brutto"] == "19,05"
    assert s["Ausgaben (Anzahl)"] == "3" and s["Belege Rechnungen (Anzahl)"] == "2"
    assert s["Vorsteuer (USt-VA)"] == "2,00" and s["Zahllast (USt-VA)"] == "-2,00"


def test_file_names_are_safe_and_unique():
    used: set[str] = set()
    inv = {"id": "abcdef12-0000", "invoice_number": "RG/2026/0007"}
    assert ax.pdf_name(inv, used) == "RG-2026-0007.pdf"
    assert ax.pdf_name(inv, used) == "RG-2026-0007-abcdef12.pdf"
    e = {"id": "9", "expense_date": date(2026, 1, 2), "vendor": "Ölwechsel ../ Süd",
         "filename": "a.PDF", "storage_ref": "receipts/p/k.pdf"}
    used = set()
    a = ax.receipt_name(e, used)
    b = ax.receipt_name(e, used)
    assert a == "2026-01-02_Oelwechsel-Sued_9.pdf" and b != a
    assert "/" not in a and ".." not in a


# ── review fixes ────────────────────────────────────────────────────────

def _lock(label, start, end, kleinunternehmer=False):
    return {"label": label, "start": start, "end": end, "kleinunternehmer": kleinunternehmer,
            "locked_at": datetime(2026, 12, 1, tzinfo=timezone.utc)}


def test_lock_text_whole_period_says_what_the_lock_guarantees():
    text = " ".join(ax.lock_lines(start=date(2026, 3, 1), end_incl=date(2026, 3, 31),
                                  locks=[_lock("03/2026", "2026-03-01", "2026-03-31")],
                                  kleinunternehmer=False))
    assert "Der ganze Zeitraum ist gesperrt (03/2026 gesperrt seit 01.12.2026)" in text
    assert "keine Rechnung, Stornorechnung, Zahlung oder Ausgabe angelegt, geändert oder gelöscht" in text
    # Not claimed: that the sums are frozen.
    assert "ändern sich die Zahlen nicht mehr" not in text
    assert "neu berechnet" in text and "höchstens einen Cent" in text
    assert "Achtung" not in text


def test_lock_text_partially_locked_quarter_names_the_open_part():
    text = " ".join(ax.lock_lines(start=date(2026, 10, 1), end_incl=date(2026, 12, 31),
                                  locks=[_lock("10/2026", "2026-10-01", "2026-10-31")],
                                  kleinunternehmer=False))
    assert "Gesperrt ist nur ein Teil des Zeitraums: 10/2026" in text
    assert "Nicht gesperrt (offen) ist 11/2026 bis 12/2026" in text
    assert "ganze Zeitraum" not in text
    # A year with a locked quarter and a locked month after a gap.
    text = " ".join(ax.lock_lines(start=date(2026, 1, 1), end_incl=date(2026, 12, 31),
                                  locks=[_lock("Q1/2026", "2026-01-01", "2026-03-31"),
                                         _lock("09/2026", "2026-09-01", "2026-09-30")],
                                  kleinunternehmer=False))
    assert "01/2026 bis 03/2026, 09/2026" in text
    assert "Nicht gesperrt (offen) ist 04/2026 bis 08/2026, 10/2026 bis 12/2026" in text


def test_lock_text_warns_after_a_kleinunternehmer_switch():
    lines = ax.lock_lines(start=date(2026, 11, 1), end_incl=date(2026, 11, 30),
                          locks=[_lock("11/2026", "2026-11-01", "2026-11-30", False)],
                          kleinunternehmer=True)
    warn = [x for x in lines if x.startswith("Achtung")]
    assert len(warn) == 1
    assert "nicht als Kleinunternehmer eingestellt, heute als Kleinunternehmer" in warn[0]
    assert "abweichen" in warn[0]
    # unknown setting (a lock written before the column existed): no claim
    lines = ax.lock_lines(start=date(2026, 11, 1), end_incl=date(2026, 11, 30),
                          locks=[_lock("11/2026", "2026-11-01", "2026-11-30", None)],
                          kleinunternehmer=True)
    assert not [x for x in lines if x.startswith("Achtung")]


def test_lock_text_without_lock():
    lines = ax.lock_lines(start=date(2026, 1, 1), end_incl=date(2026, 1, 31), locks=[],
                          kleinunternehmer=False)
    assert lines == ["Sperre: Dieser Zeitraum ist nicht gesperrt. Die Zahlen können sich noch "
                     "ändern, solange Belege erfasst oder korrigiert werden."]


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_files_are_fetched_with_a_bound_and_a_failure_is_listed():
    live = {"now": 0, "max": 0}

    def fetcher(i):
        async def f():
            live["now"] += 1
            live["max"] = max(live["max"], live["now"])
            await asyncio.sleep(0.01)
            live["now"] -= 1
            if i == 3:
                raise RuntimeError("gone")
            return b"x" * 10
        return f

    got, failed = _run(ax.gather_files([(f"k{i}", fetcher(i)) for i in range(20)],
                                       period_label="Q1/2026", concurrency=4,
                                       max_bytes=10_000, seconds=10))
    assert live["max"] <= 4
    assert set(failed) == {"k3"} and len(got) == 19
    assert _run(ax.gather_files([], period_label="x", concurrency=2, max_bytes=1,
                                seconds=1)) == ({}, {})


def test_files_over_the_size_cap_refuse_the_export():
    started = []

    def fetcher(i):
        async def f():
            started.append(i)
            await asyncio.sleep(0.001)
            return b"x" * 400
        return f

    with pytest.raises(ax.ExportTooLarge) as exc:
        _run(ax.gather_files([(f"k{i}", fetcher(i)) for i in range(50)], period_label="2026",
                             concurrency=2, max_bytes=1000, seconds=10))
    assert "Der Export für 2026 wird zu groß" in exc.value.message
    assert "kürzeren Zeitraum" in exc.value.message
    assert len(started) < 50          # the rest was not fetched


def test_files_past_the_time_budget_refuse_the_export():
    def slow():
        async def f():
            await asyncio.sleep(5)
            return b"x"
        return f

    t0 = time.monotonic()
    with pytest.raises(ax.ExportTooLarge) as exc:
        _run(ax.gather_files([("a", slow()), ("b", slow())], period_label="Q2/2026",
                             concurrency=2, max_bytes=10_000, seconds=0.1))
    assert time.monotonic() - t0 < 2
    assert "dauert zu lange" in exc.value.message


def test_the_documents_bucket_takes_a_zip_only_from_the_server():
    with pytest.raises(storage.StorageError):
        storage.validate(storage.BUCKET_DOCUMENTS, "application/zip", 100)
    storage.validate(storage.BUCKET_DOCUMENTS, "application/zip", 100, server=True)
    with pytest.raises(storage.StorageError):
        storage.validate(storage.BUCKET_RECEIPTS, "application/zip", 100, server=True)
    with pytest.raises(storage.StorageError):
        storage.validate(storage.BUCKET_DOCUMENTS, "application/zip", 30 * 1024 * 1024,
                         server=True)


def test_migration_backfills_serialises_and_lets_a_business_go():
    sql = MIGRATION.read_text()
    # one baseline row per expense without history, idempotent
    assert re.search(r"insert into expense_history .*?baseline\)\s*select .*? from expenses e\s*"
                     r"where not exists \(select 1 from expense_history h where h.expense_id = e.id\)",
                     sql, re.S)
    # the lock takes the exclusive form, every write the shared form
    assert "pg_advisory_xact_lock(hashtext('books_period_lock'), hashtext(p_pro::text))" in sql
    assert "pg_advisory_xact_lock_shared(hashtext('books_period_lock'), hashtext(p_pro::text))" in sql
    assert re.search(r"function books_refuse_locked\(.*?\) returns void\s*language plpgsql volatile",
                     sql, re.S)
    # each lock trigger lets the cascade of a deleted business through
    for fn in ("expenses_period_lock", "invoice_payments_period_lock", "invoices_period_lock"):
        body = sql.split(f"function {fn}()", 1)[1].split("end $$;", 1)[0]
        delete = body.split("if tg_op = 'DELETE' then", 1)[1].split("perform", 1)[0]
        assert "not exists (select 1 from pro_profiles" in delete, fn
    assert "'application/zip'" in sql and "storage.buckets" in sql
    assert "kleinunternehmer boolean" in sql


def test_lock_inserts_without_a_race_error():
    src = (ROOT / "backend" / "repositories" / "books.py").read_text()
    lock_fn = src.split("async def lock(", 1)[1].split("async def unlock(", 1)[0]
    assert "books_period_mutex" in lock_fn
    assert "on conflict (pro_id, period_kind, period_start) where unlocked_at is null" in lock_fn
    assert "do nothing" in lock_fn
