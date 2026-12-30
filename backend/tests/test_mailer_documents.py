"""mailer.deliver(): what documents sent by the platform need (W2-DOCS).

Attachments, Reply-To, the business name as display name in front of the
platform sender, only allowlisted extra headers, the provider's message id
recorded, failures with a short reason, and SMTP off the event loop.
"""
import asyncio
import base64
import smtplib
import threading
import time

import pytest

from services import mailer

PDF = b"%PDF-1.4 test document\n%%EOF"


def _att():
    return [mailer.Attachment("Rechnung-RE-2026-1.pdf", PDF, "application/pdf")]


# ── SMTP ───────────────────────────────────────────────────────────────

class _Box:
    seen: list = []
    threads: list = []
    delay = 0.0
    fail = None

    def __init__(self, *a, **kw):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self):
        pass

    def send_message(self, msg):
        _Box.threads.append(threading.current_thread())
        if _Box.delay:
            time.sleep(_Box.delay)
        if _Box.fail:
            raise _Box.fail
        _Box.seen.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    _Box.seen, _Box.threads, _Box.delay, _Box.fail = [], [], 0.0, None
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.invalid")
    monkeypatch.setenv("MAIL_FROM", "no-reply@mail.example.at")
    monkeypatch.setattr(smtplib, "SMTP", _Box)
    return _Box


def test_smtp_carries_the_attachment_reply_to_and_display_name(smtp):
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="Rechnung RE-2026-1", text="Anbei.",
                                   reply_to="betrieb@example.at", attachments=_att(),
                                   from_name="Malerei Müller GmbH"))
    assert r.status == mailer.SENT and r.provider == "smtp"
    msg = smtp.seen[0]
    assert msg["Reply-To"] == "betrieb@example.at"
    assert "Malerei Müller GmbH" in str(msg["From"]) and "no-reply@mail.example.at" in str(msg["From"])
    # The Message-ID we set is the one recorded.
    assert r.message_id and msg["Message-ID"] == r.message_id and r.message_id.endswith("@mail.example.at>")
    parts = [p for p in msg.iter_attachments()]
    assert len(parts) == 1
    assert parts[0].get_filename() == "Rechnung-RE-2026-1.pdf"
    assert parts[0].get_content_type() == "application/pdf"
    assert parts[0].get_content() == PDF
    assert "Anbei." in msg.get_body(("plain",)).get_content()


def test_smtp_runs_in_a_worker_thread_and_the_loop_keeps_going(smtp):
    smtp.delay = 0.3
    ticks = []

    async def ticker():
        for _ in range(5):
            ticks.append(time.monotonic())
            await asyncio.sleep(0.03)

    async def both():
        t0 = time.monotonic()
        res, _ = await asyncio.gather(
            mailer.deliver(to="kunde@example.at", subject="S", text="T"), ticker())
        return res, t0

    res, t0 = asyncio.run(both())
    assert res.status == mailer.SENT
    assert smtp.threads and smtp.threads[0] is not threading.main_thread()
    # The ticker ran while the SMTP conversation was still blocking its thread.
    assert len(ticks) == 5 and ticks[-1] - t0 < 0.3


def test_smtp_failure_is_recorded_with_a_short_reason(smtp):
    smtp.fail = smtplib.SMTPRecipientsRefused({"kunde@example.at": (550, b"no such user")})
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T", attachments=_att()))
    assert r.status == mailer.REFUSED and r.error == "SMTPRecipientsRefused"
    assert "kunde@example.at" not in (r.error or "")
    smtp.fail = smtplib.SMTPServerDisconnected("gone")
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T"))
    assert r.status == mailer.UNCLEAR and r.error == "SMTPServerDisconnected"


def test_only_safe_headers_pass(smtp):
    asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T", headers={
        "List-Unsubscribe": "<https://example.at/u/1>", "Bcc": "x@example.at",
        "X-Entity-Ref-ID": "a\r\nBcc: y@example.at", "From": "boss@example.at"}))
    msg = smtp.seen[0]
    assert msg["List-Unsubscribe"] == "<https://example.at/u/1>"
    assert msg["Bcc"] is None and msg["X-Entity-Ref-ID"] is None
    assert "boss@" not in str(msg["From"])
    # Without headers (every document mail): no List-Unsubscribe at all.
    asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T"))
    assert smtp.seen[1]["List-Unsubscribe"] is None


def test_display_name_cannot_break_the_header(smtp):
    asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T",
                               from_name='Böse "GmbH" <evil@x.at>\r\nBcc: z@x.at'))
    frm = str(smtp.seen[0]["From"])
    assert "evil@x.at>" not in frm.split("<")[-1] and frm.endswith("<no-reply@mail.example.at>")
    assert smtp.seen[0]["Bcc"] is None


def test_too_large_attachments_are_refused_before_sending(smtp):
    big = [mailer.Attachment("x.pdf", b"0" * (mailer.MAX_ATTACHMENT_BYTES + 1))]
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T", attachments=big))
    assert r.status == mailer.REFUSED and r.error == "attachments_too_large" and not smtp.seen


def test_existing_callers_are_unchanged(smtp):
    assert asyncio.run(mailer.send(to="kunde@example.at", subject="S", text="T")) is True
    assert asyncio.run(mailer.send_status(to="kunde@example.at", subject="S", text="T")) == mailer.SENT
    msg = smtp.seen[0]
    assert msg["From"] == "no-reply@mail.example.at" and not list(msg.iter_attachments())


def test_no_mailer_is_off(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T", attachments=_att()))
    assert r.status == mailer.OFF


# ── Resend ─────────────────────────────────────────────────────────────

def _resend(monkeypatch, status=200, body=None):
    import httpx
    sent = []

    class Resp:
        status_code = status

        def json(self):
            return body if body is not None else {"id": "re_123"}

    class Client:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, headers=None, json=None):
            sent.append({"headers": headers, "json": json})
            return Resp()

    monkeypatch.setenv("RESEND_API_KEY", "test-key-not-real")
    monkeypatch.setenv("MAIL_FROM", "no-reply@mail.example.at")
    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return sent


def test_resend_payload_carries_attachment_reply_to_and_name(monkeypatch):
    sent = _resend(monkeypatch)
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T",
                                   reply_to="betrieb@example.at", attachments=_att(),
                                   from_name="Malerei Müller", idempotency_key="doc-1"))
    assert r.status == mailer.SENT and r.provider == "resend" and r.provider_id == "re_123"
    p = sent[0]["json"]
    assert p["reply_to"] == ["betrieb@example.at"]
    assert p["from"] == "Malerei Müller <no-reply@mail.example.at>"
    a = p["attachments"][0]
    assert a["filename"] == "Rechnung-RE-2026-1.pdf" and a["content_type"] == "application/pdf"
    assert base64.b64decode(a["content"]) == PDF
    assert "headers" not in p
    assert sent[0]["headers"]["Idempotency-Key"] == "doc-1"


def test_resend_refusal_is_recorded(monkeypatch):
    _resend(monkeypatch, status=422, body={"name": "validation_error", "message": "to x@y.at"})
    r = asyncio.run(mailer.deliver(to="kunde@example.at", subject="S", text="T"))
    assert r.status == mailer.REFUSED and r.error == "resend 422 validation_error"
    assert "@" not in r.error
