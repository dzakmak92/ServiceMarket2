"""A field sent as null on purpose is cleared; any other null changes nothing.

The Wartung edit form can empty a contract's end date and price per visit,
and the phase editor can remove a phase's date. Both used to drop the empty
value, so the old one stayed. These tests pin which fields the repositories
write, without a database.
"""
import asyncio

from repositories import pm, recurring


def _capture(monkeypatch, module):
    seen = {}

    def build_update(table, payload, where, args):
        seen["payload"] = dict(payload)
        return "update t set x = 1 where id = $1", list(args)

    async def fetchrow(sql, *args):
        return {"id": "row"}

    monkeypatch.setattr(module.pg, "build_update", build_update)
    monkeypatch.setattr(module.pg, "fetchrow", fetchrow)
    return seen


def test_contract_clear_writes_null_only_for_named_fields(monkeypatch):
    seen = _capture(monkeypatch, recurring)

    async def get(pro_id, contract_id):
        return {"id": contract_id, "customer_id": "c1"}

    async def require(pro_id, **kw):
        return None

    monkeypatch.setattr(recurring, "get", get)
    monkeypatch.setattr(recurring.ownership, "require", require)
    monkeypatch.setattr(recurring.ownership, "changed", lambda row, **kw: {})

    asyncio.run(recurring.update("p1", "k1", {"title": "Wartung", "weekday": None},
                                 clear=("ends_on", "price_per_visit")))
    assert seen["payload"] == {"title": "Wartung", "ends_on": None, "price_per_visit": None}


def test_contract_without_clear_keeps_nulls_out(monkeypatch):
    seen = _capture(monkeypatch, recurring)

    async def get(pro_id, contract_id):
        return {"id": contract_id, "customer_id": "c1"}

    async def require(pro_id, **kw):
        return None

    monkeypatch.setattr(recurring, "get", get)
    monkeypatch.setattr(recurring.ownership, "require", require)
    monkeypatch.setattr(recurring.ownership, "changed", lambda row, **kw: {})

    asyncio.run(recurring.update("p1", "k1", {"title": "Wartung", "ends_on": None}))
    assert seen["payload"] == {"title": "Wartung"}


def test_task_due_date_cleared(monkeypatch):
    seen = _capture(monkeypatch, pm)

    async def guard(pro_id, job_id):
        return None

    monkeypatch.setattr(pm, "_guard", guard)
    asyncio.run(pm.update_task("p1", "j1", "t1", {"title": "Malen"}, clear=("due_date",)))
    assert seen["payload"] == {"title": "Malen", "due_date": None}


def test_task_clear_ignores_unknown_fields(monkeypatch):
    seen = _capture(monkeypatch, pm)

    async def guard(pro_id, job_id):
        return None

    monkeypatch.setattr(pm, "_guard", guard)
    asyncio.run(pm.update_task("p1", "j1", "t1", {"title": "Malen"}, clear=("pro_id",)))
    assert seen["payload"] == {"title": "Malen"}
