"""Prospector objections hold on every path (pain points: Major #31, #32;
pro-01 twins on erasure, pro-02 phone formats, pro-03 /remove by number).

Needs a running API on a database with migrations up to 075 and an admin:

    SM_API_URL=http://127.0.0.1:8125 SM_ADMIN=admin@x:pw \
        python backend/tests/test_prospector_block.py

It creates prospects named "TESTBLOCK …" with made-up .example identifiers
and erases them again at the end.
"""
import os
import sys
import uuid

import requests

API = os.environ.get("SM_API_URL", "").rstrip("/")
if not API:
    print("SM_API_URL not set – skipped")
    sys.exit(0)
ADMIN = os.environ.get("SM_ADMIN", "admin@sm-test.at:AdminTest123!").split(":", 1)

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


s = requests.Session()
r = s.post(f"{API}/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
r.raise_for_status()
s.headers["Authorization"] = "Bearer " + s.cookies.get("access_token")
P = f"{API}/api/prospector"
tag = uuid.uuid4().hex[:8]
made = []


def add(name, **kw):
    r = s.post(P, json={"name": f"TESTBLOCK {name} {tag}", "category_key": "maler", "country": "AT", **kw})
    if r.status_code == 200:
        made.append(r.json()["id"])
    return r


def get(pid):
    return s.get(f"{P}/{pid}").json()["prospect"]


print("── a block-list entry wins on every write ──")
dom = f"blocked-{tag}.example"
check(s.post(f"{P}/suppressions", json={"kind": "domain", "value": dom, "reason": "TESTBLOCK"}).ok,
      "domain added to the block list")
r = add("ManualAdd", website=f"https://www.{dom}/")
check(r.ok and get(r.json()["id"])["do_not_contact"], "manual add with a blocked domain comes in blocked")
r = add("PatchLater")
pid = r.json()["id"]
check(not get(pid)["do_not_contact"], "clean prospect is contactable")
s.patch(f"{P}/{pid}", json={"email": f"office@{dom}"})
p = get(pid)
check(p["do_not_contact"] and p["status"] == "do_not_contact", "PATCH to a blocked e-mail domain blocks it")
check(s.post(f"{P}/{pid}/build").status_code == 409, "no website build for a blocked business")
check(s.post(f"{P}/{pid}/demos", json={"title": "x", "html": "<html><body>demo page</body></html>"}).status_code == 409,
      "no demo upload for a blocked business")
check(s.post(f"{P}/{pid}/activities", json={"kind": "letter", "art14_notice": True}).status_code == 409,
      "no letter logged to a blocked business")
r = s.post(f"{P}/check-websites", params={"q": tag})
check(r.ok, "website check runs")

print("\n── objections write block-list rows, bulk included ──")
ids = [add(f"Bulk{i}", phone=f"+43 1 {tag[:4]} 77{i}").json()["id"] for i in range(2)]
r = s.post(f"{P}/bulk", json={"ids": ids, "status": "do_not_contact"})
check(r.ok and r.json()["updated"] == 2, "bulk objection blocks both")
sup = s.get(f"{P}/suppressions", params={"q": tag[:4]}).json()["rows"]
check(len([x for x in sup if x["kind"] == "phone"]) >= 2, "bulk objection wrote phone suppressions")
r = s.post(f"{P}/bulk", json={"ids": ids, "status": "contacted"})
check(r.ok and r.json()["updated"] == 0 and r.json()["skipped_blocked"] == 2,
      "bulk status change leaves objectors blocked")
check(get(ids[0])["status"] == "do_not_contact", "status stays do_not_contact")

pid2 = add("ActivityObjection", email=f"chef-{tag}@firma-{tag}.example").json()["id"]
s.post(f"{P}/{pid2}/activities", json={"kind": "objection", "body": "asked us to stop"})
p = get(pid2)
check(p["do_not_contact"] and p["status"] == "do_not_contact", "objection via the log blocks (no limbo)")
csv = s.get(f"{P}/export.csv", params={"q": tag, "include_dnc": "true"}).text
check("ActivityObjection" not in csv and "Bulk0" not in csv, "export never contains objectors")
d = s.get(f"{P}/{pid2}").json()
obj = [a for a in d["activities"] if a["kind"] == "objection"]
check(obj and s.delete(f"{P}/{pid2}/activities/{obj[0]['id']}").status_code == 409,
      "objection record cannot be deleted")

print("\n── lifting is deliberate and complete ──")
r = s.patch(f"{P}/{pid2}", json={"status": "contacted"})
check(r.status_code == 409, "stage change on an objector without lifting is refused")
r = s.patch(f"{P}/{pid2}", json={"do_not_contact": False})
p = get(pid2)
check(r.ok and not p["do_not_contact"] and p["status"] == "not_interested", "lift clears both flags")
sup = s.get(f"{P}/suppressions", params={"q": f"firma-{tag}"}).json()["rows"]
check(not sup, "lift removed this business's block-list rows")

print("\n── Art. 14 on first contact ──")
pid3 = add("Art14", city="Wien").json()["id"]
r = s.post(f"{P}/{pid3}/activities", json={"kind": "letter"})
check(r.status_code == 409, "first letter without the Art. 14 notice is refused")
r = s.post(f"{P}/{pid3}/activities", json={"kind": "letter", "art14_notice": True})
check(r.ok and get(pid3)["art14_notified_at"], "with the notice it is logged and dated")
check(s.post(f"{P}/{pid3}/activities", json={"kind": "letter"}).ok, "later letters need no new tick")

print("\n── export and erasure ──")
r = s.get(f"{P}/{pid3}/export")
check(r.ok and r.json()["prospect"]["name"].startswith("TESTBLOCK Art14") and r.json()["activities"],
      "per-prospect export has the row and its log")
pid4 = add("Erase", website=f"https://erase-{tag}.example", phone=f"+43 664 {tag[:3]} 1").json()["id"]
r = s.request("DELETE", f"{P}/{pid4}", json={"reason": "Art. 17 request by e-mail"})
check(r.ok, "erasure succeeds")
check(s.get(f"{P}/{pid4}").status_code == 404, "row is gone")
r = add("EraseAgain", website=f"https://erase-{tag}.example")
check(r.status_code == 409, "an erased business cannot be added again")
sup = s.get(f"{P}/suppressions", params={"q": f"erase-{tag}"}).json()["rows"]
check(not sup, "the block list keeps no plaintext of an erased business")
made.remove(pid4)

print("\n── a /remove request blocks the address, not the domain ──")
own = f"chef@remove-{tag}.example"
pa = add("RemoveSame", email=own).json()["id"]
pb = add("RemoveColleague", email=f"office@remove-{tag}.example").json()["id"]
r = requests.post(f"{API}/api/privacy/removal-request", json={"email": own, "business_name": "TESTBLOCK"})
check(r.status_code == 201, "removal request accepted")
check(get(pa)["do_not_contact"], "the prospect with that exact address is blocked")
check(not get(pb)["do_not_contact"], "another address at the same domain is not")
sup = s.get(f"{P}/suppressions", params={"q": f"remove-{tag}"}).json()["rows"]
check([x["kind"] for x in sup] == ["email"], "only the address went on the block list")
db = os.environ.get("SM_DATABASE_URL")
if db:
    # The mailed link proves control of the mailbox; plant a token the way
    # repositories/privacy.domain_confirmation stores it and follow it.
    import asyncio, datetime, hashlib, json as _json
    import asyncpg

    async def plant(token, email, domain):
        c = await asyncpg.connect(db, statement_cache_size=0)
        until = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).isoformat()
        await c.execute("insert into platform_settings (key, value) values ($1, $2::jsonb)",
                        "removal_confirm:" + hashlib.sha256(token.encode()).hexdigest(),
                        _json.dumps({"email": email, "domain": domain, "request_id": "t", "until": until}))
        try:
            await asyncio.wait_for(c.close(), 3)
        except Exception:
            pass
    tok = uuid.uuid4().hex
    asyncio.run(plant(tok, own, f"remove-{tag}.example"))
    check(requests.get(f"{API}/api/privacy/removal-confirm/{tok}").ok, "confirmation page shows a button")
    check(requests.post(f"{API}/api/privacy/removal-confirm/{tok}").ok, "confirming from the mailbox works")
    check(get(pb)["do_not_contact"], "after confirmation the whole domain is blocked")
    check(requests.post(f"{API}/api/privacy/removal-confirm/{tok}").status_code == 410, "the link is one use only")
else:
    print("  skip domain confirmation (SM_DATABASE_URL not set)")

print("\n── phones are one number however written (pro-02) ──")
num = str(uuid.uuid4().int)[:6]
pa = add("PhoneIntl", phone=f"+43 1 {num} 09").json()["id"]
r = s.post(f"{P}/suppressions", json={"kind": "phone", "value": f"01 {num} 09", "reason": "TESTBLOCK"})
check(r.ok and r.json()["value"] == f"+431{num}09", "a national number is stored as E.164")
check(r.ok and r.json()["prospects_matched"] == 1 and get(pa)["do_not_contact"],
      "the national form blocks the business Google lists as +43")
pb = add("Phone0043", phone=f"+43 1 {num} 19").json()["id"]
r = s.post(f"{P}/suppressions", json={"kind": "phone", "value": f"0043 (0)1 {num} 19"})
check(r.ok and r.json()["prospects_blocked"] == 1 and get(pb)["do_not_contact"], "0043 and (0) forms match too")
pc = add("PhoneDE", phone=f"+49 30 {num} 29", country="DE").json()["id"]
r = s.post(f"{P}/suppressions", json={"kind": "phone", "value": f"030 {num} 29", "country": "DE"})
check(r.ok and r.json()["value"] == f"+4930{num}29" and get(pc)["do_not_contact"], "a German number with country DE")
r = s.post(f"{P}/suppressions", json={"kind": "phone", "value": f"0664 {num} 99"})
check(r.ok and r.json()["prospects_matched"] == 0 and r.json()["value"] == f"+43664{num}99",
      "an entry matching nobody says so, with the stored form")
r = add("PhoneLater", phone=f"+43 664 {num} 99")
check(r.ok and get(r.json()["id"])["do_not_contact"], "a business added later with the +43 form comes in blocked")
check(get(pa).get("phone_e164") == f"+431{num}09", "the prospect carries its E.164 number")

print("\n── an erasure takes the duplicate twins along (pro-01) ──")
if db:
    import asyncio as _aio
    import asyncpg as _apg

    async def sql(q, *a):
        c = await _apg.connect(db, statement_cache_size=0)
        try:
            return await c.fetch(q, *a)
        finally:
            try:
                await _aio.wait_for(c.close(), 3)
            except Exception:  # noqa: BLE001
                pass
    twin_name = f"Twin {num}"
    pg_ = add(twin_name, phone=f"+43 1 {num} 07", street="Testgasse 7", postal_code="1010", city="Wien").json()["id"]
    # The OSM copy: national phone format, no place id, linked by duplicate_of.
    po = add(twin_name, phone=f"01 {num} 07", postal_code="1010", city="Wien").json()["id"]
    # Same name, same postcode, never linked: the same business sourced twice.
    pn = add(twin_name.upper(), postal_code="1010", city="Wien").json()["id"]
    other = add(f"Other {num}", postal_code="1010", city="Wien").json()["id"]
    _aio.run(sql("update prospects set duplicate_of = $1::uuid where id = $2::uuid", pg_, po))
    refs = {x: get(x)["ref_code"] for x in (pg_, po, pn)}
    r = s.request("DELETE", f"{P}/{pg_}", json={"reason": "Art. 17 request by letter"})
    check(r.ok and set(r.json()["erased"]) == set(refs.values()), "the erasure names every row it took")
    check(all(s.get(f"{P}/{x}").status_code == 404 for x in (pg_, po, pn)), "the twin and the namesake are gone too")
    check(s.get(f"{P}/{other}").ok, "another business at the same postcode stays")
    left = s.get(f"{P}/list", params={"q": twin_name, "include_dnc": "true"}).json()["rows"]
    check(not left, "nothing with that name survives in the list")
    n = _aio.run(sql("select count(*) as n from prospect_erasures where ref_code = any($1::text[])", list(refs.values())))
    check(n[0]["n"] == 3, "one erasure record per row")
    r = add("Comeback", phone=f"01 {num} 07")
    check(r.status_code == 409, "the national form of the erased phone cannot come back")
    for x in (pg_, po, pn):
        made.remove(x)
else:
    print("  skip (SM_DATABASE_URL not set)")

print("\n── /remove finds a business by the letter's number or its phone (pro-03) ──")
pe = add("RemoveByRef").json()["id"]
ref = get(pe)["ref_code"]
r1 = requests.post(f"{API}/api/privacy/removal-request",
                   json={"email": f"chef-{tag}@gmail.com", "business_name": "TESTBLOCK", "ref_code": ref.lower().replace("/", " ")})
check(r1.status_code == 201 and get(pe)["do_not_contact"], "the number from the letter blocks the business at once")
check(any(a["kind"] == "objection" for a in s.get(f"{P}/{pe}").json()["activities"]), "and logs the objection")
pf = add("RemoveByPhone", phone=f"+43 1 {num} 33").json()["id"]
r2 = requests.post(f"{API}/api/privacy/removal-request",
                   json={"email": f"x-{tag}@gmail.com", "business_name": "TESTBLOCK", "phone": f"01 {num} 33"})
check(r2.status_code == 201 and get(pf)["do_not_contact"], "a phone in national form blocks the business")
r3 = requests.post(f"{API}/api/privacy/removal-request",
                   json={"email": f"nobody-{tag}@gmail.com", "business_name": "Nobody", "ref_code": "43/ZZ/99999"})
check(r3.status_code == 201 and set(r3.json()) == set(r1.json()), "the answer is the same whether or not it matched")
reqs = {x["id"]: x for x in s.get(f"{API}/api/privacy/admin/requests").json()["requests"]}
check(reqs.get(r1.json()["id"], {}).get("prospect_match") == "matched"
      and ref in reqs[r1.json()["id"]].get("matched_refs", []), "the admin sees which business it matched")
check(reqs.get(r3.json()["id"], {}).get("prospect_match") == "unmatched", "an unmatched one is marked for the admin")
check(reqs.get(r1.json()["id"], {}).get("ref_code") == ref, "the number is stored in its normal form")
for rid in (r1, r2, r3):
    s.patch(f"{API}/api/privacy/admin/requests/{rid.json()['id']}", json={"status": "answered", "response_note": "test"})

for pid in made:
    s.request("DELETE", f"{P}/{pid}", json={"reason": "test cleanup"})
s.delete(f"{P}/suppressions/" + next((x["id"] for x in s.get(f"{P}/suppressions", params={"q": dom}).json()["rows"]), "00000000-0000-0000-0000-000000000000"))
for x in s.get(f"{P}/suppressions", params={"q": num}).json()["rows"]:
    if not x["hashed"]:
        s.delete(f"{P}/suppressions/{x['id']}")

print()
if fails:
    print(f"{len(fails)} FAILED")
    sys.exit(1)
print("all passed")
