"""Migrations 085 and 086 against a real database and the real app.

085 / E23  Estimator quote lines carry their catalogue job and trade; a
           multi-trade quote's PDF prints by Titel, a single-trade one as
           before; the backfill attributes pre-085 lines from the estimates.
086 / cov-11
           The pooled price index reads accepted quotes of opted-in businesses
           only, writes no cell under n = 5 or three businesses, matches
           percentile_cont, shows on the estimate card, and loses a business
           the moment it opts out.
E22        GET /estimate/catalogue names the onboarding trades in order.

Needs a scratch database with the migrations applied (085 and 086 are
re-applied here, they are idempotent):

    DB_POOL_MAX=1 DATABASE_URL=postgresql://…/scratch python3 tests/test_price_index_db.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the price index test")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "price-index-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")  # signs up without an invite
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

import importlib.util  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import estimator as E  # noqa: E402
from services import price_index as PI  # noqa: E402

MIG = ROOT / "db" / "migrations"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


# Every catalogue trade by default: since the trade lock (migration 091) a
# business with no trade sees no catalogue. Sorted so chosen_trades below
# still reads the onboarding order only where a test names it.
ALL_TRADES = ["painting", "tiling", "electrical", "plumbing", "gardening", "home_cleaning",
              "handyman", "flooring", "windows", "roofing", "hvac", "drywall", "masonry",
              "demolition", "carpentry", "moving", "scaffolding", "solar", "surveying"]


def pro(c: TestClient, trades=ALL_TRADES, postal="1100") -> dict:
    email = f"pidx-{uuid.uuid4().hex[:10]}@example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": "Passwort123!", "name": "Index Test",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code in (200, 201), r.text
    r = c.post("/api/auth/login", json={"email": email, "password": "Passwort123!"})
    h = {"Authorization": "Bearer " + r.cookies["access_token"]}
    c.cookies.clear()
    body = {"country": "AT", "address": "Probeweg 5", "postal_code": postal, "city": "Wien",
            "contact_person": "Index Test", "company_name": "Index Bau"}
    if trades is not None:
        body["trades"] = trades
    r = c.post("/api/auth/onboarding", json=body, headers=h)
    assert r.status_code in (200, 201), r.text
    return h


def pdf_text(c, qid, h) -> str:
    r = c.get(f"/api/quotes/{qid}/pdf", headers=h)
    assert r.status_code == 200, r.text
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)


JOB = "maler.decke"


with TestClient(entry.app) as c:
    run = c.portal.call
    for f in ("085_quote_line_job_key.sql", "086_price_index.sql"):
        run(pg.execute, (MIG / f).read_text())
    run(pg.execute, "delete from price_index_cells")
    # Earlier runs on the same scratch database must not vote here.
    run(pg.execute, "update pro_profiles set price_index_opt_in = false")

    print("── E23: estimator lines carry job and trade; the PDF prints by Titel ──")
    A = pro(c)
    r = c.post("/api/estimate/quote/multi", headers=A, json={"positions": [
        {"job_key": JOB, "answers": {}}, {"job_key": "fliesen.verlegen_boden", "answers": {}}]})
    check(r.status_code == 201, f"multi-position quote created ({r.status_code})")
    multi_id = r.json()["quotes"][0]["id"]
    q = c.get(f"/api/quotes/{multi_id}", headers=A).json()
    check(all(ln.get("trade") for ln in q["lines"]), "every stored line has a trade")
    check({ln["job_key"] for ln in q["lines"] if ln.get("job_key")}
          == {JOB, "fliesen.verlegen_boden"}, "and the job it was priced from")
    text = pdf_text(c, multi_id, A)
    check("MALERARBEITEN" in text and "FLIESENARBEITEN" in text, "the PDF has a Titel per Gewerk")
    check("1.1" in text and "2.1" in text, "with OZ numbers")
    check("Summe Titel 1 Malerarbeiten" in text and "ZUSAMMENSTELLUNG" in text,
          "a subtotal per Titel and a Zusammenstellung")
    check("davon Arbeit" in text and "Gesamtbetrag" in text, "Arbeit sum and totals at the end")
    # The editor's save carries job_key / trade through.
    payload = [{k: ln[k] for k in ("kind", "description", "qty", "unit", "unit_price",
                                   "rate_key", "job_key", "trade") if ln.get(k) is not None}
               for ln in q["lines"]]
    for ln in payload:
        ln["qty"] = float(ln["qty"])
        ln["unit_price"] = float(ln["unit_price"])
    r = c.put(f"/api/quotes/{multi_id}/lines", headers=A, json={"lines": payload})
    check(r.status_code == 200 and all(ln.get("trade") for ln in r.json()["lines"]),
          f"an editor save keeps the trades ({r.status_code})")

    r = c.post("/api/estimate/quote", headers=A, json={"job_key": JOB, "answers": {}})
    check(r.status_code == 201, f"single quote created ({r.status_code})")
    single_id = r.json()["quotes"][0]["id"]
    text = pdf_text(c, single_id, A)
    check("ZUSAMMENSTELLUNG" not in text and "Summe Arbeit" in text,
          "a single-trade quote prints by kind, as before")

    print("\n── 085 backfill attributes pre-085 lines ──")
    old = run(pg.fetchval, "select id from quotes where id = $1", multi_id)
    run(pg.execute, "update quote_lines set job_key = null, trade = null where quote_id = $1", old)
    run(pg.execute, (MIG / "085_quote_line_job_key.sql").read_text())
    rows = run(pg.fetch, "select rate_key, job_key, trade from quote_lines where quote_id = $1", old)
    scoped = [r for r in rows if r["rate_key"] and not r["rate_key"].split(".")[-1] in
              ("stundensatz", "entsorgung", "mindesteinsatz")]
    check(scoped and all(r["job_key"] and r["rate_key"].startswith(r["job_key"] + ".")
                         for r in scoped), "job-scoped keys get their job back")
    check(all(r["trade"] for r in rows if r["rate_key"]), "every keyed line gets its trade back")

    print("\n── 086: opt-in, n >= 5, three businesses, percentile_cont ──")
    est = c.post("/api/estimate", headers=A, json={"job_key": JOB, "answers": {}}).json()
    KEY, UPLIFT = next((ln["rate_key"], ln["uplift"]) for ln in est["lines"]
                       if E.rate_key_index().get(ln["rate_key"], {}).get("job") == JOB)
    check(est.get("market") == {}, "no market values before anything is pooled")
    B, C3, D = pro(c), pro(c), pro(c, postal="8010")
    prices = {"A": [40, 42], "B": [44, 46], "C": [48, 50], "D": [500, 520]}
    heads = {"A": A, "B": B, "C": C3, "D": D}
    for who, h in heads.items():
        if who != "D":
            r = c.put("/api/profile/pro/price-index", headers=h, json={"opt_in": True})
            check(r.status_code == 200 and r.json()["opt_in"], f"{who} opts in")
        for p in prices[who]:
            r = c.post("/api/estimate/quote", headers=h,
                       json={"job_key": JOB, "answers": {}, "rate_overrides": {KEY: p}})
            assert r.status_code == 201, r.text
            run(pg.execute, "update quotes set status = 'accepted', decided_at = now() "
                            "where id = $1", r.json()["quotes"][0]["id"])
    check(c.get("/api/profile/pro/price-index", headers=D).json()["opt_in"] is False,
          "the default is off")
    out = run(PI.recompute)
    check(out["price_index_cells"] > 0, f"recompute writes cells ({out})")
    cells = [dict(x) for x in run(PI.cells_for_export, "AT")]
    cell = next((x for x in cells if x["rate_key"] == KEY and x["region"] == "*"
                 and x["period"] == "12m"), None)
    check(cell is not None and cell["n"] == 6 and cell["businesses"] == 3,
          f"6 quotes from 3 opted-in businesses, the opted-out one not counted ({cell and cell['n']})")
    # The uplift of the default answers is divided out, as learning does.
    vals = [p / UPLIFT for p in (40, 42, 44, 46, 48, 50)]
    want = run(pg.fetchrow, "select percentile_cont(0.25) within group (order by x) as p25, "
                            "percentile_cont(0.5) within group (order by x) as p50, "
                            "percentile_cont(0.75) within group (order by x) as p75 "
                            "from unnest($1::float8[]) x", vals)
    check(cell and float(cell["p25"]) == round(want["p25"], 2)
          and float(cell["median"]) == round(want["p50"], 2)
          and float(cell["p75"]) == round(want["p75"], 2),
          f"P25/median/P75 equal percentile_cont ({cell and (cell['p25'], cell['median'], cell['p75'])})")
    check(any(x["rate_key"] == KEY and x["region"] == "11" for x in cells),
          "a PLZ-2 cell for region 11")
    check(not any(x["region"] == "80" for x in cells), "nothing for the opted-out business's region")

    est = c.post("/api/estimate", headers=A, json={"job_key": JOB, "answers": {}}).json()
    m = (est.get("market") or {}).get(KEY)
    check(m is not None and m["n"] == 6 and m["region"] == "11",
          f"the estimate card gets P25-P75 for its region ({m})")

    cols = [r["column_name"] for r in run(
        pg.fetch, "select column_name from information_schema.columns "
                  "where table_name = 'price_index_cells' order by ordinal_position")]
    check(tuple(cols) == PI.CELL_COLUMNS, f"the table has no other columns ({cols})")
    try:
        run(pg.execute, "insert into price_index_cells (job_key, rate_key, unit, country, region, "
                        "period, n, businesses, p25, median, p75) "
                        "values ('x','x','m2','AT','*','12m',4,3,1,2,3)")
        check(False, "a cell with n = 4 is refused by the table")
    except Exception:  # noqa: BLE001
        check(True, "a cell with n = 4 is refused by the table")

    print("\n── opting out takes a business out at once ──")
    r = c.put("/api/profile/pro/price-index", headers=B, json={"opt_in": False})
    check(r.status_code == 200 and r.json()["opt_in"] is False, "B opts out")
    cells = [dict(x) for x in run(PI.cells_for_export, "AT")]
    check(not any(x["rate_key"] == KEY for x in cells),
          "4 quotes from 2 businesses are left: the cell is gone")
    est = c.post("/api/estimate", headers=A, json={"job_key": JOB, "answers": {}}).json()
    check(KEY not in (est.get("market") or {}), "and the card shows nothing")

    print("\n── E22: the onboarding trades, in order ──")
    E2 = pro(c, trades=["electrical", "painting"])
    meta = c.get("/api/estimate/catalogue", headers=E2).json()
    check(meta.get("chosen_trades") == ["elektrik", "maler"],
          f"chosen_trades follows onboarding ({meta.get('chosen_trades')})")
    N = pro(c, trades=None)
    meta = c.get("/api/estimate/catalogue", headers=N).json()
    check(meta.get("chosen_trades") == [] and not meta.get("trades"),
          "none chosen: none listed and no catalogue (trade lock, 091)")

    run(pg.execute, "delete from price_index_cells")

print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
for f in fails:
    print("  · " + f)
sys.exit(1 if fails else 0)
