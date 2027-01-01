"""Shared by the B5-JOBS database tests: the app, sign-up, fake mail."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
os.environ.setdefault("JWT_SECRET", "b5-local-only-not-a-secret")
os.environ["REGISTRATION_MODE"] = "open"
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ["ADMIN_EMAILS"] = f"b5-owner-{PID}@b5-local.example.com"
os.environ["FRONTEND_URL"] = "https://app.b5.test"
os.environ["PURGE_SECRET"] = "b5-local-purge-not-a-secret"
os.environ["MAIL_FROM"] = "no-reply@mail.b5.test"
for k in ("TURNSTILE_SITE_KEY", "RESEND_API_KEY", "SMTP_HOST", "DOC_MAIL_MAX_PER_HOUR", "VERCEL"):
    os.environ.pop(k, None)

import logging  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import mailer  # noqa: E402

PW = "Sichergenug!23"
CRON = {"Authorization": "Bearer " + os.environ["PURGE_SECRET"]}
NIL = "00000000-0000-0000-0000-000000000000"
fails: list[str] = []
OUTBOX: list[dict] = []
MODE = {"configured": True, "result": mailer.SENT, "n": 0}


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def _deliver(*, to, subject, text, reply_to=None, idempotency_key=None,
                   attachments=None, headers=None, from_name=None, sender=None):
    MODE["n"] += 1
    # The sign-up's confirmation mail goes through here too: only the mails
    # of document_mail (their own key) are counted.
    if str(idempotency_key or "").startswith("doc-"):
        OUTBOX.append({"to": to, "subject": subject, "text": text, "reply_to": reply_to,
                       "attachments": list(attachments or [])})
    if MODE["result"] == mailer.SENT:
        return mailer.Result(mailer.SENT, provider="resend", provider_id=f"re_{PID}_{MODE['n']}")
    return mailer.Result(MODE["result"], provider="resend", error="resend 422 validation_error")


mailer.deliver = _deliver
mailer.configured = lambda: MODE["configured"]


def detail(r):
    try:
        return json.dumps(r.json())[:240]
    except Exception:  # noqa: BLE001
        return r.text[:240]


def code(r):
    try:
        return r.json()["detail"]["code"]
    except Exception:  # noqa: BLE001
        return None


def key():
    return uuid.uuid4().hex


class Db:
    def __init__(self, c):
        self.c = c

    def ex(self, sql, *a):
        return self.c.portal.call(pg.execute, sql, *a)

    def q(self, sql, *a):
        return self.c.portal.call(pg.fetch, sql, *a)

    def val(self, sql, *a):
        return self.c.portal.call(pg.fetchval, sql, *a)


class As:
    """One signed-in browser on the shared client (one event loop)."""

    def __init__(self, c, tag):
        self.c, self.email = c, f"b5-{tag}-{PID}@b5-local.example.com"
        c.cookies.clear()
        r = c.post("/api/auth/register", json={
            "email": self.email, "password": PW, "name": f"Inhaber {tag}",
            "accepted_terms": True, "accepted_privacy": True})
        assert r.status_code == 201, detail(r)
        r = c.post("/api/auth/onboarding", json={
            "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
            "contact_person": f"Inhaber {tag}", "company_name": f"Heizung {tag.title()} {PID}",
            "lang": "de", "trades": ["plumbing"]})
        assert r.status_code < 400, detail(r)
        c.cookies.clear()
        r = c.post("/api/auth/login", json={"email": self.email, "password": PW})
        assert r.status_code < 400, detail(r)
        self.cookies = dict(c.cookies)
        self.pro = Db(c).val("select p.id::text from pro_profiles p join users u on u.id = p.user_id "
                             "where u.email = $1", self.email)
        Db(c).ex("update users set is_email_verified = true where email = $1", self.email)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call

    def customer(self, name, email=None, phone=None):
        body = {"name": name, "type": "private", "address": "Teststraße 1", "postal_code": "1010",
                "city": "Wien", "country": "AT", "force": True}
        if email:
            body["email"] = email
        if phone:
            body["phone"] = phone
        r = self.post("/api/customers", json=body)
        assert r.status_code < 400, detail(r)
        d = r.json()
        return (d.get("customer") or d)["id"]


def finish() -> int:
    print("\nALL OK" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
    return 1 if fails else 0
