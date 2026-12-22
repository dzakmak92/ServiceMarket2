"""tools/backup_pg.py: the database dump, the bucket mirror, and the restore.

The bucket half runs anywhere: a stand-in for Supabase Storage's list and
download endpoints is served from a thread. The database half needs a real
Postgres that pg_dump can talk to and is skipped without one:

    BACKUP_TEST_DSN=postgresql://postgres:pw@127.0.0.1:5432/postgres \\
        python backend/tests/test_backup_pg.py

With BACKUP_TEST_RESTORE_DSN (an empty database) it also restores the dump
and compares row counts table by table.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools"))

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


OBJECTS = {
    "documents": {"p1/licence.pdf": b"%PDF-1.4 a", "p1/j9/scan.pdf": b"%PDF-1.4 b" * 40},
    "job-photos": {**{f"p1/j9/{i:03d}.jpg": bytes([i]) * (50 + i) for i in range(5)},
                   "p2/x.jpg": b"\xff\xd8", "../escape.jpg": b"evil"},
}
calls = []


class FakeStorage(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):  # list one folder level, paginated
        bucket = self.path.rsplit("/", 1)[-1]
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        calls.append(("list", bucket, body["prefix"], body["offset"]))
        prefix, seen, out = body["prefix"], set(), []
        for key in sorted(OBJECTS.get(bucket, {})):
            if prefix and not key.startswith(prefix + "/"):
                continue
            rest = key[len(prefix) + 1:] if prefix else key
            if "/" in rest and not rest.startswith("../"):
                d = rest.split("/", 1)[0]
                if d not in seen:
                    seen.add(d)
                    out.append({"name": d, "id": None, "metadata": None})
            else:
                out.append({"name": rest, "id": "1", "metadata": {"size": len(OBJECTS[bucket][key])}})
        data = json.dumps(out[body["offset"]:body["offset"] + body["limit"]]).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        _, _, _, _, bucket, key = self.path.split("/", 5)
        calls.append(("get", bucket, key))
        data = OBJECTS.get(bucket, {}).get(key)
        self.send_response(200 if data is not None else 404)
        self.end_headers()
        if data is not None:
            self.wfile.write(data)


srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeStorage)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["SUPABASE_URL"] = f"http://127.0.0.1:{srv.server_address[1]}"
os.environ["SUPABASE_SERVICE_KEY"] = "test-key"

import backup_pg as B  # noqa: E402
from services import storage  # noqa: E402

print("── the password never reaches the command line ──")
clean, env = B.split_dsn("postgresql://postgres.ref:s3cr%40t@db.example.co:5432/postgres?sslmode=require")
check("s3cr" not in clean and env == {"PGPASSWORD": "s3cr@t"}, f"{clean} + PGPASSWORD")
check(clean.endswith("?sslmode=require"), "query parameters are kept")
try:
    B.split_dsn("postgresql://u:p@aws-0-eu-central-1.pooler.supabase.com:6543/postgres")
    check(False, "the transaction pooler is refused")
except SystemExit as e:
    check("5432" in str(e), "the transaction pooler is refused, and the message names the port to use")

print("\n── listing walks folders and pages ──")


async def collect():
    return [o async for o in storage.list_objects("job-photos", page=2)]

listed = asyncio.run(collect())
keys = sorted(o["key"] for o in listed)
check("p1/j9/004.jpg" in keys and "p2/x.jpg" in keys, f"nested keys found ({len(keys)})")
check(any(c[0] == "list" and c[3] > 0 for c in calls), "a second page was requested")

print("\n── mirror: everything once, nothing twice, nothing outside the folder ──")
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp)
    res = asyncio.run(B.mirror_storage(out, ["documents", "job-photos"]))
    check(res["documents"]["fetched"] == 2 and not res["documents"]["errors"], "documents mirrored")
    check((out / "storage/documents/p1/j9/scan.pdf").read_bytes() == OBJECTS["documents"]["p1/j9/scan.pdf"],
          "bytes are identical")
    check(res["job-photos"]["fetched"] == 6, "six photos fetched")
    check(any("unsafe key" in e for e in res["job-photos"]["errors"]), "a ../ key is refused and reported")
    check(not (out / "storage/escape.jpg").exists() and not (out / "escape.jpg").exists(), "nothing escaped")
    gets = sum(1 for c in calls if c[0] == "get")
    again = asyncio.run(B.mirror_storage(out, ["documents", "job-photos"]))
    check(again["documents"]["skipped"] == 2 and again["job-photos"]["fetched"] == 0, "a second run skips them")
    check(sum(1 for c in calls if c[0] == "get") == gets, "and downloads nothing")

    print("\n── the command as a cron job would run it ──")
    r = subprocess.run([sys.executable, str(BACKEND / "tools" / "backup_pg.py"), "--out", tmp, "--skip-db",
                        "--buckets", "documents"], capture_output=True, text=True,
                       env={**os.environ, "DATABASE_URL": ""})
    check(r.returncode == 0, f"exit 0 when every part succeeded ({r.stderr.strip()[:120]})")
    manifests = sorted((out / "manifests").glob("*.json"))
    check(manifests and json.loads(manifests[-1].read_text())["storage"]["documents"]["objects"] == 2,
          "a manifest records it")
    r = subprocess.run([sys.executable, str(BACKEND / "tools" / "backup_pg.py"), "--out", tmp, "--skip-storage"],
                       capture_output=True, text=True, env={**os.environ, "DATABASE_URL": ""})
    check(r.returncode == 1 and "DATABASE_URL" in r.stderr, "exit 1, with the reason, when a part cannot run")
    bogus = Path(tmp) / "not-a-dump.dump"
    bogus.write_bytes(b"not a dump")
    r = subprocess.run([sys.executable, str(BACKEND / "tools" / "backup_pg.py"), "--verify", str(bogus)],
                       capture_output=True, text=True)
    check(r.returncode == 1 and r.stderr.startswith("ERROR") and "Traceback" not in r.stderr,
          "--verify on a bad file: exit 1 and one line, not a traceback")

dsn = os.environ.get("BACKUP_TEST_DSN")
if dsn:
    print("\n── a real dump ──")
    with tempfile.TemporaryDirectory() as tmp:
        info = B.dump_database(dsn, Path(tmp), "test", os.environ.get("PG_DUMP", "pg_dump"))
        check(info["tables"] > 0 and len(info["sha256"]) == 64, f"{info['tables']} tables, sha256 recorded")
        dump = Path(tmp) / info["file"]
        check(not list(Path(tmp).rglob("*.partial")), "no partial file left behind")
        target = os.environ.get("BACKUP_TEST_RESTORE_DSN")
        if target:
            got = B.restore(dump, target)
            check(got["restored_tables"] == info["tables"], f"restored {got['restored_tables']} tables")

            def counts(d):
                clean, extra = B.split_dsn(d)
                q = ("select string_agg(t, ',' order by t) from (select table_name || '=' || "
                     "(xpath('/row/c/text()', query_to_xml('select count(*) as c from public.' || "
                     "quote_ident(table_name), false, true, '')))[1]::text as t "
                     "from information_schema.tables where table_schema = 'public' "
                     "and table_type = 'BASE TABLE') s")
                return subprocess.run(["psql", "-X", "-tA", "-d", clean, "-c", q], env={**os.environ, **extra},
                                      capture_output=True, text=True, check=True).stdout.strip()
            check(counts(dsn) == counts(target), "every table has the same row count after restore")
else:
    print("\n(database checks skipped: BACKUP_TEST_DSN not set)")

srv.shutdown()
print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
for f in fails:
    print("  ·", f)
sys.exit(1 if fails else 0)
