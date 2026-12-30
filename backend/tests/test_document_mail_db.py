"""Documents sent by the platform (go-live W2, package W2-DOCS, migration 101)
through the real routes and a real database.

    DATABASE_URL=postgresql://... python backend/tests/test_document_mail_db.py

Mail is captured, never sent (services.mailer.deliver is replaced).

1. Refusals: a draft quote or invoice, no mailer, the business's own address
   not confirmed, a customer without an e-mail address, a reminder the
   ladder does not allow or for an invoice not yet due.
2. The draft and the preview: From (business name before the platform
   sender), Reply-To (the confirmed address), the customer's address, the
   edited subject and text with the fixed footer; the preview stores and
   sends nothing.
3. Sending a quote, an invoice, a Storno, a Schlussrechnung and a reminder:
   the PDF attached, one log row each ("Gesendet am … an …"), the reminder
   recorded on the ladder (channel e-mail).
4. A double click sends once (sequential and parallel); sending again is a
   new row; a send in flight blocks a second; the hourly limit per business.
5. A refused or unclear send is recorded with its reason.
6. Cross-tenant: another business's documents and log are 404.
7. The provider's bounce and complaint webhook: signed or refused; marks the
   row.
8. Plan guard: sending existing documents works once the trial ended.
9. The data export lists the log; the erasure job deletes it.
10. Review fixes: an edited text under the same key is refused, not
    answered as a duplicate; a cancelled invoice is refused (the Storno is
    sent instead); an accepted quote's mail has no "annehmen" line; a
    deleted customer gets no mail; a row whose request died reads and
    becomes 'unclear'; a cancelled request leaves 'unclear', not
    'sending'; the PDF is rendered after the limits and a failed PDF is
    logged; an event for a mail whose id is not stored yet is retried.
"""
from __future__ import annotations

import asyncio
import base64
import importlib.util
import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
os.environ.setdefault("JWT_SECRET", "docs-local-only-not-a-secret")
os.environ["REGISTRATION_MODE"] = "open"
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ["ADMIN_EMAILS"] = f"docs-owner-{PID}@docs-local.example.com"
os.environ["FRONTEND_URL"] = "https://app.docs.test"
os.environ["PURGE_SECRET"] = "docs-local-purge-not-a-secret"
os.environ["MAIL_FROM"] = "no-reply@mail.docs.test"
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("RESEND_API_KEY", None)
os.environ.pop("SMTP_HOST", None)
os.environ.pop("RESEND_WEBHOOK_SECRET", None)
os.environ.pop("DOC_MAIL_MAX_PER_HOUR", None)

import logging  # noqa: E402

logging.getLogger("httpx").setLevel(logging.WARNING)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import document_mail as dm  # noqa: E402
from services import mailer  # noqa: E402
from services import resend_webhook as rw  # noqa: E402

PW = "Sichergenug!23"
LINE = [{"kind": "labor", "description": "Malerarbeiten", "qty": 1, "unit": "Stk", "unit_price": 480}]
SERVICE = {"service_date_start": "2026-12-01"}
fails: list[str] = []
OUTBOX: list[dict] = []
OTHER: list[dict] = []
MODE = {"configured": False, "result": mailer.SENT, "delay": 0.0, "n": 0}


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


async def _deliver(*, to, subject, text, reply_to=None, idempotency_key=None,
                   attachments=None, headers=None, from_name=None):
    if MODE["delay"]:
        await asyncio.sleep(MODE["delay"])
    MODE["n"] += 1
    # Other mail (the sign-up's confirmation link) goes through deliver()
    # too; only document mails, which always carry their PDF, are counted.
    (OUTBOX if attachments else OTHER).append({"to": to, "subject": subject, "text": text, "reply_to": reply_to,
                   "idempotency_key": idempotency_key, "attachments": list(attachments or []),
                   "headers": headers, "from_name": from_name})
    st = MODE["result"]
    if st == mailer.SENT:
        return mailer.Result(st, provider="resend", provider_id=f"re_{PID}_{MODE['n']}")
    return mailer.Result(st, provider="resend", error="resend 422 validation_error"
                         if st == mailer.REFUSED else "ReadTimeout")


mailer.deliver = _deliver
mailer.configured = lambda: MODE["configured"]


def detail(r):
    try:
        return json.dumps(r.json())[:240]
    except Exception:  # noqa: BLE001
        return r.text[:240]


class As:
    """One signed-in browser on the shared client (one event loop)."""

    def __init__(self, c, email):
        self.c = c
        c.cookies.clear()
        r = c.post("/api/auth/login", json={"email": email, "password": PW})
        assert r.status_code < 400, detail(r)
        self.cookies = dict(c.cookies)

    def __getattr__(self, verb):
        def call(*a, **kw):
            self.c.cookies.clear()
            for k, v in self.cookies.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, verb)(*a, **kw)
        return call


def signup(c, tag):
    email = f"docs-{tag}-{PID}@docs-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code == 201, detail(r)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Malerei {tag.title()} {PID}",
        "lang": "de", "trades": ["painting"]})
    assert r.status_code < 400, detail(r)
    return email


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def val(sql, *a):
    return c.portal.call(pg.fetchval, sql, *a)


def pro_of(email):
    return val("select p.id::text from pro_profiles p join users u on u.id = p.user_id "
               "where u.email = $1", email)


def key():
    return uuid.uuid4().hex


def rows_for(col, doc_id):
    return q(f"select * from document_deliveries where {col}::text = $1 order by created_at", doc_id)


async def _backdate(inv_id, days):
    # An issued invoice is immutable (migration 004's trigger); as in
    # test_cron_jobs_db, the trigger is off for this one statement.
    async with pg.transaction() as con:
        await con.execute("set local session_replication_role = replica")
        await con.execute("update invoices set due_date = current_date + $2::int "
                          "where id = $1::uuid", inv_id, days)


with TestClient(entry.app) as c:
    print("\n── migration 101 ──")
    check(val("select to_regclass('document_deliveries') is not null"), "table document_deliveries")
    check(val("select relrowsecurity from pg_class where relname = 'document_deliveries'"), "RLS on")

    a_mail, b_mail = signup(c, "alpha"), signup(c, "beta")
    A, B = As(c, a_mail), As(c, b_mail)
    a_pro, b_pro = pro_of(a_mail), pro_of(b_mail)
    for who in (A, B):
        r = who.patch("/api/profile/pro", json={"vat_id": "ATU12345678", "bank_iban": "AT611904300234573201"})
        assert r.status_code < 400, detail(r)
    cust = A.post("/api/customers", json={
        "name": "Kundin Erika", "email": f"erika-{PID}@kunde.example", "type": "private",
        "address": "Teststraße 1", "postal_code": "1010", "city": "Wien", "country": "AT",
        "force": True}).json()
    cust = cust.get("customer") or cust
    nomail = A.post("/api/customers", json={
        "name": "Kunde Ohne", "type": "private", "address": "Teststraße 2", "postal_code": "1010",
        "city": "Wien", "country": "AT", "force": True}).json()
    nomail = nomail.get("customer") or nomail
    job = A.post("/api/jobs", json={"title": "Wohnzimmer streichen", "customer_id": cust["id"]}).json()
    quote = A.post("/api/quotes", json={"job_id": job["id"], "title": "Wohnzimmer", "lines": LINE}).json()
    QID = quote["id"]
    url = f"/api/documents/quote/{QID}/email"

    print("\n── 1. refusals ──")
    r = A.get(url)
    d = r.json()
    check(r.status_code == 200 and d["can_send"] is False and d["refusal"]["code"] == "wrong_state",
          f"a draft quote: wrong_state ({detail(r)})")
    r = A.post(url, json={"subject": "S", "text": "T", "idempotency_key": key()})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "wrong_state", "sending a draft: 409")
    check(A.post(f"/api/quotes/{QID}/send").status_code == 200, "the quote is sent (shared)")
    r = A.get(url)
    check(r.json()["refusal"]["code"] == "not_confirmed",
          f"own address not confirmed: not_confirmed ({r.json()['refusal']})")
    r = A.post(url, json={"subject": "S", "text": "T", "idempotency_key": key()})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "not_confirmed"
          and "bestätigen" in r.json()["detail"]["message"], "sending without confirmation: 409 with a message")
    ex("update users set is_email_verified = true where email = $1", a_mail)
    ex("update users set is_email_verified = true where email = $1", b_mail)
    r = A.post(url, json={"subject": "S", "text": "T", "idempotency_key": key()})
    check(r.status_code == 503 and r.json()["detail"]["code"] == "mailer_off", "no mailer: 503 mailer_off")
    MODE["configured"] = True
    job2 = A.post("/api/jobs", json={"title": "Keller", "customer_id": nomail["id"]}).json()
    q2 = A.post("/api/quotes", json={"job_id": job2["id"], "lines": LINE}).json()
    A.post(f"/api/quotes/{q2['id']}/send")
    r = A.post(f"/api/documents/quote/{q2['id']}/email", json={"subject": "S", "text": "T", "idempotency_key": key()})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "no_customer_email",
          "a customer without an e-mail address: 409 no_customer_email")
    check(val("select count(*) from document_deliveries") == 0 and not OUTBOX, "nothing logged, nothing sent")
    for bad in ("/api/documents/letter/" + QID + "/email", "/api/documents/quote/not-a-uuid/email"):
        check(A.get(bad).status_code == 404, f"{bad.split('/')[3]} / bad id: 404")

    print("\n── 2. draft and preview ──")
    d = A.get(url).json()
    check(d["can_send"] is True and d["refusal"] is None, "the sent quote may be mailed")
    check(d["to"] == f"erika-{PID}@kunde.example" and d["reply_to"] == a_mail.lower(),
          f"to the customer, Reply-To the confirmed address ({d['to']}, {d['reply_to']})")
    check(d["from"] == f"Malerei Alpha {PID} <no-reply@mail.docs.test>", f"From: the business name ({d['from']})")
    check("Angebot" in d["subject"] and "Guten Tag Kundin Erika," in d["text"]
          and f"https://app.docs.test/p/" in d["text"], "German default text with the portal link")
    check(d["attachment"]["filename"].startswith("Angebot-") and d["attachment"]["filename"].endswith(".pdf"),
          f"the attachment is named ({d['attachment']})")
    r = A.post(url + "/preview", json={"subject": "Ihr Angebot, Frau Erika", "text": "Hallo,\nanbei.\n"})
    p = r.json()
    check(r.status_code == 200 and p["subject"] == "Ihr Angebot, Frau Erika"
          and p["text"].startswith("Hallo,\nanbei.\n\n-- \nGesendet über ServiceMarket im Auftrag von Malerei Alpha")
          and a_mail.lower() in p["text"], "the preview is the edited text plus the footer")
    r = A.post(url + "/preview", json={"subject": "  ", "text": "x"})
    check(r.status_code == 422 and r.json()["detail"]["code"] == "bad_subject", "an empty subject: 422")
    check(val("select count(*) from document_deliveries") == 0 and not OUTBOX, "the preview stored and sent nothing")

    print("\n── 3. sending a quote ──")
    k1 = key()
    body = {"subject": "Ihr Angebot", "text": "Guten Tag,\n\nanbei unser Angebot.", "idempotency_key": k1}
    r = A.post(url, json=body)
    out = r.json()
    check(r.status_code == 200 and out["delivery"]["status"] == "sent" and out["duplicate"] is False,
          f"sent ({detail(r)})")
    m = OUTBOX[-1]
    check(m["to"] == f"erika-{PID}@kunde.example" and m["reply_to"] == a_mail.lower()
          and m["from_name"] == f"Malerei Alpha {PID}" and m["subject"] == "Ihr Angebot",
          "the mail: customer, Reply-To, display name, edited subject")
    check(m["text"] == p["text"].replace("Hallo,\nanbei.", "Guten Tag,\n\nanbei unser Angebot."),
          "the text is exactly what the preview showed")
    att = m["attachments"][0]
    check(att.content.startswith(b"%PDF") and att.content_type == "application/pdf"
          and att.filename == d["attachment"]["filename"], "the quote PDF is attached")
    check(not m["headers"], "no List-Unsubscribe or other extra header on a document")
    row = rows_for("quote_id", QID)[0]
    check(row["status"] == "sent" and row["recipient"] == f"erika-{PID}@kunde.example"
          and row["provider_message_id"] and row["idempotency_key"] == k1
          and row["sent_by"] is not None and row["body"] == m["text"], "logged: who, what, to whom, result")
    check(m["idempotency_key"] == f"doc-{row['id']}", "the provider gets an idempotency key per row")
    log = A.get(f"/api/documents/quote/{QID}/deliveries").json()["deliveries"]
    check(len(log) == 1 and log[0]["recipient"] == f"erika-{PID}@kunde.example" and log[0]["created_at"],
          "the log on the quote screen: Gesendet am … an …")
    check(log[0]["sent_by_name"] == "Inhaber alpha", f"and who sent it ({log[0].get('sent_by_name')})")
    n0 = len(OUTBOX)
    r = A.post(url, json={**body, "text": "Guten Tag,\n\nanbei unser geändertes Angebot."})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "key_reused" and len(OUTBOX) == n0
          and len(rows_for("quote_id", QID)) == 1,
          f"the same key with an edited text: 409 key_reused, not a duplicate ({r.status_code})")

    print("\n── 4. double click, again, in flight, the hourly limit ──")
    n0 = len(OUTBOX)
    r = A.post(url, json=body)
    check(r.status_code == 200 and r.json()["duplicate"] is True and len(OUTBOX) == n0
          and len(rows_for("quote_id", QID)) == 1, "the same press again: nothing sent, the first row back")
    MODE["delay"] = 0.3
    k2 = key()

    async def two_at_once():
        from routes._pro import user_uuid  # noqa: F401
        doc1 = await dm.load(a_pro, "quote", QID, base_url="https://app.docs.test")
        doc2 = await dm.load(a_pro, "quote", QID, base_url="https://app.docs.test")
        return await asyncio.gather(
            dm.send(doc1, subject="S", text="T", key=k2, base_url="https://app.docs.test", user_id=None),
            dm.send(doc2, subject="S", text="T", key=k2, base_url="https://app.docs.test", user_id=None),
            return_exceptions=True)
    res = c.portal.call(two_at_once)
    MODE["delay"] = 0.0
    dups = sorted(bool(x[1]) for x in res if isinstance(x, tuple))
    check(len(OUTBOX) == n0 + 1 and dups == [False, True],
          f"a parallel double click sends once ({len(OUTBOX) - n0} sent, {res!r:.200})")
    r = A.post(url, json={**body, "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["duplicate"] is False and len(rows_for("quote_id", QID)) == 3,
          "sending again (a new press) is a new row")
    ex("insert into document_deliveries (pro_id, doc_type, quote_id, recipient, subject, body, idempotency_key) "
       "values ($1, 'quote', $2, 'x@kunde.example', 'S', 'T', $3)", a_pro, QID, "stuck-" + key())
    r = A.post(url, json={**body, "idempotency_key": key()})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "in_flight", "a send in flight blocks a second")
    ex("delete from document_deliveries where idempotency_key like 'stuck-%'")
    stale = "stale-" + key()
    ex("insert into document_deliveries (pro_id, doc_type, quote_id, recipient, subject, body, "
       "idempotency_key, created_at) values ($1, 'quote', $2, 'x@kunde.example', 'S', 'T', $3, "
       "now() - interval '5 minutes')", a_pro, QID, stale)
    log = A.get(f"/api/documents/quote/{QID}/deliveries").json()["deliveries"]
    check([x["status"] for x in log if x["recipient"] == "x@kunde.example"] == ["unclear"],
          "a row whose request died ('sending' for minutes) reads 'unclear' in the log")
    renders = {"n": 0}
    real_render = dm.render_pdf

    async def counting_render(*a, **kw):
        renders["n"] += 1
        return await real_render(*a, **kw)
    dm.render_pdf = counting_render
    r = A.post(url, json={**body, "idempotency_key": key()})
    check(r.status_code == 200 and renders["n"] == 1, "a send renders its PDF once")
    st = q("select status, error from document_deliveries where idempotency_key = $1", stale)[0]
    check(st["status"] == "unclear" and st["error"] == "no answer recorded",
          f"and the business's next send turns the dead row into 'unclear' ({dict(st)})")
    ex("delete from document_deliveries where idempotency_key = $1", stale)
    os.environ["DOC_MAIL_MAX_PER_HOUR"] = "3"
    r = A.post(url, json={**body, "idempotency_key": key()})
    check(r.status_code == 429 and r.json()["detail"]["code"] == "rate_limited",
          f"over the hourly limit: 429 ({r.status_code})")
    check(renders["n"] == 1, "a refused send renders no PDF (the limit is checked first)")
    os.environ.pop("DOC_MAIL_MAX_PER_HOUR")

    async def broken_render(*a, **kw):
        raise OSError("archive unreadable")
    dm.render_pdf = broken_render
    n0 = len(OUTBOX)
    r = A.post(url, json={**body, "idempotency_key": key()})
    dl = r.json().get("delivery") or {}
    check(r.status_code == 200 and dl.get("status") == "failed" and dl.get("error") == "pdf: OSError"
          and len(OUTBOX) == n0, f"a PDF that cannot be rendered: logged as failed, nothing sent ({detail(r)})")
    dm.render_pdf = real_render

    async def cancelled_send():
        doc = await dm.load(a_pro, "quote", QID, base_url="https://app.docs.test")
        MODE["delay"] = 2.0
        task = asyncio.ensure_future(dm.send(doc, subject="S", text="T", key=kc,
                                             base_url="https://app.docs.test", user_id=None))
        await asyncio.sleep(0.5)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            return "cancelled"
        finally:
            MODE["delay"] = 0.0
        return "not cancelled"
    kc = key()
    res = c.portal.call(cancelled_send)
    st = q("select status, error from document_deliveries where idempotency_key = $1", kc)
    check(res == "cancelled" and st and st[0]["status"] == "unclear" and st[0]["error"] == "interrupted",
          f"a cancelled request leaves 'unclear', not 'sending' ({res}, {[dict(x) for x in st]})")

    print("\n── 5. a refused or unclear send is recorded ──")
    MODE["result"] = mailer.REFUSED
    r = A.post(url, json={**body, "idempotency_key": key()})
    dl = r.json()["delivery"]
    check(r.status_code == 200 and dl["status"] == "failed" and dl["error"] == "resend 422 validation_error",
          f"refused: failed with its reason ({dl.get('status')}, {dl.get('error')})")
    MODE["result"] = mailer.UNCLEAR
    r = A.post(url, json={**body, "idempotency_key": key()})
    check(r.json()["delivery"]["status"] == "unclear", "a timeout after sending: unclear")
    MODE["result"] = mailer.SENT

    print("\n── 6. invoices: issued, Storno, Schlussrechnung ──")
    dr = A.post(f"/api/jobs/{job['id']}/draft-invoice").json()
    A.put(f"/api/invoices/{dr['id']}/lines", json={"lines": LINE})
    iurl = f"/api/documents/invoice/{dr['id']}/email"
    check(A.get(iurl).json()["refusal"]["code"] == "wrong_state", "a draft invoice: wrong_state")
    inv = A.post(f"/api/invoices/{dr['id']}/issue", json=SERVICE).json()
    d = A.get(iurl).json()
    check(d["can_send"] and d["subject"] == f"Rechnung {inv['invoice_number']}"
          and "Bitte überweisen Sie den offenen Betrag bis" in d["text"], f"issued: may be sent ({d['subject']})")
    r = A.post(iurl, json={"subject": d["subject"], "text": d["text"], "idempotency_key": key()})
    pdf = A.get(f"/api/invoices/{dr['id']}/pdf").content
    check(r.status_code == 200 and OUTBOX[-1]["attachments"][0].content == pdf,
          "the invoice goes out with the archived PDF the download serves")
    sto = A.post(f"/api/invoices/{dr['id']}/storno", json={"reason": "Falscher Betrag"}).json()
    sid = sto.get("id") or (sto.get("storno") or {}).get("id")
    d = A.get(f"/api/documents/invoice/{sid}/email").json()
    check(d["can_send"] and d["label"] == "Stornorechnung" and inv["invoice_number"] in d["text"],
          f"a Storno may be sent and names the cancelled invoice ({d.get('label')})")
    dc = A.get(iurl).json()
    check(dc["can_send"] is False and dc["refusal"]["code"] == "cancelled"
          and "Stornorechnung" in dc["refusal"]["message"] and "überweisen" not in dc["text"]
          and not dc["portal_url"],
          f"the cancelled invoice: refused, no payment demand ({dc.get('refusal')})")
    r = A.post(iurl, json={"subject": dc["subject"], "text": dc["text"], "idempotency_key": key()})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "cancelled", "sending it: 409 cancelled")
    r = A.post(f"/api/documents/invoice/{sid}/email",
               json={"subject": d["subject"], "text": d["text"], "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["delivery"]["status"] == "sent"
          and OUTBOX[-1]["attachments"][0].filename.startswith("Stornorechnung-"), "the Storno is mailed")
    pj = A.post("/api/jobs", json={"customer_id": cust["id"], "title": "Projekt", "mode": "project"}).json()
    pq = A.post("/api/quotes", json={"job_id": pj["id"], "lines": LINE}).json()
    A.post(f"/api/quotes/{pq['id']}/accept")
    ab = A.post(f"/api/jobs/{pj['id']}/abschlag-invoice", json={"percent": 30}).json()
    A.post(f"/api/invoices/{ab['id']}/issue", json=SERVICE)
    fin = A.post(f"/api/jobs/{pj['id']}/draft-invoice").json()
    fin = A.post(f"/api/invoices/{fin['id']}/issue", json=SERVICE).json()
    d = A.get(f"/api/documents/invoice/{fin['id']}/email").json()
    check(fin.get("type") == "schluss" and d["can_send"] and d["label"] == "Schlussrechnung",
          f"a Schlussrechnung may be sent ({fin.get('type')}, {d.get('label')})")
    r = A.post(f"/api/documents/invoice/{fin['id']}/email",
               json={"subject": d["subject"], "text": d["text"], "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["delivery"]["status"] == "sent", "the Schlussrechnung is mailed")
    d = A.get(f"/api/documents/quote/{pq['id']}/email").json()
    check(d["can_send"], "an accepted quote may be mailed too")
    check("annehmen" not in d["text"] and not d["portal_url"],
          "without 'online ansehen und annehmen' (the PDF has no QR code for it either)")
    gone = A.post("/api/customers", json={
        "name": "Kunde Weg", "email": f"weg-{PID}@kunde.example", "type": "private",
        "address": "Teststraße 3", "postal_code": "1010", "city": "Wien", "country": "AT",
        "force": True}).json()
    gone = gone.get("customer") or gone
    gj = A.post("/api/jobs", json={"title": "Bad", "customer_id": gone["id"]}).json()
    gq = A.post("/api/quotes", json={"job_id": gj["id"], "lines": LINE}).json()
    A.post(f"/api/quotes/{gq['id']}/send")
    gd = A.post(f"/api/jobs/{gj['id']}/draft-invoice").json()
    A.put(f"/api/invoices/{gd['id']}/lines", json={"lines": LINE})
    A.post(f"/api/invoices/{gd['id']}/issue", json=SERVICE)
    check(A.get(f"/api/documents/quote/{gq['id']}/email").json()["can_send"], "before: the quote may be mailed")
    check(A.delete(f"/api/customers/{gone['id']}").status_code == 200, "the customer is deleted")
    for kind, did in (("quote", gq["id"]), ("invoice", gd["id"])):
        d = A.get(f"/api/documents/{kind}/{did}/email").json()
        check(d["refusal"] and d["refusal"]["code"] == "no_customer_email" and not d["to"],
              f"a deleted customer's {kind}: no_customer_email ({d.get('refusal')})")

    print("\n── 7. payment reminders ──")
    j3 = A.post("/api/jobs", json={"customer_id": cust["id"], "title": "Stiegenhaus"}).json()
    d3 = A.post(f"/api/jobs/{j3['id']}/draft-invoice").json()
    A.put(f"/api/invoices/{d3['id']}/lines", json={"lines": LINE})
    late = A.post(f"/api/invoices/{d3['id']}/issue", json=SERVICE).json()
    rurl = f"/api/documents/reminder/{late['id']}/email"
    d = A.get(rurl).json()
    check(d["refusal"]["code"] == "not_due", f"not yet overdue: not_due ({d['refusal']})")
    c.portal.call(_backdate, late["id"], -20)
    d = A.get(rurl).json()
    check(d["can_send"] and d["level"] == "reminder" and d["subject"].startswith("Zahlungserinnerung")
          and "Sehr geehrte/r Kundin Erika," in d["text"] and "AT611904300234573201" in d["text"],
          f"the friendly reminder first, with the bank details ({d['subject']})")
    r = A.post(rurl, json={"subject": d["subject"], "text": d["text"], "idempotency_key": key(), "level": "first"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "reminder_refused",
          "skipping a level is refused like on the dunning screen")
    r = A.post(rurl, json={"subject": d["subject"], "text": d["text"], "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["delivery"]["doc_type"] == "reminder"
          and r.json()["delivery"]["reminder_level"] == "reminder", "the reminder is mailed")
    check(OUTBOX[-1]["attachments"][0].content.startswith(b"%PDF"), "with the invoice PDF attached")
    rem = q("select level, channel from invoice_reminders where invoice_id = $1::uuid", late["id"])
    check([(x["level"], x["channel"]) for x in rem] == [("reminder", "email")],
          "and recorded on the ladder, channel e-mail")
    log = A.get(f"/api/documents/invoice/{late['id']}/deliveries").json()["deliveries"]
    check(len(log) == 1 and log[0]["doc_type"] == "reminder", "the invoice's log shows the reminder")
    ov = [x for x in A.get("/api/invoices/overdue").json()["invoices"] if x["id"] == late["id"]]
    check(ov and ov[0].get("last_mail_to") == f"erika-{PID}@kunde.example"
          and ov[0].get("last_mail_status") == "sent" and ov[0].get("last_mail_level") == "reminder",
          "the dunning list carries the last mailed reminder (Gesendet am … an …)")
    d = A.get(rurl).json()
    check(d["level"] == "reminder" and d["can_send"], "until the deadline runs, the same level may go again")

    print("\n── 8. cross-tenant ──")
    for path in (url, iurl, rurl):
        check(B.get(path).status_code == 404, f"B GET {path.split('/')[3]}: 404")
        check(B.post(path + "/preview", json={"subject": "S", "text": "T"}).status_code == 404, "B preview: 404")
        r = B.post(path, json={"subject": "S", "text": "T", "idempotency_key": key()})
        check(r.status_code == 404, f"B send: 404 ({r.status_code})")
        check(B.get(path.replace("/email", "/deliveries")).status_code == 404, "B log: 404")
    # B's own quote works and A cannot see its log.
    bc = B.post("/api/customers", json={"name": "Kunde Beta", "email": f"beta-{PID}@kunde.example",
                                        "type": "private", "address": "Weg 1", "postal_code": "8010",
                                        "city": "Graz", "country": "AT", "force": True}).json()
    bc = bc.get("customer") or bc
    bj = B.post("/api/jobs", json={"title": "Fassade", "customer_id": bc["id"]}).json()
    bq = B.post("/api/quotes", json={"job_id": bj["id"], "lines": LINE}).json()
    B.post(f"/api/quotes/{bq['id']}/send")
    bk = key()
    r = B.post(f"/api/documents/quote/{bq['id']}/email", json={"subject": "S", "text": "T", "idempotency_key": bk})
    check(r.status_code == 200 and OUTBOX[-1]["reply_to"] == b_mail.lower(), "B sends its own, Reply-To B")
    check(A.get(f"/api/documents/quote/{bq['id']}/deliveries").status_code == 404, "A cannot read B's log")
    r = A.post(url, json={"subject": "S", "text": "T", "idempotency_key": bk})
    check(r.status_code == 200 and r.json()["duplicate"] is False,
          "B's idempotency key does not collide with A's (unique per business)")

    print("\n── 9. bounce and complaint webhook ──")
    target = rows_for("quote_id", QID)[0]
    pid = target["provider_message_id"]
    ev = json.dumps({"type": "email.bounced", "created_at": "2026-12-30T10:00:00Z",
                     "data": {"email_id": pid, "to": ["x@kunde.example"],
                              "bounce": {"type": "Permanent", "subType": "General", "message": "x"}}}).encode()
    c.cookies.clear()
    r = c.post("/api/webhook/resend", content=ev)
    check(r.status_code == 503, "without a signing secret nothing is accepted")
    secret = "whsec_" + base64.b64encode(f"docs-local-key-{PID}".encode()).decode()
    os.environ["RESEND_WEBHOOK_SECRET"] = secret
    ts = str(int(time.time()))
    r = c.post("/api/webhook/resend", content=ev, headers={"svix-id": "m1", "svix-timestamp": ts,
                                                             "svix-signature": "v1,AAAA"})
    check(r.status_code == 401, "a wrong signature: 401")
    hdr = {"svix-id": "m2", "svix-timestamp": ts, "svix-signature": rw.sign(secret, "m2", ts, ev)}
    r = c.post("/api/webhook/resend", content=ev, headers=hdr)
    row = rows_for("quote_id", QID)[0]
    check(r.status_code == 200 and r.json()["changed"] == 1 and row["status"] == "bounced"
          and row["error"] == "bounce: Permanent/General" and row["event_at"] is not None,
          f"a signed bounce marks the row ({row['status']}, {row['error']})")
    ev2 = json.dumps({"type": "email.delivered", "data": {"email_id": pid}}).encode()
    c.post("/api/webhook/resend", content=ev2,
           headers={"svix-id": "m3", "svix-timestamp": ts, "svix-signature": rw.sign(secret, "m3", ts, ev2)})
    check(rows_for("quote_id", QID)[0]["status"] == "bounced", "a later 'delivered' does not undo a bounce")
    second = rows_for("quote_id", QID)[2]
    ev3 = json.dumps({"type": "email.complained", "data": {"email_id": second["provider_message_id"]}}).encode()
    c.post("/api/webhook/resend", content=ev3,
           headers={"svix-id": "m4", "svix-timestamp": ts, "svix-signature": rw.sign(secret, "m4", ts, ev3)})
    check(rows_for("quote_id", QID)[2]["status"] == "complained", "a complaint is recorded")
    ev4 = json.dumps({"type": "email.bounced", "data": {"email_id": "re_unknown"}}).encode()
    ex("insert into document_deliveries (pro_id, doc_type, quote_id, recipient, subject, body, "
       "idempotency_key) values ($1, 'quote', $2, 'x@kunde.example', 'S', 'T', $3)",
       a_pro, QID, "early-" + key())
    r = c.post("/api/webhook/resend", content=ev4,
               headers={"svix-id": "m6", "svix-timestamp": ts, "svix-signature": rw.sign(secret, "m6", ts, ev4)})
    check(r.status_code == 409, f"an event while a mail's id is not stored yet: 409, retried ({r.status_code})")
    ex("delete from document_deliveries where idempotency_key like 'early-%'")
    r = c.post("/api/webhook/resend", content=ev4,
               headers={"svix-id": "m5", "svix-timestamp": ts, "svix-signature": rw.sign(secret, "m5", ts, ev4)})
    check(r.status_code == 200 and r.json()["changed"] == 0, "an unknown message id: 200, nothing changed")
    log = A.get(f"/api/documents/quote/{QID}/deliveries").json()["deliveries"]
    check(any(x["status"] == "bounced" for x in log), "the screen's log shows the bounce")

    print("\n── 10. plan guard: sending existing documents after the trial ──")
    ex("update pro_profiles set trial_ends_at = now() - interval '2 days' where id = $1", a_pro)
    r = A.post("/api/quotes", json={"job_id": job["id"], "lines": LINE})
    check(r.status_code == 402, f"creating is refused once the trial ended ({r.status_code})")
    r = A.post(url + "/preview", json={"subject": "S", "text": "T"})
    check(r.status_code == 200, f"the preview still works ({r.status_code})")
    r = A.post(f"/api/documents/invoice/{fin['id']}/email",
               json={"subject": "Rechnung", "text": "Anbei.", "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["delivery"]["status"] == "sent",
          f"sending an existing invoice still works ({r.status_code} {detail(r)})")

    print("\n── 11. export and erasure ──")
    import io
    import zipfile
    r = A.get("/api/me/export")
    exp = json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("daten.json"))
    rows = (exp.get("data") or {}).get("document_deliveries") or []
    a_rows = val("select count(*) from document_deliveries where pro_id = $1", a_pro)
    check(len(rows) == a_rows and a_rows > 5 and all(x.get("recipient") for x in rows)
          and "idempotency_key" not in rows[0], f"the export lists A's log ({len(rows)} of {a_rows})")
    check(not any(x["recipient"] == f"beta-{PID}@kunde.example" for x in rows), "and none of B's")
    b_before = val("select count(*) from document_deliveries where pro_id = $1", b_pro)
    ex("update users set deletion_scheduled_for = now() - interval '1 day' where email = $1", a_mail)
    c.cookies.clear()
    r = c.post("/api/cron/erasure", headers={"Authorization": f"Bearer {os.environ['PURGE_SECRET']}"})
    check(r.status_code == 200, f"the erasure job ran ({r.status_code} {detail(r)})")
    check(val("select count(*) from document_deliveries where pro_id = $1", a_pro) == 0,
          "A's log is gone with the account")
    check(val("select count(*) from document_deliveries where pro_id = $1", b_pro) == b_before,
          "B's log is untouched")

print()
if fails:
    print(f"{len(fails)} FAILED")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("ALL OK")
