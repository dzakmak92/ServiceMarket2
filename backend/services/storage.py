"""Supabase Storage — replaces GridFS.

Five private buckets. Nothing is world-readable, and that is deliberate: job
photos show the inside of people's homes, licence uploads are identity
documents, and receipts are financial records. Under DSGVO a guessable public
URL to a customer's kitchen is a breach waiting to be reported.

Access is always a short-lived signed URL, minted by the backend only after
it has checked that the caller owns the row the object hangs off.

Object keys are `{pro_id}/{job_id}/{uuid}.{ext}`. Prefixing by pro means a
future storage RLS policy can scope on the path, and it makes an account
deletion a prefix delete rather than a hunt.

Requires in backend/.env:
    SUPABASE_URL=https://mctkeujyujhafhbyokvs.supabase.co
    SUPABASE_SERVICE_KEY=<service_role key>

The service key bypasses RLS, so it must never reach the browser. It is used
here only from the server.
"""
from __future__ import annotations

import logging
import mimetypes
import os
import uuid
from typing import Any, Iterable, Optional

import httpx

logger = logging.getLogger(__name__)

BUCKET_JOB_PHOTOS = "job-photos"
BUCKET_DOCUMENTS = "documents"
BUCKET_RECEIPTS = "receipts"
BUCKET_LOGOS = "logos"
BUCKET_SIGNATURES = "signatures"

# Kept in step with the bucket definitions in migration 008.
LIMITS: dict[str, int] = {
    BUCKET_JOB_PHOTOS: 15 * 1024 * 1024,
    BUCKET_DOCUMENTS: 20 * 1024 * 1024,
    BUCKET_RECEIPTS: 10 * 1024 * 1024,
    BUCKET_LOGOS: 2 * 1024 * 1024,
    BUCKET_SIGNATURES: 1 * 1024 * 1024,
}

# What one request through the API can carry, whatever the bucket allows.
# Vercel refuses a function body over 4.5 MB before this code runs; 4 MB
# leaves room for the multipart envelope. The bucket limits above still apply
# to files the server writes itself (PDF exports), which never cross that
# boundary. The browser shrinks photos to fit (frontend/src/utils/upload.js).
UPLOAD_BODY_LIMIT = 4 * 1024 * 1024

ALLOWED: dict[str, set[str]] = {
    BUCKET_JOB_PHOTOS: {"image/jpeg", "image/png", "image/webp", "image/heic"},
    BUCKET_DOCUMENTS: {"image/jpeg", "image/png", "image/webp", "application/pdf"},
    BUCKET_RECEIPTS: {"image/jpeg", "image/png", "image/webp", "application/pdf"},
    BUCKET_LOGOS: {"image/jpeg", "image/png", "image/webp", "image/svg+xml"},
    BUCKET_SIGNATURES: {"image/png", "image/svg+xml"},
}

DEFAULT_SIGNED_TTL = 3600  # 1 hour


class StorageError(RuntimeError):
    pass


def _base() -> str:
    url = os.environ.get("SUPABASE_URL")
    if not url:
        raise StorageError("SUPABASE_URL is not set")
    return url.rstrip("/")


def _key() -> str:
    k = os.environ.get("SUPABASE_SERVICE_KEY")
    if not k:
        raise StorageError("SUPABASE_SERVICE_KEY is not set")
    return k


def _headers(extra: Optional[dict] = None) -> dict:
    h = {"Authorization": f"Bearer {_key()}", "apikey": _key()}
    if extra:
        h.update(extra)
    return h


def is_configured() -> bool:
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_KEY"))


def build_key(pro_id: str, filename: str, *, job_id: Optional[str] = None) -> str:
    # Only letters and digits survive from the client's extension: the key is
    # later validated segment by segment (normalize_ref), and an extension
    # like ".%2e%2e" or ".a/b" must not be able to smuggle a path into it.
    ext = os.path.splitext(filename or "")[1].lower()[:10]
    ext = "." + "".join(c for c in ext if c.isascii() and c.isalnum()) if ext else ""
    ext = "" if ext == "." else ext
    mid = f"{job_id}/" if job_id else ""
    return f"{pro_id}/{mid}{uuid.uuid4().hex}{ext}"


def guess_type(filename: str, fallback: str = "application/octet-stream") -> str:
    return mimetypes.guess_type(filename or "")[0] or fallback


# Types only the server writes, never accepted from an upload: the
# accountant ZIP (routes/books_routes.py), which migration 108 lets the
# documents bucket hold.
SERVER_TYPES: dict[str, set[str]] = {
    BUCKET_DOCUMENTS: {"application/zip"},
}


def validate(bucket: str, content_type: str, size: int, *, server: bool = False) -> None:
    """Refuse before uploading rather than after.

    The bucket enforces this too, but a clear 400 beats a storage-layer error
    the tradesperson cannot act on. `server`: a file the server made itself,
    which may also be one of SERVER_TYPES.
    """
    allowed = ALLOWED.get(bucket)
    if server and allowed:
        allowed = allowed | SERVER_TYPES.get(bucket, set())
    if allowed and content_type not in allowed:
        raise StorageError(
            f"{content_type} is not accepted here. Allowed: {', '.join(sorted(allowed))}")
    limit = LIMITS.get(bucket)
    if limit and size > limit:
        raise StorageError(
            f"File is {size / 1e6:.1f} MB; the limit for this bucket is {limit / 1e6:.0f} MB.")


async def upload(bucket: str, key: str, data: bytes, *,
                 content_type: str = "application/octet-stream",
                 upsert: bool = False, server: bool = False) -> str:
    validate(bucket, content_type, len(data), server=server)
    url = f"{_base()}/storage/v1/object/{bucket}/{key}"
    headers = _headers({"Content-Type": content_type})
    if upsert:
        headers["x-upsert"] = "true"
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(url, content=data, headers=headers)
    if r.status_code >= 300:
        raise StorageError(f"upload failed ({r.status_code}): {r.text[:200]}")
    return f"{bucket}/{key}"


async def download(bucket: str, key: str) -> bytes:
    url = f"{_base()}/storage/v1/object/{bucket}/{key}"
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.get(url, headers=_headers())
    if r.status_code >= 300:
        raise StorageError(f"download failed ({r.status_code})")
    return r.content


async def signed_url(bucket: str, key: str, ttl: int = DEFAULT_SIGNED_TTL) -> str:
    """A time-limited URL the browser can fetch directly.

    Short-lived on purpose: the link ends up in a customer's inbox or a
    tradesperson's WhatsApp, and neither is a place a permanent URL to
    someone's home should live.
    """
    url = f"{_base()}/storage/v1/object/sign/{bucket}/{key}"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(url, json={"expiresIn": ttl},
                         headers=_headers({"Content-Type": "application/json"}))
    if r.status_code >= 300:
        raise StorageError(f"sign failed ({r.status_code}): {r.text[:200]}")
    return f"{_base()}/storage/v1{r.json()['signedURL']}"


async def delete(bucket: str, key: str) -> bool:
    url = f"{_base()}/storage/v1/object/{bucket}/{key}"
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.delete(url, headers=_headers())
    return r.status_code < 300


async def list_keys(bucket: str, prefix: str) -> list[str]:
    """Every object key under a prefix, descending into sub-folders.

    Supabase's list endpoint returns one level only: a job folder comes back
    as an entry with no id, not as the photos inside it. A sweep that stops
    there leaves every job photo behind, which is the failure this replaces.
    Raises on any error, because a listing that silently came back short is
    an erasure that silently came back short.
    """
    prefix = prefix.strip("/")
    keys: list[str] = []
    folders = [prefix]
    async with httpx.AsyncClient(timeout=60) as c:
        while folders:
            folder = folders.pop()
            offset = 0
            while True:
                r = await c.post(
                    f"{_base()}/storage/v1/object/list/{bucket}",
                    json={"prefix": folder, "limit": 1000, "offset": offset},
                    headers=_headers({"Content-Type": "application/json"}))
                if r.status_code >= 300:
                    raise StorageError(f"list failed ({r.status_code}): {r.text[:200]}")
                entries = r.json() or []
                for o in entries:
                    path = f"{folder}/{o['name']}" if folder else o["name"]
                    # Folders are synthesised by the API and carry no id.
                    if o.get("id") is None:
                        folders.append(path)
                    else:
                        keys.append(path)
                if len(entries) < 1000:
                    break
                offset += 1000
    return keys


async def delete_keys(bucket: str, keys: list[str]) -> int:
    """Delete these objects; raises unless the store accepted the request.

    Objects already gone count as deleted — a retried erasure must not fail
    on the files its first attempt removed.
    """
    keys = [k for k in dict.fromkeys(keys) if k]
    async with httpx.AsyncClient(timeout=60) as c:
        for i in range(0, len(keys), 500):
            chunk = keys[i:i + 500]
            r = await c.request("DELETE", f"{_base()}/storage/v1/object/{bucket}",
                                json={"prefixes": chunk},
                                headers=_headers({"Content-Type": "application/json"}))
            if r.status_code >= 300:
                raise StorageError(f"delete failed ({r.status_code}): {r.text[:200]}")
    return len(keys)


async def delete_prefix(bucket: str, prefix: str, *, keep: frozenset = frozenset()) -> int:
    """Delete everything under a prefix except the keys in `keep`.

    Used when a pro's account is erased. Keys start with `{pro_id}/`, so this
    also catches objects no row points at any more (an upload whose row was
    never written, a replaced PDF). `keep` holds what tax law still requires,
    such as the receipts behind retained expenses.
    """
    doomed = [k for k in await list_keys(bucket, prefix) if k not in keep]
    if not doomed:
        return 0
    return await delete_keys(bucket, doomed)


ALL_BUCKETS = (BUCKET_JOB_PHOTOS, BUCKET_DOCUMENTS, BUCKET_RECEIPTS,
               BUCKET_LOGOS, BUCKET_SIGNATURES)


ALL_BUCKETS = (BUCKET_JOB_PHOTOS, BUCKET_DOCUMENTS, BUCKET_RECEIPTS, BUCKET_LOGOS, BUCKET_SIGNATURES)


async def list_objects(bucket: str, prefix: str = "", *, page: int = 1000):
    """Yield {"key", "size"} for every object under `prefix`, recursively.

    Supabase lists one folder level per call and at most `page` entries at a
    time; a folder comes back as an entry without an id. Used by the backup
    tool, which has to find every object rather than the ones a row points at.
    """
    async with httpx.AsyncClient(timeout=60) as c:
        pending = [prefix.strip("/")]
        while pending:
            folder = pending.pop()
            offset = 0
            while True:
                r = await c.post(f"{_base()}/storage/v1/object/list/{bucket}",
                                 json={"prefix": folder, "limit": page, "offset": offset,
                                       "sortBy": {"column": "name", "order": "asc"}},
                                 headers=_headers({"Content-Type": "application/json"}))
                if r.status_code >= 300:
                    raise StorageError(f"list {bucket}/{folder} failed ({r.status_code}): {r.text[:200]}")
                items = r.json()
                for o in items:
                    key = f"{folder}/{o['name']}" if folder else o["name"]
                    if o.get("id") is None:
                        pending.append(key)
                    else:
                        yield {"key": key, "size": int((o.get("metadata") or {}).get("size") or 0)}
                if len(items) < page:
                    break
                offset += page


class InvalidRef(StorageError):
    """A storage ref that is malformed, outside the caller's prefix, or in a
    bucket the field does not take. Answered like a missing file."""


# Characters that mean something to a URL or a path resolver. A key this
# module builds never contains them; a ref that does was made up by a client.
_REF_FORBIDDEN = set("\\%?#\x00") | {chr(c) for c in range(0x20)} | {chr(0x7f)}
REF_MAX_LEN = 500


def normalize_ref(storage_ref: Optional[str], *, pro_id: Optional[str] = None,
                  buckets: Optional[Iterable[str]] = None) -> tuple[str, str]:
    """Validate a client-supplied ref and return (bucket, key).

    The only place that decides whether a ref is acceptable, so every read and
    write path asks the same question. A substring test for ".." is not
    enough: "a/./b", "a//b", a backslash or a percent-encoded dot all reach
    the storage API as something other than what the prefix check saw. So the
    key is checked segment by segment instead — no empty, "." or ".."
    segment, and nothing a URL or path resolver would reinterpret.

    `pro_id` requires the key to sit under that pro's prefix (build_key puts
    every object there). `buckets` limits which buckets the field may point
    into; by default any of this app's buckets, never an arbitrary one.
    """
    ref = (storage_ref or "").strip()
    if not ref or len(ref) > REF_MAX_LEN or "/" not in ref:
        raise InvalidRef("malformed storage ref")
    if any(c in _REF_FORBIDDEN for c in ref):
        raise InvalidRef("malformed storage ref")
    bucket, key = ref.split("/", 1)
    allowed = set(buckets) if buckets is not None else set(ALL_BUCKETS)
    if bucket not in allowed:
        raise InvalidRef("storage ref names a bucket this field does not take")
    segments = key.split("/")
    if len(segments) < 2 or any(s in ("", ".", "..") for s in segments):
        raise InvalidRef("malformed storage ref")
    if pro_id is not None and segments[0] != str(pro_id):
        raise InvalidRef("storage ref is outside this account")
    return bucket, key


def parse_ref(storage_ref: str) -> tuple[str, str]:
    """`bucket/key/with/slashes` → (bucket, key), validated (no owner check).

    Kept for the call sites that only need the split; it now refuses the same
    traversal shapes normalize_ref does, so no path can sign or delete a key
    the prefix check did not actually look at.
    """
    return normalize_ref(storage_ref)


async def exists(bucket: str, key: str) -> Optional[bool]:
    """Whether the object is there: True, False, or None when it cannot tell.

    Asks the sign endpoint, which the app already depends on and which
    refuses a missing object with "not_found". Anything else that goes wrong
    (no storage configured, a network error, an unexpected status) is None,
    so a storage hiccup never blocks saving an expense — the ref has passed
    the prefix check either way.
    """
    if not is_configured():
        return None
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"{_base()}/storage/v1/object/sign/{bucket}/{key}",
                             json={"expiresIn": 60},
                             headers=_headers({"Content-Type": "application/json"}))
    except httpx.HTTPError:
        return None
    if r.status_code < 300:
        return True
    body = r.text.lower()
    if r.status_code in (400, 404) and ("not_found" in body or "not found" in body):
        return False
    return None


async def signed_url_for(storage_ref: str, ttl: int = DEFAULT_SIGNED_TTL) -> str:
    return await signed_url(*parse_ref(storage_ref), ttl=ttl)
