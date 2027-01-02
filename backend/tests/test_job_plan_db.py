"""Job value with approved Nachträge, and the phases that wait on each other.

Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_job_plan_db.py
"""
from __future__ import annotations

import asyncio
import datetime as dt
import os
import sys
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the job plan test")
    sys.exit(0)
os.environ.setdefault("JWT_SECRET", "local-only-not-a-secret")

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def main() -> int:
    from db import pg
    from repositories import jobs, pm

    tag = uuid.uuid4().hex[:10]
    uid = await pg.fetchval(
        "insert into users (email, password_hash, name, role, onboarding_complete) "
        "values ($1, 'x', 'Plan', 'tradesperson', true) returning id", f"plan-{tag}@example.com")
    pro = str(await pg.fetchval(
        "insert into pro_profiles (user_id, business_name) values ($1, 'Plan') returning id", uid))
    cust = await pg.fetchval("insert into customers (pro_id, name) values ($1, 'Kunde') returning id", pro)

    async def job(amount):
        return str(await pg.fetchval(
            "insert into jobs (pro_id, customer_id, title, status, mode, contract_amount) "
            "values ($1, $2, 'Garage', 'in_progress', 'project', $3) returning id", pro, cust, amount))

    a = await job(Decimal("857.70"))
    b = await job(None)
    n = 0
    for status, net in (("approved", "277.90"), ("invoiced", "0.33"), ("sent", "500"), ("rejected", "900")):
        n += 1
        await pg.execute(
            "insert into change_orders (job_id, co_number, title, status, net_amount, vat_rate) "
            "values ($1, $2, 'Extra', $3, $4, 20)", a, f"N-{tag}-{n}", status, Decimal(net))
    rows = {str(r["id"]): r for r in (await jobs.list_for_pro(pro))["jobs"]}
    # 277.90 -> 333.48, 0.33 -> 0.40, each to the cent
    check(rows[a]["changes_gross"] == Decimal("333.88"), "approved and invoiced extras count, gross")
    check(rows[a]["order_value"] == Decimal("1191.58"), "the list carries the whole value")
    check(rows[b]["order_value"] is None, "nothing agreed is no amount, not zero")

    async def task(title, day, dep=None, col="todo"):
        return await pm.create_task(pro, a, {"title": title, "due_date": dt.date(2027, 1, day),
                                          "depends_on": dep, "column_key": col})

    t1 = await task("Abdecken", 4)
    t2 = await task("Spachteln", 6, t1["id"])
    t3 = await task("Streichen", 8, t2["id"])
    t4 = await task("Fotos", 8, t1["id"], "done")
    t5 = await task("Frei", 8)
    row = await pm.update_task(pro, a, t1["id"], {"due_date": dt.date(2027, 1, 7)})
    due = {str(r["id"]): r["due_date"].day for r in await pg.fetch(
        "select id, due_date from job_tasks where job_id = $1", a)}
    check([due[str(x["id"])] for x in (t1, t2, t3, t4, t5)] == [7, 9, 11, 8, 8],
          "three days later moves what waits on it, not the done and not the free one")
    check(row["moved"] == 2, "and says how many")
    for tid, dep, why in ((t1["id"], t3["id"], "a circle"), (t1["id"], t1["id"], "itself"), (t1["id"], uuid.uuid4(), "a foreign task")):
        try:
            await pm.update_task(pro, a, tid, {"depends_on": str(dep)})
            check(False, f"{why} is refused")
        except pm.BadDependency:
            check(True, f"{why} is refused")

    await pg.execute("delete from users where id = $1", uid)
    print("FAILED" if fails else "ALL PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
