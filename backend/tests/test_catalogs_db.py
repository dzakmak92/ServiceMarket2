"""Artikelkataloge: import, prices, search, export and erasure (B5-DATANORM).

Runs against a scratch database with migrations through 116:
    DATABASE_URL=postgresql://... python backend/tests/test_catalogs_db.py

All articles are generated sample data; the supplier names are made up.

1. An import runs in batches in order; a repeated batch changes nothing, a
   batch out of order is refused, an interrupted import goes on where it was.
2. Replacing leaves the catalogue in use until the import is finished, then
   switches at once; updating changes, adds, deletes, renumbers.
3. The purchase price: net, article discount, own group discount (wins over
   the file's), list price marked as such; price per 100.
4. Search by number, EAN and words; other businesses see and change nothing.
5. A quote line and a job material keep their price when the catalogue
   changes or is deleted, and the customer's page never shows it.
6. The limits; a business without a plan may delete, not import.
7. Export and erasure.
CATALOG_LOAD=100000 also measures an import of that many articles.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

PID = os.getpid()
os.environ.setdefault("JWT_SECRET", "catalog-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
os.environ.setdefault("ADMIN_EMAILS", f"cat-owner-{PID}@cat-local.example.com")
os.environ["REGISTER_MAX_PER_IP"] = "0"
os.environ.pop("VERCEL", None)
os.environ.pop("TURNSTILE_SITE_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import privacy  # noqa: E402
from services import catalog_rows  # noqa: E402

PW = "Sichergenug!23"
logging.getLogger("httpx").setLevel(logging.WARNING)
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


class As:
    """The shared client signed in as one account for each call."""

    def __init__(self, c, email):
        self.c, self.email = c, email
        self.jar = None

    def __getattr__(self, name):
        def call(*a, **kw):
            self.c.cookies.clear()
            if self.jar is None:
                self.c.post("/api/auth/login", json={"email": self.email, "password": PW})
                self.jar = dict(self.c.cookies)
            for k, v in self.jar.items():
                self.c.cookies.set(k, v)
            return getattr(self.c, name)(*a, **kw)
        return call


def business(c, tag):
    email = f"cat-{tag}-{PID}@cat-local.example.com"
    c.cookies.clear()
    r = c.post("/api/auth/register", json={"email": email, "password": PW, "name": "Inhaber Test",
                                           "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "country": "AT", "address": "Werkgasse 4", "postal_code": "1100", "city": "Wien",
        "contact_person": "Inhaber Test", "company_name": f"Betrieb {tag} {PID}", "lang": "de",
        "trades": ["painting"]})
    assert r.status_code < 400, r.text[:200]
    pro = c.portal.call(pg.fetchval, "select p.id::text from pro_profiles p join users u "
                        "on u.id = p.user_id where u.email = $1", email)
    return As(c, email), pro


def art(i, **kw):
    """One generated sample article."""
    return {"op": "u", "no": f"MU{i:06d}", "n": f"Muster Kupferrohr {i} mm", "ean": f"99{i:011d}",
            "mk": f"T-{i}", "un": "m", "pm": 1, "pu": 1, "lp": 10.0, "dg": "R1", **kw}


def run(P, cat, batches, *, mode="replace", fp="probe-000001", discounts=(), **kw):
    """A whole import; the last answer."""
    r = P.post(f"/api/catalogs/{cat}/imports", json={
        "mode": mode, "fingerprint": fp, "total_batches": len(batches),
        "articles": sum(len(b) for b in batches), "files": [{"name": "MUSTER.001", "size": 1}], **kw})
    assert r.status_code == 201, r.text
    iid = r.json()["id"]
    for i, b in enumerate(batches):
        rb = P.post(f"/api/catalogs/{cat}/imports/{iid}/batches", json={"seq": i, "articles": b})
        assert rb.status_code == 200, rb.text
    return P.post(f"/api/catalogs/{cat}/imports/{iid}/finish", json={"discounts": list(discounts)})


def find(P, q, **kw):
    r = P.get("/api/catalogs/search", params={"q": q, **kw})
    assert r.status_code == 200, r.text
    return r.json()["articles"]


with TestClient(entry.app) as c:
    q = c.portal.call
    A, a_pro = business(c, "a")
    B, b_pro = business(c, "b")

    print("\n── a catalogue and its first import ──")
    check(A.get("/api/catalogs").json()["catalogs"] == [], "empty to begin with")
    r = A.post("/api/catalogs", json={"supplier": " Muster Großhandel ", "markup_pct": 20})
    cat = r.json()["id"]
    check(r.status_code == 201 and r.json()["supplier"] == "Muster Großhandel", "created, name trimmed")
    check(A.post("/api/catalogs", json={"supplier": "   "}).status_code == 422, "no catalogue without a supplier")

    start = {"mode": "replace", "fingerprint": "probe-000001", "total_batches": 3, "articles": 5,
             "files": [{"name": "MUSTER.001", "size": 99}], "price_date": "2027-01-04", "report": {"record_z": 2}}
    r = A.post(f"/api/catalogs/{cat}/imports", json=start)
    imp = r.json()["id"]
    url = f"/api/catalogs/{cat}/imports/{imp}"
    b0 = [art(1), art(2, pu=100, lp=340.0), art(3, np=6.5, lp=None)]
    r = A.post(f"{url}/batches", json={"seq": 0, "articles": b0})
    check(r.status_code == 200 and r.json()["next_seq"] == 1 and r.json()["added"] == 3, f"batch 1 taken ({r.text[:120]})")
    r = A.post(f"{url}/batches", json={"seq": 0, "articles": b0})
    check(r.json()["repeated"] and r.json()["added"] == 3, "sent again: nothing counted twice")
    r = A.post(f"{url}/batches", json={"seq": 2, "articles": []})
    check(r.status_code == 409 and r.json()["next_seq"] == 1, "a batch left out: refused, with the one expected")
    check(A.post(f"{url}/finish", json={}).status_code == 409, "not finished while batches are missing")
    check(find(A, "kupferrohr") == [], "nothing is searched before the import is finished")
    r = A.post(f"/api/catalogs/{cat}/imports", json=start)
    check(r.json()["id"] == imp and r.json()["next_seq"] == 1, "the same files again: goes on at batch 2")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "fingerprint": "other-000001"})
    check(r.status_code == 409 and r.json()["code"] == "import_running", "other files while one is unfinished: 409")
    r = A.get("/api/catalogs").json()["catalogs"][0]
    check(r["running"]["next_seq"] == 1, "the list shows the unfinished import")
    r = A.post(f"{url}/batches", json={"seq": 1, "articles": [
        art(4, f=0.5), art(5, rq=True, lp=None), art(6, dg="R2"), art(7, dg=None),
        {"op": "u", "no": "", "n": "ohne Nummer"}, {"op": "u", "no": "X" * 41, "n": "zu lang"},
        art(8, lp=-1), {"op": "x", "no": "1"}]})
    check(r.json()["added"] == 7 and r.json()["report"] == {"record_z": 2, "refused": 4},
          f"unusable rows are counted, the rest is taken ({r.json()['report']})")
    A.post(f"{url}/batches", json={"seq": 2, "articles": [{"op": "p", "no": "GIBTSNICHT", "pm": 1, "lp": 1}]})
    fin = {"discounts": [{"code": "R1", "label": "Rohre", "factor": 0.7}, {"code": "R2", "factor": 0.8}]}
    r = A.post(f"{url}/finish", json=fin)
    check(r.status_code == 200 and r.json()["status"] == "done" and r.json()["not_found"] == 1, "finished")
    check(A.post(f"{url}/finish", json=fin).status_code == 200, "finishing twice is harmless")
    k = A.get("/api/catalogs").json()
    row = k["catalogs"][0]
    check(row["article_count"] == 7 and row["price_date"] == "2027-01-04" and row["running"] is None
          and row["last_import"]["added"] == 7 and k["used"] == 7, "count, price date and last import")

    print("\n── what an article costs ──")
    by = {a["article_no"]: a for a in find(A, "mu0000")}
    p = {n[-1]: (a["ek"], a["basis"]) for n, a in by.items()}
    check(p["1"] == (7.0, "group"), f"list price less the file's group discount ({p['1']})")
    check(p["2"] == (2.38, "group") and by["MU000002"]["price_unit"] == 100, f"340 per 100, 30 % off: 2.38 each ({p['2']})")
    check(p["3"] == (6.5, "net"), "a net price is taken as it is")
    check(p["4"] == (5.0, "article"), "the article's own discount wins over the group")
    check(p["5"] == (None, "request"), "on request: no price")
    check(p["7"] == (10.0, "list"), "no discount known: the list price, marked as such")
    r = A.put(f"/api/catalogs/{cat}/discounts", json={"items": [{"code": "R1", "own_pct": 40}]})
    d = {x["code"]: x for x in r.json()["discounts"]}
    check(d["R1"] == {"code": "R1", "label": "Rohre", "articles": 5, "file_pct": 30.0, "own_pct": 40.0}
          and d["R2"]["articles"] == 1, f"the discount list ({d})")
    a1 = find(A, "MU000001")[0]
    check((a1["ek"], a1["basis"], a1["discount_pct"]) == (6.0, "own", 40.0), "the business's own discount wins")
    check(a1["markup_pct"] == 20, "with the catalogue's markup beside it")
    check(A.put(f"/api/catalogs/{cat}/discounts", json={"items": [{"code": "R1", "own_pct": 100}]}).status_code == 422,
          "100 % is refused")

    print("\n── search ──")
    check([a["article_no"] for a in find(A, "9900000000003")] == ["MU000003"], "by EAN")
    check([a["article_no"] for a in find(A, "mu000004")] == ["MU000004"], "by number, small letters")
    check(len(find(A, "rohr kupfer")) == 7, "by words in any order")
    check(find(A, "rohr stahl") == [], "every word must be there")
    check([a["article_no"] for a in find(A, "T-6")] == ["MU000006"], "by the maker's number")
    check(find(A, "%%") == [] and find(A, "__") == [] and find(A, "\\\\") == [], "%, _ and \\ are characters, not wildcards")
    check(find(A, "m") == [], "one letter searches nothing")
    check(len(find(A, "kupfer", limit=2)) == 2, "limit")

    print("\n── the other business ──")
    check(B.get("/api/catalogs").json()["catalogs"] == [] and find(B, "kupferrohr") == []
          and find(B, "kupferrohr", catalog_id=cat) == [] and find(B, "9900000000003") == [], "B sees nothing")
    bad = [B.patch(f"/api/catalogs/{cat}", json={"supplier": "Übernommen"}), B.delete(f"/api/catalogs/{cat}"),
           B.get(f"/api/catalogs/{cat}/discounts"),
           B.put(f"/api/catalogs/{cat}/discounts", json={"items": [{"code": "R1", "own_pct": 1}]}),
           B.post(f"/api/catalogs/{cat}/imports", json=start),
           B.post(f"{url}/batches", json={"seq": 0, "articles": [art(9)]}),
           B.post(f"{url}/finish", json={}), B.delete(url)]
    check({r.status_code for r in bad} == {404}, f"B changes nothing ({[r.status_code for r in bad]})")
    b_cat = B.post("/api/catalogs", json={"supplier": "Muster B"}).json()["id"]
    r = B.post(f"/api/catalogs/{b_cat}/imports/{imp}/batches", json={"seq": 0, "articles": [art(9)]})
    check(r.status_code == 404, "nor through a catalogue of its own")
    check(len(find(A, "kupferrohr")) == 7 and find(A, "MU000001")[0]["ek"] == 6.0, "A's data is as it was")
    c.cookies.clear()
    check(c.get("/api/catalogs").status_code == 401, "signed out: 401")

    print("\n── update ──")
    r = run(A, cat, [[art(1, lp=12.0), {"op": "c", "no": "MU000002", "n": "Muster Winkel"},
                      {"op": "p", "no": "MU000003", "pm": 1, "lp": 9.0}, {"op": "d", "no": "MU000004"},
                      {"op": "p", "no": "MU000007", "pm": 2, "np": 4.0}, art(20), {"op": "c", "no": "NEU", "un": "m"},
                      {"op": "d", "no": "WEG"}]], mode="update", fp="update-00001")
    u = r.json()
    check((u["added"], u["changed"], u["removed"], u["not_found"]) == (1, 4, 1, 2), f"counted ({u})")
    check(find(A, "MU000001")[0]["list_price"] == 12.0, "a new price")
    w = find(A, "winkel")
    check(len(w) == 1 and w[0]["unit"] == "m" and w[0]["list_price"] == 340.0 and w[0]["ean"], "a change keeps what it does not name")
    a3 = find(A, "MU000003")[0]
    check((a3["ek"], a3["basis"]) == (5.4, "own"), f"a new list price replaces the old net price ({a3['ek']}, {a3['basis']})")
    a7 = find(A, "MU000007")[0]
    check((a7["ek"], a7["basis"], a7["list_price"]) == (4.0, "net", 10.0), "a net price beside the list price")
    check(find(A, "MU000004") == [] and A.get("/api/catalogs").json()["used"] == 7, "deleted, counted")
    d = {x["code"]: x for x in A.get(f"/api/catalogs/{cat}/discounts").json()["discounts"]}
    check(d["R1"]["file_pct"] == 30.0 and d["R1"]["own_pct"] == 40.0, "discounts stay with an update")
    r = A.post(f"/api/catalogs/{cat}/imports", json={"mode": "update", "fingerprint": "rename-0001",
                                                     "total_batches": 1, "articles": 0})
    ri = r.json()["id"]
    r = A.post(f"/api/catalogs/{cat}/imports/{ri}/batches", json={
        "seq": 0, "articles": [], "renames": [["MU000020", "NEU-20"], ["MU000001", "NEU-20"], ["FEHLT", "Y"]]})
    check((r.json()["changed"], r.json()["not_found"]) == (1, 2), "renumbered; a taken number is not overwritten")
    A.post(f"/api/catalogs/{cat}/imports/{ri}/finish", json={})
    check(len(find(A, "neu20")) == 1 and find(A, "MU000020") == [], "found under the new number, with or without the hyphen")

    print("\n── a quote and a job keep their price ──")
    job = A.post("/api/jobs", json={"title": "Musterauftrag"}).json()["id"]
    x = find(A, "MU000001")[0]
    sell = round(x["ek"] * 1.2, 2)
    r = A.post("/api/quotes", json={"job_id": job, "title": "Musterangebot", "lines": [
        {"kind": "material", "description": x["name"], "qty": 5, "unit": x["unit"], "unit_price": sell,
         "ek_net": x["ek"]}]})
    check(r.status_code < 300, f"quote made ({r.status_code} {r.text[:120]})")
    quote = r.json()
    qid = quote.get("id") or quote["quote"]["id"]
    r = A.post(f"/api/jobs/{job}/materials", json={"name": x["name"], "qty": 5, "unit": "m",
                                                   "planned_cost": x["ek"], "supplier": x["supplier"]})
    check(r.status_code < 300, "job material made")
    was = A.get(f"/api/quotes/{qid}").json()["lines"][0]
    check(float(was["unit_price"]) == 8.64 and float(was["ek_net"]) == 7.2, f"7.20 + 20 % = 8.64 ({was['unit_price']})")
    run(A, cat, [[art(1, lp=99.0), art(2)]], fp="replace-0002", discounts=[{"code": "R1", "factor": 0.9}])
    now = find(A, "MU000001")[0]
    check(now["list_price"] == 99.0 and now["basis"] == "own", "the catalogue has the new price; own discount kept")
    check(A.get("/api/catalogs").json()["used"] == 2 and find(A, "winkel") == [], "replaced as a whole")
    check(q(pg.fetchval, "select count(*) from catalog_articles where catalog_id = $1", cat) == 2, "no old rows left")
    line = A.get(f"/api/quotes/{qid}").json()["lines"][0]
    check(float(line["unit_price"]) == 8.64 and float(line["ek_net"]) == 7.2, "the quote does not change")
    m = A.get(f"/api/jobs/{job}/materials").json()["materials"][0]
    check(float(m["planned_cost"]) == 7.2 and m["supplier"] == "Muster Großhandel", "nor does the job's material")
    sent = A.post(f"/api/quotes/{qid}/send", json={})

    def numbers(v):
        """Every number in the answer, also one written as text. Searching the
        raw text for "7.2" also met timestamps such as 21:13:37.214."""
        if isinstance(v, dict):
            return [n for x in v.values() for n in numbers(x)]
        if isinstance(v, list):
            return [n for x in v for n in numbers(x)]
        try:
            return [] if isinstance(v, bool) else [round(float(v), 4)]
        except (TypeError, ValueError):
            return []

    tok = q(pg.fetchval, "select share_token from jobs where id = $1::uuid", job)
    c.cookies.clear()
    pub = c.get(f"/api/portal/{tok}") if tok else None
    check(sent.status_code < 300 and pub is not None and pub.status_code == 200 and x["name"] in pub.text
          and "ek_net" not in pub.text and 7.2 not in numbers(pub.json()),
          "the customer's page has the line, not its purchase price")
    check(8.64 in numbers(pub.json()), "and the sales price is found by the same search")

    print("\n── an import given up ──")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "fingerprint": "giveup-0001"})
    gi = r.json()["id"]
    A.post(f"/api/catalogs/{cat}/imports/{gi}/batches", json={"seq": 0, "articles": [art(i) for i in range(50)]})
    check(A.get("/api/catalogs").json()["used"] == 2, "an unfinished replacement does not count as in use")
    check(A.delete(f"/api/catalogs/{cat}/imports/{gi}").json()["ok"], "stopped")
    check(q(pg.fetchval, "select count(*) from catalog_articles where catalog_id = $1", cat) == 2
          and find(A, "MU000001")[0]["list_price"] == 99.0, "its rows are gone, the catalogue is as before")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "total_batches": 0, "fingerprint": "empty-00001"})
    r = A.post(f"/api/catalogs/{cat}/imports/{r.json()['id']}/finish", json={})
    check(r.status_code == 409 and r.json()["code"] == "empty" and len(find(A, "kupferrohr")) == 2,
          "files without an article do not empty the catalogue")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "fingerprint": "restart-0001", "restart": True})
    check(r.status_code == 201 and r.json()["next_seq"] == 0, "restart gives the unfinished one up")
    A.delete(f"/api/catalogs/{cat}/imports/{r.json()['id']}")

    print("\n── limits ──")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "articles": catalog_rows.MAX_ARTICLES + 1})
    check(r.status_code == 413 and r.json()["code"] == "too_many_articles" and "250.000" in r.json()["detail"],
          "more than 250,000 articles are refused before anything is sent")
    keep = catalog_rows.MAX_ARTICLES
    catalog_rows.MAX_ARTICLES = 10
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "articles": 1, "fingerprint": "liar-000001"})
    li = r.json()["id"]
    r = A.post(f"/api/catalogs/{cat}/imports/{li}/batches", json={"seq": 0, "articles": [art(i) for i in range(11)]})
    check(r.status_code == 413 and q(pg.fetchval, "select count(*) from catalog_articles where catalog_id = $1", cat) == 2,
          "and while it is sent, whatever the start said")
    catalog_rows.MAX_ARTICLES = keep
    r = A.post(f"/api/catalogs/{cat}/imports/{li}/batches", json={
        "seq": 0, "articles": [art(i) for i in range(catalog_rows.MAX_BATCH + 1)]})
    check(r.status_code == 422, "a batch over the limit: 422")
    A.delete(f"/api/catalogs/{cat}/imports/{li}")
    r = A.post(f"/api/catalogs/{cat}/imports", json={**start, "currency": "CHF"})
    check(r.status_code == 422, "another currency than the euro is refused")
    extra = [B.post("/api/catalogs", json={"supplier": f"Muster {i}"}).status_code for i in range(20)]
    check(extra == [201] * 19 + [409], "20 catalogues per business")

    print("\n── without a plan ──")
    q(pg.execute, "update pro_profiles set trial_ends_at = now() - interval '1 day' where id = $1", b_pro)
    r = B.post(f"/api/catalogs/{b_cat}/imports", json=start)
    check(r.status_code == 402, f"no import ({r.status_code})")
    check(B.delete(f"/api/catalogs/{b_cat}").status_code == 200, "deleting a catalogue works")

    print("\n── row level security ──")
    n = q(pg.fetchval, "select count(*) from pg_class where relname in ('article_catalogs', 'catalog_articles', "
          "'catalog_discounts', 'catalog_imports') and relrowsecurity")
    check(n == 4, "on for all four tables")

    print("\n── export and erasure ──")
    a_uid = q(pg.fetchval, "select user_id::text from pro_profiles where id = $1", a_pro)
    exp = q(privacy.export, {"id": a_uid})["data"]
    check([x["supplier"] for x in exp["article_catalogs"]] == ["Muster Großhandel"]
          and any(float(x["own_pct"] or 0) == 40 for x in exp["catalog_discounts"])
          and exp["catalog_imports"] and "MUSTER.001" in json.dumps(exp["catalog_imports"], default=str),
          "the export has the catalogue, the own discounts and the imports")
    q(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 minute' where id = $1::uuid", a_uid)
    out = q(privacy.purge_due)
    left = [q(pg.fetchval, f"select count(*) from {t} where pro_id = $1", a_pro)
            for t in ("article_catalogs", "catalog_articles", "catalog_discounts", "catalog_imports")]
    check(a_uid in out.get("user_ids", []) and left == [0, 0, 0, 0], f"erased with the account ({left})")
    left_b = q(pg.fetchval, "select count(*) from article_catalogs where pro_id = $1", b_pro)
    check(left_b == 19, "the other business keeps its own")

    load = int(os.environ.get("CATALOG_LOAD") or 0)
    if load:
        print(f"\n── measuring {load} generated articles ──")
        C, c_pro = business(c, "load")
        L = C.post("/api/catalogs", json={"supplier": "Muster Last"}).json()["id"]
        words = ("Kupferrohr", "Winkel", "Muffe", "Schraube", "Kabel", "Dose", "Schalter", "Dübel", "Ventil", "Farbe")

        def big(i, v):
            return art(i, n=f"Muster {words[i % 10]} {words[(i // 10) % 10]} {i % 97} mm Ausführung {i % 13}",
                       lp=round((i % 5000) / 7 + v, 2), dg=f"G{i % 200}",
                       lt="Generierter Langtext eines Musterartikels, Zeile eins.\nZeile zwei." if i % 4 == 0 else None)

        for step, v, mode in (("first import", 1, "replace"), ("replace", 2, "replace"), ("update of all prices", 3, "update")):
            parts = [[big(i, v) for i in range(s, min(s + 2000, load))] for s in range(0, load, 2000)]
            t0 = time.perf_counter()
            r = run(C, L, parts, mode=mode, fp=f"load-{v:06d}")
            print(f"       {step}: {time.perf_counter() - t0:.1f} s in {len(parts)} batches, largest "
                  f"{max(len(json.dumps(p)) for p in parts) / 1e6:.2f} MB")
            check(r.status_code == 200, f"{step} finished")
        for term in ("MU04711", "9900000004711", "kupferrohr 42 mm", "ventil", "gibtesnicht", "mm"):
            t0 = time.perf_counter()
            n = len(find(C, term))
            print(f"       search {term!r}: {n} hits, {(time.perf_counter() - t0) * 1000:.0f} ms")
        t0 = time.perf_counter()
        C.get(f"/api/catalogs/{L}/discounts")
        print(f"       discount groups: {(time.perf_counter() - t0) * 1000:.0f} ms")
        t0 = time.perf_counter()
        check(C.delete(f"/api/catalogs/{L}").status_code == 200, "deleted")
        print(f"       delete: {time.perf_counter() - t0:.1f} s")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
sys.exit(1 if fails else 0)
