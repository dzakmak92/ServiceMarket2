#!/usr/bin/env python3
"""Apply backend/db/migrations/*.sql in order, once each, and remember it.

    DATABASE_URL=postgresql://... python backend/tools/migrate.py --status
    DATABASE_URL=postgresql://... python backend/tools/migrate.py            # apply pending
    DATABASE_URL=postgresql://... python backend/tools/migrate.py --dry-run
    DATABASE_URL=postgresql://... python backend/tools/migrate.py --mark-applied --through 046

Until now migrations were pasted into the Supabase SQL editor (or applied
through Supabase's own migration tool) and nothing in the database said which
had run. This keeps that answer in the table `public.app_migrations`, one row
per file, and refuses to run a file twice.

Production already has 001–046 applied through Supabase, recorded in
`supabase_migrations.schema_migrations` under names like
"016_password_reset". When that table exists, a file whose stem (or the part
after its number) appears there, or whose stem is a recorded version, counts
as applied, and is copied into `app_migrations` with source "supabase" the
first time this runs — it is never re-applied. `--mark-applied` records files
as applied without running them, for a database set up some other way.

Each file runs in its own transaction together with its bookkeeping row, so a
file that fails leaves nothing behind and stops the run. A file whose content
changed after it was applied is reported, never re-run.

Use port 5432 (direct or session pooler) for migrations; the 6543
transaction pooler is for the app. Anything that is not localhost asks for
confirmation unless --yes is given.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parent.parent
MIGRATIONS = BACKEND / "db" / "migrations"
TABLE = "app_migrations"

_NAME = re.compile(r"^(\d+)_(.+)\.sql$")

CREATE_TABLE = f"""
create table if not exists public.{TABLE} (
  filename    text primary key,
  checksum    text not null,
  applied_at  timestamptz not null default now(),
  source      text not null default 'runner'
);
-- Supabase exposes the public schema over PostgREST; nobody there needs this.
alter table public.{TABLE} enable row level security;
"""


@dataclass
class Migration:
    number: int
    stem: str          # "016_password_reset"
    slug: str          # "password_reset"
    path: Path
    checksum: str

    @property
    def filename(self) -> str:
        return self.path.name


def discover(folder: Path = MIGRATIONS) -> list[Migration]:
    """Every NNN_name.sql, in numeric order. Anything else is ignored."""
    found = []
    for p in folder.glob("*.sql"):
        m = _NAME.match(p.name)
        if not m:
            continue
        found.append(Migration(int(m.group(1)), p.stem, m.group(2), p,
                               hashlib.sha256(p.read_bytes()).hexdigest()))
    found.sort(key=lambda x: (x.number, x.stem))
    numbers = [m.number for m in found]
    dupes = sorted({n for n in numbers if numbers.count(n) > 1})
    if dupes:
        # Branches developed in parallel can pick the same free number. Each
        # file is tracked by its full name, so both still run exactly once;
        # between them the name decides the order. Said out loud, because two
        # such files must not depend on each other.
        print(f"warning: several migrations share a number "
              f"({', '.join(f'{n:03d}' for n in dupes)}); they run in name order",
              file=sys.stderr)
    return found


def supabase_matches(migrations: list[Migration], rows: list[tuple]) -> set[str]:
    """Filenames Supabase's own migration history already accounts for.

    `rows` are (version, name) from supabase_migrations.schema_migrations.
    A file matches on its full stem as name or version, or on its slug as
    name when no other file shares that slug.
    """
    names = {str(n) for _v, n in rows if n}
    versions = {str(v) for v, _n in rows if v}
    slug_count: dict[str, int] = {}
    for m in migrations:
        slug_count[m.slug] = slug_count.get(m.slug, 0) + 1
    out = set()
    for m in migrations:
        if m.stem in names or m.stem in versions or (
                m.slug in names and slug_count[m.slug] == 1):
            out.add(m.filename)
    return out


def select(migrations: list[Migration], through: Optional[str],
           files: list[str]) -> list[Migration]:
    """The migrations --mark-applied names: explicit files, or all up to N."""
    if files:
        wanted = {f if f.endswith(".sql") else f + ".sql" for f in files}
        picked = [m for m in migrations if m.filename in wanted]
        missing = wanted - {m.filename for m in picked}
        if missing:
            raise SystemExit(f"No such migration: {', '.join(sorted(missing))}")
        return picked
    if through is not None:
        return [m for m in migrations if m.number <= int(through)]
    raise SystemExit("--mark-applied needs --through NNN or file names")


def has_statements(sql: str) -> bool:
    """False for a file that is only comments (some files here record a
    change applied elsewhere). Sending one makes the server answer with an
    empty response that some drivers and proxies mishandle."""
    stripped = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    stripped = re.sub(r"--[^\n]*", "", stripped)
    return bool(stripped.strip().strip(";").strip())


def _is_local(dsn: str) -> bool:
    host = (urlsplit(dsn).hostname or "").lower()
    return host in ("localhost", "127.0.0.1", "::1", "")


async def _connect(dsn: str):
    import asyncpg
    # No statement cache: the SQL here runs once, and a transaction pooler
    # would reject the prepared statements a cache creates.
    return await asyncpg.connect(dsn, statement_cache_size=0, timeout=15)


async def _close(con) -> None:
    try:
        await asyncio.wait_for(con.close(), 5)
    except Exception:  # noqa: BLE001 — closing must not mask the real result
        pass


async def _state(con, migrations, *, read_only: bool):
    """(recorded {filename: checksum}, supabase-matched filenames).

    Read-only modes never create the tracking table; a database without it
    simply has nothing recorded yet.
    """
    if not read_only:
        await con.execute(CREATE_TABLE)
    recorded = {}
    if await con.fetchval(f"select to_regclass('public.{TABLE}') is not null"):
        recorded = {r["filename"]: r["checksum"] for r in
                    await con.fetch(f"select filename, checksum from public.{TABLE}")}
    supa: set[str] = set()
    if await con.fetchval("select to_regclass('supabase_migrations.schema_migrations') is not null"):
        rows = await con.fetch("select version::text, name::text from "
                               "supabase_migrations.schema_migrations")
        supa = supabase_matches(migrations, [(r["version"], r["name"]) for r in rows])
    return recorded, supa


async def run(args) -> int:
    dsn = args.dsn or os.environ.get("DATABASE_URL")
    if not dsn:
        print("Set DATABASE_URL or pass --dsn.", file=sys.stderr)
        return 2
    migrations = discover(Path(args.dir))
    if not args.yes and not args.status and not args.dry_run and not _is_local(dsn):
        host = urlsplit(dsn).hostname
        answer = input(f"Change the database at {host}? Type 'yes' to continue: ")
        if answer.strip().lower() != "yes":
            print("Nothing done.")
            return 1

    con = await _connect(dsn)
    try:
        recorded, supa = await _state(con, migrations,
                                      read_only=args.status or args.dry_run)

        if args.mark_applied:
            picked = select(migrations, args.through, args.files)
            for m in picked:
                if m.filename in recorded:
                    continue
                if not args.dry_run:
                    await con.execute(
                        f"insert into public.{TABLE} (filename, checksum, source) "
                        f"values ($1, $2, 'marked') on conflict do nothing",
                        m.filename, m.checksum)
                print(f"marked   {m.filename}")
            return 0

        # Supabase's history is adopted into ours, so the record is complete
        # in one place from now on.
        for m in migrations:
            if m.filename in supa and m.filename not in recorded:
                if not (args.status or args.dry_run):
                    await con.execute(
                        f"insert into public.{TABLE} (filename, checksum, source) "
                        f"values ($1, $2, 'supabase') on conflict do nothing",
                        m.filename, m.checksum)
                recorded[m.filename] = m.checksum

        pending = [m for m in migrations if m.filename not in recorded]
        changed = [m for m in migrations
                   if m.filename in recorded and recorded[m.filename] != m.checksum
                   and m.filename not in supa]
        if args.status:
            for m in migrations:
                state = ("pending" if m in pending else
                         "CHANGED" if m in changed else
                         "applied (supabase)" if m.filename in supa else "applied")
                print(f"{state:<19} {m.filename}")
            print(f"\n{len(migrations) - len(pending)} applied, {len(pending)} pending")
            return 0

        for m in changed:
            print(f"warning: {m.filename} changed after it was applied; not re-run")
        if not pending:
            print("Nothing to apply.")
            return 0
        for m in pending:
            if args.dry_run:
                print(f"would apply {m.filename}")
                continue
            sql = m.path.read_text(encoding="utf-8")
            try:
                async with con.transaction():
                    if has_statements(sql):
                        await con.execute(sql)
                    await con.execute(
                        f"insert into public.{TABLE} (filename, checksum) values ($1, $2)",
                        m.filename, m.checksum)
            except Exception as exc:  # noqa: BLE001 — report and stop
                print(f"FAILED   {m.filename}: {type(exc).__name__}: {exc}", file=sys.stderr)
                print("Stopped; later migrations were not run.", file=sys.stderr)
                return 1
            print(f"applied  {m.filename}")
        return 0
    finally:
        await _close(con)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dsn", help="defaults to $DATABASE_URL")
    ap.add_argument("--dir", default=str(MIGRATIONS), help="migrations folder")
    ap.add_argument("--status", action="store_true", help="list applied and pending, change nothing")
    ap.add_argument("--dry-run", action="store_true", help="say what would run, change nothing")
    ap.add_argument("--mark-applied", action="store_true",
                    help="record migrations as applied without running them")
    ap.add_argument("--through", help="with --mark-applied: every migration up to this number")
    ap.add_argument("files", nargs="*", help="with --mark-applied: these files")
    ap.add_argument("--yes", action="store_true", help="do not ask before changing a remote database")
    args = ap.parse_args(argv)
    if args.files and not args.mark_applied:
        ap.error("file names are only taken with --mark-applied")
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
