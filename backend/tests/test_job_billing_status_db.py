"""Two job-chain fixes, against a real database.

jobs-03  A Nachtrag of "450,50" typed in the job screen was read with
         Number(), saved at EUR 0 and could be sent to the customer. The
         screens now read German decimals; the API refuses a Nachtrag of
         EUR 0 or less on create, on correction and on send (422).

jobs-05  A job billed without a quote stayed `completed` ("Fertig – Rechnung
         erstellen") after its invoice was issued and even paid. The job now
         follows its invoices: issued → invoiced, paid off → closed, a Storno
         of the only invoice → completed again. Migration 079 repairs jobs
         already stuck.

Needs a scratch database with the migrations applied, like
test_data_safety_db.py, and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_job_billing_status_db.py
"""
from __future__ import annotations

import asyncio
import datetime as dt
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the job billing-status test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "job-billing-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

import asyncpg  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

MIGRATION = ROOT / "db" / "migrations" / "079_job_status_follows_invoices.sql"
CO_ZERO = ("Ein Nachtrag braucht einen Betrag über 0 €. Bitte tragen Sie den "
           "Nettobetrag ein (z. B. 450,50).")

# Onboarding with every catalogue trade: the trade lock (migration 091)
# would otherwise give a new test business no catalogue at all.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def sql(query: str, *args):
    """A statement on its own connection, outside the app's pool."""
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


def pro(c: TestClient) -> None:
    email = f"billing-{uuid.uuid4().hex[:10]}@example.com"
    c.headers.pop("Authorization", None)
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Billing Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": "AT", "address": "Probeweg 5", "postal_code": "1100",
        "city": "Wien", "contact_person": "Billing Test", "company_name": "Probe Bau"})
    assert r.status_code in (200, 201), r.text
    # What an invoice needs before it can be issued.
    r = c.patch("/api/profile/pro", json={"vat_id": "ATU12345678",
                                          "bank_iban": "AT611904300234573201"})
    assert r.status_code == 200, r.text


def zero_nachtrag(c: TestClient) -> None:
    print("── jobs-03: a Nachtrag of nothing ──")
    pro(c)
    r = c.post("/api/jobs", json={"title": "Dachausbau", "mode": "project"})
    jid = (r.json().get("job") or r.json())["id"]
    url = f"/api/jobs/{jid}/change-orders"

    # What the job screen sent for "450,50": Number("450,50") || 0.
    r = c.post(url, json={"title": "Zusätzliche Steckdosen",
                          "items": [{"description": "Zusätzliche Steckdosen",
                                     "qty": 1, "unit_net": 0}]})
    check(r.status_code == 422 and r.json().get("detail") == CO_ZERO,
          f"a EUR 0 Nachtrag is refused on create -> {r.status_code} {r.json().get('detail')}")
    r = c.post(url, json={"title": "ohne Betrag"})
    check(r.status_code == 422, f"one with no amount at all -> {r.status_code}")
    r = c.post(url, json={"title": "Gutschrift?", "net_amount": -10})
    check(r.status_code == 422, f"a negative one -> {r.status_code}")
    rows = c.get(url).json()["change_orders"]
    check(rows == [], f"nothing was saved ({len(rows)} rows)")

    r = c.post(url, json={"title": "Zusätzliche Steckdosen",
                          "items": [{"description": "Zusätzliche Steckdosen",
                                     "qty": 1, "unit_net": 450.5}]})
    co = r.json()
    check(r.status_code == 201 and float(co["net_amount"]) == 450.5,
          f"450,50 read correctly is saved as 450.50 -> {co.get('net_amount')}")
    r = c.patch(f"{url}/{co['id']}", json={"net_amount": 0})
    check(r.status_code == 422, f"a correction to EUR 0 is refused -> {r.status_code}")

    # A zero draft saved before this fix must not reach the customer either.
    legacy = sql("insert into change_orders (job_id, co_number, title, net_amount, vat_rate) "
                 "values ($1, 'CO-90', 'alt', 0, 20) returning id::text", jid)[0]["id"]
    r = c.post(f"{url}/{legacy}/send")
    check(r.status_code == 422 and r.json().get("detail") == CO_ZERO,
          f"an old EUR 0 draft is refused on send -> {r.status_code}")
    status = sql("select status::text as s from change_orders where id = $1", legacy)[0]["s"]
    check(status == "draft", f"and stays a draft ({status})")

    r = c.post(f"{url}/{co['id']}/send")
    check(r.status_code == 200 and r.json()["status"] == "sent", "450,50 is sent")
    r = c.post(f"{url}/{co['id']}/send")
    check(r.status_code == 409, f"sending twice is still a 409, not a 422 -> {r.status_code}")


def _job(c: TestClient, cust_id: str, title: str) -> str:
    r = c.post("/api/jobs", json={
        "title": title, "mode": "simple", "customer_id": cust_id,
        "site_address": "Probeweg 9", "site_postal_code": "1100",
        "site_city": "Wien", "site_country": "AT"})
    jid = (r.json().get("job") or r.json())["id"]
    for st in ("accepted", "in_progress"):
        assert c.patch(f"/api/jobs/{jid}/status", json={"status": st}).status_code == 200
    return jid


def _status(c: TestClient, jid: str) -> str:
    j = c.get(f"/api/jobs/{jid}").json()
    return (j.get("job") or j)["status"]


def _notices(c: TestClient) -> list:
    return c.get("/api/notifications").json()["notifications"]


def _issue(c: TestClient, inv_id: str, amount: float = 130.0) -> dict:
    c.put(f"/api/invoices/{inv_id}/lines", json={"lines": [
        {"description": "Arbeitszeit", "qty": 1, "unit": "psch",
         "unit_price": amount, "kind": "labor"}]})
    r = c.post(f"/api/invoices/{inv_id}/issue",
               json={"service_date_start": dt.date.today().isoformat()})
    assert r.status_code == 200, r.text
    return r.json()


def phone_job(c: TestClient) -> None:
    print("\n── jobs-05: a job billed without a quote ──")
    pro(c)
    r = c.post("/api/customers", json={
        "name": "Frau Beispiel", "address": "Probeweg 9", "postal_code": "1100",
        "city": "Wien", "country": "AT", "force": True})
    cust = (r.json().get("customer") or r.json())["id"]

    jid = _job(c, cust, "Wasserhahn tauschen")
    r = c.post(f"/api/jobs/{jid}/complete").json()
    check(r["job"]["status"] == "completed" and not (r["invoice"] or {}).get("lines"),
          "complete draws an empty draft and the job is completed")
    waiting = c.get("/api/jobs/counts").json()["awaiting_invoice"]
    check(waiting == 1, f"it waits for an invoice ({waiting})")

    inv = _issue(c, r["invoice"]["id"])
    check(_status(c, jid) == "invoiced", f"issued → invoiced ({_status(c, jid)})")
    waiting = c.get("/api/jobs/counts").json()["awaiting_invoice"]
    check(waiting == 0, f"and no longer waits for an invoice ({waiting})")

    pay = c.post(f"/api/invoices/{inv['id']}/payments", json={"amount": 50, "method": "transfer"})
    check(pay.status_code == 201, "a part payment")
    check(_status(c, jid) == "invoiced", f"part paid → still invoiced ({_status(c, jid)})")
    c.post(f"/api/invoices/{inv['id']}/mark-paid")
    check(_status(c, jid) == "closed", f"paid in full → closed ({_status(c, jid)})")

    pays = c.get(f"/api/invoices/{inv['id']}").json().get("payments") or []
    last = pays[-1]["id"] if pays else None
    if last:
        c.delete(f"/api/invoices/{inv['id']}/payments/{last}")
        check(_status(c, jid) == "invoiced",
              f"a payment removed → owed again, invoiced ({_status(c, jid)})")
        c.post(f"/api/invoices/{inv['id']}/mark-paid")
        check(_status(c, jid) == "closed", "paid again → closed")

    # An extra agreed after the job was paid off. A closed job's portal takes
    # no decisions, so sending it opens the job again; a rejection closes it.
    share = (c.get(f"/api/jobs/{jid}").json().get("job") or {}).get("share_token") \
        or c.get(f"/api/jobs/{jid}").json().get("share_token")
    for decision, after in (("reject", "closed"), ("approve", "invoiced")):
        co = c.post(f"/api/jobs/{jid}/change-orders", json={
            "title": "Zweiter Wasserhahn", "net_amount": 80}).json()
        c.post(f"/api/jobs/{jid}/change-orders/{co['id']}/send")
        check(_status(c, jid) == "invoiced",
              f"a Nachtrag sent on a paid-off job opens it again ({_status(c, jid)})")
        c.headers, saved = {}, dict(c.headers)
        r = c.post(f"/api/portal/{share}/change-orders/{co['id']}/{decision}",
                   json={"name": "Frau Beispiel",
                         **({"reason": " Zu teuer "} if decision == "reject" else {})})
        c.headers = saved
        check(r.status_code == 200, f"the customer can {decision} it -> {r.status_code}")
        if decision == "reject":
            check(any("Begründung: Zu teuer" in (n.get("body") or "") for n in _notices(c)),
                  "the reason reaches the business with the notice")
        check(_status(c, jid) == after, f"after {decision}: {after} ({_status(c, jid)})")

    r = c.post(f"/api/invoices/{inv['id']}/storno", json={"reason": "falscher Betrag"})
    check(r.status_code == 201, "the invoice is cancelled by a Storno")
    check(_status(c, jid) == "completed",
          f"→ completed again, so the corrected invoice can follow ({_status(c, jid)})")

    # Billed outside the app and marked invoiced by hand: a Nachtrag sent on
    # it does not second-guess the pro and drag it back to completed.
    jid3 = _job(c, cust, "Extern abgerechnet")
    c.post(f"/api/jobs/{jid3}/complete")
    c.patch(f"/api/jobs/{jid3}/status", json={"status": "invoiced"})
    co = c.post(f"/api/jobs/{jid3}/change-orders", json={"title": "Extra", "net_amount": 40}).json()
    c.post(f"/api/jobs/{jid3}/change-orders/{co['id']}/send")
    check(_status(c, jid3) == "invoiced",
          f"a job invoiced by hand stays invoiced ({_status(c, jid3)})")

    # An Abschlag bills part of the job, not the job.
    jid2 = _job(c, cust, "Bad fliesen")
    c.post(f"/api/jobs/{jid2}/complete")
    r = c.post(f"/api/invoices", json={"job_id": jid2, "customer_id": cust, "type": "abschlag"})
    if r.status_code in (200, 201):
        ab = r.json().get("invoice") or r.json()
        _issue(c, ab["id"], 100.0)
        check(_status(c, jid2) == "completed",
              f"an Abschlag alone leaves the job completed ({_status(c, jid2)})")
    else:
        print(f"  note  an Abschlag could not be drafted here ({r.status_code}); skipped")


def migration_079(c: TestClient) -> None:
    print("\n── 079: jobs already stuck ──")
    pro(c)
    r = c.post("/api/customers", json={
        "name": "Herr Alt", "address": "Altweg 1", "postal_code": "1100",
        "city": "Wien", "country": "AT", "force": True})
    cust = (r.json().get("customer") or r.json())["id"]
    ids = {}
    for key, pay in (("issued", False), ("paid", True), ("invoiced_paid", True)):
        jid = _job(c, cust, f"Alt {key}")
        inv = c.post(f"/api/jobs/{jid}/complete").json()["invoice"]
        inv = _issue(c, inv["id"])
        if pay:
            c.post(f"/api/invoices/{inv['id']}/mark-paid")
        ids[key] = jid
    storno_job = _job(c, cust, "Alt storniert")
    inv = c.post(f"/api/jobs/{storno_job}/complete").json()["invoice"]
    inv = _issue(c, inv["id"])
    r = c.post(f"/api/invoices/{inv['id']}/storno", json={"reason": "doppelt erfasst"})
    assert r.status_code == 201, r.text

    # Where the old code left them.
    sql("update jobs set status = 'completed' where id = any($1::uuid[])",
        [ids["issued"], ids["paid"]])
    sql("update jobs set status = 'invoiced' where id = $1::uuid", ids["invoiced_paid"])
    migration = MIGRATION.read_text()
    sql(migration)
    got = {k: _status(c, v) for k, v in ids.items()}
    check(got == {"issued": "invoiced", "paid": "closed", "invoiced_paid": "closed"},
          f"079 moves them on: {got}")
    check(_status(c, storno_job) == "completed",
          f"a job whose only invoice was cancelled stays completed ({_status(c, storno_job)})")
    sql(migration)
    again = {k: _status(c, v) for k, v in ids.items()}
    check(again == got, "and running it again changes nothing")


def double_tap(c: TestClient) -> None:
    """Two taps on "Fertig" that reach the server together: one invoice."""
    print("\n── two taps on Fertig ──")
    from concurrent.futures import ThreadPoolExecutor
    from repositories import quotes as quotes_repo
    pro(c)
    r = c.post("/api/customers", json={
        "name": "Herr Muster", "address": "Musterweg 7", "postal_code": "4020",
        "city": "Linz", "country": "AT", "force": True})
    cust = (r.json().get("customer") or r.json())["id"]
    r = c.post("/api/jobs", json={"title": "Anruf ohne Baustelle", "customer_id": cust})
    row = next(j for j in c.get("/api/jobs").json()["jobs"] if j["title"] == "Anruf ohne Baustelle")
    check((row["customer_address"], row["customer_postal_code"], row["customer_city"])
          == ("Musterweg 7", "4020", "Linz"), "the job list carries the customer's whole address")

    # Hold each request between "no draft yet" and the insert, where the
    # second one used to slip in.
    looked = quotes_repo._open_draft

    async def slow(*a):
        row = await looked(*a)
        await asyncio.sleep(0.3)
        return row

    quotes_repo._open_draft = slow
    try:
        for path in ("complete", "draft-invoice"):
            jid = _job(c, cust, f"Doppelt {path}")
            with ThreadPoolExecutor(3) as pool:
                got = list(pool.map(lambda _: c.post(f"/api/jobs/{jid}/{path}"), range(3)))
            n = sql("select count(*) as n from invoices where job_id = $1::uuid", jid)[0]["n"]
            ids = {(g.json().get("invoice") or g.json()).get("id") for g in got}
            check(n == 1 and len(ids) == 1 and all(g.status_code in (200, 201) for g in got),
                  f"{path}: three at once make one draft, and all get it ({n}, "
                  f"{[g.status_code for g in got]})")
    finally:
        quotes_repo._open_draft = looked

    # Finished and billed already, draft still open: the draft is the answer.
    jid = _job(c, cust, "Zweiter Tipp später")
    first = c.post(f"/api/jobs/{jid}/complete").json()["invoice"]["id"]
    sql("update jobs set status = 'invoiced' where id = $1::uuid", jid)
    r = c.post(f"/api/jobs/{jid}/complete")
    check(r.status_code == 201 and r.json()["invoice"]["id"] == first,
          f"a late second tap opens the same draft -> {r.status_code}")


def main() -> int:
    with TestClient(entry.app) as c:
        zero_nachtrag(c)
        phone_job(c)
        migration_079(c)
        double_tap(c)
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
