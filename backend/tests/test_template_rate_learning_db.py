"""Quotes built from a template keep teaching the pro's rates.

Job-scoped learning (083) only accepts keys the estimator writes. Template
keys (`maler.anstrich`, `sanitaer.stunde`, `anfahrt`) are not estimator keys,
but `templates.lines_for` joins `pro_rates` by them, so an accepted template
quote must still learn them. And a template key must never reach the
estimator. Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_template_rate_learning_db.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

from repositories import rates as R  # noqa: E402
from services import estimator as E  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def main() -> int:
    import asyncpg
    c = await asyncpg.connect(os.environ["DATABASE_URL"], statement_cache_size=0)
    try:
        uid = await c.fetchval(
            "insert into users (email, password_hash, name, role, onboarding_complete) "
            "values ($1, 'x', 'Tpl', 'tradesperson', true) returning id",
            f"tpl-{uuid.uuid4().hex[:10]}@example.com")
        pro = await c.fetchval(
            "insert into pro_profiles (user_id, business_name) values ($1, 'Tpl') returning id", uid)
        tpl = await c.fetchval(
            "insert into quote_templates (pro_id, trade, name) values ($1, 'maler', 'Tpl') returning id", pro)
        key = f"maler.tpl_{uuid.uuid4().hex[:6]}"
        await c.execute(
            "insert into quote_template_lines (template_id, description, unit, default_price, rate_key) "
            "values ($1, 'Anstrich', 'm2', 9.5, $2)", tpl, key)

        job = await c.fetchval("insert into jobs (pro_id, title) values ($1, 'Tpl') returning id", pro)
        qid = await c.fetchval(
            "insert into quotes (pro_id, job_id, status, title) values ($1, $2, 'accepted', 'Tpl') returning id",
            pro, job)
        await c.execute(
            "insert into quote_lines (quote_id, description, qty, unit, unit_price, rate_key) "
            "values ($1, 'Anstrich', 50, 'm2', 12.40, $2)", qid, key)
        # A key that is neither an estimator key nor a template key still teaches nothing.
        await c.execute(
            "insert into quote_lines (quote_id, position, description, qty, unit, unit_price, rate_key) "
            "values ($1, 1, 'Alt', 1, 'm2', 99, 'maler.anstrich2')", qid)

        async with c.transaction():
            await R.learn_from_quote(c, str(pro), str(qid))

        got = await c.fetchval("select amount from pro_rates where pro_id = $1 and key = $2", pro, key)
        check(got is not None and float(got) == 12.40, f"template key learned at 12.40 (got {got})")
        old = await c.fetchval(
            "select count(*) from pro_rate_samples where pro_id = $1 and key = 'maler.anstrich2'", pro)
        check(old == 0, "an old trade-wide key that no template uses is not learned")
        check(key not in E.rate_key_index(), "the template key is not an estimator key")
    finally:
        print("ALL PASS" if not fails else f"{len(fails)} FAIL", flush=True)
        c.terminate()   # the local PGlite server can stall a graceful close
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
