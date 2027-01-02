"""Pro profile endpoints (Postgres).

The frontend has read /api/profile/pro since before the re-spine — the header,
navigation, settings, dashboard, calendar and billing pages all depend on it —
but the implementation lived in a MongoDB module that is not deployed. This is
that surface rebuilt against pro_profiles.

Three response fields are marketplace leftovers the UI still reads:
rating_avg, reviews_count and the review-derived badges. A one-sided tool has
no reviews, so they are reported as absent rather than invented. Removing them
from the payload would break the pages that read them; reporting them honestly
lets those sections render empty and be deleted with the UI that shows them.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlsplit

import asyncpg
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from auth import get_current_user
from db import pg
from services import trades, widget_cache
from routes._pro import require_pro_id
from services import storage
from services import invoice_readiness as readiness
from services.epc_qr import is_valid_iban, normalize_iban
from services.holidays import region_country
from services.tax_rules import RATES
from services.company_register import FIELDS as REGISTER_FIELDS

router = APIRouter(prefix="/profile", tags=["profile"])

# Columns a pro may set about their own business. Deliberately explicit: an
# allow-list means a new column is invisible to the API until someone decides
# it should be writable, rather than exposed the moment it is added.
# The account, as opposed to the business. Same reasoning as EDITABLE below:
# an allow-list, so a column added to `users` is invisible to this endpoint
# until somebody decides it should be writable. `email`, `role` and `banned`
# are absent on purpose — changing an email is an identity change and needs
# verification, not a PATCH.
ACCOUNT_EDITABLE = {
    "name", "given_name", "family_name", "phone", "address", "postal_code",
    "city", "country", "lang",
    "notif_email", "notif_email_marketing", "notif_new_message",
    "notif_job_status", "notif_payment_receipt",
}

EDITABLE = {
    "business_name", "contact_person", "tagline", "description",
    "hourly_rate", "years_experience", "service_categories", "service_areas",
    "languages_spoken", "invoice_country", "vat_id", "tax_number",
    "is_kleinunternehmer", "invoice_footer", "invoice_template",
    "business_address", "business_postal_code", "business_city",
    "business_country", "bank_account_holder", "bank_iban", "bank_bic",
    "bank_name", "service_center_lat", "service_center_lng",
    "service_radius_km", "website",
    # The business's own review link (migration 114).
    "review_url",
    # Company-register details (migration 111), all optional.
    *REGISTER_FIELDS,
}

LOGO_BUCKET = storage.BUCKET_LOGOS


def clean_vat_id(v: Optional[str]) -> Optional[str]:
    """Stored the way it is printed: upper case, no spaces or dots.

    Only the shape is checked (two-letter country prefix, then 2-13
    characters). Whether the number is live is a VIES question.
    An empty string is kept, so a pro can clear the field. Shared with
    onboarding (routes/auth_routes.OnboardingIn).
    """
    if v is None:
        return v
    clean = re.sub(r"[\s.\-]", "", v).upper()
    if clean and not re.fullmatch(r"[A-Z]{2}[0-9A-Z+*]{2,13}", clean):
        # PydanticCustomError, so the message reaches the screen without
        # Pydantic's "Value error, " prefix in front of it.
        raise PydanticCustomError(
            "vat_id_format",
            "UID / USt-IdNr. muss mit dem Länderkürzel beginnen, z. B. "
            "ATU12345678 oder DE123456789. (A VAT ID starts with its "
            "country code.)")
    # The two home countries have one fixed length each; "ATU123" was saved
    # and printed on invoices.
    full = {"AT": r"ATU\d{8}", "DE": r"DE\d{9}"}.get(clean[:2])
    if full and not re.fullmatch(full, clean):
        raise PydanticCustomError(
            "vat_id_format",
            "Eine österreichische UID ist ATU und 8 Ziffern, eine deutsche "
            "USt-IdNr. ist DE und 9 Ziffern. (ATU + 8 digits or DE + 9 digits.)")
    return clean


def clean_iban(v: Optional[str]) -> Optional[str]:
    """Optional, but never a wrong one: an IBAN that fails the check draws a
    payment QR that scans to nothing (services/epc_qr). Kept in the groups it
    was typed in, as the PDF prints it. "" clears it. Shared with onboarding."""
    if v is None:
        return v
    clean = normalize_iban(v)
    if clean and not is_valid_iban(clean):
        raise PydanticCustomError(
            "iban_format",
            "Die IBAN ist nicht gültig. Bitte prüfen oder leer lassen. "
            "(The IBAN is not valid.)")
    return " ".join(v.upper().split())


def clean_website(v: Optional[str]) -> Optional[str]:
    """The business's own website (migration 102): no spaces, at least one
    dot. Blank stays blank (Settings clears the field with it). Shared with
    onboarding (routes/auth_routes.OnboardingIn)."""
    if v is None:
        return v
    v = v.strip()
    if v and (any(ch.isspace() for ch in v) or "." not in v):
        raise PydanticCustomError(
            "website_format",
            "Bitte eine Website-Adresse wie www.beispiel.at eingeben oder leer lassen. "
            "(Not a website address.)")
    return v


REVIEW_URL_MAX = 500


def clean_review_url(v: Optional[str]) -> Optional[str]:
    """The link customers are asked to review the business under (migration
    114). https only, a real host name, no sign-in details. The address is
    never opened by the server. Blank stays blank (Settings clears with it)."""
    if v is None:
        return v
    v = v.strip()
    if not v:
        return ""
    bad = PydanticCustomError(
        "review_url_format",
        "Bitte den vollständigen Bewertungslink einfügen, beginnend mit https://, "
        "oder leer lassen. (Not an https link.)")
    if len(v) > REVIEW_URL_MAX or any(ch.isspace() or not ch.isprintable() for ch in v) \
            or any(ch in v for ch in '<>"\\`'):
        raise bad
    try:
        u = urlsplit(v)
        # A host with umlauts is checked in the form the network uses.
        host, port = (u.hostname or "").encode("idna").decode("ascii"), u.port
    except ValueError:
        raise bad from None
    if u.scheme != "https" or u.username is not None or u.password is not None or port not in (None, 443) \
            or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]", host):
        raise bad
    return v


class ProfilePatch(BaseModel):
    # Unknown fields are an error, not a no-op. Settings sent the tax number
    # as `invoice_tax_id`, which this model did not declare; Pydantic dropped
    # it without a word, the save reported success, and every invoice went
    # out without the pro's UID or Steuernummer.
    model_config = ConfigDict(extra="forbid")

    business_name: Optional[str] = Field(default=None, max_length=200)
    contact_person: Optional[str] = None
    tagline: Optional[str] = None
    description: Optional[str] = None
    hourly_rate: Optional[float] = Field(default=None, ge=0)
    years_experience: Optional[int] = Field(default=None, ge=0, le=80)
    service_categories: Optional[list[str]] = None
    service_areas: Optional[list[str]] = None
    languages_spoken: Optional[list[str]] = None
    invoice_country: Optional[str] = Field(default=None, pattern="^[A-Z]{2}$")
    vat_id: Optional[str] = None
    tax_number: Optional[str] = None
    is_kleinunternehmer: Optional[bool] = None
    invoice_footer: Optional[str] = None
    invoice_template: Optional[str] = None
    business_address: Optional[str] = None
    business_postal_code: Optional[str] = None
    business_city: Optional[str] = None
    business_country: Optional[str] = Field(default=None, pattern="^[A-Z]{2}$")
    bank_account_holder: Optional[str] = None
    bank_iban: Optional[str] = None
    bank_bic: Optional[str] = None
    bank_name: Optional[str] = None
    service_center_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    service_center_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    service_radius_km: Optional[int] = Field(default=None, ge=0, le=500)
    # The website pre-filled from an invite and confirmed at onboarding
    # (migration 102); editable and removable here. "" removes it.
    website: Optional[str] = Field(default=None, max_length=500)
    # Where customers are asked to review the business (migration 114). ""
    # removes it.
    review_url: Optional[str] = Field(default=None, max_length=1000)
    # Company-register details (migration 111). Optional; "" removes one.
    legal_form: Optional[str] = Field(default=None, max_length=80)
    register_seat: Optional[str] = Field(default=None, max_length=120)
    register_court: Optional[str] = Field(default=None, max_length=120)
    register_number: Optional[str] = Field(default=None, max_length=40)
    managing_directors: Optional[str] = Field(default=None, max_length=300)

    # Not a column. True when the pro confirmed the Kleinunternehmer answer
    # as it stands (Settings' "Steuerstatus bestätigen"); sending
    # is_kleinunternehmer itself confirms it too. Sets
    # tax_status_confirmed_at (migration 097).
    tax_status_confirmed: Optional[bool] = None

    @field_validator("vat_id")
    @classmethod
    def _vat_id(cls, v: Optional[str]) -> Optional[str]:
        return clean_vat_id(v)

    @field_validator("bank_iban")
    @classmethod
    def _iban(cls, v: Optional[str]) -> Optional[str]:
        return clean_iban(v)

    @field_validator("bank_bic")
    @classmethod
    def _bic(cls, v: Optional[str]) -> Optional[str]:
        clean = re.sub(r"\s", "", v).upper() if v is not None else v
        if clean and not re.fullmatch(r"[A-Z]{6}[0-9A-Z]{2}([0-9A-Z]{3})?", clean):
            raise PydanticCustomError(
                "bic_format",
                "Der BIC hat 8 oder 11 Zeichen, z. B. BKAUATWWXXX. Bitte prüfen "
                "oder leer lassen. (The BIC is not valid.)")
        return clean

    @field_validator("tax_number")
    @classmethod
    def _tax_number(cls, v: Optional[str]) -> Optional[str]:
        return v.strip()[:40] if v is not None else v

    @field_validator(*REGISTER_FIELDS)
    @classmethod
    def _register(cls, v: Optional[str]) -> Optional[str]:
        # One printed line: line breaks and runs of spaces become one space.
        return " ".join(v.split()) if v is not None else v

    @field_validator("website")
    @classmethod
    def _website(cls, v: Optional[str]) -> Optional[str]:
        return clean_website(v)

    @field_validator("review_url")
    @classmethod
    def _review_url(cls, v: Optional[str]) -> Optional[str]:
        return clean_review_url(v)

    @field_validator("business_name", "business_address")
    @classmethod
    def _not_blank(cls, v: Optional[str], info) -> Optional[str]:
        """Leave out to keep, but never set to blank.

        Every invoice prints the business name and address. Settings used to
        PATCH its whole form, and when GET /api/profile/pro had failed that
        form was still the empty default: one Save wrote '' over the name,
        address, UID and IBAN and said "saved". A blank name or address is
        now refused, and because the update is one statement the rest of
        such a wiping request is refused with it.
        """
        if v is None:
            return v
        clean = v.strip()
        if not clean:
            label = ("Firmenname" if info.field_name == "business_name"
                     else "Geschäftsadresse")
            raise PydanticCustomError(
                "blank_field",
                f"{label} darf nicht leer sein. (This field cannot be empty.)")
        return clean


class TemplatePatch(BaseModel):
    invoice_template: str = Field(min_length=1, max_length=40)


async def _payload(pro_id: str) -> dict:
    row = await pg.fetchrow("select * from pro_profiles where id = $1", pro_id)
    if not row:
        raise HTTPException(404, "Pro profile not found")

    # Counted rather than stored: a denormalised counter drifts the first time
    # a job is deleted or re-opened, and this is read far less often than jobs
    # change.
    completed = await pg.fetchval(
        "select count(*) from jobs where pro_id = $1 and status = 'completed'", pro_id) or 0

    data = dict(row)
    data["id"] = str(data["id"])
    data["user_id"] = str(data["user_id"])
    data["completed_jobs_count"] = completed
    # The calculators the admin switched on (NULL in the column = the default).
    data["enabled_trades"] = trades.effective(data.get("enabled_trades"))
    # The navigation reads these. Invoices and taxes are in every plan.
    # Projekte follow the plan (services/plans.py, migration 098): shown
    # when the plan includes them, and also when the business already has
    # projects, which stay readable after a downgrade or the trial's end.
    # The routes enforce the plan themselves (services/plan_guard.py); these
    # flags only decide what the menu offers.
    from services import plan_guard
    projects = True
    if await plan_guard.ready():
        eff = await plan_guard.effective_for(pro_id, await plan_guard.owner_is_admin(pro_id))
        projects = eff.feature("projects")
    data["has_invoice_toolkit"] = True
    data["has_tax_toolkit"] = True
    data["has_pm_toolkit"] = projects or bool(await pg.fetchval(
        "select 1 from jobs where pro_id = $1 and mode = 'project' and deleted_at is null limit 1",
        pro_id))
    data["portfolio_photos"] = data.get("portfolio_photos") or []
    # No reviews exist without a marketplace. Absent, not zero — zero would
    # render as "0.0 stars" and read like a bad rating.
    data["rating_avg"] = None
    data["reviews_count"] = 0
    # A number, not a list. This was `[]` — the marketplace's per-lead fee
    # records — and the settings screen renders it with `.toFixed(2)`, so the
    # whole page threw "toFixed is not a function" and rendered nothing at
    # all. There are no lead fees in the one-sided product; the subscription
    # is billed elsewhere, so the figure a pro owes this month is zero.
    data["monthly_fees"] = 0.0
    if data.get("logo_file_id"):
        try:
            data["logo_url"] = await storage.signed_url_for(data["logo_file_id"])
        except Exception:  # noqa: BLE001 — a missing logo must not 500 the page
            data["logo_url"] = None
    else:
        data["logo_url"] = None
    return data


# What an employee in the office reads of the business (migration 113): what
# the calculation and the documents need. Named one by one, so a new column
# stays with the owner; the bank data, the proofs, the DATEV settings and the
# plan are not here on purpose.
OFFICE_FIELDS = frozenset({
    "id", "business_name", "contact_person", "tagline", "description", "hourly_rate",
    "years_experience", "service_categories", "service_areas", "languages_spoken",
    "invoice_country", "vat_id", "tax_number", "is_kleinunternehmer", "tax_status_confirmed_at",
    "invoice_footer", "invoice_template", "business_address", "business_postal_code",
    "business_city", "business_country", "website", "legal_form", "logo_url",
    "service_center_lat", "service_center_lng", "service_radius_km", "enabled_trades",
    "skonto_pct", "skonto_days", "rates_confirmed_at", "holiday_region", "created_at",
    "completed_jobs_count", "portfolio_photos", "rating_avg", "reviews_count",
    "has_invoice_toolkit", "has_tax_toolkit", "has_pm_toolkit",
})


@router.get("/pro")
async def get_pro_profile(user: dict = Depends(get_current_user)):
    data = await _payload(await require_pro_id(user))
    if user.get("staff"):
        bank = bool(data.get("bank_iban"))
        data = {k: v for k, v in data.items() if k in OFFICE_FIELDS}
        data["has_tax_toolkit"] = False
        # Whether there is an account, not which: the invoice screens warn
        # when an invoice would go out without one.
        data["has_bank_account"] = bank
    return data


@router.patch("/pro")
async def patch_pro_profile(body: ProfilePatch, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = {k: v for k, v in body.model_dump(exclude_none=True).items() if k in EDITABLE}
    if "website" in data:
        data["website"] = data["website"] or None
    if "review_url" in data:
        data["review_url"] = data["review_url"] or None
    for k in REGISTER_FIELDS:
        if k in data:
            data[k] = data[k] or None
    # Answering the Kleinunternehmer question, by changing the switch or by
    # confirming it as it is, records when (migration 097). Settings sends
    # only changed fields, hence the separate confirm flag.
    confirm = "is_kleinunternehmer" in data or bool(body.tax_status_confirmed)
    if not data and not confirm:
        return await _payload(pro_id)
    # The VAT of every new document is read from invoice_country, and no
    # screen sets it: a business that corrected its address to Germany kept
    # invoicing at 20 %. Other countries have no rates here, so the tax
    # country stays and the settings screen says so.
    if data.get("business_country") in RATES:
        data.setdefault("invoice_country", data["business_country"])
    before = None
    if "invoice_country" in data:
        before = await pg.fetchrow(
            "select invoice_country, holiday_region from pro_profiles where id = $1", pro_id)
    moved = bool(before) and before["invoice_country"] != data["invoice_country"]
    if "service_categories" in data:
        # The profile may not claim a trade the business is not enabled for
        # (migration 091). Before the first choice there is nothing to
        # compare with, so Settings sends the choice through /trades/initial.
        stored = await trades.stored_for(pro_id)
        trades.check_categories(data["service_categories"], trades.effective(stored))

    cols = list(data)
    sets = "".join(f"{c} = ${i}, " for i, c in enumerate(cols, start=2))
    if confirm:
        sets += "tax_status_confirmed_at = now(), "
    if moved and before["holiday_region"] \
            and region_country(before["holiday_region"]) != data["invoice_country"]:
        sets += "holiday_region = null, "
    await pg.execute(
        f"update pro_profiles set {sets}updated_at = now() where id = $1",
        pro_id, *data.values())
    if moved:
        from repositories import quotes
        await quotes.retax_drafts(pro_id)
    # Name, city, country and hourly rate show in the website widget.
    widget_cache.invalidate_pro(pro_id)
    return await _payload(pro_id)


@router.get("/pro/readiness")
async def invoice_readiness(user: dict = Depends(get_current_user)):
    """"Bereit zum Rechnungen schreiben": what is still missing before this
    business can issue a complete invoice (services/invoice_readiness)."""
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow("select * from pro_profiles where id = $1", pro_id)
    if not row:
        raise HTTPException(404, "Pro profile not found")
    return readiness.readiness(dict(row))


class DocumentIn(BaseModel):
    # A ref returned by POST /api/uploads (kind=document), or null to remove.
    storage_ref: Optional[str] = Field(default=None, max_length=500)


# kind in the URL → the column pair it writes. The documents are optional at
# onboarding (where /api/uploads creates a bare profile row to upload under
# and /auth/onboarding stores the refs), so this is where later ones arrive.
_DOC_COLUMNS = {
    "licence": ("licence_file_id", "licence_status"),
    "insurance": ("insurance_file_id", "insurance_status"),
    "meister": ("meister_file_id", "meister_status"),
}


@router.put("/pro/documents/{kind}")
async def set_document(kind: str, body: DocumentIn, user: dict = Depends(get_current_user)):
    cols = _DOC_COLUMNS.get(kind)
    if not cols:
        raise HTTPException(400, f"kind must be one of: {', '.join(_DOC_COLUMNS)}")
    pro_id = await require_pro_id(user)
    ref = (body.storage_ref or "").strip() or None
    if ref:
        # Only a file this pro uploaded to the documents bucket. Without the
        # check a pro could point their badge at anyone's file.
        try:
            storage.normalize_ref(ref, pro_id=pro_id, buckets=(storage.BUCKET_DOCUMENTS,))
        except storage.InvalidRef:
            raise HTTPException(400, "Invalid document reference")
        if await storage.exists(*storage.parse_ref(ref)) is False:
            raise HTTPException(400, "Invalid document reference")
    file_col, status_col = cols
    # A new file goes back into the review queue; removing it clears the badge.
    await pg.execute(
        f"update pro_profiles set {file_col} = $2, {status_col} = $3, updated_at = now() "
        f"where id = $1",
        pro_id, ref, "pending" if ref else "missing")
    # The badges follow the statuses (as in admin verify_pro): a replaced or
    # removed document is no longer the one that was checked.
    await pg.execute(
        """
        update pro_profiles
           set is_licensed = (licence_status = 'verified'),
               is_verified = (licence_status = 'verified'),
               is_insured  = (insurance_status = 'verified')
         where id = $1
        """, pro_id)
    return await _payload(pro_id)


@router.patch("/pro/invoice-template")
async def set_invoice_template(body: TemplatePatch, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await pg.execute(
        "update pro_profiles set invoice_template = $2, updated_at = now() where id = $1",
        pro_id, body.invoice_template)
    return {"invoice_template": body.invoice_template}


async def logo_on_invoices(pro_id: str, ref: str) -> bool:
    """Whether an issued invoice of this business names `ref` as its logo.
    True when unsure: keeping a file is cheaper than an invoice without the
    logo it was issued with."""
    try:
        return bool(await pg.fetchval(
            "select exists (select 1 from invoices where pro_id = $1 and status <> 'draft' "
            "and pro_snapshot->>'logo_file_id' = $2)", pro_id, ref))
    except Exception:  # noqa: BLE001
        return True


@router.post("/pro/logo", status_code=201)
async def upload_logo(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not storage.is_configured():
        raise HTTPException(503, "File storage is not configured")

    data = await file.read()
    try:
        # What the file is, not what the client calls it.
        content_type = storage.check_upload(LOGO_BUCKET, data)
        key = storage.build_key(pro_id, storage.upload_name(content_type))
        ref = await storage.upload(LOGO_BUCKET, key, data, content_type=content_type)
    except storage.StorageError as exc:
        # "2 MB limit" is something the caller can act on; a 500 is not.
        raise HTTPException(400, str(exc)) from exc

    # Replace rather than accumulate: the previous logo is unreachable once the
    # row points elsewhere, and leaving it costs storage forever. Unless an
    # issued invoice carries it (its pro_snapshot names the file): its PDF may
    # still have to be drawn (archived on first download when the archive at
    # issue failed), and it must show the logo it was issued with.
    old = await pg.fetchval("select logo_file_id from pro_profiles where id = $1", pro_id)
    await pg.execute(
        "update pro_profiles set logo_file_id = $2, logo_content_type = $3, "
        "updated_at = now() where id = $1", pro_id, ref, content_type)
    if old and old != ref and not await logo_on_invoices(pro_id, old):
        try:
            await storage.delete(*storage.parse_ref(old))
        except Exception:  # noqa: BLE001 — an orphaned file is not worth a 500
            pass
    return await _payload(pro_id)


@router.delete("/pro/logo")
async def delete_logo(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    ref = await pg.fetchval("select logo_file_id from pro_profiles where id = $1", pro_id)
    await pg.execute(
        "update pro_profiles set logo_file_id = null, logo_content_type = null, "
        "updated_at = now() where id = $1", pro_id)
    if ref and not await logo_on_invoices(pro_id, ref):
        try:
            await storage.delete(*storage.parse_ref(ref))
        except Exception:  # noqa: BLE001
            pass
    return {"deleted": True}


# ── The account behind the business ────────────────────────────────────
class AccountPatch(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    postal_code: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = Field(default=None, pattern="^[A-Z]{2}$")
    lang: Optional[str] = Field(default=None, pattern="^(de|en|tr|es)$")
    notif_email: Optional[bool] = None
    notif_email_marketing: Optional[bool] = None
    notif_new_message: Optional[bool] = None
    notif_job_status: Optional[bool] = None
    notif_payment_receipt: Optional[bool] = None


ACCOUNT_OUT = ("id", "email", "name", "given_name", "family_name", "role",
               "country", "lang", "phone", "address", "postal_code", "city",
               "onboarding_complete", "is_email_verified",
               "notif_email", "notif_email_marketing", "notif_new_message",
               "notif_job_status", "notif_payment_receipt")


def _account(row) -> dict:
    out = {k: row[k] for k in ACCOUNT_OUT if k in row}
    out["id"] = str(out["id"])
    return out


@router.get("", tags=["profile"])
async def get_account(user: dict = Depends(get_current_user)):
    row = await pg.fetchrow(
        "select * from users where id = $1 and deleted_at is null", user["id"])
    if not row:
        raise HTTPException(404, "Account not found")
    return _account(row)


@router.patch("", tags=["profile"])
async def patch_account(body: AccountPatch, user: dict = Depends(get_current_user)):
    """Name, contact details and notification preferences.

    Separate from /profile/pro because they are different things: this is the
    person, that is the business. The settings screen has always sent both in
    one save and there was nothing here to receive this half — every name,
    phone number and notification toggle a pro changed was silently discarded.
    """
    data = {k: v for k, v in body.model_dump(exclude_none=True).items()
            if k in ACCOUNT_EDITABLE}
    if not data:
        raise HTTPException(400, "Nothing to update")

    cols = list(data)
    sets = ", ".join(f"{c} = ${i + 2}" for i, c in enumerate(cols))
    row = await pg.fetchrow(
        f"update users set {sets}, updated_at = now() "
        f"where id = $1 and deleted_at is null returning *",
        user["id"], *data.values())
    if not row:
        raise HTTPException(404, "Account not found")
    return _account(row)


# ── Learned rates ──────────────────────────────────────────────────────
class RateIn(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    amount: float = Field(gt=0, le=100000)
    label: Optional[str] = Field(default=None, max_length=120)
    unit: Optional[str] = Field(default=None, max_length=20)


class PriceIndexIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    opt_in: bool


class SkontoIn(BaseModel):
    """The business's default Skonto (Wave E P02, calc_tool-11). Both null
    switches it off. New quotes start with it; each quote can override it."""
    model_config = ConfigDict(extra="forbid")
    skonto_pct: Optional[float] = Field(default=None, gt=0, lt=100)
    skonto_days: Optional[int] = Field(default=None, ge=1, le=180)


@router.get("/pro/skonto")
async def get_skonto(user: dict = Depends(get_current_user)):
    row = await pg.fetchrow(
        "select skonto_pct, skonto_days from pro_profiles where id = $1",
        await require_pro_id(user))
    return {"skonto_pct": (row or {}).get("skonto_pct"),
            "skonto_days": (row or {}).get("skonto_days")}


@router.put("/pro/skonto")
async def set_skonto(body: SkontoIn, user: dict = Depends(get_current_user)):
    if (body.skonto_pct is None) != (body.skonto_days is None):
        raise HTTPException(400, "Skonto braucht einen Prozentsatz und eine Frist in Tagen.")
    row = await pg.fetchrow(
        "update pro_profiles set skonto_pct = $2, skonto_days = $3 where id = $1 "
        "returning skonto_pct, skonto_days",
        await require_pro_id(user), body.skonto_pct, body.skonto_days)
    return {"skonto_pct": row["skonto_pct"], "skonto_days": row["skonto_days"]}


@router.get("/pro/price-index")
async def get_price_index_opt_in(user: dict = Depends(get_current_user)):
    """Whether this business contributes to the pooled price index (086)."""
    row = await pg.fetchrow(
        "select price_index_opt_in, price_index_opt_in_at from pro_profiles where id = $1",
        await require_pro_id(user))
    return {"opt_in": bool((row or {}).get("price_index_opt_in")),
            "opt_in_at": (row or {}).get("price_index_opt_in_at")}


@router.put("/pro/price-index")
async def set_price_index_opt_in(body: PriceIndexIn, user: dict = Depends(get_current_user)):
    """Switch the contribution on or off.

    Off rebuilds the index straight away, so this business's quotes are out of
    it when the switch says so; should that fail, the daily rebuild (which
    starts from scratch, services/price_index.py) takes them out tomorrow."""
    row = await pg.fetchrow(
        """update pro_profiles
              set price_index_opt_in = $2,
                  price_index_opt_in_at = case when $2 then now() else price_index_opt_in_at end
            where id = $1
        returning price_index_opt_in, price_index_opt_in_at""",
        await require_pro_id(user), body.opt_in)
    if not body.opt_in:
        from services import price_index
        try:
            await price_index.recompute()
        except Exception:  # noqa: BLE001 — the switch is saved; tomorrow's run removes them
            import logging
            logging.getLogger(__name__).exception("price index rebuild after opt-out failed")
    return {"opt_in": bool(row["price_index_opt_in"]), "opt_in_at": row["price_index_opt_in_at"]}


@router.get("/pro/rates")
async def list_rates(user: dict = Depends(get_current_user)):
    """What this business charges, and the evidence for it.

    The spread is shown beside the median because a rate built from prices
    between 38 and 92 EUR means something different from one built from prices
    between 61 and 64, and a single number cannot tell a pro which they have.
    """
    from repositories import rates as rates_repo
    rows = await rates_repo.detail(await require_pro_id(user))
    return {"rates": [dict(r) for r in rows], "total": len(rows)}


@router.put("/pro/rates")
async def set_rate(body: RateIn, user: dict = Depends(get_current_user)):
    """Override a learned rate by hand.

    Marked `is_manual`, and learning never touches it again. A figure somebody
    typed on purpose is an instruction; letting the next two accepted quotes
    outvote it would make this screen a suggestion box. Samples keep accruing
    underneath, so the spread stays visible and the override can be reverted
    by deleting it.
    """
    from repositories import rates as rates_repo
    row = await rates_repo.set_manual(
        await require_pro_id(user), body.key.strip(), body.amount,
        label=body.label, unit=body.unit)
    return dict(row)


@router.delete("/pro/rates/{key:path}")
async def clear_rate(key: str, user: dict = Depends(get_current_user)):
    """Drop a manual override and fall back to what the quotes showed."""
    from repositories import rates as rates_repo
    pro_id = await require_pro_id(user)
    async with pg.transaction() as con:
        deleted = await con.fetchval(
            "delete from pro_rates where pro_id = $1 and key = $2 returning 1",
            pro_id, key)
        if not deleted:
            raise HTTPException(404, "Rate not found")
        # Rebuild from the samples, if there are any. A pro who clears an
        # override should get their measured rate back, not the catalogue.
        await rates_repo._recompute(con, pro_id, key)
    return {"deleted": True,
            "relearned": await pg.fetchval(
                "select amount from pro_rates where pro_id = $1 and key = $2",
                pro_id, key)}


# ── Gewerk: chosen once, changed only with Gewerbeschein and admin approval ──
# Migration 091. A business sees only the catalogue of its own trade; the
# trade is set at onboarding (or once here, if onboarding named none), and
# every later change is a request an admin decides.

class InitialTradesIn(BaseModel):
    trades: list[str] = Field(min_length=1, max_length=25)


class TradeRequestIn(BaseModel):
    # The complete list the business wants afterwards, not a delta.
    trades: list[str] = Field(min_length=1, max_length=25)
    licence_ref: str = Field(min_length=1, max_length=500)
    note: Optional[str] = Field(default=None, max_length=1000)


def _catalogue_trades(requested: list[str]) -> list[str]:
    """Offered catalogue trades only, in display order. Folierung is not
    requested here; an admin switches it on."""
    from services import estimator
    unknown = sorted(set(requested) - set(estimator.OFFERED_TRADES))
    if unknown:
        raise HTTPException(422, f"Unbekanntes Gewerk: {', '.join(unknown)}")
    return [t for t in estimator.OFFERED_TRADES if t in requested]


def _request_out(r) -> dict:
    d = dict(r)
    d["id"] = str(d["id"])
    d.pop("pro_id", None)
    d.pop("decided_by", None)
    d.pop("licence_ref", None)
    return d


@router.get("/trades")
async def my_trades(user: dict = Depends(get_current_user)):
    """The business's trades, whether they are chosen yet, and its requests."""
    from services import estimator
    pro_id = await require_pro_id(user)
    stored = await trades.stored_for(pro_id)
    rows = await pg.fetch(
        "select * from trade_change_requests where pro_id = $1 "
        "order by created_at desc limit 10", pro_id)
    reqs = [_request_out(r) for r in rows]
    return {
        "enabled": trades.effective(stored),
        "chosen": stored is not None,
        "offered": [{"key": k, "label": trades.LABELS.get(k, k)} for k in estimator.OFFERED_TRADES],
        "pending": next((r for r in reqs if r["status"] == "pending"), None),
        "requests": reqs,
    }


@router.post("/trades/initial")
async def choose_trades(body: InitialTradesIn, user: dict = Depends(get_current_user)):
    """The first choice, for a business that never named a trade. Once.

    An account opened through an invite (migration 102): a trade its invite
    took from the prospect is not switched on here either, the same as at
    onboarding; it goes into a request (source 'invite') the admin decides,
    and the admins are told."""
    from services import prospect_sales
    pro_id = await require_pro_id(user)
    chosen = _catalogue_trades(body.trades)
    if not chosen:
        raise HTTPException(422, "Bitte mindestens ein Gewerk wählen.")
    pending: list[str] = []
    async with pg.transaction() as con:
        cats = await con.fetchval(
            "select service_categories from pro_profiles where id = $1 and enabled_trades is null for update", pro_id)
        offered = await prospect_sales.invite_trades(con, user["id"])
        own, pending = prospect_sales.split_trades(chosen, offered or [])
        done = await con.fetchval(
            "update pro_profiles set enabled_trades = $2, service_categories = $3, updated_at = now() "
            "where id = $1 and enabled_trades is null returning id",
            pro_id, own, trades.categories_for(own, cats))
        if not done:
            raise HTTPException(409, "Ihr Gewerk ist bereits festgelegt. Eine Änderung beantragen "
                                     "Sie mit Ihrem Gewerbeschein.")
        if pending:
            await prospect_sales.request_invite_trades(con, pro_id, own, pending)
    widget_cache.invalidate_pro(pro_id)
    if pending:
        await prospect_sales.notify_invite_trade(pg, user["id"], pending)
    return await my_trades(user)


@router.post("/trade-requests", status_code=201)
async def request_trade_change(body: TradeRequestIn, user: dict = Depends(get_current_user)):
    """Change or add a trade: with the Gewerbeschein, decided by an admin."""
    pro_id = await require_pro_id(user)
    stored = await trades.stored_for(pro_id)
    if stored is None:
        raise HTTPException(409, "Sie haben noch kein Gewerk gewählt. Die erste Wahl braucht "
                                 "keinen Antrag.")
    wanted = _catalogue_trades(body.trades)
    current = [t for t in trades.effective(stored) if t != trades.FOLIERUNG]
    if wanted == current:
        raise HTTPException(422, "Das sind bereits Ihre Gewerke.")
    ref = body.licence_ref.strip()
    # Only a file this business uploaded to the documents bucket, as for the
    # documents in Settings: otherwise a request could point at anyone's file.
    try:
        storage.normalize_ref(ref, pro_id=pro_id, buckets=(storage.BUCKET_DOCUMENTS,))
    except storage.InvalidRef:
        raise HTTPException(400, "Ungültiger Gewerbeschein")
    if await storage.exists(*storage.parse_ref(ref)) is False:
        raise HTTPException(400, "Ungültiger Gewerbeschein")
    note = (body.note or "").strip() or None
    try:
        row = await pg.fetchrow(
            "insert into trade_change_requests (pro_id, current_trades, requested_trades, "
            "licence_ref, note) values ($1, $2, $3, $4, $5) returning *",
            pro_id, current, wanted, ref, note)
    except asyncpg.UniqueViolationError:
        raise HTTPException(409, "Es gibt bereits einen offenen Antrag. Bitte warten Sie auf "
                                 "die Entscheidung oder ziehen Sie ihn zurück.")
    return _request_out(row)


@router.delete("/trade-requests/{request_id}")
async def withdraw_trade_request(request_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow(
        "update trade_change_requests set status = 'withdrawn', decided_at = now() "
        "where id::text = $1 and pro_id = $2 and status = 'pending' returning *",
        request_id, pro_id)
    if not row:
        raise HTTPException(404, "Kein offener Antrag")
    return _request_out(row)
