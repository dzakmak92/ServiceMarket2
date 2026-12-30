"""The Storno of a Schlussrechnung credits what the Schlussrechnung asked for.

The final invoice states the whole job and deducts its Abschläge; its Storno
used to negate the positions only, crediting the Abschläge a second time.
Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_schluss_storno.py
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the Schluss storno test")
    sys.exit(0)
os.environ.setdefault("JWT_SECRET", "storno-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite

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


def main() -> int:
    from io import BytesIO
    from pypdf import PdfReader
    today = date.today().isoformat()
    with TestClient(entry.app) as c:
        email = f"sst-{uuid.uuid4().hex[:10]}@example.com"
        c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": "Storno Test",
            "accepted_terms": True, "accepted_privacy": True})
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        c.post("/api/auth/onboarding", json={
            "country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
            "city": "Wien", "contact_person": "Ali Test", "company_name": "Storno Bau"})
        c.patch("/api/profile/pro", json={"vat_id": "ATU12345678"})
        cust = c.post("/api/customers", json={
            "name": "Erika Muster", "address": "Gasse 2", "postal_code": "1020",
            "city": "Wien", "country": "AT"}).json()["customer"]["id"]
        job = c.post("/api/jobs", json={"title": "Bad", "customer_id": cust}).json()
        job = (job.get("job") or job)["id"]

        def issued(net, **extra):
            inv = c.post("/api/invoices", json={
                "customer_id": cust, "service_date_start": today, "job_id": job,
                "lines": [{"description": "Arbeit", "qty": 1, "unit_price": net,
                           "kind": "labor"}], **extra}).json()
            r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
            assert r.status_code == 200, r.text
            return r.json()

        issued(1020, type="abschlag")                     # 1.224,00 gross
        final = issued(3400, type="schluss")              # 4.080,00 gross
        check(float(final["outstanding"]) == 2856.0,
              f"the Schlussrechnung asks for 4.080 − 1.224 = 2.856 ({final['outstanding']})")

        r = c.post(f"/api/invoices/{final['id']}/storno", json={"reason": "Falscher Betrag"})
        check(r.status_code == 201, f"stornoed ({r.status_code})")
        st = r.json()
        check(float(st["gross_total"]) == -4080.0, "the Storno negates every position")
        check(float(st["prior_payments_gross"]) == -1224.0
              and float(st["prior_payments_net"]) == -1020.0,
              "and reverses the Abschlag deduction")
        check(float(st["outstanding"]) == -2856.0,
              f"so it credits exactly the 2.856 that was asked for ({st['outstanding']})")
        check(len(st.get("prior_abschlaege") or []) == 1, "the reversed Abschlag is listed")

        pdf = c.get(f"/api/invoices/{st['id']}/pdf")
        text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages)
        check("Rücknahme Abzug Abschlagsrechnung" in text and "-2.856,00" in text,
              "its PDF shows the reversal and -2.856,00 as the amount")

        q = (date.today().month - 1) // 3 + 1
        u = c.get("/api/tax/ust-va", params={"year": date.today().year, "quarter": q}).json()
        check(u["output_net"] == 1020.0,
              f"the return keeps only the Abschlag ({u['output_net']})")

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
