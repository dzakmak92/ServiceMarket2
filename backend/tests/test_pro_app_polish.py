"""Small fixes from the pro-app pass, checked without a server.

    python -m pytest -q backend/tests/test_pro_app_polish.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services import estimator, invoice_pdf, mailer, quote_pdf  # noqa: E402
from routes import auth_routes  # noqa: E402


def test_greeting_never_leaves_a_dangling_comma():
    assert mailer.greeting("Anna") == "Hallo Anna,"
    assert mailer.greeting("") == "Guten Tag,"
    assert mailer.greeting(None) == "Guten Tag,"
    assert mailer.greeting("   ") == "Guten Tag,"


def test_legacy_pcs_unit_prints_in_german():
    for mod in (invoice_pdf, quote_pdf):
        assert mod._unit("pcs") == "Stk"
        assert mod._unit("PCS") == "Stk"
        assert mod._unit("m2") == "m2"
        assert mod._unit(None) == ""


def test_new_trades_are_offered_and_priced():
    for trade in ("boden", "fenster", "dach", "heizung"):
        assert trade in estimator.OFFERED_TRADES
        assert estimator.TRADE_LABELS[trade]
        jobs = estimator.jobs(trade=trade)
        assert jobs, trade
        for j in jobs:
            low, high = estimator.estimate(j["key"], {}, country="AT", rates={},
                                           calibration=None)["total_net"]
            assert 0 < low <= high


def test_onboarding_accepts_the_new_trades_and_sonstiges():
    for cat in ("flooring", "windows", "roofing", "hvac", "other"):
        assert cat in auth_routes.ONBOARDING_TRADES
