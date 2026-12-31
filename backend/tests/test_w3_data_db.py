"""W3-DATA: customer CSV import/export, invoice number format, calendar feed
and holidays, Wartung contract overview (migration 107).

Runs against a scratch database with migrations through 107:
    DATABASE_URL=postgresql://... python backend/tests/test_w3_data_db.py

1. Import: preview (Windows-1252, ";"), mapping, duplicates against the
   business's own customers only, skip and merge, one transaction (a failure
   half-way writes nothing), size cap, read-only plan refused; export with
   BOM, escaped formulas, own customers only.
2. Invoice numbers: the default format is unchanged; a new prefix applies
   from the next number and never renumbers an issued invoice; running
   counter and width; refused formats; a format whose next number is taken
   is refused and the database skips a taken number; parallel issuing with
   rollbacks stays gap-free and unique; per business.
3. Calendar: holidays by country and Bundesland; the secret feed (only the
   hash stored, valid ICS, names only when switched on, holidays when
   switched on, regenerate and revoke end the old address); one business's
   feed never shows another's appointments.
4. Wartung: notice terms saved and cleared; the overview PDF for the own
   contract only.
5. Review fixes: a weak match (one shared phone number, another name) is
   not merged; a chosen row of a 3,000-row file stays listed and is
   honoured; 5,000 rows imported in batches (timed); the feed hides the
   customer's name in a website enquiry's title without details, and
   carries a long job that started before its window; "last issued" is
   the number drawn last; contract titles outside Latin-1; a deleted
   account's feed answers 404, and the Art. 15 export names the feed.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
os.environ.setdefault("JWT_SECRET", "w3data-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
for k in ("REGISTER_MAX_PER_IP", "VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "RESEND_API_KEY", "SMTP_HOST", "MAIL_FROM", "FRONTEND_URL"):
    os.environ.pop(k, None)
os.environ["REGISTER_MAX_PER_IP"] = "0"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import customers as customers_repo  # noqa: E402
from services import local_time  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


class As:
    """One signed-in browser on the shared client."""

    def __init__(self, c, email):
        self.c = c
        c.cookies.clear()
        r = c.post("/api/auth/login", json={"email": email, "password": PW})
        assert r.status_code < 400, r.text[:200]
        self.cookies = dict(c.cookies)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call


def business(c, tag, country="AT", postal="1100", city="Wien"):
    email = f"w3d-{tag}-{PID}@w3d-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": PW, "name": "Inhaber Test",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": country, "address": "Werkgasse 4", "postal_code": postal, "city": city,
        "contact_person": "Inhaber Test", "company_name": f"Betrieb {tag} {PID}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    pro = c.portal.call(pg.fetchval, "select p.id::text from pro_profiles p join users u "
                        "on u.id = p.user_id where u.email = $1", email)
    return As(c, email), pro


def upload(client, path, text, *, encoding="utf-8", **form):
    data = {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in form.items()}
    raw = text if isinstance(text, bytes) else text.encode(encoding)
    return client.post(path, files={"file": ("kunden.csv", raw, "text/csv")}, data=data)


with TestClient(entry.app) as c:
    q = c.portal.call
    A, a_pro = business(c, "a")
    B, b_pro = business(c, "b", country="DE", postal="80331", city="München")
    year = local_time.today("AT").year

    # ── 1. import and export ───────────────────────────────────────────
    print("\n── customer import ──")
    r = A.post("/api/customers", json={"name": "Anna Huber", "email": "anna@example.com",
                                        "postal_code": "1010", "city": "Wien", "tags": ["alt"]})
    check(r.status_code in (200, 201), f"A has a customer ({r.status_code})")
    anna = r.json()["customer"]["id"]
    r = B.post("/api/customers", json={"name": "Bea Bayer", "email": "bea@example.com",
                                        "phone": "089 1234567", "postal_code": "80331"})
    bea = r.json()["customer"]["id"]

    csv_text = ("Vorname;Nachname;E-Mail;Telefon;Straße;PLZ;Ort;Gruppe\n"
                "Anna;Huber;ANNA@example.com;0664 1111111;Ringstraße 5;1010;Wien;neu\n"
                "Bea;Bayer;bea@example.com;;;80331;München;\n"
                "Jürgen;Größ;jg@example.com;;Hauptstraße 1;1020;Wien;\n"
                "Jürgen;Größ;JG@example.com;;;1020;Wien;\n"
                "Kaputt;;keine-mail;;;;;\n")
    r = upload(A, "/api/customers/import/preview", csv_text, encoding="cp1252")
    p = r.json() if r.status_code == 200 else {}
    check(r.status_code == 200 and p["encoding"] == "windows-1252" and p["separator"] == "semicolon",
          f"preview reads Windows-1252 with ';' ({r.status_code} {str(p)[:120]})")
    check(p.get("mapping") == ["first_name", "last_name", "email", "phone", "address", "postal_code",
                               "city", "tags"], f"German headers mapped ({p.get('mapping')})")
    check(p.get("sample", [[]])[2][0] == "Jürgen", "the sample shows the umlauts right")
    s = p.get("summary", {})
    check(s == {"rows": 5, "create": 2, "merge": 0, "skip": 2, "invalid": 1, "duplicates": 1,
                "file_duplicates": 1, "needs_choice": 0},
          f"dry run: Anna is a duplicate, Bea (B's customer) is new for A, Jürgen once ({s})")
    n_before = q(pg.fetchval, "select count(*) from customers where pro_id = $1", a_pro)
    check(n_before == 1, "the preview wrote nothing")

    mapping = p["mapping"]
    r = upload(A, "/api/customers/import", csv_text, encoding="cp1252", mapping=mapping,
               on_duplicate="merge")
    res = r.json() if r.status_code == 200 else {}
    check(r.status_code == 200 and res.get("created") == 2 and res.get("merged") == 1
          and res.get("invalid") == 1, f"import with merge ({r.status_code} {res})")
    row = q(pg.fetchrow, "select phone, address, tags, email::text as email from customers where id = $1", anna)
    check(row["phone"] == "0664 1111111" and row["address"] == "Ringstraße 5"
          and row["tags"] == ["alt", "neu"] and row["email"] == "anna@example.com",
          f"the merge filled blanks only ({dict(row)})")
    names = sorted(q(pg.fetch, "select name from customers where pro_id = $1 and deleted_at is null", a_pro),
                   key=lambda x: x["name"])
    check([x["name"] for x in names] == ["Anna Huber", "Bea Bayer", "Jürgen Größ"],
          f"A has its new customers ({[x['name'] for x in names]})")
    bea_b = q(pg.fetchrow, "select name, address, city from customers where id = $1", bea)
    check(bea_b["city"] is None and bea_b["address"] is None, "B's Bea was not touched by A's import")
    check(q(pg.fetchval, "select count(*) from customers where pro_id = $1", b_pro) == 1,
          "B has still one customer")

    r = upload(A, "/api/customers/import", csv_text, encoding="cp1252", mapping=mapping,
               on_duplicate="skip")
    check(r.status_code == 200 and r.json()["created"] == 0 and r.json()["skipped"] == 4,
          f"the same file again: everything is a duplicate ({r.json() if r.status_code == 200 else r.text[:100]})")

    print("\n── one transaction ──")
    io_routes = sys.modules["routes.customer_io_routes"]
    real_create_many = customers_repo.create_many
    calls = {"n": 0}

    async def failing_create_many(pro_id, records):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("simulated failure on the third batch")
        return await real_create_many(pro_id, records)

    customers_repo.create_many = failing_create_many
    io_routes.CREATE_BATCH = 2
    many = "Name;PLZ\n" + "\n".join(f"Atom {i};{1000 + i}" for i in range(5)) + "\n"
    try:
        try:
            r = upload(A, "/api/customers/import", many, mapping=["name", "postal_code"])
            status = r.status_code
        except RuntimeError:
            status = 500
    finally:
        customers_repo.create_many = real_create_many
        io_routes.CREATE_BATCH = 500
    n = q(pg.fetchval, "select count(*) from customers where pro_id = $1 and name like 'Atom %'", a_pro)
    check(status >= 500 and calls["n"] == 3 and n == 0,
          f"a failure in the third batch leaves no customer of the file ({status}, {n})")

    real_update = customers_repo.update

    async def failing_update(pro_id, cid, data):
        raise RuntimeError("simulated failure on the merge")

    customers_repo.update = failing_update
    mixed = "Name;E-Mail;Ort\nAnna Huber;anna@example.com;Wien\nNeu Eins;eins@example.com;Linz\n"
    q(pg.execute, "update customers set city = null where id = $1", anna)
    try:
        try:
            r = upload(A, "/api/customers/import", mixed, mapping=["name", "email", "city"],
                       on_duplicate="merge")
            status = r.status_code
        except RuntimeError:
            status = 500
    finally:
        customers_repo.update = real_update
    check(status >= 500 and q(pg.fetchval, "select count(*) from customers where pro_id = $1 "
                                           "and name = 'Neu Eins'", a_pro) == 0,
          f"a failed merge after the batch insert takes the new customers back ({status})")
    q(pg.execute, "update customers set city = 'Wien' where id = $1", anna)
    r = upload(A, "/api/customers/import", many, mapping=["name", "postal_code"])
    check(r.status_code == 200 and r.json()["created"] == 5, "and the same file then imports whole")

    print("\n── limits, bad input, plan ──")
    r = upload(A, "/api/customers/import/preview", b"Name\n" + b"x" * (2 * 1024 * 1024 + 5))
    check(r.status_code == 413, f"over 2 MB: 413 ({r.status_code})")
    r = upload(A, "/api/customers/import/preview", "Name;Ort\n")
    check(r.status_code == 422 and "keine Kundenzeilen" in r.json()["detail"], "no data rows: 422")
    r = upload(A, "/api/customers/import", many, mapping=["name"])
    check(r.status_code == 422, f"a mapping of the wrong width: 422 ({r.status_code})")
    r = upload(A, "/api/customers/import", many, mapping=["email", None])
    check(r.status_code == 422, f"a mapping without a name: 422 ({r.status_code})")
    r = upload(A, "/api/customers/import", many, mapping=["name", "postal_code"], on_duplicate="replace")
    check(r.status_code == 400, f"an unknown duplicate rule: 400 ({r.status_code})")
    r = upload(A, "/api/customers/import", many, mapping=["name", "postal_code"], row_actions={"x": "skip"})
    check(r.status_code == 400, f"row_actions with a non-number: 400 ({r.status_code})")

    q(pg.execute, "update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", a_pro)
    r = upload(A, "/api/customers/import/preview", many)
    r2 = upload(A, "/api/customers/import", many, mapping=["name", "postal_code"])
    check(r.status_code == 402 and r2.status_code == 402 and r2.json().get("code") == "plan_required",
          f"trial ended: import refused with 402 ({r.status_code}, {r2.status_code})")
    r = A.get("/api/customers/export.csv")
    check(r.status_code == 200, f"but the export still works ({r.status_code})")
    q(pg.execute, "update pro_profiles set trial_ends_at = now() + interval '20 days' where id = $1", a_pro)

    print("\n── export ──")
    A.post("/api/customers", json={"name": "=HYPERLINK(\"http://x\")", "phone": "+43 1 2345678",
                                   "force": True})
    r = A.get("/api/customers/export.csv")
    body = r.content
    check(r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
          and "attachment" in r.headers.get("content-disposition", ""), "a CSV download")
    check(body.startswith("\ufeff".encode()) and b"\r\n" in body, "UTF-8 with BOM, CRLF (Excel)")
    text = body.decode("utf-8-sig")
    lines = text.split("\r\n")
    check(lines[0].startswith("Name;Firma;Ansprechpartner;Typ;E-Mail;Telefon;Straße;PLZ;Ort"),
          f"German headers ({lines[0][:60]})")
    check("'=HYPERLINK" in text and "'+43 1 2345678" in text, "formula-like cells escaped")
    check("Jürgen Größ" in text and "Bea Bayer" in text, "A's customers are in it")
    check("80331;München" in text, "A's Bea is A's own record")
    rb = B.get("/api/customers/export.csv").content.decode("utf-8-sig")
    check("Anna Huber" not in rb and "Jürgen" not in rb and "HYPERLINK" not in rb and "Bea Bayer" in rb,
          "B's export has only B's customers")
    r = upload(B, "/api/customers/import/preview", "Name;E-Mail\nAnna Huber;anna@example.com\n")
    check(r.status_code == 200 and r.json()["summary"]["create"] == 1 and r.json()["summary"]["duplicates"] == 0,
          "A's customers are no duplicates for B")
    r = upload(B, "/api/customers/import", "Name;E-Mail\nX;bea@example.com\n", mapping=["name", "email"],
               on_duplicate="merge", row_actions={"2": "merge"})
    check(r.status_code == 200 and r.json()["merged"] == 0 and r.json()["unchanged"] == 1,
          "a merge with nothing new changes nothing")
    r = upload(A, "/api/customers/import", text.encode("utf-8-sig"),
               mapping=["name", "company_name", "contact_person", "type", "email",
                                              "phone", "address", "postal_code", "city", "country",
                                              "vat_id", "notes", "tags", None])
    check(r.status_code == 200 and r.json()["created"] == 0,
          f"the export re-imported finds every customer as existing ({r.json() if r.status_code == 200 else r.text[:120]})")

    # ── 2. invoice numbers ─────────────────────────────────────────────
    print("\n── invoice number format ──")

    def job_and_customer(pro):
        cust = q(pg.fetchval, "insert into customers (pro_id, name) values ($1, 'Rechnungskunde') "
                 "returning id::text", pro)
        job = q(pg.fetchval, "insert into jobs (pro_id, customer_id, title) values ($1, $2::uuid, "
                "'Arbeit') returning id::text", pro, cust)
        return job, cust

    a_job, a_cust = job_and_customer(a_pro)
    b_job, b_cust = job_and_customer(b_pro)

    def issue(pro, job, cust, number=None):
        return q(pg.fetchval,
                 "insert into invoices (pro_id, job_id, customer_id, status, issue_date, "
                 "service_date_start, gross_total, invoice_number) values ($1, $2::uuid, $3::uuid, "
                 "'issued', current_date, current_date, 100, $4) returning invoice_number",
                 pro, job, cust, number)

    r = A.get("/api/profile/pro/invoice-number")
    st = r.json()
    check(r.status_code == 200 and st["prefix"] == "RG-" and st["yearly"] and st["digits"] == 4
          and st["next"] == f"RG-{year}-0001", f"default format, next RG-{year}-0001 ({st})")
    first = issue(a_pro, a_job, a_cust)
    check(first == f"RG-{year}-0001", f"the default output is unchanged ({first})")
    r = A.get("/api/profile/pro/invoice-number/preview", params={"prefix": "RE-", "digits": 5})
    check(r.json()["next"] == f"RE-{year}-00002" and r.json()["saved"]["prefix"] == "RG-",
          f"preview: next with RE- and five digits, nothing saved ({r.json()['next']})")
    r = A.put("/api/profile/pro/invoice-number", json={"prefix": "RE-", "yearly": True, "digits": 4})
    check(r.status_code == 200 and r.json()["next"] == f"RE-{year}-0002", f"saved; continues at 2 ({r.json().get('next')})")
    second = issue(a_pro, a_job, a_cust)
    check(second == f"RE-{year}-0002", f"the next issued invoice has it ({second})")
    check(q(pg.fetchval, "select count(*) from invoices where pro_id = $1 and invoice_number = $2",
            a_pro, first) == 1, "the issued RG- invoice keeps its number")
    r = A.put("/api/profile/pro/invoice-number", json={"prefix": "RE/", "yearly": False, "digits": 6})
    third = issue(a_pro, a_job, a_cust)
    check(r.status_code == 200 and third == "RE/000001", f"a running counter of its own ({third})")
    for bad in ({"prefix": "RE1", "yearly": True, "digits": 4}, {"prefix": "R E", "yearly": True, "digits": 4},
                {"prefix": "RE-", "yearly": True, "digits": 2}, {"prefix": "ABCDEFGHIJKLM", "yearly": True, "digits": 4}):
        r = A.put("/api/profile/pro/invoice-number", json=bad)
        check(r.status_code == 422, f"refused: {bad['prefix']} / {bad['digits']} ({r.status_code})")
    check(q(pg.fetchval, "select format_invoice_number('RG-', true, 4, 2026, 12345)") == "RG-2026-12345",
          "a five-digit number is never cut")
    check(q(pg.fetchval, "select format_invoice_number(null, null, null, 2026, 7)") == "RG-2026-0007",
          "nulls give the original format")
    r = B.get("/api/profile/pro/invoice-number")
    check(r.json()["prefix"] == "RG-" and r.json()["next"] == f"RG-{year}-0001",
          "B's format and counter are B's own")

    print("\n── a taken number ──")
    issue(b_pro, b_job, b_cust, "Z-0001")
    r = B.put("/api/profile/pro/invoice-number", json={"prefix": "Z-", "yearly": False, "digits": 4})
    check(r.status_code == 409 and "Z-0001" in r.json()["detail"], f"a format whose next number exists: 409 ({r.status_code})")
    q(pg.execute, "update pro_profiles set invoice_number_prefix = 'Z-', invoice_number_yearly = false "
      "where id = $1", b_pro)
    n = issue(b_pro, b_job, b_cust)
    check(n == "Z-0002", f"the database skips a taken number instead of failing ({n})")
    q(pg.execute, "update pro_profiles set invoice_number_prefix = null, invoice_number_yearly = true "
      "where id = $1", b_pro)

    print("\n── parallel issuing ──")
    A.put("/api/profile/pro/invoice-number", json={"prefix": "P-", "yearly": True, "digits": 4})

    async def parallel(prefix_switch_at):
        import asyncpg
        dsn = os.environ["DATABASE_URL"]
        cons = [await asyncpg.connect(dsn) for _ in range(12)]
        try:
            async def one(i):
                con = cons[i % len(cons)]
                tr = con.transaction()
                await tr.start()
                try:
                    num = await con.fetchval(
                        "insert into invoices (pro_id, job_id, customer_id, status, issue_date, "
                        "service_date_start, gross_total) values ($1, $2::uuid, $3::uuid, 'issued', "
                        "current_date, current_date, 1) returning invoice_number",
                        a_pro, a_job, a_cust)
                    await asyncio.sleep(0.01 * (i % 3))
                    if i % 4 == 3:
                        await tr.rollback()
                        return None
                    await tr.commit()
                    return num
                except Exception:
                    await tr.rollback()
                    raise
            batch1 = await asyncio.gather(*(one(i) for i in range(12)))
            other = await asyncpg.connect(dsn)
            await other.execute("update pro_profiles set invoice_number_prefix = 'Q-' where id = $1", a_pro)
            await other.close()
            batch2 = await asyncio.gather(*(one(i) for i in range(12)))
            return batch1, batch2
        finally:
            for con in cons:
                await con.close()

    b1, b2 = asyncio.run(parallel(12))
    got1 = sorted(n for n in b1 if n)
    got2 = sorted(n for n in b2 if n)
    seq1 = sorted(int(n.rsplit("-", 1)[1]) for n in got1)
    seq2 = sorted(int(n.rsplit("-", 1)[1]) for n in got2)
    check(len(got1) == 9 and all(n.startswith(f"P-{year}-") for n in got1), f"nine committed with P- ({got1[:3]}…)")
    check(len(got2) == 9 and all(n.startswith(f"Q-{year}-") for n in got2), f"nine committed with Q- ({got2[:3]}…)")
    check(seq1 + seq2 == list(range(3, 21)),
          f"gap-free across rollbacks and the prefix change: {seq1 + seq2}")
    all_a = q(pg.fetch, "select invoice_number from invoices where pro_id = $1 and invoice_number is not null", a_pro)
    check(len(all_a) == len({x["invoice_number"] for x in all_a}), "every number of A is unique")

    # ── 3. calendar ────────────────────────────────────────────────────
    print("\n── holidays ──")
    r = A.get("/api/calendar/holidays", params={"start": "2027-01-01", "end": "2027-12-31"})
    h = r.json()
    check(r.status_code == 200 and h["country"] == "AT" and len(h["holidays"]) == 13,
          f"AT 2027: 13 days ({len(h.get('holidays', []))})")
    check({"date": "2027-05-27", "name": "Fronleichnam", "region": None, "statutory": True} in h["holidays"],
          "Fronleichnam 2027 on 27 May")
    r = A.put("/api/calendar/settings", json={"holiday_region": "AT-9"})
    check(r.status_code == 200 and r.json()["holiday_region"] == "AT-9", "Bundesland Wien set")
    h = A.get("/api/calendar/holidays", params={"start": "2027-11-01", "end": "2027-11-30"}).json()["holidays"]
    check([x["name"] for x in h] == ["Allerheiligen", "Landespatron Hl. Leopold"], f"with Leopold ({h})")
    r = A.put("/api/calendar/settings", json={"holiday_region": "DE-BY"})
    check(r.status_code == 422, f"a German Land for an Austrian business: 422 ({r.status_code})")
    r = A.put("/api/calendar/settings", json={"holiday_region": "AT-0"})
    check(r.status_code == 422, "an unknown region: 422")
    B.put("/api/calendar/settings", json={"holiday_region": "DE-BY"})
    h = B.get("/api/calendar/holidays", params={"start": "2028-01-01", "end": "2028-12-31"}).json()
    check(h["country"] == "DE" and len(h["holidays"]) == 12, f"B (Bayern) 2028: 12 days ({len(h['holidays'])})")
    r = A.get("/api/calendar/holidays", params={"start": "2026-01-01", "end": "2028-12-31"})
    check(r.status_code == 400, "more than 400 days at once: 400")
    check(B.get("/api/calendar/settings").json()["holiday_region"] == "DE-BY"
          and A.get("/api/calendar/settings").json()["holiday_region"] == "AT-9",
          "each business has its own region")

    print("\n── the feed ──")
    start = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=8, minute=0, second=0, microsecond=0)
    r = A.post("/api/jobs", json={"title": "Fassade streichen", "customer_id": anna, "status": "scheduled",
                                   "scheduled_start": start.isoformat(),
                                   "scheduled_end": (start + timedelta(hours=3)).isoformat(),
                                   "site_address": "Ringstraße 5", "site_postal_code": "1010",
                                   "site_city": "Wien"})
    check(r.status_code in (200, 201), f"A books an appointment ({r.status_code} {r.text[:120]})")
    r = B.post("/api/jobs", json={"title": "Geheimer B-Termin", "customer_id": bea, "status": "scheduled",
                                   "scheduled_start": start.isoformat(),
                                   "scheduled_end": (start + timedelta(hours=1)).isoformat()})
    check(r.status_code in (200, 201), "B books one too")

    st = A.get("/api/calendar/settings").json()["feed"]
    check(st["active"] is False and st["include_details"] is False, "no feed until made; details off")
    r = A.post("/api/calendar/feed")
    url = r.json()["url"]
    token = url.rsplit("/", 1)[1][:-4]
    check(r.status_code == 200 and url.endswith(".ics") and "/api/calendar-feed/" in url
          and r.json()["webcal"].startswith("webcal://"), f"a feed address ({url[:60]}…)")
    stored = q(pg.fetchval, "select token_hash from calendar_feeds where pro_id = $1", a_pro)
    check(stored and token not in stored and len(stored) == 64, "only the hash is stored")
    path = "/api/calendar-feed/" + token + ".ics"
    c.cookies.clear()
    r = c.get(path)
    body = r.text
    check(r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
          and body.startswith("BEGIN:VCALENDAR\r\n") and body.endswith("END:VCALENDAR\r\n"),
          f"the feed without a session ({r.status_code})")
    from tests.test_calendar_feed import validate  # noqa: E402
    try:
        events = validate(body)
        valid = True
    except AssertionError as exc:
        events, valid = [], False
        print("       ", exc)
    check(valid and len(events) == 1 and "Fassade streichen" in body, f"valid ICS with A's appointment ({len(events)})")
    check("Geheimer B-Termin" not in body, "B's appointment is not in A's feed")
    check("Anna Huber" not in body and "Ringstraße" not in body, "no names or addresses by default")
    check("Feiertag" not in body, "no holidays by default")
    check(q(pg.fetchval, "select last_fetched_at is not null from calendar_feeds where pro_id = $1", a_pro),
          "the fetch is noted")

    A.put("/api/calendar/settings", json={"include_details": True, "include_holidays": True})
    c.cookies.clear()
    body = c.get(path).text
    check("Anna Huber" in body and "Ringstraße 5\\, 1010 Wien" in body, "names and addresses when switched on")
    check("Christtag" in body or "Landespatron" in body or "Neujahr" in body, "holidays when switched on")
    validate(body)

    r = A.post("/api/calendar/feed")
    token2 = r.json()["url"].rsplit("/", 1)[1][:-4]
    c.cookies.clear()
    check(c.get(path).status_code == 404, "regenerated: the old address answers 404")
    check(c.get(f"/api/calendar-feed/{token2}.ics").status_code == 200, "the new one works")
    st = A.get("/api/calendar/settings").json()["feed"]
    check(st["include_details"] and st["include_holidays"] and st["rotated_at"], "switches survive a regenerate")
    r = A.delete("/api/calendar/feed")
    c.cookies.clear()
    check(r.status_code == 200 and c.get(f"/api/calendar-feed/{token2}.ics").status_code == 404,
          "revoked: 404")
    st = A.get("/api/calendar/settings").json()["feed"]
    check(st["active"] is False and st["include_details"] is False and st["include_holidays"],
          "and shown as off; names and addresses back to off, holidays kept")
    check(c.get("/api/calendar-feed/..%2F..%2Fetc.ics").status_code == 404
          and c.get("/api/calendar-feed/" + "a" * 43 + ".ics").status_code == 404, "guessing: 404")
    rb = B.post("/api/calendar/feed")
    c.cookies.clear()
    bb = c.get("/api/calendar-feed/" + rb.json()["url"].rsplit("/", 1)[1]).text
    check("Geheimer B-Termin" in bb and "Fassade" not in bb, "B's feed: B's appointment only")
    rls = q(pg.fetchrow, "select relrowsecurity from pg_class where relname = 'calendar_feeds'")
    check(rls and rls["relrowsecurity"], "RLS on calendar_feeds")
    q(pg.execute, "update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", b_pro)
    r1 = B.delete("/api/calendar/feed")
    r2 = B.put("/api/profile/pro/invoice-number", json={"prefix": "RG-", "yearly": True, "digits": 4})
    check(r1.status_code == 200 and r2.status_code == 200,
          f"read-only: revoking and settings still work ({r1.status_code}, {r2.status_code})")
    q(pg.execute, "update pro_profiles set trial_ends_at = now() + interval '20 days' where id = $1", b_pro)

    # ── 4. Wartung contract overview ───────────────────────────────────
    print("\n── Vertragsübersicht ──")
    r = A.post("/api/recurring", json={"customer_id": anna, "title": "Thermenwartung", "cadence": "yearly",
                                        "price_per_visit": 129, "starts_on": str(date.today()),
                                        "notice_terms": "Drei Monate zum Ende des Vertragsjahres"})
    check(r.status_code == 201 and r.json()["notice_terms"].startswith("Drei Monate"),
          f"a contract with notice terms ({r.status_code} {r.text[:120]})")
    cid = r.json()["id"]
    r = A.get(f"/api/recurring/{cid}/overview.pdf")
    check(r.status_code == 200 and r.headers["content-type"] == "application/pdf"
          and r.content.startswith(b"%PDF-"), f"the overview PDF ({r.status_code})")
    from pypdf import PdfReader  # noqa: E402
    text = "\n".join(pg_.extract_text() for pg_ in PdfReader(io.BytesIO(r.content)).pages)
    check("Drei Monate zum Ende des Vertragsjahres" in text and "129,00 € netto" in text
          and "Anna Huber" in text and "jährlich" in text, "with the contract's own data")
    check(B.get(f"/api/recurring/{cid}/overview.pdf").status_code == 404, "B gets 404 for A's contract")
    r = A.patch(f"/api/recurring/{cid}", json={"notice_terms": None})
    check(r.status_code == 200 and r.json()["notice_terms"] is None, "notice terms cleared with null")
    r = A.patch(f"/api/recurring/{cid}", json={"notice_terms": "x" * 1001})
    check(r.status_code == 422, "longer than 1000 characters: 422")

    # ── 5. review fixes ────────────────────────────────────────────────
    print("\n── import: a weak match is not merged ──")
    r = A.post("/api/customers", json={"name": "Hausverwaltung Müller GmbH", "type": "business",
                                        "phone": "+43 1 5551234", "force": True})
    hv = r.json()["customer"]["id"]
    weak = ("Name;E-Mail;Telefon;Straße;PLZ;Ort\n"
            "Peter Huber;peter@example.com;01 5551234;Gasse 2;1030;Wien\n")
    r = upload(A, "/api/customers/import/preview", weak, mapping=["name", "email", "phone", "address",
                                                                   "postal_code", "city"],
               on_duplicate="merge")
    it = r.json()["rows"][0] if r.status_code == 200 else {}
    check(it.get("action") == "skip" and it.get("needs_choice") and it.get("name_differs")
          and it["match"]["id"] == hv and r.json()["summary"]["needs_choice"] == 1,
          f"preview: same switchboard number, another name: skipped, needs a choice ({str(it)[:160]})")
    r = upload(A, "/api/customers/import", weak, mapping=["name", "email", "phone", "address",
                                                           "postal_code", "city"], on_duplicate="merge")
    row = q(pg.fetchrow, "select email::text as email, address from customers where id = $1", hv)
    check(r.status_code == 200 and r.json()["merged"] == 0 and row["email"] is None and row["address"] is None,
          f"the company keeps its record ({r.json() if r.status_code == 200 else r.text[:100]}, {dict(row)})")
    r = upload(A, "/api/customers/import", weak, mapping=["name", "email", "phone", "address",
                                                           "postal_code", "city"],
               on_duplicate="merge", row_actions={"2": "create"})
    check(r.status_code == 200 and r.json()["created"] == 1
          and q(pg.fetchval, "select count(*) from customers where pro_id = $1 and name = 'Peter Huber'",
                a_pro) == 1, "chosen as a new customer: created")

    print("\n── import: a large file keeps the choices ──")
    big = "Name;PLZ\n" + "".join(f"Gross {i};{10000 + i}\n" for i in range(3000))
    big_map = ["name", "postal_code"]
    r = upload(A, "/api/customers/import/preview", big, mapping=big_map, row_actions={"2502": "skip"})
    rows = r.json()["rows"] if r.status_code == 200 else []
    check(r.status_code == 200 and rows and rows[0]["row"] == 2502 and rows[0]["action"] == "skip"
          and len(rows) == 1000, f"row 2502, chosen, is listed first ({rows[0] if rows else r.text[:100]})")
    import time as _time
    t0 = _time.monotonic()
    r = upload(A, "/api/customers/import", big, mapping=big_map, row_actions={"2502": "skip"})
    took = _time.monotonic() - t0
    check(r.status_code == 200 and r.json()["created"] == 2999 and r.json()["skipped"] == 1,
          f"3,000 rows imported in {took:.1f} s, the chosen one skipped ({r.text[:100]})")
    five = "Name;PLZ\n" + "".join(f"Fuenf {i};{20000 + i}\n" for i in range(5000))
    t0 = _time.monotonic()
    r = upload(A, "/api/customers/import", five, mapping=big_map)
    took = _time.monotonic() - t0
    print(f"        5,000-row import (local database): {took:.2f} s")
    check(r.status_code == 200 and r.json()["created"] == 5000 and took < 30,
          f"5,000 rows in batches ({took:.1f} s)")

    print("\n── the feed: enquiry titles, long jobs ──")
    A.put("/api/calendar/settings", json={"include_details": False})
    r = A.post("/api/calendar/feed")
    path3 = "/api/calendar-feed/" + r.json()["url"].rsplit("/", 1)[1]
    maria = q(pg.fetchval, "insert into customers (pro_id, name, address, postal_code, city) values "
              "($1, 'Maria Huber', 'Lindengasse 3', '1070', 'Wien') returning id::text", a_pro)
    q(pg.execute,
      "insert into jobs (pro_id, customer_id, title, status, scheduled_start, scheduled_end, "
      "lead_captured_at) values ($1, $2::uuid, 'Badsanierung – Maria Huber', 'scheduled', $3, $4, now())",
      a_pro, maria, start + timedelta(days=1), start + timedelta(days=1, hours=2))
    long_start = datetime.now(timezone.utc) - timedelta(days=90)
    q(pg.execute,
      "insert into jobs (pro_id, customer_id, title, status, scheduled_start, scheduled_end) "
      "values ($1, $2::uuid, 'Dachstuhl erneuern', 'in_progress', $3, $4)",
      a_pro, anna, long_start, datetime.now(timezone.utc) + timedelta(days=10))
    q(pg.execute,
      "insert into jobs (pro_id, customer_id, title, status, scheduled_start, scheduled_end) "
      "values ($1, $2::uuid, 'Altes Ende', 'completed', $3, $4)",
      a_pro, anna, long_start, long_start + timedelta(days=20))
    c.cookies.clear()
    body = c.get(path3).text
    check("Badsanierung" in body and "Maria" not in body and "Huber" not in body
          and "Lindengasse" not in body, "details off: the enquiry's title without the name")
    check("Dachstuhl erneuern" in body, "a job started 90 days ago and still running is in the feed")
    check("Altes Ende" not in body, "one that ended before the window is not")
    validate(body)
    A.put("/api/calendar/settings", json={"include_details": True})
    c.cookies.clear()
    body = c.get(path3).text
    check("Maria Huber" in body and "Lindengasse 3" in body, "details on: name and address")
    A.delete("/api/calendar/feed")

    print("\n── invoice numbers: last issued ──")
    draft = q(pg.fetchval,
              "insert into invoices (pro_id, job_id, customer_id, status, issue_date, service_date_start, "
              "gross_total, created_at) values ($1, $2::uuid, $3::uuid, 'draft', current_date, current_date, "
              "5, now() - interval '30 days') returning id::text", a_pro, a_job, a_cust)
    newer = issue(a_pro, a_job, a_cust)
    q(pg.execute, "update invoices set status = 'issued' where id = $1::uuid", draft)
    later = q(pg.fetchval, "select invoice_number from invoices where id = $1::uuid", draft)
    last = A.get("/api/profile/pro/invoice-number").json()["last_issued"]["number"]
    check(later > newer and last == later,
          f"the old draft issued last is shown as last issued ({newer}, {later}, shown {last})")

    print("\n── Vertragsübersicht: names outside Latin-1 ──")
    for title in ("Thermenwartung Kovačević", "Kombi bakımı"):
        r = A.post("/api/recurring", json={"customer_id": anna, "title": title, "cadence": "yearly",
                                            "starts_on": str(date.today())})
        r = A.get(f"/api/recurring/{r.json()['id']}/overview.pdf")
        cd = r.headers.get("content-disposition", "")
        check(r.status_code == 200 and r.content.startswith(b"%PDF-") and cd.isascii()
              and "kein Enddatum erfasst" in "\n".join(x.extract_text() for x in PdfReader(io.BytesIO(r.content)).pages),
              f"{title}: PDF served ({r.status_code}, {cd})")

    print("\n── account deletion ends the feed ──")
    C, c_pro = business(c, "c")
    c_cust = q(pg.fetchval, "insert into customers (pro_id, name, address, postal_code, city) values "
               "($1, 'Kunde Gelöscht', 'Weg 9', '1100', 'Wien') returning id::text", c_pro)
    c_job = q(pg.fetchval,
              "insert into jobs (pro_id, customer_id, title, status, scheduled_start, scheduled_end, "
              "site_address) values ($1, $2::uuid, 'Rechnungsjob Gelöscht', 'scheduled', $3, $4, 'Weg 9') "
              "returning id::text", c_pro, c_cust, start, start + timedelta(hours=2))
    issue(c_pro, c_job, c_cust)
    C.put("/api/calendar/settings", json={"include_details": True})
    r = C.post("/api/calendar/feed")
    c_path = "/api/calendar-feed/" + r.json()["url"].rsplit("/", 1)[1]
    c.cookies.clear()
    check("Rechnungsjob Gelöscht" in c.get(c_path).text, "C's feed serves its invoiced appointment")
    from repositories import privacy  # noqa: E402
    c_uid = q(pg.fetchval, "select user_id::text from pro_profiles where id = $1", c_pro)
    exp = q(privacy.export, {"id": c_uid})["data"]
    feeds = exp.get("calendar_feeds") or []
    check(len(feeds) == 1 and feeds[0]["active"] is True and "token_hash" not in feeds[0]
          and feeds[0]["include_details"] is True, f"the Art. 15 export names the feed, not its hash ({feeds})")
    other = q(privacy.export, {"id": q(pg.fetchval, "select user_id::text from pro_profiles where id = $1",
                                        b_pro)})["data"].get("calendar_feeds") or []
    check(all(str(f["pro_id"]) == b_pro for f in other), "another account's export has only its own feed")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 minute' "
      "where id = $1::uuid", c_uid)
    out = q(privacy.purge_due)
    check(c_uid in out.get("user_ids", []), f"C is erased ({str(out)[:120]})")
    check(q(pg.fetchval, "select count(*) from jobs where id = $1::uuid", c_job) == 1,
          "the invoiced job is kept (retention)")
    c.cookies.clear()
    check(c.get(c_path).status_code == 404, "the deleted account's feed address answers 404")
    check(q(pg.fetchval, "select count(*) from calendar_feeds where pro_id = $1", c_pro) == 0,
          "its calendar_feeds row is gone")
    c.cookies.clear()
    check(c.get("/api/calendar-feed/" + rb.json()["url"].rsplit("/", 1)[1]).status_code in (200, 404)
          and q(pg.fetchval, "select count(*) from calendar_feeds where pro_id = $1", b_pro) == 1,
          "B's feed row is untouched by C's deletion")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
