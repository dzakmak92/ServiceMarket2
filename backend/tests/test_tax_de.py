"""German tax screens: UStVA Kennzahlen, deadlines, no Austrian SVS.

The pure part (Kennzahl mapping and deadlines) always runs. The API part
needs a scratch database, like test_ustva_lifecycle.py:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_tax_de.py
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import ustva_de  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def pure() -> None:
    print("── Kennzahlen from the per-rate rows ──")
    rows = [
        {"vat_rate": 19, "treatment": "standard", "net": "1000.40", "vat": "190.08"},
        {"vat_rate": 7, "treatment": "reduced", "net": "200", "vat": "14"},
        {"vat_rate": 0, "treatment": "reverse_charge_13b", "net": "500", "vat": "0"},
        {"vat_rate": 0, "treatment": "intra_eu", "net": "300", "vat": "0"},
    ]
    out = ustva_de.kennzahlen(rows, input_vat=Decimal("50"), payable=Decimal("154.08"))
    kz = {k["kz"]: k for k in out["kennzahlen"]}
    check(kz["81"]["base_whole_eur"] == 1000 and kz["81"]["tax"] == 190.08,
          "19 % goes to Kz 81, base in whole euros, tax with cents")
    check(kz["86"]["base"] == 200 and kz["86"]["tax"] == 14, "7 % goes to Kz 86")
    check(kz["60"]["base"] == 500 and "tax" not in kz["60"], "§ 13b Abs. 5 turnover goes to Kz 60")
    check(kz["66"]["tax"] == 50 and kz["83"]["tax"] == 154.08, "Vorsteuer Kz 66, Zahllast Kz 83")
    check(out["unassigned_zero_rated_net"] == 300 and "41" not in kz,
          "intra-EU turnover is reported unassigned, not guessed into a Kennzahl")
    zero = ustva_de.kennzahlen(
        [{"vat_rate": 0, "treatment": "zero", "net": "8000", "vat": "0"},
         {"vat_rate": 0, "treatment": "kleinunternehmer", "net": "99", "vat": "0"}],
        input_vat=Decimal(0), payable=Decimal(0))
    check(zero["unassigned_zero_rated_net"] == 8000,
          "a 0 % line (e.g. PV, Kz 87) is named as unassigned, not dropped")

    print("── deadlines: the 10th after the period, weekends shifted ──")
    check(ustva_de.deadline(2026, quarter=1) == date(2026, 4, 10), "Q1 2026 → Fri 10 April")
    check(ustva_de.deadline(2026, quarter=4) == date(2027, 1, 11), "Q4 2026 → Mon 11 Jan 2027 (10th is a Sunday)")
    check(ustva_de.deadline(2026, month=12) == date(2027, 1, 11), "December follows the same rule")


def api() -> None:
    if not os.environ.get("DATABASE_URL"):
        print("SKIP: API part needs DATABASE_URL")
        return
    os.environ.setdefault("JWT_SECRET", "tax-de-local-only-not-a-secret")
    os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
    import importlib.util
    from fastapi.testclient import TestClient

    spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    today = date.today()
    q = (today.month - 1) // 3 + 1

    with TestClient(entry.app) as c:
        email = f"taxde-{uuid.uuid4().hex[:10]}@example.com"
        c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": "DE Test",
            "accepted_terms": True, "accepted_privacy": True})
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        r = c.post("/api/auth/onboarding", json={
            "country": "DE", "address": "Werkstraße 4", "postal_code": "80331",
            "city": "München", "contact_person": "Ali Test", "company_name": "Test Bau DE"})
        check(r.status_code in (200, 201), f"onboarded as DE ({r.status_code})")
        c.patch("/api/profile/pro", json={"tax_number": "143/123/45678"})
        cust = c.post("/api/customers", json={
            "name": "Erika Muster", "address": "Gasse 2", "postal_code": "80333",
            "city": "München", "country": "DE"}).json()["customer"]["id"]
        lines = [
            {"description": "Arbeit", "qty": 1, "unit_price": 100, "kind": "labor",
             "tax_treatment": "standard"},
            {"description": "Material", "qty": 1, "unit_price": 50, "kind": "material",
             "tax_treatment": "reduced"},
        ]
        inv = c.post("/api/invoices", json={"customer_id": cust, "lines": lines,
                                            "service_date_start": today.isoformat()}).json()
        r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
        check(r.status_code == 200, f"issued ({r.status_code} {r.text[:120]})")

        u = c.get("/api/tax/ust-va", params={"year": today.year, "quarter": q}).json()
        kz = {k["kz"]: k for k in u.get("kennzahlen", [])}
        check(u.get("country") == "DE", "the return says it is German")
        check(kz.get("81", {}).get("tax") == 19.0 and kz.get("86", {}).get("tax") == 3.5,
              f"Kz 81 / 86 carry 19,00 and 3,50 ({kz.get('81')}, {kz.get('86')})")
        check(u.get("deadline") == ustva_de.deadline(today.year, quarter=q).isoformat(),
              f"deadline {u.get('deadline')}")
        check(c.get("/api/tax/svs").status_code == 409, "no Austrian SVS estimate for a German pro")
        check(c.get("/api/tax/liability").status_code == 409, "no Austrian liability estimate")
        d = c.get("/api/tax/dashboard", params={"year": today.year}).json()
        check(d.get("country") == "DE", "the dashboard says DE")
        r = c.get("/api/tax/year-end.pdf", params={"year": today.year})
        check(r.status_code == 200 and r.content[:4] == b"%PDF", "year-end PDF renders without SVS")


if __name__ == "__main__":
    pure()
    api()
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    sys.exit(1 if fails else 0)
