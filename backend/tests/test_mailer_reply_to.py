"""mailer.send(reply_to=...): the Reply-To header on both backends.

Campaign mail is answered to the sender from the campaign settings, and a
call-back mail to the admins is answered straight to the business. Callers
that pass no reply_to get exactly the message they got before.
"""
import asyncio
import json

from services import mailer


def test_clean_reply_to_accepts_one_plain_address_only():
    assert mailer.clean_reply_to(" office@example.at ") == "office@example.at"
    for bad in (None, "", "kein-at", "a@b", "a@b.at\r\nBcc: x@y.at", "a@b.at, c@d.at",
                "Name <a@b.at>", "a b@c.at", "a@@b.at", "@b.at"):
        assert mailer.clean_reply_to(bad) is None, bad


def test_smtp_message_sets_reply_to_only_when_given():
    msg = mailer.smtp_message(to="kunde@example.at", subject="S", text="T", reply_to="absender@example.at")
    assert msg["Reply-To"] == "absender@example.at"
    assert msg["To"] == "kunde@example.at"
    plain = mailer.smtp_message(to="kunde@example.at", subject="S", text="T")
    assert plain["Reply-To"] is None


def test_resend_payload_sets_reply_to_only_when_given():
    p = mailer.resend_payload(to="kunde@example.at", subject="S", text="T", reply_to="absender@example.at")
    assert p["reply_to"] == ["absender@example.at"] and p["to"] == ["kunde@example.at"]
    assert "reply_to" not in mailer.resend_payload(to="kunde@example.at", subject="S", text="T")


def test_send_over_smtp_carries_the_header(monkeypatch):
    import smtplib
    seen = []

    class Box:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self):
            pass

        def send_message(self, msg):
            seen.append(msg)

    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(smtplib, "SMTP", Box)
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T",
                                   reply_to="absender@example.at")) is True
    assert seen[0]["Reply-To"] == "absender@example.at"
    # A broken address is left out, the mail still goes.
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T",
                                   reply_to="x@y.at\nBcc: z@y.at")) is True
    assert seen[1]["Reply-To"] is None and seen[1]["Bcc"] is None
    # Existing callers, without the parameter, are unchanged.
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T")) is True
    assert seen[2]["Reply-To"] is None


def test_send_over_resend_carries_reply_to(monkeypatch):
    import httpx
    sent = []

    class Resp:
        status_code = 200

        def json(self):
            return {}

    class Client:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            sent.append(json)
            return Resp()

    monkeypatch.setenv("RESEND_API_KEY", "test-key-not-real")
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T",
                                   reply_to="absender@example.at")) is True
    assert sent[0]["reply_to"] == ["absender@example.at"]
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T")) is True
    assert "reply_to" not in sent[1]
    json.dumps(sent)  # plain JSON, as Resend expects
