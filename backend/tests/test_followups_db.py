"""Review requests and maintenance reminders (B5-JOBS, migration 114) through
the real routes and a real database. Mail is captured, never sent.

    DATABASE_URL=postgresql://... python backend/tests/test_followups_db.py

1. The review link: https only, clearable.
2. Asking for a review: only after the job is finished and accepted; e-mail
   only with the customer's consent, stored with time and user; at most one
   request per job unless repeated on purpose; a double click logs once; a
   failed mail does not count; nothing goes through the generic mail route.
3. Maintenance: one notice in the app per visit not scheduled yet, within
   the contract's days; "Termin steht" or a new time by hand ends it; a
   contract change opens a confirmed visit again.
4. The customer's message: proposed or fixed date, no attachment, logged.
5. The customer's automatic reminder: off by default, only for a scheduled
   visit, once per visit, skipped without mailer, address or plan; a failed
   one is tried again.
6. Cross-tenant: 404 everywhere, nothing in the other business's Heute.
7. Export and erasure.
"""
from __future__ import annotations

import sys
from datetime import timedelta

from _b5_jobs import (As, CRON, Db, MODE, OUTBOX, PID, TestClient, check, code, detail, entry,
                      finish, key, mailer)

from repositories import privacy  # noqa: E402
from services import local_time  # noqa: E402

LINK = "https://g.page/r/Beispiel/review"

with TestClient(entry.app) as c:
    db = Db(c)
    check(db.val("select relrowsecurity from pg_class where relname = 'review_requests'"), "RLS on")
    A, B = As(c, "alpha"), As(c, "beta")
    mail = f"erika-{PID}@kunde.example"
    cust = A.customer("Kundin Erika", mail, "+43 660 1234567")

    print("\n── 1. the review link ──")
    for bad in ("http://g.page/r/x", "g.page/r/x", "https://localhost/x", "https://user:pw@g.page/x",
                "https://10.0.0.1/x", "https://g.page/a b", "javascript:alert(1)", "https://g.page:8443/x",
                "https://g.page/" + "a" * 600):
        check(A.patch("/api/profile/pro", json={"review_url": bad}).status_code == 422, f"refused: {bad[:40]}")
    r = A.patch("/api/profile/pro", json={"review_url": f" {LINK} "})
    check(r.status_code == 200 and A.get("/api/profile/pro").json()["review_url"] == LINK, "saved, trimmed")
    A.patch("/api/profile/pro", json={"review_url": ""})
    check(A.get("/api/profile/pro").json()["review_url"] is None, "an empty field removes it")

    print("\n── 2. asking for a review ──")
    job = A.post("/api/jobs", json={"title": "Therme tauschen", "customer_id": cust}).json()["id"]
    url = f"/api/jobs/{job}/review-request"

    def refusal():
        d = A.get(url).json()
        return None if d["can_ask"] else d["refusal"]["code"]

    def ask(who=A, **kw):
        return who.post(url, json={"idempotency_key": key(), **kw})

    check(refusal() == "not_finished", "an open job: not yet")
    db.ex("update jobs set status = 'completed', completed_at = now() where id = $1::uuid", job)
    check(refusal() == "not_accepted" and code(ask(channel="copy")) == "not_accepted",
          "finished without acceptance: not yet")
    db.ex("update jobs set abnahme_at = now() where id = $1::uuid", job)
    check(refusal() == "no_link", "no link saved")
    check(A.get("/api/followups").json()["reviews"] == [], "Heute offers nothing without a link")
    A.patch("/api/profile/pro", json={"review_url": LINK})
    d = A.get(url).json()
    check(d["can_ask"] and d["can_mail"] and LINK in d["text"] and "Therme tauschen" in d["text"]
          and d["phone"] and d["to"] == mail and not d["asked"], f"prepared ({detail(A.get(url))[:80]})")
    check([x["id"] for x in A.get("/api/followups").json()["reviews"]] == [job], "Heute offers it")
    n = len(OUTBOX)
    r = ask(channel="email", subject="Bitte", text="Text " + LINK)
    check(r.status_code == 422 and code(r) == "consent_required" and len(OUTBOX) == n,
          "e-mail without the customer's consent: refused, nothing sent")
    check(db.val("select count(*) from review_requests") == 0, "and nothing logged")
    r = A.post(f"/api/documents/review/{job}/email", json={"subject": "S", "text": "T", "idempotency_key": key()})
    check(r.status_code == 404, "no way round it through the generic mail route")
    MODE["configured"] = False
    r = ask(channel="email", consent=True, subject="Bitte", text="Text")
    check(r.status_code == 503 and code(r) == "mailer_off"
          and db.val("select count(*) from review_requests") == 0, "no mailer: refused, not a request")
    MODE["configured"] = True
    MODE["result"] = mailer.REFUSED
    r = ask(channel="email", consent=True, subject="Bitte", text="Text")
    check(r.status_code == 200 and r.json()["requests"][0]["failed"] and not A.get(url).json()["asked"],
          "a failed mail is logged and does not count")
    MODE["result"] = mailer.SENT
    k, n = key(), len(OUTBOX)
    body = {"channel": "email", "consent": True, "subject": "Bitte", "text": "Eigener Text " + LINK,
            "idempotency_key": k}
    r1, r2 = A.post(url, json=body), A.post(url, json=body)
    check(r1.status_code == 200 and r2.json()["duplicate"] and len(OUTBOX) == n + 1, "a double click sends once")
    m = OUTBOX[-1]
    check(m["to"] == mail and "Eigener Text" in m["text"] and not m["attachments"], "the edited text, no attachment")
    row = db.q("select * from review_requests where job_id = $1::uuid and not failed", job)[0]
    uid = db.val("select id from users where email = $1", A.email)
    check(row["consent_at"] is not None and str(row["consent_by"]) == str(uid) == str(row["requested_by"])
          and row["delivery_id"], "consent stored with time and user, linked to the mail")
    check(code(ask(channel="whatsapp")) == "already_asked", "asked once: a second one is refused")
    check(A.get("/api/followups").json()["reviews"] == [], "Heute no longer offers it")
    r = ask(channel="whatsapp", again=True)
    check(r.status_code == 200 and r.json()["requests"][0]["is_repeat"]
          and r.json()["requests"][0]["consent_at"] is None, "repeated on purpose: logged as such")
    check(ask(channel="sms").status_code == 422, "an unknown channel")

    print("\n── 3. maintenance notices ──")
    today = local_time.today("AT")

    def contract(who, cu, days, title, **kw):
        r = who.post("/api/recurring", json={
            "customer_id": cu, "title": title, "cadence": "yearly",
            "starts_on": (today + timedelta(days=days)).isoformat(), "visit_time": "09:00", **kw})
        assert r.status_code == 201, detail(r)
        cid = r.json()["id"]
        return cid, who.get(f"/api/recurring/{cid}/visits").json()["visits"][0]["id"]

    def cron():
        r = c.get("/api/cron/maintenance_reminders", headers=CRON)
        assert r.status_code == 200, detail(r)
        return r.json()["result"]

    def notes(job_id):
        return db.val("select count(*) from notifications where kind = 'maintenance_due' and job_id = $1::uuid", job_id)

    near, v_near = contract(A, cust, 10, "Thermenwartung")
    c0 = A.get(f"/api/recurring/{near}").json()
    check((c0["remind_days"], c0["remind_customer"], c0["remind_customer_days"]) == (14, False, 3), "defaults: 14 days, customer off")
    far, v_far = contract(A, cust, 30, "Später")
    none, v_none = contract(A, cust, 5, "Ohne Hinweis", remind_days=0)
    fixed, v_fixed = contract(A, cust, 6, "Schon fix")
    check(A.post(f"/api/recurring/{fixed}/visits/{v_fixed}/confirm").status_code == 200, "Termin steht")
    check([v["id"] for v in A.get("/api/followups").json()["visits"]] == [v_near], "Heute lists the one to schedule")
    r1, r2 = cron(), cron()
    check(r1["visit_notices"] == 1 and r2["visit_notices"] == 0, f"one notice, a second run writes none ({r1})")
    check([notes(v) for v in (v_near, v_far, v_none, v_fixed)] == [1, 0, 0, 0], "only for the visit due and open")
    check(len([m for m in OUTBOX if "Thermenwartung" in m["subject"]]) == 0, "and no mail")
    check(A.patch(f"/api/recurring/{far}", json={"remind_days": 45}).status_code == 200 and cron()["visit_notices"] == 1,
          "the days are the contract's own")
    start = db.val("select scheduled_start from jobs where id = $1::uuid", v_far)
    A.patch(f"/api/jobs/{v_far}", json={"scheduled_start": start.isoformat(), "title": "Später"})
    check(db.val("select visit_confirmed_at from jobs where id = $1::uuid", v_far) is None, "saving the same time confirms nothing")
    r = A.patch(f"/api/jobs/{v_far}/schedule", json={
        "scheduled_start": (start + timedelta(hours=2)).isoformat(), "scheduled_end": (start + timedelta(hours=3)).isoformat()})
    check(r.status_code == 200 and db.val("select visit_confirmed_at from jobs where id = $1::uuid", v_far) is not None,
          "a new time set by hand counts as scheduled")
    A.patch(f"/api/recurring/{fixed}", json={"visit_time": "11:00"})
    check(db.val("select visit_confirmed_at from jobs where id = $1::uuid", v_fixed) is None, "moved by the contract: open again")

    print("\n── 4. the customer's message ──")
    murl = f"/api/documents/visit/{v_near}/email"
    d = A.get(murl).json()
    when = (today + timedelta(days=10)).strftime("%d.%m.%Y")
    check(d["can_send"] and d["attachment"] is None and "Vorschlag" in d["text"] and when in d["text"]
          and "09:00" in d["text"] and d["phone"], f"a proposal while the date is open ({d['text'][:120]!r})")
    A.post(f"/api/recurring/{near}/visits/{v_near}/confirm")
    d = A.get(murl).json()
    check("erinnern" in d["text"] and when in d["text"], "a reminder once it is fixed")
    n = len(OUTBOX)
    r = A.post(murl, json={"subject": d["subject"], "text": d["text"], "idempotency_key": key()})
    check(r.status_code == 200 and r.json()["delivery"]["status"] == "sent" and len(OUTBOX) == n + 1
          and not OUTBOX[-1]["attachments"], "sent by a click, logged, no attachment")
    vis = A.get(f"/api/recurring/{near}/visits").json()["visits"][0]
    check(vis["customer_mailed_at"] and vis["visit_confirmed_at"] and vis["scheduled_start"], "the contract file shows it")
    check(len(A.get(f"/api/documents/visit/{v_near}/deliveries").json()["deliveries"]) == 1, "and the log")

    print("\n── 5. automatic reminders ──")
    n = len(OUTBOX)
    cid, vid = contract(A, cust, 2, "Auto")
    A.post(f"/api/recurring/{cid}/visits/{vid}/confirm")
    cron()
    check(len(OUTBOX) == n, "off by default: nobody is written to")
    A.patch(f"/api/recurring/{cid}", json={"remind_customer": True})
    db.ex("update jobs set visit_confirmed_at = null where id = $1::uuid", vid)
    cron()
    check(len(OUTBOX) == n, "on, but the date is not fixed: nothing")
    A.post(f"/api/recurring/{cid}/visits/{vid}/confirm")
    MODE["configured"] = False
    cron()
    check(len(OUTBOX) == n and db.val("select count(*) from document_deliveries where job_id = $1::uuid", vid) == 0,
          "no mailer: skipped")
    MODE["configured"] = True
    db.ex("update pro_profiles set trial_ends_at = now() - interval '2 days' where id = $1::uuid", A.pro)
    cron()
    check(len(OUTBOX) == n, "the plan ended: skipped")
    db.ex("update pro_profiles set trial_ends_at = now() + interval '20 days' where id = $1::uuid", A.pro)
    MODE["result"] = mailer.REFUSED
    r = cron()
    check(r["visit_mails_failed"] == 1 and len(OUTBOX) == n + 1, "a failed one is logged")
    MODE["result"] = mailer.SENT
    r1, r2 = cron(), cron()
    check(r1["visit_mails"] == 1 and r2["visit_mails"] == 0 and len(OUTBOX) == n + 2, f"tried again, then once per visit ({r1}, {r2})")
    check(OUTBOX[-1]["to"] == mail and "Auto" in OUTBOX[-1]["subject"], "to the customer")
    cid3, vid3 = contract(A, cust, 9, "Drei Tage", remind_customer=True)
    A.post(f"/api/recurring/{cid3}/visits/{vid3}/confirm")
    cidn, vidn = contract(A, A.customer("Kunde Ohne"), 2, "Ohne Adresse", remind_customer=True)
    A.post(f"/api/recurring/{cidn}/visits/{vidn}/confirm")
    cidm, vidm = contract(A, cust, 2, "Schon geschrieben", remind_customer=True)
    A.post(f"/api/recurring/{cidm}/visits/{vidm}/confirm")
    A.post(f"/api/documents/visit/{vidm}/email", json={"subject": "S", "text": "T", "idempotency_key": key()})
    n = len(OUTBOX)
    cron()
    check(len(OUTBOX) == n, "too early, no address, or just written to by hand: nothing")
    check(A.patch(f"/api/recurring/{cid}", json={"remind_customer_days": 99}).status_code == 422, "at most 30 days")

    print("\n── 6. another business ──")
    before = db.val("select count(*) from review_requests")
    check([x.status_code for x in (B.get(url), ask(B, channel="copy"), B.get(murl),
          B.post(murl, json={"subject": "S", "text": "T", "idempotency_key": key()}),
          B.get(f"/api/documents/visit/{v_near}/deliveries"),
          B.post(f"/api/recurring/{near}/visits/{v_near}/confirm"))] == [404] * 6, "404 on every route")
    bc, _ = contract(B, B.customer("Kunde B"), 40, "B")
    check(B.post(f"/api/recurring/{bc}/visits/{v_near}/confirm").status_code == 404, "through an own contract: 404")
    check(B.get("/api/followups").json() == {"visits": [], "reviews": []}, "nothing of A in B's Heute")
    check(db.val("select count(*) from review_requests") == before, "nothing logged")

    print("\n── 7. export and erasure ──")
    user = dict(db.q("select * from users where email = $1", A.email)[0])
    user["id"] = str(user["id"])
    data = c.portal.call(privacy.export, user)["data"]
    check(len(data["review_requests"]) == 3 and any(r["consent_at"] for r in data["review_requests"]),
          "the export lists the requests with the consent")
    check(any(str(d["job_id"]) == v_near for d in data["document_deliveries"]), "and which visit a mail was about")
    check(not c.portal.call(privacy.export, dict(user, id=str(db.val("select id from users where email = $1", B.email))))
          ["data"]["review_requests"], "B's export has none of them")
    db.ex("update users set deletion_requested_at = now() - interval '40 days', "
          "deletion_scheduled_for = now() - interval '1 day' where email = $1", A.email)
    r = c.get("/api/cron/maintenance_reminders", headers=CRON)
    check(r.status_code == 200, "an account waiting for its deletion is left alone")
    r = c.get("/api/cron/erasure", headers=CRON)
    check(r.status_code == 200, f"erased ({detail(r)})")
    check(db.val("select count(*) from review_requests where pro_id = $1::uuid", A.pro) == 0
          and db.val("select count(*) from document_deliveries where pro_id = $1::uuid", A.pro) == 0
          and db.val("select review_url from pro_profiles where id = $1::uuid", A.pro) is None,
          "requests, log and link are gone")

sys.exit(finish())
