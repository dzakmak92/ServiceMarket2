"""Plans, trial and paywalls: the other ways a document comes into being
(go-live package P5, migration 098, review round).

tests/test_plans_db.py covers the main routes. This one covers what the
review found beside them, through the real routes and a real database:

* "Neues Projekt" through the capture form and a quote accepted as a
  project are Projekte (limit in the trial, plan_feature on Solo), and a
  project made through the capture form is not also an Anfrage;
* a job whose mode moves it into Aufträge (PATCH to simple, a recurring
  job without a contract) and the job an estimator quote makes count as
  Aufträge and are refused at the limit;
* at 10 Rechnungen "Erledigt" still completes the job and reopening an
  existing draft still works; only a new draft is refused;
* parallel creates at 9 make exactly one 10th (expenses, website
  enquiries), the count and the write being one step;
* the trial starts when the business is set up, not when the user row was
  made; activation closes the open plan request; an ended paid plan is not
  called a trial; before 098 the Anfragen counts and GET /api/plan answer.

    DATABASE_URL=postgresql://…/scratch python3 tests/test_plan_paths_db.py
"""
from __future__ import annotations

import asyncio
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
os.environ.setdefault("JWT_SECRET", "plan-paths-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ.setdefault("ADMIN_EMAILS", f"paths-owner-{PID}@plans-local.example.com")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.paths.test"
os.environ["DB_ACQUIRE_TIMEOUT"] = "120"
os.environ["PURGE_SECRET"] = "paths-local-purge-not-a-secret"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from services import plan_guard  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PW = "Sichergenug!23"
LINE = [{"kind": "labor", "description": "Prüfung", "qty": 1, "unit": "Stk", "unit_price": 149.5}]
SERVICE = {"service_date_start": "2026-12-01"}
BILLABLE = {"type": "private", "address": "Teststraße 1", "postal_code": "1010", "city": "Wien",
            "country": "AT", "force": True}
SITES = {}
_ip = [0]


def detail(r):
    try:
        return json.dumps(r.json())[:220]
    except Exception:  # noqa: BLE001
        return r.text[:220]


class As:
    """One signed-in browser on the shared client (one event loop)."""

    def __init__(self, c, email):
        self.c, self.email = c, email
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


def register(c, tag, onboard=True):
    email = f"paths-{tag}-{PID}@plans-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, detail(r)
    if onboard:
        onboard_now(c, email, tag)
    return email


def onboard_now(c, email, tag):
    c.cookies.clear()
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, detail(r)


def q(sql, *a):
    return c.portal.call(pg.fetch, sql, *a)


def q1(sql, *a):
    return c.portal.call(pg.fetchrow, sql, *a)


def ex(sql, *a):
    return c.portal.call(pg.execute, sql, *a)


def pro_of(email):
    return q1("select p.id::text as id from pro_profiles p join users u on u.id = p.user_id "
              "where u.email = $1", email)["id"]


def refused(r, code, section=None, used=None):
    if r.status_code != 402:
        return False
    b = r.json()
    ok = b.get("code") == code and bool(b.get("detail")) and b.get("plan_page") == "/billing"
    if section:
        ok = ok and b.get("section") == section
    if used is not None:
        ok = ok and b.get("limit") == 10 and b.get("used") == used
    return ok


def usage(who):
    return {k: v["used"] for k, v in who.get("/api/plan").json()["usage"].items()}


def widget(b, tag):
    site = f"paths-{tag}.test"
    # A confirmed address is needed to switch the widget on (migration 100).
    ex("update users set is_email_verified = true where id = $1::uuid", b.get("/api/auth/me").json()["id"])
    r = b.put("/api/calculator", json={"mode": "contact", "allowed_origins": [site],
                                       "privacy_url": f"https://{site}/ds", "enabled": True})
    assert r.status_code == 200, detail(r)
    SITES[tag] = (r.json()["public_key"], f"https://{site}")


def contact_body(name):
    return {"submission_id": str(uuid.uuid4()), "name": name,
            "email": f"{name.split()[0].lower()}@kunde.example", "zip": "1100",
            "message": "Bitte um Rückruf wegen Anstrich.", "consent": True, "website": ""}


def next_ip():
    _ip[0] += 1
    return f"198.51.{_ip[0] // 250}.{_ip[0] % 250 + 1}"


def enquire(c, tag, name):
    key, origin = SITES[tag]
    c.cookies.clear()
    return c.post(f"/api/site-open/{key}/contact", content=json.dumps(contact_body(name)),
                  headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                           "X-Forwarded-For": next_ip()})


def burst(n, make):
    """n requests at the same time through the app (one event loop)."""
    async def run():
        import httpx
        transport = httpx.ASGITransport(app=entry.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
            return await asyncio.gather(*(make(ac, i) for i in range(n)))
    return c.portal.call(run)


with TestClient(entry.app) as c:
    adm_mail = register(c, "admin", onboard=False)
    ex("update users set role = 'admin' where email = $1", adm_mail)
    ADM = As(c, adm_mail)

    print("\n── trial: Projekte made through the capture form and a quote ──")
    t_mail = register(c, "trial")
    T = As(c, t_mail)
    t_pro = pro_of(t_mail)
    assert T.patch("/api/profile/pro", json={"vat_id": "ATU12345678"}).status_code < 400
    cust = T.post("/api/customers", json={"name": "Kundin Trial", **BILLABLE}).json()["customer"]
    for i in range(9):
        r = T.post("/api/jobs/from-lead", json={"title": f"Projekt {i}", "mode": "project",
                                                "customer": {"name": f"Bauherr {i}"}})
        assert r.status_code == 201, detail(r)
    u = usage(T)
    check(u["projekte"] == 9 and u["anfragen"] == 0,
          f"'Neues Projekt' via the capture form: a Projekt, not an Anfrage ({u})")
    # A plain job with a quote, accepted as a project: the 10th Projekt.
    j1 = T.post("/api/jobs", json={"title": "Bad neu", "customer_id": cust["id"]}).json()["id"]
    q1_ = T.post("/api/quotes", json={"job_id": j1, "lines": LINE}).json()["id"]
    r = T.post(f"/api/quotes/{q1_}/convert", json={"mode": "project"})
    check(r.status_code == 200, f"the 10th Projekt by accepting a quote as a project ({detail(r)})")
    u = usage(T)
    check(u["projekte"] == 10 and u["auftraege"] == 0, f"it moved from Aufträge to Projekte ({u})")
    r = T.post("/api/jobs/from-lead", json={"title": "Projekt 11", "mode": "project",
                                            "customer": {"name": "Bauherr Elf"}})
    check(refused(r, "plan_limit", "projekte", 10),
          f"the 11th Projekt via the capture form: 402 ({detail(r)})")
    j2 = T.post("/api/jobs", json={"title": "Küche neu", "customer_id": cust["id"]}).json()["id"]
    q2 = T.post("/api/quotes", json={"job_id": j2, "lines": LINE}).json()["id"]
    r = T.post(f"/api/quotes/{q2}/convert", json={"mode": "project"})
    check(refused(r, "plan_limit", "projekte", 10), f"the 11th by accepting a quote: 402 ({detail(r)})")
    st = q1("select j.mode::text as mode, q.status::text as qs from jobs j join quotes q on q.job_id = j.id "
            "where q.id = $1", q2)
    check(st["mode"] == "simple" and st["qs"] == "draft", f"refused: nothing changed ({dict(st)})")
    r = T.post(f"/api/quotes/{q2}/convert", json={"mode": "simple"})
    check(r.status_code == 200, f"accepting it as a plain Auftrag still works ({detail(r)})")
    r = T.post("/api/jobs/from-lead", json={"title": "Anruf", "customer": {"name": "Frau Anruf"}})
    check(r.status_code == 201 and usage(T)["anfragen"] == 1, "a plain captured enquiry: an Anfrage")

    print("\n── trial: Aufträge through mode changes and the estimator ──")
    u = usage(T)
    for i in range(10 - u["auftraege"] - 1):
        assert T.post("/api/jobs", json={"title": f"Auftrag {i}"}).status_code == 201
    r = T.post("/api/jobs", json={"title": "Wiederkehrend", "mode": "recurring"})
    check(r.status_code == 201 and usage(T)["auftraege"] == 10,
          f"a recurring job without a contract counts as an Auftrag ({usage(T)})")
    r = T.post("/api/jobs", json={"title": "Noch einer", "mode": "recurring"})
    check(refused(r, "plan_limit", "auftraege", 10), "and the 11th of them is refused")
    # j1 became a project by its quote; made a plain job again it would be
    # the 11th Auftrag. (A project captured through the form would become
    # an Anfrage: plans.job_section.)
    proj = j1
    r = T.patch(f"/api/jobs/{proj}", json={"mode": "simple"})
    check(refused(r, "plan_limit", "auftraege", 10), f"a project made a plain job: 402 at 10 ({detail(r)})")
    check(q1("select mode::text as m from jobs where id = $1", proj)["m"] == "project", "and it stays a project")
    r = T.patch(f"/api/jobs/{proj}", json={"title": "Projekt umbenannt"})
    check(r.status_code == 200, "editing it otherwise is fine")
    r = T.post("/api/estimate/quote", json={"job_key": "maler.decke", "answers": {}, "country": "AT",
                                            "customer_id": cust["id"]})
    check(refused(r, "plan_limit", "auftraege", 10),
          f"an estimator quote without a job makes an Auftrag: 402 at 10 ({detail(r)})")
    n_jobs = q1("select count(*) as n from jobs where pro_id = $1", t_pro)["n"]
    r = T.post("/api/estimate/quote", json={"job_key": "maler.decke", "answers": {}, "country": "AT",
                                            "job_id": j2})
    check(r.status_code == 201, f"onto an existing job it is only an Angebot ({detail(r)})")
    check(q1("select count(*) as n from jobs where pro_id = $1", t_pro)["n"] == n_jobs, "no job made")

    print("\n── trial: at 10 Rechnungen, completing and reopening ──")
    rechnungen = usage(T)["rechnungen"]
    check(refused(T.post("/api/jobs", json={"title": "Noch ein Auftrag"}), "plan_limit", "auftraege", 10),
          "Aufträge stay full")
    r = T.post(f"/api/jobs/{j2}/draft-invoice", json={})
    check(r.status_code == 201, f"a draft from j2 ({detail(r)})")
    draft_id = r.json()["id"]
    for i in range(10 - rechnungen - 1):
        assert T.post("/api/invoices", json={"customer_id": cust["id"], "lines": LINE,
                                             **SERVICE}).status_code == 201
    check(usage(T)["rechnungen"] == 10, "10 Rechnungen")
    r = T.post(f"/api/jobs/{j2}/draft-invoice", json={})
    check(r.status_code == 201 and r.json()["id"] == draft_id,
          f"'Weiter bearbeiten' at the limit gets the open draft back ({detail(r)})")
    r = T.post(f"/api/jobs/{j1}/draft-invoice", json={})
    check(refused(r, "plan_limit", "rechnungen", 10), "a new draft at the limit: 402")
    for s in ("scheduled", "in_progress"):
        T.patch(f"/api/jobs/{j1}/status", json={"status": s})
    r = T.post(f"/api/jobs/{j1}/complete")
    b = r.json() if r.status_code in (200, 201) else {}
    check(b.get("job", {}).get("status") == "completed" and b.get("invoice") is None
          and (b.get("plan_refusal") or {}).get("code") == "plan_limit" and b.get("invoice_error"),
          f"'Erledigt' at the limit: the job is completed, the refusal comes back "
          f"({r.status_code} {(b.get('job') or {}).get('status')} {b.get('invoice') and b['invoice'].get('id')} "
          f"{b.get('plan_refusal')} {b.get('invoice_error')})")
    check(q1("select status::text as s from jobs where id = $1", j1)["s"] == "completed", "stored completed")
    check(usage(T)["rechnungen"] == 10, "no 11th Rechnung")

    print("\n── trial: parallel creates at 9 ──")
    p_mail = register(c, "parallel")
    P = As(c, p_mail)
    p_pro = pro_of(p_mail)
    for i in range(9):
        assert P.post("/api/tax/expenses", json={"vendor": f"Baumarkt {i}", "gross_amount": 12.0}).status_code == 201
    cookies = dict(P.cookies)

    async def one_expense(ac, i):
        r = await ac.post("/api/tax/expenses", json={"vendor": f"Parallel {i}", "gross_amount": 5.0},
                          headers={"Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())})
        return r.status_code

    codes = burst(8, one_expense)
    n = q1("select count(*) as n from expenses where pro_id = $1", p_pro)["n"]
    check(sorted(codes) == [201] + [402] * 7 and n == 10,
          f"8 parallel expenses at 9: one 201, seven 402, 10 stored ({sorted(codes)}, {n})")
    widget(P, "parallel")
    for i in range(9):
        assert enquire(c, "parallel", f"Kunde{i} Seriell").status_code == 200
    key, origin = SITES["parallel"]
    ips = [next_ip() for _ in range(8)]

    async def one_enquiry(ac, i):
        r = await ac.post(f"/api/site-open/{key}/contact",
                          content=json.dumps(contact_body(f"Kunde{i} Parallel")),
                          headers={"Origin": origin, "Content-Type": "text/plain;charset=UTF-8",
                                   "X-Forwarded-For": ips[i]})
        return r.status_code

    codes = burst(8, one_enquiry)
    vis = q1("select count(*) as n from jobs where pro_id = $1 and lead_captured_at is not null", p_pro)["n"]
    held = q1("select count(*) as n from held_enquiries where pro_id = $1", p_pro)["n"]
    check(codes == [200] * 8 and vis == 10 and held == 7,
          f"8 parallel website enquiries at 9: all answered 200, 10 visible, 7 held ({codes}, {vis}, {held})")
    check(P.get("/api/plan").json()["usage"]["anfragen"]["used"] == 10, "usage says 10 of 10")

    print("\n── Solo: no projects through any door ──")
    s_mail = register(c, "solo")
    S = As(c, s_mail)
    s_pro = pro_of(s_mail)
    assert S.patch("/api/profile/pro", json={"vat_id": "ATU12345670"}).status_code < 400
    assert ADM.post(f"/api/admin/plans/{s_pro}/activate", json={"plan": "solo"}).status_code == 200
    scust = S.post("/api/customers", json={"name": "Kunde Solo", **BILLABLE}).json()["customer"]
    r = S.post("/api/jobs/from-lead", json={"title": "Neues Projekt", "mode": "project",
                                            "customer": {"name": "Bauherr Solo"}})
    check(refused(r, "plan_feature") and r.json()["feature"] == "projects",
          f"Solo: 'Neues Projekt' via the capture form 402 plan_feature ({detail(r)})")
    sj = S.post("/api/jobs", json={"title": "Bad", "customer_id": scust["id"]}).json()["id"]
    sq = S.post("/api/quotes", json={"job_id": sj, "lines": LINE}).json()["id"]
    r = S.post(f"/api/quotes/{sq}/convert", json={"mode": "project"})
    check(refused(r, "plan_feature"), f"Solo: accepting a quote as a project 402 plan_feature ({detail(r)})")
    r = S.post(f"/api/quotes/{sq}/convert", json={"mode": "simple"})
    check(r.status_code == 200, "as a plain Auftrag it is accepted")
    r = S.patch(f"/api/jobs/{sj}", json={"title": "Bad, fertig geplant"})
    check(r.status_code == 200, f"and the job stays workable ({r.status_code})")
    for i in range(12):
        r = S.post("/api/jobs/from-lead", json={"title": f"Anfrage {i}", "customer": {"name": f"K {i}"}})
    check(r.status_code == 201, "a paid plan has no count limit")

    print("\n── activation closes the open request; an ended plan is not a trial ──")
    r = S.post("/api/plan/request", json={"plan": "team"})
    check(r.status_code == 201, "Solo asks for Team")
    r = ADM.post(f"/api/admin/plans/{s_pro}/activate", json={"plan": "team"})
    check(r.status_code == 200 and S.get("/api/plan").json()["open_request"] is None,
          "activating Team answers the request")
    ev = [e["action"] for e in ADM.get(f"/api/admin/plans/{s_pro}/events").json()["events"]]
    check("request_done" in ev, f"recorded ({ev})")
    r = ADM.post(f"/api/admin/plans/{s_pro}/end")
    p = S.get("/api/plan").json()
    check(r.status_code == 200 and p["status"] == "ended" and p["ended_kind"] == "plan",
          f"an ended paid plan says 'plan' ({p['status']}, {p.get('ended_kind')})")
    r = S.post("/api/jobs", json={"title": "x"})
    check(refused(r, "plan_required") and r.json().get("ended") == "plan"
          and "Ihr Plan ist beendet" in r.json()["detail"] and "Testphase" not in r.json()["detail"],
          f"the 402 does not call it a trial ({detail(r)})")
    ex("update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", p_pro)
    r = P.post("/api/jobs", json={"title": "x"})
    check(refused(r, "plan_required") and r.json().get("ended") == "trial"
          and "Testphase" in r.json()["detail"], "an ended trial is called one")
    check(P.get("/api/plan").json()["ended_kind"] == "trial", "GET /api/plan: ended_kind trial")

    print("\n── the trial starts when the business is set up ──")
    late = register(c, "late", onboard=False)
    ex("update users set created_at = now() - interval '60 days' where email = $1", late)
    onboard_now(c, late, "late")
    L = As(c, late)
    p = L.get("/api/plan").json()
    check(p["status"] == "trial" and p["days_left"] == 30 and not p["read_only"],
          f"registered 60 days ago, onboarded today: 30 days of trial ({p['status']}, {p['days_left']})")

    print("\n── held enquiries on a paid plan without the widget are kept ──")
    widget(S, "solo")
    ADM.post(f"/api/admin/plans/{s_pro}/activate", json={"plan": "solo"})
    enquire(c, "solo", "Sven Solo")
    ex("update held_enquiries set received_at = now() - interval '90 days' where pro_id = $1", s_pro)
    c.cookies.clear()
    r = c.post("/api/me/purge-due", headers={"Authorization": f"Bearer {os.environ['PURGE_SECRET']}"})
    n_held = q1("select count(*) as n from held_enquiries where pro_id = $1", s_pro)["n"]
    check(r.status_code == 200 and n_held == 1,
          f"Solo, held 90 days: kept for a plan with the widget ({r.status_code}, {n_held})")
    r = ADM.post(f"/api/admin/plans/{s_pro}/activate", json={"plan": "solo_plus"})
    check(r.json().get("released") == 1, "Solo Plus releases it")

    print("\n── before migration 098: no 500s ──")
    ex("alter table held_enquiries rename to held_enquiries_p5_off")
    plan_guard._ready = False
    try:
        r1 = T.get("/api/jobs/leads/counts")
        r2 = T.get("/api/plan")
        r3 = T.get("/api/jobs/leads", params={"filter": "open"})
        r4 = T.post("/api/jobs", json={"title": "vor 098"})
        check(r1.status_code == 200 and r1.json()["held"] == 0, f"the Anfragen counts ({r1.status_code})")
        check(r2.status_code == 200 and r2.json()["status"] == "unknown" and r2.json()["unlimited"],
              f"GET /api/plan: a neutral state ({r2.status_code} {detail(r2)})")
        check(r3.status_code == 200, f"the Anfragen list ({r3.status_code})")
        check(r4.status_code == 201, f"nothing limited ({r4.status_code})")
    finally:
        ex("alter table held_enquiries_p5_off rename to held_enquiries")
        plan_guard._ready = False
    check(T.get("/api/plan").json()["status"] == "trial", "after 098 the plan reads again")

print("\nALL PASS" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
