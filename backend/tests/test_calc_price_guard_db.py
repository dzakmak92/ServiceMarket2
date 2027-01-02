"""The calculator's price is the quote's price, and Optional means optional —
end to end against a scratch database.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_calc_price_guard_db.py

A script, like test_money_figures.py. Without DATABASE_URL it skips.

What it pins down:

  · ph-01 / acc-01: POST /api/estimate/quote/multi with the net the screen
    showed (`expected_lines_net`) creates the quote at exactly that net; with
    a figure for other inputs (40 m² shown, 55 m² sent) it answers 409
    `price_changed` with both amounts and writes no quote;
  · dsk-06: a line saved as Optional through PUT /api/quotes/{id}/lines is
    stored deselected even when the client says selected, the quote's net and
    gross leave it out, the PDF prints it under "Optional – nicht im
    Gesamtbetrag enthalten", and the portal offers it unticked at the total
    without it.
"""
from __future__ import annotations

import os
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the price guard test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "price-guard-test-local-only-not-a-secret")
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


JOB = "maler.innenanstrich"
QKEY = next(q["key"] for q in E.survey(JOB)["form"] if q.get("is_quantity"))


def pro(c):
    email = f"priceguard-{os.getpid()}@priceguard-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Test Betrieb", "company_name": "Testbetrieb Preis", "lang": "de"})
    assert r.status_code < 400, detail(r)
    r = c.patch("/api/profile/pro", json={"invoice_country": "AT", "business_country": "AT",
                                           "vat_id": "ATU12345678"})
    assert r.status_code < 400, detail(r)
    cust = c.post("/api/customers", json={
        "name": "Paula Fiktiv", "address": "Probeweg 9", "postal_code": "1010",
        "city": "Wien", "country": "AT", "email": "paula@priceguard-local.example.com",
        "force": True}).json()
    return (cust.get("customer") or cust)["id"]


def shown_net(c, m2):
    """What the calculator card shows for one position: the estimate's lines
    to the cent (no merge across positions with one position)."""
    r = c.post("/api/estimate", json={"job_key": JOB, "answers": {QKEY: m2}})
    assert r.status_code == 200, detail(r)
    return round(E.printed_net(r.json()["lines"]), 2)


def counts(c):
    quotes = c.get("/api/quotes").json()
    quotes = quotes if isinstance(quotes, list) else (quotes.get("quotes") or quotes.get("items") or [])
    return len(quotes)


with TestClient(entry.app) as c:
    cid = pro(c)

    step("ph-01 / acc-01: the figure on screen, or no quote")
    at40 = shown_net(c, "40")
    at55 = shown_net(c, "55")
    check(at55 > at40, f"55 m² is dearer than 40 m² ({at55} > {at40})")
    before = counts(c)
    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "55"}}],
        "customer_id": cid, "expected_lines_net": at40})
    check(r.status_code == 409, f"a stale figure is refused ({r.status_code})")
    d = detail(r) or {}
    check(isinstance(d, dict) and d.get("code") == "price_changed",
          f"with a code the calculator can act on ({d})")
    check(isinstance(d, dict) and d.get("expected") == at40 and d.get("actual") == at55,
          "and both amounts")
    check(counts(c) == before, "nothing was written")

    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "55"}}],
        "customer_id": cid, "expected_lines_net": at55})
    check(r.status_code == 201, f"the current figure is accepted ({r.status_code} {detail(r)})")
    q = r.json()["quotes"][0]
    check(abs(float(q["net_total"]) - at55) < 0.005,
          f"and the quote's net is the figure shown ({q['net_total']} = {at55})")

    r = c.post("/api/estimate/quote/multi", json={
        "positions": [{"job_key": JOB, "answers": {QKEY: "40"}}], "customer_id": cid})
    check(r.status_code == 201, "an older client that sends no figure still gets its quote")

    step("positions added to a draft: the amount named is what the quote grew by")
    d = r.json()["quotes"][0]
    for cut in ({}, {"discount_pct": 10}, {"discount_eur": 20}):
        r = c.post(f"/api/estimate/quote/{d['id']}/append", json={
            "positions": [{"job_key": JOB, "answers": {QKEY: "12"}, **cut}]})
        was, d = float(d["net_total"]), r.json()["quote"]
        grew = round(float(d["net_total"]) - was, 2)
        check(abs(r.json()["added_net"] - grew) < 0.005,
              f"{cut or 'no Nachlass'}: {r.json()['added_net']} = {grew}")

    step("dsk-06: Optional takes a line out of the total, end to end")
    full = c.get(f"/api/quotes/{q['id']}").json()
    lines = full["lines"]
    first = lines[0]
    payload = []
    for i, ln in enumerate(lines):
        payload.append({
            "position": i + 1, "kind": ln["kind"], "description": ln["description"],
            "qty": float(ln["qty"]), "unit": ln["unit"], "unit_price": float(ln["unit_price"]),
            "waste_factor": float(ln["waste_factor"] or 0),
            "discount_pct": float(ln["discount_pct"] or 0),
            # What the editor sent before the fix: optional and still selected.
            "is_optional": i == 0, "is_selected": True,
            "rate_key": ln.get("rate_key")})
    r = c.put(f"/api/quotes/{q['id']}/lines", json={"lines": payload})
    check(r.status_code == 200, f"saved ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    saved = r.json()
    l0 = next(ln for ln in saved["lines"] if ln["position"] == 1)
    check(l0["is_optional"] and not l0["is_selected"],
          f"the optional line is stored deselected ({l0['is_optional']}/{l0['is_selected']})")
    check(all(ln["is_selected"] for ln in saved["lines"] if not ln["is_optional"]),
          "every other line stays in")
    expect_net = round(float(full["net_total"]) - float(first["net_amount"]), 2)
    check(abs(float(saved["net_total"]) - expect_net) < 0.02,
          f"the net leaves it out ({saved['net_total']} = {full['net_total']} − {first['net_amount']})")
    check(float(saved["gross_total"]) < float(full["gross_total"]), "and so does the gross")

    pdf = c.get(f"/api/quotes/{q['id']}/pdf")
    check(pdf.status_code == 200 and pdf.content[:4] == b"%PDF", "the PDF renders")
    from pypdf import PdfReader  # noqa: E402
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
    check("OPTIONAL – NICHT IM GESAMTBETRAG ENTHALTEN" in text,
          "the PDF prints it under its own heading")
    check("O1" in text, "numbered as an option")

    r = c.post(f"/api/quotes/{q['id']}/send")
    check(r.status_code == 200, f"sent ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    token = r.json().get("share_token")
    c.cookies.clear()                  # the customer, not the pro
    portal = c.get(f"/api/portal/{token}")
    check(portal.status_code == 200, f"the portal opens ({portal.status_code})")
    pq = next((x for x in portal.json().get("quotes", []) if x["id"] == q["id"]), None)
    pl = next((ln for ln in (pq or {}).get("lines", []) if ln.get("is_optional")), None)
    check(pl is not None and not pl["is_selected"], "the portal offers the option unticked")
    check(pq is not None and abs(float(pq["net_total"]) - expect_net) < 0.02,
          "at the total without it")

if fails:
    print(f"\n{len(fails)} FAILED")
    for f in fails:
        print("  ·", f)
    sys.exit(1)
print("\nALL PASS")
sys.exit(0)
