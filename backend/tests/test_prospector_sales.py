"""Prospect → account: invite link, account link, shared demo (Major #56).

Needs a running API on a database with migrations up to 073 and an admin:

    SM_API_URL=http://127.0.0.1:8125 SM_ADMIN=admin@x:pw \
        python backend/tests/test_prospector_sales.py

Creates "TESTSALE …" prospects and one throwaway pro account
(sale-…@example.com); the prospects are erased again at the end.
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
s.post(f"{API}/api/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).raise_for_status()
s.headers["Authorization"] = "Bearer " + s.cookies.get("access_token")
P, O = f"{API}/api/prospector", f"{API}/api/prospector-open"
tag = uuid.uuid4().hex[:6]
made = []

pid = s.post(P, json={"name": f"TESTSALE Maler {tag}", "category_key": "maler", "country": "AT",
                      "email": f"office@sale-{tag}.example"}).json()["id"]
made.append(pid)

print("── invite link ──")
r = s.post(f"{P}/{pid}/invite")
check(r.ok and "/auth?invite=" in r.json()["url"], "invite link created")
tok = r.json()["url"].split("invite=")[1]
info = requests.get(f"{O}/invite/{tok}")
check(info.ok and info.json()["email"] == f"office@sale-{tag}.example", "public invite pre-fills the e-mail")
check(requests.get(f"{O}/invite/not-a-token").status_code == 404, "unknown token is a 404")
em = f"sale-{tag}@example.com"
r = requests.post(f"{API}/api/auth/register", json={"email": em, "password": "Test1234!x", "name": "Sale Tester",
                                                     "accepted_terms": True, "accepted_privacy": True, "invite": tok})
check(r.status_code == 201, "sign-up with the invite works")
d = s.get(f"{P}/{pid}").json()
check(d["account"] and d["account"]["email"] == em, "the new account is linked to the prospect")
check(d["prospect"]["status"] == "customer", "stage moved to customer (migration 102)")
check(requests.get(f"{O}/invite/{tok}").status_code == 404, "a used invite is spent")

print("\n── link an existing account ──")
pid2 = s.post(P, json={"name": f"TESTSALE Zwei {tag}", "category_key": "maler", "country": "AT"}).json()["id"]
made.append(pid2)
check(s.post(f"{P}/{pid2}/account", json={"email": em}).status_code == 409, "one account, one prospect")
check(s.post(f"{P}/{pid2}/account", json={"email": f"nobody-{tag}@example.com"}).status_code == 404,
      "unknown e-mail is a 404")

print("\n── shared demo ──")
html = ('<html lang="de"><head><meta name="robots" content="noindex, nofollow"></head>'
        '<body><h1>Demo</h1></body></html>')
did = s.post(f"{P}/{pid}/demos", json={"title": "Demo", "html": html}).json()["demos"][0]["id"]
r = s.post(f"{P}/{pid}/demos/{did}/share")
check(r.ok, "share link created")
dtok = r.json()["url"].rsplit("/", 1)[1]
r = requests.get(f"{O}/demo/{dtok}")
check(r.ok and "sandbox" in r.headers.get("content-security-policy", "")
      and "noindex" in r.headers.get("x-robots-tag", ""), "public demo is sandboxed and noindex")
d = s.get(f"{P}/{pid}").json()
check(d["demos"][0]["share_viewed_at"] and any(a["outcome"] == "demo_viewed" for a in d["activities"]),
      "first view is recorded")
s.patch(f"{P}/{pid}", json={"do_not_contact": True})
check(requests.get(f"{O}/demo/{dtok}").status_code == 404, "an objection ends the demo link")
check(s.post(f"{P}/{pid}/invite").status_code == 409, "no invite for an objector")

for x in made:
    s.request("DELETE", f"{P}/{x}", json={"reason": "test cleanup"})
print()
if fails:
    print(f"{len(fails)} FAILED")
    sys.exit(1)
print("all passed")
