"""A German pro's job is not "work in Austria", against a real database.

`jobs.site_country` defaulted to 'AT' for everyone and no screen sets it, so
once issue() began refusing work on a property abroad, every German pro whose
job had a site address (lead capture fills it in) was refused every invoice.
Migration 030 takes the default from the pro's country.

Needs a scratch database with the migrations applied, like
test_ustva_lifecycle.py, and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_job_site_country.py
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
    print("SKIP: set DATABASE_URL to a scratch database to run the site-country test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "site-country-local-only-not-a-secret")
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


def pro(c: TestClient, country: str) -> None:
    email = f"site-{uuid.uuid4().hex[:10]}@example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Site Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    r = c.post("/api/auth/onboarding", json={
        "country": country, "address": "Hauptstr. 1",
        "postal_code": "80331" if country == "DE" else "1100",
        "city": "München" if country == "DE" else "Wien",
        "contact_person": "Site Test", "company_name": "Site Bau"})
    assert r.status_code in (200, 201), r.text


def main() -> int:
    with TestClient(entry.app) as c:
        print("── a German pro's lead with a site address ──")
        pro(c, "DE")
        c.patch("/api/profile/pro", json={"tax_number": "12/345/67890"})
        # What LeadCapturePage sends: a site address and no country.
        r = c.post("/api/jobs/from-lead", json={
            "title": "Bad", "site_address": "Hauptstr. 1",
            "site_postal_code": "80331", "site_city": "München",
            "customer": {"name": "Erika Muster", "address": "Hauptstr. 1",
                         "postal_code": "80331", "city": "München", "country": "DE"}})
        check(r.status_code == 201, f"lead captured -> {r.status_code}")
        job = r.json()["job"]
        check(job["site_country"] == "DE", f"the site is in DE ({job['site_country']})")

        inv = c.post("/api/invoices", json={
            "customer_id": job["customer_id"], "job_id": job["id"],
            "service_date_start": date.today().isoformat(),
            "lines": [{"description": "Arbeit", "qty": 1, "unit_price": 100}]}).json()
        r = c.get(f"/api/invoices/{inv['id']}/readiness")
        check(r.status_code == 200 and r.json()["blocked"] is None and r.json()["ready"],
              f"readiness is not blocked ({r.json()})")
        r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
        check(r.status_code == 200, f"and the invoice issues -> {r.status_code} {r.text[:200]}")

        print("\n── an explicit foreign site is still refused ──")
        r = c.post("/api/jobs/from-lead", json={
            "title": "Salzburg", "site_city": "Salzburg", "site_country": "AT",
            "customer": {"name": "Hans Huber", "address": "Gasse 1",
                         "postal_code": "5020", "city": "Salzburg", "country": "AT"}})
        job = r.json()["job"]
        check(job["site_country"] == "AT", "a stated country is kept")
        inv = c.post("/api/invoices", json={
            "customer_id": job["customer_id"], "job_id": job["id"],
            "service_date_start": date.today().isoformat(),
            "lines": [{"description": "Arbeit", "qty": 1, "unit_price": 100}]}).json()
        r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
        check(r.status_code == 422, f"issue refuses work abroad -> {r.status_code}")

        print("\n── an Austrian pro's job stays AT ──")
        c.headers.pop("Authorization", None)
        pro(c, "AT")
        r = c.post("/api/jobs", json={"title": "Küche", "site_city": "Wien"})
        job = r.json().get("job") or r.json()
        check(job["site_country"] == "AT", f"AT ({job['site_country']})")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
