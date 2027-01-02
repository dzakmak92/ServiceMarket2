"""Issuing, end to end against a scratch database: no job billed twice by
accident, no invoice the customer cannot pay, no draft stuck on a stale tax
status.

    DATABASE_URL=postgresql://…/servicemarket_test python3 tests/test_issue_guards_db.py

A script, like test_billing_dead_ends.py: it needs a real Postgres with the
migrations applied. Without DATABASE_URL it skips.

  · jrn-01 — a second standard invoice on a job that already has its invoice
    is refused (409 job_already_invoiced, naming it) unless the pro confirms
    it; Abschlag → Schlussrechnung, a Nachtrag billed after the final invoice
    and a reissue after a Storno still need no confirmation;
  · inv-01 — readiness warns when there is no bank account; an invoice issued
    without one keeps its PDF as issued, but the customer's page offers the
    account entered since; an invoice issued afterwards carries it;
  · inv-02 — an Austrian draft drawn up before "Kleinunternehmer" was ticked
    stops asking for a UID and is issued without VAT.
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the issue-guard test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "issue-guard-test-local-only-not-a-secret")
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


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


def pdf_text(data: bytes) -> str:
    try:
        import pdfplumber
    except ImportError:
        return ""
    return "\n".join(p.extract_text() or "" for p in pdfplumber.open(io.BytesIO(data)).pages)


SERVICE = {"service_date_start": "2026-12-01"}
LINE = [{"kind": "labor", "description": "Prüfung", "qty": 1, "unit": "Stk",
         "unit_price": 149.5}]
IBAN = "AT611904300234573201"
TAG = os.getpid()


def new_pro(c, name, *, uid=None, iban=None):
    c.cookies.clear()
    email = f"{name}-{TAG}@issue-guard.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Sichergenug!23", "name": name,
        "accepted_terms": True, "accepted_privacy": True})
    if r.status_code >= 400:
        print("cannot register:", r.status_code, detail(r))
        sys.exit(1)
    c.post("/api/auth/login", json={"email": email, "password": "Sichergenug!23"})
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": "AT", "name": "Test", "surname": name, "phone": "+43 660 1234567",
        "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": name, "company_name": f"{name} e.U.", "lang": "de"})
    if r.status_code >= 400:
        print("cannot onboard:", r.status_code, detail(r))
        sys.exit(1)
    patch = {k: v for k, v in (("vat_id", uid), ("bank_iban", iban)) if v}
    if patch:
        r = c.patch("/api/profile/pro", json=patch)
        if r.status_code >= 400:
            print("cannot set profile:", r.status_code, detail(r))
            sys.exit(1)
    return c.post("/api/customers", json={
        "name": "Kundin Test", "type": "private", "email": "kundin@issue-guard.example.com",
        "address": "Teststraße 1", "postal_code": "1010", "city": "Wien",
        "country": "AT"}).json()["customer"]


def share_token(c, job_id):
    j = c.get(f"/api/jobs/{job_id}").json()
    return (j.get("job") or j).get("share_token")


with TestClient(entry.app) as c:
    # ── jrn-01 ───────────────────────────────────────────────────────────
    step("jrn-01: a job is not billed twice without being asked")
    cust = new_pro(c, "doppelt", uid="ATU12345678", iban=IBAN)
    job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": "Wartung"}).json()
    d1 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{d1['id']}/lines", json={"lines": LINE})
    first = c.post(f"/api/invoices/{d1['id']}/issue", json=SERVICE).json()
    check(bool(first.get("invoice_number")), f"the first invoice is issued ({first.get('invoice_number')})")
    d2 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{d2['id']}/lines", json={"lines": LINE})
    rd = c.get(f"/api/invoices/{d2['id']}/readiness").json()
    check((rd.get("already_invoiced") or {}).get("invoice_number") == first["invoice_number"],
          "readiness names the invoice a second one would duplicate")
    r = c.post(f"/api/invoices/{d2['id']}/issue", json=SERVICE)
    d = detail(r) if isinstance(detail(r), dict) else {}
    check(r.status_code == 409 and d.get("code") == "job_already_invoiced",
          f"a second hand-typed invoice is refused ({r.status_code})")
    check(d.get("invoice_number") == first["invoice_number"]
          and first["invoice_number"] in (d.get("message") or ""),
          "and the refusal names the existing invoice")
    check(c.get(f"/api/invoices/{d2['id']}").json()["status"] == "draft",
          "no number was consumed: it is still a draft")
    r = c.post(f"/api/invoices/{d2['id']}/issue", json={**SERVICE, "confirm_additional": True})
    second = r.json()
    check(r.status_code == 200 and second["invoice_number"] != first["invoice_number"],
          f"confirmed explicitly, the additional invoice is issued ({second.get('invoice_number')})")

    step("jrn-01: after a Storno the corrected invoice needs no confirmation")
    job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": "Korrektur"}).json()
    d1 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{d1['id']}/lines", json={"lines": LINE})
    wrong = c.post(f"/api/invoices/{d1['id']}/issue", json=SERVICE).json()
    r = c.post(f"/api/invoices/{wrong['id']}/storno", json={"reason": "Falscher Betrag"})
    check(r.status_code == 201, f"the wrong invoice is cancelled ({r.status_code})")
    d2 = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{d2['id']}/lines", json={"lines": LINE})
    r = c.post(f"/api/invoices/{d2['id']}/issue", json=SERVICE)
    check(r.status_code == 200, f"and the corrected one is issued straight away ({r.status_code})")

    step("jrn-01: Abschlag then Schlussrechnung, and a Nachtrag after it, still work")
    job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": "Projekt",
                                    "mode": "project"}).json()
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": LINE * 1}).json()
    q = c.post(f"/api/quotes/{q['id']}/accept").json()
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 30})
    ab = c.post(f"/api/invoices/{r.json()['id']}/issue", json=SERVICE)
    check(ab.status_code == 200, f"the Abschlag is issued ({ab.status_code})")
    fin = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    r = c.post(f"/api/invoices/{fin['id']}/issue", json=SERVICE)
    check(r.status_code == 200 and r.json()["type"] == "schluss",
          f"the Schlussrechnung needs no confirmation ({r.status_code} {detail(r) if r.status_code != 200 else ''})")
    token = share_token(c, job["id"])
    r = c.post(f"/api/jobs/{job['id']}/change-orders", json={
        "title": "Zusätzliche Steckdose", "items": [{"description": "Steckdose setzen",
                                                       "qty": 1, "unit_net": 80.0}],
        "vat_rate": 20, "kind": "labor"})
    co = r.json()
    c.post(f"/api/jobs/{job['id']}/change-orders/{co['id']}/send")
    r = c.post(f"/api/portal/{token}/change-orders/{co['id']}/approve", json={"name": "Kundin"})
    check(r.status_code in (200, 201), f"a Nachtrag is approved after the final invoice ({r.status_code})")
    extra = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    check(extra["type"] == "standard" and extra.get("lines")
          and all(l.get("source_change_order_id") for l in extra["lines"]),
          "the next draft carries only the Nachtrag")
    r = c.post(f"/api/invoices/{extra['id']}/issue", json=SERVICE)
    check(r.status_code == 200, f"and bills it without a confirmation ({r.status_code} {detail(r) if r.status_code != 200 else ''})")

    step("an Abschlag is a share of the contract with its approved Nachtrag")
    job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": "Vorzimmer", "mode": "project"}).json()
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": [
        {"kind": "labor", "description": "Ausmalen", "qty": 1, "unit": "flat", "unit_price": 1000}]}).json()
    c.post(f"/api/quotes/{q['id']}/accept")
    co = c.post(f"/api/jobs/{job['id']}/change-orders", json={
        "title": "Decke", "items": [{"description": "Decke streichen", "qty": 1, "unit_net": 80.0}],
        "vat_rate": 20, "kind": "material"}).json()
    c.post(f"/api/jobs/{job['id']}/change-orders/{co['id']}/send")
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 30}).json()
    gross = round(sum(float(x["net_amount"]) + float(x["vat_amount"]) for x in r["lines"]), 2)
    check(gross == 360.0, f"a Nachtrag only sent does not count ({gross})")
    c.delete(f"/api/invoices/{r['id']}")
    c.post(f"/api/portal/{share_token(c, job['id'])}/change-orders/{co['id']}/approve", json={"name": "Kundin"})
    j = c.get(f"/api/jobs/{job['id']}").json()
    check(float((j.get("job") or j)["order_value"]) == 1296.0, "the job is worth 1.296,00 with it")
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 30}).json()
    gross = round(sum(float(x["net_amount"]) + float(x["vat_amount"]) for x in r["lines"]), 2)
    check(gross == 388.8, f"30 % of 1.296,00 once approved ({gross})")
    check({x["kind"]: float(x["net_amount"]) for x in r["lines"]} == {"labor": 300.0, "material": 24.0}
          and "inkl. Nachtrag" in r["lines"][0]["description"],
          f"split by kind and worded so ({r['lines'][0]['description']})")
    ab = c.post(f"/api/invoices/{r['id']}/issue", json=SERVICE).json()
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"amount_gross": 907.5})
    check(r.status_code == 400 and "1.296,00" in detail(r), f"more than what is left is refused ({detail(r)})")
    r = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"amount_gross": 907.2})
    check(r.status_code == 201, f"all of what is left is not ({r.status_code})")
    c.delete(f"/api/invoices/{r.json()['id']}")
    fin = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    fin = c.post(f"/api/invoices/{fin['id']}/issue", json=SERVICE).json()
    check(float(fin["gross_total"]) == 1296.0 and float(fin["outstanding"]) == 907.2,
          f"the Schlussrechnung deducts it ({fin['gross_total']}, {fin['outstanding']} left)")

    step("Offen: what is still owed, without credit notes")
    st = c.post(f"/api/invoices/{ab['id']}/storno", json={"reason": "Test"})
    c.post(f"/api/invoices/{fin['id']}/storno", json={"reason": "Test"})
    c.post(f"/api/invoices/{first['id']}/payments", json={"amount": 10})
    rows = c.get("/api/invoices", params={"payment_state": "open", "per_page": 200}).json()
    stats = c.get("/api/invoices/stats").json()
    check(not any(i["type"] == "storno" or i.get("cancelled_at") for i in rows["invoices"]),
          "no credit note and nothing cancelled is listed")
    check(rows["total"] == stats["pending_count"] > 0, f"as many as the tile says ({rows['total']}, {stats['pending_count']})")
    check("partial" in {i["payment_state"] for i in rows["invoices"]}, "a part-paid one is still open")

    step("finished first, then a Nachtrag and an Abschlag: the draft becomes the Schlussrechnung")
    who = new_pro(c, "zuerstfertig", uid="ATU12345678", iban=IBAN)
    job = c.post("/api/jobs", json={"customer_id": who["id"], "title": "Diele"}).json()
    q = c.post("/api/quotes", json={"job_id": job["id"], "lines": [
        {"kind": "labor", "description": "Ausmalen", "qty": 1, "unit": "flat", "unit_price": 1000}]}).json()
    c.post(f"/api/quotes/{q['id']}/accept")
    done = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    check(done["type"] == "standard" and len(done["lines"]) == 1, "a plain draft with the quote")
    co = c.post(f"/api/jobs/{job['id']}/change-orders", json={
        "title": "Türrahmen", "items": [{"description": "Türrahmen", "qty": 2.5, "unit_net": 40.0}],
        "vat_rate": 20, "kind": "labor"}).json()
    check("2,5 x Türrahmen à € 40,00" in co["description"], f"the Nachtrag text is in German figures ({co['description']})")
    c.post(f"/api/jobs/{job['id']}/change-orders/{co['id']}/send")
    c.post(f"/api/portal/{share_token(c, job['id'])}/change-orders/{co['id']}/approve", json={"name": "Kundin"})
    d = c.get(f"/api/invoices/{done['id']}").json()
    check(d["type"] == "standard" and sum(float(l["net_amount"]) for l in d["lines"]) == 1100.0,
          "the approved Nachtrag is on the draft")
    ab2 = c.post(f"/api/jobs/{job['id']}/abschlag-invoice", json={"percent": 30}).json()
    ab2 = c.post(f"/api/invoices/{ab2['id']}/issue", json=SERVICE).json()
    again = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    check(again["id"] == done["id"] and again["type"] == "schluss" and len(again["lines"]) == 2,
          f"the same draft is now the Schlussrechnung ({again['type']}, {len(again['lines'])} lines)")
    r = c.post(f"/api/invoices/{done['id']}/issue", json=SERVICE)
    got = r.json()
    check(r.status_code == 200 and float(got["gross_total"]) == 1320.0 and float(got["outstanding"]) == 924.0,
          f"it is issued and deducts the Abschlag ({r.status_code} {got.get('gross_total')}, {got.get('outstanding')})")
    ov = c.get(f"/api/jobs/{job['id']}/overview").json()
    rev = (ov.get("pl") or ov.get("profit") or ov).get("revenue_eur")
    check(rev == 1100.0, f"the job earned 1.100,00 net, the Abschlag counted once ({rev})")
    worth = c.get(f"/api/customers/{who['id']}").json()
    worth = (worth.get("customer") or worth)["lifetime_value"]
    check(float(worth) == 1320.0, f"and the customer is worth 1.320,00 ({worth})")
    for x in (got, ab2):
        c.post(f"/api/invoices/{x['id']}/storno", json={"reason": "Test"})
    worth = c.get(f"/api/customers/{who['id']}").json()
    worth = (worth.get("customer") or worth)["lifetime_value"]
    check(float(worth) == 0.0, f"and nothing once both are cancelled ({worth})")

    step("the quote's 10 % is for the quote, a Nachtrag is billed in full")
    for late in (False, True):
        who = new_pro(c, f"rabatt{int(late)}", uid="ATU12345678", iban=IBAN)
        job = c.post("/api/jobs", json={"customer_id": who["id"], "title": "Diele"}).json()
        q = c.post("/api/quotes", json={"job_id": job["id"], "discount_pct": 10, "lines": [
            {"kind": "labor", "description": "Ausmalen", "qty": 1, "unit": "flat", "unit_price": 1000}]}).json()
        c.post(f"/api/quotes/{q['id']}/accept")
        if late:
            first = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
            check(float(first["discount_pct"]) == 10.0, "without a Nachtrag the discount is one for the whole invoice")
        co = c.post(f"/api/jobs/{job['id']}/change-orders", json={
            "title": "Rahmen", "net_amount": 100, "vat_rate": 20, "kind": "labor"}).json()
        c.post(f"/api/jobs/{job['id']}/change-orders/{co['id']}/send")
        c.post(f"/api/portal/{share_token(c, job['id'])}/change-orders/{co['id']}/approve", json={"name": "Kundin"})
        if not late:
            pv = c.get(f"/api/jobs/{job['id']}/invoice-preview").json()
            check(pv["discount_pct"] == 0 and [float(l["discount_pct"] or 0) for l in
                  (dict({"discount_pct": 0}, **x) for x in pv["lines"])] == [10.0, 0.0],
                  "the preview shows it on the quote's line only")
        d = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
        got = c.post(f"/api/invoices/{d['id']}/issue", json=SERVICE).json()
        check(float(got["net_total"]) == 1000.0 and float(got["gross_total"]) == 1200.0,
              f"{'approved after' if late else 'before'} the draft: 900 + 100 net ({got.get('net_total')})")

    # ── inv-01 ───────────────────────────────────────────────────────────
    step("inv-01: an invoice without bank details is warned about and still payable")
    cust = new_pro(c, "ohnebank", uid="ATU12345678")
    job = c.post("/api/jobs", json={"customer_id": cust["id"], "title": "Malerei"}).json()
    d = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{d['id']}/lines", json={"lines": LINE})
    c.patch(f"/api/invoices/{d['id']}", json=SERVICE)
    rd = c.get(f"/api/invoices/{d['id']}/readiness").json()
    check(rd["ready"] and [w["code"] for w in rd.get("warnings") or []] == ["supplier_bank"],
          "readiness is ready but warns that there is no bank account")
    old = c.post(f"/api/invoices/{d['id']}/issue", json=SERVICE).json()
    old_pdf = c.get(f"/api/invoices/{old['id']}/pdf").content
    token = share_token(c, job["id"])
    p = c.get(f"/api/portal/{token}").json()
    check(p["invoices"][0]["payment"] is None, "with no account anywhere there is nothing to show")
    r = c.patch("/api/profile/pro", json={"bank_iban": IBAN, "bank_account_holder": "Ohnebank e.U."})
    check(r.status_code < 400, "the pro enters an IBAN afterwards")
    rd = c.get(f"/api/invoices/{d['id']}/readiness").json()
    p = c.get(f"/api/portal/{token}").json()
    pay = p["invoices"][0]["payment"] or {}
    check(pay.get("iban") == IBAN and pay.get("from_profile") is True and bool(pay.get("qr")),
          "the customer's page now offers that account and a GiroCode for the open invoice")
    check(c.get(f"/api/invoices/{old['id']}/pdf").content == old_pdf,
          "the issued PDF is not touched: it is served as archived")
    if old_pdf:
        text = pdf_text(old_pdf)
        if text:
            check(IBAN not in text.replace(" ", ""), "and still carries no IBAN")
    d = c.post("/api/invoices", json={"customer_id": cust["id"], "lines": LINE, **SERVICE}).json()
    rd = c.get(f"/api/invoices/{d['id']}/readiness").json()
    check(not rd.get("warnings"), "with an IBAN on file the warning is gone")
    new = c.post(f"/api/invoices/{d['id']}/issue", json=SERVICE).json()
    text = pdf_text(c.get(f"/api/invoices/{new['id']}/pdf").content)
    if text:
        check(IBAN in text.replace(" ", ""), "an invoice issued afterwards prints the IBAN")
    else:
        check(IBAN in str(new.get("pro_snapshot")), "an invoice issued afterwards carries the IBAN")

    # ── inv-02 ───────────────────────────────────────────────────────────
    step("inv-02: a draft follows the switch to Kleinunternehmer")
    cust = new_pro(c, "klein", iban=IBAN)
    d = c.post("/api/invoices", json={"customer_id": cust["id"], "lines": LINE, **SERVICE}).json()
    rd = c.get(f"/api/invoices/{d['id']}/readiness").json()
    check([m["code"] for m in rd["missing"]] == ["supplier_vat_id"],
          "before: an Austrian business is asked for its UID")
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": True, "tax_number": "12 345/6789"})
    rd = c.get(f"/api/invoices/{d['id']}/readiness").json()
    check(rd["ready"] and not rd["missing"], f"after ticking Kleinunternehmer it is ready ({rd['missing']})")
    g = c.get(f"/api/invoices/{d['id']}").json()
    check(g["is_kleinunternehmer"] and all(l["tax_treatment"] == "kleinunternehmer"
                                           for l in g["lines"]),
          "and the draft on screen is a Kleinunternehmer draft, without VAT")
    r = c.post(f"/api/invoices/{d['id']}/issue", json=SERVICE)
    inv = r.json()
    check(r.status_code == 200 and float(inv["vat_total"]) == 0
          and float(inv["gross_total"]) == 149.5,
          f"issued without VAT ({r.status_code} {inv.get('vat_total')})")
    check(any("§ 6 Abs. 1 Z 27" in n for n in inv.get("legal_notes") or []),
          "with the Kleinunternehmer note")
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": False, "vat_id": "ATU12345678"})
    again = c.get(f"/api/invoices/{inv['id']}").json()
    check(again["is_kleinunternehmer"] and float(again["vat_total"]) == 0,
          "an issued invoice keeps the status it was issued with")

print()
if fails:
    print(f"{len(fails)} FAILED")
    sys.exit(1)
print("all passed")
