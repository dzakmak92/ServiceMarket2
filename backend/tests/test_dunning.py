"""Dunning: overdue becomes a state, reminders are recorded.

Needs a scratch database (it switches the invoice immutability trigger off
for one UPDATE to backdate a due date):

    DATABASE_URL=postgresql://…/scratch python3 tests/test_dunning.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the dunning test")
    sys.exit(0)
os.environ.setdefault("JWT_SECRET", "dunning-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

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


def _backdate(invoice_id: str, days: int) -> None:
    import asyncpg

    async def go():
        c = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            await c.execute("alter table invoices disable trigger invoices_immutable")
            await c.execute(f"update invoices set due_date = current_date - {int(days)} "
                            "where id = $1", invoice_id)
            await c.execute("alter table invoices enable trigger invoices_immutable")
        finally:
            try:
                await asyncio.wait_for(c.close(), 3)
            except Exception:
                pass
    asyncio.run(go())


def _resend_days_ago(invoice_id: str, days: int) -> None:
    """Move the invoice's recorded reminders back in time."""
    import asyncpg

    async def go():
        c = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            await c.execute(f"update invoice_reminders set sent_on = sent_on - {int(days)} "
                            "where invoice_id = $1", invoice_id)
        finally:
            try:
                await asyncio.wait_for(c.close(), 3)
            except Exception:
                pass
    asyncio.run(go())


def main() -> int:
    with TestClient(entry.app) as c:
        email = f"dun-{uuid.uuid4().hex[:10]}@example.com"
        c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": "Dun Test",
            "accepted_terms": True, "accepted_privacy": True})
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        c.post("/api/auth/onboarding", json={
            "country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
            "city": "Wien", "contact_person": "Ali Test", "company_name": "Dun Bau"})
        c.patch("/api/profile/pro", json={"vat_id": "ATU12345678"})
        cust = c.post("/api/customers", json={
            "name": "Säumig", "address": "Gasse 2", "postal_code": "1020",
            "city": "Wien", "country": "AT"}).json()["customer"]["id"]
        inv = c.post("/api/invoices", json={
            "customer_id": cust, "service_date_start": date.today().isoformat(),
            "lines": [{"description": "Arbeit", "qty": 1, "unit_price": 100}]}).json()
        c.post(f"/api/invoices/{inv['id']}/issue", json={})
        _backdate(inv["id"], 20)

        print("── unpaid past its due date reads as overdue ──")
        rows = c.get("/api/invoices").json()["invoices"]
        check(rows[0]["payment_state"] == "overdue", f"list says overdue ({rows[0]['payment_state']})")
        rows = c.get("/api/invoices", params={"payment_state": "overdue"}).json()["invoices"]
        check(len(rows) == 1, "and the overdue filter finds it")

        print("── the first reminder is the friendly one, however late ──")
        _backdate(inv["id"], 40)
        od = c.get("/api/invoices/overdue").json()["invoices"][0]
        check(od["next_reminder_level"] == "reminder" and od["reminder_level_now"] == "reminder",
              f"40 days late, nothing sent: Zahlungserinnerung ({od['reminder_level_now']})")
        for lvl in ("first", "second"):
            r = c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": lvl})
            check(r.status_code == 409, f"{lvl} without the earlier level is refused ({r.status_code})")
        _backdate(inv["id"], 20)

        print("── reminders are recorded, once per level and day ──")
        r = c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "reminder", "channel": "copy"})
        check(r.status_code == 201, f"recorded ({r.status_code})")
        r = c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "reminder", "channel": "email"})
        check(len(r.json()["reminders"]) == 1, "a repeat the same day is not a second reminder")
        od = c.get("/api/invoices/overdue").json()["invoices"][0]
        check(od["last_reminder_level"] == "reminder" and od["reminder_count"] == 1,
              "the dunning list knows what was sent")
        check(c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "bogus"}).status_code == 422,
              "unknown level refused")

        print("── the next level waits for the last text's deadline ──")
        check(od["next_reminder_level"] == "first" and od["reminder_level_now"] == "reminder"
              and od["next_reminder_from"] is not None,
              f"1. Mahnung opens later ({od['next_reminder_from']}), the reminder is offered again")
        r = c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "first"})
        check(r.status_code == 409 and "frühestens" in r.json().get("detail", ""),
              f"1. Mahnung the same day refused in German ({r.status_code})")
        _resend_days_ago(inv["id"], 8)
        od = c.get("/api/invoices/overdue").json()["invoices"][0]
        check(od["reminder_level_now"] == "first" and od["next_reminder_from"] is None,
              "8 days later the 1. Mahnung is open")
        r = c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "first", "channel": "email"})
        check(r.status_code == 201, f"and can be recorded ({r.status_code})")
        od = c.get("/api/invoices/overdue").json()["invoices"][0]
        check(od["last_reminder_level"] == "first" and od["last_reminder_undoable"],
              "marked today, so it can be taken back")

        print("── a mistaken 'als gesendet' can be undone the same day ──")
        r = c.delete(f"/api/invoices/{inv['id']}/reminders/{od['last_reminder_id']}")
        check(r.status_code == 200 and [x["level"] for x in r.json()["reminders"]] == ["reminder"],
              f"undone ({r.status_code})")
        old = c.get(f"/api/invoices/{inv['id']}/reminders").json()["reminders"][0]["id"]
        check(c.delete(f"/api/invoices/{inv['id']}/reminders/{old}").status_code == 404,
              "an older reminder is history and stays")
        check(c.delete(f"/api/invoices/{inv['id']}/reminders/not-a-uuid").status_code == 404,
              "a malformed id is a 404, not a 500")

        print("── once paid, no more reminders ──")
        c.post(f"/api/invoices/{inv['id']}/mark-paid")
        check(c.get(f"/api/invoices/{inv['id']}").json()["payment_state"] == "paid", "paid")
        check(c.post(f"/api/invoices/{inv['id']}/reminders", json={"level": "first"}).status_code == 409,
              "a reminder on a paid invoice is refused")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
