"""The Kunden figures (GET /api/customers/figures, /{id}/activity) against a
real database.

  paid_year   money received this year only, by payment date
  open        what RECEIVABLE_SQL counts: no draft, no Storno, no cancelled
  overdue     the open part past its due date
  running     agreed jobs not invoiced: contract amount, else the accepted
              quote's gross; recurring visits left out
  pay_days    issue date to last payment, over invoices paid in full
  next step   the most pressing job, the soonest-due invoice, the open quote
  scope       another business's customer is not counted and not readable

Needs a scratch database (the PGlite snapshot) and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_customer_figures_db.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the customer-figures test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "customer-figures-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

import asyncpg  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def sql(query: str, *args):
    async def run():
        con = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            return await con.fetch(query, *args)
        finally:
            try:
                await asyncio.wait_for(con.close(), 3)
            except Exception:
                pass
    return asyncio.run(run())


def login(c: TestClient, tag: str) -> str:
    email = f"{tag}-{uuid.uuid4().hex[:10]}@example.com"
    c.headers.pop("Authorization", None)
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Figures Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    r = c.post("/api/auth/onboarding", json={
        "trades": ["painting"], "country": "AT", "address": "Probeweg 5", "postal_code": "4020",
        "city": "Linz", "contact_person": "Figures Test", "company_name": "Probe Maler"})
    assert r.status_code in (200, 201), r.text
    return sql("select p.id from pro_profiles p join users u on u.id = p.user_id "
               "where u.email = $1", email)[0]["id"]


def customer(c: TestClient, name: str, **extra) -> str:
    r = c.post("/api/customers", json={"name": name, "city": "Linz", "force": True, **extra})
    assert r.status_code == 201, r.text
    return r.json()["customer"]["id"]


def invoice(pro, cust, gross, *, issued: date, due: date, **kw) -> str:
    cols = {"pro_id": pro, "customer_id": cust, "status": kw.get("status", "issued"),
            "type": kw.get("type", "standard"), "issue_date": issued,
            "service_date_start": issued, "due_date": due,
            "net_total": round(gross / 1.2, 2), "vat_total": round(gross - gross / 1.2, 2),
            "gross_total": gross}
    if kw.get("cancelled"):
        cols["cancelled_at"] = issued
    names = ", ".join(cols)
    marks = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    return sql(f"insert into invoices ({names}) values ({marks}) returning id",
               *cols.values())[0]["id"]


def pay(inv, amount, on: date) -> None:
    sql("insert into invoice_payments (invoice_id, amount, paid_on) values ($1, $2, $3)",
        inv, amount, on)


def job(pro, cust, status, *, mode="simple", amount=None, title="Arbeit") -> str:
    return sql("insert into jobs (pro_id, customer_id, status, mode, title, contract_amount) "
               "values ($1, $2, $3::job_status, $4::job_mode, $5, $6) returning id",
               pro, cust, status, mode, title, amount)[0]["id"]


def quote(pro, job_id, cust, status, gross) -> str:
    return sql("insert into quotes (pro_id, job_id, customer_id, status, gross_total, net_total, "
               "sent_at, decided_at) values ($1, $2, $3, $4::quote_status, $5, $6, now(), "
               "case when $4 = 'accepted' then now() end) returning id",
               pro, job_id, cust, status, gross, round(gross / 1.2, 2))[0]["id"]


def main() -> int:
    spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    today = date.today()
    year = today.year
    with TestClient(entry.app) as c:
        other = login(c, "fig-other")
        stranger = customer(c, "Fremde Kundin")
        invoice(other, stranger, 999.0, issued=today, due=today + timedelta(days=14))

        pro = login(c, "fig")
        a = customer(c, "Hausverwaltung Probe", type="business")
        b = customer(c, "Fam. Leer")

        # Money in: one payment this year, one last year (not counted).
        paid = invoice(pro, a, 1200.0, issued=date(year - 1, 12, 1), due=date(year - 1, 12, 31))
        pay(paid, 200.0, date(year - 1, 12, 20))
        pay(paid, 1000.0, date(year, 1, 5))
        # Open: one overdue, one not yet due, one draft, one Storno, one cancelled.
        late = invoice(pro, a, 500.0, issued=today - timedelta(days=40), due=today - timedelta(days=10))
        # Never before 1 January: in the first days of a year "five days ago"
        # is last year's money.
        pay(late, 100.0, max(today - timedelta(days=5), date(year, 1, 1)))
        invoice(pro, a, 300.0, issued=today, due=today + timedelta(days=20))
        invoice(pro, a, 0.0, issued=today, due=today, status="draft")
        invoice(pro, a, -50.0, issued=today, due=today, type="storno")
        invoice(pro, a, 700.0, issued=today, due=today - timedelta(days=3), cancelled=True)

        # Running: contract amount; accepted quote's gross when there is none;
        # a lead and a recurring visit are not running.
        run = job(pro, a, "in_progress", amount=2000.0, title="Stiegenhaus")
        done = job(pro, a, "completed", title="Keller")
        quote(pro, done, a, "accepted", 480.0)
        job(pro, a, "lead", title="Anfrage Fassade")
        job(pro, a, "scheduled", mode="recurring", amount=999.0, title="Wartung")
        ask = job(pro, a, "quoted", title="Hof")
        open_q = quote(pro, ask, a, "sent", 360.0)
        sql("insert into recurring_contracts (pro_id, customer_id, title, cadence, starts_on) "
            "values ($1, $2, 'Hausbetreuung', 'monthly', current_date)", pro, a)

        print("── GET /api/customers/figures ──")
        r = c.get("/api/customers/figures")
        check(r.status_code == 200, f"figures -> {r.status_code}")
        body = r.json()
        f = body["customers"].get(str(a)) or {}
        check(body["year"] == year, f"this year ({body['year']})")
        check(abs(f.get("paid_year", 0) - 1100.0) < 0.01,
              f"paid this year only (1000 + 100, not last year's 200): {f.get('paid_year')}")
        check(abs(f.get("open", 0) - 700.0) < 0.01 and f.get("open_n") == 2,
              f"open = 400 + 300, no draft/Storno/cancelled: {f.get('open')} / {f.get('open_n')}")
        check(abs(f.get("overdue", 0) - 400.0) < 0.01 and f.get("overdue_n") == 1,
              f"overdue = the late one: {f.get('overdue')}")
        check(abs(f.get("running", 0) - 2480.0) < 0.01 and f.get("running_n") == 2,
              f"running = 2000 + accepted 480, no lead/recurring: {f.get('running')} / {f.get('running_n')}")
        check(f.get("pay_days") == (date(year, 1, 5) - date(year - 1, 12, 1)).days and f.get("pay_n") == 1,
              f"pays in {f.get('pay_days')} days over {f.get('pay_n')} invoice")
        check(f.get("recurring_n") == 1 and f.get("lead_n") == 1, "one contract, one lead")
        check((f.get("job") or {}).get("id") == str(run), "next job is the one in progress")
        check((f.get("invoice") or {}).get("id") == str(late) and f["invoice"]["overdue"],
              "next invoice is the overdue one")
        check((f.get("quote") or {}).get("id") == str(open_q), "the open quote")
        check(str(b) not in body["customers"], "a customer with nothing booked has no row")
        check(str(stranger) not in body["customers"], "another business's customer is not counted")
        n = body["counts"]
        check(n["total"] == 2 and n["business"] == 1 and n["private"] == 1 and n["new_year"] == 2,
              f"counts {n}")

        print("── GET /api/customers/{id}/activity ──")
        r = c.get(f"/api/customers/{a}/activity")
        check(r.status_code == 200, f"activity -> {r.status_code}")
        act = r.json()
        check(len(act["quotes"]) == 2, f"both quotes: {len(act['quotes'])}")
        check(len(act["payments"]) == 3, f"three payments: {len(act['payments'])}")
        by = {y["year"]: y["paid"] for y in act["paid_by_year"]}
        check(abs(by.get(year - 1, 0) - 200) < 0.01 and abs(by.get(year, 0) - 1100) < 0.01,
              f"paid by year {by}")
        check(len(act["contracts"]) == 1 and act["contracts"][0]["title"] == "Hausbetreuung",
              "the contract")
        check(abs(act["figures"]["open"] - 700.0) < 0.01, "the same figures for one customer")
        r = c.get(f"/api/customers/{b}/activity")
        check(r.status_code == 200 and r.json()["figures"]["open"] == 0
              and r.json()["figures"]["job"] is None, "an empty customer has blank figures")
        r = c.get(f"/api/customers/{stranger}/activity")
        check(r.status_code == 404, f"another business's customer -> {r.status_code}")
        r = c.get(f"/api/customers/{a}")
        check(r.status_code == 200, "/{id} still answers beside /figures")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
