"""The Abo and billing by period through the real routes and a real database
(go-live batch 4, package B4-ABO, migration 110).

Covers: Wartungsverträge billed monthly and quarterly; one draft per contract
and period, also with parallel runs; a backlog after downtime; a start inside
a month, a price change, a cancellation inside a period, a pause; a deleted
draft that does not come back by itself; Storno and drafting again; no visit
billed twice; a closed bookkeeping month; Kleinunternehmer; the plan's limit;
the Abo's record, history, earliest end, start and end against the stored
plan; the owner's account without a business profile; isolation between
businesses; the export and the erasure; the nightly job; and, on a fixed
date, the ten defects an independent review found (their numbers are in the
section titles). Needs a scratch
database with migrations through 110:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_period_billing_db.py
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
DOMAIN = "pb-local.example.com"
OWNER = f"pb-owner-{PID}@{DOMAIN}"
os.environ.setdefault("JWT_SECRET", "pb-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = OWNER
os.environ["PURGE_SECRET"] = "pb-local-purge-not-a-secret"
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.pb.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

import auth  # noqa: E402
from db import pg  # noqa: E402
from repositories import period_billing as billing, privacy  # noqa: E402
from services import abo, cron_jobs, local_time, period_billing as rules  # noqa: E402

# The invoicing business is the owner account's; here a made-up one.
auth.OWNER_ADMIN_EMAIL = OWNER

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PW = "Sichergenug!23"
TODAY = local_time.today("AT")
THIS = TODAY.replace(day=1)
DAY = timedelta(days=1)


def month(n):
    """The first of the month n months from this one."""
    return rules.add_months(THIS, n)


def iso(d):
    return d.isoformat() if d else None


def detail(r):
    try:
        return json.dumps(r.json(), ensure_ascii=False)[:260]
    except Exception:  # noqa: BLE001
        return r.text[:260]


class As:
    def __init__(self, c, email):
        self.c, self.email = c, email
        c.cookies.clear()
        r = c.post("/api/auth/login", json={"email": email, "password": PW})
        assert r.status_code < 400, detail(r)
        self.cookies = dict(c.cookies)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call


def register(c, tag, onboard=True):
    email = OWNER if tag == "owner" else f"pb-{tag}-{PID}@{DOMAIN}"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": PW, "name": f"Inhaber {tag}",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    if onboard:
        do_onboard(c, email, tag)
    return email


def do_onboard(c, email, tag):
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, detail(r)


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def pro_of(email):
    return q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
              "where u.email = $1", email)["id"]


def contract(b, cust, **over):
    body = {"customer_id": cust, "title": "Therme", "cadence": "monthly", "starts_on": iso(month(-2)),
            "billing": "monthly", "price_per_month": 60, **over}
    return b.post("/api/recurring", json=body)


def bill(b, cid):
    return b.get(f"/api/recurring/{cid}/billing").json()


def drafts(b, cid):
    return b.post(f"/api/recurring/{cid}/billing/drafts")


def lines(iid):
    return q("select description, qty, unit, unit_price, vat_rate, tax_treatment::text as treatment, "
             "kind::text as kind from invoice_lines where invoice_id = $1 order by position", iid)


def plan_state(pro):
    r = q1("select plan, plan_status from pro_profiles where id = $1", pro)
    return r["plan"], r["plan_status"]


with TestClient(entry.app) as c:
    print("── migration 110 ──")
    for t in ("abo_subscriptions", "billing_terms", "billing_periods"):
        r = q1("select relrowsecurity as rls, has_table_privilege('anon', oid, 'select') as anon, "
               "has_table_privilege('authenticated', oid, 'select') as auth from pg_class where relname = $1", t)
        check(r and r["rls"] and not r["anon"] and not r["auth"], f"{t}: RLS on, closed to anon and authenticated")
    sql = (ROOT / "db" / "migrations" / "110_abo_period_billing.sql").read_text(encoding="utf-8")

    async def again():
        async with pg.transaction() as con:
            await con.execute(sql)
    c.portal.call(again)
    check(True, "the migration runs a second time")

    a_mail, b_mail, adm_mail = register(c, "alpha"), register(c, "beta"), register(c, "admin", onboard=False)
    o_mail = register(c, "owner", onboard=False)
    ex("update users set role = 'admin' where email = $1", adm_mail)
    ex("update users set is_email_verified = true where email = $1", o_mail)
    A, B, ADM = As(c, a_mail), As(c, b_mail), As(c, adm_mail)
    a_pro, b_pro = pro_of(a_mail), pro_of(b_mail)
    ex("update pro_profiles set plan = 'team', plan_status = 'active' where id = $1", a_pro)

    def customer(b, name):
        r = b.post("/api/customers", json={"name": name, "address": "Gasse 1", "postal_code": "1010", "city": "Wien"})
        assert r.status_code == 201, detail(r)
        return (r.json().get("customer") or r.json())["id"]
    cust = customer(A, "Hausverwaltung")

    print("\n── a monthly Wartungsvertrag ──")
    r = contract(A, cust, price_per_month=None)
    check(r.status_code == 422 and "Preis pro Monat" in detail(r), f"without a monthly price: 422 ({detail(r)})")
    check(q1("select count(*) as n from recurring_contracts where pro_id = $1", a_pro)["n"] == 0,
          "and no half-made contract stays")
    r = contract(A, cust)
    check(r.status_code == 201 and r.json()["billing"] == "monthly", f"created ({r.status_code} {detail(r)})")
    k = r.json()["id"]
    v = bill(A, k)
    check([d["start"] for d in v["due"]] == [iso(month(-2)), iso(month(-1))] and not v["periods"]
          and v["next"]["start"] == iso(THIS), f"two months due, this one running ({v['due']})")
    row = next(x for x in A.get("/api/recurring").json()["contracts"] if x["id"] == k)
    check(float(row["price_per_month"]) == 60, "the list carries the monthly price")

    r = drafts(A, k)
    check(r.status_code == 200 and r.json()["created"] == 2, f"the backlog becomes two drafts ({detail(r)})")
    check(drafts(A, k).json()["created"] == 0, "pressed again: nothing new")
    v = bill(A, k)
    check([p["state"] for p in v["periods"]] == ["draft", "draft"] and not v["due"], "both shown as drafts")
    newest, oldest = v["periods"]
    inv = A.get(f"/api/invoices/{newest['invoice_id']}").json()
    ln = lines(newest["invoice_id"])
    check(inv["status"] == "draft" and not inv.get("invoice_number") and str(inv["customer_id"]) == str(cust)
          and inv["service_date_start"] == iso(month(-1)) and inv["service_date_end"] == iso(THIS - DAY),
          "a draft for the customer with the month as service period")
    check(len(ln) == 1 and ln[0]["qty"] == 1 and ln[0]["unit"] == "Monat" and ln[0]["unit_price"] == 60
          and ln[0]["vat_rate"] == 20 and "Therme" in ln[0]["description"], f"its position ({dict(ln[0])})")
    check(q1("select count(*) as n from invoices where pro_id = $1 and status <> 'draft'", a_pro)["n"] == 0,
          "nothing was issued")

    print("\n── parallel runs ──")
    k2 = contract(A, cust, title="Parallel", billing="monthly", starts_on=iso(month(-6))).json()["id"]

    async def race():
        res = await asyncio.gather(*[billing.create_due("recurring", k2, {"role": "admin"}) for _ in range(6)])
        return sum(len(x) for x in res)
    made = c.portal.call(race)
    n = q1("select count(*) as n, count(distinct period_start) as d, count(invoice_id) as i "
           "from billing_periods where recurring_contract_id = $1", k2)
    inv_n = q1("select count(distinct l.invoice_id) as n from invoice_lines l join invoices i on i.id = l.invoice_id "
               "where i.pro_id = $1 and l.description like '%Parallel%'", a_pro)["n"]
    check(made == 6 and n["n"] == n["d"] == n["i"] == 6 and inv_n == 6,
          f"six runs at once over six months: six drafts ({made}, {dict(n)}, {inv_n})")

    async def twice():
        try:
            await pg.execute(
                "insert into billing_periods (pro_id, recurring_contract_id, period_start, period_end, "
                "service_start, service_end, amount_net) select pro_id, recurring_contract_id, period_start, "
                "period_end, service_start, service_end, 1 from billing_periods "
                "where recurring_contract_id = $1 limit 1", k2)
            return "inserted"
        except Exception as e:  # noqa: BLE001
            return type(e).__name__
    check(c.portal.call(twice) == "UniqueViolationError", "the database itself refuses a second row")

    print("\n── a deleted draft ──")
    r = A.delete(f"/api/invoices/{oldest['invoice_id']}")
    check(r.status_code == 204, "the pro deletes a draft")
    check(drafts(A, k).json()["created"] == 0, "it does not come back by the button")
    c.portal.call(billing.run_due)
    p = next(x for x in bill(A, k)["periods"] if x["id"] == oldest["id"])
    check(p["state"] == "deleted" and not p["invoice_id"], "nor by the night; the screen shows the gap")
    r = B.post(f"/api/recurring/{k}/billing/periods/{oldest['id']}/redraft")
    check(r.status_code == 404, "another business cannot ask for it")
    r = A.post(f"/api/recurring/{k}/billing/periods/{oldest['id']}/redraft")
    check(r.status_code == 201, f"asked for, it is drafted again ({detail(r)})")
    check(A.post(f"/api/recurring/{k}/billing/periods/{oldest['id']}/redraft").status_code == 409, "once")

    print("\n── issue, Storno, draft again ──")
    ex("update pro_profiles set vat_id = 'ATU12345678', bank_iban = 'AT611904300234573201' where id = $1", a_pro)
    again_id = next(x for x in bill(A, k)["periods"] if x["id"] == oldest["id"])["invoice_id"]
    r = A.post(f"/api/invoices/{again_id}/issue", json={})
    check(r.status_code == 200, f"the pro issues it ({detail(r)})")
    check(next(x for x in bill(A, k)["periods"] if x["id"] == oldest["id"])["state"] == "issued", "shown as issued")
    r = A.patch(f"/api/recurring/{k}", json={"starts_on": iso(month(-1))})
    check(r.status_code == 409 and "storn" in detail(r).lower(), f"the start cannot move past it ({detail(r)})")
    r = A.post(f"/api/invoices/{again_id}/storno", json={"reason": "falsch"})
    check(r.status_code == 201, f"cancelled ({detail(r)})")
    check(next(x for x in bill(A, k)["periods"] if x["id"] == oldest["id"])["state"] == "cancelled"
          and drafts(A, k).json()["created"] == 0, "shown as cancelled, not redrafted by itself")
    check(A.post(f"/api/recurring/{k}/billing/periods/{oldest['id']}/redraft").status_code == 201, "again on request")

    print("\n── price change, pause, end ──")
    r = A.patch(f"/api/recurring/{k}", json={"billing": "monthly", "price_per_month": 60, "title": "Therme neu"})
    check(r.status_code == 200 and len(bill(A, k)["terms"]) == 1, f"saved unchanged: no new entry ({detail(r)})")
    r = A.patch(f"/api/recurring/{k}", json={"price_per_month": 80})
    check(r.status_code == 422 and "ab wann" in detail(r), "a new price needs its first day")
    r = A.patch(f"/api/recurring/{k}", json={"price_per_month": 80, "billing_from": iso(month(-1) + 4 * DAY)})
    check(r.status_code == 409 and rules.day_de(THIS) in detail(r), f"not into a drafted month ({detail(r)})")
    r = A.patch(f"/api/recurring/{k}", json={"price_per_month": 80, "billing_from": iso(month(1))})
    check(r.status_code == 200, f"from next month ({detail(r)})")
    v = bill(A, k)
    check([float(t["price_month"]) for t in v["terms"]] == [60, 80] and v["terms"][1]["future"],
          "the old price stays in the history")
    r = A.patch(f"/api/recurring/{k}", json={"price_per_month": 70, "billing_from": iso(THIS)})
    check(r.status_code == 409, "a change before the one already noted: 409")
    tid = v["terms"][1]["id"]
    check(B.delete(f"/api/recurring/{k}/billing/terms/{tid}").status_code == 404
          and A.delete(f"/api/recurring/{k}/billing/terms/{v['terms'][0]['id']}").status_code == 409
          and A.delete(f"/api/recurring/{k}/billing/terms/{tid}").status_code == 200
          and len(bill(A, k)["terms"]) == 1, "only the coming change can be taken back, only by its business")
    r = A.patch(f"/api/recurring/{k}", json={"active": False})
    ts = bill(A, k)["terms"]
    check(r.status_code == 200 and ts[-1]["paused"] and ts[-1]["valid_from"] == iso(TODAY), "a pause is recorded")
    A.patch(f"/api/recurring/{k}", json={"active": True})
    check(not bill(A, k)["terms"][-1]["paused"], "and taken back the same day")

    k3 = contract(A, cust, title="Kurz", price_per_month=31, starts_on=iso(month(-3) + 9 * DAY),
                  ends_on=iso(month(-1) + 9 * DAY), billing="quarterly").json()["id"]
    drafts(A, k3)
    ps = bill(A, k3)["periods"]
    want = rules.segments([rules.Term(month(-3) + 9 * DAY, "quarterly", Decimal("31"))], month(-3), month(-1) + 9 * DAY)
    total = q1("select sum(l.qty * l.unit_price) as s from invoice_lines l join billing_periods b "
               "on b.invoice_id = l.invoice_id where b.recurring_contract_id = $1", k3)["s"]
    check(total == sum(s.amount for s in want) and max(p["service_end"] for p in ps) == iso(month(-1) + 9 * DAY)
          and not bill(A, k3)["due"] and bill(A, k3)["next"] is None,
          f"started and ended inside a month: billed by the day, to the last day ({total})")
    r = A.patch(f"/api/recurring/{k3}", json={"ends_on": None})
    check(r.status_code == 409, f"an end that cut a drafted period short cannot move ({detail(r)})")

    print("\n── no visit is billed twice ──")
    r = contract(A, cust, title="Einzeln", billing="per_visit", price_per_month=None, price_per_visit=90,
                 starts_on=iso(TODAY))
    k4 = r.json()["id"]
    job = A.get(f"/api/recurring/{k4}/visits").json()["visits"][0]
    check(job["by_period"] is False, "a per-visit contract's visits are billed one by one")
    A.patch(f"/api/jobs/{job['id']}/status", json={"status": "in_progress"})
    r = A.post(f"/api/jobs/{job['id']}/complete")
    check(r.status_code == 201 and r.json()["invoice"], f"done: its own draft ({detail(r)[:120]})")
    r = A.patch(f"/api/recurring/{k4}", json={"billing": "monthly", "price_per_month": 50, "billing_from": iso(TODAY)})
    check(r.status_code == 409 and "zweimal" in detail(r), f"the same day by month too: refused ({detail(r)})")
    r = A.patch(f"/api/recurring/{k4}", json={"billing": "monthly", "price_per_month": 50,
                                              "billing_from": iso(TODAY + DAY)})
    vis = A.get(f"/api/recurring/{k4}/visits").json()["visits"]
    check(r.status_code == 200 and [x["by_period"] for x in vis][:2] == [False, True],
          f"from the day after: that visit stays its own, later ones go by month ({detail(r)[:120]})")
    before = A.get("/api/jobs/counts").json()["awaiting_invoice"]
    A.patch(f"/api/jobs/{vis[1]['id']}/status", json={"status": "in_progress"})
    r = A.post(f"/api/jobs/{vis[1]['id']}/complete")
    check(r.json()["invoice"] is None and "monatlich" in r.json()["invoice_error"], f"done: no draft ({detail(r)})")
    check(A.get("/api/jobs/counts").json()["awaiting_invoice"] == before, "and it does not wait for an invoice")
    r = A.post(f"/api/jobs/{vis[1]['id']}/draft-invoice")
    check(r.status_code == 201 and not r.json().get("lines"), "a draft made by hand carries no contract price")

    print("\n── a contract saved monthly before 110 ──")
    old = q1("insert into recurring_contracts (pro_id, customer_id, title, cadence, billing, starts_on) "
             "values ($1, $2, 'Alt', 'monthly', 'monthly', $3) returning id::text as id", a_pro, cust, month(-8))["id"]
    c.portal.call(billing.run_due)
    v = bill(A, old)
    check(not v["periods"] and not v["due"] and not v["terms"], "nothing is billed without a monthly price")
    check(A.patch(f"/api/recurring/{old}", json={"billing": "monthly", "title": "Alt 2"}).status_code == 200,
          "and it can be saved unchanged")
    r = A.patch(f"/api/recurring/{old}", json={"billing": "monthly", "price_per_month": 40, "billing_from": iso(THIS)})
    v = bill(A, old)
    check(r.status_code == 200 and not v["due"] and v["next"]["start"] == iso(THIS),
          f"with a price it starts where the pro says, no backlog ({detail(r)[:120]})")
    r = A.patch(f"/api/recurring/{old}", json={"price_per_month": 41, "billing_from": "2001-01-01"})
    check(r.status_code in (409, 422), "a slip in the year is refused")

    print("\n── a closed bookkeeping month ──")
    k5 = contract(A, cust, title="Gesperrt", starts_on=iso(month(-1))).json()["id"]
    r = A.post("/api/tax/period-locks", json={"kind": "month", "year": month(-1).year,
                                                "number": month(-1).month})
    check(r.status_code == 201, f"last month closed ({detail(r)})")
    check(bill(A, k5)["due"][0]["locked"], "the screen says the service lies in a closed month")
    r = drafts(A, k5)
    check(r.status_code == 200 and r.json()["created"] == 1, f"the draft can still be made ({detail(r)})")
    iid = bill(A, k5)["periods"][0]["invoice_id"]
    r = A.post(f"/api/invoices/{iid}/issue", json={})
    check(r.status_code == 200 and str(r.json()["issue_date"])[:10] >= iso(THIS),
          f"and issued into the open month ({detail(r)[:120]})")

    print("\n── Kleinunternehmer and the plan's limit ──")
    ex("update pro_profiles set is_kleinunternehmer = true where id = $1", b_pro)
    b_cust = customer(B, "Kundin")
    kb = contract(B, b_cust, starts_on=iso(month(-12))).json()["id"]
    c.portal.call(billing.run_due)
    v = bill(B, kb)
    check(len(v["periods"]) == 10 and len(v["due"]) == 2 and v["small_business"],
          f"the trial's ten invoices, the rest stays due ({len(v['periods'])}, {len(v['due'])})")
    ln = lines(v["periods"][0]["invoice_id"])[0]
    inv = B.get(f"/api/invoices/{v['periods'][0]['invoice_id']}").json()
    check(ln["vat_rate"] == 0 and ln["treatment"] == "kleinunternehmer" and inv["legal_notes"],
          "no VAT and the exemption note")
    check(drafts(B, kb).status_code == 402, "the button answers with the plan")
    ex("update pro_profiles set plan = 'solo', plan_status = 'active' where id = $1", b_pro)
    check(drafts(B, kb).json()["created"] == 2, "with a plan the rest follows")
    ex("update pro_profiles set plan_status = 'ended', plan_ended_at = now() where id = $1", b_pro)
    check(drafts(B, kb).status_code == 402, "read-only: refused")
    ex("update pro_profiles set plan = 'explorer', plan_status = 'trial', plan_ended_at = null where id = $1", b_pro)

    print("\n── isolation ──")
    for r in (B.get(f"/api/recurring/{k}/billing"), B.post(f"/api/recurring/{k}/billing/drafts"),
              B.patch(f"/api/recurring/{k}", json={"price_per_month": 1, "billing_from": iso(month(2))})):
        check(r.status_code == 404, f"another business's contract: 404 ({r.request.method} {r.request.url.path[:40]})")

    # ── the Abo ────────────────────────────────────────────────────────
    print("\n── the Abo: record and access ──")
    url = f"/api/admin/plans/{b_pro}/abo"
    check(A.get("/api/plan/abo").json() == {"abo": None}, "no Abo: nothing to show")
    for r in (A.get(url), A.post(url, json={}), A.post(url + "/cancel", json={}), A.delete(url + "/cancel")):
        check(r.status_code == 403, f"a business cannot reach the admin's Abo ({r.request.method})")
    r = ADM.get(url).json()
    check(r["abo"] is None and r["issuer"]["missing"][0]["code"] == "profile",
          "the owner's account has no business profile: said, not failed")
    body = {"plan": "team", "price_month": 49.5, "billing": "monthly", "starts_on": iso(month(-2) + 14 * DAY),
            "billing_from": iso(month(-2) + 14 * DAY), "min_term_months": 12, "notice_months": 1}
    check(ADM.post(url, json={k_: v_ for k_, v_ in body.items() if k_ != "price_month"}).status_code == 422,
          "the price has to be typed")
    r = ADM.post(url, json=body)
    check(r.status_code == 201, f"recorded ({detail(r)})")
    s = r.json()["abo"]
    check(plan_state(b_pro) == ("team", "active") and s["state"] == "running", "it covers today: the plan is active")
    check(s["min_term_end"] == iso(rules.contract_month_end(month(-2) + 14 * DAY, 12))
          and s["earliest_end"] == s["min_term_end"], f"earliest end = end of the minimum term ({s['earliest_end']})")
    check(ADM.post(url, json=body).status_code == 409, "a second one beside it: 409")
    check(ADM.post(url + "/drafts").status_code == 409, "no profile: no draft, with the reason")
    c.portal.call(billing.run_due)
    check(q1("select count(*) as n from billing_periods where abo_id is not null")["n"] == 0, "nor at night")

    mine = B.get("/api/plan/abo").json()["abo"]
    check(mine["current"]["price_month"] == 49.5 and mine["current"]["plan"] == "team"
          and "invoices" not in mine and "id" not in mine, "the business sees its Abo, not the owner's billing")
    check(A.get("/api/plan/abo").json()["abo"] is None, "and only its own")
    lst = {x["pro_id"]: x for x in ADM.get("/api/admin/plans").json()["businesses"]}
    check(lst[b_pro]["abo"]["price_month"] == 49.5 and lst[a_pro]["abo"] is None, "the admin's list shows it")

    print("\n── the owner's own invoices ──")
    do_onboard(c, o_mail, "owner")
    o_pro = pro_of(o_mail)
    O = As(c, o_mail)
    ex("update pro_profiles set is_kleinunternehmer = true, tax_number = null, bank_iban = null where id = $1", o_pro)
    r = ADM.get(url).json()
    check({m["code"] for m in r["issuer"]["missing"]} == {"supplier_tax_id", "supplier_bank"}
          and r["issuer"]["small_business"], f"what the profile lacks is listed ({r['issuer']})")
    check(B.get("/api/plan/abo").json()["abo"]["small_business"] is True
          and B.get("/api/plan/catalog").json()["small_business"] is True, "no VAT is promised on the plan page")
    r = ADM.post(url + "/drafts")
    check(r.status_code == 200 and r.json()["created"] == 2, f"two months drafted ({detail(r)})")
    ps = r.json()["abo"]["invoices"]["periods"]
    ln = lines(ps[0]["invoice_id"])[0]
    inv = q1("select pro_id::text as pro, status, customer_id from invoices where id = $1", ps[0]["invoice_id"])
    cu = q1("select type::text as type, company_name, pro_id::text as pro from customers where id = $1", inv["customer_id"])
    check(inv["pro"] == o_pro and inv["status"] == "draft" and cu["type"] == "business"
          and cu["company_name"] == "Betrieb beta" and cu["pro"] == o_pro, "in the owner's account, to the business")
    check(ln["treatment"] == "kleinunternehmer" and ln["vat_rate"] == 0 and ln["unit_price"] == Decimal("49.5")
          and ln["kind"] == "other", f"no VAT, from the profile's own flag ({dict(ln)})")
    first = lines(ps[1]["invoice_id"])[0]
    check("anteilig" in first["description"], f"the first month by the day ({first['description']})")
    check(O.get(f"/api/invoices/{ps[0]['invoice_id']}").json()["legal_notes"], "with the exemption note")
    ex("update pro_profiles set is_kleinunternehmer = false where id = $1", o_pro)
    O.get(f"/api/invoices/{ps[0]['invoice_id']}")
    check(lines(ps[0]["invoice_id"])[0]["vat_rate"] == 20, "the flag switched off: the draft follows the profile")
    ex("update pro_profiles set is_kleinunternehmer = true where id = $1", o_pro)
    check(q1("select count(distinct customer_id) as n from invoices where pro_id = $1", o_pro)["n"] == 1,
          "one customer for all of them")
    r = B.get(f"/api/invoices/{ps[0]['invoice_id']}")
    check(r.status_code == 404, "the business cannot open the owner's draft")
    check(ADM.post(f"/api/admin/plans/{o_pro}/abo", json=body).status_code == 409, "no Abo with oneself")

    print("\n── plan and price change, cancellation, end ──")
    new = {"plan": "solo", "price_month": 29, "billing": "quarterly"}
    r = ADM.post(url + "/terms", json={**new, "valid_from": iso(month(-1))})
    check(r.status_code == 409, "not into a drafted month")
    r = ADM.post(url + "/terms", json={**new, "valid_from": iso(month(1))})
    s = r.json()["abo"]
    check(r.status_code == 201 and len(s["terms"]) == 2 and s["current"]["plan"] == "team"
          and plan_state(b_pro)[0] == "team", "a coming change is noted; today's plan stays")
    r = ADM.delete(f"{url}/terms/{s['terms'][1]['id']}")
    check(r.status_code == 200 and len(r.json()["abo"]["terms"]) == 1, "and can be taken back")
    r = ADM.post(url + "/terms", json={**new, "valid_from": iso(TODAY)})
    check(r.status_code == 201 and plan_state(b_pro) == ("solo", "active"), f"from today: switched ({detail(r)[:80]})")
    r = ADM.post(f"/api/admin/plans/{b_pro}/activate", json={"plan": "team"})
    check(r.status_code == 409, "the plan desk does not contradict a running Abo")
    check([t["price_month"] for t in B.get("/api/plan/abo").json()["abo"]["terms"]] == [49.5, 29],
          "the business sees the history")
    r = ADM.patch(url, json={"min_term_months": None, "notice_months": None})
    s = r.json()["abo"]
    check(r.status_code == 200 and s["min_term_end"] is None and s["earliest_end"] is None,
          "no minimum, notice open: no end is made up")
    ADM.patch(url, json={"notice_months": 1, "min_term_months": 12})
    s = ADM.get(url).json()["abo"]
    can = {"cancelled_on": iso(TODAY), "ends_on": iso(TODAY + 3 * DAY)}
    r = ADM.post(url + "/cancel", json=can)
    check(r.status_code == 422 and "Regulär" in detail(r), f"earlier than agreed: asked first ({detail(r)})")
    r = ADM.post(url + "/cancel", json={**can, "ends_on": s["earliest_end"]})
    check(r.status_code == 200 and r.json()["abo"]["state"] == "cancelled" and plan_state(b_pro)[1] == "active",
          "cancelled for its regular end: access goes on until then")
    check(ADM.delete(url + "/cancel").json()["abo"]["state"] == "running", "taken back")
    r = ADM.post(url + "/cancel", json={**can, "ends_on": iso(THIS - 5 * DAY), "early": True})
    check(r.status_code == 409, "an end inside a drafted month: 409")
    # The unpaid, overdue invoice of the Abo changes nothing.
    ex("update pro_profiles set tax_number = '12 345/6789', bank_iban = 'AT611904300234573201' where id = $1", o_pro)
    r = O.post(f"/api/invoices/{ps[1]['invoice_id']}/issue", json={})
    check(r.status_code == 200, f"the owner issues one ({detail(r)[:120]})")
    c.portal.call(abo.sync_all)
    check(plan_state(b_pro) == ("solo", "active"), "an unpaid Abo invoice does not cut anyone off")

    r = ADM.post(url + "/cancel", json={**can, "early": True})
    ex("update abo_subscriptions set ends_on = $2 where pro_id = $1", b_pro, TODAY - DAY)
    check(plan_state(b_pro)[1] == "active", "the day after the end, before the night")
    rep = c.portal.call(cron_jobs.run_job, "period_billing")
    check(rep["ok"] and rep["result"]["abo_ended"] == 1 and plan_state(b_pro)[1] == "ended",
          f"the nightly job ends the plan ({rep})")
    check(B.get("/api/plan/abo").json()["abo"]["state"] == "ended", "the business still sees the ended Abo")
    last = q1("select max(service_end) as e from billing_periods where abo_id is not null")["e"]
    check(last <= TODAY - DAY, "and nothing is billed past the end")
    ev = [e["action"] for e in ADM.get(f"/api/admin/plans/{b_pro}/events").json()["events"]]
    check({"abo_create", "abo_term", "abo_term_removed", "abo_change", "abo_cancel", "abo_uncancel", "end"} <= set(ev),
          "every step is in the plan's log")

    r = ADM.post(url, json={**body, "starts_on": iso(TODAY), "billing_from": None})
    check(r.status_code == 201 and plan_state(b_pro) == ("team", "active"), f"a new Abo afterwards ({detail(r)[:100]})")
    check(len(r.json()["abo"]["earlier"]) == 1, "and the earlier one stays on record")
    check(ADM.get(url).json()["abo"]["invoices"]["blocked"] == "not_billed", "one that is invoiced elsewhere")
    r = ADM.post(f"/api/admin/plans/{b_pro}/end")
    check(r.status_code == 200 and r.json()["abo_ended"] and plan_state(b_pro)[1] == "ended", "\"Beenden\" ends both")
    c.portal.call(abo.sync_all)
    check(plan_state(b_pro)[1] == "ended", "and the night does not switch it on again")
    r = ADM.post(f"/api/admin/plans/{a_pro}/abo", json={**body, "starts_on": iso(month(1)), "billing_from": None})
    check(r.status_code == 201 and r.json()["abo"]["state"] == "planned" and plan_state(a_pro) == ("team", "active"),
          "one that starts next month changes nothing today")
    check(q1("select count(*) as n from admin_audit where action = 'abo.create'")["n"] >= 3, "the audit has it")

    print("\n── export and erasure ──")
    me = q1("select id::text as id, email::text as email, role from users where email = $1", b_mail)
    d = c.portal.call(privacy.export, {**me, "_id": me["id"]})
    d = d.get("data", d)
    check(len(d.get("abo") or []) == 2 and d.get("billing_terms") and d.get("billing_periods")
          and "customer_id" not in d["abo"][0], f"the export holds Abo, history and periods ({len(d.get("abo") or [])})")
    check(not any(str(x.get("abo_id")) in {str(y["id"]) for y in d["abo"]} for x in d["billing_periods"]),
          "but not the owner's side of the billing")
    a_uid = q1("select id::text as id from users where email = $1", a_mail)["id"]
    ex("update users set deletion_requested_at = now(), deletion_scheduled_for = now() - interval '1 day' "
       "where id = $1::uuid", a_uid)
    res = c.portal.call(privacy.purge_due)
    check(not res.get("failed") and not res.get("postponed"), f"the account is erased ({res})")
    left = q1("select count(*) filter (where end_applied_at is null) as open from abo_subscriptions "
              "where pro_id = $1", a_pro)
    check(left["open"] == 0 and q1("select count(*) as n from recurring_contracts where pro_id = $1", a_pro)["n"] == 0,
          "its Abo is closed, its contracts are gone")
    r = c.portal.call(cron_jobs.run_job, "period_billing")
    check(r["ok"] and r["result"]["period_failed"] == 0, f"the next night runs clean ({r['result']})")

    # ── the review's findings, on a fixed day ──────────────────────────
    real_today, now = local_time.today, [date(2027, 1, 20)]
    local_time.today = lambda *_a, **_k: now[0]
    g_mail, d_mail, e_mail = register(c, "gamma"), register(c, "delta"), register(c, "epsilon")
    G, D = As(c, g_mail), As(c, d_mail)
    g_pro, d_pro, e_pro = pro_of(g_mail), pro_of(d_mail), pro_of(e_mail)
    for x in (g_pro, d_pro, e_pro):
        ex("update pro_profiles set plan = 'team', plan_status = 'active', vat_id = 'ATU12345678', "
           "bank_iban = 'AT611904300234573201' where id = $1", x)
    g_cust, d_cust = customer(G, "Hausverwaltung"), customer(D, "Kanzlei")

    def made(**over):
        r = contract(G, g_cust, **{"price_per_month": 310, **over})
        assert r.status_code == 201, detail(r)
        return r.json()["id"]

    def patch(k, **b):
        return G.patch(f"/api/recurring/{k}", json=b)

    def night():
        return c.portal.call(billing.run_due)

    def spans(k, key="periods"):
        return [(p["service_start"], p["service_end"], p["amount"], *([p["state"]] if key == "periods" else []))
                for p in bill(G, k)[key]]

    def terms(k):
        return [(t["valid_from"], t["billing"], t["price_month"], t["paused"]) for t in bill(G, k)["terms"]]

    def drop(k, i=0):
        G.delete(f"/api/invoices/{bill(G, k)['periods'][i]['invoice_id']}")
        return bill(G, k)["periods"][i]

    print("\n── 1 · an earlier start takes the first price along ──")
    k = made(title="R1", starts_on="2027-02-01")
    r = patch(k, starts_on="2026-12-01")
    check(r.status_code == 200 and terms(k) == [("2026-12-01", "monthly", 310, False)]
          and spans(k, "due") == [("2026-12-01", "2026-12-31", 310)], f"December is due now ({detail(r)[:80]})")
    check(patch(k, starts_on="2027-02-01").status_code == 200 and not spans(k, "due"), "and back again")
    check(patch(k, starts_on="2001-01-01").status_code == 422, "a slip in the year is refused, nothing moves")
    k = made(title="R1b", starts_on="2026-12-15")
    night()
    r = patch(k, starts_on="2026-12-01")
    check(r.status_code == 409 and "Entwurf löschen" in detail(r)
          and terms(k)[0][0] == "2026-12-15", f"not before a first month already billed in part ({detail(r)})")
    check(patch(k, starts_on="2026-11-30").status_code == 409, "nor over it")
    drop(k)
    r = patch(k, starts_on="2026-12-01")
    note = bill(G, k)["periods"][0]["redraft"]
    check(r.status_code == 200 and note["changed"] and note["amount"] == 310,
          "with its draft deleted it can, and the row says what a new one bills")
    k = made(title="R1c", starts_on="2026-12-01")
    night()
    r = patch(k, starts_on="2026-11-10")
    check(r.status_code == 200 and spans(k, "due") == [("2026-11-10", "2026-11-30", 217)],
          "before a month billed in full it can: only the added days are due")
    k = made(title="R1d", starts_on="2026-10-01", billing_from="2027-01-01")
    check(patch(k, starts_on="2026-09-01").status_code == 200 and not spans(k, "due"),
          "months agreed as not billed stay so")

    print("\n── 2 · a noted price from another day ──")
    k = made(title="R2", starts_on="2027-01-01")
    patch(k, price_per_month=400, billing_from="2027-04-01")
    r = patch(k, price_per_month=400, billing_from="2027-02-01")
    check(r.status_code == 200 and [t[0] for t in terms(k)] == ["2027-01-01", "2027-02-01"]
          and terms(k)[1][2] == 400, f"brought forward ({terms(k)})")
    r = patch(k, price_per_month=400, billing_from="2027-05-01")
    check(r.status_code == 200 and [t[0] for t in terms(k)] == ["2027-01-01", "2027-05-01"], "or put off")
    r = patch(k, billing="monthly", price_per_month=400)
    check(r.status_code == 200 and len(terms(k)) == 2, "the form saved without a day changes nothing")
    now[0] = date(2027, 6, 10)
    r = patch(k, price_per_month=400, billing_from="2027-04-01")
    check(r.status_code == 409 and "01.05.2027" in detail(r), f"once in force it cannot move back ({detail(r)})")
    check(patch(k, price_per_month=400, billing_from="2027-08-01").status_code == 200 and len(terms(k)) == 2,
          "and what holds already needs no new entry")
    now[0] = date(2027, 1, 20)

    print("\n── 3 · inactive days are never billed ──")
    k = made(title="R3", starts_on="2026-10-01", ends_on="2026-11-30")
    night()
    check(patch(k, active=False).status_code == 200, "set inactive after its end")
    now[0] = date(2027, 2, 3)
    r = patch(k, ends_on=None)
    night()
    check(r.status_code == 200 and len(spans(k)) == 2 and not spans(k, "due") and bill(G, k)["next"] is None,
          f"the end cleared: still nothing for the days since ({detail(r)[:60]}, {spans(k)})")
    now[0] = date(2027, 2, 15)
    patch(k, active=True)
    now[0] = date(2027, 3, 1)
    check(spans(k, "due") == [("2027-02-15", "2027-02-28", 155)], "running again: from that day")
    now[0] = date(2027, 1, 20)
    k = made(title="R3b", starts_on="2026-10-01", ends_on="2026-11-30")
    night()
    patch(k, active=False, ends_on=None)
    check(not spans(k, "due") and bill(G, k)["next"] is None, "both in one step: the same")
    k = made(title="R3c", starts_on="2026-10-01", ends_on="2026-11-30")
    night()
    patch(k, active=False)
    patch(k, active=True)
    patch(k, ends_on=None)
    check(spans(k, "due") == [] and bill(G, k)["next"]["service_start"] == "2027-01-20",
          "resumed before it was reopened: from the day it was resumed")

    print("\n── 4 · no draft for days that are not over ──")
    k = made(title="R4", starts_on="2027-01-01", ends_on="2027-01-10")
    night()
    pid = drop(k)["id"]
    patch(k, ends_on=None)
    again = f"/api/recurring/{k}/billing/periods/{pid}/redraft"
    r = G.post(again)
    check(r.status_code == 409 and "01.02.2027" in detail(r), f"refused, with the day it can ({detail(r)})")
    check(bill(G, k)["periods"][0]["redraft"]["ready_on"] == "2027-02-01", "the row says so too")
    check(patch(k, active=False).status_code == 200, "a pause meanwhile")
    now[0] = date(2027, 2, 1)
    r = G.post(again)
    check(r.status_code == 201 and spans(k)[0][:3] == ("2027-01-01", "2027-01-19", 190),
          f"the draft leaves the paused days out ({spans(k)})")
    now[0] = date(2027, 1, 20)
    k = made(title="R4b", starts_on="2027-01-01")
    iid = c.portal.call(billing.invoices.create_draft, g_pro)["id"]
    ex("insert into billing_periods (pro_id, recurring_contract_id, period_start, period_end, service_start, "
       "service_end, amount_net, invoice_id) values ($1, $2, '2027-01-01', '2027-01-31', '2027-01-01', "
       "'2027-01-31', 310, $3)", g_pro, k, iid)
    r = patch(k, active=False)
    check(r.status_code == 409 and "Entwurf löschen" in detail(r)
          and G.get(f"/api/recurring/{k}").json()["active"], f"a pause under a live draft is not silent ({detail(r)})")

    print("\n── 5 · taking a noted change back bills no visit twice ──")
    k = made(title="R5", starts_on="2027-01-22", price_per_visit=90)
    patch(k, billing="per_visit", billing_from="2027-02-01")
    job = next(x for x in G.get(f"/api/recurring/{k}/visits").json()["visits"] if x["visit_date"] == "2027-02-22")
    G.patch(f"/api/jobs/{job['id']}/status", json={"status": "in_progress"})
    check(G.post(f"/api/jobs/{job['id']}/complete").json()["invoice"] is not None, "a February visit has its invoice")
    tid = bill(G, k)["terms"][1]["id"]
    r = G.delete(f"/api/recurring/{k}/billing/terms/{tid}")
    check(r.status_code == 409 and "22.02.2027" in detail(r) and "zweimal" in detail(r) and len(terms(k)) == 2,
          f"back to monthly over it: refused ({detail(r)})")
    r = patch(k, billing="monthly", price_per_month=310, billing_from="2027-02-01")
    check(r.status_code == 409 and "22.02.2027" in detail(r), "nor by a new agreement")

    print("\n── 6 · a cut period whose contract went on ──")
    k = made(title="R6", billing="quarterly", starts_on="2026-10-01", ends_on="2026-10-10")
    night()
    row = drop(k)
    check(row["redraft"]["changed"] is False and row["redraft"]["amount"] == 100, "unchanged: nothing to add")
    patch(k, ends_on=None)
    row = bill(G, k)["periods"][0]
    check(row["amount"] == 100 and row["redraft"] == {
        "service_start": "2026-10-01", "service_end": "2026-12-31", "amount": 930.0, "changed": True,
        "ready_on": None}, f"the row shows what a new draft bills now ({row['redraft']})")
    r = G.post(f"/api/recurring/{k}/billing/periods/{row['id']}/redraft")
    check(r.status_code == 201 and r.json()["amount"] == 930 and spans(k)[0][:3] == ("2026-10-01", "2026-12-31", 930)
          and bill(G, k)["periods"][0]["redraft"] is None, "and it bills just that")
    G.post(f"/api/invoices/{r.json()['invoice_id']}/issue", json={})
    G.post(f"/api/invoices/{r.json()['invoice_id']}/storno", json={"reason": "falsch"})
    row = bill(G, k)["periods"][0]
    check(row["state"] == "cancelled" and row["redraft"]["amount"] == 930, "after a Storno as well")

    print("\n── 7 · no agreement in the year 9999 ──")
    k = made(title="R7", starts_on="2026-12-01")
    r = patch(k, price_per_month=400, billing_from="9999-12-01")
    check(r.status_code == 422 and "24 Monate" in detail(r) and len(terms(k)) == 1, f"refused ({detail(r)})")
    check(contract(G, g_cust, starts_on="9999-12-01").status_code == 422, "nor a contract that starts there")
    aurl = f"/api/admin/plans/{d_pro}/abo"
    abody = {"plan": "team", "price_month": 50, "billing": "monthly", "starts_on": "2026-12-01",
             "billing_from": "2026-12-01", "notice_months": 1}
    check(ADM.post(aurl, json={**abody, "starts_on": "9999-12-01"}).status_code == 422
          and ADM.post(aurl, json={**abody, "billing_from": "9999-12-01"}).status_code == 422,
          "an Abo neither")
    check(ADM.post(aurl, json=abody).status_code == 201, "a normal one is recorded")
    check(ADM.post(aurl + "/terms", json={"plan": "solo", "price_month": 1, "billing": "monthly",
                                          "valid_from": "9999-12-01"}).status_code == 422
          and ADM.patch(aurl, json={"billing_from": "9999-12-01"}).status_code == 422
          and ADM.post(aurl + "/cancel", json={"cancelled_on": "9999-12-01",
                                               "ends_on": "9999-12-31"}).status_code == 422,
          "nor a change or cancellation of it")
    ex("insert into billing_terms (recurring_contract_id, valid_from, billing, price_month) "
       "values ($1, '9999-12-01', 'monthly', 1)", k)
    r = G.get(f"/api/recurring/{k}/billing")
    check(r.status_code == 200 and len(r.json()["due"]) == 1, "a stray row in the table does not break the page")
    rep = night()
    check(rep["period_failed"] == 0 and spans(k)[0][:3] == ("2026-12-01", "2026-12-31", 310), f"nor the night ({rep})")

    print("\n── 8 · the invoicing account needs a confirmed address ──")
    ex("update users set is_email_verified = false where email = $1", o_mail)
    r = ADM.get(aurl).json()
    check(c.portal.call(abo.issuer_id) is None and not c.portal.call(abo.issuer_small_business)
          and r["issuer"]["missing"][0]["code"] == "profile" and "bestätigt" in r["issuer"]["missing"][0]["de"]
          and r["issuer"]["name"] is None and ADM.post(aurl + "/drafts").status_code == 409,
          f"unconfirmed: it invoices nothing, and the screen says why ({r['issuer']})")
    check(ADM.post(f"/api/admin/plans/{o_pro}/abo", json=abody).status_code == 409, "still no Abo with oneself")
    ex("update users set is_email_verified = true where email = $1", o_mail)
    check(c.portal.call(abo.issuer_id) == o_pro, "confirmed: it does")

    print("\n── 9 · a typed UID alone finds no customer ──")
    O.post("/api/customers", json={"type": "business", "name": "Fremd", "company_name": "Fremde GmbH",
                                   "vat_id": "ATU99999999", "email": "office@fremd.example.com",
                                   "address": "Gasse 9", "postal_code": "1010", "city": "Wien"})
    own_mail = O.post("/api/customers", json={
        "type": "business", "name": "Epsilon", "company_name": "Epsilon alt", "vat_id": "ATU 88888888",
        "email": e_mail.upper(), "address": "Gasse 8", "postal_code": "1010", "city": "Wien"}).json()
    own_mail = (own_mail.get("customer") or own_mail)["id"]
    ex("update pro_profiles set vat_id = 'ATU 99999999' where id = $1", d_pro)
    ex("update users set is_email_verified = true where email = any($1::text[])", [d_mail, e_mail])

    def abo_customer(pro):
        return q1("select c.id::text as id, c.company_name from abo_subscriptions a "
                  "join customers c on c.id = a.customer_id where a.pro_id = $1", pro)
    # The night above drafted December: without its customer link, a month on.
    ex("update abo_subscriptions set customer_id = null where pro_id = $1", d_pro)
    now[0] = date(2027, 2, 1)
    r = ADM.post(aurl + "/drafts")
    check(r.json()["created"] == 1 and abo_customer(d_pro)["company_name"] == "Betrieb delta",
          f"another company's UID: a new customer from the profile ({dict(abo_customer(d_pro))})")
    ex("update pro_profiles set vat_id = 'ATU88888888' where id = $1", e_pro)
    eurl = f"/api/admin/plans/{e_pro}/abo"
    ADM.post(eurl, json=abody)
    ADM.post(eurl + "/drafts")
    check(abo_customer(e_pro)["id"] == own_mail, "UID and the confirmed login address: the stored customer")
    now[0] = date(2027, 1, 20)

    print("\n── 10 · a run cut off has told what it made ──")
    k = made(title="R10", starts_on="2026-10-01")
    r = contract(D, d_cust, title="R10", starts_on="2026-10-01")
    ex("delete from notifications where kind = 'period_drafts'")
    whole, left = billing.create_next, [4]

    async def cut(*a, **kw):
        one = await whole(*a, **kw)
        left[0] -= bool(one)
        if left[0] == 0:
            raise asyncio.CancelledError
        return one

    async def cut_run():
        try:
            await billing.run_due()
        except asyncio.CancelledError:
            return "cut"

    def notes():
        return sorted(x["title"] for x in q(
            "select n.title from notifications n join pro_profiles p on p.user_id = n.user_id "
            "where n.kind = 'period_drafts' and p.id = any($1::uuid[])", [g_pro, d_pro]))
    billing.create_next = cut
    try:
        check(c.portal.call(cut_run) == "cut", "the time runs out after four drafts")
    finally:
        billing.create_next = whole
    check(notes() == ["1 neuer Rechnungsentwurf", "3 neue Rechnungsentwürfe"],
          f"each business has one message with its count ({notes()})")
    rep = night()
    check(rep["period_drafts"] == 2 and len(notes()) == 3, f"the next night goes on ({rep}, {notes()})")
    night()
    check(len(notes()) == 3, "and with nothing new says nothing")
    local_time.today = real_today

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
