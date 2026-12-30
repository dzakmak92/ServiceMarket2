"""Wave D (E24, E25) against a real database.

084   recurring_contracts takes `yearly` and `every_n_months` (with
      interval_months), keeps every cadence it took before, and can be applied
      twice.
E25   An accepted Thermenwartung offers a yearly Wartungsvertrag
      (GET /recurring/suggest); creating it from the suggestion writes the
      visits. A quote that is not accepted yet offers nothing.
E24   A ticked optional position goes on the quote as "Auf Wunsch": stored
      optional and unselected, outside the quote's net total.

Needs a scratch database (the PGlite snapshot) and skips without one:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_recurring_offer_db.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the recurring-offer test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "recurring-offer-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

import asyncpg  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

MIGRATION = ROOT / "db" / "migrations" / "084_recurring_yearly_cadence.sql"
# Onboarding with every catalogue trade: the trade lock (migration 091)
# would otherwise give a new test business no catalogue at all.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning", "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry", "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def sql(query: str, *args):
    """A statement on its own connection, outside the app's pool."""
    async def run():
        con = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
        try:
            if not args and ";" in query.strip().rstrip(";"):
                await con.execute(query)  # a whole migration file
                return []
            return await con.fetch(query, *args)
        finally:
            try:
                await asyncio.wait_for(con.close(), 3)
            except Exception:
                pass
    return asyncio.run(run())


def refused(query: str, *args) -> bool:
    try:
        sql(query, *args)
    except asyncpg.exceptions.CheckViolationError:
        return True
    return False


def migration() -> None:
    print("── 084: the cadence migration ──")
    text = MIGRATION.read_text()
    sql(text)
    sql(text)
    cols = {r["column_name"] for r in sql(
        "select column_name from information_schema.columns "
        "where table_name = 'recurring_contracts'")}
    check("interval_months" in cols, "interval_months exists after two runs")
    cons = sql("select conname, convalidated, pg_get_constraintdef(oid) as d "
               "from pg_constraint where conrelid = 'recurring_contracts'::regclass "
               "and contype = 'c'")
    cadence = [r for r in cons if "cadence" in r["d"]]
    names = sorted(r["conname"] for r in cadence)
    check(names == ["recurring_contracts_cadence_ck", "recurring_contracts_interval_ck"],
          f"one cadence check and one interval check, no leftovers: {names}")
    check(all(r["convalidated"] for r in cadence), "both validated")

    uid = sql("insert into users (email, password_hash, name, role, onboarding_complete) "
              "values ($1, 'x', 'Cadence', 'tradesperson', true) returning id",
              f"cad-{uuid.uuid4().hex[:10]}@example.com")[0]["id"]
    pro = sql("insert into pro_profiles (user_id, business_name) values ($1, 'Cadence') "
              "returning id", uid)[0]["id"]
    cust = sql("insert into customers (pro_id, name) values ($1, 'Frau Takt') returning id",
               pro)[0]["id"]
    ins = ("insert into recurring_contracts (pro_id, customer_id, title, cadence, "
           "interval_months, starts_on) values ($1, $2, 'T', $3, $4, current_date) returning id")
    for c in ("weekly", "fortnightly", "monthly", "quarterly", "seasonal", "on_demand", "yearly"):
        check(not refused(ins, pro, cust, c, None), f"{c} is accepted")
    check(not refused(ins, pro, cust, "every_n_months", 6), "every_n_months with 6 is accepted")
    check(refused(ins, pro, cust, "every_n_months", None), "every_n_months without n is refused")
    check(refused(ins, pro, cust, "every_n_months", 0), "and with n = 0")
    check(refused(ins, pro, cust, "yearly", 6), "an interval on another cadence is refused")
    check(refused(ins, pro, cust, "biweekly", None), "an unknown cadence is still refused")


def pro_login(c: TestClient) -> None:
    email = f"recur-{uuid.uuid4().hex[:10]}@example.com"
    c.headers.pop("Authorization", None)
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Recur Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    c.headers["Authorization"] = "Bearer " + r.cookies["access_token"]
    r = c.post("/api/auth/onboarding", json={
        # Every catalogue: these tests price across trades (migration 091).
        "trades": ALL_TRADES,
        "country": "AT", "address": "Probeweg 5", "postal_code": "1100",
        "city": "Wien", "contact_person": "Recur Test", "company_name": "Probe Installateur"})
    assert r.status_code in (200, 201), r.text


def accept_to_contract(c: TestClient) -> None:
    print("\n── E25: accepted Thermenwartung -> Wartungsvertrag ──")
    pro_login(c)
    r = c.post("/api/customers", json={
        "name": "Frau Wartung", "address": "Kesselgasse 3", "postal_code": "1100",
        "city": "Wien", "country": "AT", "force": True})
    cust = (r.json().get("customer") or r.json())["id"]
    r = c.post("/api/estimate/quote", json={
        "job_key": "sanitaer.therme_wartung", "answers": {}, "country": "AT",
        "customer_id": cust})
    check(r.status_code == 201, f"quote from the estimate -> {r.status_code}")
    q = r.json()["quotes"][0]
    r = c.get("/api/recurring/suggest", params={"quote_id": q["id"]})
    check(r.status_code == 200 and r.json()["suggestions"] == [],
          f"a draft offers no contract yet -> {r.status_code} {r.json().get('suggestions')}")

    r = c.post(f"/api/quotes/{q['id']}/accept", json={"accepted_by": "Frau Wartung"})
    check(r.status_code == 200, f"accepted -> {r.status_code}")
    r = c.get("/api/recurring/suggest", params={"quote_id": q["id"]})
    sug = r.json().get("suggestions") or []
    check(r.status_code == 200 and len(sug) == 1, f"one suggestion -> {r.status_code} {len(sug)}")
    s = sug[0]
    check(s["cadence"] == "yearly" and s["customer_id"] == cust,
          f"yearly, for the quote's customer ({s['cadence']})")
    check(abs(s["price_single"] - float(q["net_total"])) < 0.01,
          f"one visit at the accepted net ({s['price_single']} vs {q['net_total']})")
    # Wave E P04 (bundles_upsell-07): in the contract 15 % below (Brötje 04/2026).
    check(abs(s["price_per_visit"] - round(float(q["net_total"]) * 0.85, 2)) < 0.01,
          f"the contract price is 15 % below ({s['price_per_visit']})")
    check(date.fromisoformat(s["starts_on"]) > date.today(), f"starts next year ({s['starts_on']})")
    check([f["job_key"] for f in s["follow_ups"]] == ["dach.kaminkehren"],
          "Kaminkehrung offered alongside")

    body = {k: s[k] for k in ("customer_id", "title", "cadence", "price_per_visit",
                              "billing", "starts_on") if s.get(k) is not None}
    r = c.post("/api/recurring", json=body)
    check(r.status_code == 201, f"contract created from the suggestion -> {r.status_code} {r.text[:200]}")
    cid = r.json()["id"]
    # A year ahead is the longest horizon the route takes (366 days), so the
    # first yearly visit is the one there is.
    r = c.post(f"/api/recurring/{cid}/generate", params={"days": 366})
    check(r.status_code == 200, f"generate a year ahead -> {r.status_code}")
    visits = c.get(f"/api/recurring/{cid}/visits").json()["visits"]
    days = sorted(str(v.get("scheduled_for") or v.get("visit_date") or v.get("starts_at"))[:10]
                  for v in visits)
    check(len(visits) == 1 and days[0] == s["starts_on"],
          f"yearly visits written from the start date: {days}")

    print("\n── every_n_months through the API ──")
    r = c.post("/api/recurring", json={**body, "cadence": "every_n_months"})
    check(r.status_code == 400, f"every_n_months without n -> {r.status_code}")
    r = c.post("/api/recurring", json={**body, "cadence": "every_n_months", "interval_months": 6})
    check(r.status_code == 201 and r.json().get("interval_months") == 6,
          f"every 6 months -> {r.status_code}")
    nid = r.json()["id"]
    r = c.patch(f"/api/recurring/{nid}", json={"cadence": "yearly"})
    check(r.status_code == 200 and r.json().get("interval_months") is None,
          f"switching to yearly drops the interval -> {r.status_code} {r.json().get('interval_months')}")


def optional_on_quote(c: TestClient) -> None:
    print("\n── E24: a ticked option goes on the quote as Auf Wunsch ──")
    r = c.post("/api/estimate/quote/multi", json={
        "country": "AT",
        "positions": [{"job_key": "sanitaer.therme_tausch", "answers": {},
                       "optional_on": ["sanitaer.therme_tausch.hydraulischer_abgleich"]}]})
    check(r.status_code == 201, f"multi quote with an option -> {r.status_code} {r.text[:200]}")
    q = (r.json().get("quote") or r.json().get("quotes", [None])[0])
    rows = sql("select description, is_optional, is_selected, net_amount from quote_lines "
               "where quote_id = $1 order by position", q["id"])
    opt = [x for x in rows if x["is_optional"]]
    check(len(opt) == 1 and "Hydraulischer Abgleich" in opt[0]["description"]
          and not opt[0]["is_selected"], f"one unselected optional line: {[dict(x) for x in opt]}")
    net = sql("select net_total from quotes where id = $1", q["id"])[0]["net_total"]
    base = sum(x["net_amount"] for x in rows if not x["is_optional"])
    check(abs(float(net) - float(base)) < 0.02 * max(1, len(rows)),
          f"not in the net total ({net} vs positions {base})")

    r = c.post("/api/estimate/quote", json={"job_key": "maler.innenanstrich", "answers": {},
                                            "all_tiers": True, "country": "AT"})
    check(r.status_code == 400, f"three identical tiers are refused -> {r.status_code}")


def main() -> int:
    migration()
    spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    with TestClient(entry.app) as c:
        accept_to_contract(c)
        optional_on_quote(c)
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
