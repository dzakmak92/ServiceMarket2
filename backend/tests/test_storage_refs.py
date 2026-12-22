"""Storage refs: normalisation, prefix ownership, bucket scope, existence.

No database or storage needed; the storage API is a mocked httpx transport.
Run with: python -m pytest -q backend/tests/test_storage_refs.py
"""
import asyncio
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import ownership  # noqa: E402
from services import storage  # noqa: E402

PRO = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"


@pytest.mark.parametrize("ref", [
    f"documents/{PRO}/a.pdf",
    f"job-photos/{PRO}/job/x.jpg",
    f"  receipts/{PRO}/abc.png  ",          # surrounding space is trimmed
])
def test_good_refs_pass(ref):
    assert ownership.storage_ref_owned(PRO, ref)


@pytest.mark.parametrize("ref", [
    f"documents/{PRO}/../{OTHER}/a.pdf",     # classic traversal
    f"documents/{PRO}/./a.pdf",              # dot segment
    f"documents/{PRO}//a.pdf",               # empty segment
    f"documents/{PRO}/..",                   # trailing traversal
    f"documents/{PRO}\\..\\{OTHER}/a.pdf",   # backslash
    f"documents/{PRO}/%2e%2e/{OTHER}/a.pdf",  # encoded dots
    f"documents/{PRO}/a.pdf?x=1",            # query string
    f"documents/{PRO}/a.pdf#frag",
    f"documents/{PRO}/a\x00.pdf",            # control character
    f"documents/{OTHER}/a.pdf",              # someone else's prefix
    f"documents/{PRO}",                      # no object under the prefix
    f"{PRO}/a.pdf",                          # bucket missing
    f"secret-bucket/{PRO}/a.pdf",            # not one of this app's buckets
    f"documents/{PRO}/" + "a" * 600,         # absurd length
    "   ",                                   # blank is not a ref
])
def test_bad_refs_refused(ref):
    assert not ownership.storage_ref_owned(PRO, ref)


def test_empty_ref_means_nothing_to_check():
    assert ownership.storage_ref_owned(PRO, None)


def test_bucket_scope():
    ref = f"logos/{PRO}/l.png"
    assert ownership.storage_ref_owned(PRO, ref)
    assert not ownership.storage_ref_owned(PRO, ref, ("receipts", "documents"))
    with pytest.raises(ownership.NotOwned):
        ownership.require_storage_ref(PRO, ref, ("signatures",))


def test_parse_ref_refuses_traversal_too():
    with pytest.raises(storage.InvalidRef):
        storage.parse_ref(f"documents/{PRO}/../x")
    assert storage.parse_ref(f"documents/{PRO}/a.pdf") == ("documents", f"{PRO}/a.pdf")


def test_build_key_keeps_only_a_plain_extension():
    for name, ext in [("a.PDF", ".pdf"), ("x.%2e%2e", ".2e2e"), ("noext", ""),
                      ("weird.j p g", ".jpg"), ("dots.", "")]:
        key = storage.build_key(PRO, name, job_id="job1")
        assert key.startswith(f"{PRO}/job1/")
        assert key.endswith(ext) if ext else "." not in key.rsplit("/", 1)[1]
        storage.normalize_ref(f"documents/{key}", pro_id=PRO)   # always valid


def _mock_storage(monkeypatch, handler):
    monkeypatch.setenv("SUPABASE_URL", "https://storage.invalid")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "test-key")
    real = httpx.AsyncClient

    def factory(*a, **kw):
        kw["transport"] = httpx.MockTransport(handler)
        return real(*a, **kw)

    monkeypatch.setattr(storage.httpx, "AsyncClient", factory)


def test_exists_true_false_unknown(monkeypatch):
    def handler(request: httpx.Request):
        path = request.url.path
        assert path.startswith("/storage/v1/object/sign/documents/")
        if path.endswith("there.pdf"):
            return httpx.Response(200, json={"signedURL": "/object/sign/x?token=t"})
        if path.endswith("gone.pdf"):
            return httpx.Response(400, json={"statusCode": "404", "error": "not_found",
                                             "message": "Object not found"})
        return httpx.Response(503, text="upstream down")

    _mock_storage(monkeypatch, handler)
    run = asyncio.run
    assert run(storage.exists("documents", f"{PRO}/there.pdf")) is True
    assert run(storage.exists("documents", f"{PRO}/gone.pdf")) is False
    assert run(storage.exists("documents", f"{PRO}/flaky.pdf")) is None


def test_exists_unknown_without_storage(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_KEY", raising=False)
    assert asyncio.run(storage.exists("documents", f"{PRO}/a.pdf")) is None


def test_require_stored_file(monkeypatch):
    def handler(request):
        if request.url.path.endswith("gone.pdf"):
            return httpx.Response(400, json={"error": "not_found"})
        return httpx.Response(200, json={"signedURL": "/x"})

    _mock_storage(monkeypatch, handler)
    asyncio.run(ownership.require_stored_file(PRO, f"receipts/{PRO}/ok.pdf", ("receipts",)))
    asyncio.run(ownership.require_stored_file(PRO, None))
    with pytest.raises(ownership.NotOwned):
        asyncio.run(ownership.require_stored_file(PRO, f"receipts/{PRO}/gone.pdf", ("receipts",)))
    with pytest.raises(ownership.NotOwned):
        asyncio.run(ownership.require_stored_file(PRO, f"receipts/{PRO}/../x/ok.pdf"))
