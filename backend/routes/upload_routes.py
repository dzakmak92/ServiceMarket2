"""Uploads and signed downloads (Supabase Storage).

Every object is private. A download is a short-lived signed URL minted only
after the caller's ownership of the parent row has been checked — the object
key alone is never a credential.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from auth import get_current_user
from db import pg
from repositories import ownership
from repositories import pm as pm_repo
from routes._pro import require_pro_id, user_uuid
from services import staff_access, storage

router = APIRouter(prefix="/uploads", tags=["uploads"])

KIND_BUCKET = {
    "job_photo": storage.BUCKET_JOB_PHOTOS,
    "photo_before": storage.BUCKET_JOB_PHOTOS,
    "photo_after": storage.BUCKET_JOB_PHOTOS,
    "document": storage.BUCKET_DOCUMENTS,
    "receipt": storage.BUCKET_RECEIPTS,
    "logo": storage.BUCKET_LOGOS,
    "signature": storage.BUCKET_SIGNATURES,
}


async def _ensure_onboarding_profile(user: dict) -> bool:
    """Give a pro who is still in onboarding a bare business row to upload
    their documents under.

    The documents step is the last screen of sign-up, but the pro_profiles
    row was only created when that screen was finished. Every upload there
    therefore failed with 404 "Pro profile not found", shown to the pro in
    English. Storage keys begin with the profile id (storage.build_key) and
    /auth/onboarding only accepts refs under that prefix, so the row has to
    exist before the upload. It is an empty shell with every document
    'missing' (nothing shows in the admin queue); /auth/onboarding fills it
    through its existing `on conflict (user_id)` path.

    Only for a tradesperson whose onboarding is not complete: after that the
    row exists, and nobody else should get one by uploading a file. Returns
    whether a row may now exist (the caller looks it up again)."""
    if user.get("role") != "tradesperson" or user.get("onboarding_complete"):
        return False
    await pg.execute(
        "insert into pro_profiles (user_id) values ($1::uuid) on conflict (user_id) do nothing",
        str(user["id"]))
    return True


async def store(pro_id: str, file: UploadFile, *, kind: str, job_id: Optional[str],
                caption: Optional[str] = None, customer_visible: bool = False,
                created_by: Optional[str] = None, client_id: Optional[str] = None,
                taken_at: Optional[datetime] = None) -> dict:
    """Check, store and (with a job) attach one file. The caller has decided
    that the person may put it there; /api/my-work uses it as well.
    `client_id`: the row's id, chosen on the phone; when it was sent twice at
    once, the second file is deleted again and the first row is answered."""
    if not storage.is_configured():
        raise HTTPException(503, "Storage is not configured on this server.")
    bucket = KIND_BUCKET[kind]
    body = await file.read()
    if not body:
        raise HTTPException(400, "Empty file")
    if len(body) > storage.UPLOAD_BODY_LIMIT:
        # Only reachable off Vercel, which rejects the request first; the same
        # limit everywhere keeps local testing honest about production.
        raise HTTPException(413, f"File is {len(body) / 1048576:.1f} MB; uploads are limited to "
                                 f"{storage.UPLOAD_BODY_LIMIT // 1048576} MB. Photos are shrunk "
                                 f"automatically in the app; a larger PDF needs compressing first.")

    try:
        # What the file is, not what the client calls it.
        content_type = storage.check_upload(bucket, body)
        key = storage.build_key(pro_id, storage.upload_name(content_type), job_id=job_id)
        ref = await storage.upload(bucket, key, body, content_type=content_type)
    except storage.StorageError as e:
        raise HTTPException(400, str(e))

    out = {"storage_ref": ref, "filename": file.filename,
           "content_type": content_type, "size_bytes": len(body)}

    # A signed URL for the thumbnail the caller is about to render. Ephemeral
    # by design and returned as a convenience only: `storage_ref` is what gets
    # stored. A row holding a signed URL is a row that renders a broken image
    # an hour later, which is exactly what happened when photos were kept as
    # "/api/uploads/<id>" strings against a GridFS that no longer exists.
    try:
        out["url"] = await storage.signed_url(bucket, key)
    except storage.StorageError:
        out["url"] = None

    if job_id:
        # job_photo is a photo taken during the work.
        doc_kind = {"job_photo": "photo", "photo_before": "photo_before",
                    "photo_after": "photo_after", "receipt": "receipt",
                    "signature": "signature"}.get(kind, "other")
        out["document"] = await pm_repo.add_document(pro_id, job_id, {
            "kind": doc_kind, "storage_ref": ref, "filename": file.filename,
            "content_type": content_type, "size_bytes": len(body),
            "caption": caption, "customer_visible": customer_visible,
            "created_by": created_by, "client_id": client_id, "taken_at": taken_at,
        }, just_uploaded=True)
        if client_id and (not out["document"] or out["document"]["storage_ref"] != ref):
            await storage.delete(bucket, key)
    return out


# Two paths, one handler. /uploads is canonical and what this app now calls;
# /uploads/file is what every client called before the Postgres port, and a
# browser still holding the old bundle would otherwise upload into a 404.
#
# This is not the same thing as accepting two names for a field. A route alias
# is explicit and cannot be half-right: both paths run the same code. A
# silently-dropped field, as on the Kanban board, looks like it worked and did
# nothing. Aliases are safe; ambiguous payloads are not.
@router.post("", status_code=201)
@router.post("/file", status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    kind: str = Form(default="document"),
    job_id: Optional[str] = Form(default=None),
    caption: Optional[str] = Form(default=None),
    customer_visible: bool = Form(default=False),
    user: dict = Depends(get_current_user),
):
    """Upload and, when a job is named, attach it as a job document."""
    if not storage.is_configured():
        raise HTTPException(503, "Storage is not configured on this server.")
    if kind not in KIND_BUCKET:
        raise HTTPException(400, f"kind must be one of: {', '.join(KIND_BUCKET)}")

    # Office staff add files to jobs. The logo is a company setting, and a
    # document without a job lies with the licence and the export files.
    if user.get("staff") and (kind == "logo" or (not job_id and kind != "job_photo")):
        raise HTTPException(403, staff_access.NOT_ALLOWED)

    try:
        pro_id = await require_pro_id(user)
    except HTTPException as e:
        # A pro on the documents step of onboarding has no profile yet.
        if e.status_code != 404 or kind != "document" \
                or not await _ensure_onboarding_profile(user):
            raise
        pro_id = await require_pro_id(user)
    if job_id and not await pg.fetchval(
            "select 1 from jobs where id = $1 and pro_id = $2 and deleted_at is null",
            job_id, pro_id):
        raise HTTPException(404, "Job not found")

    return await store(pro_id, file, kind=kind, job_id=job_id, caption=caption,
                       customer_visible=customer_visible, created_by=await user_uuid(user))


def _staff_may(user: dict, bucket: str, key: str, *, delete: bool = False) -> None:
    if user.get("staff") and not staff_access.office_may_open(bucket, key, delete=delete):
        raise HTTPException(403, staff_access.NOT_ALLOWED)


@router.get("/signed")
async def get_signed_url(storage_ref: str, ttl: int = 3600,
                         user: dict = Depends(get_current_user)):
    """Mint a download URL, but only for an object this pro owns.

    Ownership is decided by the key prefix, which always begins with the
    owning pro's id — so a guessed ref belonging to someone else is refused
    rather than served.
    """
    if not storage.is_configured():
        raise HTTPException(503, "Storage is not configured on this server.")
    pro_id = await require_pro_id(user)
    try:
        bucket, key = storage.normalize_ref(storage_ref, pro_id=pro_id)
    except storage.InvalidRef:
        raise HTTPException(403, "Not your file")
    _staff_may(user, bucket, key)
    try:
        return {"url": await storage.signed_url(bucket, key, min(ttl, 86400))}
    except storage.StorageError as e:
        raise HTTPException(502, str(e))


@router.delete("")
async def delete_file(storage_ref: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    try:
        bucket, key = storage.normalize_ref(storage_ref, pro_id=pro_id)
    except storage.InvalidRef:
        raise HTTPException(403, "Not your file")
    _staff_may(user, bucket, key, delete=True)
    # Scoped to this pro's jobs as well as the key: the key check above is the
    # same normalised one every other path uses, and the row delete must not
    # reach further than the file delete does.
    await pg.execute(
        "delete from job_documents d using jobs j where d.job_id = j.id "
        "and j.pro_id = $2 and d.storage_ref = $1", f"{bucket}/{key}", pro_id)
    return {"deleted": await storage.delete(bucket, key)}


# ── Customer portal ────────────────────────────────────────────────────
portal_router = APIRouter(prefix="/portal", tags=["customer-portal"])


@portal_router.get("/{share_token}/documents")
async def portal_documents(share_token: str, ttl: int = 3600):
    """Only documents explicitly marked customer-visible.

    Before/after photos are the tradesperson's dispute shield, but a job also
    accumulates receipts and internal notes the customer has no business
    seeing. Default-hidden, opt-in visible.
    """
    rows = await pg.fetch(
        """
        select d.id, d.kind, d.storage_ref, d.filename, d.caption, d.created_at,
               j.pro_id::text as pro_id
          from job_documents d join jobs j on j.id = d.job_id
         where j.share_token = $1 and j.deleted_at is null and d.customer_visible
         order by d.created_at
        """, share_token)
    out = []
    for r in rows:
        # Never sign a key outside the job owner's prefix, whatever the row says.
        if not ownership.storage_ref_owned(r.pop("pro_id"), r["storage_ref"]):
            continue
        try:
            r["url"] = await storage.signed_url_for(r["storage_ref"], min(ttl, 86400))
        except storage.StorageError:
            r["url"] = None
        r.pop("storage_ref", None)     # never hand the raw key to the browser
        out.append(r)
    return {"documents": out}
