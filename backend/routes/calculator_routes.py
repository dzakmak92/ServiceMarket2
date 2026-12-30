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
from services import trades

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
    """
    attrs = [f'data-sm-rechner="{html.escape(public_key, quote=True)}"']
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
    current = await repo.for_pro(pro_id)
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

    row = await repo.update(pro_id, data)
    return await _shape(pro_id, row, lang)


@router.post("/rotate-key")
async def rotate_key(lang: str = LANG, user: dict = Depends(get_current_user)):
    """A new public key. Every embed with the old one answers 404 from now on."""
    pro_id = await require_pro_id(user)
    return await _shape(pro_id, await repo.rotate(pro_id), lang)
