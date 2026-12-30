"""Documents uploaded on the last onboarding step reach the profile.

Every upload there failed with 404 "Pro profile not found": the pro_profiles
row was created only when onboarding finished. Storage itself is stubbed
(nothing leaves the machine); the database is real.

    DATABASE_URL=postgresql://…/scratch python3 tests/test_onboarding_docs.py
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the onboarding documents test")
    sys.exit(0)
os.environ.setdefault("JWT_SECRET", "onboarding-docs-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from services import storage  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def _fake_upload(bucket, key, data, *, content_type="application/octet-stream", upsert=False):
    storage.validate(bucket, content_type, len(data))
    return f"{bucket}/{key}"


storage.is_configured = lambda: True
storage.upload = _fake_upload


def _account(c: TestClient) -> None:
    """Sign in as a fresh pro on the same client (one client: the pool is
    bound to its event loop)."""
    c.cookies.clear()
    c.headers.pop("Authorization", None)
    email = f"onb-{uuid.uuid4().hex[:10]}@example.com"
    c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Onb Test",
        "accepted_terms": True, "accepted_privacy": True})
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]


ONBOARDING = {"country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
              "city": "Wien", "contact_person": "Ali Test", "company_name": "Onb Bau"}


def pdf(name="gewerbeschein.pdf"):
    return {"file": (name, b"%PDF-1.4 onboarding test", "application/pdf")}


def main() -> int:
    with TestClient(entry.app) as c:
        _account(c)
        print("── step 5: the documents upload before onboarding is finished ──")
        r = c.post("/api/uploads", files=pdf(), data={"kind": "document"})
        check(r.status_code == 201, f"licence upload works ({r.status_code} {r.text[:80]})")
        licence = r.json().get("storage_ref")
        r = c.post("/api/uploads", files=pdf("meister.pdf"), data={"kind": "document"})
        meister = r.json().get("storage_ref")
        check(r.status_code == 201, "and the Meisterbrief")
        check(c.get("/api/auth/me").json().get("onboarding_complete") is False,
              "uploading does not finish onboarding")

        r = c.post("/api/auth/onboarding", json={
            **ONBOARDING, "licence_file_id": licence, "meister_file_id": meister})
        check(r.status_code == 200, f"onboarding finishes ({r.status_code})")
        p = c.get("/api/profile/pro").json()
        check(p.get("licence_file_id") == licence and p.get("licence_status") == "pending",
              f"the licence is on the profile, waiting for review ({p.get('licence_status')})")
        check(p.get("meister_file_id") == meister and p.get("meister_status") == "pending",
              "and the Meisterbrief")
        check(p.get("business_name") == "Onb Bau" and p.get("business_city") == "Wien",
              "the bare row was filled by onboarding")

        print("── a ref under somebody else's prefix is still dropped ──")
        other = c
        _account(other)
        r = other.post("/api/uploads", files=pdf(), data={"kind": "document"})
        check(r.status_code == 201, "a second pro can upload too")
        r = other.post("/api/auth/onboarding", json={**ONBOARDING, "licence_file_id": licence})
        p = other.get("/api/profile/pro").json()
        check(r.status_code == 200 and p.get("licence_file_id") is None,
              "the first pro's file is not accepted as the second one's licence")

        print("── only documents, only during onboarding ──")
        third = c
        _account(third)
        r = third.post("/api/uploads", files=pdf(), data={"kind": "receipt"})
        check(r.status_code == 404, f"a receipt before onboarding still needs the business ({r.status_code})")
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
