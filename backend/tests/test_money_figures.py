"""External invoices and the money figures, end to end against a scratch DB.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_money_figures.py

A script, like test_billing_dead_ends.py. Without DATABASE_URL it skips.

What it pins down:

  · an invoice with no job (Meine Rechnungen → "Neue externe Rechnung") can
    be issued: created with a Leistungsdatum it is ready at once; created
    without one, readiness names the gap, a PATCH fills it, and it issues —
    for an Austrian and a German business alike;
  · a German decimal reaches the invoice as the number it is (1200,50 is
    1200.50 € net, 1440.60 € gross at 20 %), and the invoice list shows what
    a draft comes to instead of € 0,00;
  · "offen" for invoices is one figure: /api/invoices/stats (Meine
    Rechnungen) and /api/jobs/counts (Werkzeuge) count the same invoices,
    leaving out a cancelled invoice and its Storno.
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the money figures test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "money-test-local-only-not-a-secret")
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


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


TODAY = date.today().isoformat()
# What the external-invoice form now sends for "1200,50": NumberField reads
# the comma, so the API receives 1200.5.
LINE = [{"position": 1, "kind": "labor", "description": "Fliesen verlegen",
         "qty": 1, "unit": "Stk", "unit_price": 1200.5}]


def pro(c, country, tag):
    email = f"money-{tag}-{os.getpid()}@money-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        "country": country, "address": "Werkgasse 4",
        "postal_code": "1100" if country == "AT" else "10115",
        "city": "Wien" if country == "AT" else "Berlin",
        "contact_person": "Test Betrieb", "company_name": f"Testbetrieb {tag}", "lang": "de"})
    assert r.status_code < 400, detail(r)
    patch = {"invoice_country": country, "business_country": country}
    patch.update({"vat_id": "ATU12345678"} if country == "AT"
                 else {"vat_id": "DE123456789", "tax_number": "30/123/45678"})
    r = c.patch("/api/profile/pro", json=patch)
    assert r.status_code < 400, detail(r)
    cust = c.post("/api/customers", json={
        "name": f"Paul Fiktiv {tag}", "address": "Probeweg 9",
        "postal_code": "1010" if country == "AT" else "10119",
        "city": "Wien" if country == "AT" else "Berlin", "country": country,
        "force": True}).json()
    return (cust.get("customer") or cust)["id"]


def external_invoice(c, country, rate):
    cid = pro(c, country, country.lower())

    step(f"{country}: an external invoice with a Leistungsdatum issues")
    r = c.post("/api/invoices", json={"customer_id": cid, "lines": LINE,
                                      "service_date_start": TODAY, "payment_terms_days": 14})
    check(r.status_code == 201, f"created ({r.status_code})")
    inv = r.json()
    check(not inv.get("job_id") and inv["status"] == "draft", "a draft with no job")
    check(abs(float(inv["lines"][0]["unit_price"]) - 1200.5) < 0.001,
          f"1200,50 is stored as 1200.50, not 120050 ({inv['lines'][0]['unit_price']})")
    rows = c.get("/api/invoices", params={"q": "Paul Fiktiv"}).json()["invoices"]
    row = next(x for x in rows if x["id"] == inv["id"])
    gross = round(1200.5 * (1 + rate / 100), 2)
    check(abs(float(row["draft_gross"]) - gross) < 0.005 and abs(float(row["draft_net"]) - 1200.5) < 0.005,
          f"the list says what the draft comes to ({row['draft_net']} / {row['draft_gross']}), not 0,00")
    check(float(row["gross_total"]) == 0, "and gross_total stays 0 until issue, so no sum counts a draft")
    rd = c.get(f"/api/invoices/{inv['id']}/readiness").json()
    check(rd["ready"], f"ready to issue ({rd['missing']})")
    r = c.post(f"/api/invoices/{inv['id']}/issue",
               json={"payment_terms_days": 14, "service_date_start": TODAY})
    check(r.status_code == 200, f"issued ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    d = r.json()
    check(bool(d.get("invoice_number")), f"with a number ({d.get('invoice_number')})")
    check(abs(float(d["net_total"]) - 1200.5) < 0.005 and abs(float(d["gross_total"]) - gross) < 0.005,
          f"net 1.200,50, gross {gross} at {rate} % ({d['net_total']} / {d['gross_total']})")
    check(str(d["service_date_start"]) == TODAY, "the Leistungsdatum is on it")
    pdf = c.get(f"/api/invoices/{inv['id']}/pdf")
    check(pdf.status_code == 200 and pdf.content[:4] == b"%PDF", "the PDF renders")

    step(f"{country}: without one, readiness names the gap and a PATCH fixes it")
    r = c.post("/api/invoices", json={"customer_id": cid, "lines": LINE})
    e = r.json()
    rd = c.get(f"/api/invoices/{e['id']}/readiness").json()
    check(not rd["ready"] and any(m["code"] == "service_date" for m in rd["missing"]),
          f"the missing Leistungsdatum is named ({[m['code'] for m in rd['missing']]})")
    r = c.post(f"/api/invoices/{e['id']}/issue", json={})
    check(r.status_code == 422, f"issuing it as the list used to (empty body) is refused ({r.status_code})")
    r = c.patch(f"/api/invoices/{e['id']}", json={"service_date_start": TODAY})
    check(r.status_code == 200, "the editor sets the date on the jobless draft")
    r = c.post(f"/api/invoices/{e['id']}/issue", json={})
    check(r.status_code == 200, f"and it issues ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    return d, e


with TestClient(entry.app) as c:
    first, second = external_invoice(c, "AT", 20)

    step("AT: 'offen' is the same figure on Werkzeuge and Meine Rechnungen")
    st = c.get("/api/invoices/stats").json()
    cn = c.get("/api/jobs/counts").json()
    check(st["pending_count"] == 2 and cn["rechnung"] == 2,
          f"two unpaid invoices on both ({st['pending_count']} / {cn['rechnung']})")
    r = c.post(f"/api/invoices/{second['id']}/storno", json={"reason": "Doppelt erfasst"})
    check(r.status_code == 201, f"one is cancelled by Storno ({r.status_code})")
    st = c.get("/api/invoices/stats").json()
    cn = c.get("/api/jobs/counts").json()
    check(st["pending_count"] == 1 and cn["rechnung"] == 1,
          f"the cancelled one and its Storno are in neither ({st['pending_count']} / {cn['rechnung']})")
    check(abs(st["pending_brutto"] - float(first["gross_total"])) < 0.005,
          f"and the sum is the one still owed ({st['pending_brutto']})")
    st_y = c.get("/api/invoices/stats", params={"year": date.today().year}).json()
    check(st_y["pending_count"] == 1, "a chosen year narrows it to that year's invoices")
    st_old = c.get("/api/invoices/stats", params={"year": date.today().year - 1}).json()
    check(st_old["pending_count"] == 0, "and last year had none")

    c.post("/api/auth/logout")
    external_invoice(c, "DE", 19)

print(f"\n{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
