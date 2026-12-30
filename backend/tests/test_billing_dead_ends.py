"""Money paths that used to dead-end, end to end against a scratch database.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_billing_dead_ends.py

A script, like test_e2e_journey.py, and for the same reason: it needs a real
Postgres with the migrations applied. Without DATABASE_URL it skips.

What it pins down, each one a way the pro or the customer used to lose money
or trust:

  · a sent Angebot is numbered and frozen; changes make a new version that
    retires the old one only when it is sent, and the customer's "Annehmen"
    binds them to the version and total they saw, nothing else;
  · an Abschlag followed by the Schlussrechnung bills the contract once, with
    the Abschlag deducted net and VAT;
  · payments are refused when they are nonsense (negative, more than is open,
    on a draft, in the future);
  · drafts are resumed rather than duplicated, can be deleted, and a job with
    no quote gets an empty draft instead of "Nothing to invoice".
"""
from __future__ import annotations

import io
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the billing test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "billing-test-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
# Cloudflare's always-pass test key; onboarding refuses without one.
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


# The Leistungsdatum is mandatory at issue (§ 11 UStG AT, § 14 UStG DE).
SERVICE = {"service_date_start": "2026-11-30"}

LABOUR = lambda price: [{"kind": "labor", "description": "Arbeit", "qty": 10,  # noqa: E731
                         "unit": "h", "unit_price": price}]


with TestClient(entry.app) as c:
    email = f"billing-{os.getpid()}@billing-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": "Test Betrieb",
        "accepted_terms": True, "accepted_privacy": True})
    if r.status_code >= 400:
        print("cannot register:", r.status_code, detail(r))
        sys.exit(1)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "name": "Test", "surname": "Betrieb",
        "phone": "+43 660 1234567", "address": "Werkgasse 4",
        "postal_code": "1100", "city": "Wien", "contact_person": "Test Betrieb",
        "company_name": "Testbetrieb e.U.", "lang": "de"})
    if r.status_code >= 400:
        print("cannot onboard:", r.status_code, detail(r))
        sys.exit(1)

    cust = c.post("/api/customers", json={
        "name": "Hausverwaltung Test GmbH", "type": "business",
        "email": "office@test-kunde.example.com", "address": "Teststraße 1",
        "postal_code": "1010", "city": "Wien", "country": "AT"}).json()["customer"]
    # An Austrian business needs its UID on every invoice; without it issue()
    # refuses, which is tested in test_tax_rules, not here.
    r = c.patch("/api/profile/pro", json={"vat_id": "ATU12345678"})
    if r.status_code >= 400:
        print("cannot set UID:", r.status_code, detail(r))
        sys.exit(1)

    def new_job(title, mode="simple"):
        return c.post("/api/jobs", json={
            "customer_id": cust["id"], "title": title, "mode": mode}).json()

    # ── #16 / #17 ────────────────────────────────────────────────────────
    step("a sent quote is numbered and frozen")
    job = new_job("Angebot einfrieren")
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": LABOUR(100)}).json()
    check(q["status"] == "draft" and not q.get("quote_number"),
          "a draft has no number, so binned drafts burn none")
    r = c.post(f"/api/quotes/{q['id']}/send")
    sent, token = r.json()["quote"], r.json()["share_token"]
    check(bool(re.fullmatch(r"AN-\d{4}-\d{4}", sent.get("quote_number") or "")),
          f"sending numbers it ({sent.get('quote_number')})")
    r = c.put(f"/api/quotes/{q['id']}/lines", json={"lines": LABOUR(200)})
    check(r.status_code == 409, f"its positions cannot be changed in place ({r.status_code})")

    step("a change is a new version, live only once it is sent")
    r = c.post(f"/api/quotes/{q['id']}/revise", json={"lines": LABOUR(200)})
    v2 = r.json()
    check(r.status_code == 201 and v2["status"] == "draft" and v2["version"] == 2,
          "revise makes version 2 as a draft")
    check(c.get(f"/api/quotes/{q['id']}").json()["status"] == "sent",
          "version 1 stays with the customer meanwhile")
    r = c.post(f"/api/quotes/{q['id']}/revise", json={"lines": LABOUR(210)})
    check(r.json()["id"] == v2["id"], "saving again updates that draft, no second version 2")
    # Revising the draft itself used to make version 3 and retire version 2,
    # leaving version 1 live: sending 3 then put two offers on the portal.
    r = c.post(f"/api/quotes/{v2['id']}/revise", json={"lines": LABOUR(220)})
    check(r.json()["id"] == v2["id"] and r.json()["version"] == 2,
          "revising the open draft edits it, no version 3 beside a live version 1")
    portal = c.get(f"/api/portal/{token}").json()
    check([x["id"] for x in portal["quotes"]] == [q["id"]], "the customer's link shows version 1 only")
    r = c.post(f"/api/portal/{token}/quotes/{q['id']}/accept",
               json={"name": "Hausverwaltung Test", "version": 1, "gross_total": float(sent["gross_total"]) + 5})
    check(r.status_code == 409, f"a total other than the stored one is refused ({r.status_code})")
    r = c.post(f"/api/quotes/{v2['id']}/send")
    check(r.json()["quote"]["quote_number"] == sent["quote_number"] + "-V2",
          f"version 2 keeps the number with -V2 ({r.json()['quote'].get('quote_number')})")
    check(c.get(f"/api/quotes/{q['id']}").json()["status"] == "superseded",
          "and sending it retires version 1")
    r = c.post(f"/api/portal/{token}/quotes/{q['id']}/accept",
               json={"name": "Hausverwaltung Test", "version": 1, "gross_total": float(sent["gross_total"])})
    check(r.status_code == 409, f"a 'yes' to the old version is refused as stale ({r.status_code})")
    shown = [x for x in c.get(f"/api/portal/{token}").json()["quotes"] if x["id"] == v2["id"]][0]
    r = c.post(f"/api/portal/{token}/quotes/{v2['id']}/accept",
               json={"name": "Hausverwaltung Test", "version": 2, "gross_total": float(shown["gross_total"])})
    check(r.status_code == 200 and abs(float(r.json()["gross_total"]) - float(shown["gross_total"])) < 0.01,
          "the version on screen is accepted at the price on screen")
    c.post(f"/api/quotes/{v2['id']}/reopen")
    check(c.get(f"/api/quotes/{q['id']}").json()["status"] == "superseded",
          "reopening version 2 does not bring version 1 back")

    step("the customer accepts version 1 while version 2 is still a draft")
    job = new_job("Angebot Wettlauf")
    a = c.post("/api/quotes", json={"job_id": job["id"], "lines": LABOUR(100)}).json()
    r = c.post(f"/api/quotes/{a['id']}/send")
    a, token = r.json()["quote"], r.json()["share_token"]
    b = c.post(f"/api/quotes/{a['id']}/revise", json={"lines": LABOUR(300)}).json()
    r = c.post(f"/api/portal/{token}/quotes/{a['id']}/accept",
               json={"name": "Hausverwaltung Test", "version": 1, "gross_total": float(a["gross_total"])})
    check(r.status_code == 200 and abs(float(r.json()["gross_total"]) - float(a["gross_total"])) < 0.01,
          "they get version 1 at version 1's price")
    r = c.post(f"/api/quotes/{b['id']}/send")
    check(r.status_code == 409, f"and version 2 can no longer be sent ({r.status_code})")

    # ── #10 ──────────────────────────────────────────────────────────────
    step("Abschlag, then Schlussrechnung, bills the contract once")
    job = new_job("Projekt mit Abschlag", "project")
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": LABOUR(100)}).json()
    q = c.post(f"/api/quotes/{q['id']}/accept").json()
    contract = float(q["gross_total"])
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 30})
    check(r.status_code == 201 and r.json()["type"] == "abschlag",
          f"the Zahlungsanfragen path drafts an Abschlag ({r.status_code})")
    ab = c.post(f"/api/invoices/{r.json()['id']}/issue", json=SERVICE).json()
    check(abs(float(ab["gross_total"]) - contract * 0.3) < 0.02,
          f"for 30 % of the contract ({ab['gross_total']})")
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"amount_gross": contract})
    check(r.status_code == 400, f"an Abschlag above what is open is refused ({r.status_code})")
    fin = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    check(fin["type"] == "schluss", f"the next invoice is the Schlussrechnung ({fin['type']})")
    fin = c.post(f"/api/invoices/{fin['id']}/issue", json=SERVICE).json()
    check(abs(float(fin["outstanding"]) - (contract - float(ab["gross_total"]))) < 0.02,
          f"which asks only for the rest ({fin['outstanding']})")
    prior = fin.get("prior_abschlaege") or []
    check(len(prior) == 1 and abs(float(prior[0]["vat"]) - float(ab["vat_total"])) < 0.01,
          "and deducts the Abschlag's VAT, not only its gross")
    pdf = c.get(f"/api/invoices/{fin['id']}/pdf").content
    try:
        import pdfplumber
        text = "\n".join(p.extract_text() or "" for p in pdfplumber.open(io.BytesIO(pdf)).pages)
        check(ab["invoice_number"] in text, "the PDF names the deducted Abschlag")
    except ImportError:
        print("  (pdfplumber not installed; PDF text not checked)")
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 10})
    check(r.status_code in (400, 409), f"no Abschlag after the Schlussrechnung ({r.status_code})")
    # Cancelling a deducted Abschlag alone would let the customer off its
    # amount twice — by the Storno and by the deduction on the final invoice.
    r = c.post(f"/api/invoices/{ab['id']}/storno", json={"reason": "Test"})
    check(r.status_code == 409 and fin["invoice_number"] in (detail(r) or ""),
          f"an Abschlag the Schlussrechnung deducts cannot be cancelled alone ({r.status_code})")

    # ── #12 ──────────────────────────────────────────────────────────────
    step("payments are checked")
    url = f"/api/invoices/{fin['id']}/payments"
    open_amt = float(fin["outstanding"])
    check(c.post(url, json={"amount": -5}).status_code == 422, "a negative amount is refused")
    check(c.post(url, json={"amount": open_amt + 1}).status_code == 400,
          "so is more than is open")
    check(c.post(url, json={"amount": 10, "paid_on": str(date.today() + timedelta(days=5))}
                 ).status_code == 400, "and a date in the future")
    r = c.post(url, json={"amount": 100, "paid_on": str(date.today())})
    check(r.status_code == 201 and abs(float(r.json()["outstanding"]) - (open_amt - 100)) < 0.02,
          "a real one is recorded and reduces what is open")

    # ── #13 / #14 ────────────────────────────────────────────────────────
    step("drafts can be finished or thrown away")
    job = new_job("Entwurf fortsetzen")
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": LABOUR(50)}).json()
    c.post(f"/api/quotes/{q['id']}/accept")
    d1 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    d2 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    check(d1["id"] == d2["id"], "'Weiter bearbeiten' resumes the draft instead of adding one")
    check(c.post(f"/api/invoices/{d1['id']}/payments", json={"amount": 10}).status_code == 400,
          "a draft takes no payment")
    check(c.delete(f"/api/invoices/{d1['id']}").status_code == 204, "a draft can be deleted")
    check(c.delete(f"/api/invoices/{fin['id']}").status_code == 409, "an issued invoice cannot")
    ext = c.post("/api/invoices", json={"customer_id": cust["id"], "lines": [
        {"kind": "other", "description": "Extern", "qty": 1, "unit": "psch", "unit_price": 80}]}).json()
    r = c.post(f"/api/invoices/{ext['id']}/issue", json=SERVICE)
    check(r.status_code == 200 and r.json().get("invoice_number"),
          "an external draft (no job) can be issued")

    step("a stale draft cannot bill the contract a second time")
    job = new_job("Alter Entwurf")
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": LABOUR(70)}).json()
    c.post(f"/api/quotes/{q['id']}/accept")
    first = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    stale = c.post("/api/invoices", json={"job_id": job["id"], "customer_id": cust["id"], "lines": [
        {k: l[k] for k in ("kind", "description", "unit", "source_quote_line_id")}
        | {"qty": float(l["qty"]), "unit_price": float(l["unit_price"])}
        for l in first["lines"]]}).json()
    check(c.post(f"/api/invoices/{first['id']}/issue", json=SERVICE).status_code == 200, "the first one is issued")
    r = c.post(f"/api/invoices/{stale['id']}/issue", json=SERVICE)
    check(r.status_code == 400 and first["id"] != stale["id"],
          f"the older copy of the same positions is refused ({r.status_code} {detail(r)})")

    step("a job with no quote can still be invoiced")
    job = new_job("Telefonauftrag")
    r = c.post(f"/api/jobs/{job['id']}/draft-invoice")
    check(r.status_code == 201 and not r.json().get("lines"),
          f"it gets an empty draft ({r.status_code} {detail(r) if r.status_code >= 400 else ''})")
    e = r.json()
    r = c.post(f"/api/invoices/{e['id']}/issue", json=SERVICE)
    check(r.status_code == 400 and "Position" in (detail(r) or ""),
          f"which cannot be issued empty, said in German ({detail(r)})")
    c.put(f"/api/invoices/{e['id']}/lines", json={"lines": [
        {"kind": "labor", "description": "Reparatur", "qty": 2, "unit": "h", "unit_price": 60}]})
    r = c.post(f"/api/invoices/{e['id']}/issue", json=SERVICE)
    check(r.status_code == 200, "and is issued once it has a position")

print(f"\n{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
