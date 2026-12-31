"""Wave 1, tenant basics, through the real routes and a real database:

  * a demo of a business that bought (linked account or stage customer) is
    not purged after its 60 days, and the owner can still open it; a plain
    prospect's expired demo is purged as before;
  * Wartungsverträge: monthly or quarterly billing without a price is a
    German 422, per visit works, a contract saved with monthly billing still
    reads and saves;
  * the business's logo on the quote and invoice PDFs (storage mocked: no
    network), and nothing breaks without one;
  * the Anfragen inbox: a captured enquiry is "neu", a Kalkulation the
    business starts itself is not;
  * a kept demo can be shared and is flagged in the list; a logo an issued
    invoice carries is not deleted on replace, and an invoice archived
    without its logo is audited;
  * and a second business sees none of it.

    DATABASE_URL=postgresql://…/scratch python3 tests/test_tenant_basics_db.py
"""
from __future__ import annotations

import importlib.util
import io
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "tenant-basics-local-only-not-a-secret")
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
PURGE_SECRET = "tenant-basics-purge-local-only"
os.environ["PURGE_SECRET"] = PURGE_SECRET

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import storage  # noqa: E402

ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman",
              "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry",
              "moving", "scaffolding", "solar", "surveying"]
PW = "Sichergenug!23"
TAG = f"{os.getpid()}-{uuid.uuid4().hex[:6]}"
LINE = [{"kind": "labor", "description": "Prüfung", "qty": 1, "unit": "Stk", "unit_price": 149.5}]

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


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def new_pro(c, name) -> tuple[str, dict]:
    email = f"{name}-{TAG}@tenant-basics.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": name,
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "trades": ALL_TRADES, "country": "AT", "address": "Werkgasse 4", "postal_code": "1100",
        "city": "Wien", "contact_person": name, "company_name": f"{name} e.U.", "lang": "de"})
    assert r.status_code < 400, r.text[:200]
    cust = c.post("/api/customers", json={
        "name": f"Kundin {name}", "type": "private", "address": "Teststraße 1",
        "postal_code": "1010", "city": "Wien", "country": "AT", "force": True}).json()
    return email, (cust.get("customer") or cust)


def images(pdf: bytes) -> int:
    return pdf.count(b"/Subtype /Image")


def png() -> bytes:
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGBA", (300, 100), (0, 90, 120, 255)).save(out, format="PNG")
    return out.getvalue()


class FakeStorage:
    """storage.is_configured / storage.download for the logo, nothing else."""

    def __init__(self, data):
        self.data, self.reads = data, []

    def __enter__(self):
        self._saved = (storage.is_configured, storage.download)
        storage.is_configured = lambda: True

        async def download(bucket, key):
            self.reads.append((bucket, key))
            if self.data is None:
                raise storage.StorageError("download failed (404)")
            return self.data
        storage.download = download
        return self

    def __exit__(self, *exc):
        storage.is_configured, storage.download = self._saved


class LogoStore:
    """storage for the logo upload: upload, delete, signed URL and download,
    all in memory. Records which files were deleted."""

    def __init__(self):
        self.files, self.deleted = {}, []

    def __enter__(self):
        self._saved = (storage.is_configured, storage.upload, storage.delete,
                       storage.download, storage.signed_url_for)
        storage.is_configured = lambda: True

        async def upload(bucket, key, data, **kw):
            self.files[f"{bucket}/{key}"] = data
            return f"{bucket}/{key}"

        async def delete(bucket, key):
            self.deleted.append(f"{bucket}/{key}")
            self.files.pop(f"{bucket}/{key}", None)
            return True

        async def download(bucket, key):
            if f"{bucket}/{key}" not in self.files:
                raise storage.StorageError("download failed (404)")
            return self.files[f"{bucket}/{key}"]

        async def signed_url_for(ref, *a, **kw):
            return "signed-url"
        storage.upload, storage.delete, storage.download = upload, delete, download
        storage.signed_url_for = signed_url_for
        return self

    def __exit__(self, *exc):
        (storage.is_configured, storage.upload, storage.delete,
         storage.download, storage.signed_url_for) = self._saved


with TestClient(entry.app) as c:
    def q1(query, *a):
        return c.portal.call(pg.fetchrow, query, *a)

    def ex(query, *a):
        return c.portal.call(pg.execute, query, *a)

    email_a, cust_a = new_pro(c, "betrieba")
    user_a = q1("select id from users where email = $1", email_a)["id"]
    pro_a = q1("select id::text as id from pro_profiles where user_id = $1", user_a)["id"]

    # ── E: own drafts are not new enquiries ──────────────────────────────
    step("Anfragen: a Kalkulation is not a new enquiry")
    r = c.post("/api/estimate/quote", json={
        "job_key": "sanitaer.therme_wartung", "answers": {}, "country": "AT",
        "customer_id": cust_a["id"]})
    check(r.status_code == 201, f"Kalkulation saved as a quote ({r.status_code} {str(detail(r))[:120]})")
    quote_a = r.json()["quotes"][0]
    draft_job = str(quote_a["job_id"])
    check(q1("select status::text as s, lead_captured_at from jobs where id = $1", draft_job)
          == {"s": "lead", "lead_captured_at": None},
          "its job is a lead with no capture time (the business's own draft)")
    r = c.post("/api/jobs/from-lead", json={
        "title": "Anfrage Badsanierung", "source": "phone",
        "customer": {"name": f"Anrufer {TAG}", "phone": "+43 660 7654321"}})
    check(r.status_code == 201, f"an enquiry captured by hand ({r.status_code})")
    captured = str(r.json()["job"]["id"])
    new_ids = [x["id"] for x in c.get("/api/jobs/leads?filter=new").json()["leads"]]
    check(captured in new_ids, "the captured enquiry is new")
    check(draft_job not in new_ids, "the Kalkulation is not")
    open_rows = {x["id"]: x for x in c.get("/api/jobs/leads?filter=open").json()["leads"]}
    check(draft_job in open_rows and open_rows[draft_job]["is_new"] is False
          and open_rows[captured]["is_new"] is True,
          "both stay under Offen, only the enquiry marked new")
    counts = c.get("/api/jobs/leads/counts").json()
    check(counts["new"] == 1 and counts["open"] >= 2, f"the badge counts the enquiry only ({counts})")

    # ── B: Wartung billing ───────────────────────────────────────────────
    step("Wartungsverträge: monthly and quarterly billing need a monthly price")
    base = {"customer_id": cust_a["id"], "title": "Gartenpflege", "cadence": "monthly",
            "starts_on": "2027-03-01"}
    for billing in ("monthly", "quarterly"):
        r = c.post("/api/recurring", json={**base, "billing": billing})
        check(r.status_code == 422 and isinstance(detail(r), str) and "Preis pro Monat" in detail(r),
              f"new {billing} billing without a price: a German 422 ({r.status_code} {str(detail(r))[:80]})")
        r = c.post("/api/recurring", json={**base, "billing": billing, "price_per_month": 45})
        check(r.status_code == 201 and r.json()["billing"] == billing, f"with one it works ({r.status_code})")
    r = c.post("/api/recurring", json={**base, "billing": "per_visit"})
    check(r.status_code == 201 and r.json()["billing"] == "per_visit", f"per visit works ({r.status_code})")
    per_visit = str(r.json()["id"])
    r = c.patch(f"/api/recurring/{per_visit}", json={"billing": "quarterly"})
    check(r.status_code == 422, f"switching to quarterly without a price is refused ({r.status_code})")
    legacy = q1("insert into recurring_contracts (pro_id, customer_id, title, cadence, billing, starts_on) "
                "values ($1, $2, 'Hausbetreuung alt', 'monthly', 'monthly', '2026-01-01') "
                "returning id::text as id", pro_a, cust_a["id"])["id"]
    r = c.get(f"/api/recurring/{legacy}")
    check(r.status_code == 200 and r.json()["billing"] == "monthly", "a contract saved monthly still reads")
    check(any(str(x["id"]) == legacy and x["billing"] == "monthly"
              for x in c.get("/api/recurring").json()["contracts"]),
          "and is listed with its billing")
    r = c.patch(f"/api/recurring/{legacy}", json={"title": "Hausbetreuung", "billing": "monthly"})
    check(r.status_code == 200 and r.json()["billing"] == "monthly",
          f"and saves unchanged from the edit form ({r.status_code} {str(detail(r))[:80]})")
    r = c.patch(f"/api/recurring/{legacy}", json={"billing": "per_visit", "billing_from": "2027-01-01"})
    check(r.status_code == 200 and r.json()["billing"] == "per_visit",
          f"and may move to per visit ({r.status_code} {str(detail(r))[:80]})")

    # ── D: the logo on the documents ─────────────────────────────────────
    step("logo on the quote and invoice PDFs")
    r = c.get(f"/api/quotes/{quote_a['id']}/pdf")
    check(r.status_code == 200 and images(r.content) == 0, f"no logo: the quote as before ({r.status_code})")
    job = c.post("/api/jobs", json={"customer_id": cust_a["id"], "title": "Wartung Therme"}).json()
    inv = c.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{inv['id']}/lines", json={"lines": LINE})
    r = c.get(f"/api/invoices/{inv['id']}/pdf")
    check(r.status_code == 200 and r.content.startswith(b"%PDF"), f"no logo: the invoice as before ({r.status_code})")
    inv_base = images(r.content)

    ref = f"logos/{pro_a}/logo.png"
    ex("update pro_profiles set logo_file_id = $2, logo_content_type = 'image/png' where id = $1", pro_a, ref)
    with FakeStorage(png()) as fs:
        r = c.get(f"/api/quotes/{quote_a['id']}/pdf")
        check(r.status_code == 200 and images(r.content) >= 1, "the quote carries the logo")
        r = c.get(f"/api/invoices/{inv['id']}/pdf")
        check(r.status_code == 200 and images(r.content) == inv_base + 1, "the draft invoice carries it")
        check(fs.reads and all(x == ("logos", f"{pro_a}/logo.png") for x in fs.reads),
              "read through the storage helper, from the business's own logo")
    with FakeStorage(None):
        r = c.get(f"/api/quotes/{quote_a['id']}/pdf")
        check(r.status_code == 200 and images(r.content) == 0, "a logo gone from storage: the quote still renders")
        r = c.get(f"/api/invoices/{inv['id']}/pdf")
        check(r.status_code == 200 and images(r.content) == inv_base, "and so does the invoice")
    with FakeStorage(b"<svg xmlns='http://www.w3.org/2000/svg'/>"):
        r = c.get(f"/api/quotes/{quote_a['id']}/pdf")
        check(r.status_code == 200 and images(r.content) == 0, "an unreadable logo is skipped")

    step("an issued invoice keeps the logo it was issued with")
    r = c.patch("/api/profile/pro", json={"vat_id": "ATU12345678", "bank_iban": "AT611904300234573201"})
    check(r.status_code < 400, f"profile ready to issue ({r.status_code})")
    with FakeStorage(png()):
        r = c.post(f"/api/invoices/{inv['id']}/issue", json={"service_date_start": "2026-12-01"})
    check(r.status_code == 200 and r.json().get("invoice_number"),
          f"the invoice is issued with the logo ({r.status_code} {str(detail(r))[:120]})")
    snap = q1("select pro_snapshot->>'logo_file_id' as ref from invoices where id = $1::uuid", inv["id"])
    check(snap and snap["ref"] == ref, f"its snapshot names the logo ({snap})")
    with LogoStore() as ls:
        ls.files[ref] = png()
        r = c.post("/api/profile/pro/logo", files={"file": ("neu.png", png(), "image/png")})
        check(r.status_code == 201, f"a new logo is uploaded ({r.status_code} {str(detail(r))[:120]})")
        second = q1("select logo_file_id from pro_profiles where id = $1", pro_a)["logo_file_id"]
        check(second != ref and ref not in ls.deleted,
              "the replaced logo is not deleted while an issued invoice carries it")
        r = c.post("/api/profile/pro/logo", files={"file": ("dritt.png", png(), "image/png")})
        third = q1("select logo_file_id from pro_profiles where id = $1", pro_a)["logo_file_id"]
        check(r.status_code == 201 and second in ls.deleted and third != second,
              "a logo no invoice carries is deleted on replace, as before")
        r = c.delete("/api/profile/pro/logo")
        check(r.status_code == 200 and third in ls.deleted, "and on delete")
    ex("update pro_profiles set logo_file_id = $2 where id = $1", pro_a, ref)
    job2 = c.post("/api/jobs", json={"customer_id": cust_a["id"], "title": "Wartung Boiler"}).json()
    inv2 = c.post(f"/api/jobs/{job2['id']}/draft-invoice").json()
    c.put(f"/api/invoices/{inv2['id']}/lines", json={"lines": LINE})
    with FakeStorage(None):
        r = c.post(f"/api/invoices/{inv2['id']}/issue", json={"service_date_start": "2026-12-01"})
    check(r.status_code == 200, f"an invoice issued while storage fails is still issued ({r.status_code})")
    row = q1("select count(*)::int as n from audit_log where entity_id = $1::uuid "
             "and action = 'archived_without_logo'", inv2["id"])
    check(row and row["n"] == 1, "its archive without the logo is audited")
    row = q1("select count(*)::int as n from audit_log where entity_id = $1::uuid "
             "and action = 'archived_without_logo'", inv["id"])
    check(row and row["n"] == 0, "the invoice archived with its logo is not")
    # Both are served from their archived copies (storage is off here); the
    # issued ones carry the payment QR, so they are compared with each other.
    with_logo = c.get(f"/api/invoices/{inv['id']}/pdf")
    without = c.get(f"/api/invoices/{inv2['id']}/pdf")
    check(with_logo.status_code == 200 and without.status_code == 200
          and images(with_logo.content) == images(without.content) + 1,
          "the archived copy issued with the logo carries it, the other does not")
    ex("update pro_profiles set logo_file_id = null where id = $1", pro_a)

    # ── the second business sees none of it ──────────────────────────────
    step("cross-tenant")
    email_b, cust_b = new_pro(c, "betriebb")
    leads_b = c.get("/api/jobs/leads?filter=open").json()["leads"]
    check(not {x["id"] for x in leads_b} & {captured, draft_job}, "B's inbox holds none of A's leads")
    check(c.get("/api/jobs/leads/counts").json()["new"] == 0, "B's badge is zero")
    check(c.get(f"/api/jobs/{captured}/inquiry").status_code == 404, "A's enquiry answers 404 to B")
    check(c.get(f"/api/recurring/{legacy}").status_code == 404, "A's contract answers 404 to B")
    check(c.patch(f"/api/recurring/{legacy}", json={"billing": "monthly"}).status_code == 404,
          "and B cannot change it")
    with FakeStorage(png()):
        check(c.get(f"/api/quotes/{quote_a['id']}/pdf").status_code == 404, "A's quote PDF answers 404 to B")
        check(c.get(f"/api/invoices/{inv['id']}/pdf").status_code == 404, "A's invoice PDF answers 404 to B")
    r = c.post("/api/recurring", json={**base, "customer_id": cust_b["id"], "billing": "monthly"})
    check(r.status_code == 422, "B is refused monthly billing too")

    # ── A: sold demos are kept ───────────────────────────────────────────
    step("Prospector: a sold demo outlives the 60 days")
    owner = f"owner-{TAG}@tenant-basics.example.com"
    c.cookies.clear()
    c.post("/api/auth/register", json={"email": owner, "password": PW, "name": "Owner",
                                       "accepted_terms": True, "accepted_privacy": True})
    ex("update users set role = 'admin' where email = $1", owner)
    login(c, owner)

    def prospect(name, status, user_id=None):
        return q1("insert into prospects (source, name, category_key, status, user_id) "
                  "values ('manual', $1, 'maler', $2, $3) returning id::text as id",
                  f"{name} {TAG}", status, user_id)["id"]

    def demo(pid, days):
        return q1("insert into prospect_demos (prospect_id, title, html, delete_after) "
                  "values ($1::uuid, 'Demo', '<p>demo</p>', current_date + $2::int) "
                  "returning id::text as id", pid, days)["id"]

    plain = prospect("Malerei Offen", "contacted")
    linked = prospect("Malerei Verlinkt", "trial", user_a)
    customer = prospect("Malerei Kunde", "customer")
    d_plain_old, d_plain_new = demo(plain, -1), demo(plain, 30)
    d_linked, d_customer = demo(linked, -1), demo(customer, -5)

    r = c.get(f"/api/prospector/{plain}/demos/{d_plain_old}")
    check(r.status_code == 410, f"an expired demo of a plain prospect is gone for the owner ({r.status_code})")
    r = c.get(f"/api/prospector/{customer}/demos/{d_customer}")
    check(r.status_code == 200 and "demo" in r.text, f"a customer's expired demo still opens ({r.status_code})")
    r = c.get(f"/api/prospector/{linked}/demos/{d_linked}")
    check(r.status_code == 200, f"so does a linked prospect's ({r.status_code})")
    listed = c.get(f"/api/prospector/{customer}").json()["demos"]
    check([m["id"] for m in listed] == [d_customer] and listed[0]["kept"] is True,
          "the customer's drawer lists it, marked kept")
    listed = c.get(f"/api/prospector/{plain}").json()["demos"]
    check([m["id"] for m in listed] == [d_plain_new] and listed[0]["kept"] is False,
          "the plain prospect's drawer lists only the live demo")

    rows = {x["id"]: x for x in c.get(f"/api/prospector/list?q={TAG}&per_page=200").json()["rows"]}
    check(rows.get(customer, {}).get("has_demo") is True and rows.get(linked, {}).get("has_demo") is True,
          "the list flags the kept demos of the customer and the linked prospect")
    r = c.post(f"/api/prospector/{customer}/demos/{d_customer}/share")
    check(r.status_code == 200 and "/api/prospector-open/demo/" in r.json().get("url", ""),
          f"a kept demo can be shared ({r.status_code} {str(detail(r))[:80]})")
    days = q1("select extract(epoch from share_expires_at - now()) / 86400 as d from prospect_demos "
              "where id = $1::uuid", d_customer)["d"]
    check(29 < float(days) <= 30.01, f"and its link runs the full 30 days ({float(days):.1f})")
    token = r.json()["url"].rsplit("/", 1)[-1]
    c.cookies.clear()
    r = c.get(f"/api/prospector-open/demo/{token}")
    check(r.status_code == 200 and "demo" in r.text, f"the shared link opens it ({r.status_code})")
    login(c, owner)
    r = c.post(f"/api/prospector/{plain}/demos/{d_plain_old}/share")
    check(r.status_code == 404, f"an expired demo of a plain prospect cannot be shared ({r.status_code})")
    r = c.post(f"/api/prospector/{plain}/demos/{d_plain_new}/share")
    exp = q1("select share_expires_at <= (delete_after + 1)::timestamptz as ok from prospect_demos "
             "where id = $1::uuid", d_plain_new)
    check(r.status_code == 200 and exp["ok"], "a live draft's link still ends with the draft")
    login(c, email_a)
    check(c.post(f"/api/prospector/{customer}/demos/{d_customer}/share").status_code in (401, 403),
          "a business account cannot share a demo")
    check(c.get(f"/api/prospector/list?q={TAG}").status_code in (401, 403),
          "nor read the prospect list")
    login(c, owner)

    c.cookies.clear()
    r = c.get("/api/me/purge-due", headers={"Authorization": f"Bearer {PURGE_SECRET}"})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    check(r.status_code == 200 and (body.get("prospect_demos_deleted") or 0) >= 1,
          f"the nightly purge ran ({r.status_code} deleted={body.get('prospect_demos_deleted')})")

    def exists(did):
        return bool(q1("select 1 as x from prospect_demos where id = $1::uuid", did))
    check(not exists(d_plain_old), "an expired demo of a plain prospect is purged")
    check(exists(d_plain_new), "its live demo stays")
    check(exists(d_linked), "an expired demo of a prospect linked to an account is kept")
    check(exists(d_customer), "an expired demo of a customer is kept")

    # Once the business is no longer a customer nor linked, the limit applies again.
    ex("update prospects set status = 'not_interested' where id = $1::uuid", customer)
    c.get("/api/me/purge-due", headers={"Authorization": f"Bearer {PURGE_SECRET}"})
    check(not exists(d_customer), "a former customer's expired demo goes with the next purge")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
sys.exit(1 if fails else 0)
