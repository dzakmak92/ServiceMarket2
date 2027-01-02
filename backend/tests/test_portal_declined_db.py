"""An offer the customer declined stays on their page, against a scratch database.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_portal_declined_db.py

  · declined on the link: out of `quotes`, in `declined_quotes`, without the
    reason; a second "no" and a late "yes" are refused;
  · marked lost by the business: in neither list;
  · `has_tiers` is true only for an offer written in more than one tier.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the portal test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "portal-declined-test-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def line(price):
    return [{"description": "Anstrich", "kind": "labor", "qty": 10, "unit": "m2", "unit_price": price}]


with TestClient(entry.app) as c:
    email = f"declined-{os.getpid()}@qmodel-local.example.com"
    r = c.post("/api/auth/register", json={"email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        "trades": ["painting"], "country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
        "city": "Wien", "contact_person": "Test Betrieb", "company_name": "Testbetrieb", "lang": "de"})
    assert r.status_code < 400, r.text
    cust = c.post("/api/customers", json={"name": "Paula Fiktiv", "force": True}).json()
    cid = (cust.get("customer") or cust)["id"]

    def sent_quote(title):
        job = c.post("/api/jobs", json={"title": title, "customer_id": cid}).json()
        q = c.post("/api/quotes", json={"job_id": job["id"], "title": title, "lines": line(10)}).json()
        token = c.post(f"/api/quotes/{q['id']}/send", json={}).json()["share_token"]
        return job, q, token

    _, q, token = sent_quote("Vorzimmer")
    url = f"/api/portal/{token}"
    r = c.post(f"{url}/quotes/{q['id']}/reject", json={"reason": "Zu teuer", "name": "Paula Fiktiv"})
    check(r.status_code == 200, f"declined ({r.status_code})")
    page = c.get(url).json()
    closed = page["declined_quotes"]
    check(page["quotes"] == [] and [x["id"] for x in closed] == [q["id"]], "one closed card, nothing open")
    check("Zu teuer" not in str(closed) and not {"reject_reason", "lost_reason"} & set(closed[0]), "without the reason")
    check(c.post(f"{url}/quotes/{q['id']}/reject", json={}).status_code == 409, "a second no is refused")
    check(c.post(f"{url}/quotes/{q['id']}/accept", json={"name": "Paula Fiktiv"}).status_code >= 400, "a late yes is refused")

    _, q2, token2 = sent_quote("Stiegenhaus")
    r = c.post(f"/api/quotes/{q2['id']}/reject", json={"reason": "intern"})
    page = c.get(f"/api/portal/{token2}").json()
    check(r.status_code == 200 and not page["declined_quotes"] and "intern" not in str(page), "marked lost by the business: not shown")
    check(c.get(f"/api/quotes/{q2['id']}").json()["has_tiers"] is False, "one tier: has_tiers is false")

    job = c.post("/api/jobs", json={"title": "Fassade", "customer_id": cid}).json()
    r = c.post("/api/quotes/tiered", json={"job_id": job["id"], "basic": line(8), "premium": line(14)})
    check(all(c.get(f"/api/quotes/{x['id']}").json()["has_tiers"] for x in r.json()["quotes"]), "two tiers: has_tiers is true")

if fails:
    print(f"\n{len(fails)} FAILED")
    sys.exit(1)
print("\nALL PASS")
sys.exit(0)
