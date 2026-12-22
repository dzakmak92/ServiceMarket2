#!/usr/bin/env python3
"""Back up the Postgres database and every Storage bucket to a disk you own.

Nothing else does. tools/export_backup.py reads MongoDB, which production no
longer uses; Supabase's own daily backups depend on the plan and cannot be
downloaded on the free one; and Storage objects — Gewerbeschein scans,
receipts, site photos — are in no backup at all. Invoices have to be kept
for 7 years in Austria (§ 132 BAO) and 10 in Germany (§ 147 AO), so "the
provider probably has a copy" is not enough.

What it writes, under --out:

    db/servicemarket-<UTC>.dump     pg_dump custom format: schema + data,
                                    restorable with pg_restore (see below)
    storage/<bucket>/<object key>   a mirror of every bucket; a later run
                                    only fetches objects it does not have yet
    manifests/<UTC>.json            what was written, sizes, sha256 of the
                                    dump, and every error

Exit status is 0 only when every part succeeded, so a cron job can alert.

Usage (from the repository root):

    DATABASE_URL=... SUPABASE_URL=... SUPABASE_SERVICE_KEY=... \\
        python backend/tools/backup_pg.py --out /srv/sm-backups
    python backend/tools/backup_pg.py --out DIR --skip-storage    # database only
    python backend/tools/backup_pg.py --out DIR --skip-db         # buckets only
    python backend/tools/backup_pg.py --verify DIR/db/<file>.dump # re-check a dump

DATABASE_URL must reach a session-mode connection: the direct host
(db.<ref>.supabase.co:5432) or the session pooler on port 5432. pg_dump does
not work through the transaction pooler on 6543, which is what the app uses,
so the tool refuses that port rather than producing a broken dump. pg_dump's
major version must be at least the server's (Supabase runs 15 or 17).

Restore, into an EMPTY database (a new Supabase project, or a local one):

    python backend/tools/backup_pg.py --restore db/<file>.dump --target "$TARGET_URL"

It creates the extensions the schema needs (citext, moddatetime, pg_trgm in
schema `extensions`, as migration 001 does), refuses a target whose public
schema already holds tables, and runs pg_restore with --exit-on-error so a
partial restore cannot pass for a complete one. Storage buckets are created
by migration 008; copy storage/<bucket>/ back into them with the Supabase
CLI or dashboard. Rehearse it once against a scratch project: a backup that
has never been restored is a hope, not a backup.

DATA PROTECTION: the output holds every customer's name, address, invoices
and photos. Keep it encrypted (an encrypted volume, or `age`/`gpg` on the
files), on storage inside the EU, readable only by you. It is covered by
your AVV like the database itself, and an erasure request reaches it when
the backup rotates out — say so in the Datenschutzerklärung.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import storage  # noqa: E402

TRANSACTION_POOLER_PORT = 6543


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def split_dsn(dsn: str) -> tuple[str, dict]:
    """The DSN without its password, and the environment that carries it.

    A password on the command line is readable by every user on the machine
    through `ps`; PGPASSWORD is not.
    """
    u = urlsplit(dsn)
    if u.port == TRANSACTION_POOLER_PORT:
        raise SystemExit(
            "DATABASE_URL points at the transaction pooler (port 6543), which "
            "pg_dump cannot use. Use the direct connection or the session "
            "pooler on port 5432 — same host and user, different port.")
    env = {}
    netloc = u.hostname or ""
    if ":" in netloc:  # IPv6 literal
        netloc = f"[{netloc}]"
    if u.port:
        netloc = f"{netloc}:{u.port}"
    if u.username:
        netloc = f"{u.username}@{netloc}"
    if u.password:
        env["PGPASSWORD"] = unquote(u.password)
    return urlunsplit((u.scheme, netloc, u.path, u.query, "")), env


def dump_database(dsn: str, out: Path, stamp: str, pg_dump: str) -> dict:
    target = out / "db" / f"servicemarket-{stamp}.dump"
    target.parent.mkdir(parents=True, exist_ok=True)
    clean, extra = split_dsn(dsn)
    partial = target.with_suffix(".dump.partial")
    cmd = [pg_dump, "--format=custom", "--compress=6", "--no-owner", "--no-privileges",
           # Supabase's own schemas are recreated by the platform; dumping
           # them makes a restore into a new project fail on existing objects.
           "--schema=public", f"--file={partial}", f"--dbname={clean}"]
    r = subprocess.run(cmd, env={**os.environ, **extra}, capture_output=True, text=True)
    if r.returncode != 0:
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"pg_dump failed: {r.stderr.strip()[-500:]}")
    partial.rename(target)  # a half-written file never carries the final name
    info = verify_dump(target)
    version = subprocess.run([pg_dump, "--version"], capture_output=True, text=True).stdout.strip()
    return {"file": str(target.relative_to(out)), "bytes": target.stat().st_size,
            "sha256": _sha256(target), "pg_dump": version, **info}


def verify_dump(path: Path) -> dict:
    """Read the dump's table of contents back. A dump pg_restore cannot list
    is not a backup, and this is the cheapest way to find out."""
    pg_restore = shutil.which("pg_restore") or "pg_restore"
    r = subprocess.run([pg_restore, "--list", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"pg_restore cannot read {path.name}: {r.stderr.strip()[-300:]}")
    toc = r.stdout.splitlines()
    tables = sorted({ln.split()[-2] for ln in toc if " TABLE DATA " in ln})
    if not tables:
        raise RuntimeError(f"{path.name} holds no table data")
    return {"tables": len(tables), "toc_entries": sum(1 for ln in toc if ln and not ln.startswith(";"))}


# What migration 001 installs. A new Supabase project has the `extensions`
# schema but not every extension in it; pg_restore does not create them
# because only `public` is dumped. The search_path line matters off Supabase
# (which sets it per role already): without `extensions` on it, `email =
# 'X@Y'` compares citext as text and every login becomes case-sensitive —
# found in the restore rehearsal, where the data came back and that broke.
_PRELUDE = """
create schema if not exists extensions;
create extension if not exists citext with schema extensions;
create extension if not exists moddatetime with schema extensions;
create extension if not exists pg_trgm with schema extensions;
do $$ begin
  execute format('alter database %I set search_path = "$user", public, extensions', current_database());
end $$;
"""


def restore(dump: Path, target_dsn: str) -> dict:
    verify_dump(dump)
    clean, extra = split_dsn(target_dsn)
    env = {**os.environ, **extra}
    psql = shutil.which("psql") or "psql"
    pg_restore = shutil.which("pg_restore") or "pg_restore"

    def sql(q: str) -> str:
        r = subprocess.run([psql, "-X", "-q", "-tA", "-v", "ON_ERROR_STOP=1", "-d", clean, "-c", q],
                           env=env, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"psql: {r.stderr.strip()[-300:]}")
        return r.stdout.strip()

    existing = int(sql("select count(*) from information_schema.tables where table_schema = 'public'") or 0)
    if existing:
        raise RuntimeError(f"the target already has {existing} tables in public; restore needs an empty database")
    sql(_PRELUDE)
    # `public` already exists in every new database; its CREATE SCHEMA entry
    # would stop an --exit-on-error restore at the first line.
    toc = subprocess.run([pg_restore, "--list", str(dump)], capture_output=True, text=True, check=True).stdout
    keep = [ln for ln in toc.splitlines()
            if not re.search(r" (SCHEMA - public|COMMENT - SCHEMA public) ", ln + " ")]
    listing = dump.with_suffix(".restore-list")
    listing.write_text("\n".join(keep) + "\n", encoding="utf-8")
    try:
        r = subprocess.run([pg_restore, "--no-owner", "--no-privileges", "--exit-on-error",
                            f"--use-list={listing}", f"--dbname={clean}", str(dump)],
                           env=env, capture_output=True, text=True)
    finally:
        listing.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"pg_restore failed: {r.stderr.strip()[-500:]}")
    tables = int(sql("select count(*) from information_schema.tables where table_schema = 'public'"))
    return {"restored_tables": tables}


async def mirror_storage(out: Path, buckets: list[str]) -> dict:
    result: dict = {}
    for bucket in buckets:
        root = out / "storage" / bucket
        stats = {"objects": 0, "bytes": 0, "fetched": 0, "skipped": 0, "errors": []}
        try:
            async for obj in storage.list_objects(bucket):
                stats["objects"] += 1
                stats["bytes"] += obj["size"]
                dest = (root / obj["key"]).resolve()
                if root.resolve() not in dest.parents:  # a key with ../ must not escape
                    stats["errors"].append(f"refused unsafe key {obj['key']!r}")
                    continue
                # Object keys are uuids and never rewritten, so a file of the
                # right size is the same file: this is what keeps nightly runs cheap.
                if dest.exists() and dest.stat().st_size == obj["size"]:
                    stats["skipped"] += 1
                    continue
                try:
                    data = await storage.download(bucket, obj["key"])
                except storage.StorageError as e:
                    stats["errors"].append(f"{obj['key']}: {e}")
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_name(dest.name + ".partial")
                tmp.write_bytes(data)
                tmp.replace(dest)
                stats["fetched"] += 1
        except storage.StorageError as e:
            stats["errors"].append(str(e))
        result[bucket] = stats
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, help="backup directory (created if missing)")
    ap.add_argument("--skip-db", action="store_true")
    ap.add_argument("--skip-storage", action="store_true")
    ap.add_argument("--buckets", default=",".join(storage.ALL_BUCKETS),
                    help="comma-separated; default: all five")
    ap.add_argument("--pg-dump", default=shutil.which("pg_dump") or "pg_dump",
                    help="pg_dump binary, when the one on PATH is older than the server")
    ap.add_argument("--verify", type=Path, metavar="DUMP", help="only check an existing dump")
    ap.add_argument("--restore", type=Path, metavar="DUMP", help="restore a dump into --target")
    ap.add_argument("--target", help="connection string of the EMPTY database to restore into")
    a = ap.parse_args(argv)

    if a.verify:
        # One line a cron mail can show, not a traceback.
        try:
            print(json.dumps(verify_dump(a.verify), indent=2))
        except RuntimeError as e:
            print("ERROR", e, file=sys.stderr)
            return 1
        return 0
    if a.restore:
        if not a.target:
            ap.error("--restore needs --target")
        try:
            print(json.dumps(restore(a.restore, a.target), indent=2))
        except (RuntimeError, subprocess.CalledProcessError) as e:
            print("ERROR", e, file=sys.stderr)
            return 1
        return 0
    if not a.out:
        ap.error("--out is required")

    stamp = _stamp()
    manifest: dict = {"created_at": stamp, "errors": []}
    if not a.skip_db:
        dsn = os.environ.get("DATABASE_URL")
        if not dsn:
            manifest["errors"].append("DATABASE_URL is not set")
        else:
            try:
                manifest["db"] = dump_database(dsn, a.out, stamp, a.pg_dump)
                print(f"database: {manifest['db']['file']} "
                      f"({manifest['db']['bytes'] / 1e6:.1f} MB, {manifest['db']['tables']} tables)")
            except (RuntimeError, OSError) as e:
                manifest["errors"].append(f"database: {e}")
    if not a.skip_storage:
        if not storage.is_configured():
            manifest["errors"].append("SUPABASE_URL / SUPABASE_SERVICE_KEY are not set")
        else:
            buckets = [b.strip() for b in a.buckets.split(",") if b.strip()]
            manifest["storage"] = asyncio.run(mirror_storage(a.out, buckets))
            for b, s in manifest["storage"].items():
                print(f"storage {b}: {s['objects']} objects, {s['fetched']} fetched, "
                      f"{s['skipped']} already here, {len(s['errors'])} errors")
                manifest["errors"] += [f"storage {b}: {e}" for e in s["errors"]]

    mdir = a.out / "manifests"
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / f"{stamp}.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    for e in manifest["errors"]:
        print("ERROR", e, file=sys.stderr)
    return 1 if manifest["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
