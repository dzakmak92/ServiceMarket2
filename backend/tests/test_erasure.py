"""Art. 17 erasure reaches the object store, not just the rows.

Runs under pytest and as a script. The storage calls go to an in-memory
stand-in for the Supabase Storage API through httpx's MockTransport, so the
recursion into job folders and the keep-list are exercised for real.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx  # noqa: E402

from repositories import privacy as P  # noqa: E402
from services import storage  # noqa: E402

PRO = "11111111-1111-1111-1111-111111111111"


class FakeStore:
    """Supabase Storage list/delete semantics: one level per listing."""

    def __init__(self, objects):
        self.objects = {b: set(keys) for b, keys in objects.items()}
        self.fail_delete = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/storage/v1/object/list/"):
            bucket = path.rsplit("/", 1)[1]
            prefix = json.loads(request.content)["prefix"].strip("/")
            seen, out = set(), []
            for k in sorted(self.objects.get(bucket, ())):
                if not k.startswith(prefix + "/"):
                    continue
                rel = k[len(prefix) + 1:]
                head = rel.split("/", 1)[0]
                if head not in seen:
                    seen.add(head)
                    out.append({"name": head, "id": None if "/" in rel else "x"})
            return httpx.Response(200, json=out)
        if request.method == "DELETE":
            if self.fail_delete:
                return httpx.Response(500, json={"error": "boom"})
            bucket = path.rsplit("/", 1)[1]
            for k in json.loads(request.content)["prefixes"]:
                self.objects.get(bucket, set()).discard(k)
            return httpx.Response(200, json=[])
        return httpx.Response(404)


def _patch_httpx(store):
    real = httpx.AsyncClient

    def factory(*a, **kw):
        kw["transport"] = httpx.MockTransport(store.handler)
        return real(*a, **kw)
    storage.httpx.AsyncClient = factory
    return real


def _env():
    os.environ["SUPABASE_URL"] = "http://storage.test"
    os.environ["SUPABASE_SERVICE_KEY"] = "test-key"


def test_list_keys_descends_into_job_folders():
    _env()
    store = FakeStore({"job-photos": {f"{PRO}/job1/a.jpg", f"{PRO}/job1/b.jpg",
                                      f"{PRO}/job2/deep/c.jpg", f"{PRO}/top.jpg",
                                      "other-pro/job1/z.jpg"}})
    real = _patch_httpx(store)
    try:
        keys = asyncio.run(storage.list_keys("job-photos", PRO))
    finally:
        storage.httpx.AsyncClient = real
    assert sorted(keys) == sorted([f"{PRO}/job1/a.jpg", f"{PRO}/job1/b.jpg",
                                   f"{PRO}/job2/deep/c.jpg", f"{PRO}/top.jpg"])


def test_delete_prefix_keeps_retained_files():
    _env()
    store = FakeStore({"receipts": {f"{PRO}/r1.pdf", f"{PRO}/r2.pdf", f"{PRO}/job9/r3.pdf"}})
    real = _patch_httpx(store)
    try:
        n = asyncio.run(storage.delete_prefix("receipts", PRO,
                                              keep=frozenset({f"{PRO}/r1.pdf"})))
    finally:
        storage.httpx.AsyncClient = real
    assert n == 2
    assert store.objects["receipts"] == {f"{PRO}/r1.pdf"}


def _patch_pg(keep, refs):
    async def fetch(sql, *args):
        return [{"ref": r} for r in (keep if sql is P.KEEP_REFS_SQL else refs)]
    real = P.pg.fetch
    P.pg.fetch = fetch
    return real


def test_erase_files_deletes_refs_and_orphans_but_not_receipts():
    _env()
    store = FakeStore({
        "job-photos": {f"{PRO}/job1/a.jpg"},
        "documents": {f"{PRO}/licence.pdf", f"{PRO}/orphan/old.pdf"},
        "receipts": {f"{PRO}/beleg.pdf"},
        "logos": {f"{PRO}/logo.png"},
    })
    real_http = _patch_httpx(store)
    real_fetch = _patch_pg(keep=[f"receipts/{PRO}/beleg.pdf"],
                           refs=[f"job-photos/{PRO}/job1/a.jpg", f"documents/{PRO}/licence.pdf",
                                 f"logos/{PRO}/logo.png", None])
    try:
        out = asyncio.run(P._erase_files(PRO))
    finally:
        storage.httpx.AsyncClient = real_http
        P.pg.fetch = real_fetch
    left = {f"{b}/{k}" for b, ks in store.objects.items() for k in ks}
    assert left == {f"receipts/{PRO}/beleg.pdf"}, left
    assert out["files_kept"] == 1


def test_erase_files_raises_when_the_store_refuses():
    """A failed delete must postpone the account, not orphan its files."""
    _env()
    store = FakeStore({"job-photos": {f"{PRO}/job1/a.jpg"}})
    store.fail_delete = True
    real_http = _patch_httpx(store)
    real_fetch = _patch_pg(keep=[], refs=[f"job-photos/{PRO}/job1/a.jpg"])
    try:
        try:
            asyncio.run(P._erase_files(PRO))
            raised = False
        except storage.StorageError:
            raised = True
    finally:
        storage.httpx.AsyncClient = real_http
        P.pg.fetch = real_fetch
    assert raised


def test_erase_files_refuses_without_storage_config():
    os.environ.pop("SUPABASE_URL", None)
    os.environ.pop("SUPABASE_SERVICE_KEY", None)
    real_fetch = _patch_pg(keep=[], refs=[f"job-photos/{PRO}/job1/a.jpg"])
    try:
        try:
            asyncio.run(P._erase_files(PRO))
            raised = False
        except RuntimeError as e:
            raised = "not configured" in str(e)
    finally:
        P.pg.fetch = real_fetch
    assert raised


def test_plan_states_what_survives():
    """The disclosure names the kept fields, so a retained record is no surprise."""
    src = Path(P.__file__).read_text()
    assert '"kept_fields_key": "pv_kept_fields"' in src


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("  FAIL", name, e)
    sys.exit(1 if fails else 0)
