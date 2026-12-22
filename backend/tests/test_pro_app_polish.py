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
    # Both PDFs print units through services.units.label_de.
    from services.units import label_de
    assert invoice_pdf.label_de is label_de and quote_pdf.label_de is label_de
    assert label_de("pcs") == "Stk"
    assert label_de("PCS") == "Stk"
    assert label_de(None) == ""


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


def test_phone_ordered_job_still_gets_the_quote_amount():
    """A job booked as ordered by phone (PATCH /schedule, order_confirmed) is
    `scheduled` before the customer accepts. Acceptance must still write the
    agreed amount (Abschlag and bill basis read it), and the quote must still
    be reopenable: a date is not work. Needs a running API:

        SM_API_URL=http://127.0.0.1:8124 python -m pytest -q ...
    """
    import datetime as dt
    import pytest
    base = os.environ.get("SM_API_URL")
    if not base:
        pytest.skip("SM_API_URL not set")
    import requests
    s = requests.Session()
    s.post(base + "/api/auth/login",
           json={"email": "demo@servicemarket.at", "password": "Demo1234!"}).raise_for_status()
    job = s.post(base + "/api/jobs", json={"title": "Telefonauftrag", "mode": "simple"}).json()
    try:
        q = s.post(base + "/api/quotes", json={"job_id": job["id"], "lines": [
            {"kind": "labor", "description": "Arbeit", "qty": 2, "unit": "h", "unit_price": 60}]})
        q.raise_for_status()
        qid = q.json()["id"]
        start = dt.datetime(2027, 3, 1, 8, 0, tzinfo=dt.timezone.utc)
        r = s.patch(base + f"/api/jobs/{job['id']}/schedule", json={
            "scheduled_start": start.isoformat(),
            "scheduled_end": (start + dt.timedelta(hours=2)).isoformat(),
            "order_confirmed": True})
        assert r.json()["status"] == "scheduled"
        s.post(base + f"/api/quotes/{qid}/accept").raise_for_status()
        j = s.get(base + f"/api/jobs/{job['id']}").json()
        assert j["status"] == "scheduled"
        assert float(j["contract_amount"]) > 0
        assert s.post(base + f"/api/quotes/{qid}/reopen").status_code == 200
        assert s.get(base + f"/api/jobs/{job['id']}").json()["status"] == "quoted"
    finally:
        s.delete(base + f"/api/jobs/{job['id']}")
