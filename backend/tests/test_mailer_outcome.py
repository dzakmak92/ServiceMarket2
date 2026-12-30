"""mailer.send_status(): whether a failed send certainly did not go out.

Campaign e-mail must not go to a business twice. A claim is given back only
when the provider certainly refused the message; a timeout or a 5xx may have
delivered it, so the claim stays ('unclear') and a retry goes out only under
the same idempotency key (Resend's Idempotency-Key header). Also here: the
consented address is one of a business's own identifiers for the block list.
"""
import asyncio
import smtplib

from services import mailer
from services import prospect_guard as guard


def _resend(monkeypatch, status=200, exc=None):
    import httpx
    calls = []

    class Resp:
        status_code = status

        def json(self):
            return {"name": "x"}

    class Client:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            calls.append(headers)
            if exc:
                raise exc
            return Resp()

    monkeypatch.setenv("RESEND_API_KEY", "test-key-not-real")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return calls


def run(**kw):
    return asyncio.run(mailer.send_status(to="kunde@example.at", subject="S", text="T", **kw))


def test_resend_accepts_and_carries_the_idempotency_key(monkeypatch):
    calls = _resend(monkeypatch)
    assert run(idempotency_key="claim-1") == mailer.SENT
    assert calls[0]["Idempotency-Key"] == "claim-1"
    assert run() == mailer.SENT and "Idempotency-Key" not in calls[1]
    assert mailer.idempotent() is True


def test_resend_errors_split_into_refused_and_unclear(monkeypatch):
    for status, want in ((400, mailer.REFUSED), (403, mailer.REFUSED), (422, mailer.REFUSED),
                         (429, mailer.REFUSED), (408, mailer.UNCLEAR), (409, mailer.UNCLEAR),
                         (500, mailer.UNCLEAR), (503, mailer.UNCLEAR)):
        _resend(monkeypatch, status=status)
        assert run() == want, status
        assert mailer.resend_outcome(status) == want


def test_resend_no_connection_is_refused_a_read_timeout_is_unclear(monkeypatch):
    import httpx
    _resend(monkeypatch, exc=httpx.ConnectError("no route"))
    assert run() == mailer.REFUSED
    _resend(monkeypatch, exc=httpx.ReadTimeout("slow"))
    assert run() == mailer.UNCLEAR
    # send() keeps its old meaning: True only when it went out.
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T")) is False


def _smtp(monkeypatch, fail_at=None, exc=None):
    class Box:
        def __init__(self, *a, **kw):
            if fail_at == "connect":
                raise exc

        def __enter__(self):
            return self

        def __exit__(self, *a):
            if fail_at == "close":
                raise exc
            return False

        def starttls(self):
            pass

        def send_message(self, msg):
            if fail_at == "send":
                raise exc

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(smtplib, "SMTP", Box)


def test_smtp_outcomes(monkeypatch):
    _smtp(monkeypatch)
    assert run() == mailer.SENT
    assert mailer.idempotent() is False
    _smtp(monkeypatch, "connect", OSError("refused"))
    assert run() == mailer.REFUSED
    _smtp(monkeypatch, "send", smtplib.SMTPRecipientsRefused({}))
    assert run() == mailer.REFUSED
    _smtp(monkeypatch, "send", smtplib.SMTPDataError(554, b"no"))
    assert run() == mailer.REFUSED
    _smtp(monkeypatch, "send", smtplib.SMTPServerDisconnected("gone"))
    assert run() == mailer.UNCLEAR
    _smtp(monkeypatch, "send", TimeoutError())
    assert run() == mailer.UNCLEAR
    _smtp(monkeypatch, "close", OSError("reset"))
    assert run() == mailer.SENT


def test_no_mailer_is_off(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    assert run() == mailer.OFF


def test_the_consented_address_is_blocked_with_the_business():
    e = guard.objection_entries({"email": "info@zwei.example.at", "email_consent_address": "Chef@Privat.example.at"})
    assert ("email", "info@zwei.example.at") in e and ("email", "chef@privat.example.at") in e
    e = guard.objection_entries({"email": "chef@privat.example.at", "email_consent_address": "chef@privat.example.at"})
    assert e.count(("email", "chef@privat.example.at")) == 1
    e = guard.objection_entries({"email": None, "email_consent_address": "chef@privat.example.at"})
    assert e == [("email", "chef@privat.example.at")]
