"""Which Prospector demos are kept from the 60-day purge (services/prospect_sales)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_demo_exemption_names_the_registry_only_once_it_exists(monkeypatch):
    """Code deployed before migration 103 must not query customer_sites."""
    from services import prospect_sales as ps
    monkeypatch.setattr(ps, "_sites", False)
    assert "customer_sites" not in ps.demo_kept_sql("dm") and "customer_sites" not in ps.demo_live_sql("dm")
    assert "dm.prospect_id" in ps.demo_kept_sql("dm")
    monkeypatch.setattr(ps, "_sites", True)
    assert "customer_sites ks where ks.prospect_id = dm.prospect_id" in ps.demo_kept_sql("dm")
    assert ps.demo_live_sql("d").startswith("(d.delete_after >= current_date or (")
    assert ps.demo_kept({"has_site": True}) and not ps.demo_kept({"status": "demo"})


def test_the_purge_names_the_registry_from_its_own_answer(monkeypatch):
    """The nightly purge passes what it asked the database itself, whatever
    the cached read-path flag says."""
    from services import prospect_sales as ps
    monkeypatch.setattr(ps, "_sites", False)
    assert "customer_sites" in ps.demo_kept_sql("dm", sites=True)
    monkeypatch.setattr(ps, "_sites", True)
    assert "customer_sites" not in ps.demo_kept_sql("dm", sites=False)


def test_the_purge_stops_when_the_registry_check_fails(monkeypatch):
    """A failing to_regclass question must not turn into a purge without
    the registry's exemption: the job fails and deletes nothing."""
    import asyncio

    import pytest

    from db import pg
    from services import cron_jobs, prospect_sales as ps

    monkeypatch.setattr(ps, "_sites", False)
    asked: list[str] = []

    async def fetchval(sql, *args):
        asked.append(sql)
        if "customer_sites" in sql:
            raise ConnectionError("connection dropped")
        return True

    monkeypatch.setattr(pg, "fetchval", fetchval)
    with pytest.raises(ConnectionError):
        asyncio.run(cron_jobs._prospect_purge(10.0))
    assert not any("delete" in q for q in asked)


def test_why_a_demo_is_kept():
    from services import prospect_sales as ps
    assert ps.demo_kept_reason({"user_id": "u", "has_site": True}) == "account"
    assert ps.demo_kept_reason({"status": "customer"}) == "customer"
    assert ps.demo_kept_reason({"status": "demo", "has_site": True}) == "site"
    assert ps.demo_kept_reason({"status": "demo"}) is None


def test_csv_file_names_are_ascii():
    """Header values travel as Latin-1: a site named Kovač or Yılmaz must
    still download (routes/customer_site_routes.month_csv)."""
    from routes.customer_site_routes import _file_slug
    assert _file_slug("Kovač Installationen") == "Kovac-Installationen"
    assert _file_slug("Yılmaz Bau").isascii()
    assert _file_slug("müller.at") == "muller.at"
    assert _file_slug("ıııı") == "site"
    for name in ("Kovač Installationen", "Yılmaz Bau", "Ελληνικά"):
        _file_slug(name).encode("latin-1")


def test_a_customer_kept_after_an_objection_keeps_its_demo():
    """The block sets the stage to do_not_contact; the stage kept for the
    owner (migration 105) keeps the demo exempt, in Python and in SQL."""
    from services import prospect_sales as ps
    assert ps.demo_kept_reason({"status": "do_not_contact", "objection_kept_stage": "customer"}) == "customer"
    assert ps.demo_kept_reason({"status": "do_not_contact", "objection_kept_stage": "contacted"}) is None
    assert "objection_kept_stage' = 'customer'" in ps.demo_kept_sql("dm")
