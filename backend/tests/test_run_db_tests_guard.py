"""backend/tools/run_db_tests.sh refuses any server it cannot see is local.

The script creates roles and creates and drops databases, so its local-only
guard must fail closed: every place libpq takes a server from is checked,
and a guard that cannot run stops the script. Nothing here connects to a
database: a refused URL exits 2 before psql is looked for, and an accepted
one is told apart by reaching the psql check with a PATH that has no psql.

Run with: python -m pytest -q backend/tests/test_run_db_tests_guard.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "tools" / "run_db_tests.sh"
BASH = shutil.which("bash")


@pytest.fixture
def bare_path(tmp_path):
    """A PATH with only what the script needs before its psql check."""
    d = tmp_path / "bin"
    d.mkdir()
    for tool in ("dirname",):
        os.symlink(shutil.which(tool), d / tool)
    return str(d)


def run(url, bare_path, python=sys.executable, **env):
    clean = {k: v for k, v in os.environ.items()
             if not k.startswith("PG") and k not in ("DB_TESTS_ALLOW_REMOTE", "DATABASE_URL")}
    clean.update(PATH=bare_path, DATABASE_URL=url, PYTHON=python, **env)
    return subprocess.run([BASH, str(SCRIPT)], env=clean, capture_output=True, text=True, timeout=30)


REMOTE = [
    "postgresql://u@db.prod.example.com/postgres",
    "postgresql:///postgres?host=db.prod.example.com",
    "postgresql://u@127.0.0.1/postgres?host=db.prod.example.com",
    "postgresql://u@localhost/postgres?hostaddr=10.1.2.3",
    "postgresql://u@localhost/postgres?service=prod",
    "postgresql:///postgres",                      # no host and no socket named
    "postgresql://u@127.0.0.1,db.prod.example.com/postgres",
    "mysql://u@127.0.0.1/x",
]


@pytest.mark.skipif(BASH is None, reason="bash")
@pytest.mark.parametrize("url", REMOTE)
def test_a_server_that_is_not_plainly_local_is_refused(url, bare_path):
    r = run(url, bare_path)
    assert r.returncode == 2, (url, r.stdout, r.stderr)
    assert "refusing" in r.stdout, r.stdout
    assert "psql is needed" not in r.stdout, "refused before anything else"


@pytest.mark.skipif(BASH is None, reason="bash")
@pytest.mark.parametrize("env", [{"PGHOST": "db.prod.example.com"}, {"PGSERVICE": "prod"},
                                 {"PGHOSTADDR": "10.1.2.3"}])
def test_the_environment_counts_too(env, bare_path):
    r = run("postgresql:///postgres", bare_path, **env)
    assert r.returncode == 2 and "refusing" in r.stdout, (env, r.stdout)


@pytest.mark.skipif(BASH is None, reason="bash")
def test_a_guard_that_cannot_run_stops_the_script(bare_path):
    r = run("postgresql://u@db.prod.example.com/postgres", bare_path,
            python="/nonexistent/python3", DB_TESTS_ALLOW_REMOTE="1")
    assert r.returncode == 2 and "could not check" in r.stdout, r.stdout


@pytest.mark.skipif(BASH is None, reason="bash")
@pytest.mark.parametrize("url,env", [
    ("postgresql://postgres@127.0.0.1:6791/postgres?sslmode=disable", {}),
    ("postgresql://postgres@localhost/postgres", {}),
    ("postgresql://postgres@[::1]:5432/postgres", {}),
    ("postgresql:///postgres?host=/run/postgresql", {}),
    ("postgresql:///postgres", {"PGHOST": "/var/run/postgresql"}),
    ("postgresql://u@db.example.com/postgres", {"DB_TESTS_ALLOW_REMOTE": "1"}),
])
def test_a_local_server_passes_the_guard(url, env, bare_path):
    r = run(url, bare_path, **env)
    # Past the guard, the next check is psql, which the bare PATH lacks.
    assert r.returncode == 2 and "psql is needed" in r.stdout, (url, r.stdout)
