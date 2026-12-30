"""Archived invoice copies, the audit trail and the DATEV file, against a real
database.

Needs a scratch database with migrations up to 056 and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_invoice_archive.py

A German pro (so the SKR03 defaults apply) issues an invoice, takes a
payment, removes it, and cancels by Storno. After each step it checks what
was archived, what audit_log says, and what the DATEV export books.
"""
from __future__ import annotations

import hashlib
import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the archive test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "archive-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
# Storage is not configured locally: the archive keeps the bytes in the row.
os.environ.pop("SUPABASE_URL", None)

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

fails: list[str] = []
TODAY = date.today().isoformat()


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def _sql(query, *args):
    import asyncio

    import asyncpg

    async def run():
        con = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            return [dict(r) for r in await con.fetch(query, *args)]
        finally:
            try:
                await asyncio.wait_for(con.close(), 3)
            except Exception:  # noqa: BLE001
                pass
    return asyncio.run(run())


def main() -> int:
    with TestClient(entry.app) as c:
        email = f"archive-{uuid.uuid4().hex[:10]}@example.com"
        r = c.post("/api/auth/register", json={
            "email": email, "password": "Passwort123!", "name": "Archiv Test",
            "accepted_terms": True, "accepted_privacy": True})
        assert r.status_code in (200, 201), r.text
        r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
        c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
        r = c.post("/api/auth/onboarding", json={
            "country": "DE", "address": "Werkstraße 4", "postal_code": "80331",
            "city": "München", "contact_person": "Ali Test", "company_name": "Test Bau"})
        assert r.status_code in (200, 201), r.text
        c.patch("/api/profile/pro", json={"vat_id": "DE123456789",
                                          "invoice_country": "DE"})
        cust = c.post("/api/customers", json={
            "name": "Erika Muster", "address": "Gasse 2", "postal_code": "80333",
            "city": "München", "country": "DE"}).json()["customer"]["id"]

        inv = c.post("/api/invoices", json={
            "customer_id": cust, "service_date_start": TODAY, "lines": [
                {"description": "Malerarbeiten", "qty": 7.5, "unit": "h",
                 "unit_price": 60, "kind": "labor", "tax_treatment": "standard"},
                {"description": "Fachbuch", "qty": 1, "unit": "pcs",
                 "unit_price": 100, "kind": "material", "tax_treatment": "reduced"}]}).json()
        check(inv.get("invoice_country") == "DE", f"a German invoice ({inv.get('invoice_country')})")

        print("── issuing archives the PDF and records it ──")
        r = c.post(f"/api/invoices/{inv['id']}/issue", json={})
        check(r.status_code == 200, f"issued -> {r.status_code} {r.text[:200]}")
        issued = r.json()
        arch = issued.get("archive") or {}
        check(len(arch.get("sha256") or "") == 64 and arch.get("backfilled") is False,
              f"archived at issue, not backfilled ({arch})")
        check(arch.get("location") == "database", "kept in the database without Storage")

        r1 = c.get(f"/api/invoices/{inv['id']}/pdf")
        check(r1.status_code == 200 and r1.content.startswith(b"%PDF"), "the PDF downloads")
        check(hashlib.sha256(r1.content).hexdigest() == arch.get("sha256"),
              "the download is the archived copy (same SHA-256)")
        check(r1.headers.get("x-archive-sha256") == arch.get("sha256"), "and says so")

        # A later renderer change must not touch an issued invoice.
        import services.invoice_pdf as ipdf
        real = ipdf.render_invoice_pdf
        ipdf.render_invoice_pdf = lambda _inv: b"%PDF-changed"
        try:
            r2 = c.get(f"/api/invoices/{inv['id']}/pdf")
        finally:
            ipdf.render_invoice_pdf = real
        check(r2.content == r1.content, "a changed renderer still serves the issued copy")

        try:
            _sql("update invoice_documents set sha256 = repeat('0', 64) where invoice_id = $1",
                 uuid.UUID(inv["id"]))
            check(False, "the archive row refuses updates")
        except Exception as exc:  # noqa: BLE001
            check("write-once" in str(exc), "the archive row refuses updates")

        print("── e-invoice XML is generated from the issued invoice and archived ──")
        r = c.get(f"/api/invoices/{inv['id']}/einvoice/cii.xml")
        check(r.status_code == 200 and b"CrossIndustryInvoice" in r.content,
              f"CII downloads -> {r.status_code} {r.text[:200]}")
        again = c.get(f"/api/invoices/{inv['id']}/einvoice/cii.xml")
        check(again.content == r.content and again.headers.get("x-archive-sha256")
              == hashlib.sha256(r.content).hexdigest(), "the second download is the archived copy")
        r = c.get(f"/api/invoices/{inv['id']}/einvoice/xrechnung.xml")
        check(r.status_code == 422 and "E-Mail-Adresse des Kunden" in r.text
              and "Telefonnummer des Betriebs" in r.text,
              f"XRechnung names what it is missing ({r.status_code} {r.text[:200]})")
        # Contact details may come from the live rows; the invoice is frozen.
        c.patch(f"/api/customers/{cust}", json={"email": "erika@example.com"})
        _sql("update users set phone = '+49 89 1234' where email = $1", email)
        r = c.get(f"/api/invoices/{inv['id']}/einvoice/xrechnung.xml")
        check(r.status_code == 200 and b"<cbc:EndpointID schemeID=\"EM\">erika@example.com"
              in r.content, f"and with it on the customer, it is produced ({r.status_code} {r.text[:200]})")
        r = c.get(f"/api/invoices/{inv['id']}/einvoice/pdf.xml")
        check(r.status_code == 404, "an unknown format is a 404")

        print("\n── payments and the Storno land in audit_log ──")
        r = c.post(f"/api/invoices/{inv['id']}/payments", json={"amount": 100})
        check(r.status_code == 201, f"payment recorded -> {r.status_code}")
        pay_id = r.json()["payments"][0]["id"]
        r = c.delete(f"/api/invoices/{inv['id']}/payments/{pay_id}")
        check(r.status_code == 200, f"payment removed -> {r.status_code}")
        r = c.post(f"/api/invoices/{inv['id']}/storno", json={"reason": "Falscher Kunde"})
        check(r.status_code == 201, f"stornoed -> {r.status_code}")
        st = r.json()
        check((st.get("archive") or {}).get("sha256"), "the Storno is archived too")

        rows = _sql("select action, user_id, detail from audit_log where entity = 'invoice' "
                    "and entity_id = any($1::uuid[]) order by id",
                    [uuid.UUID(inv["id"]), uuid.UUID(st["id"])])
        actions = [r["action"] for r in rows]
        for a in ("issued", "pdf_archived", "payment_recorded", "payment_deleted",
                  "storno_issued", "cancelled"):
            check(a in actions, f"audit_log has '{a}'")
        check(all(r["user_id"] for r in rows), "every row names the user")

        print("\n── the DATEV file books both, mirror-image ──")
        r = c.get("/api/tax/exports/datev.csv", params={"year": date.today().year})
        check(r.status_code == 200, f"DATEV export -> {r.status_code} {r.text[:200]}")
        lines = r.content.decode("cp1252").split("\r\n")
        check(lines[0].startswith('"EXTF";700;21;"Buchungsstapel";13;'), "EXTF header")
        body = [l.split(";") for l in lines[2:] if l]
        check(len(body) == 4, f"two classes x invoice and Storno = 4 bookings ({len(body)})")
        check({(b[0], b[1], b[7]) for b in body} == {
            ("535,50", '"S"', "8400"), ("107,00", '"S"', "8300"),
            ("535,50", '"H"', "8400"), ("107,00", '"H"', "8300")},
            "450 + 19 % on 8400 and 100 + 7 % on 8300, reversed by the Storno")

        print("\n── an invoice issued before archiving is archived on first download ──")
        old = c.post("/api/invoices", json={
            "customer_id": cust, "service_date_start": TODAY, "lines": [
                {"description": "Arbeit", "qty": 1, "unit": "h", "unit_price": 50,
                 "kind": "labor", "tax_treatment": "standard"}]}).json()
        c.post(f"/api/invoices/{old['id']}/issue", json={})
        _sql("delete from invoice_documents where invoice_id = $1", uuid.UUID(old["id"]))
        r = c.get(f"/api/invoices/{old['id']}/pdf")
        check(r.headers.get("x-archive-backfilled") == "1", "marked backfilled")
        check(c.get(f"/api/invoices/{old['id']}").json()["archive"]["backfilled"] is True,
              "and the invoice says so")

        print("\n── with Storage configured the bytes go there, and pdf_ref points at them ──")
        from services import storage
        bucket: dict = {}

        async def _up(b, key, data, **_kw):
            bucket[f"{b}/{key}"] = data
            return f"{b}/{key}"

        async def _down(b, key):
            return bucket[f"{b}/{key}"]
        saved = (storage.is_configured, storage.upload, storage.download)
        storage.is_configured, storage.upload, storage.download = (lambda: True), _up, _down
        try:
            new = c.post("/api/invoices", json={
                "customer_id": cust, "service_date_start": TODAY, "lines": [
                    {"description": "Arbeit", "qty": 2, "unit": "h", "unit_price": 50,
                     "kind": "labor", "tax_treatment": "standard"}]}).json()
            got = c.post(f"/api/invoices/{new['id']}/issue", json={}).json()
            check(got["archive"]["location"] == "storage", "archived to Storage")
            ref = _sql("select pdf_ref from invoices where id = $1", uuid.UUID(new["id"]))[0]["pdf_ref"]
            check(ref in bucket and ref.startswith("documents/"), f"pdf_ref is the object ({ref})")
            r = c.get(f"/api/invoices/{new['id']}/pdf")
            check(r.content == bucket.get(ref), "and the download is read back from Storage")
        finally:
            storage.is_configured, storage.upload, storage.download = saved

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
