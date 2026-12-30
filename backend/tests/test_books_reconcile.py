"""The EÜR and the USt-VA reconcile, and each issued euro is counted once.

Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_books_reconcile.py

What it pins down, on one Austrian business whose invoices are all paid:

  · EÜR income is netted per payment by the invoice it pays — a mixed
    20/10 % invoice paid in two halves, an Abschlag and its Schlussrechnung
    paid on the Restbetrag — and issuing or cancelling an unrelated invoice
    does not move it (it used to: the year's overall ratio was applied);
  · money paid on an invoice that is then cancelled is listed as an open
    credit, and "Rückzahlung erfassen" books it back out, after which
    income_net / income_vat equal the year's USt-VA output net / VAT;
  · the SVS estimate and the year PDF run on the same corrected figure;
  · "Ausgestellt YTD", "Diesen Monat" and revenue.csv count a job billed
    with an Abschlag once, and agree with the USt-VA;
  · a Kleinunternehmer's income has no VAT taken out of it.
"""
from __future__ import annotations

import csv
import io
import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the books reconcile test")
    sys.exit(0)
os.environ.setdefault("JWT_SECRET", "books-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

TODAY = date.today().isoformat()
YEAR = date.today().year
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def near(a, b):
    return abs(float(a) - float(b)) < 0.005


def pro(c, country="AT", klein=False):
    email = f"books-{uuid.uuid4().hex[:10]}@example.com"
    c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Books Test",
        "accepted_terms": True, "accepted_privacy": True})
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    c.post("/api/auth/onboarding", json={
        "country": country, "address": "Werkgasse 4",
        "postal_code": "1100" if country == "AT" else "10115",
        "city": "Wien" if country == "AT" else "Berlin",
        "contact_person": "Ali Test", "company_name": "Malerei Books"})
    patch = {"invoice_country": country, "business_country": country,
             "is_kleinunternehmer": klein}
    patch.update({"vat_id": "ATU12345678"} if country == "AT"
                 else {"vat_id": "DE123456789", "tax_number": "30/123/45678"})
    r = c.patch("/api/profile/pro", json=patch)
    assert r.status_code < 400, r.text
    cust = c.post("/api/customers", json={
        "name": "Erika Muster", "address": "Gasse 2",
        "postal_code": "1020" if country == "AT" else "10119",
        "city": "Wien" if country == "AT" else "Berlin", "country": country,
        "force": True}).json()
    cust = (cust.get("customer") or cust)["id"]
    job = c.post("/api/jobs", json={"title": "Bad", "customer_id": cust}).json()
    return cust, (job.get("job") or job)["id"]


def line(net, rate=20):
    return {"description": "Arbeit", "qty": 1, "unit": "pcs", "unit_price": net,
            "kind": "labor", "tax_treatment": "standard" if rate == 20 else "reduced"}


def main() -> int:
    with TestClient(entry.app) as c:
        cust, job = pro(c)

        def issued(lines, **extra):
            inv = c.post("/api/invoices", json={
                "customer_id": cust, "service_date_start": TODAY, "lines": lines,
                **extra}).json()
            r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
            assert r.status_code == 200, r.text
            return r.json()

        def paid(inv, amount):
            r = c.post(f"/api/invoices/{inv['id']}/payments",
                       json={"amount": amount, "paid_on": TODAY})
            assert r.status_code == 201, r.text

        def eur():
            return c.get("/api/tax/eur", params={"year": YEAR}).json()

        def ustva():
            return c.get("/api/tax/ust-va", params={"year": YEAR}).json()

        print("── a mixed 20/10 % invoice paid in two halves ──")
        mixed = issued([line(100), line(33.33, 10)])
        check(near(mixed["gross_total"], 156.66), f"gross 156,66 ({mixed['gross_total']})")
        paid(mixed, 78.33)
        paid(mixed, 78.33)
        e = eur()
        check(near(e["income_net"], 133.33) and near(e["income_vat"], 23.33),
              f"income net 133,33 / VAT 23,33, to the cent ({e['income_net']} / {e['income_vat']})")

        print("\n── an unrelated unpaid invoice does not move it ──")
        other = issued([line(1000, 10)])
        check(near(eur()["income_net"], 133.33),
              f"still 133,33 after a 10 % invoice is issued ({eur()['income_net']})")

        print("\n── Abschlag, then the Schlussrechnung paid on its Restbetrag ──")
        ab = issued([line(300)], job_id=job, type="abschlag")
        paid(ab, 360)
        sl = issued([line(1000), line(200, 10)], job_id=job, type="schluss")
        check(near(sl["outstanding"], 1060), f"the Schluss asks for 1.420 − 360 = 1.060 ({sl['outstanding']})")
        paid(sl, 500)
        paid(sl, 560)
        e = eur()
        check(near(e["income_net"], 133.33 + 1200) and near(e["income_vat"], 23.33 + 220),
              f"income net 1.333,33 / VAT 243,33 ({e['income_net']} / {e['income_vat']})")

        print("\n── a paid invoice is cancelled ──")
        wrong = issued([line(1000)])
        paid(wrong, 1200)
        before = eur()["income_net"]
        r = c.post(f"/api/invoices/{wrong['id']}/storno", json={"reason": "Falscher Kunde"})
        check(r.status_code == 201, f"stornoed ({r.status_code})")
        storno = r.json()
        e = eur()
        check(near(e["income_net"], before),
              f"the money received stays income until it is repaid ({e['income_net']})")
        credits = e.get("open_credits") or []
        check(len(credits) == 1 and credits[0]["invoice_number"] == wrong["invoice_number"]
              and near(credits[0]["amount"], 1200) and credits[0]["kind"] == "refund_due",
              f"and is listed as an open credit of 1.200 ({credits})")
        u = ustva()
        # EÜR has the 1.000 + 200 still held; the USt-VA has the unpaid 10 %
        # invoice (1.000 + 100) instead.
        check(near(e["income_net"] - u["output_net"], 1000 - 1000)
              and near(e["income_vat"] - u["output_vat"], 200 - 100),
              f"before the repayment they differ by the credit less the unpaid invoice "
              f"({e['income_net']} / {u['output_net']}, {e['income_vat']} / {u['output_vat']})")

        print("\n── the year PDF says so ──")
        from pypdf import PdfReader
        pdf = c.get("/api/tax/year-end.pdf", params={"year": YEAR})
        text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
        check(pdf.status_code == 200 and "Offene Kundenguthaben" in text
              and wrong["invoice_number"] in text,
              "the year PDF names the open credit")

        r = c.post("/api/tax/accountant-share", params={"year": YEAR})
        tok = (r.json() or {}).get("token") or (r.json() or {}).get("accountant_token")
        acc = c.get(f"/api/tax/public/accountant/{tok}").json()
        oc = acc["eur"]["open_credits"]
        check(len(oc) == 1 and "customer" not in oc[0],
              f"the accountant's view lists it without the customer's name ({oc})")

        print("\n── Rückzahlung erfassen ──")
        r = c.post(f"/api/invoices/{mixed['id']}/refunds", json={"amount": 10})
        check(r.status_code == 400, f"refused on an invoice that is not cancelled ({r.status_code})")
        r = c.post(f"/api/invoices/{storno['id']}/refunds", json={"amount": 10})
        check(r.status_code == 400, f"refused on the Storno itself ({r.status_code})")
        r = c.post(f"/api/invoices/{wrong['id']}/refunds", json={"amount": 1300})
        check(r.status_code == 400, f"refused above the 1.200 held ({r.status_code})")
        r = c.post(f"/api/invoices/{wrong['id']}/refunds",
                   json={"amount": 1200, "paid_on": TODAY, "note": "Rücküberweisung"})
        check(r.status_code == 201, f"booked ({r.status_code} {r.text[:120] if r.status_code >= 400 else ''})")
        inv = r.json()
        check(near(inv["paid_total"], 0) and any(float(p["amount"]) == -1200 for p in inv["payments"]),
              f"as a payment of −1.200 ({inv['paid_total']})")
        r = c.post(f"/api/invoices/{wrong['id']}/refunds", json={"amount": 1})
        check(r.status_code == 400, f"nothing left to repay ({r.status_code})")
        e = eur()
        check(not e["open_credits"], "no open credit is left")

        print("\n── cancel the unrelated unpaid invoice; now everything issued is paid ──")
        r = c.post(f"/api/invoices/{other['id']}/storno", json={"reason": "Doppelt erfasst"})
        check(r.status_code == 201, "stornoed")
        e, u = eur(), ustva()
        check(near(e["income_net"], 1333.33), f"income net 1.333,33 ({e['income_net']})")
        check(near(e["income_net"], u["output_net"]) and near(e["income_vat"], u["output_vat"]),
              f"EÜR = USt-VA: net {e['income_net']} / {u['output_net']}, "
              f"VAT {e['income_vat']} / {u['output_vat']}")

        print("\n── the SVS estimate runs on the same profit ──")
        svs = c.get("/api/tax/svs", params={"year": YEAR}).json()
        lia = c.get("/api/tax/liability", params={"year": YEAR}).json()
        check(near(svs.get("annual_profit_eur", -1), e["profit"]),
              f"SVS base is the EÜR profit ({svs.get('annual_profit_eur')} / {e['profit']})")
        check(lia.get("profit_eur") is None or near(lia["profit_eur"], e["profit"]),
              f"and so is the liability's ({lia.get('profit_eur')})")

        print("\n── issued revenue counts the Abschlag once ──")
        st = c.get("/api/invoices/stats", params={"year": YEAR}).json()
        issued_total = round(u["output_net"] + u["output_vat"], 2)
        check(near(st["issued_brutto"], issued_total),
              f"Ausgestellt = USt-VA net + VAT = {issued_total} ({st['issued_brutto']})")
        check(near(st["this_month_brutto"], issued_total),
              f"Diesen Monat the same ({st['this_month_brutto']})")
        body = c.get("/api/tax/exports/revenue.csv", params={"year": YEAR}).content.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(body), delimiter=";"))

        def col(k):
            return round(sum(float(x[k].replace(",", ".")) for x in rows), 2)
        check(near(col("Netto"), u["output_net"]) and near(col("USt"), u["output_vat"]),
              f"revenue.csv Netto/USt = USt-VA ({col('Netto')} / {col('USt')})")
        srow = next(x for x in rows if x["Rechnungsnummer"] == sl["invoice_number"])
        check(srow["Netto"] == "900,00" and srow["Rechnungsbetrag brutto"] == "1420,00"
              and srow["abzgl. Abschläge brutto"] == "360,00",
              f"the Schluss row: 900 net of 1.420 gross less 360 ({srow})")

        print("\n── a Kleinunternehmer has no VAT in their income ──")
        c.post("/api/auth/logout")
        c.headers.pop("Authorization", None)
        cust, job = pro(c, "AT", klein=True)
        k = issued([{"description": "Arbeit", "qty": 1, "unit": "pcs",
                     "unit_price": 450, "kind": "labor"}])
        paid(k, float(k["gross_total"]))
        e = eur()
        check(near(e["income_net"], 450) and near(e["income_vat"], 0),
              f"income 450 net, 0 VAT ({e['income_net']} / {e['income_vat']})")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
