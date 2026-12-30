"""Data-subject rights (Postgres).

Art. 15 gives one month to answer an access request and Art. 17 the same for
erasure. Both buttons in the UI 404'd, which means the clock would have been
running the first time anyone pressed one and nothing would have happened.

The endpoints are ordinary. What is not ordinary is that erasure here has to
refuse part of its own request: invoices carry a seven-to-ten year retention
obligation that Art. 17(3)(b) explicitly exempts, so "delete everything" is
not a thing this application may do. It deletes what it can, keeps what it
must, and tells the user which is which — see `repositories/privacy.py`.
"""
from __future__ import annotations

import io
import hmac
import ipaddress
import json
import logging
import zipfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

from auth import get_current_user, require_admin
from repositories import privacy as repo

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/privacy", tags=["privacy"])
me_router = APIRouter(prefix="/me", tags=["privacy"])


def _ip(request: Request) -> Optional[str]:
    """The address, once, from the proxy header Vercel sets.

    Taken for the consent trail only. Art. 7(1) wants the circumstances of
    consent demonstrable, and an address with no timestamp beside it would
    prove nothing while still being personal data.

    Validated before it is returned, because the three columns it feeds are
    `inet` and asyncpg raises DataError on anything that is not an address —
    which would lose the consent record itself. The header is client-supplied
    data on the way in, so `X-Forwarded-For: nonsense` is enough to make the
    insert fail; dropping an unparseable address costs a line of provenance,
    while the alternative costs the evidence the article asks for.
    """
    fwd = request.headers.get("x-forwarded-for", "")
    first = fwd.split(",")[0].strip() if fwd else ""
    candidate = first or (request.client.host if request.client else None)
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


class ConsentIn(BaseModel):
    # Not settable. Necessary cookies are not consented to, they are
    # necessary — offering a toggle would misrepresent the legal basis.
    cookies_analytics: bool = False
    cookies_marketing: bool = False
    marketing_emails: bool = False
    policy_version: Optional[str] = None


class MarketingIn(BaseModel):
    marketing_emails: bool


class DataRightsIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    request_type: str = Field(
        pattern="^(access|rectification|erasure|restriction|portability|object|withdraw_consent)$")
    details: Optional[str] = Field(default=None, max_length=2000)


class RemovalIn(BaseModel):
    email: EmailStr
    business_name: Optional[str] = Field(default=None, max_length=200)
    listing_id: Optional[str] = None
    reason: Optional[str] = Field(default=None, max_length=1000)
    # From a letter: the number printed on it (43/WI/00019), and the phone
    # the business is listed with. Many businesses written to have no
    # e-mail on file, so the address alone would find nothing.
    ref_code: Optional[str] = Field(default=None, max_length=40)
    phone: Optional[str] = Field(default=None, max_length=60)


REQUEST_LABELS_DE = {
    "access": "Auskunft (Art. 15)", "rectification": "Berichtigung (Art. 16)",
    "erasure": "Löschung (Art. 17)", "restriction": "Einschränkung (Art. 18)",
    "portability": "Datenübertragbarkeit (Art. 20)", "object": "Widerspruch (Art. 21)",
    "withdraw_consent": "Widerruf der Einwilligung (Art. 7 Abs. 3)",
}


def _operator_addresses() -> list[str]:
    """Where request mails go: PRIVACY_NOTIFY_EMAIL, else the admin list."""
    import os
    from auth import ADMIN_EMAILS
    explicit = [e.strip() for e in (os.environ.get("PRIVACY_NOTIFY_EMAIL") or "").split(",")
                if e.strip()]
    return explicit or sorted(ADMIN_EMAILS)


OPERATOR_NOTIFY_PER_HOUR = 5


async def _notify_operator(row: dict) -> None:
    """Tell the operator a request arrived, by mail and in the admin bell.

    The one-month clock (Art. 12(3)) starts at submission, and a request
    nobody reads is a deadline missed. Never raises: the request is already
    recorded, and failing to notify must not turn into an error for the
    person exercising their right.
    """
    from db import pg
    from services import mailer
    # Both forms are public and unauthenticated, so each submission must not
    # be a mail: a loop would burn the mail quota and bury the operator's
    # inbox. Past a few per address and hour the request is still recorded
    # and listed in the admin tab with its deadline, just not announced.
    if row.get("ip"):
        try:
            recent = await pg.fetchval(
                "select count(*) from data_rights_requests "
                "where ip = $1::inet and submitted_at > now() - interval '1 hour'",
                str(row["ip"]))
        except Exception:  # noqa: BLE001
            recent = 0
        if int(recent or 0) > OPERATOR_NOTIFY_PER_HOUR:
            logger.warning("privacy request %s: not announced, %s from this address "
                           "in the last hour", row["id"], recent)
            return
    kind = ("Widerspruch gegen Eintrag (Art. 21)" if row["kind"] == "removal"
            else REQUEST_LABELS_DE.get(row.get("request_type") or "", "Anfrage"))
    due = row["due_at"].strftime("%d.%m.%Y") if row.get("due_at") else "?"
    title = f"Datenschutz-Anfrage: {kind}"
    match = ""
    if row.get("prospect_match") == "unmatched":
        # Nothing on the Prospector list was blocked: someone has to find it.
        title += " – nicht zugeordnet"
        match = "Im Prospector nicht zugeordnet – bitte von Hand suchen und sperren.\n"
    elif row.get("prospect_match") == "matched":
        match = f"Im Prospector gesperrt: {', '.join(row.get('matched_refs') or [])}\n"
    given = "".join(f"{label}: {row[k]}\n" for k, label in (("ref_code", "Kennnummer"), ("phone", "Telefon"))
                    if row.get(k))
    body = (f"{kind}\n"
            f"Von: {row.get('name') or row.get('business_name') or '-'} <{row['email']}>\n"
            f"{given}{match}"
            f"Eingegangen: {row['submitted_at'].strftime('%d.%m.%Y %H:%M')}\n"
            f"Antwort fällig bis: {due}\n\n"
            f"{row.get('details') or ''}\n")
    try:
        await pg.execute(
            """
            insert into notifications (user_id, kind, title, body, link_to)
            select u.id, 'privacy_request', $1, $2, '/admin?tab=privacy'
              from users u
             where u.deleted_at is null
               and (u.role::text = 'admin' or (u.is_email_verified
                    and lower(u.email::text) = any($3::text[])))
            """, title, f"Fällig bis {due}", _operator_addresses())
    except Exception:  # noqa: BLE001
        logger.exception("privacy request %s: in-app notification failed", row["id"])
    if mailer.configured():
        for to in _operator_addresses():
            try:
                await mailer.send(to=to, subject=title,
                                  text=body + "\nIm Admin-Bereich unter „Datenschutz“ bearbeiten.\n")
            except Exception:  # noqa: BLE001
                logger.exception("privacy request %s: operator mail failed", row["id"])


# ── Public: anyone may exercise a right, account or not ────────────────
@router.post("/data-rights-request", status_code=201)
async def data_rights_request(body: DataRightsIn, request: Request):
    """Register an Art. 12-22 request against its statutory deadline.

    Open to anyone: a data subject need not have an account to have rights,
    and most people asking about a directory listing do not have one. The
    response returns the deadline, so the person asking knows when to chase.
    """
    row = await repo.log_request(
        kind="data_rights", request_type=body.request_type,
        name=body.name.strip(), email=str(body.email).lower(),
        details=(body.details or "").strip() or None,
        ip=_ip(request), user_agent=request.headers.get("user-agent", "")[:400])
    await _notify_operator(dict(row))
    return {"id": str(row["id"]), "due_at": row["due_at"],
            "note": "Wir antworten innerhalb eines Monats (DSGVO Art. 12 Abs. 3)."}


@router.post("/removal-request", status_code=201)
async def removal_request(body: RemovalIn, request: Request):
    """Objection to a directory listing under Art. 21."""
    if not (body.listing_id or (body.business_name or "").strip()):
        raise HTTPException(400, "listing_id oder business_name erforderlich")
    ref = (body.ref_code or "").strip() or None
    phone = (body.phone or "").strip() or None
    row = await repo.log_request(
        kind="removal", email=str(body.email).lower(),
        business_name=(body.business_name or "").strip() or None,
        details=(body.reason or "").strip() or None,
        ref_code=repo.normalise_ref_code(ref) or ref, phone=phone,
        ip=_ip(request), user_agent=request.headers.get("user-agent", "")[:400])
    # An objection binds from the moment it is made, not when someone reads
    # it: the Prospector stops contacting this address, this phone and the
    # business with this number now. The form proves nothing about who sent
    # it, so the business's whole domain is blocked only once the address
    # confirms through the mailed link. Whether anything was found is kept
    # for the admin only: the answer below is the same either way, so the
    # form cannot be used to learn whether a business is on our list.
    try:
        refs = await repo.suppress_objection(str(body.email), ref_code=ref, phone=phone)
        await repo.record_match(str(row["id"]), refs)
        row = {**dict(row), "prospect_match": "matched" if refs else "unmatched", "matched_refs": refs}
    except Exception:  # noqa: BLE001 — the request itself is recorded
        logger.exception("removal request %s: suppression failed", row["id"])
    try:
        await _offer_domain_objection(str(body.email), str(row["id"]), request)
    except Exception:  # noqa: BLE001
        logger.exception("removal request %s: domain confirmation mail failed", row["id"])
    await _notify_operator(dict(row))
    return {"id": str(row["id"]), "due_at": row["due_at"]}


async def _offer_domain_objection(email: str, request_id: str, request: Request) -> None:
    from services import mailer
    if not (repo.objection_domain(email) and mailer.configured()):
        return
    token = await repo.domain_confirmation(email, request_id)
    if not token:
        return
    import os
    base = (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")
    domain = repo.objection_domain(email)
    await mailer.send(to=email, subject="Ihr Widerspruch – für die ganze Domain bestätigen?", text=(
        f"Ihre Adresse {email} ist für Werbung von ServiceMarket gesperrt.\n\n"
        f"Soll das für alle Adressen von {domain} gelten (also für Ihren ganzen Betrieb), "
        f"bestätigen Sie bitte hier innerhalb von {repo.REMOVAL_CONFIRM_DAYS} Tagen:\n"
        f"{base}/api/privacy/removal-confirm/{token}\n\n"
        "Wenn Sie nichts tun, bleibt es bei Ihrer Adresse.\n"))


_CONFIRM_PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Widerspruch</title><style>body{{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:3rem auto;
padding:0 1rem;color:#1f2933}}button{{font:inherit;padding:.6rem 1.2rem;border-radius:999px;border:0;
background:#2d6a7f;color:#fff}}</style></head><body>{body}</body></html>"""


@router.get("/removal-confirm/{token}")
async def removal_confirm_page(token: str):
    """A button, not an action: link scanners in mail systems open links."""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(_CONFIRM_PAGE.format(body=(
        "<h1>Widerspruch für die ganze Domain</h1><p>Damit sperren Sie alle Adressen Ihrer Domain "
        "für Werbung von ServiceMarket.</p><form method=\"post\"><button type=\"submit\">Bestätigen</button></form>")),
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.post("/removal-confirm/{token}")
async def removal_confirm(token: str):
    from fastapi.responses import HTMLResponse
    domain = await repo.confirm_domain_objection(token)
    import html
    body = (f"<h1>Bestätigt</h1><p>Alle Adressen von {html.escape(domain)} sind gesperrt.</p>" if domain else
            "<h1>Link nicht mehr gültig</h1><p>Der Link ist abgelaufen oder wurde schon verwendet. "
            "Ihre eigene Adresse bleibt gesperrt.</p>")
    return HTMLResponse(_CONFIRM_PAGE.format(body=body), status_code=200 if domain else 410,
                        headers={"Cache-Control": "no-store"})


# ── Admin: the requests and their deadlines ────────────────────────────
class RequestStatusIn(BaseModel):
    status: str = Field(pattern="^(open|in_progress|answered|refused)$")
    response_note: Optional[str] = Field(default=None, max_length=2000)


@router.get("/admin/requests")
async def admin_list_requests(
        status: Optional[str] = Query(default=None,
                                      pattern="^(pending|open|in_progress|answered|refused)$"),
        _: dict = Depends(require_admin)):
    rows = await repo.list_requests(status=status)
    return {"requests": rows,
            "pending": sum(1 for r in rows if r["status"] in ("open", "in_progress")),
            "overdue": sum(1 for r in rows if r["overdue"])}


@router.patch("/admin/requests/{request_id}")
async def admin_update_request(request_id: str, body: RequestStatusIn,
                               _: dict = Depends(require_admin)):
    try:
        row = await repo.update_request(request_id, status=body.status,
                                        response_note=(body.response_note or "").strip() or None)
    except Exception as exc:  # a malformed id is a 404, not a 500
        if "uuid" in str(exc).lower():
            raise HTTPException(404, "Anfrage nicht gefunden")
        raise
    if not row:
        raise HTTPException(404, "Anfrage nicht gefunden")
    return row


# ── The account holder's own rights ────────────────────────────────────
@me_router.get("/consent")
async def get_consent(user: dict = Depends(get_current_user)):
    latest = await repo.latest_consent(user["id"])
    return {
        "consent": dict(latest) if latest else None,
        "current_policy_version": repo.CURRENT_POLICY_VERSION,
        # True when the text has changed since they last agreed, which is the
        # only honest trigger for asking again.
        "needs_reconsent": bool(
            not latest or latest["policy_version"] != repo.CURRENT_POLICY_VERSION),
    }


@me_router.post("/consent", status_code=201)
async def post_consent(body: ConsentIn, request: Request,
                       user: dict = Depends(get_current_user)):
    row = await repo.record_consent(
        user["id"], cookies_analytics=body.cookies_analytics,
        cookies_marketing=body.cookies_marketing,
        marketing_emails=body.marketing_emails,
        policy_version=body.policy_version, ip=_ip(request),
        user_agent=request.headers.get("user-agent", ""))
    return {"recorded_at": row["recorded_at"],
            "policy_version": row["policy_version"]}


@me_router.get("/consent/history")
async def get_consent_history(user: dict = Depends(get_current_user)):
    """The whole trail. Art. 7(1) asks a controller to demonstrate consent;
    showing the user the same record is the cheapest way to be honest about
    what is held."""
    return {"records": [dict(r) for r in await repo.consent_history(user["id"])]}


@me_router.put("/marketing-prefs")
async def marketing_prefs(body: MarketingIn, request: Request,
                          user: dict = Depends(get_current_user)):
    """Withdrawal must be as easy as giving it (Art. 7(3)), which is why this
    is one boolean and not a preference centre."""
    await repo.record_consent(
        user["id"], kind="marketing_change",
        marketing_emails=body.marketing_emails, ip=_ip(request),
        user_agent=request.headers.get("user-agent", ""))
    return {"marketing_emails": body.marketing_emails}


@me_router.get("/export")
async def export_my_data(user: dict = Depends(get_current_user)):
    """Everything held about this account, as a ZIP of JSON.

    Zipped rather than served raw because the payload runs to megabytes on a
    working business, and a browser asked to render that inline will hang
    rather than download.
    """
    payload = await repo.export(user)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("daten.json",
                   json.dumps(payload, default=str, indent=2, ensure_ascii=False))
        z.writestr("LIESMICH.txt", _readme(payload))
    return Response(
        content=buf.getvalue(), media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="meine-daten.zip"'})


def _readme(payload: dict) -> str:
    counts = "\n".join(
        f"  {k}: {len(v) if isinstance(v, list) else 1}"
        for k, v in sorted(payload["data"].items()) if v)
    return (
        "Ihre Daten\n"
        "==========\n\n"
        f"Erstellt: {payload['exported_at']}\n"
        f"Für: {payload['exported_for']}\n"
        f"Rechtsgrundlage: {payload['legal_basis']}\n\n"
        "Die Datei daten.json enthält alle personenbezogenen Daten, die zu "
        "Ihrem Konto gespeichert sind, im JSON-Format.\n\n"
        f"{payload['note']}\n\n"
        "Enthaltene Bereiche:\n" + counts + "\n\n"
        "Nicht enthalten sind Passwörter (nur als nicht umkehrbarer Hash "
        "gespeichert) sowie Zugangs-Token, deren Weitergabe ein "
        "Sicherheitsrisiko wäre.\n\n"
        "Hochgeladene Dateien sind hier als Verzeichnis aufgeführt, aber nicht "
        "beigelegt; sie können in der App einzeln heruntergeladen werden.\n")


@me_router.get("/deletion")
async def deletion_preview(user: dict = Depends(get_current_user)):
    """What deleting the account would do — before it is done.

    Shown first because part of the answer is "not everything". A user who
    presses delete and is later told their invoices were kept has been
    surprised by a retention they should have been told about up front.
    """
    status = await repo.deletion_status(user["id"])
    return {"scheduled": status, "plan": await repo.plan_deletion(user["id"])}


@me_router.delete("")
async def request_deletion(request: Request, user: dict = Depends(get_current_user)):
    """Right to erasure, executed after a grace period.

    The account stays usable until the period expires, which is not an
    oversight: `auth.load_user` filters on `deleted_at`, so marking the row
    deleted now would log the user out of the account they may want to keep
    with no way back in to say so. A grace period exists to be undone.
    """
    return await repo.request_deletion(user["id"], ip=_ip(request))


@me_router.post("/cancel-deletion")
async def cancel_deletion(user: dict = Depends(get_current_user)):
    if not await repo.cancel_deletion(user["id"]):
        raise HTTPException(409, "Es liegt keine widerrufbare Löschung vor.")
    return {"cancelled": True}


# ── The job that carries it out ────────────────────────────────────────
@me_router.api_route("/purge-due", methods=["GET", "POST"])
async def purge_due(request: Request):
    """Delete every account whose grace period has expired.

    Called on a schedule, not by a person, so it authenticates with a shared
    secret rather than a session. Without PURGE_SECRET set it refuses: an
    endpoint that erases accounts must fail closed, and a misconfigured
    deployment that silently allowed anyone to call it would be the worst
    possible bug in this file.

    GET as well as POST, and `Authorization: Bearer` as well as the custom
    header, because Vercel Cron only issues GET and only sends a bearer
    token — so as a POST-with-custom-header this could not be scheduled at
    all, which is why nothing was calling it. Art. 17 erasure that is
    implemented, tested, and never triggered is not erasure: the grace period
    expired and the account sat there.
    """
    import os
    secret = os.environ.get("PURGE_SECRET")
    if not secret:
        raise HTTPException(503, "PURGE_SECRET is not configured.")
    supplied = (request.headers.get("x-purge-secret")
                or (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())
    # compare_digest: this is a bare shared secret on an endpoint that deletes
    # accounts, and `==` on a str leaks its length and prefix through timing.
    if not secret or not hmac.compare_digest(supplied or "", secret):
        raise HTTPException(403, "Forbidden")
    log = logging.getLogger(__name__)
    out: dict = {}
    failures: list[dict] = []

    # Each step runs whatever the others do, but a failure is no longer
    # swallowed: it is logged with its step and returned, and the response is
    # a 500, so Vercel's cron log shows the run as failed instead of green.
    async def step(name: str, fn):
        try:
            result = await fn()
        except Exception as exc:  # noqa: BLE001 — recorded, reported below
            log.exception("purge-due: step %s failed", name)
            failures.append({"step": name, "error": f"{type(exc).__name__}: {exc}"[:300]})
            return
        if isinstance(result, dict):
            out.update(result)

    async def erasure():
        return await repo.purge_due()

    # Offers past their validity date close themselves; before this nothing
    # did, so an expired quote stayed acceptable until the pro noticed.
    async def quote_expiry():
        from repositories import quotes as quotes_repo
        return {"quotes_expired": await quotes_repo.expire_stale()}

    # Recurring contracts' visits are topped up 90 days ahead by the same daily
    # run; before, they ran out on the day the pro last pressed "generate".
    async def recurring_top_up():
        from repositories import recurring as recurring_repo
        return {"recurring": await recurring_repo.top_up_all()}

    # Unpaid invoices past their due date become 'overdue' without anyone
    # having to open the list first.
    async def overdue_marking():
        from repositories import invoices as invoices_repo
        return {"invoices_marked_overdue": await invoices_repo.mark_overdue()}

    # Spent reset tokens and old lockout counters hold IP addresses; the same
    # daily run removes them once they have no purpose left.
    async def security_traces():
        return await repo.sweep_security_traces()

    # Prospect demo drafts are kept 60 days; website-build jobs keep the
    # research they gave the agent (review texts, website text) as long.
    # A demo of a business that bought (linked account or stage customer) is
    # never purged: it may be the only copy of the website that was sold.
    async def prospect_purge():
        from db import pg
        from services.prospect_sales import DEMO_KEPT_SQL
        res = {}
        if await pg.fetchval("select to_regclass('prospect_demos') is not null"):
            res["prospect_demos_deleted"] = await pg.fetchval(
                "with d as (delete from prospect_demos dm where dm.delete_after < current_date "
                "and not " + DEMO_KEPT_SQL.format(demo="dm") + " returning 1) select count(*) from d")
        if await pg.fetchval("select to_regclass('prospect_builds') is not null"):
            res["prospect_builds_deleted"] = await pg.fetchval(
                "with d as (delete from prospect_builds where status in ('done', 'failed') "
                "and started_at < now() - interval '60 days' returning 1) select count(*) from d")
        return res

    # Builds nobody polled any more stay "running" and hold a slot and their
    # reserved budget; the daily run closes them.
    async def build_expiry():
        from db import pg
        from services import site_builder
        return {"prospect_builds_expired": await site_builder.expire_stuck(pg)}

    # The pooled price index (migration 086) is rebuilt from scratch every
    # day, after the erasure: a business that opted out, or whose account was
    # just erased, is out of it from today. Skipped until 086 is applied.
    async def price_index_rebuild():
        from db import pg
        from services import price_index
        if not await pg.fetchval("select to_regclass('price_index_cells') is not null"):
            return {}
        return await price_index.recompute()

    await step("erasure", erasure)
    await step("price_index", price_index_rebuild)
    await step("quote_expiry", quote_expiry)
    await step("recurring_top_up", recurring_top_up)
    await step("overdue_marking", overdue_marking)
    await step("security_traces", security_traces)
    await step("prospect_purge", prospect_purge)
    await step("build_expiry", build_expiry)

    # The Anfragen-Rechner's rate-limit rows (salted address hashes) have no
    # use after two days (migration 093). Skipped until 093 is applied.
    async def calculator_hits_purge():
        from db import pg
        if not await pg.fetchval("select to_regclass('calculator_hits') is not null"):
            return {}
        from repositories import calculators
        return {"calculator_hits_deleted": await calculators.purge_hits(2)}

    await step("calculator_hits", calculator_hits_purge)

    # Held website enquiries (migration 098) of a business that has had no
    # plan for 30 days since its trial or plan ended go: the enquiry and its
    # consent record (both in the held row; a held enquiry has no customer
    # row and no job until it is released). services/plans.held_purge_due
    # decides. Skipped until 098 is applied.
    async def held_enquiries_purge():
        from db import pg
        if not await pg.fetchval("select to_regclass('held_enquiries') is not null"):
            return {}
        from services import plan_guard
        return {"held_enquiries_deleted": await plan_guard.purge_held()}

    await step("held_enquiries", held_enquiries_purge)

    # Speed to lead (migration 100): spent or expired e-mail confirmation
    # tokens after a week, and the per-recipient counter of enquiry
    # confirmations (salted address hashes) after two days.
    async def speed_to_lead_purge():
        from db import pg
        if not await pg.fetchval("select to_regclass('enquiry_confirmations') is not null"):
            return {}
        from services import email_verification, enquirer_confirmation
        return {"email_verification_tokens_deleted": await email_verification.purge(),
                "enquiry_confirmations_deleted": await enquirer_confirmation.purge(2)}

    await step("speed_to_lead", speed_to_lead_purge)

    # Kampagnen: e-mail steps that came due (only with the owner's switch on,
    # only to the address a business consented for, only with a mail
    # provider). The only automatic run: reading a page never sends. As the
    # nightly run it sends the steps of the day it runs on without waiting
    # for their send time, so nothing goes out a day late.
    async def campaign_tick():
        from db import pg
        if not await pg.fetchval("select to_regclass('campaigns') is not null"):
            return {}
        from routes import campaign_routes
        res = await campaign_routes.tick(nightly=True)
        # The salted address hash only serves the public form's hourly limit.
        cleared = await pg.fetchval(
            "with u as (update campaign_events set ip_hash = null where ip_hash is not null "
            "and created_at < now() - interval '2 days' returning 1) select count(*) from u")
        return {"campaign_emails_sent": res.get("sent", 0), "campaign_emails_unclear": res.get("unclear", 0),
                "campaign_ip_hashes_cleared": cleared}

    await step("campaign_tick", campaign_tick)

    # An account whose files could not be erased is retried tomorrow, but
    # today's run did not do its job for that person: that is a failure too.
    if out.get("postponed"):
        log.error("purge-due: %d account deletion(s) postponed: %s",
                  len(out["postponed"]), out["postponed"])
        failures.append({"step": "erasure", "error": f"{len(out['postponed'])} postponed"})
    if failures:
        out["failures"] = failures
        return JSONResponse(out, status_code=500)
    return out
