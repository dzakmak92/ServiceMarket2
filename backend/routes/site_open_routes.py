"""Anfragen-Rechner, public side: what a visitor's browser calls from the
business's own website.

    GET  /api/site-open/{public_key}/config?lang=de
    GET  /api/site-open/{public_key}/jobs/{job_key}?lang=de
    POST /api/site-open/{public_key}/estimate     (text/plain JSON)
    POST /api/site-open/{public_key}/inquiry      (text/plain JSON)
    POST /api/site-open/{public_key}/contact      (text/plain JSON, migration 095)

Exact shapes: the docstring of each route, and API-NOTES in the hand-over.

**CORS without widening the app's CORS.** The global CORSMiddleware allows
FRONTEND_URL with credentials and answers a preflight from any other origin
with 400. So the widget sends only simple requests (GET without custom
headers; POST as text/plain carrying a JSON string), and these routes parse
the body themselves and set `Access-Control-Allow-Origin` (no credentials,
`Vary: Origin`) only for an allowed origin: one of the calculator's own, or
the app's own FRONTEND_URL (the settings page's live preview). Any other
origin gets 403 without that header.

**Embedded in a site builder's frame.** The origin checked is the page
that runs the widget script. Pasted straight into a page (or the site's
head/footer code), that is the business's own domain. Some site builders
put "custom HTML" blocks into an iframe instead; then the origin is the
frame's:
  * a frame on the builder's own content domain (a real origin): the
    browser sends that host, the answer is 403 `origin_forbidden`, and the
    widget's console warning names the host to add under Websites. Adding
    it allows exactly that host, nothing wider;
  * a sandboxed or srcdoc frame (`Origin: null`): it can never be allowed,
    so every route answers 403 `origin_opaque` before reading the body, and
    nothing is stored (an enquiry taken there could never be confirmed to
    the visitor). The widget detects the case itself and says so in the
    console; the fix is to paste the snippet into the page, not a sandboxed
    block. Tested in tests/test_speed_to_lead.py.
The snippet carries `data-api`, so a builder that copies or proxies the
script still calls this API, not its own host.

**Isolation (R2).** The public key resolves to exactly one calculator and so
one business; nothing here takes a business id from the request. The job is
checked against the business's CURRENT enabled trades and the calculator's
job selection at /jobs, /estimate and /inquiry alike, and the price is always
computed here from that business's own rates. `estimate_ref` only records
which range the visitor saw; it is bound to calculator, job, answers and a
24 h expiry and is ignored ("shown price unknown") if any of those differ.

**Abuse.** Honeypot `website`, a DB-backed rate limit per key and salted
address hash (an IPv6 client by its /64), and Turnstile on the enquiry when
TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY are both set. Estimate: 30 / 10
min per address. Enquiry: 5 / hour per address and 100 / day per key, both
counting ACCEPTED enquiries only — the hit is written in the lead's own
transaction under an advisory lock (repositories/calculators.take_hit), so
parallel requests cannot all pass the count, and refused or invalid sends
cost nobody a slot. At the daily cap the visitor gets 429 `rate_limited`
and the widget shows the Betrieb's contact instead.

**Modes (migration 095).** `website_calculators.mode` says what the widget
shows: 'calculator', 'contact' (a plain contact form: no job, no price, no
trade needed, so the trade lock does not apply) or 'both'. /jobs, /estimate
and /inquiry answer only a key whose mode offers the calculator, /contact
only one whose mode offers the form; otherwise 404. The contact form goes
through the same key resolution, origin check, honeypot, rate limits (the
same 'inquiry' budget), Turnstile, idempotent submission id and consent
record as the calculator's enquiry.

**Contact shown to visitors** is only what the Betrieb saved as "Kontakt für
Besucher" (website_calculators.contact_email / contact_phone); never the
login e-mail or the user's phone. The enquirer's confirmation mail keeps to
that: its Reply-To is the saved visitor address, and only when that is also
the account's confirmed login address (services/enquirer_confirmation).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from starlette.background import BackgroundTasks
from fastapi.responses import JSONResponse, Response

from auth import get_jwt_secret
from repositories import calculators as repo
from routes import estimate_routes as est_routes
from services import calculator_public as cp
from services import catalogue_ui, plan_guard, trades, web_leads, widget_cache

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/site-open/{public_key}", tags=["site-open"])

ESTIMATE_LIMIT = (30, 600)           # per key + address, 10 minutes
INQUIRY_IP_LIMIT = (5, 3600)         # per key + address, 1 hour
INQUIRY_KEY_LIMIT = (100, 86400)     # per key, 1 day, accepted enquiries only

BASE_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex", "Vary": "Origin"}


class PublicError(Exception):
    def __init__(self, status: int, code: str, detail: str, **extra):
        super().__init__(detail)
        self.status, self.code, self.detail, self.extra = status, code, detail, extra
        self.headers: dict[str, str] = {}


def _not_found() -> PublicError:
    return PublicError(404, "not_found", "Dieser Rechner ist derzeit nicht verfügbar.")


class _Ctx:
    """The calculator a request is for, and what it may see."""

    def __init__(self, calc: dict, origin: Optional[str], preview: bool,
                 profile: Optional[dict] = None):
        self.calc = calc
        self.pro_id = str(calc["pro_id"])
        self.calculator_id = str(calc["id"])
        self.origin = origin
        self.preview = preview
        self.mode = cp.mode_of(calc)
        # Handed in by the widget cache for the read-only GETs.
        self._profile: Optional[dict] = profile
        # Work to run after the answer has gone to the visitor (the
        # enquirer's confirmation mail): _handle attaches it to the response.
        self.after: list = []

    async def profile(self) -> dict:
        if self._profile is None:
            self._profile = await widget_cache.load_profile(self.pro_id)
        return self._profile

    async def country(self) -> str:
        c = (await self.profile()).get("invoice_country")
        return c if c in ("AT", "DE") else "AT"

    async def enabled_trades(self) -> list[str]:
        return trades.effective((await self.profile()).get("enabled_trades"))

    async def business_name(self) -> str:
        p = await self.profile()
        return (p.get("business_name") or "").strip() or (p.get("name") or "").strip()

    async def job(self, job_key: Any) -> dict:
        """The catalogue job if this calculator offers it NOW, else 404. A
        widget in contact-only mode offers no job at all."""
        if not cp.offers_calculator(self.mode):
            raise PublicError(404, "job_not_offered",
                              "Diese Leistung wird über den Rechner nicht angeboten.")
        j = cp.job_offered(job_key, await self.enabled_trades(),
                           list(self.calc.get("job_keys") or []), await self.country())
        if not j:
            raise PublicError(404, "job_not_offered",
                              "Diese Leistung wird über den Rechner nicht angeboten.")
        return j


async def _handle(public_key: str, request: Request, fn, *, need_enabled_always: bool = False,
                  cacheable: bool = False):
    """Resolve the key and the origin, run `fn(ctx)`, answer with the right
    headers — for errors too, so an allowed page can read them.

    `cacheable` (the read-only GETs): the calculator and profile may come
    from services/widget_cache, except for the app's own preview, and a
    success carries Cache-Control and an ETag (see _cached_answer)."""
    headers = dict(BASE_HEADERS)
    try:
        profile = None
        calc = None
        via_cache = False
        if cp.PUBLIC_KEY_RE.match(public_key or ""):
            app = cp.app_origin(os.environ.get("FRONTEND_URL"))
            from_app = app is not None and cp.request_origin(request.headers) == app
            if cacheable and not from_app and not cp.opaque_origin(request.headers):
                calc, profile = await widget_cache.lookup(public_key)
                via_cache = True
            else:
                calc = await repo.by_key(public_key)
        if not calc:
            raise _not_found()
        if cp.opaque_origin(request.headers):
            # A sandboxed frame (srcdoc / data: / a sandbox without
            # allow-same-origin, as some site builders embed custom code)
            # sends `Origin: null`. It can never read our answer, because
            # we never allow "null" (that would allow every sandboxed page
            # on the web), so refuse before anything is stored rather than
            # take an enquiry the visitor is then told failed.
            raise PublicError(403, "origin_opaque",
                              "Der Rechner läuft hier in einem abgeschotteten Rahmen (Origin \"null\") "
                              "und kann nicht antworten. Bitte das Code-Schnipsel direkt in die Seite "
                              "einfügen, nicht in einen isolierten HTML-Block.")
        origin = cp.request_origin(request.headers)
        app = cp.app_origin(os.environ.get("FRONTEND_URL"))
        own = origin is not None and origin in (calc.get("allowed_origins") or [])
        is_app = origin is not None and app is not None and origin == app
        if own or is_app:
            headers["Access-Control-Allow-Origin"] = origin
        # The app's own page previews a calculator before it is switched on;
        # a switched-off calculator answers nobody else, and takes no
        # enquiries at all.
        preview = is_app and not calc["enabled"]
        if not calc["enabled"] and (need_enabled_always or not is_app):
            raise _not_found()
        if not (own or is_app):
            raise PublicError(403, "origin_forbidden",
                              "Der Rechner ist auf dieser Website nicht freigeschaltet.")
        ctx = _Ctx(calc, origin, preview, profile)
        out = await fn(ctx)
        if cacheable:
            unavailable = out.get("available") is False
            if via_cache and unavailable:
                widget_cache.shorten(public_key)
            return _cached_answer(out, request, headers, origin=origin, is_app=is_app,
                                  unavailable=unavailable,
                                  age=widget_cache.age(public_key) if via_cache else 0.0)
        tasks = None
        if ctx.after:
            tasks = BackgroundTasks()
            for job in ctx.after:
                tasks.add_task(job)
        return JSONResponse(out, headers=headers, background=tasks)
    except PublicError as e:
        return JSONResponse({"detail": e.detail, "code": e.code, **e.extra},
                            status_code=e.status, headers={**headers, **e.headers})
    except HTTPException as e:  # from shared helpers; never expected, never leaked raw
        logger.warning("site-open: %s %s", e.status_code, e.detail)
        return JSONResponse({"detail": "Anfrage nicht möglich.", "code": "error"},
                            status_code=e.status_code if e.status_code < 500 else 500,
                            headers=headers)
    except Exception:  # noqa: BLE001 - answer with our headers, so the page can read it
        logger.exception("site-open: unexpected error")
        return JSONResponse({"detail": "Da ist etwas schiefgegangen.", "code": "error"},
                            status_code=500, headers=headers)


def cache_control(*, is_app: bool, shared: bool, unavailable: bool = False) -> str:
    """Cache-Control of a successful /config or /jobs answer.

    * The app's own preview: `no-cache`, so the settings page revalidates
      every time (a 304 when nothing changed) and shows a save at once.
    * An answer that says the calculator is not available (`available:
      false`, no trade approved yet or no job on offer): `no-cache` too, so
      it is revalidated on every use and switching it on shows at once
      (widget_cache keeps it only TTL_SHORT seconds as well).
    * A business's website: browsers may reuse the answer for
      widget_cache.TTL_LIVE seconds, less the `Age` it already spent in the
      in-process cache. A shared cache (the CDN) may too, but only for a
      URL that names the page origin (`o=`, sent by the widget and checked
      against the Origin header): the answer carries
      `Access-Control-Allow-Origin` for that one origin, so a cache keyed by
      URL alone could otherwise hand one site's answer to another site of
      the same business. `Vary: Origin` is set as well.
    Errors and a switched-off calculator stay `no-store` (BASE_HEADERS)."""
    ttl = int(widget_cache.TTL_LIVE)
    if is_app or unavailable:
        return "no-cache"
    if shared:
        return f"public, max-age={ttl}, s-maxage={ttl}"
    return f"private, max-age={ttl}"


def etag_of(body: bytes) -> str:
    return '"' + hashlib.sha256(body).hexdigest()[:32] + '"'


def _etag_matches(request: Request, etag: str) -> bool:
    raw = request.headers.get("if-none-match") or ""
    if raw.strip() == "*":
        return True
    tags = [t.strip() for t in raw.split(",") if t.strip()]
    # A weak validator (W/"...") from an intermediary still names our body.
    return any(t == etag or t == "W/" + etag for t in tags)


def _cached_answer(out: dict, request: Request, headers: dict, *, origin: Optional[str],
                   is_app: bool, unavailable: bool = False, age: float = 0.0) -> Response:
    """A 200 with Cache-Control and ETag, or a 304 when the browser's copy
    is the same body. The 304 carries the same CORS and cache headers.
    `age`: seconds the rows behind the answer spent in widget_cache, sent as
    `Age` so a browser or CDN does not add a full max-age on top."""
    body = JSONResponse(out).body
    etag = etag_of(body)
    named = request.query_params.get("o")
    try:
        shared = bool(named) and origin is not None and cp.normalise_origin(named) == origin
    except ValueError:
        shared = False
    cc = cache_control(is_app=is_app, shared=shared, unavailable=unavailable)
    h = {**headers, "Cache-Control": cc, "ETag": etag}
    if age >= 1 and "max-age" in cc:
        h["Age"] = str(int(age))
    if _etag_matches(request, etag):
        return Response(status_code=304, headers=h)
    return Response(content=body, media_type="application/json", headers=h)


async def _json_body(request: Request) -> dict:
    raw = await request.body()
    if len(raw) > cp.MAX_BODY_BYTES:
        raise PublicError(413, "body_too_large", "Die Anfrage ist zu groß.")
    try:
        data = json.loads(raw.decode("utf-8")) if raw else None
    except (UnicodeDecodeError, ValueError):
        data = None
    if not isinstance(data, dict):
        raise PublicError(400, "invalid_body", "Die Anfrage ist nicht lesbar.")
    return data


def _ip_hash(request: Request) -> str:
    ip = cp.client_ip(request.headers, request.client.host if request.client else None)
    return cp.ip_hash(get_jwt_secret(), ip)


def _rate_limited(wait: Optional[float], window: int) -> PublicError:
    secs = max(1, int(math.ceil(wait or window)))
    err = PublicError(429, "rate_limited",
                      "Zu viele Anfragen in kurzer Zeit. Bitte etwas später erneut versuchen.",
                      retry_after=secs)
    err.headers = {"Retry-After": str(secs)}
    return err


async def _precheck(ctx: _Ctx, kind: str, limit: tuple[int, int], ip_hash: Optional[str]) -> None:
    """A cheap early refusal before any work. Not the limit itself: two
    parallel requests can both pass here; take_hit decides atomically."""
    n, wait = await repo.hits_since(ctx.calculator_id, kind, limit[1], ip_hash)
    if n >= limit[0]:
        raise _rate_limited(wait, limit[1])


def _limits(*pairs: tuple[tuple[int, int], bool]) -> list[tuple[int, int, bool]]:
    return [(lim[0], lim[1], per_address) for lim, per_address in pairs]


def public_contact(calc: dict) -> dict:
    """What a visitor may see of how to reach the Betrieb: only what it
    saved as "Kontakt für Besucher". Never the login e-mail."""
    return {"email": (calc.get("contact_email") or "").strip() or None,
            "phone": (calc.get("contact_phone") or "").strip() or None}


def _read_answers(qs, raw):
    try:
        return cp.read_answers(qs, raw)
    except cp.AnswerError as e:
        raise PublicError(422, e.code, str(e), field=e.field) from None


def _turnstile_site_key() -> Optional[str]:
    site = os.environ.get("TURNSTILE_SITE_KEY")
    return site if site and os.environ.get("TURNSTILE_SECRET_KEY") else None


async def _check_turnstile(request: Request, body: dict) -> None:
    """When Turnstile is configured, the enquiry needs a valid token."""
    if not _turnstile_site_key():
        return
    from services.turnstile import verify_turnstile_token
    ip = cp.client_ip(request.headers, request.client.host if request.client else None)
    token = body.get("turnstile_token")
    if not isinstance(token, str) or not await verify_turnstile_token(token, ip):
        raise PublicError(400, "captcha_failed",
                          "Die Sicherheitsprüfung ist fehlgeschlagen. Bitte erneut versuchen.")


async def _submission(ctx: "_Ctx", body: dict) -> tuple[str, Optional[dict]]:
    """The widget's idempotency key, and the lead an earlier send of it made."""
    sid = body.get("submission_id")
    if not isinstance(sid, str) or not cp.SUBMISSION_RE.match(sid):
        raise PublicError(400, "invalid_body", "Die Anfrage ist nicht lesbar.",
                          field="submission_id")
    return sid, await web_leads.existing_reference(ctx.pro_id, sid)


async def _price(ctx: _Ctx, job: dict, answers: dict, lang: str) -> dict:
    """The estimator's answer for this business, reduced to what the public
    may see, plus the raw result for the lead. Never raises: a job the
    estimator cannot price reads `price_available: false`, and so does a
    range past the plausibility cap (cp.PRICE_CAP_GROSS): a figure like
    that is no estimate a visitor should be shown ("Preis nach
    Besichtigung"; the enquiry stays possible)."""
    p = await ctx.profile()
    hourly = p.get("hourly_rate")
    hourly = float(hourly) if hourly is not None and 0 < float(hourly) <= 1000 else None
    try:
        body = est_routes.EstimateIn(job_key=job["key"], answers=answers, hourly_rate=hourly)
        result = await est_routes._estimate(ctx.pro_id, body)
    except Exception:  # noqa: BLE001 — the visitor gets "Preis nach Besichtigung"
        logger.exception("site-open: estimate failed for %s", job["key"])
        return {"result": None, "range": None, "vat": None, "includes": []}
    vat = result.get("vat") or {"rate": 0, "treatment": "standard"}
    rng = cp.gross_range(result.get("total_net"), vat.get("rate") or 0)
    if not cp.plausible(rng):
        return {"result": result, "range": None, "vat": vat, "includes": [], "implausible": True}
    if cp.after_visit(job, answers):
        return {"result": result, "range": None, "vat": vat, "includes": []}
    shown = catalogue_ui.localise_estimate(result, lang)
    return {"result": result, "range": rng, "vat": vat, "includes": cp.includes(shown.get("lines"))}


# ── Routes ─────────────────────────────────────────────────────────────
@router.get("/config")
async def config(public_key: str, request: Request, lang: str = "de"):
    """The business, the jobs on offer and the consent text.

    `{business:{name, phone, email, city}, headline, accent, privacy_url,
    turnstile_site_key, jobs:[{key, label, trade, group}], available,
    unavailable_reason ("no_trades" | "no_jobs" | null), consent_text,
    consent_version, currency, country, preview, mode ("calculator" |
    "contact" | "both"), contact_form, message_max}`

    `contact_form` true: the widget may show the plain contact form (POST
    /contact). In contact mode `jobs` is empty and the business's trades
    are not read at all; in "both" mode a calculator without a job on offer
    is still `available`, as a contact form.
    """
    lang = cp.lang_of(lang)

    async def run(ctx: _Ctx):
        p = await ctx.profile()
        country = await ctx.country()
        jobs: list[dict] = []
        reason = None
        if cp.offers_calculator(ctx.mode):
            enabled = await ctx.enabled_trades()
            jobs = cp.offered_jobs(enabled, list(ctx.calc.get("job_keys") or []), country)
            if not [t for t in enabled if t in cp.estimator.OFFERED_TRADES]:
                reason = "no_trades"
            elif not jobs:
                reason = "no_jobs"
        if cp.offers_contact(ctx.mode):
            reason = None
        name = await ctx.business_name()
        contact = public_contact(ctx.calc)
        return {
            "business": {"name": name, "phone": contact["phone"],
                         "email": contact["email"], "city": p.get("business_city") or None},
            "headline": ctx.calc.get("headline"),
            "accent": ctx.calc.get("accent"),
            "privacy_url": ctx.calc.get("privacy_url"),
            "turnstile_site_key": _turnstile_site_key(),
            "jobs": [cp.public_job_row(j, country, lang) for j in jobs],
            "available": reason is None,
            "unavailable_reason": reason,
            "consent_text": cp.consent_text(name, lang),
            "consent_version": cp.CONSENT_VERSION,
            "currency": "EUR",
            "country": country,
            "preview": ctx.preview,
            "mode": ctx.mode,
            "contact_form": cp.offers_contact(ctx.mode),
            "message_max": cp.CONTACT_MESSAGE_MAX,
        }
    return await _handle(public_key, request, run, cacheable=True)


@router.get("/jobs/{job_key}")
async def job_questions(public_key: str, job_key: str, request: Request, lang: str = "de"):
    """The questions for one job.

    `{job:{key, label, trade, unit, site_visit_required}, questions:[{key,
    label, type ("number"|"choice"|"bool"), unit, scope ("job"|"customer"),
    required, default, help, options:[{value, label}], min, max}],
    photo_hints:[str]}`. Answers go back keyed by question `key`.
    """
    lang = cp.lang_of(lang)

    async def run(ctx: _Ctx):
        job = await ctx.job(job_key)
        country = await ctx.country()
        qs = cp.questions(job, country, lang)
        return {"job": {"key": job["key"], "label": cp.job_label(job, country, lang),
                        "trade": job["trade"], "unit": job.get("unit") or "",
                        "site_visit_required": bool(job.get("site_visit_required"))},
                "questions": cp.public_questions(qs),
                "photo_hints": cp.photo_hints(job, lang)}
    return await _handle(public_key, request, run, cacheable=True)


@router.post("/estimate")
async def estimate(public_key: str, request: Request, lang: str = "de"):
    """`{job_key, answers, website:""}` → `{price_available, low_gross,
    high_gross, currency, vat_note, includes:[str], validity_note,
    site_visit_required, estimate_ref}`. No unit prices, no rate keys."""
    lang = cp.lang_of(lang)

    async def run(ctx: _Ctx):
        body = await _json_body(request)
        if body.get("website"):
            raise PublicError(400, "spam", "Die Anfrage ist nicht lesbar.")
        iph = _ip_hash(request)
        await _precheck(ctx, "estimate", ESTIMATE_LIMIT, iph)
        job = await ctx.job(body.get("job_key"))
        country = await ctx.country()
        qs = cp.questions(job, country, lang)
        clean, est_answers, _cust = _read_answers(qs, body.get("answers"))
        try:
            await repo.take_hit(ctx.calculator_id, "estimate", iph,
                                _limits((ESTIMATE_LIMIT, True)))
        except repo.RateLimited as e:
            raise _rate_limited(e.wait, ESTIMATE_LIMIT[1]) from None
        priced = await _price(ctx, job, est_answers, lang)
        rng = priced["range"]
        ref = None
        if rng:
            ref = cp.sign_ref(get_jwt_secret(), calculator_id=ctx.calculator_id,
                              job_key=job["key"], ahash=cp.answers_hash(clean),
                              low=rng[0], high=rng[1])
        return {
            "price_available": rng is not None,
            "low_gross": rng[0] if rng else None,
            "high_gross": rng[1] if rng else None,
            "currency": "EUR",
            "vat_note": cp.vat_note(priced["vat"], lang) if priced["vat"] and rng else None,
            "includes": priced["includes"] if rng else [],
            "validity_note": cp.validity_note(lang),
            "site_visit_required": bool(job.get("site_visit_required")),
            "estimate_ref": ref,
        }
    return await _handle(public_key, request, run)


@router.post("/inquiry")
async def inquiry(public_key: str, request: Request, lang: str = "de"):
    """`{submission_id, job_key, answers, estimate_ref?, name, email?, phone?,
    street?, zip?, city?, message?, consent:true, turnstile_token?,
    website:""}` → `{ok:true, reference}` ("A-" + 6 random characters,
    never the job number). The same submission_id again returns the same
    reference and writes nothing."""
    lang = cp.lang_of(lang)

    async def run(ctx: _Ctx):
        body = await _json_body(request)
        if body.get("website"):
            # Looks accepted to the bot; nothing is stored.
            return {"ok": True, "reference": None}
        sid, done = await _submission(ctx, body)
        if done:
            return {"ok": True, "reference": done["reference"]}

        iph = _ip_hash(request)
        await _precheck(ctx, "inquiry", INQUIRY_IP_LIMIT, iph)
        await _precheck(ctx, "inquiry", INQUIRY_KEY_LIMIT, None)

        job = await ctx.job(body.get("job_key"))
        country = await ctx.country()
        qs = cp.questions(job, country, lang)
        clean, est_answers, cust_answers = _read_answers(qs, body.get("answers"))
        try:
            contact = cp.read_contact(body)
        except cp.AnswerError as e:
            raise PublicError(422, e.code, str(e), field=e.field) from None

        await _check_turnstile(request, body)

        # Always priced here, from this business's own rates (R2).
        priced = await _price(ctx, job, est_answers, "de")
        rng = priced["range"]
        shown = cp.read_ref(get_jwt_secret(), body.get("estimate_ref"),
                            calculator_id=ctx.calculator_id, job_key=job["key"],
                            ahash=cp.answers_hash(clean))
        qs_de = cp.questions(job, country, "de") if lang != "de" else qs
        label_de = cp.job_label(job, country, "de")
        name = await ctx.business_name()
        payload = {
            "v": 1, "kind": "website_calculator",
            "calculator_id": ctx.calculator_id, "page_origin": ctx.origin,
            "preview": ctx.preview, "lang": lang,
            "job_key": job["key"], "job_label": label_de, "trade": job["trade"],
            "answers": clean, "answers_readable": cp.readable_answers(qs_de, clean),
            "estimator_answers": est_answers,
            "contact": {k: contact.get(k) for k in ("name", "email", "phone", "street", "zip", "city")},
            "message": contact.get("message") or "",
            "estimate": {
                "price_available": rng is not None,
                "recomputed": {"low_gross": rng[0], "high_gross": rng[1]} if rng else None,
                "vat_rate": (priced["vat"] or {}).get("rate"),
                "vat_treatment": (priced["vat"] or {}).get("treatment"),
                "shown": shown, "shown_price_known": shown is not None,
                "implausible": bool(priced.get("implausible")),
                "site_visit_required": bool(job.get("site_visit_required")),
            },
            "consent": {"given": True, "version": cp.CONSENT_VERSION,
                        "text": cp.consent_text(name, lang),
                        "calculator_id": ctx.calculator_id},
        }
        rate = {"ip_hash": iph, "limits": _limits((INQUIRY_IP_LIMIT, True),
                                                  (INQUIRY_KEY_LIMIT, False))}
        try:
            held, created = await _take_enquiry(
                ctx, sid=sid, country=country, job=job, label_de=label_de, contact=contact,
                customer_type=cp.customer_type(cust_answers), payload=payload,
                estimate=priced["result"], rate=rate)
        except web_leads.DuplicateSubmission:
            done = await web_leads.existing_reference(ctx.pro_id, sid)
            return {"ok": True, "reference": done["reference"] if done else None}
        except repo.RateLimited as e:
            raise _rate_limited(e.wait, INQUIRY_IP_LIMIT[1]) from None
        if held is not None:
            await _notify_held(ctx.pro_id)
            return {"ok": True, "reference": held["reference"]}
        if created.get("spam"):
            # Filed as spam (a known sender): stored, never announced.
            return {"ok": True, "reference": created["reference"]}
        # consent.at and received_at are stamped in web_leads.create, inside the transaction.
        await _notify(ctx.pro_id, created, label_de, contact, rng)
        await _confirm(ctx, created, contact, label=label_de, via_contact=False,
                       answers=payload["answers_readable"], shown=shown, vat=priced["vat"])
        return {"ok": True, "reference": created["reference"]}
    return await _handle(public_key, request, run, need_enabled_always=True)


@router.post("/contact")
async def contact(public_key: str, request: Request, lang: str = "de"):
    """The plain contact form (migration 095): `{submission_id, name,
    email?, phone?, zip?, message, consent:true, turnstile_token?,
    website:""}` → `{ok:true, reference}`. No job, no answers, no price.

    Only for a key whose mode offers the form ("contact" or "both"); any
    other answers 404 `contact_not_offered`. Everything else is the
    calculator enquiry's: honeypot, idempotent submission_id, the same
    'inquiry' rate limits taken in the lead's own transaction, Turnstile,
    and the same consent record. The lead lands in this business's Anfragen
    as "Kontaktformular" (source_ref 'kontakt:<calculator id>')."""
    lang = cp.lang_of(lang)

    async def run(ctx: _Ctx):
        if not cp.offers_contact(ctx.mode):
            raise PublicError(404, "contact_not_offered",
                              "Das Kontaktformular ist für diese Website nicht eingeschaltet.")
        body = await _json_body(request)
        if body.get("website"):
            # Looks accepted to the bot; nothing is stored.
            return {"ok": True, "reference": None}
        sid, done = await _submission(ctx, body)
        if done:
            return {"ok": True, "reference": done["reference"]}

        iph = _ip_hash(request)
        await _precheck(ctx, "inquiry", INQUIRY_IP_LIMIT, iph)
        await _precheck(ctx, "inquiry", INQUIRY_KEY_LIMIT, None)
        try:
            contact = cp.read_contact_message(body)
        except cp.AnswerError as e:
            raise PublicError(422, e.code, str(e), field=e.field) from None
        await _check_turnstile(request, body)

        country = await ctx.country()
        name = await ctx.business_name()
        payload = {
            "v": 1, "kind": "website_contact",
            "calculator_id": ctx.calculator_id, "page_origin": ctx.origin,
            "preview": ctx.preview, "lang": lang,
            "job_key": None, "job_label": None,
            "contact": {k: contact.get(k) for k in ("name", "email", "phone", "street", "zip", "city")},
            "message": contact["message"],
            "estimate": None,
            "consent": {"given": True, "version": cp.CONSENT_VERSION,
                        "text": cp.consent_text(name, lang),
                        "calculator_id": ctx.calculator_id},
        }
        rate = {"ip_hash": iph, "limits": _limits((INQUIRY_IP_LIMIT, True),
                                                  (INQUIRY_KEY_LIMIT, False))}
        try:
            held, created = await _take_enquiry(
                ctx, sid=sid, country=country, job=None, label_de=cp.CONTACT_LABEL_DE,
                contact=contact, customer_type="private", payload=payload, estimate=None,
                rate=rate)
        except web_leads.DuplicateSubmission:
            done = await web_leads.existing_reference(ctx.pro_id, sid)
            return {"ok": True, "reference": done["reference"] if done else None}
        except repo.RateLimited as e:
            raise _rate_limited(e.wait, INQUIRY_IP_LIMIT[1]) from None
        if held is not None:
            await _notify_held(ctx.pro_id)
            return {"ok": True, "reference": held["reference"]}
        if created.get("spam"):
            return {"ok": True, "reference": created["reference"]}
        await _notify(ctx.pro_id, created, cp.CONTACT_LABEL_DE, contact, None, via_contact=True)
        await _confirm(ctx, created, contact, label=None, via_contact=True)
        return {"ok": True, "reference": created["reference"]}
    return await _handle(public_key, request, run, need_enabled_always=True)


async def _take_enquiry(ctx: _Ctx, *, sid: str, country: str, job: Optional[dict],
                        label_de: str, contact: dict, customer_type: str, payload: dict,
                        estimate: Optional[dict], rate: dict) -> tuple[Optional[dict], Optional[dict]]:
    """Write the enquiry as a lead, or hold it when the business's plan does
    not take it now (services/plans.enquiry_route: past the trial's 10, trial
    ended without a plan, or a plan without the widget): (held, None) or
    (None, created). The decision and the write are one step under the
    business's Anfragen lock (plan_guard.enquiry_slot), so a burst of
    visitors cannot all slip under the limit. The visitor gets the normal
    success answer either way, so nothing about the plan reaches the public.
    Raises web_leads.DuplicateSubmission or calculators.RateLimited with
    nothing written.

    A sender this business already marked as spam (same e-mail or phone,
    this business only) is written straight into Spam before the plan is
    asked: not held, not counted, no notification (created["spam"]); the
    visitor's answer is the same."""
    if await web_leads.is_spam_sender(ctx.pro_id, contact, country):
        created = await web_leads.create(
            pro_id=ctx.pro_id, calculator_id=ctx.calculator_id, submission_id=sid,
            country=country, job=job, job_label_de=label_de, contact=contact,
            customer_type=customer_type, payload=payload, suggestion=None,
            estimate=estimate, rate=rate, spam=True)
        return None, created
    async with plan_guard.enquiry_slot(ctx.pro_id) as (route, reason):
        if route == "hold":
            held = await web_leads.hold(
                pro_id=ctx.pro_id, calculator_id=ctx.calculator_id, submission_id=sid,
                country=country, job=job, job_label_de=label_de, contact=contact,
                customer_type=customer_type, payload=payload, estimate=estimate,
                reason=reason or "no_plan", rate=rate)
            return held, None
        suggestion = await web_leads.merge_suggestion(ctx.pro_id, contact, country)
        created = await web_leads.create(
            pro_id=ctx.pro_id, calculator_id=ctx.calculator_id, submission_id=sid,
            country=country, job=job, job_label_de=label_de, contact=contact,
            customer_type=customer_type, payload=payload, suggestion=suggestion,
            estimate=estimate, rate=rate)
        return None, created


async def _notify_held(pro_id: str) -> None:
    """One line for the business, without the enquirer's details: who wrote
    and what about stays hidden until the enquiry is released."""
    from services.notify import notify_pro
    try:
        await notify_pro(pro_id, kind="web_inquiry_held",
                         title="Eine weitere Anfrage wartet",
                         body="Über Ihre Website ist eine weitere Anfrage eingegangen. "
                              "Sie wird sichtbar, sobald Ihr Plan sie einschließt. Plan wählen.",
                         link_to="/billing", personal_data=False)
    except Exception:  # noqa: BLE001 — the enquiry is stored; a failed notice must not undo it
        logger.exception("site-open: held notification failed")


async def _notify(pro_id: str, created: dict, label: str, contact: dict, rng,
                  via_contact: bool = False) -> None:
    """Bell and e-mail to this business only (notify_pro never raises)."""
    from services.notify import eur, notify_pro
    city = contact.get("city") or (contact.get("zip") if via_contact else None)
    title = f"Neue Anfrage über Ihre Website: {label}" + (f", {city}" if city else "")
    via = "das Kontaktformular" if via_contact else "den Anfragen-Rechner"
    body = (f"{contact['name']} hat über {via} auf Ihrer Website "
            f"eine Anfrage gesendet ({created['job_number']}, Referenz des Kunden "
            f"{created['reference']}).")
    if rng:
        body += f"\nGezeigte Schätzung: {eur(rng[0])} – {eur(rng[1])} brutto."
    # For an address the business has not confirmed yet: no name, no place,
    # no contact data (services/notify.py), only that one is waiting.
    safe = (f"Neue Anfrage über Ihre Website: {label}",
            f"Über {via} auf Ihrer Website ist eine neue Anfrage eingegangen "
            f"({created['job_number']}). Wer angefragt hat und wie Sie die Person erreichen, "
            f"sehen Sie in der App. Bestätigen Sie Ihre E-Mail-Adresse (Link in unserer "
            f"Bestätigungs-Mail, neu anfordern in der App), dann senden wir Ihnen diese "
            f"Angaben künftig auch per E-Mail.")
    try:
        await notify_pro(pro_id, kind="web_inquiry", title=title, body=body,
                         link_to=f"/anfragen/{created['job_id']}", job_id=created["job_id"],
                         mail_without_pii=safe)
    except Exception:  # noqa: BLE001 — the lead is stored; a failed notice must not undo it
        logger.exception("site-open: notification failed")


async def _confirm(ctx: _Ctx, created: dict, contact: dict, *, label: Optional[str],
                   via_contact: bool, answers: Optional[list] = None,
                   shown: Optional[dict] = None, vat=None) -> None:
    """The visitor's confirmation mail (services/enquirer_confirmation):
    only for an enquiry that became a lead, never for a held one (the
    callers return before this), never for spam, limited per recipient and
    per business. Prepared here, sent after the answer has gone to the
    visitor (ctx.after, run by _handle), so a slow mail provider never holds
    the submit. Nothing here may fail the stored enquiry."""
    from services import enquirer_confirmation
    try:
        kwargs = dict(
            secret=get_jwt_secret(), pro_id=ctx.pro_id, contact=dict(contact),
            business=await ctx.business_name(), reference=created["reference"],
            label=label, via_contact=via_contact, answers=answers, shown=shown,
            vat_note=cp.vat_note(vat, "de") if shown and vat else None,
            validity_note=cp.validity_note("de") if shown else None,
            public_contact=public_contact(ctx.calc))
    except Exception:  # noqa: BLE001 — the lead is stored; the confirmation is a courtesy
        logger.exception("site-open: confirmation not prepared")
        return

    async def run() -> None:
        try:
            await enquirer_confirmation.send(**kwargs)
        except Exception:  # noqa: BLE001
            logger.exception("site-open: confirmation failed")

    ctx.after.append(run)
