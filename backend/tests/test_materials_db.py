"""The calculated material list on a job, through the real routes and database.

    DATABASE_URL=postgresql://... python backend/tests/test_materials_db.py

1. The calculator's positions give a list; another trade's job is refused.
2. The job made from the quote gives the same list, and it can be put on the
   job's own list once: a second press adds nothing.
3. A position taken off the quote is off the list.
4. An accepted quote wins over a newer open one.
5. Another business gets 404.
6. "Not bought after all" clears the price paid.
"""
from __future__ import annotations

import sys

from _b5_jobs import As, Db, TestClient, check, detail, entry, finish

from services import estimator, materials  # noqa: E402

JOB = "sanitaer.wc_tauschen"


def main() -> int:
    with TestClient(entry.app, base_url="https://testserver") as c:
        db, a, b = Db(c), As(c, "mat"), As(c, "other")
        pos = {"job_key": JOB, "answers": {}}

        r = a.post("/api/estimate/materials", json={"positions": [pos]})
        check(r.status_code == 200 and r.json()["lines"], f"the calculator gives a list {detail(r)}")
        want = [(x["id"], x["amount"]) for x in r.json()["lines"]]
        r = a.post("/api/estimate/materials", json={"positions": [{"job_key": "maler.wand_streichen"}]})
        check(r.status_code in (403, 404), f"another trade's job is refused ({r.status_code})")

        r = a.post("/api/estimate/quote/multi", json={"positions": [pos], "title": "Bad"})
        check(r.status_code == 201, f"quote made {detail(r)}")
        job, quote = r.json()["job_id"], r.json()["quotes"][0]["id"]
        url = f"/api/jobs/{job}/materials"
        got = a.get(f"{url}/calculated").json()
        check([(x["id"], x["amount"]) for x in got["lines"]] == want, "the job has the same list")
        check(not any(x["added"] for x in got["lines"]), "nothing is on the job's list yet")

        first = a.post(f"{url}/calculated", json={}).json()
        rows = a.get(url).json()["materials"]
        check(first["added"] == len(rows) > 0 and first["present"] == 0, f"taken over: {first}")
        again = a.post(f"{url}/calculated", json={}).json()
        check(again == {"added": 0, "present": len(rows)}, f"a second press adds nothing: {again}")
        check(len(a.get(url).json()["materials"]) == len(rows), "the list did not grow")
        check(all(x["added"] for x in a.get(f"{url}/calculated").json()["lines"]
                  if x["supply"] != "kunde"), "the rows are marked as there")
        pl = a.get(f"/api/jobs/{job}/overview").json()["pl"]
        check(pl["materials_planned_eur"] > 0 and pl["materials_actual_eur"] == 0,
              "a list to buy is not money spent")
        one = a.post(f"{url}/calculated", json={"ids": ["betrieb:nothing"]}).json()
        check(one == {"added": 0, "present": 0}, "an unknown id adds nothing")

        m = f"{url}/{rows[0]['id']}"
        check(a.patch(m, json={"actual_cost": 5}).json()["actual_cost"] in (5, "5.00", 5.0), "bought")
        r = a.patch(m, json={"actual_cost": None})
        check(r.status_code == 200 and r.json()["actual_cost"] is None, f"not bought after all {detail(r)}")

        for verb, path, kw in (("get", f"{url}/calculated", {}), ("post", f"{url}/calculated", {"json": {}})):
            check(getattr(b, verb)(path, **kw).status_code == 404, f"another business: {verb} 404")

        # An accepted quote counts, not a newer draft on the same job.
        r = a.post("/api/estimate/quote/multi", json={"positions": [{**pos, "answers": {"qty": 5}}],
                                                      "job_id": job})
        check(r.status_code == 201, f"second quote {detail(r)}")
        newer = {x["id"]: x["amount"] for x in a.get(f"{url}/calculated").json()["lines"]}
        check(newer != dict(want), "the newest open quote counts while none is accepted")
        db.ex("update quotes set status = 'accepted' where id = $1", quote)
        back = [(x["id"], x["amount"]) for x in a.get(f"{url}/calculated").json()["lines"]]
        check(back == want, "the accepted quote counts")

        # Take one operation with material off the quote.
        items, jobs = materials.recipes()
        ops = [o["key"] for o in estimator.get_job(JOB)["operations"]]
        op = next(ln["op"] for ln in jobs[JOB]["lines"] if ln.get("op") in ops
                  and f"betrieb:{ln['item']}" in dict(want))
        gone = {ln["item"] for ln in jobs[JOB]["lines"] if ln.get("op") == op}
        db.ex("delete from quote_lines where quote_id = $1 and rate_key like $2", quote, f"{JOB}.{op}%")
        left = {x["item"] for x in a.get(f"{url}/calculated").json()["lines"]}
        still = {ln["item"] for ln in jobs[JOB]["lines"] if ln.get("op") != op}
        check(not (gone - still) & left, f"what was taken off the quote is off the list ({op})")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
