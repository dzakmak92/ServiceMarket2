"""The trade lock (migration 091): a business sees only the catalogue of its
own trade, chosen once; a change is a request with the Gewerbeschein that an
admin decides.

Pure checks here; the routes against a real database are in
tests/test_trade_lock_db.py.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import estimator, trades  # noqa: E402

MIGRATION = ROOT / "db" / "migrations" / "091_trade_lock.sql"


def test_not_chosen_is_no_catalogue():
    # Before 091 a NULL meant every offered trade: every new business saw
    # every catalogue.
    assert trades.effective(None) == []
    assert trades.effective([]) == []
    assert trades.effective(["elektrik", "maler"]) == ["maler", "elektrik"]


def test_migration_mapping_matches_service():
    """The backfill's SQL mapping is the service's CATEGORY_TO_TRADE plus the
    catalogue keys themselves, and names offered trades only."""
    sql = MIGRATION.read_text()
    block = sql[sql.index("mapping(cat, trade)"):sql.index("derived as")]
    pairs = dict(re.findall(r"\('([a-z_]+)', '([a-z_]+)'\)", block))
    for cat, trade in trades.CATEGORY_TO_TRADE.items():
        if trade in estimator.OFFERED_TRADES:
            assert pairs.get(cat) == trade, cat
    for t in estimator.OFFERED_TRADES:
        assert pairs.get(t) == t, t
    assert set(pairs.values()) <= set(estimator.OFFERED_TRADES)
    assert "folierung" not in pairs.values()


def test_onboarding_words_are_the_settings_words():
    from routes.auth_routes import TRADE_TO_CATEGORY
    for trade, cat in TRADE_TO_CATEGORY.items():
        if trade not in estimator.OFFERED_TRADES:  # "Sonstiges": no calculator
            assert trades.catalogue_trade(cat) is None
            continue
        assert trades.catalogue_trade(cat) == trade
        assert trades.TRADE_CATEGORY[trade] == cat


def test_categories_follow_the_enabled_trades():
    # Keeps the words that name no calculator, drops trades no longer enabled,
    # adds the ones newly enabled.
    got = trades.categories_for(["maler", "elektrik"], ["painting", "tiling", "other"])
    assert got == ["painting", "electrical", "other"]
    assert trades.categories_for([], ["painting", "other"]) == ["other"]
    assert trades.categories_for(["maler"], None) == ["painting"]


def test_profile_may_not_claim_a_foreign_trade():
    trades.check_categories(["painting", "other"], ["maler"])  # fine
    trades.check_categories([], ["maler"])  # removing is fine
    with pytest.raises(HTTPException) as e:
        trades.check_categories(["painting", "electrical"], ["maler"])
    assert e.value.status_code == 403
    assert "Elektr" in e.value.detail


def test_job_allowed():
    maler_job = next(k for k in [j["key"] for j in estimator.jobs(include_hidden=True)] if trades.trade_of(k) == "maler")
    other = next(k for k in [j["key"] for j in estimator.jobs(include_hidden=True)] if trades.trade_of(k) == "elektrik")
    assert trades.job_allowed(maler_job, ["maler"])
    assert not trades.job_allowed(other, ["maler"])
    assert not trades.job_allowed(None, ["maler"])


def test_cross_sell_and_notes_filtered():
    from routes.estimate_routes import _own_trades_only
    jobs = [j["key"] for j in estimator.jobs(include_hidden=True)]
    m = next(k for k in jobs if trades.trade_of(k) == "maler")
    e = next(k for k in jobs if trades.trade_of(k) == "elektrik")
    out = _own_trades_only({
        "cross_sell": [{"job_key": m}, {"job_key": e}],
        "notes": [{"key": "a", "target_job_key": e, "target_label": "x", "target_label_de": "x"},
                  {"key": "b", "target_job_key": m}],
    }, ["maler"])
    assert [c["job_key"] for c in out["cross_sell"]] == [m]
    assert "target_job_key" not in out["notes"][0] and out["notes"][0]["key"] == "a"
    assert out["notes"][1]["target_job_key"] == m
