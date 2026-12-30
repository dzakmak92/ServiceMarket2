#!/usr/bin/env bash
# Run the database tests (backend/tests/*_db.py), each on a fresh copy of a
# database that has every migration applied.
#
#   DATABASE_URL='postgresql://postgres@127.0.0.1:5432/postgres?sslmode=disable' \
#     bash backend/tools/run_db_tests.sh                       # every *_db.py
#   ... bash backend/tools/run_db_tests.sh tests/test_plans_db.py   # just these
#
# DATABASE_URL names a Postgres 16 server and a database on it to connect to
# for administration (usually `postgres`), as a role that may create
# databases and roles. Nothing in that database is touched. The script:
#
#   1. creates a template database named smdbt_<pid>_<n>_tmpl with what a
#      Supabase project has before migration 001 (schemas `extensions` and
#      `storage`, pg_trgm, a stub storage.buckets, the roles anon,
#      authenticated and service_role), then applies backend/db/migrations
#      in order with backend/tools/migrate.py;
#   2. for every test file creates its own database from that template (the
#      region-rates test gets backend/tools/seed_pg.py first), runs the file
#      with DATABASE_URL pointing at it, and drops it again;
#   3. drops the template, and exits 1 if any test failed (or 2 if the setup
#      did), after printing "db tests: N/M passed".
#
# A test passes when it exits 0 (the *_db.py files print ALL OK / ALL PASS
# and exit 1 on a failure; without DATABASE_URL they skip themselves).
#
# Only a local server by default: the script creates and drops databases and
# creates roles, which has no business on a shared or production server. The
# check fails closed (see below; tests/test_run_db_tests_guard.py). Set
# DB_TESTS_ALLOW_REMOTE=1 for a disposable remote one.
#
# Environment: PYTHON (default python3), DB_TEST_TIMEOUT seconds per file
# (default 300), DB_TESTS_LOG_DIR to keep every test's output there,
# DB_TESTS_VERBOSE=1 to print every test's output, not only a failure's.
# .github/workflows/build.yml runs this against a Postgres 16 service.

set -u -o pipefail

: "${DATABASE_URL:?set DATABASE_URL to a Postgres server you may create databases on}"
PYTHON=${PYTHON:-python3}
TIMEOUT=${DB_TEST_TIMEOUT:-300}
REPO=$(cd "$(dirname "$0")/../.." && pwd)
ADMIN_URL=$DATABASE_URL
TAG="smdbt_$$_${RANDOM}"
TEMPLATE="${TAG}_tmpl"

# ── local only, failing closed ─────────────────────────────────────────
# Every place libpq takes a server from is looked at: the URL's host, the
# host / hostaddr / service in its query, and PGHOST / PGHOSTADDR /
# PGSERVICE. A URL without a host is refused unless a socket directory is
# named (host=/run/postgresql, or PGHOST=/run/postgresql), and a service
# name is refused because what it names cannot be seen from here. If the
# check itself cannot run (no $PYTHON), nothing runs.
guard=$("$PYTHON" - "$ADMIN_URL" <<'PY'
import os
import sys
from urllib.parse import parse_qs, urlsplit

LOCAL = {"localhost", "127.0.0.1", "::1"}


def local(value):
    # A comma-separated list (libpq tries each): every entry must be local.
    parts = [p.strip() for p in value.split(",")]
    return all(p in LOCAL or p.startswith("/") for p in parts) and all(parts)


try:
    u = urlsplit(sys.argv[1])
    query = {k.lower(): v for k, v in parse_qs(u.query, keep_blank_values=True).items()}
    hostname = u.hostname or ""
except ValueError as exc:
    print(f"DATABASE_URL cannot be read ({exc})")
    sys.exit(3)
if u.scheme not in ("postgres", "postgresql"):
    print(f"DATABASE_URL is not a postgresql:// URL ('{u.scheme}')")
    sys.exit(3)
problems = []
if "service" in query or os.environ.get("PGSERVICE"):
    problems.append("a service name (service= or PGSERVICE) names a server this script cannot check")
for key in ("host", "hostaddr"):
    for v in query.get(key, []):
        if not local(v):
            problems.append(f"{key}={v} in the URL")
if os.environ.get("PGHOSTADDR") and not local(os.environ["PGHOSTADDR"]):
    problems.append(f"PGHOSTADDR={os.environ['PGHOSTADDR']}")
if hostname:
    if not local(hostname):
        problems.append(f"host '{hostname}'")
else:
    pghost = os.environ.get("PGHOST", "")
    if not query.get("host") and not pghost:
        problems.append("no host in the URL and no socket directory named (add ?host=/path/to/socket-dir)")
    elif pghost and not local(pghost):
        problems.append(f"PGHOST={pghost}")
print("; ".join(dict.fromkeys(problems)))
sys.exit(3 if problems else 0)
PY
)
rc=$?
if [ "$rc" = 3 ]; then
  if [ "${DB_TESTS_ALLOW_REMOTE:-}" != 1 ]; then
    echo "run_db_tests: refusing to create databases: $guard (not local); set DB_TESTS_ALLOW_REMOTE=1 for a disposable server"
    exit 2
  fi
elif [ "$rc" != 0 ]; then
  echo "run_db_tests: could not check that DATABASE_URL is local ($PYTHON failed, exit $rc); nothing was run"
  exit 2
fi

command -v psql >/dev/null || { echo "run_db_tests: psql is needed (postgresql-client)"; exit 2; }

# The URL of another database on the same server: same user, host, port and
# query (sslmode), another path. The password is never printed.
url_for() {
  "$PYTHON" -c 'import sys
from urllib.parse import urlsplit, urlunsplit
u = urlsplit(sys.argv[1])
print(urlunsplit(u._replace(path="/" + sys.argv[2])))' "$ADMIN_URL" "$1"
}

PSQL=(psql -X -q -v ON_ERROR_STOP=1)
admin() { "${PSQL[@]}" "$ADMIN_URL" "$@"; }

LOG_DIR=${DB_TESTS_LOG_DIR:-}
KEEP_LOGS=1
if [ -z "$LOG_DIR" ]; then
  LOG_DIR=$(mktemp -d "${TMPDIR:-/tmp}/smdbt.XXXXXX")
  KEEP_LOGS=0
fi
mkdir -p "$LOG_DIR"

CURRENT=""
cleanup() {
  [ -n "$CURRENT" ] && admin -c "drop database if exists \"$CURRENT\" with (force)" >/dev/null 2>&1
  admin -c "drop database if exists \"$TEMPLATE\" with (force)" >/dev/null 2>&1
  if [ "$KEEP_LOGS" = 0 ]; then
    rm -f "$LOG_DIR"/*.txt
    rmdir "$LOG_DIR" 2>/dev/null
  fi
  return 0
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# ── 1. the template ────────────────────────────────────────────────────
echo "run_db_tests: building $TEMPLATE"
admin -c "create database \"$TEMPLATE\" encoding 'UTF8' lc_collate 'C.UTF-8' lc_ctype 'C.UTF-8' template template0" \
  || { echo "run_db_tests: could not create the template database"; exit 2; }
admin \
  -c "do \$\$ begin create role anon nologin; exception when duplicate_object then null; end \$\$" \
  -c "do \$\$ begin create role authenticated nologin; exception when duplicate_object then null; end \$\$" \
  -c "do \$\$ begin create role service_role nologin bypassrls; exception when duplicate_object then null; end \$\$" \
  || { echo "run_db_tests: could not create the Supabase roles"; exit 2; }
"${PSQL[@]}" "$(url_for "$TEMPLATE")" -c "
  create schema extensions;
  create schema storage;
  create extension pg_trgm with schema extensions;
  create table storage.buckets (id text primary key, name text, public boolean,
                                file_size_limit bigint, allowed_mime_types text[]);
  alter database \"$TEMPLATE\" set search_path = public, extensions;" \
  || { echo "run_db_tests: could not prepare the template database"; exit 2; }

if ! (cd "$REPO" && DATABASE_URL="$(url_for "$TEMPLATE")" "$PYTHON" backend/tools/migrate.py --yes \
        >"$LOG_DIR/migrate.txt" 2>&1); then
  echo "run_db_tests: migrations failed:"
  tail -n 30 "$LOG_DIR/migrate.txt"
  exit 2
fi
echo "run_db_tests: $(grep -c '^applied' "$LOG_DIR/migrate.txt") migrations applied"

# ── 2. every test on its own copy ──────────────────────────────────────
cd "$REPO/backend" || exit 2
if [ "$#" -gt 0 ]; then
  tests=()
  for t in "$@"; do tests+=("${t#backend/}"); done
else
  tests=(tests/*_db.py)
fi

n=0; failed=0
for f in "${tests[@]}"; do
  n=$((n + 1))
  name=$(basename "$f" .py)
  CURRENT="${TAG}_${n}"
  log="$LOG_DIR/$name.txt"
  url=$(url_for "$CURRENT")
  started=$SECONDS
  rc=0
  if ! admin -c "create database \"$CURRENT\" template \"$TEMPLATE\"" >"$log" 2>&1; then
    rc=2
  elif case "$f" in *region_rates*) true;; *) false;; esac \
       && ! (cd "$REPO" && DATABASE_URL="$url" "$PYTHON" backend/tools/seed_pg.py >>"$log" 2>&1); then
    echo "seed_pg.py failed" >>"$log"; rc=2
  else
    DATABASE_URL="$url" timeout "$TIMEOUT" "$PYTHON" "$f" >>"$log" 2>&1; rc=$?
  fi
  admin -c "drop database if exists \"$CURRENT\" with (force)" >/dev/null 2>&1
  CURRENT=""
  if [ "$rc" = 0 ]; then
    echo "ok   $f ($((SECONDS - started)) s)"
    [ "${DB_TESTS_VERBOSE:-}" = 1 ] && cat "$log"
  else
    failed=$((failed + 1))
    [ "$rc" = 124 ] && echo "timed out after $TIMEOUT s" >>"$log"
    echo "FAIL $f (exit $rc, $((SECONDS - started)) s) — last lines:"
    grep -v '^\s*$' "$log" | tail -n 30 | sed 's/^/     /'
  fi
done

echo "db tests: $((n - failed))/$n passed"
[ "$KEEP_LOGS" = 1 ] && echo "run_db_tests: output of every test in $LOG_DIR"
[ "$failed" = 0 ] || exit 1
exit 0
