"""Migration 090 (Wave E P03): quote_lines.ek_net and crew_class.

Applies the migration twice, writes the estimator's lines (with an EK and a
Helfer line, and plain) through the repository's line insert, and checks that
the trigger totals what the estimator priced, that both fields are stored,
that learning still reads a Facharbeiter base, that the checks refuse bad
values and that the customer's portal never sees them. Needs a scratch
database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_quote_line_ek_crew_db.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
MIGRATION = ROOT / "db" / "migrations" / "090_quote_line_ek_crew.sql"

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the 090 test")
    sys.exit(0)

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def main() -> int:
    import asyncpg
    from repositories import quotes as repo
    from routes import quote_routes
    from services import estimator as E
    from services import tax_rules

    # One connection throughout: PGlite serves one session at a time.
    c = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
    try:
        sql = MIGRATION.read_text()
        await c.execute(sql)
        await c.execute(sql)
        cols = {r["column_name"]: r["data_type"] for r in await c.fetch(
            "select column_name, data_type from information_schema.columns "
            "where table_name = 'quote_lines' and column_name in ('ek_net', 'crew_class')")}
        check(cols == {"ek_net": "numeric", "crew_class": "text"},
              f"090 applies twice and adds both columns ({cols})")

        uid = await c.fetchval(
            "insert into users (email, password_hash, name, role, onboarding_complete) "
            "values ($1, 'x', 'EK', 'tradesperson', true) returning id",
            f"ek-{uuid.uuid4().hex[:10]}@example.com")
        pro = await c.fetchval(
            "insert into pro_profiles (user_id, business_name) values ($1, 'EK') returning id", uid)
        job = await c.fetchval(
            "insert into jobs (pro_id, title) values ($1, 'EK') returning id", pro)

        async def quote(lines):
            qid = await c.fetchval(
                "insert into quotes (pro_id, job_id, status, title, tier) "
                "values ($1, $2, 'draft', 'EK', 'standard') returning id", pro, job)
            await repo._insert_lines(c, str(qid), lines, tax_rules.TaxContext())
            return qid

        # The estimator's own lines: one material line from an EK, one labour
        # line given to a Helfer, and the same position priced plainly.
        key = "maler.innenanstrich"
        plain = E.estimate(key, {"qty": 40}, country="AT")
        mat = next(ln for ln in plain["lines"] if ln["kind"] == "material")
        lab = next(ln for ln in plain["lines"] if ln["kind"] == "labor" and not ln.get("line_role"))
        priced = E.estimate(key, {"qty": 40}, country="AT",
                            ek_prices={mat["rate_key"]: {"ek": 2.0}},
                            crew={lab["rate_key"]: "helfer"})
        q_plain = await quote(plain["lines"])
        q_priced = await quote(priced["lines"])
        net = {q: float(await c.fetchval("select net_total from quotes where id = $1", q))
               for q in (q_plain, q_priced)}
        check(abs(net[q_plain] - E.printed_net(plain["lines"])) < 0.005
              and abs(net[q_priced] - E.printed_net(priced["lines"])) < 0.005,
              f"the trigger totals what the estimator priced ({net[q_plain]} / {net[q_priced]})")
        rows = {r["rate_key"]: r for r in await c.fetch(
            "select rate_key, ek_net, crew_class, unit_price, uplift from quote_lines "
            "where quote_id = $1", q_priced)}
        check(float(rows[mat["rate_key"]]["ek_net"]) == 2.0
              and float(rows[mat["rate_key"]]["unit_price"]) == 2.5,
              "the EK is stored beside its price (2.00 + 25 % = 2.50)")
        check(rows[lab["rate_key"]]["crew_class"] == "helfer"
              and rows[lab["rate_key"]]["ek_net"] is None,
              "the Helfer line keeps its class, no EK")
        base = float(rows[lab["rate_key"]]["unit_price"]) / float(rows[lab["rate_key"]]["uplift"])
        check(abs(base - lab["unit_price"] / lab["uplift"]) < 0.02,
              f"learning reads the Facharbeiter base off a Helfer line ({base:.2f})")
        nulls = await c.fetchval(
            "select count(*) from quote_lines where quote_id = $1 "
            "and ek_net is null and crew_class is null", q_plain)
        check(nulls == len(plain["lines"]), "a plain quote stores neither")

        for bad, what in (({"ek_net": -1}, "a negative EK"),
                          ({"crew_class": "meister"}, "an unknown crew class")):
            try:
                await c.execute(
                    "insert into quote_lines (quote_id, description, qty, unit_price, "
                    + ", ".join(bad) + ") values ($1, 'x', 1, 1, $2)", q_plain, *bad.values())
                check(False, f"the database refuses {what}")
            except Exception as e:  # noqa: BLE001
                check("check" in str(e).lower(), f"the database refuses {what}")

        try:
            quote_routes.QuoteLineIn(description="x", crew_class="meister")
            check(False, "the API refuses an unknown crew class")
        except Exception:  # noqa: BLE001
            check(True, "the API refuses an unknown crew class")
        line = quote_routes.QuoteLineIn(description="x", ek_net=12.3, crew_class="helfer")
        check(line.ek_net == 12.3 and line.crew_class == "helfer", "the API takes both fields")

        got = {"id": str(q_priced), "lines": [dict(r) for r in await c.fetch(
            "select * from quote_lines where quote_id = $1", q_priced)]}
        portal = quote_routes._public_quote(got)
        check(all("ek_net" not in ln and "crew_class" not in ln for ln in portal["lines"]),
              "the customer's portal sees neither the EK nor the crew class")
    finally:
        try:
            await asyncio.wait_for(c.close(), 3)
        except Exception:  # noqa: BLE001 — PGlite can be slow to say goodbye
            pass

    print(f"\n{'FAILED' if fails else 'ALL PASS'}: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
