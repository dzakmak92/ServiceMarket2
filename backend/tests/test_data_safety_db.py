"""Two data-safety fixes, against a real database.

cx-01  A Settings save from a form that never loaded wrote '' over the
       business name, address, UID and IBAN and reset the country to AT.
       The API now refuses a blank name or address, which refuses the whole
       wiping request (it is one UPDATE), and a partial PATCH keeps the rest.

job-10 Every Bautagebuch entry, private notes and sub-contractor notes too,
       was published on the customer page /p/:token. Since migration 077 an
       entry is internal unless the pro publishes it.

Needs a scratch database with the migrations (077 included) applied, like
test_job_site_country.py, and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_data_safety_db.py
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the data-safety test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "data-safety-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

# Onboarding with every catalogue trade: the trade lock (migration 091)
# would otherwise give a new test business no catalogue at all.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def pro(c: TestClient, country: str = "DE") -> None:
    email = f"safety-{uuid.uuid4().hex[:10]}@example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Safety Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": country, "address": "Probeweg 5",
        "postal_code": "80331" if country == "DE" else "1100",
        "city": "München" if country == "DE" else "Wien",
        "contact_person": "Safety Test", "company_name": "Probe Bau"})
    assert r.status_code in (200, 201), r.text


# The body the old Settings page sent after a failed GET /api/profile/pro:
# its empty default form, country AT.
WIPE = {
    "business_name": "", "tagline": "", "description": "", "hourly_rate": 0,
    "years_experience": 0, "service_categories": [], "service_areas": [],
    "languages_spoken": [], "is_kleinunternehmer": False,
    "bank_account_holder": "", "bank_iban": "", "bank_bic": "", "bank_name": "",
    "vat_id": "", "tax_number": "", "invoice_footer": "",
    "business_address": "", "business_postal_code": "", "business_city": "",
    "business_country": "AT", "service_center_lat": None, "service_center_lng": None,
    "service_radius_km": 0,
}


def settings_wipe(c: TestClient) -> None:
    print("── cx-01: a save from an unloaded Settings form ──")
    pro(c, "DE")
    r = c.patch("/api/profile/pro", json={
        "vat_id": "DE123456789", "bank_iban": "DE89370400440532013000",
        "bank_account_holder": "Probe Bau", "tagline": "Bäder"})
    check(r.status_code == 200, f"set UID and IBAN -> {r.status_code}")
    before = c.get("/api/profile/pro").json()
    check(before["business_name"] and before["business_address"], "name and address set")
    check(before["business_country"] == "DE", f"country DE ({before['business_country']})")

    r = c.patch("/api/profile/pro", json=WIPE)
    check(r.status_code == 422, f"the wiping body is refused -> {r.status_code}")
    after = c.get("/api/profile/pro").json()
    for k in ("business_name", "business_address", "vat_id", "bank_iban",
              "business_country", "tagline"):
        check(after[k] == before[k], f"{k} unchanged ({after[k]!r})")

    r = c.patch("/api/profile/pro", json={"business_name": "   "})
    check(r.status_code == 422, f"a blank name alone is refused -> {r.status_code}")
    r = c.patch("/api/profile/pro", json={"business_address": ""})
    check(r.status_code == 422, f"a blank address alone is refused -> {r.status_code}")

    # What the fixed page sends: only the field that changed.
    r = c.patch("/api/profile/pro", json={"tagline": "Bäder & Fliesen"})
    check(r.status_code == 200, f"a one-field save -> {r.status_code}")
    after = r.json()
    check(after["tagline"] == "Bäder & Fliesen", "the changed field is saved")
    for k in ("business_name", "vat_id", "bank_iban", "business_country"):
        check(after[k] == before[k], f"{k} kept by a one-field save")

    # Clearing an optional field on purpose still works.
    r = c.patch("/api/profile/pro", json={"vat_id": ""})
    check(r.status_code == 200 and r.json()["vat_id"] == "", "a UID can still be cleared")


def diary_visibility(c: TestClient) -> None:
    print("\n── job-10: diary notes on the customer page ──")
    c.headers.pop("Authorization", None)
    pro(c, "AT")
    r = c.post("/api/jobs", json={"title": "Badsanierung", "mode": "project", "site_city": "Wien"})
    check(r.status_code == 201, f"create job -> {r.status_code}")
    job = r.json().get("job") or r.json()
    jid, share = job["id"], job["share_token"]

    r = c.post(f"/api/jobs/{jid}/diary",
               json={"text": "INTERN: Kunde zahlt schlecht, Aufschlag 15%", "hours": 1})
    private = r.json()
    check(r.status_code == 201 and private["customer_visible"] is False,
          f"a note is internal by default -> {private.get('customer_visible')}")
    r = c.post(f"/api/jobs/{jid}/diary",
               json={"text": "Fliesen im Bad verlegt", "hours": 6, "customer_visible": True})
    public = r.json()
    check(public["customer_visible"] is True, "a note can be published when written")

    sub = c.post(f"/api/jobs/{jid}/sub-invite").json()["sub_token"]
    r = c.get(f"/api/pm/public/sub/{sub}")
    check(r.status_code == 200 and "business_name" in r.json(), "the sub's page names the business")
    r = c.post(f"/api/pm/public/sub/{sub}/diary",
               json={"note": "Rohr undicht, Kunde nicht informiert", "author_name": "Elektro Max"})
    check(r.status_code == 201 and r.json()["customer_visible"] is False,
          "a sub's note is internal")

    # An offline replay of a published note lands once and stays published.
    cid = str(uuid.uuid4())
    body = {"client_id": cid, "text": "Silikonfugen gezogen", "customer_visible": True}
    c.post(f"/api/jobs/{jid}/diary", json=body)
    r = c.post(f"/api/jobs/{jid}/diary", json=body)
    check(r.status_code == 201 and r.json()["id"] == cid, "replay returns the same row")

    auth = c.headers.pop("Authorization")
    portal = c.get(f"/api/portal/{share}").json()
    texts = sorted(d["text"] for d in portal["diary"])
    check(texts == ["Fliesen im Bad verlegt", "Silikonfugen gezogen"],
          f"the customer sees only the published notes: {texts}")
    c.headers["Authorization"] = auth

    lst = c.get(f"/api/jobs/{jid}/diary").json()["entries"]
    check(len(lst) == 4 and all("customer_visible" in e for e in lst),
          "the pro's diary lists every entry with its visibility")

    r = c.patch(f"/api/jobs/{jid}/diary/{private['id']}", json={"customer_visible": True})
    check(r.status_code == 200 and r.json()["customer_visible"] is True, "publish later")
    r = c.patch(f"/api/jobs/{jid}/diary/{public['id']}", json={"customer_visible": False})
    check(r.status_code == 200 and r.json()["customer_visible"] is False, "hide again")
    r = c.patch(f"/api/jobs/{jid}/diary/{public['id']}", json={"visible": True})
    check(r.status_code == 422, f"unknown field refused -> {r.status_code}")

    c.headers.pop("Authorization")
    texts = sorted(d["text"] for d in c.get(f"/api/portal/{share}").json()["diary"])
    check(texts == ["INTERN: Kunde zahlt schlecht, Aufschlag 15%", "Silikonfugen gezogen"],
          f"the portal follows the switch: {texts}")

    # Another pro cannot switch this pro's entries.
    pro(c, "AT")
    r = c.patch(f"/api/jobs/{jid}/diary/{public['id']}", json={"customer_visible": True})
    check(r.status_code == 404, f"another pro's entry -> {r.status_code}")


def main() -> int:
    with TestClient(entry.app) as c:
        settings_wipe(c)
        diary_visibility(c)
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
