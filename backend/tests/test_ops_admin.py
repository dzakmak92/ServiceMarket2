"""Admin overview, feedback and the notification bell.

All three were called by the UI and mounted nowhere. The static half runs
anywhere. The live half needs a running API and an admin login, so it only
runs when SM_API_URL is set:

    SM_API_URL=http://127.0.0.1:8104 SM_ADMIN=admin@x:pw SM_PRO=pro@x:pw \
        python backend/tests/test_ops_admin.py

It writes two feedback rows and notifications for the pro it logs in as.
"""
import importlib.util
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


print("── mounted ──")
spec = importlib.util.spec_from_file_location("vercel_entry", ROOT / "api" / "index.py")
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)
routes = [(sorted(getattr(r, "methods", []) or []), getattr(r, "path", "")) for r in entry.app.routes]
paths = {p for _, p in routes}
for p in ("/api/admin/stats", "/api/admin/signups", "/api/admin/recent-activity",
          "/api/feedback", "/api/feedback/mine", "/api/admin/feedback",
          "/api/admin/feedback/{feedback_id}", "/api/notifications",
          "/api/notifications/read-all", "/api/notifications/{notification_id}/read"):
    check(p in paths, p)

# /read-all must be matched before /{notification_id}/read could take "read-all" as an id.
# Both are PATCH, so declaration order is what decides.
order = [p for m, p in routes if "PATCH" in m and p.startswith("/api/notifications")]
check(order.index("/api/notifications/read-all") < order.index("/api/notifications/{notification_id}/read"),
      "read-all is declared before /{notification_id}/read")

print("\n── what the endpoints accept ──")
from pydantic import ValidationError  # noqa: E402
from routes.feedback_routes import FeedbackIn, FeedbackPatch  # noqa: E402

FeedbackIn(kind="issue", subject="abc", message="hello")
for bad in ({"kind": "complaint", "subject": "abc", "message": "hello"},
            {"subject": "ab", "message": "hello"},
            {"subject": "abc", "message": "hi"},
            {"subject": "abc", "message": "hello", "rating": 6},
            {"subject": "   ", "message": "hello"},
            {"subject": "abc", "message": "     "}):
    try:
        FeedbackIn(**bad)
        check(False, f"rejects {bad}")
    except ValidationError:
        check(True, f"rejects {bad}")
check(FeedbackIn(subject="  abc  ", message=" hello ").subject == "abc", "subject and message are stored trimmed")
fb_page = (ROOT / "frontend" / "src" / "pages" / "FeedbackPage.jsx").read_text(encoding="utf-8")
check("setNotice(err?.response?.data?.detail" not in fb_page,
      "a 422 detail list is not rendered as a React child")
try:
    FeedbackPatch(status="done")
    check(False, "unknown status rejected")
except ValidationError:
    check(True, "unknown status rejected")

print("\n── the overview cannot report money it does not have ──")
src = (ROOT / "backend" / "routes" / "admin_routes.py").read_text(encoding="utf-8")
stats_src = src[src.index('@router.get("/stats")'):src.index('@router.get("/signups")')]
check(not re.search(r"\b(mrr|revenue|fees?|amount|total_net|gross)\b", stats_src, re.I),
      "no MRR, revenue or fee figure in /admin/stats")
check("type <> 'storno'" in stats_src, "credit notes are not counted as invoices written")
ui = (ROOT / "frontend" / "src" / "pages" / "admin" / "tabs" / "AdminOverview.jsx").read_text(encoding="utf-8")
check("stats?." not in ui and "?? 0}" not in ui and "?? 0)" not in ui,
      "the overview does not fall back to zeros")

print("\n── the admin bell reads what feedback_routes writes ──")
fb_src = (ROOT / "backend" / "routes" / "feedback_routes.py").read_text(encoding="utf-8")
page = (ROOT / "frontend" / "src" / "pages" / "admin" / "AdminPage.jsx").read_text(encoding="utf-8")
check("'feedback_new'" in fb_src and "'feedback_new'" in page and "includes(n.kind)" in page,
      "AdminPage filters notifications on kind 'feedback_new'")
check("n.type" not in page, "no filter on the Mongo-era `type` field")
check("setTab('support')" not in page, "a bell click cannot open the hidden support tab")

base = os.environ.get("SM_API_URL")
if base:
    import requests

    def login(pair):
        email, pw = pair.split(":", 1)
        s = requests.Session()
        r = s.post(base + "/api/auth/login", json={"email": email, "password": pw})
        r.raise_for_status()
        return s

    print("\n── live against", base, "──")
    adm, pro = login(os.environ["SM_ADMIN"]), login(os.environ["SM_PRO"])

    st = adm.get(base + "/api/admin/stats")
    check(st.status_code == 200, "admin gets stats")
    body = st.json()
    check(body["total_users"] >= 1 and body["total_users"] >= body["total_pros"], f"counts are real: {body}")
    check(pro.get(base + "/api/admin/stats").status_code == 403, "a pro does not")
    series = adm.get(base + "/api/admin/signups").json()["series"]
    check(len(series) == 6 and sum(x["pros"] for x in series) >= 1, "six months, sign-ups counted")

    r = pro.post(base + "/api/feedback", json={"kind": "issue", "subject": "Seam test",
                                                "message": "written by test_ops_admin", "rating": 3})
    check(r.status_code == 201, "pro can send feedback")
    fid = r.json()["id"]
    check(r.json()["rating"] is None, "a bug report carries no star rating")
    check(any(i["id"] == fid for i in pro.get(base + "/api/feedback/mine").json()["items"]),
          "it is in the pro's own list")
    lst = adm.get(base + "/api/admin/feedback", params={"q": "Seam test", "kind": "issue"}).json()
    check(any(i["id"] == fid for i in lst["items"]), "and in the admin's")
    check(lst["counts"]["all"] >= lst["total"], "chip counts ignore the filters")

    r = adm.patch(base + f"/api/admin/feedback/{fid}",
                  json={"status": "resolved", "admin_response": "Danke, ist behoben."})
    check(r.status_code == 200 and r.json()["resolved_at"], "resolving stamps resolved_at")
    r = adm.patch(base + f"/api/admin/feedback/{fid}", json={"status": "in_progress"})
    check(r.json()["resolved_at"] is None and r.json()["admin_response"], "re-opening clears it, keeps the reply")

    notes = pro.get(base + "/api/notifications").json()
    check(notes["unread"] >= 1 and notes["notifications"][0]["kind"] == "feedback_reply",
          "the reply rang the pro's bell")
    nid = notes["notifications"][0]["id"]
    check(adm.patch(base + f"/api/notifications/{nid}/read").status_code == 404,
          "nobody else can mark it read")
    check(pro.patch(base + "/api/notifications/read-all").status_code == 200
          and pro.get(base + "/api/notifications").json()["unread"] == 0, "read-all clears the count")
    check(requests.get(base + "/api/notifications").status_code == 401, "anonymous gets 401")
else:
    print("\n(live checks skipped: SM_API_URL not set)")

print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
for f in fails:
    print("  ·", f)
sys.exit(1 if fails else 0)
