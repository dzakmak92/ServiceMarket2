"""Password-reset mail: the Resend request, and no token in any log line.

No database, no network: pg and the Resend endpoint are mocked.
Run with: python -m pytest -q backend/tests/test_reset_mail.py
"""
import asyncio
import json
import logging
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes import auth_routes  # noqa: E402
from services import mailer  # noqa: E402

USER = {"id": "33333333-3333-3333-3333-333333333333", "email": "kunde@example.at",
        "name": "Erika"}


def _request():
    return SimpleNamespace(headers={"user-agent": "pytest", "x-forwarded-for": "198.51.100.7"},
                           client=SimpleNamespace(host="127.0.0.1"),
                           base_url="http://testserver/")


@pytest.fixture
def fake_db(monkeypatch):
    stored = []

    async def fetchrow(sql, *args):
        return USER if args and args[0] == USER["email"] else None

    async def fetchval(sql, *args):
        return 0

    async def execute(sql, *args):
        stored.append(args)

    monkeypatch.setattr(auth_routes.pg, "fetchrow", fetchrow)
    monkeypatch.setattr(auth_routes.pg, "fetchval", fetchval)
    monkeypatch.setattr(auth_routes.pg, "execute", execute)
    monkeypatch.setenv("FRONTEND_URL", "https://app.example")
    return stored


def _mock_resend(monkeypatch, status=200):
    sent = []

    def handler(request: httpx.Request):
        sent.append(request)
        # Resend's real refusals can quote an address in the message.
        return httpx.Response(status, json={"id": "re_123"} if status < 300 else
                              {"name": "validation_error",
                               "message": f"You can only send testing emails to "
                                          f"your own email address ({USER['email']})"})

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda *a, **kw: real(*a, transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    return sent


def _forgot(email):
    body = auth_routes.ForgotPasswordIn(email=email)
    return asyncio.run(auth_routes.forgot_password(body, _request()))


def test_resend_request_carries_the_link(monkeypatch, fake_db, caplog):
    sent = _mock_resend(monkeypatch)
    monkeypatch.setenv("MAIL_FROM", "ServiceMarket <no-reply@example.at>")
    caplog.set_level(logging.DEBUG)
    out = _forgot(USER["email"])
    assert out["sent"] is True
    assert len(sent) == 1
    req = sent[0]
    assert str(req.url) == "https://api.resend.com/emails"
    assert req.headers["authorization"] == "Bearer re_test_key"
    payload = json.loads(req.content)
    assert payload["to"] == [USER["email"]]
    assert payload["from"] == "ServiceMarket <no-reply@example.at>"
    m = re.search(r"https://app\.example/reset-password\?token=([\w-]+)", payload["text"])
    assert m, payload["text"]
    token = m.group(1)
    # What is stored is the hash, never the token itself.
    assert any(auth_routes._hash_token(token) in a for a in fake_db)
    assert not any(token in str(a) for a in fake_db)
    assert token not in caplog.text


@pytest.mark.parametrize("mode", ["resend_refuses", "no_mailer"])
def test_failed_delivery_never_logs_the_token(monkeypatch, fake_db, caplog, mode):
    if mode == "resend_refuses":
        sent = _mock_resend(monkeypatch, status=403)
    else:
        sent = []
        monkeypatch.delenv("RESEND_API_KEY", raising=False)
        monkeypatch.delenv("SMTP_HOST", raising=False)
    caplog.set_level(logging.DEBUG)
    out = _forgot(USER["email"])
    unknown = _forgot("niemand@example.at")
    assert out == unknown                       # same answer either way
    assert "reset-password" not in caplog.text
    assert "token=" not in caplog.text
    assert USER["email"] not in caplog.text     # nor the address
    assert "could not be sent" in caplog.text   # but the failure is visible
    if mode == "resend_refuses":
        token = re.search(r"token=([\w-]+)", json.loads(sent[0].content)["text"]).group(1)
        assert token not in caplog.text


def test_mailer_send_without_backend_logs_subject_only(monkeypatch, caplog):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    caplog.set_level(logging.DEBUG)
    ok = asyncio.run(mailer.send(to="x@example.at", subject="S", text="secret-body"))
    assert ok is False
    assert "secret-body" not in caplog.text and "x@example.at" not in caplog.text


def test_smtp_failure_does_not_log_the_recipient(monkeypatch, caplog):
    import smtplib

    class Refusing:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def send_message(self, msg):
            raise smtplib.SMTPRecipientsRefused({"x@example.at": (550, b"no such user")})

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(smtplib, "SMTP", Refusing)
    caplog.set_level(logging.DEBUG)
    assert asyncio.run(mailer.send(to="x@example.at", subject="S", text="b")) is False
    assert "x@example.at" not in caplog.text
    assert "SMTPRecipientsRefused" in caplog.text
