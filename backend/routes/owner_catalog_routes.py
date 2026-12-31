"""Mein Katalog: what the platform sells to trade businesses. Owner only.

The catalogue itself is backend/data/owner_catalog.json, a proposal the owner
approves item by item. The page /owner/katalog reads it here merged with the
owner's own edits (table owner_catalog_overrides, migration 092) and saves an
edit per item: price, term (Laufzeit), the "Stand heute" status line and the
offer text used in letters, e-mails and offers.

Same guard as /admin and /prospector: require_admin.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import require_admin
from db import pg

router = APIRouter(prefix="/owner", tags=["owner"])

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "owner_catalog.json"
FIELDS = ("price", "term", "offer_text", "status")


@lru_cache(maxsize=1)
def _base() -> dict:
    with CATALOG_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _keys() -> set[str]:
    return {i["key"] for g in _base()["groups"] for i in g.get("items", [])}


class OverrideIn(BaseModel):
    """Only the fields sent are changed; a field sent as null goes back to
    the value in the file."""
    price: Optional[float] = Field(default=None, ge=0, le=100000)
    term: Optional[str] = Field(default=None, max_length=200)
    offer_text: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[str] = Field(default=None, max_length=500)


def _merge(base: dict, rows: list[dict]) -> dict:
    out = copy.deepcopy(base)
    by_key = {r["item_key"]: r for r in rows}
    for g in out["groups"]:
        for item in g.get("items", []):
            r = by_key.get(item["key"])
            item["default"] = {"price": item.get("price"), "term": item.get("term"),
                               "status": item.get("status")}
            item["offer_text"] = None
            item["overridden"] = []
            item["updated_at"] = None
            if not r:
                continue
            for f in FIELDS:
                if r.get(f) is not None:
                    item[f] = float(r[f]) if f == "price" else r[f]
                    item["overridden"].append(f)
            item["updated_at"] = r["updated_at"].isoformat() if r.get("updated_at") else None
    return out


async def _rows() -> list[dict]:
    return await pg.fetch(
        "select item_key, price::float8 as price, term, offer_text, status, updated_at "
        "from owner_catalog_overrides")


@router.get("/catalog")
async def get_catalog(_: dict = Depends(require_admin)):
    from services import abo
    # Whether the invoicing business charges VAT decides the wording.
    return {**_merge(_base(), await _rows()), "small_business": await abo.issuer_small_business()}


@router.put("/catalog/items/{key}")
async def save_item(key: str, body: OverrideIn, user: dict = Depends(require_admin)):
    if key not in _keys():
        raise HTTPException(404, "Unknown catalogue item")
    sent = body.model_dump(exclude_unset=True)
    if not sent:
        raise HTTPException(422, "Nothing to save")
    for f in ("term", "offer_text", "status"):
        if f in sent and sent[f] is not None:
            sent[f] = sent[f].strip() or None
    cur = await pg.fetchrow(
        "select price::float8 as price, term, offer_text, status "
        "from owner_catalog_overrides where item_key = $1", key) or {}
    new = {f: (sent[f] if f in sent else cur.get(f)) for f in FIELDS}
    if all(new[f] is None for f in FIELDS):
        await pg.execute("delete from owner_catalog_overrides where item_key = $1", key)
    else:
        await pg.execute(
            """
            insert into owner_catalog_overrides
                   (item_key, price, term, offer_text, status, updated_by, updated_at)
            values ($1, $2, $3, $4, $5, $6, now())
            on conflict (item_key) do update
               set price = excluded.price, term = excluded.term,
                   offer_text = excluded.offer_text, status = excluded.status,
                   updated_by = excluded.updated_by, updated_at = now()
            """,
            key, new["price"], new["term"], new["offer_text"], new["status"], user["id"])
    merged = _merge(_base(), await _rows())
    item = next(i for g in merged["groups"] for i in g.get("items", []) if i["key"] == key)
    return {"item": item}
