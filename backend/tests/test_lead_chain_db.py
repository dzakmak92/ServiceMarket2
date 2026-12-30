"""Lead to cash: the chain fixes (go-live Wave 2, W2-CHAIN, migration 099),
through the real routes and a real database.

1. A declined enquiry can be reopened (filter "declined", POST /reopen):
   back to open, its customer record restored, who and when in the history.
2. "Als Spam markieren": out of the inbox, its counts and the plan's
   Anfragen; its bell entries go; undone from the Spam tab (402 at the
   trial's limit). The same e-mail or phone writing again to the SAME
   business lands in Spam directly: no customer, no notification, not
   counted, not held at the limit. Never across businesses.
3. Lost and expired quotes: "verloren" with a reason, a customer's
   decline, a quote past its date (on read, in the portal and in the
   nightly run) move the job out of 'quoted' when nothing else is open; a
   still-valid quote keeps it there and stays acceptable in the portal; a
   lost quote reopened brings the job back.
4. Auftrag → Projekt: PUT /jobs/{id}/project and PATCH mode 'project'
   persist; on Solo both answer 402 plan_feature, unlinking does not.
Every resource is also tried from a second business (404, nothing moved).

Needs a scratch database with migrations through 099:
    DATABASE_URL=postgresql://…/scratch python3 tests/test_lead_chain_db.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
os.environ.setdefault("JWT_SECRET", "chain-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["PURGE_SECRET"] = "chain-local-purge-not-a-secret"
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ.pop("REGISTER_MAX_PER_IP", None)
os.environ["FRONTEND_URL"] = "https://app.chain.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402

fails: list[str] = []
PW = "Sichergenug!23"
LINE = [{"kind": "labor", "description": "Wand streichen", "qty": 10, "unit": "m2", "unit_price": 12.5}]
SITES: dict = {}
_ip = [0]


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def detail(r):
    try:
        return json.dumps(r.json())[:240]
    except Exception:  # noqa: BLE001
        return r.text[:240]


class As:
    """One signed-in browser on the shared client."""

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


def register(c, tag):
    email = f"chain-{tag}-{PID}@chain-local.example.com"
    c.cookies.clear()
    _ip[0] += 1
    r = c.post("/api/auth/register", headers={"X-Forwarded-For": f"203.0.113.{_ip[0] % 250 + 1}"},
               json={"email": email, "password": PW, "name": f"Inhaber {tag}",
                     "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, detail(r)
    return email


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def pro_of(email):
    return q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
              "where u.email = $1", email)["id"]


def widget(b, tag):
    site = f"chain-{tag}.test"
    # Speed to lead (migration 100): the contact form needs a confirmed address.
    ex("update users set is_email_verified = true where email like $1", f"%{tag}%")
    r = b.put("/api/calculator", json={"mode": "contact", "allowed_origins": [site],
                                       "privacy_url": f"https://{site}/ds", "enabled": True})
    assert r.status_code == 200, detail(r)
    SITES[tag] = (r.json()["public_key"], f"https://{site}")


def enquire(tag, name, email=None, phone=None):
    """A contact-form enquiry from a visitor; returns (response, job id or None)."""
    key, origin = SITES[tag]
    _ip[0] += 1
    sid = uuid.uuid4().hex
    body = {"submission_id": sid, "name": name, "zip": "1100",
            "message": "Bitte um Rückruf wegen Anstrich.", "consent": True, "website": ""}
    if email:
        body["email"] = email
    if phone:
        body["phone"] = phone
    c.cookies.clear()
    r = c.post(f"/api/site-open/{key}/contact", content=json.dumps(body),
               headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                        "X-Forwarded-For": f"198.51.{_ip[0] // 250}.{_ip[0] % 250 + 1}"})
    row = q1("select id::text as id from jobs where lead_submission_id = $1", sid)
    return r, (row["id"] if row else None)


def job(jid):
    return q1("select status::text as status, customer_id::text as customer_id, lead_declined_at, "
              "lead_spam_at, lead_spam_auto, lead_spam_email, lead_spam_phone, quote_outcome, "
              "project_id::text as project_id, mode::text as mode "
              "from jobs where id = $1::uuid", jid)


def ids(resp):
    return [x["id"] for x in resp.json()["leads"]]


def bell(pro_id, jid):
    return q1("select count(*) as n from notifications n join pro_profiles p on p.user_id = n.user_id "
              "where p.id = $1 and n.job_id = $2::uuid", pro_id, jid)["n"]


def used(b):
    return b.get("/api/plan").json()["usage"]["anfragen"]["used"]


def refused(r, code):
    return r.status_code == 402 and r.json().get("code") == code


def new_job(b, title, mode="simple"):
    r = b.post("/api/jobs", json={"title": title, "mode": mode})
    assert r.status_code == 201, detail(r)
    return r.json()["id"]


def sent_quote(b, jid, valid_until=None):
    body = {"job_id": jid, "lines": LINE}
    if valid_until:
        body["valid_until"] = valid_until
    r = b.post("/api/quotes", json=body)
    assert r.status_code == 201, detail(r)
    qid = r.json()["id"]
    r = b.post(f"/api/quotes/{qid}/send")
    assert r.status_code == 200, detail(r)
    return qid, r.json()["share_token"]


with TestClient(entry.app) as c:
    print("\n── migration 099 ──")
    cols = {r["column_name"] for r in q(
        "select column_name from information_schema.columns where table_name = 'jobs'")}
    check({"lead_spam_at", "lead_spam_by", "lead_spam_auto", "lead_spam_email", "lead_spam_phone",
           "quote_outcome", "quote_outcome_at", "project_id"} <= cols, "jobs carries the 099 columns")
    qcols = {r["column_name"] for r in q(
        "select column_name from information_schema.columns where table_name = 'quotes'")}
    check({"lost_reason", "lost_by"} <= qcols, "quotes carries lost_reason and lost_by")
    check(q1("select to_regclass('lead_events') is not null as ok")["ok"], "table lead_events")

    a_mail, b_mail = register(c, "alpha"), register(c, "beta")
    A, B = As(c, a_mail), As(c, b_mail)
    a_pro, b_pro = pro_of(a_mail), pro_of(b_mail)
    widget(A, "alpha")
    widget(B, "beta")

    # ── 1. reopen a declined enquiry ──────────────────────────────────
    print("\n── 1. a declined enquiry is reopened ──")
    r, l1 = enquire("alpha", "Rita Reopen", email="rita@kunde.example")
    check(r.status_code == 200 and l1, f"an enquiry arrives ({detail(r)})")
    cust1 = job(l1)["customer_id"]
    check(bool(cust1), "with its own customer record")
    r = A.post(f"/api/jobs/{l1}/decline", json={"reason": "Kein Malerauftrag"})
    check(r.status_code == 200 and r.json()["status"] == "cancelled", f"declined ({detail(r)})")
    check(job(l1)["customer_id"] is None
          and q1("select count(*) as n from customers where id = $1::uuid", cust1)["n"] == 0,
          "its unused customer record went with it")
    check(l1 in ids(A.get("/api/jobs/leads", params={"filter": "declined"})), "under the declined filter")
    check(l1 not in ids(A.get("/api/jobs/leads", params={"filter": "open"})), "not under open")
    check(l1 not in ids(B.get("/api/jobs/leads", params={"filter": "declined"})),
          "another business's declined filter does not show it")
    r = B.post(f"/api/jobs/{l1}/reopen")
    check(r.status_code == 404 and job(l1)["status"] == "cancelled",
          f"another business cannot reopen it: 404 ({r.status_code})")
    open_before = A.get("/api/jobs/leads/counts").json()["open"]
    r = A.post(f"/api/jobs/{l1}/reopen")
    j = job(l1)
    check(r.status_code == 200 and r.json()["status"] == "lead" and j["status"] == "lead"
          and j["lead_declined_at"] is None, f"Wieder öffnen: open again ({detail(r)})")
    check(r.json()["customer"]["name"] == "Rita Reopen" and j["customer_id"]
          and q1("select name, email::text as email from customers where id = $1::uuid and pro_id = $2",
                 j["customer_id"], a_pro)["email"] == "rita@kunde.example",
          "a customer record again, from what the visitor typed, in the same business")
    check(A.get("/api/jobs/leads/counts").json()["open"] == open_before + 1, "the open count includes it")
    hist = A.get(f"/api/jobs/{l1}/inquiry").json()["history"]
    check([h["action"] for h in hist] == ["declined", "reopened"]
          and all(h["by_name"] == "Inhaber alpha" and h["at"] for h in hist),
          f"who and when: declined, reopened ({hist})")
    check(hist[0]["note"] == "Kein Malerauftrag", "the decline reason stays in the history")
    r = A.post(f"/api/jobs/{l1}/reopen")
    check(r.status_code == 409 and r.json()["detail"]["code"] == "not_declined", "an open one: 409")
    check(B.get(f"/api/jobs/{l1}/inquiry").status_code == 404, "its history is not readable by another business")
    r = A.post(f"/api/jobs/{l1}/decline", json={})
    check(r.status_code == 200 and job(l1)["customer_id"] is None,
          "declined again: the restored record goes again")
    check(A.post(f"/api/jobs/{l1}/reopen").status_code == 200, "and reopened again")
    other = new_job(A, "Storniert von Hand")
    A.patch(f"/api/jobs/{other}/status", json={"status": "cancelled"})
    r = A.post(f"/api/jobs/{other}/reopen")
    check(r.status_code == 409, f"a job cancelled by hand is not an enquiry to reopen ({r.status_code})")

    # ── 2. spam ───────────────────────────────────────────────────────
    print("\n── 2. Als Spam markieren ──")
    r, l2 = enquire("alpha", "Sam Spam", email="Spam.Sender@Junk.example", phone="0664 1234567")
    check(r.status_code == 200 and l2, "an enquiry arrives")
    check(bell(a_pro, l2) == 1, "the business was told (one bell entry)")
    used_before = used(A)
    counts_before = A.get("/api/jobs/leads/counts").json()
    cust2 = job(l2)["customer_id"]
    r = B.post(f"/api/jobs/{l2}/spam")
    check(r.status_code == 404 and job(l2)["lead_spam_at"] is None,
          f"another business cannot mark it: 404 ({r.status_code})")
    r = A.post(f"/api/jobs/{l2}/spam")
    j = job(l2)
    check(r.status_code == 200 and j["status"] == "cancelled" and j["lead_spam_at"] is not None
          and not j["lead_spam_auto"], f"marked as spam ({detail(r)})")
    check(j["lead_spam_email"] == "spam.sender@junk.example" and j["lead_spam_phone"] == "436641234567",
          f"the sender kept as lower-case e-mail and international phone ({j['lead_spam_email']}, {j['lead_spam_phone']})")
    check(bell(a_pro, l2) == 0, "its bell entry is gone")
    check(j["customer_id"] is None and q1("select count(*) as n from customers where id = $1::uuid",
                                          cust2)["n"] == 0, "its unused customer record is gone")
    counts = A.get("/api/jobs/leads/counts").json()
    check(counts["open"] == counts_before["open"] - 1 and counts["spam"] == 1
          and counts["declined"] == counts_before["declined"], f"out of open, into spam ({counts})")
    for f in ("new", "open", "declined"):
        check(l2 not in ids(A.get("/api/jobs/leads", params={"filter": f})), f"not under {f}")
    check(l2 in ids(A.get("/api/jobs/leads", params={"filter": "spam"})), "under the spam filter")
    check(l2 not in [x["id"] for x in A.get("/api/jobs", params={"limit": 200}).json()["jobs"]],
          "not in the job list (Aufträge)")
    check(used(A) == used_before - 1, f"no longer counted toward the plan's Anfragen ({used(A)})")
    check(A.post(f"/api/jobs/{l2}/spam").status_code == 409, "twice: 409")
    check(B.get("/api/jobs/leads/counts").json()["spam"] == 0, "another business has no spam")

    print("\n── 2b. the same sender again: straight into Spam, this business only ──")
    bells = q1("select count(*) as n from notifications n join pro_profiles p on p.user_id = n.user_id "
               "where p.id = $1", a_pro)["n"]
    n_cust = q1("select count(*) as n from customers where pro_id = $1", a_pro)["n"]
    used_now, open_now = used(A), A.get("/api/jobs/leads/counts").json()["open"]
    r, l3 = enquire("alpha", "Anderer Name", email="spam.sender@junk.example ")
    j = job(l3)
    check(r.status_code == 200 and r.json()["ok"] and r.json()["reference"],
          "the visitor gets the normal answer")
    check(j["status"] == "cancelled" and j["lead_spam_at"] is not None and j["lead_spam_auto"],
          "same e-mail: filed as spam on arrival")
    r, l4 = enquire("alpha", "Dritter", email="ganz@anders.example", phone="+43 664 123 45 67")
    j4 = job(l4)
    check(j4["lead_spam_at"] is not None and j4["lead_spam_auto"], "same phone, other spelling: spam too")
    check(j["customer_id"] is None and j4["customer_id"] is None
          and q1("select count(*) as n from customers where pro_id = $1", a_pro)["n"] == n_cust,
          "no customer record for either")
    check(q1("select count(*) as n from notifications n join pro_profiles p on p.user_id = n.user_id "
             "where p.id = $1", a_pro)["n"] == bells, "no notification")
    check(used(A) == used_now and A.get("/api/jobs/leads/counts").json()["open"] == open_now,
          "not counted, not in the inbox")
    hist = A.get(f"/api/jobs/{l3}/inquiry").json()["history"]
    check([h["action"] for h in hist] == ["auto_spam"], f"the history says it was filed automatically ({hist})")
    r, lb = enquire("beta", "Sam Spam", email="spam.sender@junk.example", phone="0664 1234567")
    jb = job(lb)
    check(jb["status"] == "lead" and jb["lead_spam_at"] is None and jb["customer_id"],
          "the same sender to ANOTHER business is a normal enquiry there")
    check(bell(b_pro, lb) == 1, "and that business is told")

    print("\n── 2c. undo from the Spam tab ──")
    check(B.post(f"/api/jobs/{l3}/unspam").status_code == 404, "another business cannot undo: 404")
    used_now = used(A)
    r = A.post(f"/api/jobs/{l3}/unspam")
    j = job(l3)
    check(r.status_code == 200 and j["status"] == "lead" and j["lead_spam_at"] is None
          and j["lead_spam_email"] is None, f"Kein Spam: open again ({detail(r)})")
    check(j["customer_id"] and r.json()["customer"]["name"] == "Anderer Name",
          "with a customer record from what was typed")
    check(used(A) == used_now + 1, "counted toward the Anfragen again")
    for jid in (l2, l4):
        check(A.post(f"/api/jobs/{jid}/unspam").status_code == 200, "the others undone too")
    r, l5 = enquire("alpha", "Sam Spam", email="spam.sender@junk.example")
    check(job(l5)["status"] == "lead" and job(l5)["lead_spam_at"] is None,
          "with nothing in Spam any more, the sender's next enquiry is normal")
    check(A.post(f"/api/jobs/{l5}/unspam").status_code == 409, "unspam on a normal enquiry: 409")

    print("\n── 2d. at the trial's limit ──")
    A.post(f"/api/jobs/{l5}/spam")
    while used(A) < 10:
        r = A.post("/api/jobs/from-lead", json={"title": "Telefonanfrage", "source": "phone",
                                                "customer": {"name": "Telefon Kunde"}})
        assert r.status_code == 201, detail(r)
    held0 = q1("select count(*) as n from held_enquiries where pro_id = $1", a_pro)["n"]
    r, l6 = enquire("alpha", "Wieder Spam", email="spam.sender@junk.example")
    check(l6 and job(l6)["lead_spam_auto"] and used(A) == 10
          and q1("select count(*) as n from held_enquiries where pro_id = $1", a_pro)["n"] == held0,
          "at 10 of 10 a known spammer is still filed as spam: not held, not counted")
    r, l7 = enquire("alpha", "Echter Kunde", email="echt@kunde.example")
    check(l7 is None and q1("select count(*) as n from held_enquiries where pro_id = $1", a_pro)["n"] == held0 + 1,
          "a real one is held as before")
    r = A.post(f"/api/jobs/{l5}/unspam")
    check(refused(r, "plan_limit") and job(l5)["lead_spam_at"] is not None,
          f"undoing spam at the limit: 402, still spam ({r.status_code} {detail(r)})")

    # ── 3. lost and expired quotes ────────────────────────────────────
    print("\n── 3. lost and expired quotes ──")
    ex("update pro_profiles set plan = 'team_plus', plan_status = 'active', plan_activated_at = now() "
       "where id = $1", a_pro)                         # past the trial's 10 Angebote
    future = (date.today() + timedelta(days=30)).isoformat()
    j1 = new_job(A, "Bad streichen")
    q1_id, tok1 = sent_quote(A, j1, future)
    check(job(j1)["status"] == "quoted", "a sent quote: the job is quoted")
    quoted0 = A.get("/api/jobs/counts").json()["quoted"]
    r = A.post(f"/api/quotes/{q1_id}/reject", json={"reason": "Kunde nimmt Schwager", "lost_reason": "bogus"})
    check(r.status_code == 422, "an unknown reason: 422")
    r = B.post(f"/api/quotes/{q1_id}/reject", json={"reason": ""})
    check(r.status_code == 404 and job(j1)["status"] == "quoted", "another business cannot mark it lost: 404")
    r = A.post(f"/api/quotes/{q1_id}/reject", json={"reason": "Kunde nimmt Schwager", "lost_reason": "competitor"})
    qr = q1("select status::text as status, lost_reason, reject_reason, lost_by::text as lost_by "
            "from quotes where id = $1::uuid", q1_id)
    a_user = q1("select id::text as id from users where email = $1", a_mail)["id"]
    check(r.status_code == 200 and qr["status"] == "rejected" and qr["lost_reason"] == "competitor"
          and qr["reject_reason"] == "Kunde nimmt Schwager" and qr["lost_by"] == a_user,
          f"verloren: reason, text and who ({dict(qr)})")
    j = job(j1)
    check(j["status"] == "cancelled" and j["quote_outcome"] == "lost", f"the job left 'quoted': lost ({dict(j)})")
    check(A.get("/api/jobs/counts").json()["quoted"] == quoted0 - 1, "the quoted tile counts one less")
    got = next(x for x in A.get("/api/jobs", params={"limit": 200}).json()["jobs"] if x["id"] == j1)
    check(got["status"] == "cancelled" and got["quote_outcome"] == "lost", "the job list says so (Aufträge)")
    check(B.post(f"/api/quotes/{q1_id}/reopen").status_code == 404, "another business cannot reopen it: 404")
    r = A.post(f"/api/quotes/{q1_id}/reopen")
    qr = q1("select status::text as status, lost_reason, lost_by from quotes where id = $1::uuid", q1_id)
    check(r.status_code == 200 and qr["status"] == "sent" and qr["lost_reason"] is None and qr["lost_by"] is None,
          "the lost quote is reopened: sent again, reason cleared")
    check(job(j1)["status"] == "quoted" and job(j1)["quote_outcome"] is None, "and the job is quoted again")
    c.cookies.clear()
    r = c.post(f"/api/portal/{tok1}/quotes/{q1_id}/accept", json={"name": "Paula Kundin"})
    check(r.status_code == 200 and job(j1)["status"] == "accepted",
          f"the customer accepts it in the portal: the job is accepted ({r.status_code} {detail(r)})")

    print("\n── 3b. a still-valid quote keeps the job quoted ──")
    j2 = new_job(A, "Fassade")
    q2a, _ = sent_quote(A, j2, future)
    q2b, tok2 = sent_quote(A, j2, future)
    A.post(f"/api/quotes/{q2a}/reject", json={"lost_reason": "price"})
    check(job(j2)["status"] == "quoted" and job(j2)["quote_outcome"] is None,
          "one of two lost: the job stays quoted")
    c.cookies.clear()
    r = c.post(f"/api/portal/{tok2}/quotes/{q2b}/accept", json={"name": "Paula Kundin"})
    check(r.status_code == 200 and job(j2)["status"] == "accepted",
          f"the other is accepted in the portal ({r.status_code} {detail(r)})")

    print("\n── 3c. the customer declines in the portal ──")
    j6 = new_job(A, "Stiegenhaus")
    q6, tok6 = sent_quote(A, j6, future)
    c.cookies.clear()
    r = c.post(f"/api/portal/{tok6}/quotes/{q6}/reject", json={"name": "Paula Kundin", "reason": "Zu teuer"})
    check(r.status_code == 200 and job(j6)["status"] == "cancelled" and job(j6)["quote_outcome"] == "lost",
          f"declined by the customer: the job is lost ({r.status_code})")
    sent_quote(A, j6, future)
    check(job(j6)["status"] == "quoted" and job(j6)["quote_outcome"] is None,
          "a new offer sent on the lost job: quoted again")

    print("\n── 3d. expired ──")
    past = (date.today() - timedelta(days=2)).isoformat()
    j3 = new_job(A, "Zaun")
    q3, _ = sent_quote(A, j3, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", q3, date.today() - timedelta(days=1))
    got = next(x for x in A.get("/api/jobs", params={"limit": 200}).json()["jobs"] if x["id"] == j3)
    check(got["status"] == "cancelled" and got["quote_outcome"] == "expired"
          and q1("select status::text as s from quotes where id = $1::uuid", q3)["s"] == "expired",
          f"past its date: quote abgelaufen, job left 'quoted' when the list is read ({got['status']}, {got.get('quote_outcome')})")
    r = A.post(f"/api/quotes/{q3}/reject", json={"lost_reason": "no_reply"})
    check(r.status_code == 409 and r.json()["detail"]["code"] == "quote_expired"
          and "abgelaufen" in r.json()["detail"]["message"],
          f"an expired quote is not marked lost on top: 409 quote_expired ({r.status_code} {detail(r)})")
    j4b = new_job(A, "Garage")
    q4a, tok4 = sent_quote(A, j4b, future)
    q4b, _ = sent_quote(A, j4b, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", q4b, date.today() - timedelta(days=1))
    c.cookies.clear()
    portal = c.get(f"/api/portal/{tok4}").json()
    check(q1("select status::text as s from quotes where id = $1::uuid", q4b)["s"] == "expired"
          and job(j4b)["status"] == "quoted", "the portal expires one; the other keeps the job quoted")
    r = c.post(f"/api/portal/{tok4}/quotes/{q4a}/accept", json={"name": "Paula Kundin"})
    check(r.status_code == 200 and job(j4b)["status"] == "accepted",
          f"the valid one is accepted in the portal ({r.status_code} {detail(r)})")
    j5 = new_job(A, "Keller")
    q5, _ = sent_quote(A, j5, future)
    jb5 = new_job(B, "Keller B")
    qb5, _ = sent_quote(B, jb5, future)
    ex("update quotes set valid_until = $2::date where id = any($1::uuid[])", [q5, qb5],
       date.today() - timedelta(days=1))
    c.cookies.clear()
    r = c.post("/api/me/purge-due", headers={"Authorization": f"Bearer {os.environ['PURGE_SECRET']}"})
    check(r.status_code == 200 and job(j5)["quote_outcome"] == "expired" and job(jb5)["quote_outcome"] == "expired",
          f"the nightly run expires and moves both businesses' jobs ({r.status_code})")
    r = A.post(f"/api/quotes/{q5}/reopen")
    vu = q1("select valid_until, status::text as s from quotes where id = $1::uuid", q5)
    check(r.status_code == 200 and vu["s"] == "sent" and vu["valid_until"] >= date.today()
          and job(j5)["status"] == "quoted" and job(j5)["quote_outcome"] is None,
          f"Wieder öffnen on an expired quote: sent again with a date ahead, the job quoted ({dict(vu)})")
    A.get("/api/quotes")
    check(q1("select status::text as s from quotes where id = $1::uuid", q5)["s"] == "sent"
          and job(j5)["status"] == "quoted", "and the next list read leaves it open")
    ex("update jobs set status = 'quoted', quote_outcome = null where id = $1::uuid", jb5)
    r = A.get("/api/jobs", params={"limit": 200})
    check(job(jb5)["status"] == "quoted", "reading one business's list moves no other business's job")
    check(jb5 not in [x["id"] for x in r.json()["jobs"]], "and does not show it")

    # ── 4. Auftrag → Projekt ──────────────────────────────────────────
    print("\n── 4. Auftrag → Projekt ──")
    proj = new_job(A, "Dachgeschoss Ausbau", mode="project")
    auf = new_job(A, "Elektrik Dachgeschoss")
    bproj = new_job(B, "Projekt B", mode="project")
    bauf = new_job(B, "Auftrag B")
    r = A.put(f"/api/jobs/{auf}/project", json={"project_id": proj})
    check(r.status_code == 200 and job(auf)["project_id"] == proj, f"assigned, and saved ({detail(r)})")
    d = A.get(f"/api/jobs/{auf}").json()
    check(d["project"] and d["project"]["id"] == proj and d["project"]["title"] == "Dachgeschoss Ausbau",
          "the job shows its project")
    d = A.get(f"/api/jobs/{proj}").json()
    check([x["id"] for x in d["project_jobs"]] == [auf], "the project lists its Auftrag")
    check([x["id"] for x in A.get("/api/jobs", params={"project_id": proj}).json()["jobs"]] == [auf],
          "GET /jobs?project_id= lists it")
    r = A.put(f"/api/jobs/{auf}/project", json={"project_id": bproj})
    check(r.status_code == 404 and job(auf)["project_id"] == proj, "another business's project: 404, unchanged")
    r = B.put(f"/api/jobs/{bauf}/project", json={"project_id": proj})
    check(r.status_code == 404 and job(bauf)["project_id"] is None, "B to A's project: 404")
    r = B.put(f"/api/jobs/{auf}/project", json={"project_id": bproj})
    check(r.status_code == 404 and job(auf)["project_id"] == proj, "B on A's job: 404")
    check(B.get("/api/jobs", params={"project_id": proj}).json()["jobs"] == [],
          "B listing A's project's Aufträge: nothing")
    check(A.put(f"/api/jobs/{auf}/project", json={"project_id": auf}).status_code == 404,
          "a plain job is no project: 404")
    other_p = new_job(A, "Zweites Projekt", mode="project")
    r = A.put(f"/api/jobs/{other_p}/project", json={"project_id": proj})
    check(r.status_code == 409, "a project into a project: 409")
    mk = new_job(A, "Wird ein Projekt")
    r = A.patch(f"/api/jobs/{mk}", json={"mode": "project"})
    check(r.status_code == 200 and job(mk)["mode"] == "project", "Aus Auftrag ein Projekt machen: saved")
    r = A.patch(f"/api/jobs/{proj}", json={"mode": "simple"})
    check(job(auf)["project_id"] is None, "a project made a plain job again lets go of its Aufträge")
    A.patch(f"/api/jobs/{proj}", json={"mode": "project"})
    A.put(f"/api/jobs/{auf}/project", json={"project_id": proj})

    print("\n── 4b. Solo has no Projekte ──")
    ex("update pro_profiles set plan = 'solo', plan_status = 'active' where id = $1", a_pro)
    auf2 = new_job(A, "Malerei Keller")
    r = A.put(f"/api/jobs/{auf2}/project", json={"project_id": proj})
    check(refused(r, "plan_feature") and r.json().get("feature") == "projects" and job(auf2)["project_id"] is None,
          f"assigning: 402 plan_feature ({r.status_code} {detail(r)})")
    r = A.patch(f"/api/jobs/{auf2}", json={"mode": "project"})
    check(refused(r, "plan_feature") and job(auf2)["mode"] == "simple", "making a project: 402 plan_feature")
    r = A.put(f"/api/jobs/{auf}/project", json={"project_id": None})
    check(r.status_code == 200 and job(auf)["project_id"] is None, "unlinking is allowed")

    # ── 5. review fixes ───────────────────────────────────────────────
    from repositories import jobs as jobs_mod        # noqa: E402
    from repositories import privacy as privacy_mod  # noqa: E402
    ex("update pro_profiles set plan = 'team_plus', plan_status = 'active' where id = $1", a_pro)
    yesterday = date.today() - timedelta(days=1)

    def jrow(jid):
        return q1("select status::text as status, quote_outcome, contract_amount, scheduled_start "
                  "from jobs where id = $1::uuid", jid)

    print("\n── 5a. Annehmen + Auftrag on an expired or lost job ──")
    je = new_job(A, "Abgelaufen, dann doch")
    qe, _ = sent_quote(A, je, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qe, yesterday)
    A.get("/api/jobs/counts")
    check(jrow(je)["status"] == "cancelled" and jrow(je)["quote_outcome"] == "expired", "expired first")
    check("accepted" in A.get(f"/api/jobs/{je}").json()["allowed_transitions"],
          "the job page offers the order (→ accepted) on an expired job")
    check(A.post(f"/api/quotes/{qe}/reopen").status_code == 200, "reopened")
    check(B.post(f"/api/quotes/{qe}/convert", json={"mode": "simple"}).status_code == 404,
          "another business cannot convert it: 404")
    start = (date.today() + timedelta(days=3)).isoformat() + "T08:00:00+00:00"
    end = (date.today() + timedelta(days=3)).isoformat() + "T12:00:00+00:00"
    r = A.post(f"/api/quotes/{qe}/convert",
               json={"mode": "simple", "scheduled_start": start, "scheduled_end": end})
    A.get("/api/jobs")
    j = jrow(je)
    check(r.status_code == 200 and j["status"] in ("accepted", "scheduled") and j["quote_outcome"] is None
          and j["contract_amount"] is not None,
          f"expired → reopen → convert: the job is ordered, with its amount ({r.status_code} {dict(j)})")
    appts = A.get("/api/jobs/appointments", params={"day": (date.today() + timedelta(days=3)).isoformat()}).json()
    check(je in [x["id"] for x in appts["appointments"]], "and its date is in the calendar")

    jl = new_job(A, "Verloren, dann doch")
    ql, _ = sent_quote(A, jl, future)
    A.post(f"/api/quotes/{ql}/reject", json={"lost_reason": "price"})
    check(jrow(jl)["quote_outcome"] == "lost", "lost first")
    r = A.post("/api/quotes", json={"job_id": jl, "lines": LINE, "valid_until": future})
    qd = r.json()["id"]
    check(jrow(jl)["quote_outcome"] == "lost", "a new draft alone keeps it lost")
    r = A.post(f"/api/quotes/{qd}/convert", json={"mode": "simple"})
    A.get("/api/jobs/counts")
    j = jrow(jl)
    check(r.status_code == 200 and j["status"] == "accepted" and j["quote_outcome"] is None
          and j["contract_amount"] is not None,
          f"lost + new draft → convert: accepted, with its amount ({r.status_code} {dict(j)})")

    print("\n── 5b. a quoted job with a date ahead is not cancelled ──")
    jd = new_job(A, "Besichtigung")
    qdd, _ = sent_quote(A, jd, future)
    r = A.patch(f"/api/jobs/{jd}/schedule", json={"scheduled_start": start, "scheduled_end": end})
    check(r.status_code == 200 and jrow(jd)["status"] == "quoted", "a site visit: still quoted")
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qdd, yesterday)
    A.get("/api/jobs/counts")
    check(jrow(jd)["status"] == "quoted" and jrow(jd)["quote_outcome"] is None,
          "its offer ran out, but the date ahead keeps it quoted")
    appts = A.get("/api/jobs/appointments", params={"day": (date.today() + timedelta(days=3)).isoformat()}).json()
    check(jd in [x["id"] for x in appts["appointments"]], "and in the calendar")
    ex("update jobs set scheduled_start = now() - interval '2 days', "
       "scheduled_end = now() - interval '2 days' + interval '1 hour' where id = $1::uuid", jd)
    A.get("/api/jobs/counts")
    check(jrow(jd)["quote_outcome"] == "expired", "once the date has passed it expires as any other")
    r = B.patch(f"/api/jobs/{jd}/status", json={"status": "accepted"})
    check(r.status_code == 404 and jrow(jd)["status"] == "cancelled", "another business cannot move it: 404")
    r = A.patch(f"/api/jobs/{jd}/status", json={"status": "accepted"})
    check(r.status_code == 200 and jrow(jd)["status"] == "accepted" and jrow(jd)["quote_outcome"] is None,
          f"order by phone: expired → accepted by hand ({r.status_code} {detail(r)})")
    A.get("/api/jobs/counts")
    check(jrow(jd)["status"] == "accepted", "and the next read leaves it accepted")
    other = new_job(A, "Von Hand storniert")
    A.patch(f"/api/jobs/{other}/status", json={"status": "cancelled"})
    check(A.patch(f"/api/jobs/{other}/status", json={"status": "accepted"}).status_code == 409,
          "a job cancelled by hand stays final")

    jo = new_job(A, "Auftrag per Telefon")
    qo, _ = sent_quote(A, jo, future)
    A.post(f"/api/quotes/{qo}/reject", json={})
    check(jrow(jo)["quote_outcome"] == "lost", "lost")
    r = A.patch(f"/api/jobs/{jo}/schedule",
                json={"scheduled_start": start, "scheduled_end": end, "order_confirmed": True})
    check(r.status_code == 200 and jrow(jo)["status"] == "scheduled" and jrow(jo)["quote_outcome"] is None,
          f"a date with the order confirmed: scheduled ({jrow(jo)['status']})")
    jv = new_job(A, "Neuer Termin")
    qv, _ = sent_quote(A, jv, future)
    A.post(f"/api/quotes/{qv}/reject", json={})
    r = A.patch(f"/api/jobs/{jv}/schedule", json={"scheduled_start": start, "scheduled_end": end})
    check(r.status_code == 200 and r.json()["status"] == "quoted" and jrow(jv)["status"] == "quoted",
          "a date ahead without the order: quoted again, back in the calendar")

    print("\n── 5c. an expired quote revised, or sent with a past date ──")
    jr = new_job(A, "Revision")
    qr0, _ = sent_quote(A, jr, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qr0, yesterday)
    A.get("/api/quotes")
    check(jrow(jr)["quote_outcome"] == "expired", "expired")
    r = A.post(f"/api/quotes/{qr0}/revise", json={"lines": LINE})
    check(r.status_code == 201 and r.json()["valid_until"] and r.json()["valid_until"][:10] >= date.today().isoformat(),
          f"the new version gets a date ahead ({r.status_code} {detail(r)})")
    qr1 = r.json()["id"]
    r = A.post(f"/api/quotes/{qr1}/send")
    A.get("/api/quotes")
    check(r.status_code == 200 and jrow(jr)["status"] == "quoted"
          and q1("select status::text as s from quotes where id = $1::uuid", qr1)["s"] == "sent",
          "sent: the job is quoted again and the version stays open")
    r = A.post("/api/quotes", json={"job_id": jr, "lines": LINE, "valid_until": future})
    qp = r.json()["id"]
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qp, yesterday)
    r = A.post(f"/api/quotes/{qp}/send")
    check(r.status_code == 409 and "Vergangenheit" in detail(r), f"a draft with a past date is not sent: 409 ({r.status_code})")
    jx = new_job(A, "Neues Datum")
    qx, _ = sent_quote(A, jx, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qx, yesterday)
    A.get("/api/quotes")
    given = (date.today() + timedelta(days=21)).isoformat()
    check(A.post(f"/api/quotes/{qx}/reopen", json={"valid_until": yesterday.isoformat()}).status_code == 400,
          "reopening with a past date: 400")
    r = A.post(f"/api/quotes/{qx}/reopen", json={"valid_until": given})
    check(r.status_code == 200 and str(r.json()["valid_until"])[:10] == given and jrow(jx)["status"] == "quoted",
          "reopened with the business's own date")

    print("\n── 5d. the customer's link after an offer ran out or was declined ──")
    jp = new_job(A, "Portal abgelaufen")
    qp1, tokp = sent_quote(A, jp, future)
    ex("update quotes set valid_until = $2::date where id = $1::uuid", qp1, yesterday)
    c.cookies.clear()
    pv = c.get(f"/api/portal/{tokp}").json()
    check(jrow(jp)["status"] == "cancelled" and pv["job"]["status"] == "quoted"
          and pv["job"].get("offer_outcome") == "expired",
          f"expired: the page is not told the job was cancelled ({pv['job'].get('status')})")
    jp2 = new_job(A, "Portal abgelehnt")
    qp2, tokp2 = sent_quote(A, jp2, future)
    c.cookies.clear()
    c.post(f"/api/portal/{tokp2}/quotes/{qp2}/reject", json={"name": "Paula Kundin", "reason": "Nein"})
    pv = c.get(f"/api/portal/{tokp2}").json()
    check(pv["job"]["status"] == "quoted" and pv["job"].get("offer_outcome") == "lost",
          f"declined by the customer: the same ({pv['job'].get('status')})")
    hand = new_job(A, "Portal storniert")
    _, tokh = sent_quote(A, hand, future)
    A.patch(f"/api/jobs/{hand}/status", json={"status": "cancelled"})
    c.cookies.clear()
    check(c.get(f"/api/portal/{tokh}").json()["job"]["status"] == "cancelled",
          "a job the business cancelled still reads cancelled")

    print("\n── 5e. before migration 099: lost, declined and reopened answer 200 ──")
    real_ready = jobs_mod.chain_ready

    async def not_ready():
        return False

    jn = new_job(A, "Vor 099")
    qn1, tokn = sent_quote(A, jn, future)
    qn2, _ = sent_quote(A, jn, future)
    qn3, _ = sent_quote(A, jn, future)
    ex("alter table quotes rename column lost_reason to lost_reason_099")
    ex("alter table quotes rename column lost_by to lost_by_099")
    jobs_mod.chain_ready = not_ready
    try:
        r1 = A.post(f"/api/quotes/{qn1}/reject", json={"reason": "zu teuer", "lost_reason": "price"})
        c.cookies.clear()
        r2 = c.post(f"/api/portal/{tokn}/quotes/{qn2}/reject", json={"name": "Paula Kundin", "reason": "Nein"})
        r3 = A.post(f"/api/quotes/{qn1}/reopen")
    finally:
        jobs_mod.chain_ready = real_ready
        ex("alter table quotes rename column lost_reason_099 to lost_reason")
        ex("alter table quotes rename column lost_by_099 to lost_by")
    check(r1.status_code == 200, f"marked lost: 200 ({r1.status_code} {detail(r1)})")
    check(r2.status_code == 200, f"declined in the portal: 200 ({r2.status_code} {detail(r2)})")
    check(r3.status_code == 200 and r3.json()["status"] == "sent", f"reopened: 200 ({r3.status_code} {detail(r3)})")

    print("\n── 5f. Kein Spam needs room only in Anfragen ──")
    pl = A.post("/api/jobs/from-lead", json={"title": "Projektanfrage", "source": "phone", "mode": "project",
                                             "customer": {"name": "Projekt Kunde"}})
    check(pl.status_code == 201, f"a project-mode lead ({pl.status_code} {detail(pl)})")
    pl = str(pl.json()["job"]["id"])
    check(A.post(f"/api/jobs/{pl}/spam").status_code == 200, "marked as spam")
    ex("update pro_profiles set plan = 'solo', plan_status = 'active' where id = $1", a_pro)
    r = A.post(f"/api/jobs/{pl}/unspam")
    check(r.status_code == 200 and job(pl)["lead_spam_at"] is None,
          f"on Solo (no Projekte) it still comes back out of Spam ({r.status_code} {detail(r)})")
    ex("update pro_profiles set plan = 'team_plus', plan_status = 'active' where id = $1", a_pro)

    print("\n── 5g. the customer comes back with the type the enquiry had ──")
    r, lt = enquire("alpha", "Firma Bau GmbH", email="buero@bau.example")
    p = q1("select lead_payload from jobs where id = $1::uuid", lt)["lead_payload"]
    p = json.loads(p) if isinstance(p, str) else p
    check(p.get("customer_type") == "private", "intake keeps the customer type in the payload")
    ex("update jobs set lead_payload = jsonb_set(lead_payload, '{customer_type}', '\"business\"') "
       "where id = $1::uuid", lt)
    ex("update customers set type = 'business' where id = (select customer_id from jobs where id = $1::uuid)", lt)
    A.post(f"/api/jobs/{lt}/decline", json={})
    A.post(f"/api/jobs/{lt}/reopen")
    check(q1("select c.type::text as t from customers c join jobs j on j.customer_id = c.id "
             "where j.id = $1::uuid", lt)["t"] == "business", "a business enquiry reopened: business again")
    A.post(f"/api/jobs/{lt}/spam")
    A.post(f"/api/jobs/{lt}/unspam")
    check(q1("select c.type::text as t from customers c join jobs j on j.customer_id = c.id "
             "where j.id = $1::uuid", lt)["t"] == "business", "and out of Spam: business again")
    ex("update jobs set lead_payload = lead_payload - 'customer_type' where id = $1::uuid", lt)
    A.post(f"/api/jobs/{lt}/decline", json={})
    A.post(f"/api/jobs/{lt}/reopen")
    check(q1("select c.type::text as t from customers c join jobs j on j.customer_id = c.id "
             "where j.id = $1::uuid", lt)["t"] == "private", "an older enquiry without it: private")

    print("\n── 5h. a project's Aufträge show their state; a deleted project lets go ──")
    pj = new_job(A, "Projekt mit Aufträgen", mode="project")
    aj = new_job(A, "Auftrag im Projekt")
    A.put(f"/api/jobs/{aj}/project", json={"project_id": pj})
    qa, _ = sent_quote(A, aj, future)
    A.post(f"/api/quotes/{qa}/reject", json={})
    row = next(x for x in A.get(f"/api/jobs/{pj}").json()["project_jobs"] if x["id"] == aj)
    check(row["status"] == "cancelled" and row["quote_outcome"] == "lost" and "lead_spam_at" in row,
          f"the project's list carries the reason ({row})")
    bpj = new_job(B, "B Projekt", mode="project")
    baj = new_job(B, "B Auftrag")
    r = B.put(f"/api/jobs/{baj}/project", json={"project_id": bpj})
    check(r.status_code == 200, f"B links its own Auftrag ({r.status_code} {detail(r)})")
    check(B.delete(f"/api/jobs/{pj}").status_code == 404 and job(aj)["project_id"] == pj,
          "another business cannot delete it: 404, link kept")
    check(A.delete(f"/api/jobs/{pj}").status_code == 200, "deleted")
    check(job(aj)["project_id"] is None and A.get("/api/jobs", params={"project_id": pj}).json()["jobs"] == [],
          "its Auftrag belongs to no project any more")
    check(job(baj)["project_id"] == bpj, "another business's link is untouched")

    print("\n── 5i. erasure takes the spam sender and the history ──")
    g_mail = register(c, "gamma")
    G = As(c, g_mail)
    g_pro = pro_of(g_mail)
    widget(G, "gamma")
    ex("update pro_profiles set plan = 'team_plus', plan_status = 'active' where id = $1", g_pro)
    r, gd = enquire("gamma", "Dora Decline", email="dora@kunde.example", phone="0664 7654321")
    G.post(f"/api/jobs/{gd}/decline", json={"reason": "Dora wohnt zu weit weg"})
    G.post(f"/api/jobs/{gd}/reopen")
    r, gs = enquire("gamma", "Sepp Spam", email="sepp@junk.example", phone="0664 1112223")
    G.post(f"/api/jobs/{gs}/spam")
    cust = job(gd)["customer_id"]
    for jid in (gd, gs):
        r = G.post("/api/invoices", json={"job_id": jid, "customer_id": cust,
                                          "lines": [{"description": "Anfahrt", "qty": 1, "unit": "pauschal",
                                                     "unit_price": 50}]})
        check(r.status_code in (200, 201), f"an invoice keeps the job ({r.status_code} {detail(r)})")
    guser = q1("select id::text as id, email::text as email from users where email = $1", g_mail)
    exp = c.portal.call(privacy_mod.export, {"id": guser["id"], "email": guser["email"]})
    check(any(e["action"] == "declined" for e in exp["data"].get("lead_events", [])),
          "the export carries the enquiry history")
    check(job(gs)["lead_spam_email"] == "sepp@junk.example", "before: the spam sender is on the job")
    b_events = q1("select count(*) as n from lead_events where pro_id = $1", a_pro)["n"]
    ex("update users set deletion_scheduled_for = now() - interval '1 day' where email = $1", g_mail)
    c.cookies.clear()
    r = c.post("/api/me/purge-due", headers={"Authorization": f"Bearer {os.environ['PURGE_SECRET']}"})
    check(r.status_code == 200, f"the erasure ran ({r.status_code} {detail(r)})")
    kept = q("select id::text as id, lead_spam_email, lead_spam_phone, lead_payload, lead_decline_reason "
             "from jobs where pro_id = $1", g_pro)
    check({gd, gs} <= {k["id"] for k in kept}, "both jobs kept for their invoices")
    check(all(k["lead_spam_email"] is None and k["lead_spam_phone"] is None and k["lead_payload"] is None
              for k in kept), "no sender e-mail, phone or payload left on them")
    check(q1("select count(*) as n from lead_events where pro_id = $1", g_pro)["n"] == 0,
          "the enquiry history with its decline reason is gone")
    check(q1("select count(*) as n from lead_events where pro_id = $1", a_pro)["n"] == b_events,
          "another business's history is untouched")

    print("\n── nothing of A's in B's lists ──")
    bl = B.get("/api/jobs/leads", params={"filter": "spam"}).json()
    check(bl["leads"] == [] and bl["counts"]["spam"] == 0, "B's spam tab is empty")
    check(not q("select 1 from lead_events where pro_id = $1", b_pro), "no history rows for B")

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("ALL OK")
