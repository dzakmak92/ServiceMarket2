"""Artikelkataloge (migration 116): catalogues, imports, search.

Every statement names pro_id. Imports are set-based: one batch is one
statement per step over jsonb_to_recordset, never a statement per article.
"""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Optional

from db import pg
from services import catalog_rows as rows_svc


class CatalogError(Exception):
    """A refusal with a code the screen has a sentence for."""

    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra


def _json(value, default):
    if value is None:
        return default
    return json.loads(value) if isinstance(value, str) else value


def _import(row: Optional[dict]) -> Optional[dict]:
    if not row:
        return None
    out = {k: row[k] for k in (
        "id", "catalog_id", "mode", "status", "fingerprint", "price_date", "total_batches", "next_seq",
        "added", "changed", "removed", "not_found", "started_at", "finished_at")}
    out["id"], out["catalog_id"] = str(out["id"]), str(out["catalog_id"])
    out["files"] = _json(row["files"], [])
    out["report"] = _json(row["report"], {})
    return out


def _catalog(row: dict) -> dict:
    return {
        "id": str(row["id"]), "supplier": row["supplier"],
        "markup_pct": float(row["markup_pct"]) if row["markup_pct"] is not None else None,
        "price_date": row["price_date"], "article_count": row["article_count"],
        "imported_at": row["imported_at"], "created_at": row["created_at"],
    }


# ── catalogues ─────────────────────────────────────────────────────────
async def list_catalogs(pro_id: str) -> dict:
    cats = [_catalog(r) for r in await pg.fetch(
        "select * from article_catalogs where pro_id = $1 order by lower(supplier), created_at", pro_id)]
    # The unfinished import of each catalogue, and otherwise its latest one.
    latest = await pg.fetch(
        """select distinct on (catalog_id) * from catalog_imports
            where pro_id = $1 and status <> 'aborted'
            order by catalog_id, (status = 'running') desc, started_at desc""", pro_id)
    by_cat = {str(r["catalog_id"]): _import(r) for r in latest}
    for c in cats:
        imp = by_cat.get(c["id"])
        c["running"] = imp if imp and imp["status"] == "running" else None
        c["last_import"] = imp if imp and imp["status"] == "done" else None
    return {"catalogs": cats,
            "used": sum(c["article_count"] for c in cats),
            "limits": {"articles": rows_svc.MAX_ARTICLES, "catalogs": rows_svc.MAX_CATALOGS,
                       "batch": rows_svc.MAX_BATCH, "long_text": rows_svc.MAX_LONG_TEXT}}


async def get_catalog(pro_id: str, catalog_id: str) -> Optional[dict]:
    row = await pg.fetchrow("select * from article_catalogs where id = $1 and pro_id = $2",
                            catalog_id, pro_id)
    return _catalog(row) if row else None


async def create_catalog(pro_id: str, supplier: str, markup_pct: Optional[float]) -> dict:
    async with pg.transaction() as con:
        # Two requests at once must not both see the last free place.
        await con.execute("select 1 from pro_profiles where id = $1 for update", pro_id)
        n = await con.fetchval("select count(*) from article_catalogs where pro_id = $1", pro_id)
        if n >= rows_svc.MAX_CATALOGS:
            raise CatalogError(409, "too_many_catalogs",
                               f"Mehr als {rows_svc.MAX_CATALOGS} Kataloge sind nicht möglich.",
                               limit=rows_svc.MAX_CATALOGS)
        row = await con.fetchrow(
            "insert into article_catalogs (pro_id, supplier, markup_pct) values ($1, $2, $3) returning *",
            pro_id, supplier, markup_pct)
    return _catalog(dict(row))


async def update_catalog(pro_id: str, catalog_id: str, data: dict) -> Optional[dict]:
    if not data:
        return await get_catalog(pro_id, catalog_id)
    sets = ", ".join(f"{k} = ${i}" for i, k in enumerate(data, start=3))
    row = await pg.fetchrow(
        f"update article_catalogs set {sets}, updated_at = now() where id = $1 and pro_id = $2 returning *",
        catalog_id, pro_id, *data.values())
    return _catalog(row) if row else None


async def delete_catalog(pro_id: str, catalog_id: str) -> bool:
    """The catalogue with its articles, discounts and import history."""
    return bool(await pg.fetchval(
        "delete from article_catalogs where id = $1 and pro_id = $2 returning id", catalog_id, pro_id))


# ── discounts ──────────────────────────────────────────────────────────
async def list_discounts(pro_id: str, catalog_id: str) -> list[dict]:
    """Every discount group of the catalogue: those in its files and those
    its articles name, with how many articles each concerns."""
    rows = await pg.fetch(
        """with used as (
             select a.discount_group as code, count(*) as n
               from catalog_articles a
               join article_catalogs c on c.id = a.catalog_id and c.active_gen = a.gen
              where a.catalog_id = $1 and a.pro_id = $2 and a.discount_group is not null
              group by a.discount_group)
           select coalesce(u.code, d.code) as code, d.label, d.file_factor, d.own_pct,
                  coalesce(u.n, 0) as articles
             from used u
             full join (select * from catalog_discounts where catalog_id = $1 and pro_id = $2) d
               on d.code = u.code
            order by 1""", catalog_id, pro_id)
    return [{"code": r["code"], "label": r["label"], "articles": r["articles"],
             "file_pct": round(100 - float(r["file_factor"]) * 100, 2) if r["file_factor"] is not None else None,
             "own_pct": float(r["own_pct"]) if r["own_pct"] is not None else None} for r in rows]


async def set_discounts(pro_id: str, catalog_id: str, items: list[dict]) -> None:
    """The business's own discounts; own_pct None takes the file's again."""
    async with pg.transaction() as con:
        if not await con.fetchval("select id from article_catalogs where id = $1 and pro_id = $2 for update",
                                  catalog_id, pro_id):
            raise CatalogError(404, "not_found", "Katalog nicht gefunden")
        await con.execute(
            """insert into catalog_discounts (catalog_id, pro_id, code, own_pct)
               select $1, $2, x.code, x.own_pct
                 from jsonb_to_recordset($3::jsonb) as x(code text, own_pct numeric)
               on conflict (catalog_id, code) do update set own_pct = excluded.own_pct, updated_at = now()""",
            catalog_id, pro_id, json.dumps(items))
        await con.execute(
            "delete from catalog_discounts where catalog_id = $1 and pro_id = $2 "
            "and own_pct is null and file_factor is null and label is null", catalog_id, pro_id)


# ── imports ────────────────────────────────────────────────────────────
async def _drop_staged(con, imp) -> None:
    """The rows of an unfinished replace import: a generation nobody reads."""
    if imp["mode"] == "replace":
        await con.execute("delete from catalog_articles where catalog_id = $1 and pro_id = $2 and gen = $3",
                          imp["catalog_id"], imp["pro_id"], imp["gen"])


async def start_import(pro_id: str, catalog_id: str, *, mode: str, fingerprint: str, files: list,
                       total_batches: int, articles: int, price_date: Optional[date], report: dict,
                       restart: bool) -> dict:
    """Begin an import, or find the unfinished one of the same files."""
    async with pg.transaction() as con:
        cat = await con.fetchrow(
            "select * from article_catalogs where id = $1 and pro_id = $2 for update", catalog_id, pro_id)
        if not cat:
            raise CatalogError(404, "not_found", "Katalog nicht gefunden")
        cur = await con.fetchrow(
            "select * from catalog_imports where catalog_id = $1 and pro_id = $2 and status = 'running' "
            "for update", catalog_id, pro_id)
        if cur:
            same = (cur["fingerprint"] == fingerprint and cur["mode"] == mode
                    and cur["total_batches"] == total_batches)
            if same and not restart:
                return _import(dict(cur))
            if not restart:
                raise CatalogError(409, "import_running",
                                   "Ein anderer Import dieses Katalogs ist noch nicht fertig.",
                                   next_seq=cur["next_seq"], total_batches=cur["total_batches"])
            await _drop_staged(con, cur)
            await con.execute("update catalog_imports set status = 'aborted', finished_at = now() "
                              "where id = $1", cur["id"])
        others = await _others(con, pro_id, catalog_id)
        start = 0 if mode == "replace" else cat["article_count"]
        # For an update the number of new articles is only known at the end;
        # the batches count them (add_batch).
        if others + (articles if mode == "replace" else start) > rows_svc.MAX_ARTICLES:
            raise _too_many(others)
        gen = cat["last_gen"] + 1 if mode == "replace" else cat["active_gen"]
        if mode == "replace":
            await con.execute("update article_catalogs set last_gen = $3 where id = $1 and pro_id = $2",
                              catalog_id, pro_id, gen)
        row = await con.fetchrow(
            """insert into catalog_imports (catalog_id, pro_id, mode, gen, fingerprint, files, price_date,
                                            total_batches, row_count, report)
               values ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9, $10::jsonb) returning *""",
            catalog_id, pro_id, mode, gen, fingerprint, json.dumps(files), price_date,
            total_batches, start, json.dumps(report))
        return _import(dict(row))


async def _others(con, pro_id: str, catalog_id: str) -> int:
    """Articles in the business's other catalogues, unfinished imports included."""
    return int(await con.fetchval(
        """select coalesce(sum(greatest(c.article_count, coalesce(i.row_count, 0))), 0)
             from article_catalogs c
             left join catalog_imports i on i.catalog_id = c.id and i.status = 'running'
            where c.pro_id = $1 and c.id <> $2""", pro_id, catalog_id))


def _too_many(others: int) -> CatalogError:
    top = f"{rows_svc.MAX_ARTICLES:,}".replace(",", ".")
    return CatalogError(413, "too_many_articles",
                        f"Mehr als {top} Artikel je Betrieb sind nicht möglich.",
                        limit=rows_svc.MAX_ARTICLES, other_catalogs=others)


async def _lock_import(con, pro_id: str, catalog_id: str, import_id: str):
    row = await con.fetchrow(
        "select * from catalog_imports where id = $1 and catalog_id = $2 and pro_id = $3 for update",
        import_id, catalog_id, pro_id)
    if not row:
        raise CatalogError(404, "not_found", "Import nicht gefunden")
    return row


_COLS = ("x(op text, no text, n text, lt text, ean text, mc text, mk text, gn text, un text, dg text, "
         "pu integer, lp numeric, np numeric, f numeric, rq boolean, pm integer)")


def _search(p: str, no: str) -> str:
    """The searched words of an article. The number is in it twice: as printed
    and without blanks and hyphens, because people type it either way."""
    return (f"lower(concat_ws(' ', {no}, regexp_replace({no}, '[^[:alnum:]]', '', 'g'), {p}ean, {p}name, "
            f"{p}match_code, {p}maker_no, {p}group_name))")


_UPDATE = f"""
update catalog_articles t
   set name = m.name, long_text = m.long_text, ean = m.ean, match_code = m.match_code,
       maker_no = m.maker_no, group_name = m.group_name, unit = m.unit, price_unit = m.price_unit,
       discount_group = m.discount_group, list_price = m.list_price, net_price = m.net_price,
       factor = m.factor, on_request = m.on_request, search = {_search('m.', 'm.article_no')}
  from (
    select a.id, a.article_no,
           coalesce(x.n, a.name) as name,
           case when x.op = 'u' then x.lt else coalesce(x.lt, a.long_text) end as long_text,
           case when x.op = 'u' then x.ean else coalesce(x.ean, a.ean) end as ean,
           case when x.op = 'u' then x.mc else coalesce(x.mc, a.match_code) end as match_code,
           case when x.op = 'u' then x.mk else coalesce(x.mk, a.maker_no) end as maker_no,
           case when x.op = 'u' then x.gn else coalesce(x.gn, a.group_name) end as group_name,
           coalesce(x.un, a.unit) as unit,
           coalesce(x.pu, a.price_unit) as price_unit,
           case when x.op = 'u' then x.dg else coalesce(x.dg, a.discount_group) end as discount_group,
           case when x.pm = 1 then x.lp else a.list_price end as list_price,
           case when x.pm in (1, 2) then x.np else a.net_price end as net_price,
           case when x.pm in (1, 2) then x.f else a.factor end as factor,
           case when x.pm in (1, 2) then x.rq else a.on_request end as on_request
      from jsonb_to_recordset($4::jsonb) as {_COLS}
      join catalog_articles a on a.catalog_id = $1 and a.gen = $3 and a.article_no = x.no
     where a.pro_id = $2 and x.op <> 'd') m
 where t.id = m.id
returning t.article_no"""

_INSERT = f"""
insert into catalog_articles (catalog_id, pro_id, gen, article_no, name, long_text, ean, match_code, maker_no,
                              group_name, unit, price_unit, discount_group, list_price, net_price, factor,
                              on_request, search)
select $1, $2, $3, m.article_no, m.name, m.lt, m.ean, m.match_code, m.maker_no, m.group_name,
       coalesce(m.un, 'Stk'), coalesce(m.pu, 1), m.dg, m.lp, m.np, m.f, m.rq, {_search('m.', 'm.article_no')}
  from (select x.no as article_no, x.n as name, x.lt, x.ean, x.mc as match_code, x.mk as maker_no,
               x.gn as group_name, x.un, x.pu, x.dg, x.lp, x.np, x.f, x.rq
          from jsonb_to_recordset($4::jsonb) as {_COLS}
         where x.op in ('u', 'c') and x.n is not null) m
on conflict (catalog_id, gen, article_no) do nothing"""


def _count(status: str) -> int:
    return int(status.rsplit(" ", 1)[1])


async def add_batch(pro_id: str, catalog_id: str, import_id: str, seq: int, raws: list,
                    renames: list) -> dict:
    """Take one batch. Batches come in order; one that was taken already is
    answered the same and changes nothing, so the browser may send again
    whatever it is not sure about."""
    good, refused = rows_svc.clean_rows(raws)
    async with pg.transaction() as con:
        imp = await _lock_import(con, pro_id, catalog_id, import_id)
        if seq < imp["next_seq"]:
            return {**_import(dict(imp)), "repeated": True}
        if imp["status"] != "running":
            raise CatalogError(409, "import_closed", "Dieser Import ist schon beendet.")
        if seq != imp["next_seq"] or seq >= imp["total_batches"]:
            raise CatalogError(409, "wrong_order", "Teile bitte der Reihe nach senden.",
                               next_seq=imp["next_seq"])
        gen, added, changed, removed, missing = imp["gen"], 0, 0, 0, 0
        for old, new in renames:
            done = await con.execute(
                f"""update catalog_articles a set article_no = $5, search = {_search('a.', '$5::text')}
                     where a.catalog_id = $1 and a.pro_id = $2 and a.gen = $3 and a.article_no = $4
                       and not exists (select 1 from catalog_articles b
                                        where b.catalog_id = $1 and b.gen = $3 and b.article_no = $5)""",
                catalog_id, pro_id, gen, old, new)
            changed += _count(done)
            missing += 1 - _count(done)
        gone = [r["no"] for r in good if r["op"] == "d"]
        if gone:
            removed = _count(await con.execute(
                "delete from catalog_articles where catalog_id = $1 and pro_id = $2 and gen = $3 "
                "and article_no = any($4::text[])", catalog_id, pro_id, gen, gone))
            missing += len(gone) - removed
        rest = [r for r in good if r["op"] != "d"]
        if rest:
            known: set = set()
            if imp["row_count"]:
                known = {r["article_no"] for r in await con.fetch(
                    _UPDATE, catalog_id, pro_id, gen, json.dumps(rest))}
            new = [r for r in rest if r["no"] not in known]
            if new:
                added = _count(await con.execute(_INSERT, catalog_id, pro_id, gen, json.dumps(new)))
            changed += len(known)
            missing += len(new) - added
        total = imp["row_count"] + added - removed
        if total > rows_svc.MAX_ARTICLES or (
                added and total + await _others(con, pro_id, catalog_id) > rows_svc.MAX_ARTICLES):
            raise _too_many(0)                 # rolls the batch back
        row = await con.fetchrow(
            """update catalog_imports set next_seq = next_seq + 1, row_count = $2, added = added + $3,
                      changed = changed + $4, removed = removed + $5, not_found = not_found + $6,
                      report = case when $7::int = 0 then report else
                        jsonb_set(report, '{refused}',
                                  to_jsonb(coalesce((report->>'refused')::int, 0) + $7::int)) end
                where id = $1 returning *""",
            imp["id"], total, added, changed, removed, missing, refused)
        if imp["mode"] == "update":
            # An update is in use at once, piece by piece: the count follows.
            await con.execute("update article_catalogs set article_count = $3, updated_at = now() "
                              "where id = $1 and pro_id = $2", catalog_id, pro_id, total)
        return {**_import(dict(row)), "repeated": False}


async def finish_import(pro_id: str, catalog_id: str, import_id: str, discounts: list[dict]) -> dict:
    async with pg.transaction() as con:
        cat = await con.fetchrow(
            "select * from article_catalogs where id = $1 and pro_id = $2 for update", catalog_id, pro_id)
        if not cat:
            raise CatalogError(404, "not_found", "Katalog nicht gefunden")
        imp = await _lock_import(con, pro_id, catalog_id, import_id)
        if imp["status"] == "done":
            return _import(dict(imp))
        if imp["status"] != "running":
            raise CatalogError(409, "import_closed", "Dieser Import ist schon beendet.")
        if imp["next_seq"] != imp["total_batches"]:
            raise CatalogError(409, "incomplete", "Es fehlen noch Teile.", next_seq=imp["next_seq"])
        if imp["mode"] == "replace":
            if not imp["row_count"]:
                raise CatalogError(409, "empty", "In den Dateien ist kein Artikel. Der Katalog bleibt, wie er war.")
            await con.execute("delete from catalog_articles where catalog_id = $1 and pro_id = $2 and gen <> $3",
                              catalog_id, pro_id, imp["gen"])
            # The business's own discounts stay; the file's are those of this file.
            await con.execute("update catalog_discounts set file_factor = null, label = null "
                              "where catalog_id = $1 and pro_id = $2", catalog_id, pro_id)
        if discounts:
            await con.execute(
                """insert into catalog_discounts (catalog_id, pro_id, code, label, file_factor)
                   select $1, $2, x.code, x.label, x.factor
                     from jsonb_to_recordset($3::jsonb) as x(code text, label text, factor numeric)
                   on conflict (catalog_id, code) do update
                      set label = coalesce(excluded.label, catalog_discounts.label),
                          file_factor = excluded.file_factor, updated_at = now()""",
                catalog_id, pro_id, json.dumps(discounts))
        await con.execute("delete from catalog_discounts where catalog_id = $1 and pro_id = $2 "
                          "and own_pct is null and file_factor is null and label is null", catalog_id, pro_id)
        await con.execute(
            "update article_catalogs set active_gen = $3, article_count = $4, imported_at = now(), "
            "price_date = coalesce($5, price_date), updated_at = now() where id = $1 and pro_id = $2",
            catalog_id, pro_id, imp["gen"], imp["row_count"], imp["price_date"])
        row = await con.fetchrow("update catalog_imports set status = 'done', finished_at = now() "
                                 "where id = $1 returning *", imp["id"])
        return _import(dict(row))


async def abort_import(pro_id: str, catalog_id: str, import_id: str) -> bool:
    """Stop an unfinished import. What an update already changed stays."""
    async with pg.transaction() as con:
        imp = await _lock_import(con, pro_id, catalog_id, import_id)
        if imp["status"] != "running":
            return False
        await _drop_staged(con, imp)
        await con.execute("update catalog_imports set status = 'aborted', finished_at = now() where id = $1",
                          imp["id"])
        return True


# ── search ─────────────────────────────────────────────────────────────
_HIT = """select a.id, a.catalog_id, a.article_no, a.name, a.long_text, a.ean, a.unit, a.price_unit,
                 a.list_price, a.net_price, a.factor, a.discount_group, a.on_request,
                 c.supplier, c.markup_pct, c.price_date, d.own_pct, d.file_factor
            from ({inner}) a
            join article_catalogs c on c.id = a.catalog_id
            left join catalog_discounts d on d.catalog_id = a.catalog_id and d.code = a.discount_group
           order by a.article_no, a.id"""
_FROM = """select a.* from catalog_articles a
             join article_catalogs c on c.id = a.catalog_id and c.active_gen = a.gen and c.pro_id = $1
            where a.pro_id = $1 and ($2::uuid is null or a.catalog_id = $2)"""


def like(s: str) -> str:
    return re.sub(r"([\\%_])", r"\\\1", s)


def _hit(r: dict) -> dict:
    out = {"id": r["id"], "catalog_id": str(r["catalog_id"]), "supplier": r["supplier"],
           "article_no": r["article_no"], "name": r["name"], "long_text": r["long_text"], "ean": r["ean"],
           "unit": r["unit"], "price_unit": r["price_unit"], "discount_group": r["discount_group"],
           "list_price": float(r["list_price"]) if r["list_price"] is not None else None,
           "markup_pct": float(r["markup_pct"]) if r["markup_pct"] is not None else None,
           "price_date": r["price_date"]}
    return {**out, **rows_svc.purchase_price(r)}


async def search(pro_id: str, q: str, *, catalog_id: Optional[str] = None, limit: int = 30) -> list[dict]:
    """Articles by EAN, by number (from its beginning), then by words: every
    word must occur somewhere in the article."""
    q = " ".join(str(q or "").lower().split())[:100]
    if len(q) < 2:
        return []
    found: dict = {}

    async def take(where: str, *args) -> None:
        if len(found) < limit:
            inner = f"{_FROM} and {where} order by a.article_no, a.id limit {limit}"
            for r in await pg.fetch(_HIT.format(inner=inner), pro_id, catalog_id, *args):
                if len(found) < limit:
                    found.setdefault(r["id"], r)

    digits = q.replace(" ", "")
    if digits.isdigit() and len(digits) >= 8:
        await take("a.ean = $3", digits)
    await take("lower(a.article_no) like $3", like(q) + "%")
    words = q.split()[:8]
    where = " and ".join(f"a.search like ${i}" for i in range(3, 3 + len(words)))
    await take(where, *[f"%{like(w)}%" for w in words])
    return [_hit(r) for r in found.values()]
