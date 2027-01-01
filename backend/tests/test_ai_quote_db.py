"""The AI quote draft through the real routes and a real database, with a
stand-in for the AI provider (services/ai_quote.py, migration 117).

    DATABASE_URL=postgresql://... python backend/tests/test_ai_quote_db.py

Covers: off by default; consent before the first use, stored with time and
user, withdrawn, and per business; what is sent (no customer data, no photo
metadata); the draft and its open notes; no quote from an unconfirmed line on
any of the three ways into a document; the limits (per business, platform
budget, trial, running, ended plan) and their counting; other businesses'
jobs, customers, consents and uses; the export and the erasure.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
DOMAIN = "aiq-local.example.com"
os.environ.setdefault("JWT_SECRET", "aiq-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ["ADMIN_EMAILS"] = f"aiq-owner-{PID}@{DOMAIN}"
os.environ["REGISTER_MAX_PER_IP"] = "0"
for n in ("VERCEL", "TURNSTILE_SITE_KEY", "AI_QUOTE_ENABLED", "AI_QUOTE_MODEL", "AI_QUOTE_TOKEN_PRICES",
          "ANTHROPIC_API_KEY"):
    os.environ.pop(n, None)

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import privacy  # noqa: E402
from services import ai_quote as A  # noqa: E402
from services import plans, site_builder  # noqa: E402

PW = "Sichergenug!23"
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


# ── the stand-in ───────────────────────────────────────────────────────
sent: list[dict] = []
reply = {"text": "", "stop": "end_turn", "exc": None}


async def _create(**kw):
    sent.append(kw)
    if reply["exc"]:
        raise reply["exc"]
    return NS(stop_reason=reply["stop"], content=[NS(type="text", text=reply["text"])],
              usage=NS(input_tokens=2000, output_tokens=500))


client = NS(messages=NS(create=_create))
client.with_options = lambda **kw: client
site_builder.make_client = lambda: client


def says(lines=(), notes=(), questions=()):
    reply.update(text=json.dumps({"lines": list(lines), "not_in_catalogue": list(notes),
                                  "questions": list(questions)}), stop="end_turn", exc=None)


def photo():
    im, ex, b = Image.new("RGB", (400, 300), "blue"), Image.Exif(), io.BytesIO()
    ex[0x010F] = "Kamera-Marke"
    ex.get_ifd(0x8825).update({1: "N", 2: (48.0, 12.0, 30.0)})
    im.save(b, "JPEG", exif=ex.tobytes())
    return b.getvalue()


with TestClient(entry.app) as c:
    def q1(sql, *a):
        return c.portal.call(pg.fetchrow, sql, *a)

    def ex(sql, *a):
        return c.portal.call(pg.execute, sql, *a)

    class As:
        """Calls as one business."""

        def __init__(self, name):
            self.email = f"aiq-{name}-{PID}@{DOMAIN}"
            c.cookies.clear()
            r = c.post("/api/auth/register", json={
                "email": self.email, "password": PW, "name": "Inhaber Test",
                "accepted_terms": True, "accepted_privacy": True})
            assert r.status_code == 201, r.text[:200]
            self.call("post", "/api/auth/onboarding", json={
                "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
                "contact_person": "Inhaber Test", "company_name": f"Betrieb {name}", "lang": "de",
                "trades": ["painting"], "phone": f"+43 1 {PID}{name}"[:20]})
            row = q1("select p.id::text as pro, u.id::text as uid from pro_profiles p "
                     "join users u on u.id = p.user_id where u.email = $1", self.email)
            self.pro, self.uid = row["pro"], row["uid"]

        def call(self, method, url, **kw):
            c.cookies.clear()
            r = c.post("/api/auth/login", json={"email": self.email, "password": PW})
            assert r.status_code == 200, r.text[:200]
            return getattr(c, method)(url, **kw)

        def draft(self, text="Küche streichen, Wände 24 m²", photos=(), **data):
            files = [("photos", (f"IMG_{i}.jpg", p, "image/jpeg")) for i, p in enumerate(photos)]
            return self.call("post", "/api/ai-quote/draft", data={"text": text, **data}, files=files or None)

    a, b = As("alpha"), As("beta")
    code = lambda r: (r.status_code, (r.json().get("detail") or {}).get("code")  # noqa: E731
                      if isinstance(r.json().get("detail"), dict) else None)
    uses = lambda pro: [dict(x) for x in c.portal.call(  # noqa: E731
        pg.fetch, "select * from ai_quote_uses where pro_id = $1 order by created_at", pro)]

    print("\n── off by default ──")
    check(a.call("get", "/api/ai-quote").json() == {"enabled": False}, "off: the business is told nothing more")
    check(code(a.draft()) == (503, "off") and code(a.call("post", "/api/ai-quote/consent", json={
        "version": A.CONSENT_VERSION})) == (503, "off"), "off: no draft, no consent")
    os.environ["AI_QUOTE_ENABLED"] = "1"
    check(a.call("get", "/api/ai-quote").json() == {"enabled": False}, "switched on without the key: still off")
    os.environ["ANTHROPIC_API_KEY"] = "test-only"
    s = a.call("get", "/api/ai-quote").json()
    check(s["enabled"] and not s["agreed"] and s["used"] == 0 and s["limit"] == 30, f"on: no consent yet ({s})")

    print("\n── consent ──")
    says()
    check(code(a.draft()) == (409, "consent") and not sent, "nothing is sent without consent")
    check(code(a.call("post", "/api/ai-quote/consent", json={"version": "old"})) == (409, "version"),
          "a consent to another text is refused")
    for _ in range(2):
        r = a.call("post", "/api/ai-quote/consent", json={"version": A.CONSENT_VERSION})
    row = q1("select count(*) as n, min(user_id::text) as uid, min(agreed_at) as at from ai_quote_consents "
             "where pro_id = $1", a.pro)
    check(r.status_code == 200 and row["n"] == 1 and row["uid"] == a.uid and row["at"],
          "agreed once, stored with user and time")
    check(not b.call("get", "/api/ai-quote").json()["agreed"] and code(b.draft()) == (409, "consent"),
          "another business has to agree itself")

    print("\n── a draft ──")
    cust = a.call("post", "/api/customers", json={"name": "Rosalinde Quendler", "type": "private",
                  "email": "rosi@kunde.example.com", "address": "Lindenhof 7", "postal_code": "8010",
                  "city": "Graz", "phone": "+43 664 1112233"}).json()
    cust_id = cust.get("id") or cust["customer"]["id"]
    job = a.call("post", "/api/jobs", json={"title": "Küche", "customer_id": cust_id})
    job_id = job.json().get("id") or job.json()["job"]["id"]
    cat = A.catalogue(["maler"], "AT")
    key = next(k for k, j in cat.items() if j["unit"] == "m2")
    says([{"job_key": key, "quantity": 24, "reason": "Küche, laut Text 24 m²"},
          {"job_key": key, "quantity": None, "reason": "Decke, Fläche fehlt"},
          {"job_key": "elektrik.steckdose", "quantity": 2, "reason": "Zwei Steckdosen setzen"}],
         ["Kamin abtragen"], ["Wie hoch ist der Raum?"])
    r = a.draft("Bei Quendler am Lindenhof 7 in Graz: Küche streichen 24 m². Tel +43 664 1112233, "
                "rosi@kunde.example.com", [photo(), photo()], customer_id=cust_id, job_id=job_id)
    check(r.status_code == 200, f"answered ({r.status_code} {r.text[:200]})")
    d = r.json()
    raw = json.dumps(sent[-1], ensure_ascii=False)
    check(not [w for w in ("Quendler", "Rosalinde", "Lindenhof", "Graz", "1112233", "rosi@", "8010", "Betrieb alpha",
                           "Werkgasse") if w in raw], "no customer data and no business data was sent")
    check("Küche streichen 24 m²" in raw, "the work was")
    imgs = [x for x in sent[-1]["messages"][0]["content"] if x["type"] == "image"]
    import base64
    pics = [base64.b64decode(x["source"]["data"]) for x in imgs]
    check(len(pics) == 2 and not any(b"Exif" in p or b"Kamera" in p for p in pics) and "IMG_" not in raw,
          "both photos without metadata or file name")
    p = d["entry"]["payload"]["picked"]
    check(list(p) == [f"{key}#1", f"{key}#2"] and all(v["ai"]["ok"] is False for v in p.values()),
          "two lines, both unconfirmed")
    check(d["notes"] == ["Kamin abtragen", "Zwei Steckdosen setzen"] and d["questions"] == ["Wie hoch ist der Raum?"],
          "another trade's job is an open note")
    drafts = a.call("get", "/api/calc/drafts").json()["drafts"]
    check([x["id"] for x in drafts] == [d["entry"]["id"]] and drafts[0]["jobId"] == job_id
          and drafts[0]["payload"]["meta"]["ai"]["notes"] == d["notes"], "stored as an ordinary calculation draft")
    check(b.call("get", "/api/calc/drafts").json()["drafts"] == [], "which no other business sees")
    u = uses(a.pro)
    check(len(u) == 1 and u[0]["status"] == "done" and u[0]["photos"] == 2 and str(u[0]["user_id"]) == a.uid
          and float(u[0]["cost_usd"]) == A.cost_usd(2000, 500) and d["used"] == 1,
          "one use, with the real cost instead of the reserved one")
    check(not any("Küche" in str(v) for x in u for v in x.values()), "without the text")
    n_docs = q1("select count(*) as n from job_documents where job_id = $1::uuid", job_id)["n"]
    check(n_docs == 0, "the photos are not kept on the job")

    print("\n── nothing goes out before the lines are confirmed ──")
    qk = cat[key]["qty_key"]
    pos = {"job_key": key, "answers": {qk: "24"}, "tier": "standard"}
    n_quotes = lambda: q1("select count(*) as n from quotes where pro_id = $1", a.pro)["n"]  # noqa: E731
    r = a.call("post", "/api/estimate/quote/multi", json={"positions": [pos, {**pos, "ai_unconfirmed": True}]})
    check(code(r) == (409, "ai_unconfirmed") and n_quotes() == 0, "a quote with one open line: refused, nothing written")
    r = a.call("post", "/api/estimate/quote/multi", json={"positions": [pos], "customer_id": cust_id})
    check(r.status_code < 300 and n_quotes() == 1, f"confirmed: a quote ({r.status_code} {r.text[:120]})")
    qid = r.json()["quotes"][0]["id"]
    r = a.call("post", f"/api/estimate/quote/{qid}/append", json={"positions": [{**pos, "ai_unconfirmed": True}]})
    check(code(r) == (409, "ai_unconfirmed"), f"append: refused ({r.status_code})")
    r = a.call("post", "/api/estimate/change-order", json={"positions": [{**pos, "ai_unconfirmed": True}],
                                                          "job_id": job_id})
    check(code(r) == (409, "ai_unconfirmed"), f"Nachtrag: refused ({r.status_code})")

    print("\n── other businesses ──")
    b.call("post", "/api/ai-quote/consent", json={"version": A.CONSENT_VERSION})
    n = len(sent)
    check(b.draft(job_id=job_id).status_code == 404 and b.draft(customer_id=cust_id).status_code == 404
          and len(sent) == n, "another business's job or customer: 404, nothing sent")
    a.call("delete", "/api/ai-quote/consent")
    check(b.call("get", "/api/ai-quote").json()["agreed"] and not a.call("get", "/api/ai-quote").json()["agreed"]
          and code(a.draft()) == (409, "consent"), "a withdrawal is the own business's only, and works at once")
    check(q1("select withdrawn_at from ai_quote_consents where pro_id = $1", a.pro)["withdrawn_at"] is not None,
          "and is kept with its time")
    a.call("post", "/api/ai-quote/consent", json={"version": A.CONSENT_VERSION})
    check(b.call("get", "/api/ai-quote").json()["used"] == 0, "uses are counted per business")

    print("\n── what is refused before it costs anything ──")
    n, m = len(sent), len(uses(a.pro))
    check(a.draft("kurz").status_code == 400, "too little text")
    check(a.draft("x" * 4001).status_code == 400, "too much text")
    check(a.draft(photos=[photo()] * 5).status_code == 400, "five photos")
    check(code(a.draft(photos=[b"%PDF-1.4 no photo"])) == (400, "photo"), "a file that is no photo")
    check(len(sent) == n and len(uses(a.pro)) == m, "nothing sent, nothing counted")

    print("\n── failures ──")
    import anthropic
    import httpx
    says()
    reply["exc"] = anthropic.APIConnectionError(request=httpx.Request("POST", "https://ai.invalid"))
    check(code(a.draft()) == (503, "offline") and uses(a.pro)[-1]["status"] == "failed"
          and float(uses(a.pro)[-1]["cost_usd"]) == 0, "no connection: not counted, no cost")
    reply["exc"] = anthropic.APITimeoutError(httpx.Request("POST", "https://ai.invalid"))
    check(code(a.draft()) == (504, "timeout") and float(uses(a.pro)[-1]["cost_usd"]) > 0.1,
          "a timeout keeps the reserved cost")
    reply.update(exc=None, text='{"lines": [], "price": 0}')
    check(code(a.draft()) == (502, "unusable") and uses(a.pro)[-1]["status"] == "unusable", "a wrong form: refused")
    n_drafts = len(a.call("get", "/api/calc/drafts").json()["drafts"])
    says([], ["Kamin abtragen"])
    r = a.draft()
    check(r.status_code == 200 and r.json()["entry"] is None and r.json()["notes"] == ["Kamin abtragen"]
          and len(a.call("get", "/api/calc/drafts").json()["drafts"]) == n_drafts, "nothing fits: notes, no empty draft")
    check(r.json()["used"] == 4, "used: done, timeout, unusable, done; not the failed one")

    print("\n── limits ──")
    says([{"job_key": key, "quantity": 5, "reason": "x"}])
    n = len(sent)
    ex("insert into ai_quote_uses (pro_id, status) values ($1, 'running')", b.pro)
    check(code(b.draft()) == (409, "running") and len(sent) == n, "one at a time")
    ex("update ai_quote_uses set status = 'done' where pro_id = $1", b.pro)
    ex("insert into ai_quote_uses (pro_id, status) select $1, 'done' from generate_series(1, 29)", b.pro)
    check(code(b.draft()) == (429, "limit") and len(sent) == n, "the 31st this month is refused")
    ex("update ai_quote_uses set created_at = date_trunc('month', now()) - interval '1 hour' where pro_id = $1", b.pro)
    check(b.draft().status_code == 200, "last month's do not count")
    spent = q1("select sum(cost_usd)::float8 as s from ai_quote_uses")["s"]
    ex("insert into platform_settings (key, value) values ('ai_quote_limits', $1::jsonb) "
       "on conflict (key) do update set value = excluded.value", json.dumps({"monthly_usd": spent + 0.01}))
    n = len(sent)
    check(code(b.draft()) == (503, "budget") and code(a.draft()) == (503, "budget") and len(sent) == n,
          "the platform's budget stops every business before it is passed")
    ex("delete from platform_settings where key = 'ai_quote_limits'")
    check(b.draft().status_code == 200, "without the setting the default applies")

    # The trial's number of Kalkulationen.
    lim = plans.effective(plans.State(plan=plans.TRIAL_PLAN, status="trial", trial_ends_at=q1(
        "select trial_ends_at from pro_profiles where id = $1", b.pro)["trial_ends_at"], ended_at=None, admin=False),
        __import__("datetime").datetime.now(__import__("datetime").timezone.utc)).limit("kalkulationen")
    ex("insert into calc_drafts (pro_id, id, kind, title, payload) select $1, 'x' || g, 'estimate', 't', '{}'::jsonb "
       "from generate_series(1, $2::int) g", b.pro, lim)
    n = len(sent)
    r = b.draft()
    check(r.status_code == 402 and len(sent) == n, f"the trial's {lim} Kalkulationen are used up: 402, nothing sent")
    ex("update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", b.pro)
    check(b.draft().status_code == 402 and b.call("post", "/api/ai-quote/consent", json={
        "version": A.CONSENT_VERSION}).status_code == 402, "ended trial: neither draft nor consent")
    check(b.call("delete", "/api/ai-quote/consent").json() == {"agreed": False}
          and q1("select withdrawn_at from ai_quote_consents where pro_id = $1", b.pro)["withdrawn_at"],
          "but the withdrawal still works")

    print("\n── export and erasure ──")
    me = q1("select id::text as id, email::text as email, role from users where id = $1::uuid", a.uid)
    data = c.portal.call(privacy.export, {**me, "_id": me["id"]})["data"]
    check(len(data["ai_quote_consents"]) == 2 and len(data["ai_quote_uses"]) == len(uses(a.pro))
          and "cost_usd" not in data["ai_quote_uses"][0], "the export holds the consents and the uses")
    ids = {x["id"] for x in data["ai_quote_uses"]}
    other = {str(x["id"]) for x in uses(b.pro)}
    check(not {str(i) for i in ids} & other, "and nobody else's")
    before = q1("select count(*) as n, sum(cost_usd) as s from ai_quote_uses")
    ex("update users set deletion_requested_at = now(), deletion_scheduled_for = now() - interval '1 day' "
       "where id = $1::uuid", a.uid)
    res = c.portal.call(privacy.purge_due)
    after = q1("select count(*) as n, sum(cost_usd) as s from ai_quote_uses")
    check(not res.get("failed") and q1("select count(*) as n from ai_quote_consents where pro_id = $1", a.pro)["n"] == 0
          and not uses(a.pro) and q1("select count(*) as n from ai_quote_uses where user_id = $1::uuid", a.uid)["n"] == 0,
          f"erased: no consent, no use with a link to the account ({res})")
    check(dict(before) == dict(after), "the platform's spend is still counted")

    rls = q1("select bool_and(relrowsecurity) as on, count(*) as n from pg_class "
             "where relname in ('ai_quote_consents', 'ai_quote_uses')")
    check(rls["on"] and rls["n"] == 2, "row level security is on")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
