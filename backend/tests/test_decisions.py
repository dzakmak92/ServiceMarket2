"""Customer decisions: when they are allowed and what evidence they leave.

Runs under pytest and as a script.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import decisions as D  # noqa: E402


class _Req:
    def __init__(self, headers=None, host="10.1.2.3"):
        self.headers = headers or {}
        self.client = type("C", (), {"host": host})()


def test_validity_runs_through_the_stated_day():
    d = date(2026, 3, 31)
    assert not D.is_expired(d, today=date(2026, 3, 31))
    assert D.is_expired(d, today=date(2026, 4, 1))
    assert not D.is_expired(None, today=date(2030, 1, 1))


def test_expiry_message_is_german_and_dated():
    m = D.msg_expired(date(2026, 3, 31))
    assert "31.03.2026" in m and "abgelaufen" in m


def test_abnahme_only_on_started_or_finished_work():
    for s in ("lead", "quoted", "accepted", "scheduled", "cancelled", "closed"):
        assert s not in D.ABNAHME_JOB
    for s in ("in_progress", "completed", "invoiced"):
        assert s in D.ABNAHME_JOB


def test_ip_prefers_forwarded_and_drops_garbage():
    assert D.request_ip(_Req({"x-forwarded-for": "203.0.113.7, 10.0.0.1"})) == "203.0.113.7"
    assert D.request_ip(_Req({"x-forwarded-for": "nonsense"})) is None
    assert D.request_ip(_Req({})) == "10.1.2.3"


def test_document_hash_changes_when_the_document_does():
    q = {"quote_number": "AN-1", "version": 1, "gross_total": 1200, "net_total": 1000}
    lines = [{"position": 1, "description": "Montage", "qty": 8, "unit_price": 125}]
    a = D.evidence(_Req(), subject="quote", subject_id="s", job_id="j", decision="accepted",
                   typed_name="  Franz Gruber ", document=D.quote_document(q, lines))
    b = D.evidence(_Req(), subject="quote", subject_id="s", job_id="j", decision="accepted",
                   typed_name="Franz Gruber", document=D.quote_document(q, lines))
    lines2 = [dict(lines[0], qty=9)]
    c = D.evidence(_Req(), subject="quote", subject_id="s", job_id="j", decision="accepted",
                   typed_name="Franz Gruber", document=D.quote_document(q, lines2))
    assert a["document_hash"] == b["document_hash"] != c["document_hash"]
    assert len(a["document_hash"]) == 64
    assert a["typed_name"] == "Franz Gruber"


def test_blank_names_cannot_sign():
    # Whitespace used to satisfy min_length and record a decision by nobody.
    import pydantic
    from routes.pm_pg_routes import CoDecisionIn, PortalAbnahmeIn
    from routes.quote_routes import PortalAcceptIn
    for model in (PortalAcceptIn, CoDecisionIn, PortalAbnahmeIn):
        for blank in ("   ", " \t ", " a "):
            try:
                model(name=blank)
            except pydantic.ValidationError:
                continue
            raise AssertionError(f"{model.__name__} accepted {blank!r}")
        assert model(name="  Franz Gruber ").name == "Franz Gruber"


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("  ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1; print("  FAIL", name, repr(e))
    sys.exit(1 if fails else 0)
