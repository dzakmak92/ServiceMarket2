"""Kleinunternehmer turnover and company-register details (migration 111),
end to end against a scratch database:

    DATABASE_URL=postgresql://... python backend/tests/test_b4_tax_db.py

1. Register details: saved in Settings, frozen in an invoice at issue; a
   later change reaches new invoices only, a Storno keeps the original's.
2. Turnover, Austria: issued invoices of the calendar year, with discount,
   Storno, Abschlag and Schlussrechnung counted once; drafts and payments do
   not count; the year before is separate.
3. Turnover, Germany: payments received, by payment date.
4. Sums the tax screens show: the whole year's expenses, not one page of
   them, and the accountant's real invoice count per quarter, Stornos apart.
5. The flag is never changed, one business never sees another's sum, and an
   erased account keeps no Geschäftsführer in its profile.

Without DATABASE_URL it skips. Prints ALL OK, exits 1 on any failure.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "b4-tax-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
for k in ("VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import privacy  # noqa: E402
from services import local_time  # noqa: E402

TAG = os.getpid()
PW = "Steuergenug!23"
TODAY = local_time.today("AT")
YEAR = TODAY.year
MIGRATION = (ROOT / "db" / "migrations" / "111_company_register.sql").read_text()
OLD = {"legal_form": "GmbH", "register_seat": "Wien", "register_court": "Handelsgericht Wien",
       "register_number": "FN 111111a", "managing_directors": "Erika Alt"}
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def new_pro(c, name, country, vat_id):
    c.cookies.clear()
    email = f"{name.lower()}-{TAG}@b4tax-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"{name} Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "trades": ["painting"], "country": country, "name": name, "surname": "Test",
        "phone": "+43 660 1234567", "address": "Werkgasse 4", "postal_code": "1100",
        "city": "Wien", "contact_person": name, "company_name": f"{name} Bau", "lang": "de"})
    assert r.status_code < 400, r.text[:200]
    r = c.patch("/api/profile/pro", json={"vat_id": vat_id, "invoice_country": country})
    assert r.status_code < 400, r.text[:200]
    cust = c.post("/api/customers", json={
        "name": f"Kundin {name}", "type": "private", "address": "Teststraße 1",
        "postal_code": "1010", "city": "Wien", "country": country}).json()["customer"]
    pro_id = c.portal.call(pg.fetchval, "select p.id::text from pro_profiles p join users u "
                           "on u.id = p.user_id where u.email = $1", email)
    # Past the trial's ten invoices.
    c.portal.call(pg.execute, "update pro_profiles set plan = 'team_plus', plan_status = 'active' "
                  "where id = $1", pro_id)
    return {"email": email, "customer": cust["id"], "pro_id": pro_id}


def login(c, who):
    c.cookies.clear()
    assert c.post("/api/auth/login",
                  json={"email": who["email"], "password": PW}).status_code < 400


def draft(c, who, net, **extra):
    r = c.post("/api/invoices", json={
        "customer_id": who["customer"], "lines": [
            {"kind": "labor", "description": "Montage", "qty": 1, "unit": "h",
             "unit_price": net}], **extra})
    assert r.status_code == 201, r.text[:300]
    return r.json()["id"]


def issue(c, who, net, **extra):
    r = c.post(f"/api/invoices/{draft(c, who, net, **extra)}/issue",
               json={"service_date_start": TODAY.isoformat()})
    assert r.status_code == 200, r.text[:300]
    return r.json()


def backdated(c, who, net, day):
    """An issued invoice dated `day`, as an import writes historic ones."""
    inv = draft(c, who, net)
    c.portal.call(pg.execute, """
        update invoices i set status = 'issued', issue_date = $2::date,
               service_date_start = $2::date, due_date = $2::date + 14,
               net_total = t.net, vat_total = t.vat, gross_total = t.net + t.vat, labor_net = t.net
          from (select sum(net_amount) as net, sum(vat_amount) as vat
                  from invoice_lines where invoice_id = $1) t
         where i.id = $1""", inv, day)
    return inv


def snapshot(c, inv_id):
    s = c.portal.call(pg.fetchval, "select pro_snapshot from invoices where id = $1", inv_id)
    return json.loads(s) if isinstance(s, str) else s


def pdf_text(c, inv_id):
    r = c.get(f"/api/invoices/{inv_id}/pdf")
    assert r.status_code == 200, r.text[:200]
    return " ".join(" ".join(p.extract_text()
                             for p in PdfReader(io.BytesIO(r.content)).pages).split())


def watch(c, year=YEAR):
    r = c.get(f"/api/tax/kleinunternehmer?year={year}")
    assert r.status_code == 200, r.text[:200]
    return r.json()


with TestClient(entry.app) as c:
    A = new_pro(c, "Anna", "AT", "ATU12345678")
    B = new_pro(c, "Bert", "DE", "DE123456789")
    login(c, A)

    print("── 1. register details ──")
    c.portal.call(pg.execute, MIGRATION)
    check(True, "the migration runs a second time")
    before = issue(c, A, 100)["id"]
    check("Firmenbuch" not in pdf_text(c, before), "nothing filled in, nothing printed")
    check(watch(c) == {"applies": False, "country": "AT", "year": YEAR},
          "no limit watch without the flag")

    r = c.patch("/api/profile/pro", json={**OLD, "is_kleinunternehmer": True})
    check(r.status_code == 200 and all(r.json()[k] == v for k, v in OLD.items()), "saved")
    first = issue(c, A, 100)["id"]
    r = c.patch("/api/profile/pro", json={"register_number": "FN 222222b", "register_seat": "Graz",
                                          "legal_form": "  "})
    check(r.json()["legal_form"] is None, "a blank field is cleared")
    second = issue(c, A, 100)["id"]
    snap = snapshot(c, first)
    check({k: snap.get(k) for k in OLD} == OLD, "the issued invoice keeps every value it had")
    txt = pdf_text(c, first)
    check("FN 111111a" in txt and "Sitz: Wien" in txt and "FN 222222b" not in txt,
          "and prints them after the change")
    txt = pdf_text(c, second)
    check("FN 222222b" in txt and "Sitz: Graz" in txt and "Rechtsform" not in txt,
          "a new invoice prints the new ones")
    check("Firmenbuch" not in pdf_text(c, before), "an older invoice still prints none")
    r = c.post(f"/api/invoices/{first}/storno", json={"reason": "Test"})
    check(r.status_code == 201, f"Storno ({r.status_code})")
    sid = c.portal.call(pg.fetchval, "select id::text from invoices where storno_of_id = $1", first)
    check("FN 111111a" in pdf_text(c, sid), "its Storno carries the original's details")
    check(c.patch("/api/profile/pro", json={"register_number": "x" * 41}).status_code == 422,
          "an overlong number is refused")

    print("── 2. turnover, Austria ──")
    # Issued so far: 100 (with VAT, before the flag) + 100 − 100 + 100.
    w = watch(c)
    check(w["turnover"] == 200.0 and w["state"] == "ok" and w["basis"] == "invoiced",
          f"net, Storno deducted ({w['turnover']})")
    inv = draft(c, A, 1000)          # a discount comes from the quote; set here directly
    c.portal.call(pg.execute, "update invoices set discount_pct = 10 where id = $1", inv)
    r = c.post(f"/api/invoices/{inv}/issue", json={"service_date_start": TODAY.isoformat()})
    check(r.status_code == 200 and float(r.json()["net_total"]) == 900.0, "issued with 10 % off")
    check(watch(c)["turnover"] == 1100.0, f"the document discount counts ({watch(c)['turnover']})")
    job = c.post("/api/jobs", json={"customer_id": A["customer"], "title": "Fassade"}).json()["id"]
    issue(c, A, 300, type="abschlag", job_id=job)
    issue(c, A, 1000, type="schluss", job_id=job)
    check(watch(c)["turnover"] == 2100.0,
          f"Abschlag and Schlussrechnung count once ({watch(c)['turnover']})")
    draft(c, A, 50_000)
    check(watch(c)["turnover"] == 2100.0, "a draft does not count")
    c.post(f"/api/invoices/{second}/payments", json={"amount": 50, "method": "cash"})
    check(watch(c)["turnover"] == 2100.0, "a payment does not count in Austria")

    backdated(c, A, 55_000, date(YEAR - 1, 12, 31))
    w = watch(c)
    check(w["turnover"] == 2100.0 and w["previous_turnover"] == 55_000.0 and not w["previous_over"],
          "31 December belongs to the year before; exactly 55.000 is not over")
    backdated(c, A, 1, date(YEAR - 1, 1, 1))
    check(watch(c)["previous_over"] is True, "55.001 is")
    backdated(c, A, 41_900, date(YEAR, 1, 1))
    check(watch(c)["state"] == "near", "44.000: near")
    issue(c, A, 11_000.01)
    check(watch(c)["state"] == "tolerance", "55.000,01: over, within the 10 %")
    issue(c, A, 5_500)
    w = watch(c)
    check(w["turnover"] == 60_500.01 and w["state"] == "over", "60.500,01: over")
    check(c.portal.call(pg.fetchval, "select is_kleinunternehmer from pro_profiles where id = $1",
                        A["pro_id"]) is True, "the flag is left as it was")

    print("── 3. turnover, Germany; isolation ──")
    login(c, B)
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": True})
    w = watch(c)
    check(w["country"] == "DE" and w["turnover"] == 0 and w["previous_turnover"] == 0,
          "none of A's turnover")
    inv = issue(c, B, 30_000)["id"]
    check(watch(c)["turnover"] == 0, "an unpaid invoice does not count")
    r = c.post(f"/api/invoices/{inv}/payments",
               json={"amount": 25_000, "paid_on": TODAY.isoformat()})
    check(r.status_code == 201, f"payment ({r.status_code} {r.text[:100]})")
    w = watch(c)
    check(w["turnover"] == 25_000.0 and w["next_year"] == "near" and w["state"] == "ok",
          "25.000 received: near, not over")
    c.post(f"/api/invoices/{inv}/payments", json={"amount": 1, "paid_on": TODAY.isoformat()})
    check(watch(c)["next_year"] == "over", "25.001 received: over for next year")
    old = backdated(c, B, 500, date(YEAR - 1, 6, 1))
    c.portal.call(pg.execute, "insert into invoice_payments (invoice_id, amount, paid_on) "
                  "values ($1, 500, $2)", old, date(YEAR - 1, 12, 31))
    w = watch(c)
    check(w["turnover"] == 25_001.0 and w["previous_turnover"] == 500.0, "by payment date")
    c.cookies.clear()
    check(c.get("/api/tax/kleinunternehmer").status_code == 401, "signed out: 401")

    print("── 4. sums for the screens and the accountant ──")
    login(c, A)
    now = issue(c, A, 100, payment_terms_days=0)
    check(now["payment_terms_days"] == 0 and str(now["due_date"])[:10] == TODAY.isoformat(),
          "0 days to pay: due on the day of issue, not after 14")
    for gross, ded in ((120, True), (60.60, True), (24, False)):
        r = c.post("/api/tax/expenses", json={
            "expense_date": TODAY.isoformat(), "category": "Material", "gross_amount": gross,
            "vat_rate": 20, "vat_deductible": ded})
        check(r.status_code == 201, f"expense {gross} ({r.status_code})")
    d = c.get(f"/api/tax/expenses?year={YEAR}&limit=1").json()
    check(len(d["expenses"]) == 1 and d["total"] == 3 and d["sum_gross"] == 204.6
          and d["sum_input_vat"] == 30.1, "one row on the page, the sums of all three")
    e = c.get(f"/api/tax/eur?year={YEAR}").json()
    check(e["expenses_gross"] == 204.6 and e["expenses_net"] == 170.5, "EÜR: net and gross")
    token = c.post(f"/api/tax/accountant-share?year={YEAR}").json()["accountant_token"]
    c.cookies.clear()
    v = c.get(f"/api/tax/public/accountant/{token}").json()["ust_va"]
    want = c.portal.call(pg.fetchval, "select count(*) from invoices where pro_id = $1 and "
                         "status <> 'draft' and type <> 'storno' "
                         "and extract(year from issue_date) = $2", A["pro_id"], YEAR)
    check(want > 1 and sum(q["invoice_count"] for q in v.values()) == want,
          f"invoices counted as invoices ({want})")
    check(all(round(q["output_net"] + q["output_vat"], 2) == q["output_gross"]
              for q in v.values()), "gross is net plus VAT")

    print("── 5. erasure ──")
    c.portal.call(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 day' "
                  "where email = $1", A["email"])

    async def no_files(_pro_id):
        return {"files_deleted": 0, "files_kept": 0}
    privacy._erase_files = no_files
    c.portal.call(privacy.purge_due)
    row = c.portal.call(pg.fetchrow, "select managing_directors, register_number "
                        "from pro_profiles where id = $1", A["pro_id"])
    check(row["managing_directors"] is None and row["register_number"] == "FN 222222b",
          "the profile keeps no Geschäftsführer")
    check(snapshot(c, first)["managing_directors"] == "Erika Alt", "the issued invoice does")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILURE(S)"))
sys.exit(1 if fails else 0)
