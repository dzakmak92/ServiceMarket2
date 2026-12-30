"""USt-VA output VAT across an invoice's life, against a real database.

The return summed raw invoice lines, so it reported VAT on document
discounts the customer never paid, and counted a job's revenue twice once a
Schlussrechnung followed its Abschlagsrechnungen. This walks one pro through
each case and checks the return after every step.

Like test_e2e_journey.py it needs a scratch database and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_ustva_lifecycle.py

Every figure is issued today, so all of it lands in the current quarter of a
brand-new pro and nothing else in the database can move the totals.
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the USt-VA lifecycle test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "ustva-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


TODAY = date.today().isoformat()
Q = (date.today().month - 1) // 3 + 1


def main() -> int:
    with TestClient(entry.app) as c:
        email = f"ustva-{uuid.uuid4().hex[:10]}@example.com"
        r = c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": "USt Test",
            "accepted_terms": True, "accepted_privacy": True})
        assert r.status_code in (200, 201), r.text
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        r = c.post("/api/auth/onboarding", json={
            "country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
            "city": "Wien", "contact_person": "Ali Test", "company_name": "Test Bau"})
        assert r.status_code in (200, 201), r.text
        c.patch("/api/profile/pro", json={"vat_id": "ATU12345678"})
        cust = c.post("/api/customers", json={
            "name": "Erika Muster", "address": "Gasse 2", "postal_code": "1020",
            "city": "Wien", "country": "AT"}).json()["customer"]["id"]
        job = c.post("/api/jobs", json={"title": "Bad", "customer_id": cust}).json()
        job = (job.get("job") or job)["id"]

        def issued(lines, **extra):
            body = {"customer_id": cust, "service_date_start": TODAY, "lines": lines, **extra}
            inv = c.post("/api/invoices", json=body).json()
            if "discount_pct" in extra:
                # Not a field of POST /invoices; set the way a quote carries it.
                _set_discount(inv["id"], extra["discount_pct"])
            r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
            assert r.status_code == 200, r.text
            return r.json()

        def ustva():
            r = c.get("/api/tax/ust-va", params={"year": date.today().year, "quarter": Q})
            assert r.status_code == 200, r.text
            return r.json()

        def line(net, rate=20):
            return {"description": "Arbeit", "qty": 1, "unit": "pcs",
                    "unit_price": net, "kind": "labor",
                    "tax_treatment": "standard" if rate == 20 else "reduced"}

        print("── a 10 % document discount is not taxed ──")
        inv = issued([line(100), line(100, 10)], discount_pct=10)
        check(float(inv["vat_total"]) == 27.0, f"the invoice itself: VAT 27,00 ({inv['vat_total']})")
        u = ustva()
        check(u["output_net"] == 180.0 and u["output_vat"] == 27.0,
              f"the return matches it: net 180 / VAT 27 ({u['output_net']} / {u['output_vat']})")

        print("\n── a Storno nets its invoice out ──")
        wrong = issued([line(100)])
        r = c.post(f"/api/invoices/{wrong['id']}/storno", json={"reason": "Doppelt verrechnet"})
        check(r.status_code == 201, f"stornoed -> {r.status_code}")
        u = ustva()
        check(u["output_net"] == 180.0 and u["output_vat"] == 27.0,
              f"invoice + Storno leave the return unchanged ({u['output_net']} / {u['output_vat']})")

        print("\n── Abschlag then Schluss: the job is taxed once ──")
        issued([line(300)], job_id=job, type="abschlag")
        u = ustva()
        check(u["output_vat"] == 87.0, f"the Abschlag adds 60 ({u['output_vat']})")
        final = issued([line(1000)], job_id=job, type="schluss")
        check(float(final["prior_payments_net"]) == 300.0, "the Schluss deducted the Abschlag")
        u = ustva()
        check(u["output_net"] == 1180.0 and u["output_vat"] == 227.0,
              f"the Schluss adds 1000 − 300: net 1180 / VAT 227 "
              f"({u['output_net']} / {u['output_vat']})")

        print("\n── cancelling the Schluss leaves the Abschlag in the return ──")
        r = c.post(f"/api/invoices/{final['id']}/storno", json={"reason": "Falscher Betrag"})
        check(r.status_code == 201, f"stornoed -> {r.status_code}")
        u = ustva()
        check(u["output_net"] == 480.0 and u["output_vat"] == 87.0,
              f"net 480 / VAT 87 ({u['output_net']} / {u['output_vat']})")

        r = c.get("/api/tax/dashboard", params={"year": date.today().year})
        check(r.status_code == 200 and r.json()["ust_due_this_quarter"] == 87.0,
              f"and the dashboard's 'USt fällig' says the same "
              f"({r.json().get('ust_due_this_quarter')})")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


def _set_discount(invoice_id: str, pct: float) -> None:
    """The document discount arrives from the accepted quote, which this test
    does not build; it is written onto the draft directly instead."""
    import asyncio
    import asyncpg

    async def run():
        con = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            await con.execute("update invoices set discount_pct = $2 where id = $1",
                              uuid.UUID(invoice_id), pct)
        finally:
            try:
                await asyncio.wait_for(con.close(), 3)
            except Exception:  # noqa: BLE001
                pass
    asyncio.run(run())


if __name__ == "__main__":
    raise SystemExit(main())
