"""Employees with their own login (migration 113), against a real database.

    DATABASE_URL=postgresql://... python backend/tests/test_staff_db.py

What it holds down: the database refuses an employee who owns a business or
changes into another kind of account; the invitation link is hashed, spent
once, expires, can be renewed and withdrawn, and never opens an address that
has an account; every mounted route answers an employee as the one list
says; two businesses never see each other; ending an access or the plan ends
the session at once and keeps the hours; one running timer per person; no
money in /api/my-work; who did it is the real person; export and erasure.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
ADMIN = f"staff-admin-{PID}@staff-local.example.com"
import logging  # noqa: E402
logging.getLogger("httpx").setLevel(logging.WARNING)
os.environ.setdefault("JWT_SECRET", "staff-local-only-not-a-secret")
os.environ["REGISTRATION_MODE"] = "open"
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ["ADMIN_EMAILS"] = ADMIN
os.environ["PURGE_SECRET"] = "staff-local-purge"
for k in ("VERCEL", "TURNSTILE_SITE_KEY", "RESEND_API_KEY", "SMTP_HOST", "FRONTEND_URL"):
    os.environ.pop(k, None)

import asyncpg  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

import auth  # noqa: E402
from db import pg  # noqa: E402
from repositories import privacy, staff as staff_repo  # noqa: E402
from services import staff_access, storage  # noqa: E402

PW = "Sichergenug!23"
ZERO = "00000000-0000-0000-0000-000000000000"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


class As:
    """A person with their own cookies on the shared client."""

    def __init__(self, c, email):
        self.c, self.email, self.cookies = c, email, {}

    def login(self, pw=PW):
        self.c.cookies.clear()
        r = self.c.post("/api/auth/login", json={"email": self.email, "password": pw})
        self.cookies = dict(self.c.cookies)
        return r

    def __call__(self, method, url, **kw):
        self.c.cookies.clear()
        for k, v in self.cookies.items():
            self.c.cookies.set(k, v)
        return self.c.request(method, url, **kw)


def business(c, tag):
    email = f"staff-{tag}-{PID}@staff-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": PW, "name": f"Inhaber {tag}",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code == 201, r.text
    a = As(c, email)
    a.login()
    r = a("POST", "/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de", "trades": ["painting"],
        "bank_iban": "AT611904300234573201"})
    assert r.status_code < 400, r.text[:200]
    return a


with TestClient(entry.app) as c:
    run = c.portal.call

    def val(sql, *a):
        return run(pg.fetchval, sql, *a)

    def ex(sql, *a):
        return run(pg.execute, sql, *a)

    def refused_by_db(sql, *a):
        try:
            ex(sql, *a)
            return False
        except asyncpg.PostgresError:
            return True

    A, B = business(c, "alpha"), business(c, "beta")
    a_pro = str(val("select p.id from pro_profiles p join users u on u.id = p.user_id where u.email = $1", A.email))
    b_pro = str(val("select p.id from pro_profiles p join users u on u.id = p.user_id where u.email = $1", B.email))
    a_uid = str(val("select id from users where email = $1", A.email))

    def job(who, title, **kw):
        n = val("select count(*) from customers")
        cust = who("POST", "/api/customers", json={"name": f"Kundin {title}", "phone": f"+43 1 555 01{n}",
                                                   "address": "Kundenweg 1", "postal_code": "1010", "city": "Wien",
                                                   "force": True})
        assert cust.status_code == 201, cust.text
        r = who("POST", "/api/jobs", json={"title": title, "customer_id": cust.json()["customer"]["id"], **kw})
        assert r.status_code == 201, r.text
        return r.json()["id"]

    print("── inviting ──")
    mail_w = f"worker-{PID}@staff-local.example.com"
    r = A("POST", "/api/staff", json={"name": " Wanda  Werk ", "role": "worker", "email": mail_w.upper()})
    check(r.status_code == 201 and r.json()["link"].endswith(r.json()["link"].split("token=")[1])
          and "/einladung?token=" in r.json()["link"], f"an invitation with a link to copy ({r.status_code})")
    inv = r.json()
    w_id, w_tok = inv["member"]["id"], inv["link"].split("token=")[1]
    check(inv["mail"] == "not_configured" and inv["member"]["status"] == "invited"
          and inv["member"]["name"] == "Wanda Werk", "says that no mail went out; open")
    stored = val("select token_hash from staff_invitations where staff_id = $1::uuid", w_id)
    check(stored == hashlib.sha256(w_tok.encode()).hexdigest() and stored != w_tok, "only the hash is stored")
    check(w_tok not in json.dumps(A("GET", "/api/staff").json()) and stored not in A("GET", "/api/staff").text,
          "the list shows neither link nor hash")
    r1 = A("POST", "/api/staff", json={"name": "X", "email": B.email})
    r2 = A("POST", "/api/staff", json={"name": "X", "email": ADMIN})
    r3 = A("POST", "/api/staff", json={"name": "X", "email": mail_w})
    check([r1.status_code, r2.status_code, r3.status_code] == [409] * 3
          and r1.json()["detail"] == r2.json()["detail"] == r3.json()["detail"],
          "an address with an account, an admin's and an invited one: refused, all with one answer")
    check(A("POST", "/api/staff", json={"name": "X"}).status_code == 400, "neither mail nor phone: refused")
    check(A("POST", "/api/staff", json={"name": "X", "phone": "1", "role": "admin"}).status_code == 422,
          "no role but office and worker")

    print("── accepting ──")
    c.cookies.clear()
    r = c.post("/api/auth/staff-invite/check", json={"token": w_tok})
    check(r.status_code == 200 and r.json() == {"name": "Wanda Werk", "business_name": "Betrieb alpha",
                                                "role": "worker", "email": mail_w}, f"the link says for whom ({r.text[:120]})")
    check(c.post("/api/auth/staff-invite/check", json={"token": "x" * 40}).status_code == 400, "a made-up link: 400")
    check(c.post("/api/auth/staff-invite/accept", json={"token": w_tok, "password": "kurz"}).status_code == 422,
          "the password rule of sign-up")
    r = A("POST", f"/api/staff/{w_id}/link")
    w_tok2 = r.json()["link"].split("token=")[1]
    c.cookies.clear()
    check(c.post("/api/auth/staff-invite/accept", json={"token": w_tok, "password": PW}).status_code == 400,
          "sent again: the earlier link is dead")
    ex("update staff_invitations set expires_at = now() - interval '1 minute' where staff_id = $1::uuid", w_id)
    check(c.post("/api/auth/staff-invite/accept", json={"token": w_tok2, "password": PW}).status_code == 400,
          "an expired link: refused")
    check(A("GET", "/api/staff").json()["staff"][0]["status"] == "expired", "and the list says so")
    w_tok3 = A("POST", f"/api/staff/{w_id}/link").json()["link"].split("token=")[1]
    c.cookies.clear()
    r = c.post("/api/auth/staff-invite/accept", json={
        "token": w_tok3, "password": PW, "email": f"anders-{PID}@staff-local.example.com", "lang": "tr"})
    u = r.json()
    check(r.status_code == 201 and u["email"] == mail_w and u["role"] == "staff" and u["lang"] == "tr"
          and u["staff"]["role"] == "worker" and u["is_admin"] is False and u["onboarding_complete"],
          f"accepted with the invited address, not another one typed in ({r.text[:160]})")
    check(c.get("/api/auth/me").status_code == 200, "and signed in")
    check(c.post("/api/auth/staff-invite/accept", json={"token": w_tok3, "password": PW}).status_code == 400,
          "the link works once")
    w_uid = u["id"]
    W = As(c, mail_w)
    check(W.login().status_code == 200, "signs in with the password")

    # by phone: the person enters the address
    o_inv = A("POST", "/api/staff", json={"name": "Olga Office", "role": "office", "phone": "+43 660 1"}).json()
    o_id, o_tok = o_inv["member"]["id"], o_inv["link"].split("token=")[1]
    check(o_inv["mail"] == "no_address", "by phone: nothing is mailed")
    c.cookies.clear()
    check(c.post("/api/auth/staff-invite/accept", json={"token": o_tok, "password": PW}).status_code == 400,
          "without an address: asked for")
    for taken in (B.email, ADMIN):
        check(c.post("/api/auth/staff-invite/accept",
                     json={"token": o_tok, "password": PW, "email": taken}).status_code == 409,
              "an address that is taken, or an admin's: refused, the account untouched")
    mail_o = f"office-{PID}@staff-local.example.com"
    r = c.post("/api/auth/staff-invite/accept", json={"token": o_tok, "password": PW, "email": mail_o})
    check(r.status_code == 201, f"and with a free one accepted ({r.text[:100]})")
    O = As(c, mail_o)
    O.login()
    o_uid = r.json()["id"]
    check(As(c, B.email).login().status_code == 200, "the other account's password still works")
    r = A("DELETE", f"/api/staff/{w_id}")
    check(r.status_code == 409, "an accepted invitation cannot be withdrawn")
    tmp = A("POST", "/api/staff", json={"name": "Weg", "phone": "1"}).json()
    check(A("DELETE", f"/api/staff/{tmp['member']['id']}").status_code == 200, "an open one can")
    c.cookies.clear()
    check(c.post("/api/auth/staff-invite/check",
                 json={"token": tmp["link"].split("token=")[1]}).status_code == 400, "and its link is dead")

    print("── what the database refuses by itself ──")
    check(refused_by_db("insert into pro_profiles (user_id) values ($1::uuid)", w_uid), "an employee owning a business")
    check(refused_by_db("update users set role = 'admin' where id = $1::uuid", w_uid), "an employee becoming admin")
    check(refused_by_db("update users set role = 'tradesperson' where id = $1::uuid", w_uid), "or a business owner")
    check(refused_by_db("update users set role = 'staff' where id = $1::uuid", a_uid), "an owner becoming an employee")
    check(refused_by_db("insert into staff_members (pro_id, display_name, user_id) values ($1::uuid, 'x', $2::uuid)",
                        b_pro, w_uid), "one login in two businesses")
    check(refused_by_db("insert into staff_members (pro_id, display_name, user_id) values ($1::uuid, 'x', $2::uuid)",
                        b_pro, a_uid), "an owner's login on a staff list")
    check(refused_by_db("update staff_members set pro_id = $2::uuid where id = $1::uuid", w_id, b_pro),
          "moving somebody to another business")
    ex("update users set email = $2, is_email_verified = true where id = $1::uuid", w_uid, ADMIN)
    r = As(c, ADMIN)
    check(r.login().json()["is_admin"] is False and r("GET", "/api/admin/users").status_code == 403,
          "an admin's address on an employee's row is still no admin")
    ex("update users set email = $2, is_email_verified = false where id = $1::uuid", w_uid, mail_w)

    print("── every mounted route, as office and as worker ──")
    allow = {"office": staff_access.OFFICE_ROUTES, "worker": staff_access.WORKER_ROUTES}
    skip = {"POST /api/auth/logout-all", "POST /api/auth/change-password", "PATCH /api/auth/language",
            "GET /api/weather"}      # asks a service outside
    session = {auth.get_current_user, auth.require_admin}

    def deps(d, out):
        for s in d.dependencies:
            out.add(s.call)
            deps(s, out)
        return out
    for name, who in (("office", O), ("worker", W)):
        n, wrong = 0, []
        for route in entry.app.routes:
            if getattr(route, "dependant", None) is None or not deps(route.dependant, set()) & session:
                continue
            for m in sorted(route.methods):
                key = f"{m} {route.path}"
                if key in skip:
                    continue
                r = who(m, re.sub(r"\{[^}]+\}", ZERO, route.path), **({} if m in ("GET", "DELETE") else {"json": {}}))
                n += 1
                listed = key in allow[name]
                is_refused = r.status_code == 403
                if listed == is_refused or r.status_code == 401:
                    wrong.append(f"{key} -> {r.status_code}")
        check(n > 400 and not wrong, f"{name}: {n} routes answer as the list says ({wrong[:6]})")

    print("── jobs, and who is on them ──")
    j1 = job(A, "Wohnung streichen", description="Zwei Räume", notes="Schlüssel beim Nachbarn")
    j2 = job(A, "Stiege streichen")
    jb = job(B, "Fremder Auftrag")
    ex("update jobs set contract_amount = 4711 where id = $1::uuid", j1)
    task = A("POST", f"/api/jobs/{j1}/tasks", json={"title": "Abkleben"}).json()["id"]
    b_staff = B("POST", "/api/staff", json={"name": "Berta Beta", "phone": "1"}).json()["member"]["id"]
    r = O("POST", "/api/assignments", json={"job_id": j1, "staff_id": w_id})
    asg = r.json()
    check(r.status_code == 201 and asg["staff_name"] == "Wanda Werk", f"the office assigns ({r.text[:120]})")
    check(O("POST", "/api/assignments", json={"job_id": j1, "staff_id": w_id}).json()["id"] == asg["id"],
          "twice is once")
    check(str(val("select created_by from job_assignments where id = $1::uuid", asg["id"])) == o_uid,
          "who assigned is the person, not the owner")
    for body in ({"job_id": jb, "staff_id": w_id}, {"job_id": j1, "staff_id": b_staff},
                 {"job_id": j2, "staff_id": w_id, "task_id": task}, {"job_id": "x", "staff_id": w_id}):
        check(A("POST", "/api/assignments", json=body).status_code == 404, "another business's job, person, or phase: 404")
    check(B("GET", "/api/assignments", params={"job_id": j1}).status_code == 404
          and B("DELETE", f"/api/assignments/{asg['id']}").status_code == 404, "business B cannot see or remove it")
    check(refused_by_db("insert into job_assignments (pro_id, job_id, staff_id) values ($1::uuid, $2::uuid, $3::uuid)",
                        b_pro, jb, w_id), "nor does the database take a mix")
    check(refused_by_db("insert into job_time_logs (job_id, staff_id, started_at) values ($1::uuid, $2::uuid, now())",
                        jb, w_id), "nor hours of A's person on B's job")
    day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    t = datetime(day.year, day.month, day.day, 8, tzinfo=timezone.utc)
    a2 = A("POST", "/api/assignments", json={"job_id": j1, "staff_id": w_id, "starts_at": t.isoformat(),
                                             "ends_at": (t + timedelta(hours=2)).isoformat()})
    check(a2.status_code == 201, "with an own time")
    rng = A("GET", "/api/assignments", params={"start": str(day), "days": 1}).json()["assignments"]
    check([x["id"] for x in rng] == [a2.json()["id"]], "in that day of the calendar")
    check(B("GET", "/api/assignments", params={"start": str(day), "days": 7}).json()["assignments"] == [],
          "and not in B's")
    check(A("POST", "/api/assignments", json={"job_id": j1, "staff_id": w_id, "starts_at": t.isoformat(),
                                              "ends_at": t.isoformat()}).status_code == 400, "an end before the start: 400")

    print("── my work ──")
    r = W("GET", "/api/my-work")
    d = r.json()
    check(r.status_code == 200 and [x["day"] for x in d["appointments"]] == [str(day)]
          and d["appointments"][0]["address"] == "Kundenweg 1" and d["appointments"][0]["customer_phone"],
          f"the coming appointment with address and phone ({r.text[:200]})")
    r = W("GET", f"/api/my-work/jobs/{j1}")
    text = r.text + W("GET", "/api/my-work").text
    keys = set(re.findall(r'"([a-z_]+)":', text))
    check(r.status_code == 200 and r.json()["notes"] == "Schlüssel beim Nachbarn"
          and [x["title"] for x in r.json()["tasks"]] == ["Abkleben"], "the job with notes and tasks")
    check("4711" not in text and not {k for k in keys if re.search(
        "price|amount|cost|quote|invoice|margin|net|gross|rate|vat|email|token|contract", k)}, f"no money, no links ({sorted(keys)})")
    for jid in (j2, jb, ZERO, "quatsch"):
        codes = [W("GET", f"/api/my-work/jobs/{jid}").status_code,
                 W("POST", f"/api/my-work/jobs/{jid}/timer/start").status_code,
                 W("POST", f"/api/my-work/jobs/{jid}/diary", json={"text": "x"}).status_code,
                 W("GET", f"/api/my-work/jobs/{jid}/photos").status_code,
                 W("POST", f"/api/my-work/jobs/{jid}/photos", files={"file": ("a.png", b"x")}).status_code,
                 W("PATCH", f"/api/my-work/jobs/{jid}/tasks/{task}", json={"done": True}).status_code]
        check(codes == [404] * 6, f"not assigned: 404 everywhere ({codes})")
    r = W("PATCH", f"/api/my-work/jobs/{j1}/tasks/{task}", json={"done": True})
    check(r.status_code == 200 and r.json()["done"], "a task ticked off")
    check(W("PATCH", f"/api/my-work/jobs/{j1}/tasks/{task}",
            json={"done": True, "title": "Anders"}).status_code == 422, "and nothing else of it changed")
    nid = str(uuid.uuid4())
    for _ in range(2):
        r = W("POST", f"/api/my-work/jobs/{j1}/diary", json={"text": "Grundierung fertig", "client_id": nid})
    n = run(pg.fetch, "select author, created_by::text as by, customer_visible from job_diary where job_id = $1::uuid", j1)
    check(r.status_code == 201 and len(n) == 1 and n[0]["author"] == "Wanda Werk" and n[0]["by"] == w_uid
          and not n[0]["customer_visible"], "a note once, under the own name, internal")

    print("── hours ──")
    r = W("POST", f"/api/my-work/jobs/{j1}/timer/start")
    check(r.status_code == 201, f"start ({r.text[:120]})")
    first = r.json()["id"]
    check(W("POST", f"/api/my-work/jobs/{j1}/timer/start").json()["id"] == first, "a second tap keeps it running")
    A("POST", f"/api/jobs/{j1}/timer/start", json={})
    O("POST", f"/api/jobs/{j1}/timer/start", json={})
    check(val("select count(*) from job_time_logs where job_id = $1::uuid and stopped_at is null", j1) == 3,
          "three people run a timer on one job")
    A("POST", f"/api/jobs/{j2}/timer/start", json={})
    check(val("select count(*) from job_time_logs where job_id = $1::uuid and stopped_at is null", j1) == 2
          and W("GET", "/api/my-work").json()["running"]["id"] == first, "the owner's switch stops only the owner's")
    check(A("GET", "/api/timer").json()["running"]["job_id"] == j2, "everybody sees the own timer")
    A("POST", "/api/assignments", json={"job_id": j2, "staff_id": w_id})
    W("POST", f"/api/my-work/jobs/{j2}/timer/start")
    check(val("select count(*) from job_time_logs where staff_id = $1::uuid and stopped_at is null", w_id) == 1,
          "one running timer per person")
    check(refused_by_db("insert into job_time_logs (job_id, staff_id, started_at) values ($1::uuid, $2::uuid, now())",
                        j1, w_id), "held by the database too")
    check(W("POST", "/api/my-work/timer/stop").status_code == 200
          and W("POST", "/api/my-work/timer/stop").status_code == 404, "stop; nothing left to stop")
    o_log = val("select id::text from job_time_logs where job_id = $1::uuid and stopped_at is null", j1)
    check(O("POST", f"/api/jobs/{j1}/time-logs/{o_log}/stop").status_code == 403
          and B("POST", f"/api/jobs/{j1}/time-logs/{o_log}/stop").status_code == 404
          and A("POST", f"/api/jobs/{j1}/time-logs/{o_log}/stop").status_code == 200,
          "the owner stops a forgotten timer; the office and B do not")
    ex("delete from job_time_logs l using jobs j where j.id = l.job_id and j.pro_id = $1::uuid", a_pro)

    y = datetime.now(timezone.utc).replace(hour=8, minute=0, second=0, microsecond=0) - timedelta(days=1)

    def entry_(who, jid, a, b, cid=None, **kw):
        return who("POST", f"/api/my-work/jobs/{jid}/time", json={
            "client_id": cid or str(uuid.uuid4()), "started_at": a.isoformat(), "stopped_at": b.isoformat(), **kw})
    cid = str(uuid.uuid4())
    r = entry_(W, j1, y, y + timedelta(hours=3), cid, note="=HYPERLINK(1)")
    check(r.status_code == 201 and r.json()["seconds"] == 10800, f"three hours added ({r.text[:120]})")
    check(entry_(W, j1, y, y + timedelta(hours=3), cid).json()["id"] == r.json()["id"], "sent twice is once")
    check(entry_(W, j1, y + timedelta(hours=2), y + timedelta(hours=4)).status_code == 409, "overlapping: 409")
    check(entry_(W, j1, y + timedelta(hours=3), y + timedelta(hours=4)).status_code == 201, "right after: fine")
    now = datetime.now(timezone.utc)
    check(entry_(W, j1, now, now + timedelta(hours=1)).status_code == 400, "in the future: 400")
    check(entry_(W, j1, now - timedelta(days=8), now - timedelta(days=8) + timedelta(hours=1)).status_code == 400,
          "eight days ago: 400")
    check(entry_(W, j1, now - timedelta(hours=30), now - timedelta(hours=1)).status_code == 400, "29 hours long: 400")
    old = val("insert into job_time_logs (job_id, staff_id, started_at, stopped_at) values ($1::uuid, $2::uuid, "
              "now() - interval '9 days', now() - interval '9 days' + interval '1 hour') returning id::text", j1, w_id)
    own = val("insert into job_time_logs (job_id, started_at, stopped_at) values ($1::uuid, $2, $3) returning id::text",
              j1, y, y + timedelta(hours=1))
    check(W("PATCH", f"/api/my-work/time/{old}", json={"note": "x"}).status_code == 400
          and W("DELETE", f"/api/my-work/time/{old}").status_code == 400, "an entry of nine days ago stays as it is")
    check(W("PATCH", f"/api/my-work/time/{own}", json={"note": "x"}).status_code == 404
          and W("DELETE", f"/api/my-work/time/{own}").status_code == 404
          and own not in W("GET", "/api/my-work/time").text, "the owner's entry is not there for a worker")
    r = W("PATCH", f"/api/my-work/time/{cid}", json={"stopped_at": (y + timedelta(hours=2)).isoformat()})
    check(r.status_code == 200 and r.json()["seconds"] == 7200 and r.json()["note"] == "=HYPERLINK(1)",
          "the own one is corrected, the rest of it kept")
    logs = A("GET", f"/api/jobs/{j1}/time-logs").json()
    check(logs["total_seconds"] == 7200 + 3600 + 3600 + 3600
          and {x["staff_name"] for x in logs["logs"]} == {None, "Wanda Werk"}, "the job adds up everybody's hours, by name")
    ov = A("GET", f"/api/jobs/{j1}/overview").json()
    check(abs(logs["total_hours"] - 5) < 0.01 and "5" in json.dumps(ov), "and the overview the same")

    q = {"start": str((y - timedelta(days=1)).date()), "end": str(now.date())}
    h = A("GET", "/api/staff/hours", params=q).json()
    by = {p["name"]: p["total_seconds"] for p in h["people"]}
    check(by.get("Wanda Werk") == 10800 and by.get("Inhaber alpha") == 3600 and h["total_seconds"] == 14400,
          f"hours per person and their total ({by})")
    r = A("GET", "/api/staff/hours.csv", params=q)
    check(r.status_code == 200 and "'=HYPERLINK(1)" in r.text and ";=HYPERLINK" not in r.text
          and "Gesamt;;;;4,00" in r.text, "the CSV with the total; a formula in a note is only text")
    bh = B("GET", "/api/staff/hours", params=q).json()
    check([p["name"] for p in bh["people"]] == ["Inhaber beta", "Berta Beta"] and bh["total_seconds"] == 0,
          "B sees B's people only")

    print("── two businesses ──")
    for m, url, body in (("PATCH", f"/api/staff/{w_id}", {"role": "office"}), ("POST", f"/api/staff/{w_id}/link", None),
                         ("POST", f"/api/staff/{w_id}/deactivate", None), ("POST", f"/api/staff/{w_id}/reactivate", None),
                         ("DELETE", f"/api/staff/{w_id}", None), ("GET", f"/api/jobs/{j1}", None)):
        check(B(m, url, **({"json": body} if body else {})).status_code == 404, f"B: {m} {url.split('/')[2]} of A: 404")
    check("Wanda" not in B("GET", "/api/staff").text + B("GET", "/api/assignments/people").text, "A's people unknown to B")
    check(O("GET", f"/api/jobs/{jb}").status_code == 404 and O("GET", f"/api/jobs/{j1}").status_code == 200,
          "A's office sees A's jobs, not B's")
    check(mail_w not in O("GET", "/api/assignments/people").text, "names for the office, no contact data")

    print("── the office ──")
    p = O("GET", "/api/profile/pro").json()
    check(p["business_name"] == "Betrieb alpha" and "AT6119" not in json.dumps(p)
          and not {k for k in p if k.startswith(("bank_", "licence_", "insurance_", "datev", "plan", "stripe"))},
          "reads the business without its bank data, proofs and plan")
    check(p["has_bank_account"] is True and "AT61" not in str(p), "is told that there is an account, not which")
    check(A("GET", "/api/profile/pro").json()["bank_iban"] == "AT611904300234573201", "the owner reads all of it")
    oj = job(O, "Vom Büro angelegt")
    check(str(val("select pro_id from jobs where id = $1::uuid", oj)) == a_pro, "creates jobs for the business")
    storage.is_configured = lambda: True

    async def up(bucket, key, body, **kw):
        return f"{bucket}/{key}"

    async def signed(bucket, key, ttl=3600):
        return "https://files.invalid/" + key
    storage.upload, storage.signed_url = up, signed
    png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
           b"\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82")
    r = W("POST", f"/api/my-work/jobs/{j1}/photos", files={"file": ("a.png", png, "image/png")},
          data={"caption": "Vorher"})
    ph = W("GET", f"/api/my-work/jobs/{j1}/photos").json()["photos"]
    check(r.status_code == 201 and len(ph) == 1 and ph[0]["mine"] and ph[0]["url"] and "storage_ref" not in ph[0],
          f"a photo on the assigned job ({r.text[:120]})")
    check(str(val("select created_by from job_documents where job_id = $1::uuid", j1)) == w_uid, "with who took it")
    check(O("GET", "/api/uploads/signed", params={"storage_ref": f"documents/{a_pro}/schein.pdf"}).status_code == 403
          and A("GET", "/api/uploads/signed", params={"storage_ref": f"documents/{a_pro}/schein.pdf"}).status_code == 200,
          "the trade licence opens for the owner, not for the office")
    check(O("POST", "/api/uploads", files={"file": ("l.png", png, "image/png")}, data={"kind": "logo"}).status_code == 403,
          "nor does it upload a logo")

    print("── own account ──")
    check(W("PATCH", "/api/auth/language", json={"lang": "es"}).status_code == 200
          and val("select lang from users where id = $1::uuid", w_uid) == "es", "own language")
    W2 = As(c, mail_w)
    W2.login()
    c.cookies.clear()
    r = W("POST", "/api/auth/change-password", json={"current_password": PW, "new_password": PW + "x"})
    check(r.status_code == 200 and W2("GET", "/api/my-work").status_code == 401, "own password; other devices signed out")
    check(W.login(PW + "x").status_code == 200, "the new one signs in")

    print("── changing the role, ending the access ──")
    check(A("PATCH", f"/api/staff/{o_id}", json={"role": "worker"}).status_code == 200
          and O("GET", "/api/jobs").status_code == 401, "a new role: the old session ends")
    O.login()
    check(O("GET", "/api/jobs").status_code == 403 and O("GET", "/api/my-work").status_code == 200, "now a worker")
    A("PATCH", f"/api/staff/{o_id}", json={"role": "office"})
    O.login()
    W("POST", f"/api/my-work/jobs/{j1}/timer/start")
    before = val("select count(*) from job_time_logs where staff_id = $1::uuid", w_id)
    r = A("POST", f"/api/staff/{w_id}/deactivate")
    check(r.status_code == 200 and r.json()["status"] == "deactivated", "deactivated")
    check(W("GET", "/api/my-work").status_code == 401 and W("POST", "/api/auth/refresh").status_code == 401,
          "the session and its refresh end at once")
    r = W.login(PW + "x")
    check(r.status_code == 403 and "nicht mehr aktiv" in r.json()["detail"], "no new sign-in, with the reason")
    check(As(c, mail_w).login("falsch-falsch").status_code == 401, "the reason only after the right password")
    check(val("select count(*) from job_time_logs where staff_id = $1::uuid", w_id) == before
          and val("select count(*) from job_time_logs where staff_id = $1::uuid and stopped_at is null", w_id) == 0
          and "Wanda Werk" in A("GET", "/api/staff/hours", params=q).text, "hours and name stay, the timer stopped")
    check(A("POST", "/api/assignments", json={"job_id": oj, "staff_id": w_id}).status_code == 404,
          "and nobody assigns new work")
    check(A("POST", f"/api/staff/{w_id}/reactivate").status_code == 200 and W("GET", "/api/my-work").status_code == 401
          and W.login(PW + "x").status_code == 200, "reactivated: a new sign-in, not the old session")

    print("── a person leaves for good ──")
    mail_x = f"staff-ex-{PID}@staff-local.example.com"

    def invite(who, name, email, role="worker"):
        return who("POST", "/api/staff", json={"name": name, "email": email, "role": role})

    def token_of(resp):
        return resp.json()["link"].split("token=")[1]

    def accept(tok):
        c.cookies.clear()
        return c.post("/api/auth/staff-invite/accept", json={"token": tok, "password": PW})
    ra, rb = invite(A, "Xaver Ex", mail_x), invite(B, "Xaver Ex", mail_x)
    check(ra.status_code == rb.status_code == 201, "one business's open invitation does not block another's")
    check(invite(A, "Noch einmal", mail_x).status_code == 409, "the own open one does")
    check(accept(token_of(ra)).status_code == 201 and accept(token_of(rb)).status_code == 409,
          "the first one accepted has the address")
    x_id = ra.json()["member"]["id"]
    X = As(c, mail_x)
    X.login()
    A("POST", "/api/assignments", json={"job_id": j1, "staff_id": x_id})
    X("POST", f"/api/my-work/jobs/{j1}/notes", json={"client_id": str(uuid.uuid4()), "text": "Notiz von X"})
    X("POST", f"/api/my-work/jobs/{j1}/timer/start")
    check([m for m in A("GET", "/api/staff").json()["staff"] if m["id"] == x_id][0]["clock_since"],
          "the list says that a clock runs")
    check(B("POST", f"/api/staff/{x_id}/remove", json={}).status_code == 404
          and O("POST", f"/api/staff/{x_id}/remove", json={}).status_code == 403, "B and the office remove nobody of A")
    check(A("POST", f"/api/staff/{x_id}/remove", json={"keep_name": False}).status_code == 200
          and X("GET", "/api/my-work").status_code == 401 and X.login().status_code == 401, "removed: no login any more")
    check(val("select count(*) from users where email = $1", mail_x) == 0
          and x_id not in A("GET", "/api/staff").text
          and val("select count(*) from job_time_logs where staff_id = $1::uuid and stopped_at is not null "
                  "and end_set_by = 'auto'", x_id) == 1, "the address is free, off the list, the hours stay")
    check("Xaver" not in A("GET", f"/api/jobs/{j1}/time-logs").text + A("GET", "/api/staff/hours").text
          and val("select count(*) from job_diary where author = 'Xaver Ex'") == 0
          and "Ehemalige Person" in A("GET", f"/api/jobs/{j1}/time-logs").text, "without the name where asked")
    check(A("POST", f"/api/staff/{x_id}/reactivate").status_code == 404, "and not brought back by a button")
    B("DELETE", f"/api/staff/{rb.json()['member']['id']}")
    ex("delete from staff_members where id = $1::uuid", x_id)

    async def taps():
        import asyncio
        from repositories import pm
        await asyncio.gather(*(pm.start_timer(a_pro, j, staff_id=w_id) for j in (j1, j2) * 4))
    run(taps)
    check(val("select count(*) from job_time_logs where staff_id = $1::uuid and stopped_at is null", w_id) == 1
          and val("select count(*) from job_time_logs where stopped_at < started_at") == 0,
          "eight taps at once: one clock runs, none ends before it began")
    ex("delete from job_time_logs where staff_id = $1::uuid and started_at > now() - interval '1 minute'", w_id)

    print("── the owner corrects hours ──")
    t0 = datetime.now(timezone.utc).replace(hour=6, minute=0, second=0, microsecond=0) - timedelta(days=20)
    lid = val("insert into job_time_logs (job_id, staff_id, started_at, stopped_at) values ($1::uuid, $2::uuid, $3, $4) "
              "returning id::text", j1, w_id, t0, t0 + timedelta(hours=14))
    lid2 = val("insert into job_time_logs (job_id, staff_id, started_at, stopped_at) values ($1::uuid, $2::uuid, $3, $4) "
               "returning id::text", j1, w_id, t0 + timedelta(hours=15), t0 + timedelta(hours=16))
    url = f"/api/jobs/{j1}/time-logs/{lid}"
    fix = {"stopped_at": (t0 + timedelta(hours=8)).isoformat()}
    for who, code in ((B, 404), (O, 403), (W, 403)):
        check(who("PATCH", url, json=fix).status_code == code and who("DELETE", url).status_code == code,
              f"not by others ({code})")
    r = A("PATCH", url, json=fix)
    check(r.status_code == 200 and val("select extract(epoch from stopped_at - started_at)::int from job_time_logs "
                                       "where id = $1::uuid", lid) == 28800, f"twenty days old, corrected ({r.text[:120]})")
    r = A("PATCH", url, json={"stopped_at": (t0 + timedelta(hours=15, minutes=30)).isoformat()})
    check(r.status_code == 409 and "dieser Person" in r.json()["detail"], "not over another entry of that person")
    check(A("PATCH", url, json={"stopped_at": (t0 + timedelta(hours=40)).isoformat()}).status_code == 400, "nor 40 hours")
    check(A("DELETE", f"/api/jobs/{j1}/time-logs/{lid2}").status_code == 200
          and A("DELETE", f"/api/jobs/{j1}/time-logs/{lid2}").status_code == 404 and A("DELETE", url).status_code == 200,
          "and deleted")
    r = O("POST", f"/api/jobs/{oj}/time-logs", json={
        "client_id": str(uuid.uuid4()), "started_at": (now - timedelta(hours=40)).isoformat(), "stopped_at": (now - timedelta(hours=5)).isoformat()})
    check(r.status_code == 400, f"the office cannot book 35 hours either ({r.status_code})")
    two = {"client_id": str(uuid.uuid4()),
           "started_at": (now - timedelta(hours=3)).isoformat(), "stopped_at": (now - timedelta(hours=2)).isoformat()}
    check(O("POST", f"/api/jobs/{oj}/time-logs", json=two).status_code < 300
          and O("POST", f"/api/jobs/{oj}/time-logs", json={**two, "client_id": str(uuid.uuid4())}).status_code == 409, "nor the same hour twice")

    print("── a clock stopped by somebody else ──")
    ex("delete from job_time_logs where staff_id = $1::uuid", w_id)
    began = datetime.now(timezone.utc) - timedelta(hours=9)

    def running():
        ex("delete from job_time_logs where staff_id = $1::uuid", w_id)
        return val("insert into job_time_logs (job_id, staff_id, started_at) values ($1::uuid, $2::uuid, $3) "
                   "returning id::text", j1, w_id, began)

    def phone_stop(lid):
        return W("POST", "/api/my-work/timer/stop",
                 json={"log_id": lid, "stopped_at": (began + timedelta(hours=7)).isoformat()})

    def hours_of(lid):
        return round(val("select extract(epoch from stopped_at - started_at)::float / 3600 from job_time_logs "
                         "where id = $1::uuid", lid), 1)
    lid = running()
    A("POST", f"/api/jobs/{j1}/time-logs/{lid}/stop")
    r = phone_stop(lid)
    check(r.status_code == 200 and hours_of(lid) == 7.0, f"the phone's earlier stop wins over the button ({r.text[:120]})")
    lid = running()
    A("PATCH", f"/api/jobs/{j1}/time-logs/{lid}", json={"stopped_at": (began + timedelta(hours=8)).isoformat()})
    r = phone_stop(lid)
    check(r.status_code == 409 and hours_of(lid) == 8.0, f"not over a time the owner entered ({r.status_code})")
    ex("delete from job_time_logs where staff_id = $1::uuid", w_id)

    print("── done jobs close for the crew ──")
    dj = job(A, "Fertiger Auftrag")
    A("POST", "/api/assignments", json={"job_id": dj, "staff_id": w_id})
    ex("update jobs set status = 'completed' where id = $1::uuid", dj)
    check(W("GET", f"/api/my-work/jobs/{dj}").status_code == 200, "done today: still there")
    ex("alter table jobs disable trigger user")
    ex("update jobs set updated_at = now() - interval '15 days', scheduled_start = null, scheduled_end = null "
       "where id = $1::uuid", dj)
    ex("alter table jobs enable trigger user")
    ex("update job_assignments set created_at = now() - interval '30 days' where job_id = $1::uuid", dj)
    check(W("GET", f"/api/my-work/jobs/{dj}").status_code == 404 and dj not in W("GET", "/api/my-work").text,
          "fifteen days later: the customer's address is not the crew's any more")

    print("── invitations are counted ──")
    from services import mailer
    sent = []
    real_conf, real_send = mailer.configured, mailer.send_status

    async def send(**kw):
        sent.append(kw["to"])
        return mailer.SENT
    mailer.configured, mailer.send_status = (lambda: True), send
    target = f"staff-ziel-{PID}@staff-local.example.com"
    ex("delete from staff_link_log")
    ex("update users set is_email_verified = false where id = $1::uuid", a_uid)
    r = invite(A, "Ziel", target)
    check(r.status_code == 201 and r.json()["mail"] == "not_confirmed" and not sent, "own address not confirmed: no mail")
    A("DELETE", f"/api/staff/{r.json()['member']['id']}")
    ex("update users set is_email_verified = true where id = $1::uuid", a_uid)
    mails = []
    for _ in range(7):
        r = invite(A, "Ziel", target)
        mails.append(r.json().get("mail"))
        A("DELETE", f"/api/staff/{r.json()['member']['id']}")
    check(mails == ["sent"] * 5 + ["limited"] * 2 and len(sent) == 5, f"one address: five mails a day ({mails})")
    ex("insert into staff_link_log (pro_id, staff_id) select $1::uuid, gen_random_uuid() from generate_series(1, 200)", a_pro)
    check(invite(A, "Ziel", target).status_code == 429, "withdrawing does not start the count again")
    ex("update staff_link_log set created_at = now() - interval '3 days'")
    run(staff_repo.purge_invitations)
    check(val("select count(*) from staff_link_log") == 0, "the counts go after two days")
    mailer.configured, mailer.send_status = real_conf, real_send

    print("── somebody else on this phone ──")
    r = A("GET", "/api/jobs", headers={"X-Account": w_uid})
    check(r.status_code == 403 and r.json()["detail"]["code"] == "other_account"
          and W("GET", "/api/my-work", headers={"X-Account": a_uid}).json()["detail"]["code"] == "other_account"
          and A("GET", "/api/jobs", headers={"X-Account": a_uid}).status_code == 200,
          "entries of another account are refused, whoever is signed in")

    print("── the plan ──")
    W("POST", f"/api/my-work/jobs/{j1}/timer/start")
    ex("update pro_profiles set trial_ends_at = now() - interval '1 minute' where id = $1::uuid", a_pro)
    check(run(staff_repo.stop_clocks_without_plan) == 1
          and val("select count(*) from job_time_logs where staff_id = $1::uuid and stopped_at is null", w_id) == 0,
          "the trial ran out: the nightly run stops the clocks")
    lid = val("select id::text from job_time_logs where staff_id = $1::uuid", w_id)
    check(A("DELETE", f"/api/jobs/{j1}/time-logs/{lid}").status_code == 200, "which the owner corrects without a plan")
    ex("update pro_profiles set trial_ends_at = now() + interval '5 days' where id = $1::uuid", a_pro)
    pre = O("GET", "/api/jobs").status_code
    tv = val("select token_version from users where id = $1::uuid", o_uid)
    ex("update pro_profiles set trial_ends_at = now() - interval '1 minute' where id = $1::uuid", a_pro)
    check(pre == 200 and O("GET", "/api/jobs").status_code == 401 and O.login().status_code == 403,
          "the trial ran out: employees are out, with nobody doing anything")
    check(A("GET", "/api/jobs").status_code == 200, "the owner is not")
    r = A("POST", "/api/staff", json={"name": "Neu", "phone": "1"})
    check(r.status_code == 402, f"and invites nobody ({r.status_code})")
    check(A("POST", f"/api/staff/{w_id}/deactivate").status_code == 200, "but can still end an access")
    from services import plan_desk

    async def activate(plan):
        async with pg.transaction() as con:
            await plan_desk.activate(con, await plan_desk.locked_profile(con, a_pro), plan, None)
    run(activate, "team")
    check(O.login().status_code == 200, "Team: back in")
    run(activate, "solo")
    check(O("GET", "/api/jobs").status_code == 401
          and val("select token_version from users where id = $1::uuid", o_uid) > tv,
          "Solo: out, and the session's version raised")
    check(A("GET", "/api/staff").json()["available"] is False
          and A("POST", "/api/staff", json={"name": "Neu", "phone": "1"}).status_code == 402
          and A("POST", "/api/assignments", json={"job_id": j1, "staff_id": o_id}).status_code == 402,
          "Solo has no employees; the list stays readable")
    run(activate, "team")

    print("── the cap ──")
    left = staff_repo.MAX_STAFF - val("select count(*) from staff_members where pro_id = $1::uuid and active", a_pro)
    ex("insert into staff_members (pro_id, display_name, phone) select $1::uuid, 'Platz ' || g, '1' "
       "from generate_series(1, $2) g", a_pro, left)
    r = A("POST", "/api/staff", json={"name": "Einer zu viel", "phone": "1"})
    check(r.status_code == 409 and str(staff_repo.MAX_STAFF) in r.json()["detail"], "the 26th: refused")
    check(A("POST", f"/api/staff/{w_id}/reactivate").status_code == 409, "nor reactivated past it")
    ex("delete from staff_members where display_name like 'Platz %'")

    print("── wrong links are counted ──")
    c.cookies.clear()
    hdr = {"X-Forwarded-For": "203.0.113.77"}
    codes = [c.post("/api/auth/staff-invite/check", headers=hdr, json={"token": f"{i:040d}"}).status_code for i in range(22)]
    check(codes[0] == 400 and codes[-1] == 429, "and stopped after twenty")

    print("── export and erasure ──")
    data = run(privacy.export, {"id": a_uid, "email": A.email})["data"]
    check({x["display_name"] for x in data["staff_members"]} == {"Wanda Werk", "Olga Office"}
          and data["job_assignments"] and data["staff_invitations"] and "token_hash" not in json.dumps(data, default=str),
          "the owner's export names the employees and assignments, without the links")
    ex("update staff_invitations set expires_at = now() - interval '9 days', used_at = null, revoked_at = null")
    check(run(staff_repo.purge_invitations) > 0 and val("select count(*) from staff_invitations") == 0,
          "old invitations go with the nightly run")
    gone = O("GET", "/api/jobs")
    O.login()

    async def nothing(_pro):
        return {"files_deleted": 0, "files_kept": 0}
    privacy._erase_files = nothing
    ex("update users set deletion_scheduled_for = now() - interval '1 minute' where id = $1::uuid", a_uid)
    out = run(privacy.purge_due)
    check(out["deleted"] == 1 and not out["postponed"], f"the account is deleted ({out})")
    left = run(pg.fetch, "select email::text as email, name, password_hash, deleted_at from users "
                         "where id = any($1::uuid[])", [w_uid, o_uid])
    check(len(left) == 2 and all(x["deleted_at"] and x["email"].startswith("geloescht+") and not x["password_hash"]
                                 and x["name"] == "Gelöschtes Konto" for x in left), "its employees' logins with it")
    check(val("select count(*) from staff_members where pro_id = $1::uuid", a_pro) == 0
          and val("select count(*) from job_assignments where pro_id = $1::uuid", a_pro) == 0, "list and assignments too")
    check(O("GET", "/api/jobs").status_code == 401 and O.login().status_code == 401, "nobody signs in any more")
    check(val("select count(*) from staff_members where pro_id = $1::uuid", b_pro) == 1, "B is untouched")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
