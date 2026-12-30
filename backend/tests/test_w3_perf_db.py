"""W3 performance changes against a real database.

1. Widget config cache: saving settings, the profile or a new key shows at
   once through the real routes; ETag/304; one business's key never answers
   with another's data or from another's website.
2. Hot paths: the rewritten Aufträge list, quote list, invoice list and the
   quote-outcome rule return exactly what the old SQL returned, for two
   businesses, and never a row of the other one.
3. User lookup by uuid (auth.id_or_legacy) still finds legacy ids.
4. The streamed data export is complete, equal to the in-memory export, and
   holds nothing of the other business; read in tiny chunks to cross chunk
   borders.
5. Migration 109's index is there and used for the Aufträge page.

    DATABASE_URL=postgresql://…/scratch python3 tests/test_w3_perf_db.py
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "w3perf-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ.setdefault("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
os.environ.pop("TURNSTILE_SITE_KEY", None)
os.environ["FRONTEND_URL"] = "https://app.perf.test"

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

import auth  # noqa: E402
from db import pg  # noqa: E402
from repositories import invoices as inv_repo  # noqa: E402
from repositories import jobs as jobs_repo  # noqa: E402
from repositories import privacy  # noqa: E402
from repositories import quotes as quotes_repo  # noqa: E402
from routes import _pro  # noqa: E402
from services import widget_cache  # noqa: E402

fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


PID = os.getpid()
PW = "Sichergenug!23"
SITE_A, SITE_B = "betrieb-a.test", "betrieb-b.test"
ORIGIN_A, ORIGIN_B = f"https://{SITE_A}", f"https://{SITE_B}"


def signup(c, tag, trade):
    email = f"w3p-{tag}-{PID}@perf-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"Inhaber {tag}",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    login(c, email)
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": f"Inhaber {tag}", "company_name": f"Betrieb {tag}", "lang": "de",
        "trades": [trade]})
    assert r.status_code < 400, r.text[:200]
    c.portal.call(pg.execute, "update users set is_email_verified = true where email = $1", email)
    c.portal.call(pg.execute, "update pro_profiles p set licence_status = 'verified', "
                  "rates_confirmed_at = now(), plan = 'team_plus', plan_status = 'active' "
                  "from users u where u.id = p.user_id and u.email = $1", email)
    return email


def login(c, email):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code < 400, r.text[:200]


def cfg(c, key, origin, **headers):
    return c.get(f"/api/site-open/{key}/config?lang=de", headers={"Origin": origin, **headers})


# ── the SQL as it was before W3, for comparison ─────────────────────────
OLD_JOBS_PAGE = """
select j.*, c.name as customer_name, c.phone as customer_phone, c.city as customer_city
  from jobs j left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
 where {clause}
 order by case j.urgency when 'emergency' then 0 when 'urgent' then 1 else 2 end,
          coalesce(j.scheduled_start, j.created_at) desc
 limit {limit} offset {offset}"""

OLD_JOBS_COUNT = """select count(*) from jobs j left join customers c on c.id = j.customer_id
 and c.pro_id = j.pro_id where {clause}"""

OLD_QUOTES = """
select q.id::text as id,
       exists (select 1 from invoices i
                where i.job_id = q.job_id and i.pro_id = q.pro_id
                  and i.status <> 'draft' and i.cancelled_at is null
                  and i.type <> 'storno' and i.payment_state = 'paid') as job_paid,
       c.name as customer_name, j.job_number
  from quotes q
  left join customers c on c.id = q.customer_id and c.pro_id = q.pro_id
  left join jobs j on j.id = q.job_id and j.pro_id = q.pro_id
 where q.pro_id = $1
 order by q.created_at desc limit $2 offset $3"""

OLD_INVOICES = """
select i.id::text as id, c.name as customer_name, j.job_number,
       r.level as last_reminder_level, r.n as reminder_count,
       dl.net as draft_net, dl.gross as draft_gross
  from invoices i
  left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
  left join jobs j on j.id = i.job_id and j.pro_id = i.pro_id
  left join lateral (
    select level, sent_on, count(*) over () as n from invoice_reminders
     where invoice_id = i.id order by sent_on desc, created_at desc limit 1) r on true
  left join lateral (
    select coalesce(sum(round(l.net_amount * (1 - coalesce(i.discount_pct, 0) / 100), 2)), 0) as net,
           coalesce(sum(round(l.net_amount * (1 - coalesce(i.discount_pct, 0) / 100), 2)
                      + round(l.vat_amount * (1 - coalesce(i.discount_pct, 0) / 100), 2)), 0) as gross
      from invoice_lines l where l.invoice_id = i.id and i.status = 'draft') dl on true
 where i.pro_id = $1
 order by {order}
 limit $2 offset $3"""

OLD_OUTCOME = """
with s as (
  select j.id, j.status::text as status, j.quote_outcome,
         exists (select 1 from quotes q where q.job_id = j.id and q.status = 'accepted') as won,
         exists (select 1 from quotes q where q.job_id = j.id
                   and q.status in ('sent', 'viewed', 'negotiating')
                   and (q.valid_until is null or q.valid_until >= current_date)) as live,
         exists (select 1 from quotes q where q.job_id = j.id and q.status = 'rejected') as lost,
         exists (select 1 from quotes q where q.job_id = j.id
                   and (q.status = 'expired'
                        or (q.status in ('sent', 'viewed', 'negotiating')
                            and q.valid_until < current_date))) as expired,
         coalesce(j.scheduled_end, j.scheduled_start) > now() as dated
    from jobs j
   where {scope} and j.deleted_at is null
     and (j.status = 'quoted' or (j.status = 'cancelled' and j.quote_outcome is not null))
), t as (
  select id, status, quote_outcome,
         case when won or live or coalesce(dated, false) then null
              when lost then 'lost'
              when expired then 'expired' end as outcome
    from s
)
update jobs j
   set status = case when t.outcome is null then 'quoted'::job_status
                     else 'cancelled'::job_status end,
       quote_outcome = t.outcome,
       quote_outcome_at = case when t.outcome is null then null else now() end
  from t
 where j.id = t.id
   and ((t.status = 'quoted' and t.outcome is not null)
        or (t.status = 'cancelled' and t.outcome is distinct from t.quote_outcome))
returning j.id::text as id, j.status::text as status, j.quote_outcome
"""


async def seed(pro_id: str, tag: str) -> dict:
    """Customers, jobs in every state that matters, quotes, invoices,
    lines and reminders for one business. Distinct timestamps, so every
    ordering is total."""
    base = datetime(2026, 6, 1, 8, 0, tzinfo=timezone.utc)
    today = date.today()
    cust = []
    for n in range(4):
        cust.append(await pg.fetchval(
            "insert into customers (pro_id, name, phone, city, country) "
            "values ($1, $2, $3, 'Wien', 'AT') returning id::text",
            pro_id, f"Kunde {tag} {n}", f"+43 1 {n}00"))
    # (status, urgency, quote statuses with valid_until offsets, scheduled
    # offset in days, quote_outcome)
    plan = [
        ("quoted", "normal", [("sent", -3)], None, None),            # expired by date
        ("quoted", "urgent", [("rejected", 5)], None, None),         # lost
        ("quoted", "normal", [("rejected", 5), ("sent", 10)], None, None),  # still live
        ("quoted", "emergency", [("accepted", 0)], None, None),      # won
        ("quoted", "normal", [("expired", -1)], 7, None),            # dated: stays
        ("quoted", "normal", [], None, None),                        # nothing sent
        ("cancelled", "normal", [("sent", 20)], None, "expired"),    # live again
        ("cancelled", "normal", [("rejected", 0)], None, "expired"),  # now lost
        ("cancelled", "normal", [("rejected", 0)], None, None),      # by hand: untouched
        ("scheduled", "normal", [], 2, None),
        ("completed", "urgent", [("accepted", 0)], -5, None),
        ("lead", "normal", [], None, None),
    ]
    jobs = []
    for i, (status, urgency, quotes, sched, outcome) in enumerate(plan * 2):
        created = base + timedelta(hours=i)
        start = (datetime.now(timezone.utc) + timedelta(days=sched)) if sched is not None else None
        jid = await pg.fetchval(
            "insert into jobs (pro_id, customer_id, title, status, urgency, scheduled_start, "
            "created_at, quote_outcome) values ($1, $2, $3, $4::job_status, $5, $6, $7, $8) "
            "returning id::text",
            pro_id, cust[i % 4] if i % 5 else None, f"Auftrag {tag} {i}", status, urgency,
            start, created, outcome)
        jobs.append(jid)
        for k, (qs, days) in enumerate(quotes):
            await pg.execute(
                "insert into quotes (pro_id, job_id, customer_id, status, valid_until, "
                "net_total, gross_total, created_at) values ($1, $2, $3, $4::quote_status, $5, "
                "1000, 1200, $6)", pro_id, jid, cust[i % 4], qs, today + timedelta(days=days),
                created + timedelta(minutes=k))
    invs = []
    for i, jid in enumerate(jobs[:10]):
        draft = i % 4 == 0
        paid = ("paid", "unpaid", "partial")[i % 3]
        # Lines go onto a draft (an issued invoice's lines are locked), then
        # it is issued, as issue() does.
        iid = await pg.fetchval(
            "insert into invoices (pro_id, job_id, customer_id, status, payment_state, due_date, "
            "gross_total, net_total, discount_pct, created_at) values ($1, $2, $3, 'draft', "
            "'unpaid', $4, 1200, 1000, $5, $6) returning id::text",
            pro_id, jid, cust[i % 4], today + timedelta(days=i - 20), 10 if i % 2 else 0,
            base + timedelta(hours=100 + i))
        invs.append(iid)
        for n in range(2):
            await pg.execute(
                "insert into invoice_lines (invoice_id, description, qty, unit_price) "
                "values ($1, $2, $3, 199.99)", iid, f"Leistung {n}", 1 + n)
        if not draft:
            await pg.execute(
                "update invoices set status = 'issued', payment_state = $2::payment_state, "
                "issue_date = $3, service_date_start = $3, invoice_number = $4 where id = $1",
                iid, paid, today - timedelta(days=30 - i), f"R-{tag}-{i}")
        if not draft and paid != "paid":
            for lv, d in (("reminder", 10), ("first", 5)):
                await pg.execute(
                    "insert into invoice_reminders (invoice_id, pro_id, level, sent_on) "
                    "values ($1, $2, $3, $4)", iid, pro_id, lv, today - timedelta(days=d))
    return {"customers": cust, "jobs": jobs, "invoices": invs}


async def outcome_both(pro_id: str):
    """Run the old and the new quote-outcome SQL on the same rows, each in a
    transaction that is rolled back: what each returned and left behind."""
    out = []
    for sql in (OLD_OUTCOME, jobs_repo.QUOTE_OUTCOME_SQL):
        async with pg.connection() as con:
            tr = con.transaction()
            await tr.start()
            try:
                moved = await con.fetch(sql.format(scope="j.pro_id = $1"), pro_id)
                state = await con.fetch(
                    "select id::text, status::text, quote_outcome, quote_outcome_at is null as no_at "
                    "from jobs order by id")
            finally:
                await tr.rollback()
        out.append((sorted((r["id"], r["status"], r["quote_outcome"]) for r in moved),
                    [tuple(r) for r in state]))
    return out


async def one_job_both(job_id: str):
    out = []
    for sql in (OLD_OUTCOME, jobs_repo.QUOTE_OUTCOME_SQL):
        async with pg.connection() as con:
            tr = con.transaction()
            await tr.start()
            try:
                r = await con.fetchrow(sql.format(scope="j.id = $1"), job_id)
            finally:
                await tr.rollback()
        out.append(tuple(r) if r else None)
    return out


async def explain_forced(sql: str, *args) -> str:
    """The plan with sequential scans and sorts priced out: shows whether an
    index CAN serve the query, which a tiny test table would otherwise hide."""
    async with pg.connection() as con:
        async with con.transaction():
            await con.execute("set local enable_seqscan = off")
            await con.execute("set local enable_sort = off")
            rows = await con.fetch("explain " + sql, *args)
    return "\n".join(r[0] for r in rows)


with TestClient(entry.app) as c:
    def q(sql, *a):
        return c.portal.call(pg.fetch, sql, *a)

    def v(sql, *a):
        return c.portal.call(pg.fetchval, sql, *a)

    print("\n── two businesses with a live calculator ──")
    mail_b = signup(c, "b", "electrical")
    s_b = c.put("/api/calculator", json={"allowed_origins": [SITE_B], "privacy_url": f"{ORIGIN_B}/ds",
                                         "headline": "B rechnet", "enabled": True}).json()
    key_b = s_b["public_key"]
    mail_a = signup(c, "a", "painting")
    s_a = c.put("/api/calculator", json={"allowed_origins": [SITE_A], "privacy_url": f"{ORIGIN_A}/ds",
                                         "headline": "A rechnet", "enabled": True}).json()
    key_a = s_a["public_key"]
    check(key_a != key_b, "two keys")
    pro_a = v("select p.id::text from pro_profiles p join users u on u.id = p.user_id where u.email = $1", mail_a)
    pro_b = v("select p.id::text from pro_profiles p join users u on u.id = p.user_id where u.email = $1", mail_b)
    uid_a = v("select id::text from users where email = $1", mail_a)
    uid_b = v("select id::text from users where email = $1", mail_b)

    print("\n── 1. widget config cache ──")
    widget_cache.clear()
    r1 = cfg(c, key_a, ORIGIN_A)
    check(r1.status_code == 200 and r1.json()["headline"] == "A rechnet"
          and r1.json()["business"]["name"] == "Betrieb a", f"A's config ({r1.status_code})")
    etag = r1.headers.get("etag")
    check(bool(etag) and r1.headers.get("cache-control") == "private, max-age=60",
          f"ETag and private max-age ({r1.headers.get('cache-control')})")
    reads = widget_cache.stats()
    r2 = cfg(c, key_a, ORIGIN_A, **{"If-None-Match": etag})
    check(r2.status_code == 304 and r2.content == b"" and r2.headers.get("etag") == etag,
          f"unchanged: 304 ({r2.status_code})")
    check(widget_cache.stats().get("hits", 0) > reads.get("hits", 0), "second read came from the cache")
    r = c.get(f"/api/site-open/{key_a}/config?lang=de&o={ORIGIN_A}", headers={"Origin": ORIGIN_A})
    check("public" in r.headers.get("cache-control", "") and "s-maxage=60" in r.headers["cache-control"],
          f"o= names the page: shared caches may keep it ({r.headers.get('cache-control')})")
    r = c.get(f"/api/site-open/{key_a}/config?lang=de&o={ORIGIN_B}", headers={"Origin": ORIGIN_A})
    check(r.headers.get("cache-control") == "private, max-age=60", "o= of another site: private")

    rb = cfg(c, key_b, ORIGIN_B)
    check(rb.status_code == 200 and rb.json()["business"]["name"] == "Betrieb b"
          and rb.json()["headline"] == "B rechnet" and "Betrieb a" not in rb.text,
          "B's key answers with B's data, right after A's was cached")
    r = cfg(c, key_a, ORIGIN_B)
    check(r.status_code == 403 and "no-store" in r.headers.get("cache-control", "")
          and "Betrieb a" not in r.text, f"A's key from B's website: 403, not cached ({r.status_code})")
    r = cfg(c, key_b, ORIGIN_A, **{"If-None-Match": etag})
    check(r.status_code == 403, "B's key from A's site with A's ETag: 403, never 304")
    r = cfg(c, key_a, f"https://{SITE_A}.evil.test")
    check(r.status_code == 403, "a look-alike host: 403")

    login(c, mail_a)
    check(c.put("/api/calculator", json={"headline": "A neu"}).status_code == 200, "A saves a headline")
    r = cfg(c, key_a, ORIGIN_A, **{"If-None-Match": etag})
    check(r.status_code == 200 and r.json()["headline"] == "A neu" and r.headers.get("etag") != etag,
          "the new headline shows at once, with a new ETag")
    check(cfg(c, key_b, ORIGIN_B).json()["headline"] == "B rechnet", "B's cached config untouched")
    r = c.patch("/api/profile/pro", json={"business_name": "Malerei A"})
    check(r.status_code == 200, f"A renames the business ({r.status_code} {r.text[:120]})")
    check(cfg(c, key_a, ORIGIN_A).json()["business"]["name"] == "Malerei A", "the new name shows at once")
    r = c.post("/api/calculator/rotate-key")
    new_key = r.json().get("public_key")
    check(r.status_code == 200 and new_key and new_key != key_a, "A rotates the key")
    r = cfg(c, key_a, ORIGIN_A)
    check(r.status_code == 404 and "no-store" in r.headers.get("cache-control", ""),
          f"the old key answers 404 at once, not from the cache ({r.status_code})")
    check(cfg(c, new_key, ORIGIN_A).json()["business"]["name"] == "Malerei A", "the new key works")
    check(c.put("/api/calculator", json={"enabled": False}).status_code == 200, "A switches off")
    r = cfg(c, new_key, ORIGIN_A)
    check(r.status_code == 404, f"switched off shows at once ({r.status_code})")
    check(c.put("/api/calculator", json={"enabled": True}).status_code == 200, "and on again")
    check(cfg(c, new_key, ORIGIN_A).status_code == 200, "and that shows at once too")
    key_a = new_key

    print("\n── 2. hot paths: same rows as the old SQL ──")
    data_a = c.portal.call(seed, pro_a, "A")
    data_b = c.portal.call(seed, pro_b, "B")
    c.portal.call(pg.execute, "analyze")

    before = c.portal.call(outcome_both, pro_a)
    check(before[0] == before[1], f"quote outcome, whole business: old and new move the same jobs "
          f"the same way ({len(before[0][0])} moved)")
    check(len(before[0][0]) >= 4, "the scenario moves something (expired, lost, live again, now lost)")
    b_ids = set(data_b["jobs"])
    check(not any(m[0] in b_ids for m in before[1][0]), "nothing of B moved for A")
    same_one = all(len(set(c.portal.call(one_job_both, j))) == 1 for j in data_a["jobs"][:12])
    check(same_one, "quote outcome, one job at a time: old and new agree on each")
    moved = c.portal.call(jobs_repo.sync_quote_outcomes, pro_a)
    check(moved == len(before[0][0]), f"sync_quote_outcomes moves them ({moved})")

    def old_jobs(pro_id, clause_extra="", args=(), limit=200, offset=0):
        clause = "j.pro_id = $1 and j.deleted_at is null and j.lead_spam_at is null" + clause_extra
        rows = q(OLD_JOBS_PAGE.format(clause=clause, limit=limit, offset=offset), pro_id, *args)
        total = v(OLD_JOBS_COUNT.format(clause=clause), pro_id, *args)
        return [(str(r["id"]), r["customer_name"], r["customer_phone"]) for r in rows], total

    def new_jobs(pro_id, **kw):
        res = c.portal.call(lambda: jobs_repo.list_for_pro(pro_id, **kw))
        return [(str(r["id"]), r["customer_name"], r["customer_phone"]) for r in res["jobs"]], res["total"]

    for pro, tag, other in ((pro_a, "A", data_b), (pro_b, "B", data_a)):
        new, total = new_jobs(pro)
        old, old_total = old_jobs(pro)
        check(new == old and total == old_total, f"{tag}: Aufträge list identical ({total} jobs)")
        check(not set(r[0] for r in new) & set(other["jobs"]), f"{tag}: no job of the other business")
        for lim, off in ((5, 0), (5, 5), (7, 14)):
            check(new_jobs(pro, limit=lim, offset=off)[0] == old_jobs(pro, limit=lim, offset=off)[0],
                  f"{tag}: page {off}+{lim} identical")
        new, total = new_jobs(pro, q=f"Kunde {tag} 1")
        old, old_total = old_jobs(
            pro, " and (j.title ilike $2 or j.job_number ilike $2 or c.name ilike $2)", (f"%Kunde {tag} 1%",))
        check(new == old and total == old_total and total > 0, f"{tag}: search by customer identical ({total})")
        check(new_jobs(pro, q=f"Kunde {'B' if tag == 'A' else 'A'}")[1] == 0,
              f"{tag}: searching the other business's customer finds nothing")

    for pro, tag in ((pro_a, "A"), (pro_b, "B")):
        res = c.portal.call(lambda: quotes_repo.list_for_pro(pro, limit=200))
        old = q(OLD_QUOTES, pro, 200, 0)
        got = [(str(r["id"]), r["job_paid"], r["customer_name"], r["job_number"]) for r in res["quotes"]]
        want = [(r["id"], r["job_paid"], r["customer_name"], r["job_number"]) for r in old]
        check(got == want and any(g[1] for g in got) and not all(g[1] for g in got),
              f"{tag}: quote list identical, job_paid both ways ({len(got)} quotes)")
        page = c.portal.call(lambda: quotes_repo.list_for_pro(pro, limit=3, offset=2))
        check([str(r["id"]) for r in page["quotes"]] == [r["id"] for r in q(OLD_QUOTES, pro, 3, 2)],
              f"{tag}: quote page 2+3 identical")

    orders = {
        "date": ("desc", "(i.status = 'draft') desc, i.issue_date desc nulls last, i.created_at desc"),
        "amount": ("asc", "i.gross_total asc nulls last, i.created_at desc"),
        "customer": ("desc", "c.name desc nulls last, i.created_at desc"),
    }
    for pro, tag, other in ((pro_a, "A", data_b), (pro_b, "B", data_a)):
        for sort_by, (direction, order) in orders.items():
            res = c.portal.call(lambda: inv_repo.list_for_pro(pro, sort_by=sort_by, order=direction, limit=50))
            got = [(str(r["id"]), r["customer_name"], r["job_number"], r["last_reminder_level"],
                    r["reminder_count"], r["draft_net"], r["draft_gross"]) for r in res["invoices"]]
            want = [tuple(r.values()) for r in q(OLD_INVOICES.format(order=order), pro, 50, 0)]
            check(got == want and len(got) == 10, f"{tag}: invoice list by {sort_by} identical ({len(got)})")
            check(not set(g[0] for g in got) & set(other["invoices"]), f"{tag}: no invoice of the other business")
        res = c.portal.call(lambda: inv_repo.list_for_pro(pro, limit=4, offset=4))
        want = [r["id"] for r in q(OLD_INVOICES.format(order=orders["date"][1]), pro, 4, 4)]
        check([str(r["id"]) for r in res["invoices"]] == want, f"{tag}: invoice page 4+4 identical")
        drafts = [r for r in res["invoices"]] + c.portal.call(
            lambda: inv_repo.list_for_pro(pro, limit=4))["invoices"]
        check(any(r["status"] == "draft" and r["draft_gross"] and r["draft_gross"] > 0 for r in drafts),
              f"{tag}: drafts still carry their running total")

    print("\n── 3. user lookup by uuid, legacy ids still found ──")
    c.portal.call(pg.execute, "update users set legacy_id = $2 where id = $1::uuid", uid_a, f"legacy{PID}")
    ua, _ = c.portal.call(auth.load_user_and_version, uid_a)
    ul, _ = c.portal.call(auth.load_user_and_version, f"legacy{PID}")
    ub, _ = c.portal.call(auth.load_user_and_version, uid_b)
    none, _ = c.portal.call(auth.load_user_and_version, "00000000-0000-0000-0000-000000000000")
    check(ua and ua["id"] == uid_a and ul and ul["id"] == uid_a, "A by uuid and by legacy id")
    check(ub and ub["id"] == uid_b and none is None, "B by uuid is B; an unknown uuid is nobody")
    check(c.portal.call(_pro.require_pro_id, {"_id": f"legacy{PID}", "role": "tradesperson"}) == pro_a
          and c.portal.call(_pro.require_pro_id, {"_id": uid_b, "role": "tradesperson"}) == pro_b,
          "require_pro_id: legacy id and uuid each find their own business")
    check(c.portal.call(_pro.user_uuid, {"_id": f"legacy{PID}"}) == uid_a, "user_uuid by legacy id")
    plan = c.portal.call(explain_forced, "select id from users where id = $1 or legacy_id = $2",
                         *auth.id_or_legacy(uid_a))
    check("Seq Scan" not in plan and "users_pkey" in plan,
          "the lookup can use the primary key (the old id::text form could not)")

    print("\n── 4. streamed data export ──")
    privacy.EXPORT_CHUNK = 3   # every table crosses chunk borders
    login(c, mail_a)
    r = c.get("/api/me/export")
    check(r.status_code == 200 and r.headers.get("content-type") == "application/zip"
          and int(r.headers.get("content-length", 0)) == len(r.content), f"ZIP streamed ({r.status_code})")
    z = zipfile.ZipFile(io.BytesIO(r.content))
    check(z.namelist() == ["daten.json", "LIESMICH.txt"], f"two files ({z.namelist()})")
    got = json.loads(z.read("daten.json"))
    user_a = c.portal.call(auth.load_user, uid_a)
    want = json.loads(json.dumps(c.portal.call(privacy.export, user_a), default=str))
    got.pop("exported_at"), want.pop("exported_at")
    check(got == want, "the streamed file equals the in-memory export")
    d = got["data"]
    check(d["account"]["id"] == uid_a and d["business_profile"]["id"] == pro_a, "account and profile as objects")
    for table, key in (("customers", "customers"), ("jobs", "jobs"), ("invoices", "invoices")):
        n = v(f"select count(*) from {table} where pro_id = $1", pro_a)
        check(len(d[key]) == n, f"{key}: all {n} rows")
    short = []
    for name, sql in privacy.EXPORT_BY_USER + privacy.EXPORT_BY_PRO:
        if name not in d:
            continue
        n = v(f"select count(*) from ({sql}) x", uid_a if (name, sql) in privacy.EXPORT_BY_USER else pro_a)
        have = (1 if d[name] else 0) if name in privacy.EXPORT_SINGLE else len(d[name])
        if have != min(n, 1) if name in privacy.EXPORT_SINGLE else have != n:
            short.append(f"{name} {have}/{n}")
    check(not short and len(d) >= len(privacy.EXPORT_BY_PRO), f"every section has every row ({short or len(d)})")
    n = v("select count(*) from invoice_lines l join invoices i on i.id = l.invoice_id where i.pro_id = $1", pro_a)
    check(len(d["invoice_lines"]) == n and n == 20, f"invoice_lines: all {n}")
    blob = z.read("daten.json").decode()
    check(not any(x in blob for x in data_b["customers"] + data_b["jobs"] + data_b["invoices"])
          and pro_b not in blob and mail_b not in blob, "nothing of B in A's export")
    check("password_hash" not in blob and '"share_token"' not in blob, "secrets redacted")
    readme = z.read("LIESMICH.txt").decode()
    check(f"  jobs: {len(d['jobs'])}" in readme and "  account: 1" in readme, "LIESMICH counts")
    privacy.EXPORT_CHUNK = 500
    r2 = c.get("/api/me/export")
    g2 = json.loads(zipfile.ZipFile(io.BytesIO(r2.content)).read("daten.json"))
    g2.pop("exported_at")
    check(g2 == got, "chunk size does not change the file")
    login(c, mail_b)
    blob_b = zipfile.ZipFile(io.BytesIO(c.get("/api/me/export").content)).read("daten.json").decode()
    check(not any(x in blob_b for x in data_a["customers"] + data_a["jobs"]) and pro_a not in blob_b,
          "nothing of A in B's export")

    # Behind the transaction pooler (statement cache off) the export must
    # leave no named prepared statement on the backend: asyncpg's own
    # con.cursor() did, and a fresh instance on the same backend then failed
    # with "prepared statement __asyncpg_stmt_N__ already exists".
    async def export_without_cache():
        import asyncpg
        old_pool = pg._pool
        tiny = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=1,
                                         statement_cache_size=0, max_cached_statement_lifetime=0)
        pg._pool = tiny
        try:
            privacy.EXPORT_CHUNK = 3
            full = await privacy.export(user_a)
            async with tiny.acquire() as con:
                # Simple-protocol statements only: an extended-protocol one
                # would make asyncpg close its leftover first and hide it.
                await con.execute("drop table if exists w3p_ps; create temp table w3p_ps as "
                                  "select name from pg_prepared_statements")
                left = [r["name"] for r in await con.fetch("select name from w3p_ps")]
                await con.execute("drop table w3p_ps")
            return full, left
        finally:
            pg._pool = old_pool
            privacy.EXPORT_CHUNK = 500
            await tiny.close()

    full, left = c.portal.call(export_without_cache)
    check(len(full["data"]["jobs"]) == len(d["jobs"]) and len(full["data"]["invoice_lines"]) == 20,
          "export with the statement cache off is complete")
    check(left == [], f"no named prepared statement left behind ({left})")

    print("\n── 5. migration 109 ──")
    check(v("select to_regclass('jobs_list_order_idx') is not null"), "jobs_list_order_idx exists")
    plan = c.portal.call(
        explain_forced,
        "select j.* from jobs j where j.pro_id = $1 and j.deleted_at is null "
        "and j.lead_spam_at is null order by case j.urgency when 'emergency' then 0 "
        "when 'urgent' then 1 else 2 end, coalesce(j.scheduled_start, j.created_at) desc "
        "limit 200", pro_a)
    check("jobs_list_order_idx" in plan and "Sort" not in plan,
          "the Aufträge page is read in index order, without a sort")

print()
if fails:
    print(f"{len(fails)} FAILED: " + "; ".join(fails))
    sys.exit(1)
print("ALL OK")
sys.exit(0)
