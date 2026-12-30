"""The plans as the owner catalogue describes them, for the plan page.

Names, prices, units, terms, includes and excludes come only from the owner
catalogue: backend/data/owner_catalog.json merged with the owner's own edits
(table owner_catalog_overrides, migration 092), read through the existing
code in routes/owner_catalog_routes.py. Nothing here writes a price or a
promise of its own.

An item, or an includes/excludes entry, whose status says "geplant" is never
shown: it is not for sale yet.
"""
from __future__ import annotations

from typing import Any, Optional

from services import plans


def _planned(status: Any) -> bool:
    return isinstance(status, str) and status.strip().lower().startswith("geplant")


def _entries(values: Any) -> list[str]:
    out: list[str] = []
    for v in values or []:
        if isinstance(v, dict):
            if _planned(v.get("status")):
                continue
            v = v.get("text") or v.get("name")
        if isinstance(v, str) and v.strip():
            out.append(v.strip())
    return out


def shape(merged: dict) -> list[dict]:
    """The plan items of a merged catalogue, in plans.PLANS order. Pure."""
    items = {i.get("key"): i for g in merged.get("groups") or [] for i in g.get("items") or []}
    out = []
    for key in plans.PLANS:
        it = items.get(key)
        if not it or _planned(it.get("status")):
            continue
        out.append({
            "key": key,
            "name": it.get("name") or key,
            "price": it.get("price"),
            "unit": it.get("unit"),
            "term": it.get("term"),
            "includes": _entries(it.get("includes")),
            "excludes": _entries(it.get("excludes")),
            "recommended": bool(it.get("recommended")),
            "trial": key == plans.TRIAL_PLAN,
        })
    return out


async def items() -> list[dict]:
    from routes import owner_catalog_routes as oc
    return shape(oc._merge(oc._base(), await oc._rows()))


def names(shaped: list[dict]) -> dict[str, str]:
    return {i["key"]: i["name"] for i in shaped}


def name_of(shaped: list[dict], key: Optional[str]) -> Optional[str]:
    return names(shaped).get(key or "") if key else None
