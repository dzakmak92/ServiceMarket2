"""What the phone app of an employee sends late, twice and out of touch
(routes/my_work_routes.py), against a real database.

    DATABASE_URL=postgresql://... python backend/tests/test_worker_app_db.py

A clock started and stopped without a connection carries its real times, in
order, once each; a wrong phone clock is evened out; what cannot be is
refused with a sentence; photos have a phase and their time and are stored
once; a tick keeps its moment; what one account recorded is not taken from
another one; nothing reaches another person's or business's job.
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if not os.environ.get("DATABASE_URL"):
    print("SKIP: set DATABASE_URL to a scratch database")
    sys.exit(0)

from _b5_jobs import PID, PW, As, Db, TestClient, check, entry, fails  # noqa: E402
from services import storage  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82")
MIN, HOUR = timedelta(minutes=1), timedelta(hours=1)


def uid():
    return str(uuid.uuid4())


def now():
    return datetime.now(timezone.utc)


def near(text, moment, secs=5):
    return abs((datetime.fromisoformat(text) - moment).total_seconds()) < secs


class Worker:
    def __init__(self, c, boss, name):
        inv = boss("POST", "/api/staff", json={"name": name, "role": "worker",
                                               "email": f"{name.lower()}-{PID}@b5-local.example.com"}).json()
        self.staff_id, self.c = inv["member"]["id"], c
        c.cookies.clear()
        r = c.post("/api/auth/staff-invite/accept",
                   json={"token": inv["link"].split("token=")[1], "password": PW})
        assert r.status_code == 201, r.text
        self.id, self.cookies = r.json()["id"], dict(c.cookies)

    def __call__(self, method, url, sent=None, account=None, **kw):
        self.c.cookies.clear()
        for k, v in self.cookies.items():
            self.c.cookies.set(k, v)
        head = {"X-Account": account or self.id}
        if sent is not None:
            head["X-Sent-At"] = sent.isoformat()
        return self.c.request(method, "/api/my-work" + url, headers=head, **kw)


with TestClient(entry.app) as c:
    db = Db(c)
    A, B = As(c, "wa").request, As(c, "wb").request

    def boss_job(who, title, *people):
        r = who("POST", "/api/jobs", json={"title": title})
        assert r.status_code == 201, r.text
        for p in people:
            r2 = who("POST", "/api/assignments", json={"job_id": r.json()["id"], "staff_id": p.staff_id})
            assert r2.status_code < 300, r2.text
        return r.json()["id"]

    W, X = Worker(c, A, "Wanda"), Worker(c, A, "Xaver")
    Y = Worker(c, B, "Yara")
    j1, j2 = boss_job(A, "Bad", W), boss_job(A, "Dach", W)
    jx, jb = boss_job(A, "Nur Xaver", X), boss_job(B, "Fremd", Y)

    def logs(who=W):
        return db.q("select id::text as id, job_id::text as job_id, started_at, stopped_at from job_time_logs "
                    "where staff_id = $1::uuid order by started_at", who.staff_id)

    def clear():
        db.ex("delete from job_time_logs")

    print("── the clock, sent late ──")
    t = now()
    a, b = uid(), uid()
    r = W("POST", f"/jobs/{j1}/timer/start", t, json={"client_id": a, "started_at": (t - 4 * HOUR).isoformat()})
    check(r.status_code == 201 and r.json()["id"] == a and near(r.json()["started_at"], t - 4 * HOUR),
          f"a start of four hours ago has its real time ({r.text[:140]})")
    r = W("POST", f"/jobs/{j2}/timer/start", t, json={"client_id": b, "started_at": (t - 2 * HOUR).isoformat()})
    check(r.status_code == 201 and near(logs()[0]["stopped_at"].isoformat(), t - 2 * HOUR),
          "the next start ends the first clock at that moment, not now")
    for _ in range(2):
        r = W("POST", "/timer/stop", t, json={"log_id": b, "job_id": j2, "stopped_at": (t - HOUR).isoformat()})
    check(r.status_code == 200 and near(r.json()["stopped_at"], t - HOUR) and 3590 < r.json()["seconds"] < 3610,
          "the stop too; sent twice, the first one counts")
    r = W("POST", f"/jobs/{j1}/timer/start", t, json={"client_id": a, "started_at": (t - 4 * HOUR).isoformat()})
    check(r.status_code == 201 and len(logs()) == 2 and r.json()["stopped_at"], "a start sent again starts nothing")
    cur = W("POST", f"/jobs/{j1}/timer/start", json={}).json()["id"]
    r = W("POST", "/timer/stop", t, json={"log_id": b, "job_id": j2, "stopped_at": (t - HOUR).isoformat()})
    check(r.json()["id"] == b and W("GET", "").json()["running"]["id"] == cur,
          "an old stop sent again leaves the clock alone that runs now")
    clear()

    print("── a phone whose clock is wrong ──")
    wrong = now() + 3 * HOUR
    r = W("POST", f"/jobs/{j1}/timer/start", wrong, json={"client_id": uid(), "started_at": (wrong - HOUR).isoformat()})
    check(r.status_code == 201 and near(r.json()["started_at"], now() - HOUR), "three hours fast: evened out")
    clear()
    r = W("POST", f"/jobs/{j1}/timer/start", json={"client_id": uid(), "started_at": (now() + HOUR).isoformat()})
    check(r.status_code == 400 and not logs(), "without the moment of sending: not in the future")

    print("── what cannot be ──")
    t = now()
    r = W("POST", f"/jobs/{j1}/time", json={"client_id": uid(), "started_at": (t - 5 * HOUR).isoformat(),
                                           "stopped_at": (t - 3 * HOUR).isoformat()})
    assert r.status_code == 201, r.text
    r = W("POST", f"/jobs/{j2}/timer/start", t, json={"client_id": uid(), "started_at": (t - 4 * HOUR).isoformat()})
    check(r.status_code == 409 and "schon einen Eintrag" in r.text and len(logs()) == 1, "over an own entry: 409")
    r = W("POST", f"/jobs/{j2}/timer/start", t, json={"client_id": uid(), "started_at": (t - 3 * HOUR - MIN).isoformat()})
    check(r.status_code == 201 and near(r.json()["started_at"], t - 3 * HOUR, 1), "a minute over: begins where the last one ended")
    c2 = uid()
    r = W("POST", f"/jobs/{j2}/timer/start", t, json={"client_id": c2, "started_at": (t - HOUR).isoformat()})
    check(r.json()["id"] != c2, "the clock on this job runs already, from another phone: it goes on")
    r = W("POST", "/timer/stop", t, json={"log_id": c2, "job_id": j2, "stopped_at": (t - MIN).isoformat()})
    check(r.status_code == 200 and near(r.json()["stopped_at"], t - MIN), "and the stop of that start ends it")
    r = W("POST", "/timer/stop", t, json={"log_id": uid(), "job_id": j2, "stopped_at": t.isoformat()})
    check(r.status_code == 404, "a stop with nothing running: said so")
    r = W("POST", f"/jobs/{j1}/timer/start", t, json={"client_id": uid(), "started_at": (t - timedelta(days=8)).isoformat()})
    check(r.status_code == 400 and "7 Tage" in r.text, "a start of eight days ago: refused with the rule")
    clear()

    print("── photos ──")
    stored, dropped = [], []

    async def up(bucket, key, body, **kw):
        stored.append(key)
        return f"{bucket}/{key}"

    async def signed(bucket, key, ttl=3600):
        return "https://files.invalid/" + key

    async def drop(bucket, key):
        dropped.append(key)
        return True
    storage.is_configured = lambda: True
    storage.upload, storage.signed_url, storage.delete = up, signed, drop

    def photo(who, jid, cid, **data):
        return who("POST", f"/jobs/{jid}/photos", data.pop("sent", None), files={"file": ("a.png", PNG, "image/png")},
                   data={"client_id": cid, **data})
    t, p1 = now(), uid()
    for _ in range(2):
        r = photo(W, j1, p1, kind="photo_before", taken_at=(t - 2 * HOUR).isoformat(), sent=t)
    d = r.json()
    check(r.status_code == 201 and d["id"] == p1 and d["kind"] == "photo_before" and near(d["taken_at"], t - 2 * HOUR)
          and d["url"] and "storage_ref" not in d, f"before the work, with its real time ({r.text[:160]})")
    check(len(stored) == 1 and db.val("select count(*) from job_documents where job_id = $1::uuid", j1) == 1,
          "sent twice: one row, one file")
    photo(W, j1, uid(), kind="photo_after")
    photo(W, j1, uid())
    kinds = sorted(p["kind"] for p in W("GET", f"/jobs/{j1}/photos").json()["photos"])
    check(kinds == ["photo", "photo_after", "photo_before"], f"all three groups come back ({kinds})")
    check(photo(W, j1, uid(), kind="receipt").status_code == 422, "photos only")
    r = photo(X, jx, p1)
    check(r.status_code == 409 and len(dropped) == 1 and p1 not in X("GET", f"/jobs/{jx}/photos").text,
          "an id somebody else used: refused, the file taken back")
    n = len(stored)
    check(photo(W, jb, uid()).status_code == 404 and photo(W, jx, uid()).status_code == 404
          and photo(Y, j1, uid()).status_code == 404 and len(stored) == n, "no photo on another person's or business's job")

    print("── ticks ──")
    task = A("POST", f"/api/jobs/{j1}/tasks", json={"title": "Fliesen"}).json()["id"]
    t = now()
    r = W("PATCH", f"/jobs/{j1}/tasks/{task}", t, json={"done": True, "at": (t - HOUR).isoformat()})
    check(r.status_code == 200 and near(r.json()["done_at"], t - HOUR), "ticked an hour ago, says so")
    r = W("PATCH", f"/jobs/{j1}/tasks/{task}", t, json={"done": True, "at": t.isoformat()})
    check(near(r.json()["done_at"], t - HOUR), "ticked again: the first time stays")
    check(W("PATCH", f"/jobs/{j2}/tasks/{task}", json={"done": False}).status_code == 404, "a task of another job: 404")

    print("── whose entries ──")
    body = {"client_id": uid(), "text": "Von Wanda"}
    check(X("POST", f"/jobs/{jx}/diary", account=W.id, json=body).status_code == 403
          and db.val("select count(*) from job_diary") == 0, "what Wanda recorded is not sent under Xaver's login")
    check(W("POST", f"/jobs/{j1}/diary", json=body).status_code == 201, "but under her own")
    check(Y("POST", f"/jobs/{j1}/timer/start", json={"client_id": uid()}).status_code == 404
          and Y("POST", "/timer/stop", json={"log_id": a, "job_id": j1}).status_code == 404, "B's worker: 404 on A's job")
    mine = W("POST", f"/jobs/{j1}/timer/start", json={"client_id": uid()}).json()["id"]
    check(X("POST", "/timer/stop", json={"log_id": mine, "job_id": j1}).status_code == 404
          and Y("POST", f"/jobs/{jb}/timer/start", json={"client_id": mine}).status_code == 404
          and W("GET", "").json()["running"]["id"] == mine, "nobody stops or takes over another person's clock")
    A("DELETE", "/api/assignments/" + db.val(
        "select id::text from job_assignments where job_id = $1::uuid", j1))
    check(W("POST", "/timer/stop", json={"log_id": mine, "job_id": j1}).status_code == 200,
          "taken off the job meanwhile: the clock still stops")

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED:\n  " + "\n  ".join(fails))
sys.exit(1 if fails else 0)
