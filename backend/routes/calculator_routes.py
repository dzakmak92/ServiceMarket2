"""Anfragen-Rechner settings: the business's own website calculator.

`/api/calculator` (signed-in business). The row is created on the first
read, switched off. Switching it on needs the business's trade(s), a privacy
URL and at least one allowed website (R5); the answer lists what is still
missing as `missing`, so the page can explain each item in place.

The public side, which a visitor's browser calls from the business's own
website, is routes/site_open_routes.py; the enquiries it creates are read
through routes/lead_routes.py.
"""
from __future__ import annotations

import html
import os
import re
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

    The Betrieb's name, phone and e-mail travel in the snippet itself, so a
    visitor still sees how to reach the Betrieb when the widget cannot load its
    settings (website not on the allowed list, key rotated, network down).
    Those are the details the Betrieb already shows publicly on its own site.
    """
    attrs = [f'data-sm-rechner="{html.escape(public_key, quote=True)}"']
    for attr, field in (("data-name", "name"), ("data-tel", "phone"), ("data-mail", "email")):
        v = ((contact or {}).get(field) or "").strip()
        if v:
            attrs.append(f'{attr}="{html.escape(v[:120], quote=True)}"')
    return (f'<div {" ".join(attrs)}></div>\n'
            f'<script src="{app_url()}/widget/anfragen.js" async></script>')


async def _public_contact(pro_id: str) -> dict:
    p = await pg.fetchrow(
        "select p.business_name, u.name, u.email::text as email, u.phone "
        "  from pro_profiles p join users u on u.id = p.user_id where p.id = $1", pro_id) or {}
    name = (p.get("business_name") or "").strip() or (p.get("name") or "").strip()
    return {"name": name, "phone": p.get("phone"), "email": p.get("email")}


def _missing(row: dict, enabled_trades: list[str]) -> list[str]:
    out = []
    if not enabled_trades:
        out.append("trades")
    if not row.get("privacy_url"):
        out.append("privacy_url")
    if not row.get("allowed_origins"):
        out.append("allowed_origins")
    return out


async def _shape(pro_id: str, row: dict, lang: str = "de") -> dict:
    enabled_trades = [t for t in await trades.enabled_for(pro_id)
                      if t in cp.estimator.OFFERED_TRADES]
    country = await _country_for(pro_id)
    jobs = cp.selectable_jobs(enabled_trades, country)
    return {
        "enabled": bool(row["enabled"]),
        "public_key": row["public_key"],
        "allowed_origins": list(row.get("allowed_origins") or []),
        "job_keys": list(row.get("job_keys") or []),
        "headline": row.get("headline"),
        "privacy_url": row.get("privacy_url"),
        "accent": row.get("accent"),
        "embed_snippet": embed_snippet(row["public_key"], await _public_contact(pro_id)),
        "script_url": f"{app_url()}/widget/anfragen.js",
        "available_jobs": [{"key": j["key"], "label": cp.job_label(j, country, lang),
                            "trade": j["trade"], "trade_label": cp.trade_label(j["trade"], lang)}
                           for j in jobs],
        "trades_set": bool(enabled_trades),
        "missing": _missing(row, enabled_trades),
    }


class CalculatorPatch(BaseModel):
    enabled: Optional[bool] = None
    allowed_origins: Optional[list[str]] = Field(default=None, max_length=40)
    job_keys: Optional[list[str]] = Field(default=None, max_length=500)
    headline: Optional[str] = Field(default=None, max_length=120)
    privacy_url: Optional[str] = Field(default=None, max_length=500)
    accent: Optional[str] = Field(default=None, max_length=20)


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
        keys: list[str] = []
        for k in body.job_keys or []:
            if k not in selectable:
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

    if "enabled" in sent and body.enabled is not None:
        data["enabled"] = body.enabled

    # Checked against the state the edit would leave, so removing the last
    # website or the privacy URL from a running calculator is refused too.
    after = {**current, **data}
    if after.get("enabled"):
        missing = _missing(after, await trades.enabled_for(pro_id))
        if missing:
            raise HTTPException(422, detail={
                "message": "Der Rechner kann erst eingeschaltet werden, wenn Gewerk, "
                           "Datenschutz-Adresse und mindestens eine Website eingetragen sind.",
                "code": "cannot_enable", "missing": missing})

    row = await repo.update(pro_id, data)
    return await _shape(pro_id, row, lang)


@router.post("/rotate-key")
async def rotate_key(lang: str = LANG, user: dict = Depends(get_current_user)):
    """A new public key. Every embed with the old one answers 404 from now on."""
    pro_id = await require_pro_id(user)
    return await _shape(pro_id, await repo.rotate(pro_id), lang)
