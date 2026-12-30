"""The pure parts of documents sent by the platform (W2-DOCS): the Resend
webhook signature and services/document_mail's compose and checks. The
routes and the database are in test_document_mail_db.py.
"""
import base64

import pytest

from services import document_mail as dm
from services import resend_webhook as rw


# ── the Resend webhook signature ───────────────────────────────────────

SECRET = "whsec_" + base64.b64encode(b"local-test-signing-key-32-bytes!").decode()


def test_webhook_signature():
    body = b'{"type":"email.bounced","data":{"email_id":"re_123"}}'
    now = 1_800_000_000
    h = {"svix-id": "msg_1", "svix-timestamp": str(now),
         "svix-signature": rw.sign(SECRET, "msg_1", str(now), body)}
    assert rw.verify(SECRET, h, body, now=now)
    # several signatures, one valid (secret rotation)
    assert rw.verify(SECRET, {**h, "svix-signature": "v1,AAAA " + h["svix-signature"]}, body, now=now)
    assert not rw.verify(SECRET, h, body + b" ", now=now)
    assert not rw.verify(SECRET, h, body, now=now + 3600)          # stale: a replay
    assert not rw.verify(None, h, body, now=now)                   # no secret: nothing passes
    assert not rw.verify(SECRET, {**h, "svix-signature": ""}, body, now=now)
    assert not rw.verify("whsec_" + base64.b64encode(b"another-key").decode(), h, body, now=now)


def test_webhook_detail_has_no_address():
    ev = {"type": "email.bounced", "data": {"email_id": "re_1", "to": ["kunde@example.at"],
                                            "bounce": {"type": "Permanent", "subType": "General",
                                                       "message": "kunde@example.at unknown"}}}
    assert rw.detail_of(ev) == "bounce: Permanent/General"
    assert rw.detail_of({"type": "email.complained", "data": {}}) == "complaint"


# ── document_mail, the pure parts ──────────────────────────────────────

def _doc(**kw):
    base = dict(kind="invoice", pro_id="p", doc_id="d", label="Rechnung", number="RE-1",
                to="kunde@example.at", business="Malerei Müller", reply_to="betrieb@example.at",
                subject="Rechnung RE-1", text="Guten Tag,\n\nanbei.", attachment_name="Rechnung-RE-1.pdf")
    base.update(kw)
    return dm.Doc(**base)


def test_compose_is_what_goes_out(monkeypatch):
    monkeypatch.setenv("MAIL_FROM", "no-reply@mail.example.at")
    m = dm.compose(_doc(), "Betreff", "Text\n")
    assert m["from"] == "Malerei Müller <no-reply@mail.example.at>"
    assert m["reply_to"] == "betrieb@example.at" and m["to"] == "kunde@example.at"
    assert m["text"].startswith("Text\n\n-- \nGesendet über ServiceMarket im Auftrag von Malerei Müller.")
    assert "Antworten auf diese E-Mail gehen an betrieb@example.at." in m["text"]
    assert m["attachment"]["filename"] == "Rechnung-RE-1.pdf"


def test_subject_and_text_are_checked():
    assert dm.clean_subject("  Rechnung\r\nBcc: x  ") == "Rechnung Bcc: x"
    for bad in ("", "   ", "x" * (dm.MAX_SUBJECT + 1)):
        with pytest.raises(dm.Refused) as e:
            dm.clean_subject(bad)
        assert e.value.code == "bad_subject" and e.value.status == 422
    assert dm.clean_text("a\r\nb\x07") == "a\nb"
    with pytest.raises(dm.Refused):
        dm.clean_text("  \n ")


def test_formatting():
    assert dm.eur(1234.5) == "1.234,50 €"
    assert dm.greeting("Anna Muster") == "Guten Tag Anna Muster,"
    assert dm.greeting(None, formal=True) == "Sehr geehrte Damen und Herren,"
    assert dm.file_part("RE/2026/001") == "RE-2026-001"


def test_rate_limit_setting(monkeypatch):
    monkeypatch.delenv("DOC_MAIL_MAX_PER_HOUR", raising=False)
    assert dm.max_per_hour() == 30
    monkeypatch.setenv("DOC_MAIL_MAX_PER_HOUR", "5")
    assert dm.max_per_hour() == 5
    monkeypatch.setenv("DOC_MAIL_MAX_PER_HOUR", "nonsense")
    assert dm.max_per_hour() == 30
