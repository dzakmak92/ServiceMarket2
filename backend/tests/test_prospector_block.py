"""Prospector objections hold on every path (pain points: Major #31, #32).

Needs a running API on a database with migrations up to 070 and an admin:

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

for pid in made:
    s.request("DELETE", f"{P}/{pid}", json={"reason": "test cleanup"})
s.delete(f"{P}/suppressions/" + next((x["id"] for x in s.get(f"{P}/suppressions", params={"q": dom}).json()["rows"]), "00000000-0000-0000-0000-000000000000"))

print()
if fails:
    print(f"{len(fails)} FAILED")
    sys.exit(1)
print("all passed")
