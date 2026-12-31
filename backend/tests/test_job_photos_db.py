"""Photos in the job file (B5-JOBS) through the real routes and a real database.

    DATABASE_URL=postgresql://... python backend/tests/test_job_photos_db.py

The store is replaced by a dictionary.

1. Uploads as before, during and after are stored with that kind.
2. Caption, phase and "für den Kunden sichtbar" can be changed; the
   customer's page shows exactly the photos marked visible.
3. Deleting removes the file too, unless another row shows it; a store that
   refuses leaves the photo listed.
4. Another business's photos are 404 and stay untouched.
5. The job file PDF groups the photos by phase and shows the captions.
6. Editing and deleting stay possible after the plan ended.
"""
from __future__ import annotations

import io
import sys

from _b5_jobs import As, Db, TestClient, check, detail, entry, finish, NIL

from PIL import Image  # noqa: E402

from services import job_file_layout, storage  # noqa: E402

STORE: dict[str, bytes] = {}
REFUSE = {"delete": False}


async def _upload(bucket, key, body, content_type=None, **_):
    STORE[f"{bucket}/{key}"] = body
    return f"{bucket}/{key}"


async def _signed(bucket, key, ttl=3600):
    return f"https://files.test/{bucket}/{key}"


async def _signed_for(ref, ttl=3600):
    return f"https://files.test/{ref}"


async def _delete_keys(bucket, keys):
    if REFUSE["delete"]:
        raise storage.StorageError("delete failed (500)")
    for k in keys:
        STORE.pop(f"{bucket}/{k}", None)
    return len(keys)


async def _download(bucket, key):
    return STORE[f"{bucket}/{key}"]


storage.is_configured = lambda: True
storage.upload, storage.signed_url, storage.signed_url_for = _upload, _signed, _signed_for
storage.delete_keys, storage.download = _delete_keys, _download


def jpeg(color):
    b = io.BytesIO()
    Image.new("RGB", (60, 40), color).save(b, format="JPEG")
    return b.getvalue()


def up(who, job, kind, color="red", **form):
    return who.post("/api/uploads", data={"kind": kind, "job_id": job, **form},
                    files={"file": ("foto.jpg", jpeg(color), "image/jpeg")})


with TestClient(entry.app) as c:
    db = Db(c)
    A, B = As(c, "alpha"), As(c, "beta")
    cust = A.customer("Kundin Erika")
    job = A.post("/api/jobs", json={"title": "Bad", "customer_id": cust}).json()["id"]
    url = f"/api/jobs/{job}/documents"

    print("\n── 1. before, during, after ──")
    ids = {}
    for kind, stored in (("photo_before", "photo_before"), ("job_photo", "photo"), ("photo_after", "photo_after")):
        r = up(A, job, kind)
        d = r.json().get("document") or {}
        ids[stored] = d.get("id")
        check(r.status_code == 201 and d.get("kind") == stored and d["storage_ref"].startswith("job-photos/")
              and d["customer_visible"] is False, f"{kind} is stored as {stored}, hidden ({detail(r)[:80]})")
    check(up(B, job, "photo_before").status_code == 404, "another business cannot upload to the job")

    print("\n── 2. caption, phase, customer page ──")
    before = f"{url}/{ids['photo_before']}"
    r = A.patch(before, json={"caption": "  Alte   Wanne ", "customer_visible": True})
    check(r.status_code == 200 and r.json()["caption"] == "Alte Wanne" and r.json()["customer_visible"],
          "caption tidied, visible for the customer")
    r = A.patch(before, json={"customer_visible": True})
    check(r.json()["caption"] == "Alte Wanne", "a field that is not sent stays")
    check(A.patch(before, json={"visible": True}).status_code == 422, "an unknown field is an error")
    check(A.patch(before, json={"kind": "receipt"}).status_code == 422, "a photo cannot become a receipt")
    token = db.val("select share_token from jobs where id = $1::uuid", job)
    if not token:
        token = "b5" + job.replace("-", "")
        db.ex("update jobs set share_token = $2 where id = $1::uuid", job, token)
    shown = c.get(f"/api/portal/{token}/documents").json()["documents"]
    check([d["id"] for d in shown] == [ids["photo_before"]] and shown[0]["kind"] == "photo_before"
          and shown[0]["url"] and "storage_ref" not in shown[0], "the customer sees only the visible photo")
    A.patch(before, json={"customer_visible": False})
    check(c.get(f"/api/portal/{token}/documents").json()["documents"] == [], "switched off: gone from the page")
    r = A.patch(f"{url}/{ids['photo']}", json={"kind": "photo_after"})
    check(r.json()["kind"] == "photo_after", "a photo moves to another phase")
    A.patch(f"{url}/{ids['photo']}", json={"kind": "photo"})
    check(A.patch(before, json={"caption": None}).json()["caption"] is None, "null clears the caption")
    r = up(A, job, "receipt")
    rec = r.json()["document"]["id"]
    check(A.patch(f"{url}/{rec}", json={"kind": "photo"}).status_code == 409, "a receipt stays a receipt")

    print("\n── 4. another business ──")
    check(B.patch(before, json={"caption": "x"}).status_code == 404, "PATCH: 404")
    check(B.delete(before).status_code == 404, "DELETE: 404")
    own = B.post("/api/jobs", json={"title": "Eigen", "customer_id": B.customer("Kunde B")}).json()["id"]
    check(B.patch(f"/api/jobs/{own}/documents/{ids['photo_before']}", json={"caption": "x"}).status_code == 404
          and B.delete(f"/api/jobs/{own}/documents/{ids['photo_before']}").status_code == 404,
          "through an own job: 404")
    check(db.val("select caption from job_documents where id = $1::uuid", ids["photo_before"]) is None
          and len(STORE) == 4, "row and files untouched")
    check(A.patch(f"{url}/{NIL}", json={"caption": "x"}).status_code == 404, "an unknown photo: 404")

    print("\n── 5. the job file ──")
    A.patch(before, json={"caption": "Alte Wanne"})
    db.ex("update jobs set status = 'completed', completed_at = now() where id = $1::uuid", job)
    seen = {}
    real = job_file_layout.render

    def spy(**kw):
        seen.update(kw)
        return real(**kw)
    job_file_layout.render = spy
    r = A.get(f"/api/jobs/{job}/export-pdf")
    if r.status_code == 405:
        r = A.post(f"/api/jobs/{job}/export-pdf")
    job_file_layout.render = real
    check(r.status_code == 200 and r.content[:4] == b"%PDF", f"the PDF renders ({r.status_code})")
    groups = [(h, [cap for _, cap in items]) for h, items in seen.get("photo_groups") or []]
    check(groups == [("Vorher", ["Alte Wanne"]), ("Während der Arbeit", [None]), ("Nachher", [None])],
          f"by phase, with captions ({groups})")

    print("\n── 3. deleting ──")
    ref = db.val("select storage_ref from job_documents where id = $1::uuid", ids["photo_before"])
    REFUSE["delete"] = True
    r = A.delete(before)
    check(r.status_code == 502 and ref in STORE and any(d["id"] == ids["photo_before"]
          for d in A.get(url).json()["documents"]), "the store refuses: 502, still listed")
    REFUSE["delete"] = False
    check(A.delete(before).status_code == 200 and ref not in STORE, "deleted with its file")
    check(A.delete(before).status_code == 404, "a second time: 404")
    ref2 = db.val("select storage_ref from job_documents where id = $1::uuid", ids["photo_after"])
    db.ex("insert into job_diary (job_id, text, photos) values ($1::uuid, 'Fertig', array[$2])", job, ref2)
    check(A.delete(f"{url}/{ids['photo_after']}").status_code == 200 and ref2 in STORE,
          "a file the diary still shows stays")
    rref = db.val("select storage_ref from job_documents where id = $1::uuid", rec)
    check(A.delete(f"{url}/{rec}").status_code == 200 and rref in STORE, "a receipt's file stays")

    print("\n── 6. the plan ended ──")
    db.ex("update pro_profiles set trial_ends_at = now() - interval '3 days' where id = $1::uuid", A.pro)
    check(A.post("/api/jobs", json={"title": "x"}).status_code == 402, "the business is read-only")
    p = f"{url}/{ids['photo']}"
    check(A.patch(p, json={"customer_visible": False}).status_code == 200, "a photo can still be hidden")
    check(A.delete(p).status_code == 200, "and removed")

sys.exit(finish())
