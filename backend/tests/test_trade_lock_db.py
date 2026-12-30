"""The trade lock through the real routes (migration 091).

A painter sees only the painting catalogue; the trade is set at onboarding,
a change needs the Gewerbeschein and an admin's approval. Needs a scratch
database with migrations through 091:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_trade_lock_db.py
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "tradelock-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import estimator as E, storage  # noqa: E402

# No storage service here: any ref under the business's own folder counts as
# its uploaded Gewerbeschein (the real check is storage.normalize_ref, tested
# with the documents in Settings).
storage.exists = lambda *a, **k: _true()
storage.normalize_ref = lambda ref, **k: ref
storage.parse_ref = lambda ref: ("documents", ref)


async def _true():
    return True


fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


PID = os.getpid()
MALER = next(j["key"] for j in E.jobs() if j["trade"] == "maler")
ELEKTRIK = next(j["key"] for j in E.jobs() if j["trade"] == "elektrik")


def signup(c, tag, trades=None):
    email = f"tl-{tag}-{PID}@tradelock-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": f"Betrieb {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    body = {"country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
            "contact_person": f"Betrieb {tag}", "company_name": f"Betrieb {tag}", "lang": "de"}
    if trades is not None:
        body["trades"] = trades
    r = c.post("/api/auth/onboarding", json=body)
    assert r.status_code < 400, detail(r)
    return email


def jobs_of(c):
    r = c.get("/api/estimate/jobs")
    return r.status_code, {j.get("trade") for j in (r.json().get("jobs") or [])} if r.status_code == 200 else set()


with TestClient(entry.app) as c:
    print("\n── onboarding sets the trade ──")
    painter = signup(c, "maler", ["painting"])
    meta = c.get("/api/estimate/catalogue").json()
    check([t["key"] for t in meta.get("trades", [])] == ["maler"],
          f"a painter's catalogue holds painting only ({[t['key'] for t in meta.get('trades', [])]})")
    r = c.post("/api/estimate", json={"job_key": ELEKTRIK, "answers": {}})
    check(r.status_code == 403, f"an electrician's job is refused ({r.status_code})")
    r = c.post("/api/estimate", json={"job_key": MALER, "answers": {}})
    check(r.status_code != 403, f"a painting job is not refused ({r.status_code})")
    pk = c.get("/api/estimate/packages").json().get("packages", [])
    check(all(all(E.get_job(p["job_key"])["trade"] == "maler" for p in b.get("positions", []))
              for b in pk), "packages hold painting positions only")

    print("\n── the profile cannot claim another trade ──")
    r = c.patch("/api/profile/pro", json={"service_categories": ["painting", "electrical"]})
    check(r.status_code == 403, f"adding Elektrik in the profile is refused ({r.status_code})")
    r = c.patch("/api/profile/pro", json={"service_categories": ["painting", "other"]})
    check(r.status_code < 400, f"adding Sonstiges is fine ({r.status_code})")
    r = c.post("/api/profile/trades/initial", json={"trades": ["elektrik"]})
    check(r.status_code == 409, f"the first choice cannot be made twice ({r.status_code})")

    print("\n── request with Gewerbeschein ──")
    st = c.get("/api/profile/trades").json()
    check(st["chosen"] and st["enabled"] == ["maler"] and st["pending"] is None,
          f"trades read back ({st['enabled']}, chosen={st['chosen']})")
    ref = f"documents/pro/{PID}/gewerbeschein.pdf"
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler"], "licence_ref": ref})
    check(r.status_code == 422, f"asking for the same trades is refused ({r.status_code})")
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler", "elektrik"], "licence_ref": ref,
                                                    "note": "Elektro-Gewerbe seit 2026"})
    check(r.status_code == 201, f"request sent ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    req_id = r.json().get("id")
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler", "fliesen"], "licence_ref": ref})
    check(r.status_code == 409, f"a second open request is refused ({r.status_code})")
    st = c.get("/api/profile/trades").json()
    check(st["pending"] and st["pending"]["requested_trades"] == ["maler", "elektrik"],
          "the open request shows in Settings")
    check(c.post("/api/estimate", json={"job_key": ELEKTRIK, "answers": {}}).status_code == 403,
          "still no Elektrik while the request waits")
    r = c.get("/api/admin/trade-requests")
    check(r.status_code in (401, 403), f"a business cannot read the admin queue ({r.status_code})")

    print("\n── withdraw, then ask again ──")
    r = c.delete(f"/api/profile/trade-requests/{req_id}")
    check(r.status_code == 200 and r.json()["status"] == "withdrawn", f"withdrawn ({r.status_code})")
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler", "elektrik"], "licence_ref": ref})
    check(r.status_code == 201, f"asked again ({r.status_code})")
    req_id = r.json().get("id")

    print("\n── admin declines, then approves ──")
    admin = signup(c, "admin")
    c.portal.call(pg.execute, "update users set role = 'admin' where email = $1", admin)
    r = c.get("/api/admin/trade-requests")
    row = next((x for x in r.json().get("requests", []) if x["id"] == req_id), None) if r.status_code == 200 else None
    check(row is not None and row["requested_trades"] == ["maler", "elektrik"] and "licence_ref" not in row,
          f"the admin sees the request without the raw ref ({r.status_code})")
    r = c.post(f"/api/admin/trade-requests/{req_id}/decide", json={"approve": False, "note": "Schein unleserlich"})
    check(r.status_code == 200 and r.json()["status"] == "declined", f"declined ({r.status_code})")
    r = c.post(f"/api/admin/trade-requests/{req_id}/decide", json={"approve": True})
    check(r.status_code == 409, f"a decided request cannot be decided again ({r.status_code})")

    c.post("/api/auth/login", json={"email": painter, "password": "Sichergenug!23"})
    st = c.get("/api/profile/trades").json()
    check(st["enabled"] == ["maler"] and st["requests"][0]["decision_note"] == "Schein unleserlich",
          "a decline changes nothing and tells why")
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler", "elektrik"], "licence_ref": ref})
    req_id = r.json().get("id")

    c.post("/api/auth/login", json={"email": admin, "password": "Sichergenug!23"})
    r = c.post(f"/api/admin/trade-requests/{req_id}/decide", json={"approve": True})
    check(r.status_code == 200 and r.json()["status"] == "approved", f"approved ({r.status_code})")

    c.post("/api/auth/login", json={"email": painter, "password": "Sichergenug!23"})
    meta = c.get("/api/estimate/catalogue").json()
    check([t["key"] for t in meta.get("trades", [])] == ["maler", "elektrik"], "Elektrik is in the catalogue now")
    check(c.post("/api/estimate", json={"job_key": ELEKTRIK, "answers": {}}).status_code != 403,
          "an electrician's job is priced now")
    prof = c.get("/api/profile/pro").json()
    cats = prof.get("service_categories") or []
    check("electrical" in cats and "painting" in cats and "other" in cats,
          f"the profile's categories follow, keeping Sonstiges ({cats})")
    notes = c.get("/api/notifications").json()
    notes = notes if isinstance(notes, list) else (notes.get("notifications") or notes.get("items") or [])
    check(any(n.get("kind") == "trade_request" for n in notes), "the business was notified")

    print("\n── a business that never chose ──")
    signup(c, "none")
    meta = c.get("/api/estimate/catalogue").json()
    check(not meta.get("trades"), "no trade chosen: no catalogue")
    st = c.get("/api/profile/trades").json()
    check(st["chosen"] is False, "Settings offers the first choice")
    r = c.post("/api/profile/trade-requests", json={"trades": ["maler"], "licence_ref": ref})
    check(r.status_code == 409, f"no request before the first choice ({r.status_code})")
    r = c.post("/api/profile/trades/initial", json={"trades": ["maler"]})
    check(r.status_code == 200 and r.json()["enabled"] == ["maler"], f"first choice saved ({r.status_code})")
    check(c.post("/api/estimate", json={"job_key": MALER, "answers": {}}).status_code != 403,
          "the chosen catalogue opens")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
