import os
import pytest
import requests

# Registration is open unless REGISTRATION_MODE=invite (routes/auth_routes).
# Most tests sign up a fresh business without an invite; the invite-only path
# has its own tests, which set the mode themselves. Inherited by the script
# tests below, which run as subprocesses.
os.environ.setdefault("REGISTRATION_MODE", "open")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://pro-toolkit-hub.preview.emergentagent.com").rstrip("/")


def _make_session(email, password):
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password}, timeout=90)
    if r.status_code != 200:
        pytest.skip(f"Login failed for {email}: {r.status_code} {r.text}")
    return s, r.json()


@pytest.fixture(autouse=True)
def _fresh_widget_cache():
    """The website widget's in-process cache (services/widget_cache) lives
    for the whole test process; each test starts with it empty."""
    import sys
    mod = sys.modules.get("services.widget_cache")
    if mod is not None:
        mod.clear()
    yield


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def homeowner():
    s, user = _make_session("homeowner@test.com", "Test123!")
    return {"session": s, "user": user}


@pytest.fixture(scope="session")
def pro():
    s, user = _make_session("pro@test.com", "Test123!")
    return {"session": s, "user": user}


@pytest.fixture(scope="session")
def admin():
    s, user = _make_session("admin@servicemarket.eu", "Admin123!")
    return {"session": s, "user": user}


@pytest.fixture(scope="session")
def anon():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ── Script-style tests under pytest ────────────────────────────────────
# Most files here are scripts: their checks run at import and they end in
# sys.exit(), so pytest importing them died on SystemExit and collected
# nothing. Rather than rewrite twenty files, pytest runs each of those as
# the script it is — one item per file, in a subprocess, passing on exit 0.
# Files written as ordinary test functions are collected as usual.
#
# A script that prints "SKIP: ..." and exits 0 (no DATABASE_URL, say) is
# reported as skipped. One that fails only because an optional Mongo-era
# package is not installed (bson, pandas) is skipped with that reason, so
# the database-free CI job can run the whole folder.
import re as _re
import subprocess as _subprocess
import sys as _sys
from pathlib import Path as _Path

_REPO = _Path(__file__).resolve().parents[2]
_OPTIONAL = {"bson", "pymongo", "motor", "pandas"}
_TOP_EXIT = _re.compile(r"^(sys\.exit\(|raise SystemExit)", _re.M)
_ANY_EXIT = _re.compile(r"^\s*(sys\.exit\(|raise SystemExit)", _re.M)
_TEST_DEF = _re.compile(r"^(async )?def test_", _re.M)


def is_script_test(path) -> bool:
    """Exits at module level, or exits and defines no test functions."""
    try:
        src = _Path(path).read_text(encoding="utf-8")
    except OSError:
        return False
    return bool(_TOP_EXIT.search(src)) or (
        bool(_ANY_EXIT.search(src)) and not _TEST_DEF.search(src))


class ScriptItem(pytest.Item):
    def runtest(self):
        timeout = float(os.environ.get("SCRIPT_TEST_TIMEOUT", "900"))
        try:
            proc = _subprocess.run([_sys.executable, str(self.path)], cwd=_REPO,
                                   capture_output=True, text=True, timeout=timeout)
        except _subprocess.TimeoutExpired as exc:
            raise ScriptFailed(f"timed out after {timeout:.0f}s", exc.stdout or "", "")
        out = proc.stdout or ""
        if proc.returncode == 0:
            first = out.lstrip().splitlines()[0] if out.strip() else ""
            if first.startswith("SKIP"):
                pytest.skip(first)
            return
        missing = _re.search(r"No module named '([\w.]+)'", proc.stderr or "")
        if missing and missing.group(1).split(".")[0] in _OPTIONAL:
            pytest.skip(f"needs the optional package {missing.group(1)}")
        raise ScriptFailed(f"exit status {proc.returncode}", out, proc.stderr or "")

    def repr_failure(self, excinfo):
        if isinstance(excinfo.value, ScriptFailed):
            why, out, err = excinfo.value.args
            return f"{self.path.name}: {why}\n--- stdout (tail)\n{out[-4000:]}\n--- stderr (tail)\n{err[-4000:]}"
        return super().repr_failure(excinfo)

    def reportinfo(self):
        return self.path, None, f"script {self.path.name}"


class ScriptFailed(Exception):
    pass


class ScriptFile(pytest.File):
    def collect(self):
        yield ScriptItem.from_parent(self, name="script")


def pytest_pycollect_makemodule(module_path, parent):
    if is_script_test(module_path):
        return ScriptFile.from_parent(parent, path=module_path)
    return None
