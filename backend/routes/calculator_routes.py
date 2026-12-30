"""Anfragen-Rechner settings: the business's own website calculator.

`/api/calculator` (signed-in business). The row is created on the first
read, switched off. Switching it on needs the business's trade(s), a privacy
URL, at least one allowed website (R5) and at least one Leistung the
selection actually offers; the answer lists what is still missing as
`missing`, so the page can explain each item in place.

"Kontakt für Besucher" (`contact_email`, `contact_phone`) is the only contact
the widget and the embed snippet ever publish. The page suggests the
profile's details (`contact_suggestion`, the login e-mail and phone) until
the Betrieb has saved the section once (`contact_saved`); nothing is
published before that.

`mode` (migration 095): 'calculator', 'contact' (a plain contact form, for
a business that shows no prices or whose trade has no calculator) or
'both'. A contact-only widget needs no trade and no Leistung to be switched
on, only the privacy URL and a website; the embed snippet is the same.

**Clearance (migration 100, go-live W2).** On top of what the widget
itself needs (`missing`), switching it on needs what makes it safe to run
(`clearance_missing`):
  * `email_verified`: the account's address is confirmed (enquiries carry
    personal data; services/email_verification). Not for admin accounts.
  * `licence`: the Gewerbeschein is verified by the admin
    (pro_profiles.licence_status = 'verified');
  * `rates`: the business confirmed the prices the calculator shows
    ("Preise bestätigt am", pro_profiles.rates_confirmed_at, set by POST
    /api/calculator/confirm-rates).
Licence and rates only where the widget shows prices (mode 'calculator' or
'both'); a contact form shows none. They are checked when the widget is
switched on, or when a running contact form starts showing prices; a widget
that is already running is never switched off for them. It is listed for
the admin instead (GET /api/admin/widget-flags), and the page shows the
business what is open. The check and the save run in one transaction with
the calculator row locked, so two saves at once cannot each pass alone and
together switch on what neither could. "Preise bestätigt" needs an hourly
rate and is cleared when the prices change (migration 100 triggers).

The public side, which a visitor's browser calls from the business's own
website, is routes/site_open_routes.py; the enquiries it creates are read
through routes/lead_routes.py.
"""
from __future__ import annotations

import html
import os
import re
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import calculators as repo
from routes._pro import require_pro_id
from routes.estimate_routes import _country_for
from services import calculator_public as cp
from services import email_verification, trades, widget_cache

router = APIRouter(prefix="/calculator", tags=["calculator"])

LANG = Query(default="de", pattern="^(de|en|tr|es)$")
DEFAULT_APP_URL = "https://servicemarket.at"
_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def app_url() -> str:
    """Where the widget script is served: the app's own origin."""
    return (os.environ.get("FRONTEND_URL") or DEFAULT_APP_URL).rstrip("/")


def embed_snippet(public_key: str, contact: Optional[dict] = None) -> str:
    """The two lines a Betrieb pastes into its website.

    The Betrieb's name and its saved "Kontakt für Besucher" travel in the
    snippet itself, so a visitor still sees how to reach the Betrieb when the
    widget cannot load its settings (website not on the allowed list, key
    rotated, network down). Only what the Betrieb saved for visitors; an
    empty field is left out.

    `data-api` names the API explicitly. The widget would otherwise take
    the origin it was loaded from, which is wrong when a site builder
    copies the script onto its own host or serves it through a proxy (the
    widget would then call the builder's host and fail). The API is the
    app's own origin (same-origin /api on Vercel).
    """
    attrs = [f'data-sm-rechner="{html.escape(public_key, quote=True)}"',
             f'data-api="{html.escape(app_url(), quote=True)}"']
    for attr, field in (("data-name", "name"), ("data-tel", "phone"), ("data-mail", "email")):
        v = ((contact or {}).get(field) or "").strip()
        if v:
            attrs.append(f'{attr}="{html.escape(v[:120], quote=True)}"')
    return (f'<div {" ".join(attrs)}></div>\n'
            f'<script src="{app_url()}/widget/anfragen.js" async></script>')


async def _profile_contact(pro_id: str) -> dict:
    """The business name, and the profile's e-mail and phone. The e-mail and
    phone are a SUGGESTION for the settings page only, never published."""
    p = await pg.fetchrow(
        "select p.business_name, u.name, u.email::text as email, u.phone "
        "  from pro_profiles p join users u on u.id = p.user_id where p.id = $1", pro_id) or {}
    name = (p.get("business_name") or "").strip() or (p.get("name") or "").strip()
    return {"name": name, "phone": (p.get("phone") or "").strip() or None,
            "email": (p.get("email") or "").strip() or None}


def public_contact(row: dict, name: str) -> dict:
    """What the snippet carries: the name, and only the saved visitor contact."""
    return {"name": name, "phone": row.get("contact_phone") or None,
            "email": row.get("contact_email") or None}


async def offered_trades(pro_id: str) -> list[str]:
    """The enabled trades the calculator can actually offer."""
    return [t for t in await trades.enabled_for(pro_id) if t in cp.estimator.OFFERED_TRADES]


def _missing(row: dict, offered: list[str], country: str) -> list[str]:
    """What blocks switching on: trades | no_jobs | privacy_url |
    allowed_origins. `offered` is the trades the calculator can offer
    (OFFERED_TRADES only); `no_jobs` when those trades are set but the
    selection leaves no job on offer. Trades and Leistungen are needed only
    in 'calculator' mode: with the contact form ('contact', 'both') the
    widget always has something to offer."""
    out = []
    if cp.mode_of(row) == "calculator":
        if not offered:
            out.append("trades")
        elif not cp.offered_jobs(offered, list(row.get("job_keys") or []), country):
            out.append("no_jobs")
    if not row.get("privacy_url"):
        out.append("privacy_url")
    if not row.get("allowed_origins"):
        out.append("allowed_origins")
    return out


CLEARANCE_ITEMS = ("email_verified", "licence", "rates")
PRICE_ITEMS = ("licence", "rates")


async def clearance_facts(pro_id: str) -> dict:
    """What clearance is judged on, for one business (scoped by pro_id).
    Before migration 100 the prices count as not confirmed."""
    rates = "p.rates_confirmed_at" if await email_verification.ready() else "null::timestamptz"
    return await pg.fetchrow(
        "select u.role::text as role, u.email::text as email, "
        "       coalesce(u.is_email_verified, false) as is_email_verified, "
        f"       coalesce(p.licence_status, 'missing') as licence_status, {rates} as rates_confirmed_at, "
        "       p.hourly_rate "
        "  from pro_profiles p join users u on u.id = p.user_id where p.id = $1", pro_id) or {}


def clearance_missing(facts: dict, mode: str) -> list[str]:
    """email_verified | licence | rates, in that order: what blocks
    switching the widget on (see the module docstring)."""
    out = []
    if email_verification.needs_verification(dict(facts)):
        out.append("email_verified")
    if cp.offers_calculator(mode):
        if (facts.get("licence_status") or "missing") != "verified":
            out.append("licence")
        if not facts.get("rates_confirmed_at"):
            out.append("rates")
    return out


def blocking_clearance(current: dict, after: dict, facts: dict) -> list[str]:
    """The clearance items this edit must not pass without. Only a change
    that switches the widget on, or makes a running one show prices, is
    judged; a running widget is never refused (or switched off) for them."""
    if not after.get("enabled"):
        return []
    need = clearance_missing(facts, cp.mode_of(after))
    was_on = bool(current.get("enabled"))
    if was_on:
        need = [k for k in need if k != "email_verified"]
        if cp.offers_calculator(cp.mode_of(current)):
            need = [k for k in need if k not in PRICE_ITEMS]
    return need


async def _shape(pro_id: str, row: dict, lang: str = "de") -> dict:
    enabled_trades = await offered_trades(pro_id)
    country = await _country_for(pro_id)
    jobs = cp.selectable_jobs(enabled_trades, country)
    profile = await _profile_contact(pro_id)
    return {
        "enabled": bool(row["enabled"]),
        "mode": cp.mode_of(row),
        "public_key": row["public_key"],
        "allowed_origins": list(row.get("allowed_origins") or []),
        "job_keys": list(row.get("job_keys") or []),
        "headline": row.get("headline"),
        "privacy_url": row.get("privacy_url"),
        "accent": row.get("accent"),
        "contact_email": row.get("contact_email"),
        "contact_phone": row.get("contact_phone"),
        "contact_saved": row.get("contact_saved_at") is not None,
        "contact_suggestion": {"email": profile["email"], "phone": profile["phone"]},
        "embed_snippet": embed_snippet(row["public_key"], public_contact(row, profile["name"])),
        "script_url": f"{app_url()}/widget/anfragen.js",
        "available_jobs": [{"key": j["key"], "label": cp.job_label(j, country, lang),
                            "trade": j["trade"], "trade_label": cp.trade_label(j["trade"], lang)}
                           for j in jobs],
        "trades_set": bool(enabled_trades),
        "missing": _missing(row, enabled_trades, country),
        **_clearance_out(row, await clearance_facts(pro_id)),
    }


def _clearance_out(row: dict, facts: dict) -> dict:
    missing = clearance_missing(facts, cp.mode_of(row))
    confirmed = facts.get("rates_confirmed_at")
    return {
        "clearance": {
            "email_verified": not email_verification.needs_verification(dict(facts)),
            "licence_status": facts.get("licence_status") or "missing",
            "rates_confirmed_at": confirmed.isoformat() if confirmed else None,
            "hourly_rate": float(facts["hourly_rate"]) if facts.get("hourly_rate") is not None else None,
        },
        "clearance_missing": missing,
        # Running, but would not be allowed on today: the admin sees it in
        # GET /api/admin/widget-flags.
        "flagged": bool(row.get("enabled")) and bool(missing),
    }


class CalculatorPatch(BaseModel):
    enabled: Optional[bool] = None
    mode: Optional[str] = Field(default=None, max_length=20)
    allowed_origins: Optional[list[str]] = Field(default=None, max_length=40)
    job_keys: Optional[list[str]] = Field(default=None, max_length=500)
    headline: Optional[str] = Field(default=None, max_length=120)
    privacy_url: Optional[str] = Field(default=None, max_length=500)
    accent: Optional[str] = Field(default=None, max_length=20)
    contact_email: Optional[str] = Field(default=None, max_length=200)
    contact_phone: Optional[str] = Field(default=None, max_length=40)


@router.get("")
async def get_calculator(lang: str = LANG, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return await _shape(pro_id, await repo.for_pro(pro_id), lang)


@router.put("")
async def put_calculator(body: CalculatorPatch, lang: str = LANG,
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    # One transaction with the calculator row locked: the check below reads
    # the current row, decides, and writes only the fields sent. Without the
    # lock two saves at once (`{mode: contact, enabled: true}` and
    # `{mode: calculator}`) each passed on their own and together left a
    # price-showing widget switched on that neither would have been allowed
    # to switch on. Every query inside (repositories included) runs on this
    # connection (pg.bound_transaction), so the second save waits and then
    # judges the row the first one left.
    async with pg.bound_transaction():
        await repo.for_pro(pro_id)  # created, switched off, on first use
        current = await repo.for_pro_locked(pro_id)
        row = await _apply_patch(pro_id, current, body)
    # After commit as well: a widget read between the write and the commit
    # could have cached the old row (services/widget_cache).
    widget_cache.invalidate_pro(pro_id)
    return await _shape(pro_id, row, lang)


async def _apply_patch(pro_id: str, current: dict, body: CalculatorPatch) -> dict:
    sent = body.model_fields_set
    data: dict[str, Any] = {}

    if "allowed_origins" in sent:
        origins: list[str] = []
        for raw in body.allowed_origins or []:
            try:
                origins.append(cp.normalise_origin(raw))
            except ValueError:
                raise HTTPException(422, detail={
                    "message": f"„{raw}“ ist keine gültige Website-Adresse. "
                               "Bitte die Domain angeben, z. B. meinbetrieb.at.",
                    "code": "invalid_origin", "value": raw}) from None
        origins = cp.with_www_twin(origins)
        if len(origins) > cp.MAX_ORIGINS:
            raise HTTPException(422, detail={
                "message": f"Höchstens {cp.MAX_ORIGINS} Website-Adressen (www und ohne www "
                           "zählen einzeln).", "code": "too_many_origins"})
        data["allowed_origins"] = origins

    if "job_keys" in sent:
        enabled_trades = await trades.enabled_for(pro_id)
        selectable = {j["key"] for j in cp.selectable_jobs(enabled_trades, await _country_for(pro_id))}
        # A key already stored passes: the Betrieb's trades may have changed
        # since, and a stale Leistung must not block saving anything else.
        # The public side offers only what the trades still allow.
        stored = set((current or {}).get("job_keys") or [])
        keys: list[str] = []
        for k in body.job_keys or []:
            if k not in selectable and k not in stored:
                raise HTTPException(422, detail={
                    "message": "Diese Leistung gehört nicht zu Ihrem freigeschalteten Gewerk.",
                    "code": "job_not_offered", "value": k})
            if k not in keys:
                keys.append(k)
        data["job_keys"] = keys

    if "headline" in sent:
        data["headline"] = (body.headline or "").strip() or None

    if "privacy_url" in sent:
        url = (body.privacy_url or "").strip()
        if url:
            if not re.match(r"^https?://[^\s/]+\.[^\s]+$", url, re.I) or any(c.isspace() for c in url):
                raise HTTPException(422, detail={
                    "message": "Bitte die vollständige Adresse Ihrer Datenschutzerklärung angeben "
                               "(beginnt mit https://).", "code": "invalid_privacy_url"})
        data["privacy_url"] = url or None

    if "accent" in sent:
        a = (body.accent or "").strip()
        if a:
            m = _HEX.match(a)
            if not m:
                raise HTTPException(422, detail={
                    "message": "Die Farbe bitte als Hex-Wert angeben, z. B. #1f6feb.",
                    "code": "invalid_accent"})
            h = m.group(1).lower()
            a = "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)
        data["accent"] = a or None

    if "contact_email" in sent or "contact_phone" in sent:
        if "contact_email" in sent:
            e = " ".join((body.contact_email or "").split())
            if e and not cp.is_email(e):
                raise HTTPException(422, detail={
                    "message": "Die E-Mail-Adresse für Besucher ist nicht gültig.",
                    "code": "invalid_contact_email"})
            data["contact_email"] = e.lower() or None
        if "contact_phone" in sent:
            ph = " ".join((body.contact_phone or "").split())
            if ph and not cp.is_phone(ph):
                raise HTTPException(422, detail={
                    "message": "Die Telefonnummer für Besucher ist nicht gültig.",
                    "code": "invalid_contact_phone"})
            data["contact_phone"] = ph or None
        data["contact_saved_at"] = datetime.now(timezone.utc)

    if "mode" in sent and body.mode is not None:
        if body.mode not in cp.MODES:
            raise HTTPException(422, detail={
                "message": "Unbekannte Art des Widgets.", "code": "invalid_mode"})
        data["mode"] = body.mode

    if "enabled" in sent and body.enabled is not None:
        data["enabled"] = body.enabled

    # Checked against the state the edit would leave, so removing the last
    # website or the privacy URL from a running calculator is refused too.
    after = {**current, **data}
    if after.get("enabled"):
        missing = _missing(after, await offered_trades(pro_id), await _country_for(pro_id))
        if missing:
            message = ("Der Rechner kann erst eingeschaltet werden, wenn Gewerk, "
                       "mindestens eine angebotene Leistung, Datenschutz-Adresse und "
                       "mindestens eine Website eingetragen sind.")
            if cp.mode_of(after) != "calculator":
                message = ("Das Formular kann erst eingeschaltet werden, wenn Datenschutz-Adresse "
                           "und mindestens eine Website eingetragen sind.")
            raise HTTPException(422, detail={
                "message": message, "code": "cannot_enable", "missing": missing})

        need = blocking_clearance(current, after, await clearance_facts(pro_id))
        if need:
            raise HTTPException(422, detail={
                "message": clearance_message(need, cp.mode_of(after)),
                "code": "not_cleared", "missing": need})

    return await repo.update(pro_id, data)


_CLEARANCE_PHRASE = {
    "email_verified": "Ihre E-Mail-Adresse bestätigt",
    "licence": "Ihr Gewerbeschein geprüft",
    "rates": "Ihre Preise bestätigt",
}


def clearance_message(missing: list[str], mode: str) -> str:
    """The 422 text, built from what is actually missing and what the widget
    shows (a contact form needs only the confirmed address)."""
    noun = {"calculator": "Der Rechner", "contact": "Das Kontaktformular"}.get(mode, "Das Widget")
    parts = [_CLEARANCE_PHRASE[k] for k in CLEARANCE_ITEMS if k in missing]
    if not parts:
        return f"{noun} kann noch nicht eingeschaltet werden."
    joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " und " + parts[-1]
    # "Ihre Preise" is plural on its own: "... wenn Ihre Preise bestätigt sind."
    plural = len(parts) > 1 or missing_plural(missing)
    return f"{noun} kann erst eingeschaltet werden, wenn {joined} {'sind' if plural else 'ist'}."


def missing_plural(missing: list[str]) -> bool:
    return [k for k in CLEARANCE_ITEMS if k in missing] == ["rates"]


NO_HOURLY_RATE = ("Bitte tragen Sie zuerst Ihren Stundensatz ein (Kalkulation). Ohne ihn gibt es "
                  "keine Preise, die Sie bestätigen könnten.")


@router.post("/confirm-rates")
async def confirm_rates(lang: str = LANG, user: dict = Depends(get_current_user)):
    """"Preise bestätigt": the business has checked the prices the
    calculator shows (its hourly rate, its own rates, the catalogue values
    where it set none) and wants visitors to see them. Stamps
    pro_profiles.rates_confirmed_at with now; confirming again moves the
    date.

    Refused while no hourly rate is set: there is nothing of the business's
    own to confirm yet. The date is cleared again when the hourly rate or a
    rate the business typed changes later (migration 100 triggers), so the
    page never shows "bestätigt am" for prices that were not; a running
    widget then shows up in the admin list (GET /api/admin/widget-flags)."""
    pro_id = await require_pro_id(user)
    done = await pg.fetchval(
        "update pro_profiles set rates_confirmed_at = now() "
        "where id = $1 and hourly_rate is not null and hourly_rate > 0 returning 1", pro_id)
    if not done:
        raise HTTPException(422, detail={"message": NO_HOURLY_RATE, "code": "no_hourly_rate"})
    return await _shape(pro_id, await repo.for_pro(pro_id), lang)


@router.post("/rotate-key")
async def rotate_key(lang: str = LANG, user: dict = Depends(get_current_user)):
    """A new public key. Every embed with the old one answers 404 from now on."""
    pro_id = await require_pro_id(user)
    return await _shape(pro_id, await repo.rotate(pro_id), lang)
