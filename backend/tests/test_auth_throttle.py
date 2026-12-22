"""Login throttling keys and timing equalisation. No database needed.

Run with: python -m pytest -q backend/tests/test_auth_throttle.py
"""
import fnmatch
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auth  # noqa: E402
from routes import auth_routes  # noqa: E402


def _ms(fn):
    a = time.perf_counter()
    fn()
    return (time.perf_counter() - a) * 1000


def test_unknown_account_costs_a_bcrypt_round():
    real = auth.hash_password("Correct-horse-1")
    known = min(_ms(lambda: auth.verify_password("wrong", real)) for _ in range(3))
    for missing in ("", "!", None):
        t = min(_ms(lambda: auth.verify_password("wrong", missing)) for _ in range(3))
        assert t > known * 0.5, (missing, t, known)
        assert auth.verify_password("wrong", missing) is False
    assert auth.verify_password("Correct-horse-1", real) is True


def test_three_counters_and_their_cleanup_patterns():
    keys = auth_routes._throttle_keys("203.0.113.9", "a@b.at")
    names = [k for k, _ in keys]
    assert names == ["login_attempt:203.0.113.9:a@b.at",
                     "login_attempt:email:a@b.at",
                     "login_attempt:ip:203.0.113.9"]
    limits = [n for _, n in keys]
    assert limits[0] < limits[1] < limits[2]
    # The daily sweep deletes `login_attempt:%`; a reset or an erasure
    # deletes `login_attempt:%:{email}` — the per-ip counter must survive it.
    assert all(fnmatch.fnmatch(k, "login_attempt:*") for k in names)
    per_email = [k for k in names if fnmatch.fnmatch(k, "login_attempt:*:a@b.at")]
    assert per_email == names[:2]
    assert auth_routes._throttle_keys(None, "a@b.at")[2][0] == "login_attempt:ip:unknown"
