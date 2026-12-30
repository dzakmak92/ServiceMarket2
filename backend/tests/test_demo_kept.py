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
