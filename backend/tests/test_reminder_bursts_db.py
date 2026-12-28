"""Migration 081 removes the reminder rows that repeated "Text kopieren"
escalated within seconds, and nothing else.

Needs a scratch database:

    DATABASE_URL=postgresql://…/scratch python3 tests/test_reminder_bursts_db.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATION = ROOT / "db" / "migrations" / "081_reminder_copy_bursts.sql"

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database to run the 081 test")
    sys.exit(0)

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
            "values ($1, 'x', 'Burst', 'tradesperson', true) returning id",
            f"burst-{uuid.uuid4().hex[:10]}@example.com")
        pro = await c.fetchval(
            "insert into pro_profiles (user_id, business_name) values ($1, 'Burst') returning id", uid)
        cust = await c.fetchval(
            "insert into customers (pro_id, name) values ($1, 'Kunde') returning id", pro)

        async def invoice():
            return await c.fetchval(
                "insert into invoices (pro_id, customer_id, status, type) "
                "values ($1, $2, 'draft', 'standard') returning id", pro, cust)

        async def rem(inv, level, channel, ago, day_ago=0):
            await c.execute(
                "insert into invoice_reminders (invoice_id, pro_id, level, channel, sent_on, created_at) "
                "values ($1, $2, $3, $4, current_date - $6::int, now() - $5::text::interval)",
                inv, pro, level, channel, ago, day_ago)

        # The bug: three copies in a row.
        burst = await invoice()
        await rem(burst, "reminder", "copy", "20 seconds")
        await rem(burst, "first", "copy", "15 seconds")
        await rem(burst, "second", "copy", "10 seconds")
        # A real ladder, levels days apart.
        ladder = await invoice()
        await rem(ladder, "reminder", "copy", "16 days", 16)
        await rem(ladder, "first", "copy", "8 days", 8)
        # A mail recorded right after a copy: not a copy burst.
        mixed = await invoice()
        await rem(mixed, "reminder", "copy", "30 seconds")
        await rem(mixed, "first", "email", "20 seconds")
        # A single copy that went straight to the 2. Mahnung on the days.
        single = await invoice()
        await rem(single, "second", "copy", "1 minute")

        sql = MIGRATION.read_text()
        await c.execute(sql)
        await c.execute(sql)   # idempotent

        async def levels(inv):
            return [r["level"] for r in await c.fetch(
                "select level from invoice_reminders where invoice_id = $1 order by created_at", inv)]

        check(await levels(burst) == ["reminder"], f"burst keeps only its first copy ({await levels(burst)})")
        check(await levels(ladder) == ["reminder", "first"], "a ladder days apart is kept")
        check(await levels(mixed) == ["reminder", "first"], "an email record is never touched")
        check(await levels(single) == ["second"], "a single copy row is kept")

        await c.execute("delete from users where id = $1", uid)
    finally:
        try:
            await asyncio.wait_for(c.close(), 3)
        except Exception:
            pass
    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
