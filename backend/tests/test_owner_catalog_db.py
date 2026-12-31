"""Mein Katalog through the real routes (migration 092).

Owner only, like /admin: a business gets 403; the owner reads the catalogue
merged with their edits and saves price, term, status and offer text per item.
Needs a scratch database with migrations through 092:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_owner_catalog_db.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "ownercat-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
FILE = json.loads((ROOT / "data" / "owner_catalog.json").read_text(encoding="utf-8"))


def signup(c, tag):
    email = f"oc-{tag}-{PID}@ownercat-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Betrieb {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Betrieb {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    return email


def item(cat, key):
    return next(i for g in cat["groups"] for i in g["items"] if i["key"] == key)


with TestClient(entry.app) as c:
    c.portal.call(pg.execute, "delete from owner_catalog_overrides")

    print("\n── not signed in, and a business ──")
    c.cookies.clear()
    r = c.get("/api/owner/catalog")
    check(r.status_code == 401, f"signed out: 401 ({r.status_code})")
    signup(c, "betrieb")
    r = c.get("/api/owner/catalog")
    check(r.status_code == 403, f"a business cannot read the catalogue ({r.status_code})")
    r = c.put("/api/owner/catalog/items/team_plus", json={"price": 1})
    check(r.status_code == 403, f"a business cannot save ({r.status_code})")

    print("\n── the owner ──")
    owner = signup(c, "owner")
    c.portal.call(pg.execute, "update users set role = 'admin' where email = $1", owner)
    c.post("/api/auth/login", json={"email": owner, "password": PW})
    r = c.get("/api/owner/catalog")
    check(r.status_code == 200, f"the owner reads the catalogue ({r.status_code})")
    cat = r.json()
    tp = item(cat, "team_plus")
    check(tp["price"] == item(FILE, "team_plus")["price"] and tp["overridden"] == [],
          f"unchanged item reads as in the file ({tp['price']})")
    check([g["key"] for g in cat["groups"]] == [g["key"] for g in FILE["groups"]],
          "all groups are there, in order")

    r = c.put("/api/owner/catalog/items/team_plus",
              json={"price": 135, "term": "24 Monate", "status": "bereit",
                    "offer_text": "Website und Team in einem."})
    check(r.status_code == 200, f"saved ({r.status_code} {r.text[:120]})")
    tp = r.json()["item"]
    check(tp["price"] == 135 and tp["term"] == "24 Monate" and tp["status"] == "bereit"
          and tp["offer_text"] == "Website und Team in einem.",
          "the answer carries the saved values")
    check(sorted(tp["overridden"]) == ["offer_text", "price", "status", "term"], f"marked as changed ({tp['overridden']})")
    check(tp["default"]["price"] == item(FILE, "team_plus")["price"], "the file's price stays readable as the default")

    tp = item(c.get("/api/owner/catalog").json(), "team_plus")
    check(tp["price"] == 135 and tp["term"] == "24 Monate", "a fresh read returns the edit")
    check(item(c.get("/api/owner/catalog").json(), "solo_plus")["overridden"] == [],
          "other items are untouched")

    print("\n── partial edits and going back to the file ──")
    r = c.put("/api/owner/catalog/items/team_plus", json={"price": 139})
    tp = r.json()["item"]
    check(tp["price"] == 139 and tp["term"] == "24 Monate", "a price-only edit keeps the term")
    r = c.put("/api/owner/catalog/items/team_plus", json={"price": None, "term": None})
    tp = r.json()["item"]
    check(tp["price"] == item(FILE, "team_plus")["price"] and tp["term"] == item(FILE, "team_plus")["term"] and tp["status"] == "bereit",
          "null returns price and term to the file, status stays")
    r = c.put("/api/owner/catalog/items/team_plus", json={"status": None, "offer_text": None})
    check(r.json()["item"]["overridden"] == [], "all back to the file")
    n = c.portal.call(pg.fetchval, "select count(*) from owner_catalog_overrides where item_key = 'team_plus'")
    check(n == 0, "an empty edit leaves no row")

    print("\n── refusals ──")
    check(c.put("/api/owner/catalog/items/nope", json={"price": 1}).status_code == 404, "unknown item: 404")
    check(c.put("/api/owner/catalog/items/solo", json={"price": -5}).status_code == 422, "negative price: 422")
    check(c.put("/api/owner/catalog/items/solo", json={}).status_code == 422, "nothing sent: 422")

    c.portal.call(pg.execute, "delete from owner_catalog_overrides")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
