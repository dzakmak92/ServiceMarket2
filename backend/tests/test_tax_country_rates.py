"""Receipts, deadlines and SVS follow the pro's tax country and the year.

  · tax-04: a German pro's receipts are booked at 19 / 7 / 0 %, not at
    Austria's 20 %; an Austrian pro keeps 20 / 13 / 10 / 0.
  · tax-05: the Austrian UVA is due on the 15th of the *second* month after
    the period (§ 21 Abs. 1 UStG 1994), the German UStVA on the 10th of the
    next (§ 18 Abs. 1 UStG), weekends shifted only in Germany.
  · tax-07: the SVS / ESt estimate uses the selected year's values.

The pure part always runs. The API part needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_tax_country_rates.py
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import tax_rules, uva_deadlines as D  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def pure() -> None:
    print("── receipt rates by country ──")
    check(tax_rules.receipt_rates("DE") == [19.0, 7.0, 0.0], "DE: 19 / 7 / 0")
    check(tax_rules.receipt_rates("AT") == [20.0, 13.0, 10.0, 0.0], "AT: 20 / 13 / 10 / 0")
    check(tax_rules.standard_rate("DE") == 19.0 and tax_rules.standard_rate("AT") == 20.0,
          "the default is each country's standard rate")

    print("── Austria: the 15th of the second month after the period ──")
    check([D.at_deadline(2026, quarter=q) for q in (1, 2, 3, 4)]
          == [date(2026, 5, 15), date(2026, 8, 15), date(2026, 11, 15), date(2027, 2, 15)],
          "Q1–Q4 → 15 May, 15 Aug, 15 Nov, 15 Feb of the next year")
    check(D.at_deadline(2026, month=1) == date(2026, 3, 15), "January → 15 March")
    check(D.at_deadline(2026, month=11) == date(2027, 1, 15), "November → 15 January next year")
    check(D.at_deadline(2026, month=12) == date(2027, 2, 15), "December → 15 February next year")
    check(D.at_deadline(2026, quarter=3).weekday() == 6,
          "15 Nov 2026 is a Sunday and is not moved (no source read says it moves)")

    print("── Germany: the 10th after the period, weekend shifted, DFV +1 month ──")
    check(D.de_deadline(2026, quarter=1) == date(2026, 4, 10), "Q1 → Fri 10 April")
    check(D.de_deadline(2026, quarter=4) == date(2027, 1, 11), "Q4 → Mon 11 Jan 2027")
    check(D.de_deadline(2026, quarter=1, extended=True) == date(2026, 5, 11),
          "Q1 with Dauerfristverlängerung → Mon 11 May (10th is a Sunday)")
    check(D.de_deadline(2026, month=12, extended=True) == date(2027, 2, 10),
          "December with DFV → 10 Feb 2027")

    s = D.schedule("AT", 2026)
    check(len(s["quarterly"]) == 4 and len(s["monthly"]) == 12, "the schedule has both rhythms")
    check(s["quarterly"][3]["due"] == "2027-02-15" and "due_extended" not in s["quarterly"][0],
          "AT Q4 rolls into the next year; no DFV in Austria")
    s = D.schedule("DE", 2026)
    check(s["quarterly"][0]["due_extended"] == "2026-05-11" and s["weekend_shift"],
          "DE carries the DFV date and says weekends shift")


def api() -> None:
    if not os.environ.get("DATABASE_URL"):
        print("SKIP: API part needs DATABASE_URL")
        return
    os.environ.setdefault("JWT_SECRET", "tax-rates-local-only-not-a-secret")
    os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
    import importlib.util
    from fastapi.testclient import TestClient

    spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    today = date.today()
    q = (today.month - 1) // 3 + 1

    def pro(c, country: str, city: str, plz: str) -> None:
        email = f"taxrates-{country.lower()}-{uuid.uuid4().hex[:10]}@example.com"
        c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": f"{country} Test",
            "accepted_terms": True, "accepted_privacy": True})
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        r = c.post("/api/auth/onboarding", json={
            "country": country, "address": "Werkstraße 4", "postal_code": plz,
            "city": city, "contact_person": "Ali Test", "company_name": f"Test Bau {country}"})
        check(r.status_code in (200, 201), f"onboarded as {country} ({r.status_code})")

    with TestClient(entry.app) as c:
        print("── DE pro ──")
        pro(c, "DE", "München", "80331")
        r = c.get("/api/tax/receipt-vat-rates").json()
        check(r == {"country": "DE", "rates": [19.0, 7.0, 0.0], "default": 19.0},
              f"the form is offered 19 / 7 / 0 ({r})")
        d = today.replace(day=1).isoformat()
        r = c.post("/api/tax/expenses", json={"expense_date": d, "vendor": "Baumarkt",
                                              "gross_amount": 119}).json()
        check(float(r["vat_rate"]) == 19 and float(r["net_amount"]) == 100
              and float(r["vat_amount"]) == 19,
              f"no rate sent → 19 %: 119 = 100 + 19 ({r.get('net_amount')}, {r.get('vat_amount')})")
        r7 = c.post("/api/tax/receipts", json={"expense_date": d, "gross_amount": 107,
                                               "vat_rate": 7})
        check(r7.status_code == 201 and float(r7.json()["vat_amount"]) == 7, "7 % is accepted")
        bad = c.post("/api/tax/expenses", json={"expense_date": d, "gross_amount": 120,
                                                "vat_rate": 20})
        check(bad.status_code == 400 and "20" in bad.json().get("detail", ""),
              f"20 % is refused for a German pro ({bad.status_code})")
        bad = c.patch(f"/api/tax/expenses/{r['id']}", json={"vat_rate": 13})
        check(bad.status_code == 400, f"and cannot be patched in ({bad.status_code})")
        ok = c.patch(f"/api/tax/expenses/{r['id']}", json={"description": "Schrauben"})
        check(ok.status_code == 200 and float(ok.json()["vat_rate"]) == 19,
              "a patch without a rate keeps the stored one")
        u = c.get("/api/tax/ust-va", params={"year": today.year, "quarter": q}).json()
        kz66 = {k["kz"]: k for k in u.get("kennzahlen", [])}.get("66", {})
        check(u.get("input_vat") == 26.0 and kz66.get("tax") == 26.0,
              f"Kz 66 Vorsteuer is 19 + 7 = 26 ({u.get('input_vat')})")
        e = c.get("/api/tax/eur", params={"year": today.year}).json()
        check(e.get("expenses_net") == 200.0, f"the EÜR books 100 + 100 net ({e.get('expenses_net')})")
        dl = c.get("/api/tax/deadlines", params={"year": 2026}).json()
        check(dl["country"] == "DE" and dl["quarterly"][0]["due"] == "2026-04-10",
              "the deadline schedule is German")

        print("── AT pro ──")
        pro(c, "AT", "Wien", "1010")
        r = c.get("/api/tax/receipt-vat-rates").json()
        check(r["rates"] == [20.0, 13.0, 10.0, 0.0] and r["default"] == 20.0,
              "the form is offered 20 / 13 / 10 / 0")
        d = today.replace(day=1).isoformat()
        r = c.post("/api/tax/expenses", json={"expense_date": d, "gross_amount": 120}).json()
        check(float(r["vat_rate"]) == 20 and float(r["vat_amount"]) == 20, "no rate sent → 20 %")
        r = c.post("/api/tax/expenses", json={"expense_date": d, "gross_amount": 113,
                                              "vat_rate": 13})
        check(r.status_code == 201, "13 % is accepted")
        bad = c.post("/api/tax/expenses", json={"expense_date": d, "gross_amount": 119,
                                                "vat_rate": 19})
        check(bad.status_code == 400, "19 % is refused for an Austrian pro")
        u = c.get("/api/tax/ust-va", params={"year": 2026, "quarter": 1}).json()
        check(u.get("deadline") == "2026-05-15", f"UVA Q1 2026 due 15 May ({u.get('deadline')})")
        u = c.get("/api/tax/ust-va", params={"year": 2026, "month": 12}).json()
        check(u.get("deadline") == "2027-02-15", f"December 2026 due 15 Feb 2027 ({u.get('deadline')})")
        dl = c.get("/api/tax/deadlines", params={"year": 2026}).json()
        check([x["due"] for x in dl["quarterly"]]
              == ["2026-05-15", "2026-08-15", "2026-11-15", "2027-02-15"],
              "the Reports schedule is computed, not the old 15 April/July/October/January")
        s = c.get("/api/tax/svs", params={"year": 2026, "profit_eur": 60000}).json()
        check(s["year"] == 2026 and s["vorsorge_eur"] == 918.0 and s["values_note"] is None,
              f"SVS 2026 with Selbständigenvorsorge ({s.get('vorsorge_eur')})")
        s = c.get("/api/tax/svs", params={"year": 2027, "profit_eur": 60000}).json()
        check(s["year"] == 2027 and s["values_year"] == 2026 and "bitte prüfen" in s["values_note"],
              "2027 is labelled as computed with 2026 values")
        e = c.get("/api/tax/income-tax", params={"year": 2025, "taxable_profit_eur": 13400}).json()
        check(e["year"] == 2025 and e["estimated_tax_eur"] == round((13400 - 13308) * .2, 2),
              "income tax for 2025 uses the 2025 bands")
        c.post("/api/tax/expenses", json={"expense_date": d, "gross_amount": 1000,
                                          "vat_rate": 0, "category": "SVS-Beiträge"})
        li = c.get("/api/tax/liability", params={"year": today.year}).json()
        check(li["svs_expenses_excluded_eur"] == 1000.0,
              "SVS booked as an expense is left out of the estimate's profit")


if __name__ == "__main__":
    pure()
    api()
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    sys.exit(1 if fails else 0)
