"""Bookkeeping safety (migration 108, go-live Wave 3 package W3-BOOKS),
end to end against a scratch database:

    DATABASE_URL=postgresql://... python backend/tests/test_books_safety_db.py

1. Expense history: create, change (amount, receipt link) and delete each
   leave a row with who, when and the values before and after; a delete
   leaves a tombstone that stays readable; the history cannot be edited.
2. Period lock: only an ended period can be locked, once. In a locked
   period every write path is refused, in the API (409 period_locked, a
   German sentence naming the period) and in the database (SQLSTATE SMLCK,
   the plain inserts an import would make): expense create, change, move
   and delete; invoice issue, Schlussrechnung issue, Storno; payment,
   mark-paid, refund and payment delete; a backdated invoice. A Storno of
   an invoice in a closed month is still possible (dated today) and leaves
   that month's USt-VA as filed. Unlock needs a confirmation and a reason
   and is logged.
3. Accountant ZIP: the archived PDFs, the receipts and the CSV journals of
   the period; the journals' sums equal the USt-VA and the EÜR; cells are
   formula-safe; a month holds only its own records.
4. Cross-tenant: every route answers another business's ids like missing
   ones, and no list or export shows another business's records.

Without DATABASE_URL it skips. Prints ALL OK, exits 1 on any failure.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import os
import sys
import zipfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "books-safety-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ.pop("VERCEL", None)
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("SUPABASE_URL", None)
os.environ.pop("SUPABASE_SERVICE_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import local_time, storage  # noqa: E402

TAG = os.getpid()
PW = "Sichergenug!23"
IBAN = "AT611904300234573201"
fails: list[str] = []

# Receipts come from storage; here from memory.
RECEIPTS: dict[str, bytes] = {}


async def _fake_download(bucket: str, key: str) -> bytes:
    ref = f"{bucket}/{key}"
    if ref not in RECEIPTS:
        raise storage.StorageError("download failed (404)")
    return RECEIPTS[ref]


storage.download = _fake_download


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


def locked(r, period=None):
    try:
        body = r.json()
    except Exception:  # noqa: BLE001
        return False
    return (r.status_code == 409 and body.get("code") == "period_locked"
            and "gesperrten Zeitraum" in (body.get("detail") or "")
            and (period is None or period in body.get("detail", "")))


TODAY = local_time.today("AT")
CM_START = TODAY.replace(day=1)
PM_END = CM_START                                  # exclusive
PM_START = (CM_START - timedelta(days=1)).replace(day=1)
PM_LABEL = f"{PM_START.month:02d}/{PM_START.year}"
CM_LABEL = f"{CM_START.month:02d}/{CM_START.year}"
PM_DAY = PM_START + timedelta(days=9)              # the 10th of last month
SERVICE = {"service_date_start": PM_DAY.isoformat()}
LINE = [{"kind": "labor", "description": "Montage", "qty": 2, "unit": "h",
         "unit_price": 80}]


def new_pro(c, name):
    c.cookies.clear()
    email = f"{name.lower()}-{TAG}@books-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"{name} Buch",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "trades": ["painting"], "country": "AT", "name": name, "surname": "Buch",
        "phone": "+43 660 1234567", "address": "Werkgasse 4", "postal_code": "1100",
        "city": "Wien", "contact_person": f"{name} Buch", "company_name": f"{name} e.U.",
        "lang": "de"})
    assert r.status_code < 400, r.text[:200]
    r = c.patch("/api/profile/pro", json={"vat_id": "ATU12345678", "bank_iban": IBAN})
    assert r.status_code < 400, r.text[:200]
    cust = c.post("/api/customers", json={
        "name": f"Kundin {name}", "type": "private", "email": "kundin@books-local.example.com",
        "address": "Teststraße 1", "postal_code": "1010", "city": "Wien",
        "country": "AT"}).json()["customer"]
    pro_id = c.portal.call(pg.fetchval, "select p.id::text from pro_profiles p join users u "
                           "on u.id = p.user_id where u.email = $1", email)
    return {"email": email, "customer": cust, "pro_id": pro_id, "name": f"{name} Buch"}


def login(c, who):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": who["email"], "password": PW})
    assert r.status_code < 400, r.text[:200]


def sql(c, q, *args):
    return c.portal.call(pg.fetch, q, *args)


def sql_error(c, q, *args):
    """The SQLSTATE a statement fails with, or None."""
    try:
        c.portal.call(pg.execute, q, *args)
    except Exception as exc:  # noqa: BLE001
        return getattr(exc, "sqlstate", "?")
    return None


def issue(c, cust, *, typ="standard", job_id=None, lines=LINE):
    body = {"customer_id": cust["id"], "type": typ, "lines": lines}
    if job_id:
        body["job_id"] = job_id
    d = c.post("/api/invoices", json=body)
    assert d.status_code == 201, d.text[:300]
    return c.post(f"/api/invoices/{d.json()['id']}/issue", json=SERVICE)


def backdated_invoice(c, who, day):
    """An issued invoice dated `day`, as the Mongo import writes historic
    ones: the draft's lines, then status, number, date and totals in one
    update (allowed on a draft by the immutability trigger)."""
    d = c.post("/api/invoices", json={"customer_id": who["customer"]["id"], "lines": LINE})
    assert d.status_code == 201, d.text[:300]
    inv_id = d.json()["id"]
    c.portal.call(pg.execute, """
        update invoices i set status = 'issued', issue_date = $2::date, service_date_start = $2::date,
               due_date = $2::date + 14,
               net_total = t.net, vat_total = t.vat, gross_total = t.net + t.vat,
               labor_net = t.net
          from (select sum(net_amount) as net, sum(vat_amount) as vat
                  from invoice_lines where invoice_id = $1) t
         where i.id = $1""", inv_id, day)
    return inv_id


def zip_csv(z, name):
    raw = z.read(name).decode("utf-8")
    assert raw.startswith("\ufeff"), name
    return list(csv.DictReader(io.StringIO(raw[1:]), delimiter=";"))


def num(s):
    return Decimal((s or "0").replace(",", "."))


with TestClient(entry.app) as c:
    A = new_pro(c, "Anna")
    B = new_pro(c, "Bert")

    # ── 1. expense history ──────────────────────────────────────────────
    step("1. expense history: every change keeps who, when, before and after")
    login(c, A)
    r = c.post("/api/tax/expenses", json={
        "expense_date": PM_DAY.isoformat(), "vendor": "Baumarkt", "category": "Material",
        "gross_amount": 120, "vat_rate": 20})
    check(r.status_code == 201, f"expense created ({r.status_code})")
    e1 = r.json()
    h = c.get(f"/api/tax/expenses/{e1['id']}/history").json()["history"]
    check(len(h) == 1 and h[0]["action"] == "created" and h[0]["by"] == A["name"]
          and h[0]["after"]["vendor"] == "Baumarkt" and h[0]["at"],
          "created: who, when and the values")

    r = c.patch(f"/api/tax/expenses/{e1['id']}", json={"net_amount": 200})
    check(r.status_code == 200 and float(r.json()["gross_amount"]) == 240.0, "amount changed")
    h = c.get(f"/api/tax/expenses/{e1['id']}/history").json()["history"]
    upd = h[-1]
    check(upd["action"] == "updated" and float(upd["before"]["net_amount"]) == 100.0
          and float(upd["after"]["net_amount"]) == 200.0
          and float(upd["before"]["gross_amount"]) == 120.0
          and "vendor" not in upd["after"] and not upd["receipt_changed"],
          "updated: only the moved fields, before and after")

    ref = f"receipts/{A['pro_id']}/beleg-{TAG}.pdf"
    RECEIPTS[ref] = b"%PDF-1.4 receipt one"
    r = c.patch(f"/api/tax/expenses/{e1['id']}", json={"storage_ref": ref, "filename": "beleg.pdf"})
    check(r.status_code == 200, "receipt linked")
    h = c.get(f"/api/tax/expenses/{e1['id']}/history").json()["history"]
    check(h[-1]["receipt_changed"] and h[-1]["after"]["storage_ref"] == ref
          and h[-1]["before"]["storage_ref"] is None, "receipt link: marked, before and after")

    r = c.patch(f"/api/tax/expenses/{e1['id']}", json={"vendor": "Baumarkt"})
    h2 = c.get(f"/api/tax/expenses/{e1['id']}/history").json()["history"]
    check(r.status_code == 200 and len(h2) == len(h), "a save that changes nothing adds no row")

    r = c.post("/api/tax/expenses", json={
        "expense_date": PM_DAY.isoformat(), "vendor": "Fehlbuchung", "gross_amount": 50})
    e_del = r.json()
    r = c.delete(f"/api/tax/expenses/{e_del['id']}")
    check(r.status_code == 200, "expense deleted")
    h = c.get(f"/api/tax/expenses/{e_del['id']}/history")
    check(h.status_code == 200, "the history of a deleted expense stays readable")
    h = h.json()["history"]
    check([x["action"] for x in h] == ["created", "deleted"]
          and h[-1]["before"]["vendor"] == "Fehlbuchung"
          and float(h[-1]["before"]["gross_amount"]) == 50.0 and h[-1]["by"] == A["name"],
          "deleted: the whole row kept as a tombstone, with who")
    dl = c.get("/api/tax/expenses-deleted").json()["deleted"]
    check(any(x["expense_id"] == e_del["id"] for x in dl), "the tombstone is listed")
    dl_y = c.get(f"/api/tax/expenses-deleted?year={PM_DAY.year}").json()["deleted"]
    dl_other = c.get(f"/api/tax/expenses-deleted?year={PM_DAY.year - 3}").json()["deleted"]
    check(any(x["expense_id"] == e_del["id"] for x in dl_y)
          and not any(x["expense_id"] == e_del["id"] for x in dl_other), "by the expense's year")
    n_hist = sql(c, "select count(*) as n from expense_history where pro_id = $1",
                 A["pro_id"])[0]["n"]
    check(sql_error(c, "update expense_history set after = '{}' where pro_id = $1",
                    A["pro_id"]) == "23001", "the history cannot be edited")
    check(sql_error(c, "update expenses set vendor = 'Konsole' where id = $1", e1["id"]) is None
          and sql(c, "select changed_by from expense_history where expense_id = $1 "
                     "order by id desc limit 1", e1["id"])[0]["changed_by"] is None,
          "a write outside the API is recorded too, without a user")

    # Cross-tenant
    login(c, B)
    check(c.get(f"/api/tax/expenses/{e1['id']}/history").status_code == 404,
          "B: A's history is 404")
    check(c.get(f"/api/tax/expenses/{e_del['id']}/history").status_code == 404,
          "B: A's tombstone is 404")
    check(not c.get("/api/tax/expenses-deleted").json()["deleted"], "B: no deleted expenses")
    check(c.patch(f"/api/tax/expenses/{e1['id']}", json={"vendor": "B"}).status_code == 404
          and c.delete(f"/api/tax/expenses/{e1['id']}").status_code == 404,
          "B: cannot change or delete A's expense")
    check(sql(c, "select count(*) as n from expense_history where pro_id = $1",
              A["pro_id"])[0]["n"] == n_hist + 1, "and nothing was added to A's history")
    rb = c.post("/api/tax/expenses", json={
        "expense_date": PM_DAY.isoformat(), "vendor": "Bert-Lieferant", "gross_amount": 99})
    eb = rb.json()
    ref_b = f"receipts/{B['pro_id']}/b-{TAG}.pdf"
    RECEIPTS[ref_b] = b"%PDF-1.4 receipt of B"
    c.patch(f"/api/tax/expenses/{eb['id']}", json={"storage_ref": ref_b, "filename": "b.pdf"})

    # ── 2. period lock ──────────────────────────────────────────────────
    step("2. fixtures before the lock: last month's expense, payment, invoice")
    login(c, A)
    i1 = issue(c, A["customer"]).json()                       # dated today
    check(i1.get("invoice_number") and i1["issue_date"] == TODAY.isoformat(),
          f"invoice issued today ({i1.get('invoice_number')})")
    r = c.post(f"/api/invoices/{i1['id']}/payments",
               json={"amount": 50, "paid_on": PM_DAY.isoformat()})
    check(r.status_code == 201, f"a payment dated last month ({r.status_code} {detail(r)})")
    p_pm = [p for p in r.json()["payments"] if p["paid_on"] == PM_DAY.isoformat()][0]
    hist_inv = backdated_invoice(c, A, PM_DAY)                # issued last month
    r = c.post(f"/api/invoices/{hist_inv}/payments",
               json={"amount": 96, "paid_on": PM_DAY.isoformat()})
    check(r.status_code == 201, "paid last month")
    e_free = c.post("/api/tax/expenses", json={
        "expense_date": (PM_START - timedelta(days=3)).isoformat(), "vendor": "Offen",
        "gross_amount": 30}).json()
    e_formula = c.post("/api/tax/expenses", json={
        "expense_date": PM_DAY.isoformat(), "vendor": "=HYPERLINK(\"x\")",
        "gross_amount": 12, "vat_deductible": False}).json()
    ust_pm_before = c.get(f"/api/tax/ust-va?year={PM_START.year}&month={PM_START.month}").json()

    step("2. locking")
    r = c.post("/api/tax/period-locks", json={"kind": "month", "year": TODAY.year,
                                              "number": TODAY.month})
    check(r.status_code == 400 and "noch nicht zu Ende" in detail(r),
          "the running month cannot be locked")
    r = c.post("/api/tax/period-locks", json={"kind": "quarter", "year": TODAY.year,
                                              "number": 5})
    check(r.status_code in (400, 422), "no quarter 5")
    r = c.post("/api/tax/period-locks", json={"kind": "month", "year": PM_START.year,
                                              "number": PM_START.month, "note": "UVA gemeldet"})
    check(r.status_code == 201 and r.json()["label"] == PM_LABEL and r.json()["locked_by"] == A["name"],
          f"last month locked ({r.status_code} {detail(r)})")
    lock_pm = r.json()
    r = c.post("/api/tax/period-locks", json={"kind": "month", "year": PM_START.year,
                                              "number": PM_START.month})
    check(r.status_code == 409 and "bereits" in detail(r), "locking twice is refused")
    locks = c.get("/api/tax/period-locks").json()
    check([x["id"] for x in locks["locks"]] == [lock_pm["id"]]
          and locks["locks"][0]["end"] == (PM_END - timedelta(days=1)).isoformat(),
          "listed with its inclusive end")
    log = sql(c, "select action, user_id, detail from audit_log where entity = 'books_period' "
                 "and entity_id = $1", lock_pm["id"])
    check(len(log) == 1 and log[0]["action"] == "period_locked" and log[0]["user_id"],
          "the lock is in the audit log")

    step("2. expenses in the locked month")
    r = c.post("/api/tax/expenses", json={"expense_date": PM_DAY.isoformat(),
                                          "vendor": "Zu spät", "gross_amount": 10})
    check(locked(r, PM_LABEL), f"create refused ({r.status_code} {detail(r)})")
    r = c.patch(f"/api/tax/expenses/{e1['id']}", json={"net_amount": 1})
    check(locked(r, PM_LABEL), "change refused")
    r = c.patch(f"/api/tax/expenses/{e1['id']}", json={"storage_ref": None, "filename": "x.pdf"})
    check(locked(r, PM_LABEL), "receipt link change refused")
    r = c.delete(f"/api/tax/expenses/{e1['id']}")
    check(locked(r, PM_LABEL), "delete refused")
    r = c.patch(f"/api/tax/expenses/{e_free['id']}", json={"expense_date": PM_DAY.isoformat()})
    check(locked(r, PM_LABEL), "moving an open expense into the locked month refused")
    r = c.patch(f"/api/tax/expenses/{e_free['id']}", json={"vendor": "Offen, korrigiert"})
    check(r.status_code == 200, "an expense of an open month still changes")
    r = c.post("/api/tax/expenses", json={"vendor": "Korrektur heute", "gross_amount": 10})
    check(r.status_code == 201, "a correction is booked today (open period)")
    check(sql_error(c, "insert into expenses (pro_id, expense_date, vendor) values ($1, $2, 'Import')",
                    A["pro_id"], PM_DAY) == "SMLCK", "database: insert refused (import path)")
    check(sql_error(c, "update expenses set gross_amount = 1 where id = $1", e1["id"]) == "SMLCK",
          "database: update refused")
    check(sql_error(c, "delete from expenses where id = $1", e1["id"]) == "SMLCK",
          "database: delete refused")
    check(sql_error(c, "update expenses set needs_review = true where id = $1", e1["id"]) is None,
          "database: the review flag is not a booking")

    step("2. payments in the locked month")
    r = c.post(f"/api/invoices/{i1['id']}/payments", json={"amount": 10, "paid_on": PM_DAY.isoformat()})
    check(locked(r, PM_LABEL), "payment dated in it refused")
    r = c.delete(f"/api/invoices/{i1['id']}/payments/{p_pm['id']}")
    check(locked(r, PM_LABEL), "deleting its payment refused")
    r = c.post(f"/api/invoices/{i1['id']}/payments", json={"amount": 10})
    check(r.status_code == 201, "a payment today on the same invoice works")
    check(sql_error(c, "insert into invoice_payments (invoice_id, amount, paid_on) values ($1, 1, $2)",
                    i1["id"], PM_DAY) == "SMLCK", "database: payment insert refused (import path)")
    check(sql_error(c, "update invoice_payments set amount = 1 where id = $1", p_pm["id"]) == "SMLCK",
          "database: payment update refused")
    check(sql_error(c, "delete from invoice_payments where id = $1", p_pm["id"]) == "SMLCK",
          "database: payment delete refused")

    step("2. invoices: a Storno corrects a closed month in the open one")
    check(sql_error(c, "insert into invoices (pro_id, status, issue_date) values ($1, 'draft', $2)",
                    A["pro_id"], PM_DAY) == "SMLCK", "database: a backdated invoice is refused")
    d = c.post("/api/invoices", json={"customer_id": A["customer"]["id"], "lines": LINE}).json()
    check(sql_error(c, "update invoices set status = 'issued', issue_date = $2, "
                       "service_date_start = $2 where id = $1", d["id"], PM_DAY) == "SMLCK",
          "database: issuing a draft into the closed month is refused")
    r = c.post(f"/api/invoices/{hist_inv}/storno", json={"reason": "Falscher Betrag"})
    check(r.status_code == 201 and r.json()["issue_date"] == TODAY.isoformat(),
          f"Storno of last month's invoice works, dated today ({r.status_code} {detail(r)})")
    storno_pm = r.json()
    ust_pm_after = c.get(f"/api/tax/ust-va?year={PM_START.year}&month={PM_START.month}").json()
    check(ust_pm_after["output_net"] == ust_pm_before["output_net"]
          and ust_pm_after["output_vat"] == ust_pm_before["output_vat"],
          "the closed month's USt-VA is unchanged")
    r = c.post(f"/api/invoices/{hist_inv}/refunds", json={"amount": 10, "paid_on": PM_DAY.isoformat()})
    check(locked(r, PM_LABEL), "a refund dated in it refused")
    r = c.post(f"/api/invoices/{hist_inv}/refunds", json={"amount": 10})
    check(r.status_code == 201, "a refund today works")

    step("2. the running month locked (as the database would hold it)")
    job = c.post("/api/jobs", json={"customer_id": A["customer"]["id"], "title": "Fassade"}).json()
    ab = issue(c, A["customer"], typ="abschlag", job_id=job["id"])
    check(ab.status_code == 200, f"Abschlag issued ({ab.status_code} {detail(ab)})")
    sd = c.post("/api/invoices", json={
        "customer_id": A["customer"]["id"], "type": "schluss", "job_id": job["id"],
        "lines": [{"kind": "labor", "description": "Fassade gesamt", "qty": 5, "unit": "h",
                   "unit_price": 80}]}).json()
    d2 = c.post("/api/invoices", json={"customer_id": A["customer"]["id"], "lines": LINE}).json()
    i_mp = issue(c, A["customer"]).json()
    cm = sql(c, "insert into books_period_locks (pro_id, period_kind, period_start, period_end) "
                "values ($1, 'month', $2, $3) returning id::text as id",
             A["pro_id"], CM_START, (CM_START + timedelta(days=32)).replace(day=1))[0]["id"]
    r = c.post(f"/api/invoices/{d2['id']}/issue", json=SERVICE)
    check(locked(r, CM_LABEL), f"issuing refused ({r.status_code} {detail(r)})")
    num_after = sql(c, "select status::text as s, invoice_number from invoices where id = $1",
                    d2["id"])[0]
    check(num_after["s"] == "draft" and num_after["invoice_number"] is None,
          "no number consumed")
    r = c.post(f"/api/invoices/{sd['id']}/issue", json=SERVICE)
    check(locked(r, CM_LABEL), "Schlussrechnung refused")
    r = c.post(f"/api/invoices/{i_mp['id']}/storno", json={"reason": "Test Sperre"})
    check(locked(r, CM_LABEL), "Storno refused")
    r = c.post(f"/api/invoices/{i_mp['id']}/mark-paid")
    check(locked(r, CM_LABEL), "mark-paid refused")
    r = c.post(f"/api/invoices/{i_mp['id']}/payments", json={"amount": 5})
    check(locked(r, CM_LABEL), "payment refused")
    r = c.post(f"/api/invoices/{hist_inv}/refunds", json={"amount": 5})
    check(locked(r, CM_LABEL), "refund refused")
    r = c.post("/api/tax/expenses", json={"vendor": "Heute", "gross_amount": 10})
    check(locked(r, CM_LABEL), "expense without a date (today) refused")
    r = c.patch(f"/api/invoices/{d2['id']}", json={"note": "Entwurf bleibt bearbeitbar"})
    check(r.status_code == 200, "a draft (no date yet) stays editable")

    step("2. unlock: confirmed, with a reason, logged")
    r = c.post(f"/api/tax/period-locks/{cm}/unlock", json={"reason": "Korrektur"})
    check(r.status_code == 400, "without confirmation refused")
    r = c.post(f"/api/tax/period-locks/{cm}/unlock", json={"confirm": True, "reason": " "})
    check(r.status_code == 400, "without a reason refused")
    login(c, B)
    r = c.post(f"/api/tax/period-locks/{cm}/unlock", json={"confirm": True, "reason": "fremd"})
    check(r.status_code == 404, "B cannot unlock A's period")
    check(c.get("/api/tax/period-locks").json() == {"locks": [], "history": [], "available": True},
          "B sees no locks")
    r = c.post("/api/tax/expenses", json={"expense_date": PM_DAY.isoformat(), "vendor": "B",
                                          "gross_amount": 5})
    check(r.status_code == 201, "A's lock does not lock B")
    login(c, A)
    r = c.post(f"/api/tax/period-locks/{cm}/unlock",
               json={"confirm": True, "reason": "Schlussrechnung nachtragen"})
    check(r.status_code == 200 and not r.json()["active"] and r.json()["unlocked_by"] == A["name"]
          and r.json()["unlock_reason"] == "Schlussrechnung nachtragen", "unlocked, with who and why")
    log = sql(c, "select action, user_id, detail->>'reason' as reason from audit_log "
                 "where entity = 'books_period' and entity_id = $1", cm)
    check([x["action"] for x in log] == ["period_unlocked"] and log[0]["user_id"]
          and log[0]["reason"] == "Schlussrechnung nachtragen", "the unlock is in the audit log")
    r = c.post(f"/api/tax/period-locks/{cm}/unlock", json={"confirm": True, "reason": "nochmal"})
    check(r.status_code == 404, "an unlocked period cannot be unlocked twice")
    h = c.get("/api/tax/period-locks").json()
    check(any(x["id"] == cm for x in h["history"]) and len(h["locks"]) == 1, "kept as history")
    check(sql_error(c, "update books_period_locks set period_start = period_start - 1 where id = $1",
                    lock_pm["id"]) == "23001", "a lock row cannot be edited")
    r = c.post(f"/api/invoices/{sd['id']}/issue", json=SERVICE)
    check(r.status_code == 200, f"after the unlock the Schlussrechnung is issued ({detail(r)})")
    r = c.post(f"/api/invoices/{i_mp['id']}/mark-paid")
    check(r.status_code == 200, "and mark-paid works")

    # ── 3. accountant ZIP ───────────────────────────────────────────────
    step("3. accountant export: the year")
    Y = TODAY.year
    r = c.get(f"/api/tax/exports/accountant.zip?year={Y}")
    check(r.status_code == 200 and r.headers["content-type"] == "application/zip"
          and f"Buchhaltung-{Y}.zip" in r.headers.get("content-disposition", ""), "a ZIP")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    for n in ("LIESMICH.txt", "summen.csv", "rechnungen.csv", "rechnungen_steuersaetze.csv",
              "zahlungen.csv", "ausgaben.csv"):
        check(n in names, f"contains {n}")
    inv_rows = zip_csv(z, "rechnungen.csv")
    issued = sql(c, "select invoice_number from invoices where pro_id = $1 and status <> 'draft' "
                    "and extract(year from issue_date) = $2", A["pro_id"], Y)
    check(sorted(r_["Belegnummer"] for r_ in inv_rows) == sorted(x["invoice_number"] for x in issued),
          f"every issued document of the year is listed ({len(inv_rows)})")
    check(all(r_["PDF"] in names and z.read(r_["PDF"]).startswith(b"%PDF") for r_ in inv_rows),
          "each with its PDF")
    arch = sql(c, "select count(*) as n from invoice_documents d join invoices i on i.id = d.invoice_id "
                  "where i.pro_id = $1 and d.kind = 'pdf'", A["pro_id"])[0]["n"]
    check(arch >= len(inv_rows), "the PDFs are the archived copies")
    ust = c.get(f"/api/tax/ust-va?year={Y}").json()
    check(sum(num(x["Netto"]) for x in inv_rows) == Decimal(str(ust["output_net"])).quantize(Decimal("0.01"))
          and sum(num(x["USt"]) for x in inv_rows) == Decimal(str(ust["output_vat"])).quantize(Decimal("0.01")),
          "rechnungen.csv sums = USt-VA output")
    rates = zip_csv(z, "rechnungen_steuersaetze.csv")
    by = {}
    for x in rates:
        by[num(x["Steuersatz"])] = by.get(num(x["Steuersatz"]), Decimal(0)) + num(x["Netto"])
    want = {}
    for x in ust["by_rate"]:
        want[Decimal(str(x["vat_rate"]))] = want.get(Decimal(str(x["vat_rate"])), Decimal(0)) \
            + Decimal(str(x["net"])).quantize(Decimal("0.01"))
    check({k.normalize(): v for k, v in by.items()} == {k.normalize(): v for k, v in want.items()},
          "by rate = USt-VA by rate")
    check(any(x["Art"] == "Schlussrechnung" for x in inv_rows)
          and any(x["Art"] == "Stornorechnung" and num(x["Netto"]) < 0 for x in inv_rows),
          "Schluss and Storno rows present, Storno negative")
    eur = c.get(f"/api/tax/eur?year={Y}").json()
    pays = zip_csv(z, "zahlungen.csv")
    if PM_START.year == Y:
        check(sum(num(x["Betrag brutto"]) for x in pays) == Decimal(str(eur["income_gross"])).quantize(Decimal("0.01"))
              and sum(num(x["davon netto"]) for x in pays) == Decimal(str(eur["income_net"])).quantize(Decimal("0.01")),
              "zahlungen.csv sums = EÜR income")
        check(any(x["Art"] == "Rückzahlung" and num(x["Betrag brutto"]) < 0 for x in pays),
              "the refund is listed negative")
    exps = zip_csv(z, "ausgaben.csv")
    check(sum(num(x["Netto"]) for x in exps) == Decimal(str(eur["expenses_net"])).quantize(Decimal("0.01")),
          "ausgaben.csv net = EÜR expenses")
    summ = {x["Kennzahl"]: num(x["Betrag"]) for x in zip_csv(z, "summen.csv")}
    check(summ["Umsatz netto (USt-VA)"] == Decimal(str(ust["output_net"])).quantize(Decimal("0.01"))
          and summ["Zahllast (USt-VA)"] == Decimal(str(ust["payable"])).quantize(Decimal("0.01"))
          and summ["Ausgaben netto"] == Decimal(str(eur["expenses_net"])).quantize(Decimal("0.01")),
          "summen.csv = the tax screens")
    rec = [x for x in exps if x["Beleg-ID"] == e1["id"]]
    if PM_START.year == Y:
        check(rec and rec[0]["Beleg"].startswith("belege/")
              and z.read(rec[0]["Beleg"]) == RECEIPTS[ref], "the receipt is in belege/")
        f = [x for x in exps if x["Beleg-ID"] == e_formula["id"]]
        check(f and f[0]["Lieferant"].startswith("'="), "a formula vendor is made harmless")
        check(f and f[0]["Vorsteuerabzug"] == "nein", "Vorsteuerabzug column")
    readme = z.read("LIESMICH.txt").decode("utf-8")
    check("KEIN BMD-, RZL- oder DATEV-Importformat" in readme and "Semikolon" in readme,
          "LIESMICH says the format is generic and documents it")
    check(not any("Bert" in x["Lieferant"] for x in exps) and not any(
        n.startswith("belege/") and z.read(n) == RECEIPTS[ref_b] for n in names),
          "nothing of B in A's export")

    step("3. accountant export: last month only")
    r = c.get(f"/api/tax/exports/accountant.zip?year={PM_START.year}&month={PM_START.month}")
    check(r.status_code == 200, "month ZIP")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    m_inv = zip_csv(z, "rechnungen.csv")
    check([x["Belegnummer"] for x in m_inv]
          == [sql(c, "select invoice_number from invoices where id = $1", hist_inv)[0]["invoice_number"]],
          "only last month's invoice")
    m_exp = zip_csv(z, "ausgaben.csv")
    check(all(x["Belegdatum"].endswith(f".{PM_START.month:02d}.{PM_START.year}") for x in m_exp)
          and {e1["id"], e_formula["id"]} <= {x["Beleg-ID"] for x in m_exp}, "only last month's expenses")
    m_pay = zip_csv(z, "zahlungen.csv")
    check(all(x["Zahlungsdatum"] == PM_DAY.strftime("%d.%m.%Y") for x in m_pay) and len(m_pay) == 2,
          "only last month's payments")
    rec = [x for x in m_exp if x["Beleg-ID"] == e1["id"]]
    check(rec and rec[0]["Beleg"].startswith("belege/")
          and z.read(rec[0]["Beleg"]) == RECEIPTS[ref], "the receipt is in belege/ (month)")
    f = [x for x in m_exp if x["Beleg-ID"] == e_formula["id"]]
    check(f and f[0]["Lieferant"].startswith("'=") and f[0]["Vorsteuerabzug"] == "nein",
          "a formula vendor is made harmless (month)")
    readme = z.read("LIESMICH.txt").decode("utf-8")
    check(f"{PM_LABEL} gesperrt seit" in readme, "LIESMICH names the lock")
    m_ust = c.get(f"/api/tax/ust-va?year={PM_START.year}&month={PM_START.month}").json()
    check(sum(num(x["Netto"]) for x in m_inv) == Decimal(str(m_ust["output_net"])).quantize(Decimal("0.01")),
          "month sums = the month's USt-VA")
    r = c.get(f"/api/tax/exports/accountant.zip?year={Y}&month=1&quarter=1")
    check(r.status_code == 400, "month and quarter together refused")

    step("4. cross-tenant export")
    login(c, B)
    r = c.get(f"/api/tax/exports/accountant.zip?year={PM_START.year}&month={PM_START.month}")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    b_exp = zip_csv(z, "ausgaben.csv")
    check(not zip_csv(z, "rechnungen.csv") and not zip_csv(z, "zahlungen.csv")
          and {x["Beleg-ID"] for x in b_exp} <= {eb["id"], *[x["id"] for x in sql(
              c, "select id::text as id from expenses where pro_id = $1", B["pro_id"])]},
          "B's ZIP holds only B's records")
    check(not any(z.read(n) == RECEIPTS[ref] for n in z.namelist() if n.startswith("belege/"))
          and any(z.read(n) == RECEIPTS[ref_b] for n in z.namelist() if n.startswith("belege/")),
          "and only B's receipt")
    check(c.get(f"/api/tax/expenses/{storno_pm['id']}/history").status_code == 404,
          "an invoice id is no expense history")

    step("5. the database is the backstop")
    # Without the repository's own check, the trigger still refuses, and the
    # API answers it as the same 409.
    from repositories import books as books_repo
    real = books_repo.refuse_if_locked

    async def _skip(*_a, **_k):
        return None

    books_repo.refuse_if_locked = _skip
    try:
        login(c, A)
        r = c.post("/api/tax/expenses", json={"expense_date": PM_DAY.isoformat(),
                                              "vendor": "Durchgerutscht", "gross_amount": 10})
        check(locked(r, PM_LABEL), f"trigger refusal answered 409 ({r.status_code} {detail(r)})")
        r = c.post(f"/api/invoices/{i1['id']}/payments",
                   json={"amount": 1, "paid_on": PM_DAY.isoformat()})
        check(locked(r, PM_LABEL), "payment: trigger refusal answered 409")
    finally:
        books_repo.refuse_if_locked = real

    step("6. a business that is removed takes its history along")
    n_b = sql(c, "select count(*) as n from expense_history where pro_id = $1", B["pro_id"])[0]["n"]
    n_a = sql(c, "select count(*) as n from expense_history where pro_id = $1", A["pro_id"])[0]["n"]
    check(n_b >= 2, "B has history rows")
    check(sql_error(c, "delete from users where email = $1", B["email"]) is None,
          "deleting B's user (and business) is not blocked by the history")
    check(sql(c, "select count(*) as n from expense_history where pro_id = $1", A["pro_id"])[0]["n"] == n_a,
          "A's history untouched")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILURE(S)"))
sys.exit(1 if fails else 0)
