"""BMD and RZL exports (migration 115), end to end against a scratch database:

    DATABASE_URL=postgresql://... python backend/tests/test_fibu_at_db.py

1. Settings: Austria only, checked, and a missing entry is named in a 422
   that leaves no customer number behind.
2. The amounts of the files equal the USt-VA, the DATEV export and the
   accountant ZIP's journals to the cent: mixed rates with a document
   discount, a Storno, § 19 construction work, an Abschlag with its
   Schlussrechnung, payments, expenses with and without input tax. In BMD's
   two layouts and in RZL, whole year and quarter, and in a locked period.
3. Customer numbers: stable, unique under concurrent downloads, renumbered
   only on request, refused when the range is full.
4. The files are in the ZIP and behind the accountant link.
5. Cross-tenant: nobody sees or numbers another business's customers.
6. A Kleinunternehmer: expenses gross, a code the adviser has to give.
7. Data export and erasure cover both tables; RLS is on.

Without DATABASE_URL it skips. Prints ALL OK, exits 1 on any failure.
"""
from __future__ import annotations

import asyncio
import csv
import importlib.util
import io
import os
import sys
import zipfile
from datetime import timedelta
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

os.environ.setdefault("JWT_SECRET", "fibu-local-only-not-a-secret")
os.environ.setdefault("REGISTRATION_MODE", "open")
for k in ("VERCEL", "TURNSTILE_SITE_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    os.environ.pop(k, None)

from fastapi.testclient import TestClient  # noqa: E402

spec = importlib.util.spec_from_file_location("vercel_entry", ROOT.parent / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)

from db import pg  # noqa: E402
from repositories import fibu_at as fibu  # noqa: E402
from repositories import privacy  # noqa: E402
from services import fibu_at, local_time  # noqa: E402

TAG = os.getpid()
MIGRATION = (ROOT / "db" / "migrations" / "115_fibu_at_exports.sql").read_text()
PW = "Sichergenug!23"
IBAN = "AT611904300234573201"
TODAY = local_time.today("AT")
YEAR = TODAY.year
QUARTER = (TODAY.month - 1) // 3 + 1
KINDS = ("customers", "invoices", "payments", "expenses")
fails: list[str] = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def step(title):
    print(f"\n── {title} ──")


def detail(r):
    try:
        return r.json().get("detail")
    except Exception:  # noqa: BLE001
        return r.text[:200]


def new_pro(c, name, country="AT", vat_id="ATU12345678"):
    c.cookies.clear()
    email = f"{name.lower()}-{TAG}@fibu-local.example.com"
    r = c.post("/api/auth/register", json={
        "email": email, "password": PW, "name": f"{name} Buch",
        "accepted_terms": True, "accepted_privacy": True})
    assert r.status_code < 400, r.text[:200]
    c.post("/api/auth/login", json={"email": email, "password": PW})
    r = c.post("/api/auth/onboarding", json={
        "trades": ["painting"], "country": country, "name": name, "surname": "Buch",
        "phone": "+43 660 1234567", "address": "Werkgasse 4", "postal_code": "1100",
        "city": "Wien", "contact_person": f"{name} Buch", "company_name": f"{name} e.U.",
        "lang": "de"})
    assert r.status_code < 400, r.text[:200]
    r = c.patch("/api/profile/pro", json={"vat_id": vat_id, "bank_iban": IBAN})
    assert r.status_code < 400, r.text[:200]
    cust = c.post("/api/customers", json={
        "name": f"Kundin {name}", "type": "private", "email": "kundin@fibu-local.example.com",
        "address": "Teststraße 1", "postal_code": "1010", "city": "Wien",
        "country": "AT"}).json()["customer"]
    pro_id = c.portal.call(pg.fetchval, "select p.id::text from pro_profiles p join users u "
                           "on u.id = p.user_id where u.email = $1", email)
    return {"email": email, "customer": cust, "pro_id": pro_id, "name": f"{name} Buch"}


def login(c, who):
    c.cookies.clear()
    r = c.post("/api/auth/login", json={"email": who["email"], "password": PW})
    assert r.status_code < 400, r.text[:200]


def sql(c, q, *args):
    return c.portal.call(pg.fetch, q, *args)


def line(price, treatment=None, qty=1):
    out = {"kind": "labor", "description": "Arbeit", "qty": qty, "unit": "h", "unit_price": price}
    return {**out, "tax_treatment": treatment} if treatment else out


def issue(c, cust, lines, *, discount=None, **kw):
    r = c.post("/api/invoices", json={"customer_id": cust["id"], "lines": lines, **kw})
    assert r.status_code == 201, r.text[:300]
    inv = r.json()["id"]
    if discount:
        c.portal.call(pg.execute, "update invoices set discount_pct = $2 where id = $1", inv, discount)
    r = c.post(f"/api/invoices/{inv}/issue", json={"service_date_start": TODAY.isoformat()})
    assert r.status_code == 200, r.text[:300]
    return r.json()


def num(s):
    return D((s or "0").replace(",", "."))


def fetch(c, kind, **q):
    return c.get(f"/api/tax/exports/fibu/{kind}.csv", params={"year": YEAR, **q})


def rows(data):
    """The BMD file as dicts."""
    return list(csv.DictReader(io.StringIO(data.decode("cp1252")), delimiter=";",
                               quoting=csv.QUOTE_NONE))


def rzl_rows(data):
    return [x.split(";") for x in data.decode("cp1252").split("\r\n") if x]


def total(rs, key):
    return sum((num(r[key]) for r in rs), D(0))


BASE = {"system": "bmd", "layout": "ntcs", "customer_start": "20000", "collective": "",
        "bank": "2800", "cash": "2700",
        "revenue": {"standard": "4000", "reduced": "4010", "reverse_charge_13b": "4050"},
        "expense": {"Material": "5000", "Bewirtung": "7690"}}

with TestClient(entry.app) as c:
    A, B = new_pro(c, "Anna"), new_pro(c, "Bert")
    G = new_pro(c, "Gerd", "DE", "DE123456789")

    step("1. settings")
    r = c.get("/api/tax/fibu-settings")
    check(r.status_code == 409 and "Österreich" in detail(r), f"Germany: 409 ({r.status_code})")
    check(fetch(c, "invoices").status_code == 409, "and no file")
    c.cookies.clear()
    check(c.get("/api/tax/fibu-settings").status_code == 401
          and fetch(c, "invoices").status_code == 401, "signed out: 401")
    login(c, A)
    c.portal.call(pg.execute, MIGRATION)
    check(True, "the migration runs a second time")
    r = c.get("/api/tax/fibu-settings").json()
    check(r["saved"] is False and r["treatments"] == [] and r["settings"]["layout"] == "ntcs",
          "an empty year asks for nothing")

    bau = c.post("/api/customers", json={
        "name": "Bau Süd", "type": "business", "company_name": "=Bau; Süd GmbH", "is_bauleister": True,
        "vat_id": "ATU12345675", "address": "Weg 2", "postal_code": "8010", "city": "Graz",
        "country": "AT"}).json()["customer"]
    i1 = issue(c, A["customer"], [line(333.33), line(19.99, "reduced", 3), line(7.77)], discount=7)
    i2 = issue(c, A["customer"], [line(100)])
    r = c.post(f"/api/invoices/{i2['id']}/storno", json={"reason": "Test"})
    check(r.status_code == 201, "Storno")
    issue(c, bau, [line(2500, "reverse_charge_13b")])
    job = c.post("/api/jobs", json={"customer_id": bau["id"], "title": "Halle"}).json()
    issue(c, bau, [line(300.55)], type="abschlag", job_id=job["id"])
    issue(c, bau, [line(1000.10)], type="schluss", job_id=job["id"])
    for amount, method in ((150, "transfer"), (50.55, "cash")):
        r = c.post(f"/api/invoices/{i1['id']}/payments",
                   json={"amount": amount, "paid_on": TODAY.isoformat(), "method": method})
        check(r.status_code == 201, f"payment {method} ({r.status_code} {detail(r)})")
    for e in ({"gross_amount": 119.99, "vendor": "Baumarkt", "category": "Material"},
              {"gross_amount": 33.33, "vendor": "Wirt; @Eck", "category": "Bewirtung",
               "vat_rate": 10, "vat_deductible": False, "payment_method": "cash"}):
        r = c.post("/api/tax/expenses", json={"expense_date": TODAY.isoformat(), **e})
        check(r.status_code == 201, "expense")

    r = c.get("/api/tax/fibu-settings").json()
    check([t["key"] for t in r["treatments"]] == ["standard", "reduced", "reverse_charge_13b"]
          and [t["bmd_default"] for t in r["treatments"]] == ["3", "3", "17"]
          and r["categories"] == ["Material", "Bewirtung"]
          and r["needs"] == {"collective": False, "cash": True, "bank": True},
          "the form asks for what the year books")
    r = fetch(c, "invoices")
    check(r.status_code == 422 and "Erlöskonto für" in detail(r) and "10 %" in detail(r)
          and "20 %" in detail(r), f"missing accounts are all named ({detail(r)})")
    check(not sql(c, "select 1 from fibu_customer_accounts"), "a refused export numbers nobody")
    r = c.put("/api/tax/fibu-settings", json={**BASE, "revenue": {"standard": "4000", "reduced": "4000"}})
    check(r.status_code == 400 and "eigenes" in detail(r), "one account for two rates is refused")
    check(c.put("/api/tax/fibu-settings", json={**BASE, "system": "sap"}).status_code == 422,
          "an unknown system is refused")
    r = c.put("/api/tax/fibu-settings", json=BASE)
    check(r.status_code == 200 and c.get("/api/tax/fibu-settings").json()["saved"], "saved")

    step("2. the same cents as the other exports")
    ust = c.get(f"/api/tax/ust-va?year={YEAR}").json()
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/tax/exports/accountant.zip?year={YEAR}").content))

    def journal(name):
        return list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig")), delimiter=";"))

    rates_csv, pay_csv, exp_csv = (journal(n) for n in (
        "rechnungen_steuersaetze.csv", "zahlungen.csv", "ausgaben.csv"))
    JN, JV = "Netto", "USt"
    net_all, vat_all = total(rates_csv, JN), total(rates_csv, JV)
    check(net_all == D(str(ust["output_net"])) and vat_all == D(str(ust["output_vat"])),
          f"the ZIP's journal is the USt-VA ({net_all} + {vat_all})")
    # DATEV books on revenue accounts of its own.
    c.put("/api/tax/datev-settings", json={"accounts": {
        "AT:standard": "4000", "AT:reduced": "4010", "AT:reverse_charge_13b": "4050"}})
    datev = list(csv.reader(io.StringIO(
        c.get(f"/api/tax/exports/datev.csv?year={YEAR}").content.decode("cp1252")), delimiter=";"))[2:]
    datev_by = {}
    for x in datev:
        datev_by[x[7]] = datev_by.get(x[7], D(0)) + num(x[0]) * (1 if x[1] == "S" else -1)

    for layout, konto, vat_rate in (("ntcs", "gkonto", "prozent"), ("pr08", "gkto", "mwst")):
        c.put("/api/tax/fibu-settings", json={**BASE, "layout": layout})
        inv = rows(fetch(c, "invoices").content)
        check(total(inv, "betrag") == net_all + vat_all and -total(inv, "steuer") == vat_all,
              f"{layout}: gross and VAT equal the USt-VA ({total(inv, 'betrag')})")
        got = {}
        for x in inv:
            got[x[konto]] = got.get(x[konto], D(0)) + num(x["betrag"])
        check({k: v for k, v in got.items() if v} == {k: v for k, v in datev_by.items() if v},
              f"{layout}: gross per revenue account equals DATEV ({got})")
        check(all(num(x["steuer"]) == 0 or abs(
            num(x["betrag"]) + num(x["steuer"]) + num(x["steuer"]) * 100 / num(x[vat_rate])) <= D("0.13")
            for x in inv), f"{layout}: VAT fits its percentage")
        pay = rows(fetch(c, "payments").content)
        check(-total(pay, "betrag") == D("200.55") and {x[konto] for x in pay} == {"2800", "2700"},
              f"{layout}: payments, bank and cash")
        ex = rows(fetch(c, "expenses").content)
        check(total(ex, "steuer") == D(str(ust["input_vat"]))
              and total(ex, "betrag") + total(ex, "steuer") == D("153.32"),
              f"{layout}: expenses add up to the receipts, tax to the input VAT")
    check(sum(1 for x in pay_csv) == 2 and sum(1 for x in exp_csv) == 2, "as many as in the ZIP")
    check(all(x["kost"] == x["belegnr"] for x in pay), "PR08 payments name their invoice")

    c.put("/api/tax/fibu-settings", json={**BASE, "system": "rzl"})
    r = fetch(c, "invoices")
    check(r.headers["content-disposition"].endswith(f'"RZL_Ausgangsrechnungen_{YEAR}.csv"'),
          "named after system, content and period")
    raw_rz = r.content
    rz = rzl_rows(raw_rz)
    check({len(x) for x in rz} == {32}, "RZL: 32 fields")
    debit = sum((num(x[6]) for x in rz), D(0))
    credit, tax = (sum((num(x[i]) for x in rz), D(0)) for i in (7, 8))
    check(debit == credit + tax == net_all + vat_all and tax == vat_all,
          f"RZL: debit = credit + VAT = USt-VA ({debit})")
    q = rzl_rows(fetch(c, "invoices", quarter=QUARTER).content)
    other = fetch(c, "invoices", quarter=QUARTER % 4 + 1)
    check(q == rz and other.status_code == 200 and other.content == b"",
          "the quarter has them, another quarter is an empty file")
    rx = rzl_rows(fetch(c, "expenses").content)
    check(sum((num(x[6]) for x in rx), D(0)) + sum((num(x[8]) for x in rx), D(0))
          == sum((num(x[7]) for x in rx), D(0)) == D("153.32"), "RZL: expenses balance")
    c.portal.call(pg.execute, "update customers set vat_id = null where id = $1", bau["id"])
    r = fetch(c, "invoices")
    check(r.content == raw_rz, "a UID removed from the customer is read from the invoice")
    c.portal.call(pg.execute, "update customers set vat_id = 'ATU12345675' where id = $1", bau["id"])

    c.portal.call(pg.execute,
                  "insert into books_period_locks (pro_id, period_kind, period_start, period_end) "
                  "values ($1, 'month', $2, $3)", A["pro_id"], TODAY.replace(day=1),
                  (TODAY.replace(day=1) + timedelta(days=32)).replace(day=1))
    check(all(fetch(c, k).status_code == 200 for k in KINDS), "a locked period can be exported")
    c.portal.call(pg.execute, "update books_period_locks set unlocked_at = now(), "
                  "unlock_reason = 'Test' where pro_id = $1", A["pro_id"])

    step("3. customer numbers")
    c.put("/api/tax/fibu-settings", json=BASE)
    people = rows(fetch(c, "customers").content)
    mine = {x["Konto"]: x for x in people}
    check(sorted(mine) == ["20000", "20001"] and mine["20000"]["Name"] == "Kundin Anna"
          and mine["20001"]["Name"] == "Bau, Süd GmbH" and mine["20001"]["UID-Nummer"] == "ATU12345675",
          f"both customers, once each, text made safe ({mine})")
    check(rows(fetch(c, "customers").content) == people, "the numbers stay")
    c.put("/api/tax/fibu-settings", json={**BASE, "customer_start": "23000"})
    check(rows(fetch(c, "customers").content) == people, "also when the range changes")
    c.put("/api/tax/fibu-settings", json={**BASE, "customer_start": "23000", "renumber": True})
    check([x["Konto"] for x in rows(fetch(c, "customers").content)] == ["23000", "23001"],
          "new numbers on request")
    r = c.put("/api/tax/fibu-settings", json={**BASE, "customer_start": "23100", "collective": "23001"})
    check(r.status_code == 400 and "vergeben" in detail(r), "a customer's number is no collective account")

    ids = [str(x["id"]) for x in sql(
        c, "insert into customers (pro_id, name) select $1, 'Neu ' || g from generate_series(1, 12) g "
           "returning id", A["pro_id"])]
    s23 = fibu_at.normalise({**BASE, "customer_start": "23000"})

    async def at_once():
        return await asyncio.gather(*(fibu.customer_accounts(A["pro_id"], ids[i % 4:], s23)
                                      for i in range(8)))

    got = c.portal.call(at_once)
    merged = {k: {g[k] for g in got if k in g} for k in ids}
    check(all(len(v) == 1 for v in merged.values()) and len({min(v) for v in merged.values()}) == 12,
          "eight downloads at once: one number each, none twice")
    try:
        c.portal.call(fibu.customer_accounts, A["pro_id"], ids + [str(x["id"]) for x in sql(
            c, "insert into customers (pro_id, name) values ($1, 'Voll') returning id", A["pro_id"])],
            fibu_at.normalise({**BASE, "customer_start": "9"}))
        c.portal.call(fibu.customer_accounts, A["pro_id"], [str(x["id"]) for x in sql(
            c, "insert into customers (pro_id, name) values ($1, 'Voll') returning id", A["pro_id"])],
            fibu_at.normalise({**BASE, "customer_start": "9"}))
        check(False, "a full range is refused")
    except fibu.RangeFull as exc:
        check("voll" in str(exc), "a full range is refused")

    step("3b. receipt numbers")
    c.put("/api/tax/fibu-settings", json=BASE)
    first = {x["text"]: x["belegnr"] for x in rows(fetch(c, "expenses").content)}
    r = c.post("/api/tax/expenses", json={"expense_date": f"{YEAR}-01-01", "gross_amount": 12, "vendor": "Nachtrag",
                                          "category": "Material"})
    later = {x["text"]: x["belegnr"] for x in rows(fetch(c, "expenses").content)}
    check(len(first) == 2 and {k: later[k] for k in first} == first and len(set(later.values())) == 3,
          f"a receipt entered late moves nobody else's number ({first} {later})")
    c.portal.call(pg.execute, "delete from expenses where vendor = 'Nachtrag'")
    c.post("/api/tax/expenses", json={"expense_date": f"{YEAR}-01-01", "gross_amount": 13, "vendor": "Ersatz",
                                      "category": "Material"})
    again = {x["text"]: x["belegnr"] for x in rows(fetch(c, "expenses").content)}
    check(len(set(again.values()) | set(later.values())) == 4, "a deleted receipt's number is not given out again")
    check(all(x["belegnr"] in again.values() for x in rows(fetch(c, "expenses", quarter=QUARTER).content)),
          "the quarter's file has the numbers of the year's")
    c.portal.call(pg.execute, "delete from expenses where vendor = 'Ersatz'")

    step("4. ZIP and accountant link")
    raw = c.get(f"/api/tax/exports/accountant.zip?year={YEAR}&quarter={QUARTER}").content
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = [n for n in z.namelist() if n.startswith("import/")]
    check(names == [f"import/BMD_{x}_{YEAR}-Q{QUARTER}.csv" for x in
                    ("Personenkonten", "Ausgangsrechnungen", "Zahlungen", "Ausgaben")], f"{names}")
    check(total(rows(z.read(names[1])), "betrag") == net_all + vat_all, "same amounts in the ZIP")
    check("Vor dem ersten Import mit der Steuerberatung testen" in z.read("LIESMICH.txt").decode(),
          "LIESMICH says to test first")
    c.put("/api/tax/fibu-settings", json={**BASE, "cash": ""})
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/tax/exports/accountant.zip?year={YEAR}").content))
    check(len([n for n in z.namelist() if n.startswith("import/")]) == 2
          and "Kassakonto" in z.read("LIESMICH.txt").decode(),
          "what cannot be built is left out and explained")
    c.put("/api/tax/fibu-settings", json=BASE)
    token = c.post(f"/api/tax/accountant-share?year={YEAR}").json()["accountant_token"]
    c.cookies.clear()
    view = c.get(f"/api/tax/public/accountant/{token}").json()
    links = [d for d in view["downloads"] if d.get("test_first")]
    check([d["label"] for d in links] == ["BMD Personenkonten", "BMD Ausgangsrechnungen",
                                          "BMD Zahlungen", "BMD Ausgaben"], "four links on the page")
    check("Kundin Anna" not in str(view), "the page itself names no customer")
    got = [c.get(d["href"]) for d in links]
    check(all(r.status_code == 200 for r in got)
          and total(rows(got[1].content), "betrag") == net_all + vat_all, "and they download")
    check(c.get(links[1]["href"] + f"?year={YEAR - 1}").status_code == 404, "only the link's year")
    check(c.get(f"/api/tax/public/accountant/{token}/fibu-x.csv").status_code == 404, "no other kind")

    step("5. cross-tenant")
    login(c, B)
    check(c.get("/api/tax/fibu-settings").json()["saved"] is False, "B has no settings of A's")
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/tax/exports/accountant.zip?year={YEAR}").content))
    check(not [n for n in z.namelist() if n.startswith("import/")], "without settings the ZIP is as before")
    issue(c, B["customer"], [line(10)])
    c.put("/api/tax/fibu-settings", json=BASE)
    text = "".join(fetch(c, k).content.decode("cp1252") for k in KINDS)
    check("Anna" not in text and "Bau" not in text and "Kundin Bert" in text
          and len(rows(fetch(c, "invoices").content)) == 1, "B's files hold only B's records")
    check(c.portal.call(fibu.customer_accounts, B["pro_id"], [bau["id"]], s23) == {},
          "B cannot number A's customer")
    try:
        c.portal.call(pg.execute, "insert into fibu_customer_accounts values ($1, $2, 777)",
                      B["pro_id"], bau["id"])
        check(False, "the database refuses it too")
    except Exception as exc:  # noqa: BLE001
        check(getattr(exc, "sqlstate", "") == "23503", "the database refuses it too")
    check(sql(c, "select settings ->> 'cash' as k from fibu_settings where pro_id = $1",
              A["pro_id"])[0]["k"] == "2700", "A's settings untouched")

    step("6. Kleinunternehmer")
    K = new_pro(c, "Klara")
    c.patch("/api/profile/pro", json={"is_kleinunternehmer": True})
    issue(c, K["customer"], [line(100)])
    c.post("/api/tax/expenses", json={"expense_date": TODAY.isoformat(), "gross_amount": 120,
                                      "vendor": "Baumarkt", "category": "Material"})
    own = {**BASE, "revenue": {"kleinunternehmer": "4090"}}
    c.put("/api/tax/fibu-settings", json=own)
    r = fetch(c, "invoices")
    check(r.status_code == 422 and "BMD-Steuercode" in detail(r), "BMD documents no code: it is asked for")
    c.put("/api/tax/fibu-settings", json={**own, "bmd_codes": {"kleinunternehmer": "0"}})
    x, = rows(fetch(c, "invoices").content)
    check((x["betrag"], x["steuer"], x["prozent"], x["steuercode"]) == ("100,00", "0,00", "0", "0"),
          "booked without VAT")
    x, = rows(fetch(c, "expenses").content)
    check((x["betrag"], x["steuer"]) == ("120,00", "0,00"), "expense booked gross")
    c.put("/api/tax/fibu-settings", json={**own, "system": "rzl"})
    check(rzl_rows(fetch(c, "invoices").content)[0][16:19] == ["1", "2", "22"], "RZL: Sondercode 22")

    step("7. data export, erasure, access")
    uid = sql(c, "select user_id::text as u from pro_profiles where id = $1", B["pro_id"])[0]["u"]
    data = c.portal.call(privacy.export, {"id": uid})["data"]
    check(len(data["fibu_settings"]) == 1 and [str(x["customer_id"]) for x in
          data["fibu_customer_accounts"]] == [B["customer"]["id"]], "the data export has B's rows only")
    loose = sql(c, "insert into customers (pro_id, name) values ($1, 'Ohne Rechnung') returning id::text as id",
                B["pro_id"])[0]["id"]
    c.portal.call(fibu.customer_accounts, B["pro_id"], [loose], s23)
    c.portal.call(pg.execute, "update users set deletion_scheduled_for = now() - interval '1 minute' "
                  "where id = $1::uuid", uid)
    check(uid in c.portal.call(privacy.purge_due).get("user_ids", []), "B is erased")
    check(not sql(c, "select 1 from fibu_settings where pro_id = $1", B["pro_id"])
          and [str(x["customer_id"]) for x in sql(
              c, "select customer_id from fibu_customer_accounts where pro_id = $1", B["pro_id"])]
          == [B["customer"]["id"]], "settings gone; a number stays only with an invoiced customer")
    check(len(sql(c, "select 1 from fibu_settings where pro_id = $1", A["pro_id"])) == 1, "A's stay")
    check(all(x["relrowsecurity"] for x in sql(
        c, "select relrowsecurity from pg_class where relname in ('fibu_settings', "
           "'fibu_customer_accounts')")), "RLS is on")

print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILURE(S)"))
sys.exit(1 if fails else 0)
