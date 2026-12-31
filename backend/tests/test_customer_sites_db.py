"""Websites: the customer-sites registry and its minutes log (migration 103).

Runs against a scratch database with migrations through 103:
    DATABASE_URL=postgresql://... python backend/tests/test_customer_sites_db.py

1. Admin only: every /api/owner/sites route answers 403 to a tradesperson
   and 401 without a session; the tables are closed to anon/authenticated.
2. CRUD: create (business, or prospect with its demo; a prospect with an
   account brings its business), filter by status, change, delete.
3. The minutes log: 15-minute steps, no future dates, an entry is reached
   only through its own site.
4. Month maths: the first 60 minutes included, the rest billable when
   approved, rounded up to 15 minutes, priced from the catalogue with the
   Mein Katalog override; unapproved work flagged and not billed.
5. "Abgerechnet": invoice number, snapshot, the month locked (API and
   trigger), a billed site not deleted, "Abrechnung aufheben", CSV.
6. A site linked to a prospect keeps its expired demo from the nightly purge.
7. Erasure of a business: what was never billed goes; a billed month's log
   stays without who asked; the deletion preview says so.
8. Review fixes: a site registered for a Prospector business before its
   account existed is found by the account's erasure; erasing a Prospector
   business (Art. 17) erases its sites the same way and the kept site stays
   editable; a CSV of a site named outside Latin-1; the list's approval
   flag ignores included minutes; the running month cannot be billed; DNS
   records are replaced only explicitly and kept in a history; a billed
   site is not moved to another business.

Every date sent is the Vienna date the API itself uses (local_time).
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
SECRET = f"sites-local-only-{PID}"
OWNER = f"sites-owner-{PID}@sites-local.example.com"
os.environ.setdefault("JWT_SECRET", "sites-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = OWNER
os.environ["PURGE_SECRET"] = SECRET
for k in ("REGISTER_MAX_PER_IP", "VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL",
          "SUPABASE_SERVICE_KEY", "RESEND_API_KEY", "SMTP_HOST", "MAIL_FROM"):
    os.environ.pop(k, None)
os.environ["REGISTER_MAX_PER_IP"] = "0"


async def _search_path():
    """A database made from a template loses the template's search path; the
    Prospector's citext casts need the extensions schema on it."""
    import asyncpg
    con = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        if await con.fetchval("select to_regnamespace('extensions') is not null"):
            await con.execute("do $$ begin execute format('alter database %I set search_path = public, extensions', "
                              "current_database()); end $$")
    finally:
        await con.close()


asyncio.run(_search_path())

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import local_time  # noqa: E402

PW = "Sichergenug!23"
API = "/api/owner/sites"
fails: list[str] = []
CATALOG = json.loads((ROOT / "data" / "owner_catalog.json").read_text(encoding="utf-8"))
FILE_PRICE = next(i for g in CATALOG["groups"] for i in g.get("items", [])
                  if i["key"] == "aenderung_stunde")["price"]


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def register(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": "Inhaber Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]


def business(c, tag):
    email = f"sites-{tag}-{PID}@sites-local.example.com"
    register(c, email)
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaber Test", "company_name": f"Betrieb {tag} {PID}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    row = c.portal.call(pg.fetchrow,
                        "select u.id::text as user_id, p.id::text as pro_id from users u "
                        "join pro_profiles p on p.user_id = u.id where u.email = $1", email)
    return {**dict(row), "email": email}


def today():
    return local_time.today("AT")


def link_prospect(c, pid, email):
    r = c.post(f"/api/prospector/{pid}/account", json={"email": email})
    assert r.status_code < 400, r.text[:200]


def erase_prospect(c, pid):
    r = c.request("DELETE", f"/api/prospector/{pid}", json={"reason": "Löschung verlangt (Test)"})
    assert r.status_code < 400, r.text[:200]


with TestClient(entry.app) as c:
    q = c.portal.call
    register(c, OWNER)
    q(pg.execute, "update users set is_email_verified = true where email = $1", OWNER)
    a = business(c, "a")
    b = business(c, "b")

    def admin():
        login(c, OWNER)

    # Prospects: one linked to B's account, one without, one with nothing.
    p_link = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, user_id) "
               "values ('manual', $1, 'painting', 'Wien', 'AT', $2::uuid) returning id::text",
               f"Malerei Link {PID}", b["user_id"])
    p_site = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
               "values ('manual', $1, 'painting', 'Wien', 'AT', 'demo') returning id::text", f"Malerei Demo {PID}")
    p_none = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
               "values ('manual', $1, 'painting', 'Wien', 'AT', 'demo') returning id::text", f"Malerei Alt {PID}")
    demo_site = q(pg.fetchval, "insert into prospect_demos (prospect_id, kind, title, html, delete_after) "
                  "values ($1::uuid, 'site', 'Demo Seite', '<p>x</p>', current_date - 1) returning id::text", p_site)
    demo_none = q(pg.fetchval, "insert into prospect_demos (prospect_id, kind, title, html, delete_after) "
                  "values ($1::uuid, 'site', 'Alte Demo', '<p>y</p>', current_date - 1) returning id::text", p_none)

    print("\n── admin only ──")
    admin()
    r = c.post(API, json={"pro_id": a["pro_id"], "domain": "https://www.Maler-A.at/", "status": "live",
                          "host": "Static host", "domain_owner": "kunde", "dns_owner": "kunde",
                          "dns_snapshot": "MX 10 mail.maler-a.at\nTXT v=spf1 include:example.net ~all",
                          "notes": "Erste Seite"})
    check(r.status_code == 201, f"the owner creates a site ({r.status_code} {r.text[:160]})")
    s1 = r.json()["site"]
    check(s1["domain"] == "www.maler-a.at", f"domain normalised ({s1['domain']})")
    check(s1["dns_snapshot_at"] is not None, "the DNS snapshot carries its time")
    check(s1["business_name"] == f"Betrieb a {PID}", "the business is named")
    sid = s1["id"]
    calls = [("get", API, None), ("post", API, {"pro_id": a["pro_id"]}), ("get", f"{API}/{sid}", None),
             ("patch", f"{API}/{sid}", {"status": "beendet"}), ("delete", f"{API}/{sid}", None),
             ("get", f"{API}/lookup?q=Betrieb", None), ("get", f"{API}/prospect-demos/{p_site}", None),
             ("post", f"{API}/{sid}/entries", {"work_date": "2026-01-02", "minutes": 15, "what": "x"}),
             ("patch", f"{API}/{sid}/entries/00000000-0000-0000-0000-000000000000", {"minutes": 30}),
             ("delete", f"{API}/{sid}/entries/00000000-0000-0000-0000-000000000000", None),
             ("post", f"{API}/{sid}/months/2026-01/bill", {"invoice_no": "1"}),
             ("delete", f"{API}/{sid}/months/2026-01/bill", None),
             ("get", f"{API}/{sid}/months/2026-01/export.csv", None)]
    paths = {r.path for r in entry.app.routes if getattr(r, "path", "").startswith(API)}
    walked = {u.split("?")[0].replace(sid, "{sid}").replace(p_site, "{prospect_id}")
              .replace("00000000-0000-0000-0000-000000000000", "{eid}").replace("2026-01", "{ym}")
              for _, u, _ in calls}
    check(paths <= walked, f"every mounted site route is in the walk ({sorted(paths - walked)})")
    for who in (a["email"], b["email"]):
        login(c, who)
        codes = [getattr(c, m)(u, **({"json": j} if j is not None else {})).status_code for m, u, j in calls]
        check(all(x == 403 for x in codes), f"a tradesperson gets 403 on every route ({codes})")
    c.cookies.clear()
    codes = [getattr(c, m)(u, **({"json": j} if j is not None else {})).status_code for m, u, j in calls]
    check(all(x == 401 for x in codes), f"no session: 401 everywhere ({set(codes)})")
    tables = ["customer_sites", "customer_site_entries", "customer_site_months", "customer_site_dns_history"]
    rls = q(pg.fetch, "select relname, relrowsecurity from pg_class where relname = any($1::text[])", tables)
    check(len(rls) == 4 and all(x["relrowsecurity"] for x in rls), "RLS is on for the four tables")
    grants = q(pg.fetchval, "select count(*) from information_schema.role_table_grants where table_name = "
               "any($1::text[]) and grantee in ('anon', 'authenticated')", tables)
    check(grants == 0, f"anon and authenticated hold no grant on them ({grants})")
    # No tenant answer carries a site: A's own profile and job lists know nothing of them.
    login(c, a["email"])
    blob = json.dumps([c.get("/api/profile/pro").json(), c.get("/api/jobs").json()], default=str)
    check("maler-a.at" not in blob and "Erste Seite" not in blob, "a tenant's own data does not show the site")

    print("\n── create, link, filter, change ──")
    admin()
    r = c.post(API, json={"status": "geplant"})
    check(r.status_code == 422, "neither business nor prospect: 422")
    r = c.post(API, json={"prospect_id": p_site, "source_demo_id": demo_none})
    check(r.status_code == 422, "a demo of another prospect: 422")
    r = c.post(API, json={"pro_id": "00000000-0000-0000-0000-000000000000"})
    check(r.status_code == 422, "an unknown business: 422")
    r = c.post(API, json={"prospect_id": p_site, "source_demo_id": demo_site, "domain": "maler-demo.at"})
    check(r.status_code == 201 and r.json()["site"]["source_demo_id"] == demo_site
          and r.json()["site"]["pro_id"] is None, f"a prospect's site with its demo ({r.status_code})")
    s_demo = r.json()["site"]["id"]
    r = c.post(API, json={"prospect_id": p_link, "domain": "maler-b.at", "status": "in_arbeit"})
    check(r.status_code == 201 and r.json()["site"]["pro_id"] == b["pro_id"],
          "a prospect with an account brings that business")
    s_b = r.json()["site"]["id"]
    lst = c.get(API).json()
    check(lst["total"] == 3 and lst["counts"]["live"] == 1 and lst["counts"]["in_arbeit"] == 1
          and lst["counts"]["geplant"] == 1, f"list and counts ({lst['counts']})")
    live = c.get(API, params={"status": "live"}).json()["sites"]
    check([x["id"] for x in live] == [sid], "filter by status")
    check(c.get(API, params={"status": "weg"}).status_code == 422, "an unknown status filter: 422")
    check([x["id"] for x in c.get(API, params={"q": "maler-b"}).json()["sites"]] == [s_b], "search by domain")
    lk = c.get(f"{API}/lookup", params={"q": f"Betrieb a {PID}"}).json()
    check([x["id"] for x in lk["businesses"]] == [a["pro_id"]], "lookup finds the business")
    r = c.patch(f"{API}/{s_b}", json={"status": "live", "live_on": "2026-10-01", "ended_on": "2026-09-01"})
    check(r.status_code == 422, "an end before the go-live: 422")
    r = c.patch(f"{API}/{s_b}", json={"status": "live", "live_on": "2026-10-01", "published_version": "v3"})
    check(r.status_code == 200 and r.json()["site"]["status"] == "live"
          and r.json()["site"]["published_version"] == "v3", "status and version changed")
    check(c.patch(f"{API}/{s_b}", json={"status": None}).status_code == 422, "status cannot be cleared")
    r = c.patch(f"{API}/{s_b}", json={"pro_id": None})
    check(r.status_code == 200 and r.json()["site"]["pro_id"] == b["pro_id"],
          "clearing the business of a site whose prospect has an account brings it back")
    r = c.patch(f"{API}/{s_demo}", json={"prospect_id": p_none})
    check(r.status_code == 200 and r.json()["site"]["source_demo_id"] is None,
          "another prospect drops the old prospect's demo")
    c.patch(f"{API}/{s_demo}", json={"prospect_id": p_site, "source_demo_id": demo_site})
    first_dns = q(pg.fetchrow, "select dns_snapshot, dns_snapshot_at from customer_sites where id = $1::uuid", sid)
    r = c.patch(f"{API}/{sid}", json={"dns_snapshot": "MX 10 neu.maler-a.at"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "dns_replace",
          "replacing DNS records already noted down: 409 unless said explicitly")
    check(c.patch(f"{API}/{sid}", json={"dns_snapshot": first_dns["dns_snapshot"], "notes": "Erste Seite"})
          .status_code == 200, "sending the same records back is no replacement")
    r = c.patch(f"{API}/{sid}", json={"dns_snapshot": None, "replace_dns_snapshot": True})
    check(r.json()["site"]["dns_snapshot_at"] is None, "clearing the snapshot clears its time")
    hist = r.json()["dns_history"]
    check(len(hist) == 1 and hist[0]["snapshot"] == first_dns["dns_snapshot"]
          and hist[0]["taken_at"] is not None and hist[0]["replaced_by_name"],
          f"the replaced records stay in the history with the time they were noted down ({hist})")
    c.patch(f"{API}/{sid}", json={"dns_snapshot": "MX 10 mail.maler-a.at"})
    r = c.patch(f"{API}/{sid}", json={"dns_snapshot": "MX 10 mail.maler-a.at\nTXT v=DMARC1",
                                      "replace_dns_snapshot": True})
    check(r.status_code == 200 and len(r.json()["dns_history"]) == 2
          and r.json()["dns_history"][-1]["snapshot"] == first_dns["dns_snapshot"],
          "a second replacement keeps the first state too (oldest last)")
    tmp = c.post(API, json={"pro_id": a["pro_id"], "domain": "weg.at"}).json()["site"]["id"]
    check(c.delete(f"{API}/{tmp}").status_code == 200 and c.get(f"{API}/{tmp}").status_code == 404,
          "a site without a billed month is deleted")
    check(c.get(f"{API}/kein-uuid").status_code == 404, "a malformed id: 404")

    print("\n── the minutes log ──")
    first = today().replace(day=1)
    prev = (first - timedelta(days=1)).replace(day=1)
    ym = f"{prev:%Y-%m}"
    d = lambda n: (prev + timedelta(days=n - 1)).isoformat()  # noqa: E731
    r = c.post(f"{API}/{sid}/entries", json={"work_date": d(1), "minutes": 20, "what": "Text"})
    check(r.status_code == 422, "20 minutes: 422 (15-minute steps)")
    r = c.post(f"{API}/{sid}/entries", json={"work_date": (today() + timedelta(days=3)).isoformat(),
                                             "minutes": 15, "what": "Text"})
    check(r.status_code == 422, "a future date: 422")
    r = c.post(f"{API}/{sid}/entries", json={"work_date": d(1), "minutes": 15})
    check(r.status_code == 422, "without what was changed: 422")
    e1 = c.post(f"{API}/{sid}/entries", json={"work_date": d(3), "minutes": 15, "what": "Öffnungszeiten",
                                              "requested_by": "Frau Inhaberin"})
    e2 = c.post(f"{API}/{sid}/entries", json={"work_date": d(10), "minutes": 60, "what": "Neue Leistungsseite",
                                              "requested_by": "Herr Inhaber", "approved": True})
    e3 = c.post(f"{API}/{sid}/entries", json={"work_date": d(20), "minutes": 45, "what": "Galerie",
                                              "requested_by": "Herr Inhaber"})
    check(all(x.status_code == 201 for x in (e1, e2, e3)), "three entries written")
    c.post(f"{API}/{s_b}/entries", json={"work_date": d(4), "minutes": 60, "what": "B-Seite", "approved": True})
    det = c.get(f"{API}/{sid}").json()
    mon = next(m for m in det["months"] if m["month"] == ym)
    ids = {x["what"]: x["id"] for x in mon["entries"]}
    b_entry = next(m for m in c.get(f"{API}/{s_b}").json()["months"] if m["month"] == ym)["entries"][0]["id"]
    r = c.patch(f"{API}/{sid}/entries/{b_entry}", json={"minutes": 15})
    check(r.status_code == 404, "an entry of site B is not reached through site A")
    check(c.delete(f"{API}/{sid}/entries/{b_entry}").status_code == 404, "nor deleted through it")
    row = next(x for x in c.get(API).json()["sites"] if x["id"] == sid)
    check(row["open_unapproved"] == 1,
          f"the list flags only the entry beyond the allowance, not the included one ({row['open_unapproved']})")
    check(next(m for m in c.get(f"{API}/{s_b}").json()["months"] if m["month"] == ym)["total_minutes"] == 60,
          "site B's entry is untouched")

    print("\n── the month ──")
    terms = det["terms"]
    check(terms["allowance_minutes"] == 60 and terms["hourly_price"] == float(FILE_PRICE) and not terms["problems"],
          f"allowance and price come from the catalogue ({terms['allowance_minutes']}, {terms['hourly_price']})")
    check(mon["total_minutes"] == 120 and mon["included_minutes"] == 60, "120 minutes, 60 included")
    st = {x["what"]: (x["included_minutes"], x["billable_minutes"], x["unapproved_minutes"], x["state"])
          for x in mon["entries"]}
    check(st["Öffnungszeiten"] == (15, 0, 0, "included") and st["Neue Leistungsseite"] == (45, 15, 0, "billable")
          and st["Galerie"] == (0, 0, 45, "needs_approval"), f"split in date order ({st})")
    check(mon["billable_minutes"] == 15 and mon["unapproved_minutes"] == 45 and mon["needs_approval"] == 1,
          "15 billable, 45 waiting for approval")
    check(abs(mon["amount_net"] - round(FILE_PRICE * 0.25, 2)) < 0.001, f"amount at the file price ({mon['amount_net']})")
    r = c.put("/api/owner/catalog/items/aenderung_stunde", json={"price": 82})
    check(r.status_code == 200, "Mein Katalog: the owner changes the hourly price")
    mon = next(m for m in c.get(f"{API}/{sid}").json()["months"] if m["month"] == ym)
    check(mon["hourly_price"] == 82.0 and mon["amount_net"] == 20.5, f"the override prices the month ({mon['amount_net']})")
    r = c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"approved": True})
    mon = next(m for m in r.json()["months"] if m["month"] == ym)
    check(mon["billable_minutes"] == 60 and mon["amount_net"] == 82.0 and mon["needs_approval"] == 0,
          "approved: 60 minutes billable")
    c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"approved": False})
    r = c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"minutes": 40})
    check(r.status_code == 422, "an edit to 40 minutes: 422")

    print("\n── abgerechnet ──")
    r = c.post(f"{API}/{sid}/months/{ym}/bill", json={"invoice_no": " "})
    check(r.status_code == 422, "without an invoice number: 422")
    r = c.post(f"{API}/{sid}/months/{ym}/bill", json={"invoice_no": "SM-2026-007"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "unapproved",
          "unapproved minutes: 409 until it is accepted explicitly")
    nxt = (first + timedelta(days=40)).replace(day=1)
    r = c.post(f"{API}/{sid}/months/{nxt:%Y-%m}/bill", json={"invoice_no": "X"})
    check(r.status_code == 422, "a future month: 422")
    r = c.post(f"{API}/{sid}/months/{(prev - timedelta(days=1)):%Y-%m}/bill", json={"invoice_no": "X"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "empty_month", "an empty month: 409")
    check(c.post(f"{API}/{sid}/months/2026-13/bill", json={"invoice_no": "X"}).status_code == 422, "bad month: 422")
    r = c.post(f"{API}/{sid}/months/{ym}/bill", json={"invoice_no": "SM-2026-007", "accept_unapproved": True})
    check(r.status_code == 200, f"billed ({r.status_code} {r.text[:120]})")
    mon = next(m for m in r.json()["months"] if m["month"] == ym)
    bl = mon["billed"]
    check(bl and bl["invoice_no"] == "SM-2026-007" and bl["billable_minutes"] == 15
          and bl["unapproved_minutes"] == 45 and bl["amount_net"] == 20.5 and bl["hourly_price"] == 82.0
          and bl["allowance_minutes"] == 60, f"the snapshot ({bl})")
    check(c.post(f"{API}/{sid}/months/{ym}/bill", json={"invoice_no": "SM-2026-008"}).status_code == 409,
          "billed twice: 409")
    c.put("/api/owner/catalog/items/aenderung_stunde", json={"price": 99})
    mon = next(m for m in c.get(f"{API}/{sid}").json()["months"] if m["month"] == ym)
    check(mon["amount_net"] == 20.5 and mon["hourly_price"] == 82.0,
          "a later catalogue change does not rewrite a billed month")
    r = c.post(f"{API}/{sid}/entries", json={"work_date": d(5), "minutes": 15, "what": "nachgetragen"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "month_billed", "no new entry in a billed month")
    check(c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"approved": True}).status_code == 409,
          "no change to an entry of a billed month")
    check(c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"what": "anders"}).status_code == 409,
          "not even its text")
    check(c.delete(f"{API}/{sid}/entries/{ids['Galerie']}").status_code == 409, "no deletion either")
    other = c.post(f"{API}/{sid}/entries", json={"work_date": today().isoformat(), "minutes": 15,
                                                 "what": "dieser Monat"})
    check(other.status_code == 201, "this month stays open")
    r = c.post(f"{API}/{sid}/months/{first:%Y-%m}/bill", json={"invoice_no": "X", "accept_unapproved": True})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "running_month",
          "the running month cannot be marked abgerechnet")
    r = c.patch(f"{API}/{sid}", json={"pro_id": b["pro_id"]})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "billed_relink",
          "a billed site is not moved to another business")
    check(c.patch(f"{API}/{sid}", json={"pro_id": None}).status_code in (409, 422), "nor its business removed")
    check(c.patch(f"{API}/{sid}", json={"pro_id": a["pro_id"], "host": "Static host"}).status_code == 200,
          "sending the same business back is fine")
    oid = next(x["id"] for m in other.json()["months"] for x in m["entries"] if x["what"] == "dieser Monat")
    check(c.patch(f"{API}/{sid}/entries/{oid}", json={"work_date": d(6)}).status_code == 409,
          "an entry cannot be moved into a billed month")
    try:
        q(pg.execute, "update customer_site_entries set minutes = 15 where id = $1::uuid", ids["Galerie"])
        trig = False
    except Exception as exc:  # noqa: BLE001
        trig = "customer_site_month_billed" in str(exc)
    check(trig, "the database refuses it too (trigger)")
    try:
        q(pg.execute, "insert into customer_site_entries (site_id, work_date, minutes, what) "
          "values ($1::uuid, $2, 15, 'x')", sid, date.fromisoformat(d(7)))
        trig = False
    except Exception as exc:  # noqa: BLE001
        trig = "customer_site_month_billed" in str(exc)
    check(trig, "and an insert into the billed month")
    r = c.delete(f"{API}/{sid}")
    check(r.status_code == 409, "a site with a billed month is not deleted")
    csv_r = c.get(f"{API}/{sid}/months/{ym}/export.csv")
    body = csv_r.content.decode("utf-8-sig")
    check(csv_r.status_code == 200 and csv_r.headers["content-type"].startswith("text/csv")
          and "SM-2026-007" in body and "Galerie" in body and "20,50" in body and "Betrag netto" in body,
          "the month's CSV carries entries, the amount and the invoice number")
    check("attachment" in csv_r.headers.get("content-disposition", ""), "as a download")
    r = c.delete(f"{API}/{sid}/months/{ym}/bill")
    check(r.status_code == 200 and next(m for m in r.json()["months"] if m["month"] == ym)["billed"] is None,
          "Abrechnung aufheben")
    check(c.delete(f"{API}/{sid}/months/{ym}/bill").status_code == 404, "twice: 404")
    r = c.patch(f"{API}/{sid}/entries/{ids['Galerie']}", json={"approved": True})
    check(r.status_code == 200, "the reopened month can be changed again")
    r = c.post(f"{API}/{sid}/months/{ym}/bill", json={"invoice_no": "SM-2026-009"})
    check(r.status_code == 200, "and billed again (everything approved: no confirmation needed)")
    mon = next(m for m in r.json()["months"] if m["month"] == ym)
    check(mon["billed"]["amount_net"] == 99.0 and mon["billed"]["billable_minutes"] == 60,
          f"at the catalogue price of that moment ({mon['billed']['amount_net']})")

    print("\n── the purge keeps a site's demo ──")
    r = c.get("/api/cron/prospect_purge", headers={"Authorization": f"Bearer {SECRET}"})
    check(r.status_code == 200, f"prospect purge ran ({r.status_code} {r.text[:120]})")
    kept = q(pg.fetchval, "select count(*) from prospect_demos where id = $1::uuid", demo_site)
    gone = q(pg.fetchval, "select count(*) from prospect_demos where id = $1::uuid", demo_none)
    check(kept == 1 and gone == 0, f"the expired demo of a prospect with a site stays, another goes ({kept}, {gone})")
    pr = c.get(f"/api/prospector/{p_site}")
    check(pr.status_code == 200 and pr.json()["prospect"].get("has_site") is True
          and any(x["id"] == demo_site and x["kept_reason"] == "site" for x in pr.json().get("demos") or []),
          f"the Prospector lists it as kept because of the registry ({pr.status_code})")
    items = c.get("/api/prospector/list", params={"q": f"Malerei Demo {PID}"}).json().get("rows") or []
    check(any(x["id"] == p_site and x["has_demo"] for x in items), "and the list flags its demo as live")

    print("\n── erasure of a business ──")
    s_a2 = c.post(API, json={"pro_id": a["pro_id"], "domain": "zweite-a.at", "notes": "Notiz"}).json()["site"]["id"]
    c.post(f"{API}/{s_a2}/entries", json={"work_date": d(2), "minutes": 15, "what": "nie abgerechnet"})
    c.patch(f"{API}/{sid}", json={"prospect_id": p_site, "notes": "Notiz zum Kunden"})
    login(c, a["email"])
    plan = c.get("/api/me/deletion").json()["plan"]
    ret = next((x for x in plan["retained"] if x["what"] == "site_minutes"), None)
    check(ret is not None and ret["count"] == 3 and ret["label_key"] == "w2s_retain_site_minutes"
          and ret["until"] == f"{prev.year + 7}-12-31", f"the deletion preview names the kept log ({ret})")
    login(c, b["email"])
    plan_b = c.get("/api/me/deletion").json()["plan"]
    check(not any(x["what"] == "site_minutes" for x in plan_b["retained"]), "B has nothing billed: nothing kept")
    login(c, a["email"])
    check(c.delete("/api/me").status_code < 400, "A asks for deletion")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 day' where id = $1::uuid",
      a["user_id"])
    r = c.get("/api/cron/erasure", headers={"Authorization": f"Bearer {SECRET}"})
    check(r.status_code == 200 and r.json()["result"].get("deleted", 0) >= 1, f"erasure ran ({r.status_code} {r.text[:160]})")
    check(q(pg.fetchval, "select count(*) from customer_sites where id = $1::uuid", s_a2) == 0,
          "a site without a billed month is gone, with its log")
    k = q(pg.fetchrow, "select status, notes, dns_snapshot, prospect_id, domain, ended_on from customer_sites "
          "where id = $1::uuid", sid)
    check(k and k["status"] == "beendet" and k["notes"] is None and k["dns_snapshot"] is None
          and k["prospect_id"] is None and k["domain"] == "www.maler-a.at" and k["ended_on"] is not None,
          f"the billed site stays, ended, without notes, DNS snapshot or prospect link ({dict(k) if k else None})")
    ents = q(pg.fetch, "select what, minutes, requested_by, approved, date_trunc('month', work_date)::date as m "
             "from customer_site_entries where site_id = $1::uuid", sid)
    check(len(ents) == 3 and all(x["m"] == prev for x in ents) and all(x["requested_by"] is None for x in ents),
          f"the billed month's entries stay without who asked; this month's entry is gone ({len(ents)})")
    check(q(pg.fetchval, "select count(*) from customer_site_months where site_id = $1::uuid", sid) == 1,
          "the billed month stays")
    check(q(pg.fetchval, "select count(*) from customer_sites where id = $1::uuid", s_b) == 1
          and q(pg.fetchval, "select count(*) from customer_site_entries where site_id = $1::uuid", s_b) == 1,
          "B's site and log are untouched")
    admin()
    r = c.patch(f"{API}/{sid}", json={"published_version": "Archiv"})
    check(r.status_code == 200, "the kept site of an erased business can still be edited by the owner")
    r = c.get(f"{API}/{sid}/months/{ym}/export.csv")
    check(r.status_code == 200 and "SM-2026-009" in r.content.decode("utf-8-sig"),
          "and its billed month exported")

    print("\n── a site registered before the account existed ──")
    admin()
    p_c = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
            "values ('manual', $1, 'painting', 'Wien', 'AT', 'demo') returning id::text", f"Malerei C {PID}")
    r = c.post(API, json={"prospect_id": p_c, "domain": "maler-c.at", "notes": "Notiz C",
                          "dns_snapshot": "MX 10 mail.maler-c.at", "status": "live"})
    s_c = r.json()["site"]["id"]
    check(r.status_code == 201 and r.json()["site"]["pro_id"] is None, "a site for a Prospector business only")
    c.post(f"{API}/{s_c}/entries", json={"work_date": d(2), "minutes": 60, "what": "Billed C",
                                         "requested_by": "Frau C", "approved": True})
    c.post(f"{API}/{s_c}/entries", json={"work_date": today().isoformat(), "minutes": 15, "what": "Offen C",
                                         "requested_by": "Frau C"})
    check(c.post(f"{API}/{s_c}/months/{ym}/bill", json={"invoice_no": "SM-C-1"}).status_code == 200,
          "C's previous month billed")
    # The account opens and is linked before its profile exists (invite path).
    email_c = f"sites-c-{PID}@sites-local.example.com"
    register(c, email_c)
    user_c = q(pg.fetchval, "select id::text from users where email = $1", email_c)
    admin()
    link_prospect(c, p_c, email_c)
    check(q(pg.fetchval, "select pro_id from customer_sites where id = $1::uuid", s_c) is None,
          "linked before onboarding: no profile yet to name")
    login(c, email_c)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 5", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaberin C", "company_name": f"Betrieb c {PID}", "lang": "de", "trades": ["painting"]})
    check(r.status_code < 400, "C finishes onboarding")
    pro_c = q(pg.fetchval, "select id::text from pro_profiles where user_id = $1::uuid", user_c)
    check(q(pg.fetchval, "select pro_id::text from customer_sites where id = $1::uuid", s_c) == pro_c,
          "the onboarding gives the site its business")
    # Even a site whose business field was never filled is found through the
    # linked prospect (an older row, or a link made by hand in the database).
    q(pg.execute, "update customer_sites set pro_id = null where id = $1::uuid", s_c)
    plan_c = c.get("/api/me/deletion").json()["plan"]
    ret_c = next((x for x in plan_c["retained"] if x["what"] == "site_minutes"), None)
    check(ret_c is not None and ret_c["count"] == 1, f"C's deletion preview names the kept log ({ret_c})")
    check(c.delete("/api/me").status_code < 400, "C asks for deletion")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 day' where id = $1::uuid", user_c)
    r = c.get("/api/cron/erasure", headers={"Authorization": f"Bearer {SECRET}"})
    check(r.status_code == 200, "erasure ran for C")
    k = q(pg.fetchrow, "select status, notes, dns_snapshot, prospect_id from customer_sites where id = $1::uuid", s_c)
    check(k and k["status"] == "beendet" and k["notes"] is None and k["dns_snapshot"] is None
          and k["prospect_id"] is None, f"C's billed site is kept, ended and stripped ({dict(k) if k else None})")
    ents = q(pg.fetch, "select what, requested_by from customer_site_entries where site_id = $1::uuid", s_c)
    check([x["what"] for x in ents] == ["Billed C"] and ents[0]["requested_by"] is None,
          f"only the billed entry stays, without who asked ({[dict(x) for x in ents]})")

    print("\n── link and unlink an account ──")
    admin()
    p_d = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
            "values ('manual', $1, 'painting', 'Graz', 'AT', 'demo') returning id::text", f"Malerei D {PID}")
    s_d = c.post(API, json={"prospect_id": p_d, "domain": "maler-d.at"}).json()["site"]["id"]
    d_acc = business(c, "d")
    admin()
    link_prospect(c, p_d, d_acc["email"])
    check(q(pg.fetchval, "select pro_id::text from customer_sites where id = $1::uuid", s_d) == d_acc["pro_id"],
          "linking a prospect whose account has a profile gives its site the business")
    check(c.request("DELETE", f"/api/prospector/{p_d}/account").status_code == 200, "the link is removed")
    check(q(pg.fetchval, "select pro_id from customer_sites where id = $1::uuid", s_d) is None,
          "and the site no longer names that account")

    print("\n── erasure of a Prospector business ──")
    p_e = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
            "values ('manual', $1, 'painting', 'Linz', 'AT', 'demo') returning id::text", f"Kovač Installationen {PID}")
    r = c.post(API, json={"prospect_id": p_e, "notes": "Notiz E", "dns_snapshot": "MX 10 mail.kovac.at",
                          "published_version": "v1", "status": "live"})
    s_e = r.json()["site"]["id"]
    check(r.json()["site"]["name"].startswith("Kovač"), "a site without a domain is named after its business")
    c.post(f"{API}/{s_e}/entries", json={"work_date": d(2), "minutes": 60, "what": "Billed E",
                                         "requested_by": "Herr Kovač", "approved": True})
    c.post(f"{API}/{s_e}/entries", json={"work_date": today().isoformat(), "minutes": 15, "what": "Offen E",
                                         "requested_by": "Herr Kovač"})
    c.patch(f"{API}/{s_e}", json={"dns_snapshot": "MX 10 neu.kovac.at", "replace_dns_snapshot": True})
    csv_e = c.get(f"{API}/{s_e}/months/{ym}/export.csv")
    disp = csv_e.headers.get("content-disposition", "")
    check(csv_e.status_code == 200 and 'filename="website-Kovac-Installationen-' in disp
          and "filename*=UTF-8''website-Kova%C4%8D" in disp,
          f"the CSV of a site named outside Latin-1 downloads, ASCII name plus UTF-8 name ({csv_e.status_code} {disp})")
    p_y = q(pg.fetchval, "insert into prospects (source, name, category_key, city, country, status) "
            "values ('manual', $1, 'painting', 'Linz', 'AT', 'demo') returning id::text", f"Yılmaz Bau {PID}")
    s_y = c.post(API, json={"prospect_id": p_y}).json()["site"]["id"]
    c.post(f"{API}/{s_y}/entries", json={"work_date": d(2), "minutes": 15, "what": "Text"})
    check(c.get(f"{API}/{s_y}/months/{ym}/export.csv").status_code == 200, "and one named Yılmaz too")
    check(c.post(f"{API}/{s_e}/months/{ym}/bill", json={"invoice_no": "SM-E-1"}).status_code == 200,
          "E's previous month billed")
    s_e2 = c.post(API, json={"prospect_id": p_e, "domain": "kovac-zwei.at", "notes": "nie abgerechnet"}).json()["site"]["id"]
    s_mix = c.post(API, json={"prospect_id": p_e, "pro_id": b["pro_id"], "domain": "kovac-konto.at",
                              "notes": "gehört B"}).json()["site"]["id"]
    erase_prospect(c, p_e)
    check(q(pg.fetchval, "select count(*) from customer_sites where id = $1::uuid", s_e2) == 0,
          "the erased business's site without a billed month is gone")
    k = q(pg.fetchrow, "select status, notes, dns_snapshot, published_version, prospect_id, ended_on "
          "from customer_sites where id = $1::uuid", s_e)
    check(k and k["status"] == "beendet" and k["notes"] is None and k["dns_snapshot"] is None
          and k["published_version"] is None and k["prospect_id"] is None and k["ended_on"] is not None,
          f"its billed site stays, ended, without notes, DNS records or version ({dict(k) if k else None})")
    check(q(pg.fetchval, "select count(*) from customer_site_dns_history where site_id = $1::uuid", s_e) == 0,
          "and without its earlier DNS records")
    ents = q(pg.fetch, "select what, requested_by from customer_site_entries where site_id = $1::uuid", s_e)
    check([x["what"] for x in ents] == ["Billed E"] and ents[0]["requested_by"] is None,
          f"only the billed entry stays, without who asked ({[dict(x) for x in ents]})")
    mix = q(pg.fetchrow, "select notes, prospect_id, pro_id::text as pro_id from customer_sites where id = $1::uuid", s_mix)
    check(mix and mix["notes"] == "gehört B" and mix["prospect_id"] is None and mix["pro_id"] == b["pro_id"],
          "a site that names a business account stays that account's, only the prospect link goes")
    r = c.patch(f"{API}/{s_e}", json={"status": "beendet", "host": "Archiv"})
    check(r.status_code == 200, f"the kept site without business or prospect stays editable ({r.status_code})")
    r = c.patch(f"{API}/{s_e}", json={"pro_id": None, "prospect_id": None, "source_demo_id": None,
                                      "notes": "Rechnung SM-E-1"})
    check(r.status_code == 200, f"also when the edit form sends the empty links back ({r.status_code})")
    check(c.patch(f"{API}/{s_e}", json={"dns_snapshot": "MX 1 x.at"}).status_code == 200, "and its DNS dialog")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
