"""Wave E P01, end to end against a scratch database (migration 087).

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_calc_workspace_db.py

A script, like test_calc_price_guard_db.py. Without DATABASE_URL it skips.

  · calc_tool-18: a draft written from one device is read on another; the
    newer change wins, an older one is answered with the server's copy;
    another business sees none of it; deleting removes it;
  · calc_tool-16: a package is saved without prices, listed, marked used
    ("Zuletzt verwendet" first) and deleted; unknown jobs are refused;
  · calc_tool-01/03/15: a two-instance, two-trade multi quote prints each
    room's label, the note as line detail, stores label and Aufmaß with the
    position snapshots, and the PDF carries the Aufmaßblatt.
"""
from __future__ import annotations

import os
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the calc workspace test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "calc-workspace-test-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from services import estimator as E  # noqa: E402

# Onboarding with every catalogue trade: the trade lock (migration 091)
# would otherwise give a new test business no catalogue at all.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


def login(c, tag):
    email = f"calcws-{tag}-{os.getpid()}@calcws-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Test Betrieb", "company_name": f"Testbetrieb {tag}", "lang": "de"})
    assert r.status_code < 400, detail(r)
    return email


def relogin(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    assert r.status_code < 400, detail(r)


def qkey(job):
    return next(q["key"] for q in E.survey(job)["form"] if q.get("is_quantity"))


class Device:
    """One browser: its own login cookies on the shared client (one client,
    one event loop — PGlite has one connection)."""

    def __init__(self, c, cookies):
        self.c, self.cookies = c, dict(cookies)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call


with TestClient(entry.app) as c:
    email = login(c, "a")
    phone = Device(c, c.cookies)
    relogin(c, email)
    office = Device(c, c.cookies)
    c.cookies.clear()
    login(c, "b")
    other = Device(c, c.cookies)

    step("calc_tool-18: a draft follows the business, not the browser")
    entry_a = {"title": "Maler + Fliesen · 2 Positionen", "sub": "bereit", "step": 2, "steps": 2,
               "net": 1234.5, "trade": "maler",
               "payload": {"picked": {"maler.innenanstrich#1": {"checked": True,
                                                                "answers": {"wandflaeche": "40"}}}}}
    r = phone.put("/api/calc/drafts/d_test_1", json={
        "kind": "estimate", "title": entry_a["title"], "entry": entry_a,
        "updated_at": "2026-12-24T10:00:00+00:00"})
    check(r.status_code == 200, f"written from the phone ({r.status_code} {detail(r)})")
    got = office.get("/api/calc/drafts").json()["drafts"]
    d = next((x for x in got if x["id"] == "d_test_1"), None)
    check(d is not None and d["payload"]["picked"]["maler.innenanstrich#1"]["answers"]
          == {"wandflaeche": "40"}, "and read on the office PC, positions and answers intact")
    check(d is not None and d["net"] == 1234.5 and d["kind"] == "estimate", "with its figure")

    newer = {**entry_a, "net": 999.0}
    r = office.put("/api/calc/drafts/d_test_1", json={
        "kind": "estimate", "title": "x", "entry": newer, "updated_at": "2026-12-24T11:00:00+00:00"})
    check(r.status_code == 200 and r.json()["net"] == 999.0, "a newer change wins")
    r = phone.put("/api/calc/drafts/d_test_1", json={
        "kind": "estimate", "title": "y", "entry": {**entry_a, "net": 1.0},
        "updated_at": "2026-12-24T10:30:00+00:00"})
    check(r.status_code == 200 and r.json()["net"] == 999.0,
          "an older one does not overwrite it, and is answered with the server's copy")
    check(not [x for x in other.get("/api/calc/drafts").json()["drafts"] if x["id"] == "d_test_1"],
          "another business sees none of it")
    r = other.put("/api/calc/drafts/d_test_1", json={"entry": {"net": 5},
                                                     "updated_at": "2026-12-24T12:00:00+00:00"})
    check(r.status_code == 200, "another business may use the same client id")
    check(office.get("/api/calc/drafts").json()["drafts"][0]["net"] == 999.0,
          "without touching this one")
    check(phone.put("/api/calc/drafts/bad id!", json={"entry": {}}).status_code in (400, 404),
          "a malformed id is refused")
    r = phone.delete("/api/calc/drafts/d_test_1")
    check(r.status_code == 204, "deleted")
    check(not office.get("/api/calc/drafts").json()["drafts"], "and gone everywhere")

    step("calc_tool-16: packages")
    J = "maler.innenanstrich"
    r = phone.post("/api/calc/packages", json={"name": "Bad komplett", "positions": [
        {"job_key": J, "label": "Bad", "answers": {qkey(J): "20"}},
        {"job_key": "fliesen.verlegen_wand", "label": "Bad", "answers": {}}]})
    check(r.status_code == 201, f"saved ({r.status_code} {detail(r)})")
    p1 = r.json()
    check("unit_price" not in str(p1) and len(p1["positions"]) == 2, "two positions, no prices")
    r = phone.post("/api/calc/packages", json={"name": "Nur Decke",
                                               "positions": [{"job_key": "maler.decke"}]})
    p2 = r.json()
    check(phone.post("/api/calc/packages", json={"name": "X", "positions": [
        {"job_key": "kueche.gibtsnicht"}]}).status_code == 400, "an unknown job is refused")
    check(phone.post(f"/api/calc/packages/{p1['id']}/used").status_code == 200, "marked used")
    lst = office.get("/api/calc/packages").json()["packages"]
    check([x["name"] for x in lst][:2] == ["Bad komplett", "Nur Decke"],
          "the one used last comes first ('Zuletzt verwendet')")
    check(lst[0]["use_count"] == 1, "and counts its use")
    check(not other.get("/api/calc/packages").json()["packages"], "another business sees none")
    check(other.delete(f"/api/calc/packages/{p2['id']}").status_code == 204
          and len(office.get("/api/calc/packages").json()["packages"]) == 2,
          "and cannot delete one")
    check(phone.post("/api/calc/packages/not-a-uuid/used").status_code == 404, "a bad id is 404")
    phone.delete(f"/api/calc/packages/{p2['id']}")
    check(len(office.get("/api/calc/packages").json()["packages"]) == 1, "deleted")

    step("calc_tool-01/02/03/15: two rooms and a second trade, one quote")
    Q = qkey(J)
    aufmass = {"basis": "wand", "rows": [{"name": "Wohnen", "l": 5, "b": 4, "h": 2.6,
               "openings": [{"kind": "fenster", "b": 1.8, "h": 1.5, "n": 2}]}]}
    positions = [
        {"job_key": J, "answers": {Q: "41.4", "raumhoehe": "bis_2_60"}, "label": "Wohnen",
         "note": "Farbton nach Muster", "aufmass": aufmass},
        {"job_key": J, "answers": {Q: "35"}, "label": "Kinderzimmer"},
        {"job_key": "fliesen.silikonfugen", "answers": {qkey("fliesen.silikonfugen"): "6"},
         "label": "Bad"},
    ]
    r = phone.post("/api/estimate/quote/multi", json={"positions": positions})
    check(r.status_code == 201, f"created ({r.status_code} {detail(r)})")
    out = r.json()
    q = out["quotes"][0]
    full = phone.get(f"/api/quotes/{q['id']}").json()
    descs = [ln["description"] for ln in full["lines"]]
    check(any(x.startswith("Wohnen: ") for x in descs) and any(x.startswith("Kinderzimmer: ") for x in descs)
          and any(x.startswith("Bad: ") for x in descs), "every room's lines carry its label")
    check(any(ln.get("detail") == "Farbton nach Muster" for ln in full["lines"]),
          "the note is a line detail")
    check(len({ln.get("trade") for ln in full["lines"]}) >= 2, "two trades on one quote")
    check(out["merged"]["setup_cut"] > 0, "the second room shares the painter's setup")
    pdf = phone.get(f"/api/quotes/{q['id']}/pdf")
    check(pdf.status_code == 200 and pdf.content[:4] == b"%PDF", "the PDF renders")
    from pypdf import PdfReader  # noqa: E402
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
    check("Aufmaßblatt" in text, "with the Aufmaßblatt")
    check("Wohnen" in text and "41,40" in text, "showing the room and the wall after deductions")

if fails:
    print(f"\n{len(fails)} FAILED")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print("\nALL PASS")
sys.exit(0)
