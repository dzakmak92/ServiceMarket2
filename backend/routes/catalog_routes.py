"""Artikelkataloge: import, discounts and article search (migration 116).

The purchase price is in these answers: they are for the signed-in business
only and no customer page reads them. Its office staff may list and search;
everything that changes a catalogue is the owner's (require_owner_id).
"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from auth import get_current_user
from repositories import catalogs as repo
from repositories.catalogs import CatalogError
from routes._pro import require_owner_id, require_pro_id
from services import catalog_rows

router = APIRouter(prefix="/catalogs", tags=["catalogs"])


def _refuse(e: CatalogError) -> JSONResponse:
    return JSONResponse({"detail": e.message, "code": e.code, **e.extra}, status_code=e.status)


class CatalogIn(BaseModel):
    supplier: str = Field(min_length=1, max_length=120)
    markup_pct: Optional[float] = Field(default=None, ge=0, le=500)

    @field_validator("supplier")
    @classmethod
    def _named(cls, v: str) -> str:
        v = catalog_rows.text(v, 120)
        if not v:
            raise ValueError("supplier")
        return v


class CatalogPatch(BaseModel):
    supplier: Optional[str] = Field(default=None, min_length=1, max_length=120)
    markup_pct: Optional[float] = Field(default=None, ge=0, le=500)

    @field_validator("supplier")
    @classmethod
    def _named(cls, v: Optional[str]) -> Optional[str]:
        return CatalogIn._named(v) if v is not None else None


class OwnDiscount(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    own_pct: Optional[float] = Field(default=None, ge=0, lt=100)


class DiscountsIn(BaseModel):
    items: list[OwnDiscount] = Field(max_length=catalog_rows.MAX_DISCOUNTS)


class FileIn(BaseModel):
    name: str = Field(max_length=200)
    size: int = Field(ge=0)


class ImportIn(BaseModel):
    mode: Literal["replace", "update"]
    fingerprint: str = Field(min_length=8, max_length=100)
    files: list[FileIn] = Field(default_factory=list, max_length=40)
    total_batches: int = Field(ge=0, le=5000)
    articles: int = Field(ge=0)
    price_date: Optional[date] = None
    currency: Optional[str] = Field(default=None, max_length=3)
    # What the reader left out, counted by reason; shown again with the import.
    report: dict[str, int] = Field(default_factory=dict, max_length=60)
    restart: bool = False

    @field_validator("report")
    @classmethod
    def _keys(cls, v: dict) -> dict:
        if any(len(k) > 40 for k in v):
            raise ValueError("report")
        return v


class BatchIn(BaseModel):
    seq: int = Field(ge=0)
    articles: list[dict] = Field(max_length=catalog_rows.MAX_BATCH)
    renames: list[tuple[str, str]] = Field(default_factory=list, max_length=catalog_rows.MAX_BATCH)

    @field_validator("renames")
    @classmethod
    def _numbers(cls, v: list) -> list:
        if any(not 1 <= len(s.strip()) <= 40 or s != s.strip() for pair in v for s in pair):
            raise ValueError("renames")
        return v


class FileDiscount(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    label: Optional[str] = Field(default=None, max_length=120)
    factor: Optional[float] = Field(default=None, gt=0, le=catalog_rows.MAX_FACTOR)


class FinishIn(BaseModel):
    discounts: list[FileDiscount] = Field(default_factory=list, max_length=catalog_rows.MAX_DISCOUNTS)


@router.get("")
async def list_catalogs(user: dict = Depends(get_current_user)):
    return await repo.list_catalogs(await require_pro_id(user))


@router.get("/search")
async def search(q: str = Query(max_length=200), catalog_id: Optional[UUID] = None,
                 limit: int = Query(default=30, ge=1, le=50), user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return {"articles": await repo.search(pro_id, q, catalog_id=str(catalog_id) if catalog_id else None,
                                          limit=limit)}


@router.post("", status_code=201)
async def create_catalog(body: CatalogIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.create_catalog(await require_owner_id(user), body.supplier, body.markup_pct)
    except CatalogError as e:
        return _refuse(e)


@router.patch("/{catalog_id}")
async def update_catalog(catalog_id: UUID, body: CatalogPatch, user: dict = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if data.get("supplier", "") is None:
        data.pop("supplier")
    out = await repo.update_catalog(await require_owner_id(user), str(catalog_id), data)
    if not out:
        raise HTTPException(404, "Katalog nicht gefunden")
    return out


@router.delete("/{catalog_id}")
async def delete_catalog(catalog_id: UUID, user: dict = Depends(get_current_user)):
    if not await repo.delete_catalog(await require_owner_id(user), str(catalog_id)):
        raise HTTPException(404, "Katalog nicht gefunden")
    return {"ok": True}


@router.get("/{catalog_id}/discounts")
async def list_discounts(catalog_id: UUID, user: dict = Depends(get_current_user)):
    pro_id = await require_owner_id(user)
    if not await repo.get_catalog(pro_id, str(catalog_id)):
        raise HTTPException(404, "Katalog nicht gefunden")
    return {"discounts": await repo.list_discounts(pro_id, str(catalog_id))}


@router.put("/{catalog_id}/discounts")
async def set_discounts(catalog_id: UUID, body: DiscountsIn, user: dict = Depends(get_current_user)):
    pro_id = await require_owner_id(user)
    # One row per group: the last one named wins.
    items = {i.code: i.model_dump() for i in body.items}
    try:
        await repo.set_discounts(pro_id, str(catalog_id), list(items.values()))
    except CatalogError as e:
        return _refuse(e)
    return {"discounts": await repo.list_discounts(pro_id, str(catalog_id))}


@router.post("/{catalog_id}/imports", status_code=201)
async def start_import(catalog_id: UUID, body: ImportIn, user: dict = Depends(get_current_user)):
    pro_id = await require_owner_id(user)
    if body.currency and body.currency.upper() != "EUR":
        raise HTTPException(422, "Nur Kataloge in Euro können importiert werden.")
    try:
        return await repo.start_import(
            pro_id, str(catalog_id), mode=body.mode, fingerprint=body.fingerprint,
            files=[f.model_dump() for f in body.files], total_batches=body.total_batches,
            articles=body.articles, price_date=body.price_date, report=body.report, restart=body.restart)
    except CatalogError as e:
        return _refuse(e)


@router.post("/{catalog_id}/imports/{import_id}/batches")
async def add_batch(catalog_id: UUID, import_id: UUID, body: BatchIn, user: dict = Depends(get_current_user)):
    try:
        return await repo.add_batch(await require_owner_id(user), str(catalog_id), str(import_id),
                                    body.seq, body.articles, body.renames)
    except CatalogError as e:
        return _refuse(e)


@router.post("/{catalog_id}/imports/{import_id}/finish")
async def finish_import(catalog_id: UUID, import_id: UUID, body: FinishIn,
                        user: dict = Depends(get_current_user)):
    items = {d.code: d.model_dump() for d in body.discounts}
    try:
        return await repo.finish_import(await require_owner_id(user), str(catalog_id), str(import_id),
                                        list(items.values()))
    except CatalogError as e:
        return _refuse(e)


@router.delete("/{catalog_id}/imports/{import_id}")
async def abort_import(catalog_id: UUID, import_id: UUID, user: dict = Depends(get_current_user)):
    try:
        return {"ok": await repo.abort_import(await require_owner_id(user), str(catalog_id), str(import_id))}
    except CatalogError as e:
        return _refuse(e)
