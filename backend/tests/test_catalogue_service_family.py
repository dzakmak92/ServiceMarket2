"""Wave C: Reinigung, Umzug, Polster, Schlüssel re-coefficiented (svc-06..svc-17).

Checked through `services.estimator`, the code the API runs, at the size the
app opens with and with every question at its default.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

FAMILY = sorted(j["key"] for j in E.jobs(include_hidden=True)
                if j["key"].startswith(("reinigung.", "umzug.", "polster.", "schluessel.")))


def _lines(r, text):
    return [ln for ln in r["lines"] if text in ln["description"]]


@pytest.mark.parametrize("job_key", FAMILY)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_family_job_lands_in_its_band(job_key, country):
    b = E.band_check(job_key, country)
    # Wave E P14-data-service: a job with no source for a country has no band
    # there and is not offered there (service_gold.py).
    if b is None:
        pytest.skip(f"{job_key} has no {country} band")
    assert b["ok"], b


@pytest.mark.parametrize("job_key", FAMILY)
def test_family_job_names_its_sources(job_key):
    # svc-15: no band in this family carried a source.
    job = E.get_job(job_key)
    # Wave E P14-data-service: the hidden backlog jobs have no band to back.
    if job.get("hidden") and not (job["market_band_at"] or job["market_band_de"]):
        pytest.skip(f"{job_key} is hidden and has no band")
    # Service audit: no public page prices a holiday flat by the change-over,
    # so the job says "low" and shows no range.
    if job_key == "reinigung.ferienwohnung":
        assert not (job["market_band_at"] or job["market_band_de"])
        assert job["confidence"] == "low"
        return
    assert job["sources"], job_key


def test_move_does_not_pack_unless_asked():
    base = E.estimate("umzug.wohnung", {"volumen": 40}, country="AT")
    assert not _lines(base, "Einpacken")
    packed = E.estimate("umzug.wohnung", {"volumen": 40, "einpacken": "firma"}, country="AT")
    assert _lines(packed, "Einpacken")
    assert packed["lines_net"] > base["lines_net"]
    assert "einpacken" in packed["answers_applied"]


def test_halteverbot_is_a_fee_per_address():
    at = E.estimate("umzug.wohnung", {"halteverbot": "beide"}, country="AT")
    fees = _lines(at, "Halteverbotszone")
    assert [ln["unit_price"] for ln in fees] == [52.08, 52.08]
    de = E.estimate("umzug.wohnung", {"halteverbot": "eine"}, country="DE")
    assert [ln["unit_price"] for ln in _lines(de, "Halteverbotszone")] == [90.0]
    keys = {n["key"] for n in de["notes"]}
    assert "halteverbot_enthalten" in keys and "halteverbot" not in keys
    plain = E.estimate("umzug.wohnung", {}, country="DE")
    assert "halteverbot" in {n["key"] for n in plain["notes"]}


def test_floors_and_weekend_cost_more_and_lift_note_follows():
    base = E.estimate("umzug.wohnung", {}, country="AT")
    assert "kein_lift" not in {n["key"] for n in base["notes"]}
    up = E.estimate("umzug.wohnung", {"stockwerk_auszug": "3_4"}, country="AT")
    assert up["lines_net"] > base["lines_net"]
    assert "kein_lift" in {n["key"] for n in up["notes"]}
    sat = E.estimate("umzug.wohnung", {"umzugstag": "samstag"}, country="AT")
    sun = E.estimate("umzug.wohnung", {"umzugstag": "sonntag"}, country="AT")
    assert base["lines_net"] < sat["lines_net"] < sun["lines_net"]


def test_drilled_lock_adds_a_cylinder():
    base = E.estimate("schluessel.tueroeffnung", {}, country="AT")
    drilled = E.estimate("schluessel.tueroeffnung", {"beschaedigung": False}, country="AT")
    assert not _lines(base, "Schließzylinder")
    assert _lines(drilled, "Schließzylinder")
    assert drilled["lines_net"] > base["lines_net"]


def test_locksmith_has_its_own_rate_class():
    job = E.get_job("schluessel.tueroeffnung")
    assert E.rate_trade(job) == "schluessel"
    assert E.setup_rate_key(job) == "schluessel.stundensatz"
    # The figures are montage's, so no price moved then (117.27). Wave E P05
    # (service-14) fitted the AT hours to AK Wien Ø 133.22 / 1.2 = 111.
    assert E.estimate("schluessel.tueroeffnung", {}, country="AT")["lines_net"] == 111.18


def test_upholstery_is_priced_per_seat():
    # A 3-seater used to come out at 43 EUR by the m².
    r = E.estimate("reinigung.polstermoebel", {"anzahl": 3}, country="DE")
    assert 90 <= r["lines_net_before_minimum"] <= 240


def test_clearance_skips_counted_by_volume():
    r = E.estimate("umzug.entruempelung", {"qty": 30}, country="DE")
    skip = [ln for ln in r["lines"] if ln.get("line_role") == E.ROLE_CONTAINER]
    assert len(skip) == 1 and skip[0]["qty"] == 3
    assert r["container"] == "Mehrere Mulden oder Abrollcontainer"
    assert r["container_fee"]["count"] == 3
    small = E.estimate("umzug.entruempelung", {"qty": 8}, country="DE")
    assert [ln["qty"] for ln in small["lines"]
            if ln.get("line_role") == E.ROLE_CONTAINER] == [1]


def test_window_muntins_about_thirty_percent():
    job = E.get_job("reinigung.fenster")
    art = next(q for q in job["guided_form"] if q["key"] == "art")
    assert art["uplift"]["sprossen"] == [0.25, 0.35]
    assert art["uplift"]["dachfenster"] == [0.8, 1.5]


def test_building_clean_carts_no_rubble():
    r = E.estimate("reinigung.bauendreinigung", {}, country="AT")
    assert r["debris_kg"] == [0, 0]


def test_default_answer_may_not_add_an_operation():
    """One `adds` rule for every family (Wave C merge): the default answer
    adds nothing and the operation must exist; it need not be `optional`
    (garten's are not), since an operation an answer adds is off until then."""
    from schema import JobType, Operation, Question, validate_questions
    job = JobType(key="x.y", trade="reinigung", label_de="x", unit="m2",
                  operations=[Operation("a", "A", "m2", (0.1, 0.2)),
                              Operation("b", "B", "m2", (0.1, 0.2), optional=True)],
                  setup_hours=(0, 0), typical_size=(1, 2),
                  guided_form=[Question("q", "Q", "bool", default=True,
                                        adds={"True": ["b"], "False": ["c"]})])
    with pytest.raises(AssertionError) as e:
        validate_questions([job])
    assert "default answer adds" in str(e.value)
    assert "names 'c', which the job has not got" in str(e.value)
    job.guided_form[0].adds = {"False": ["a"]}
    validate_questions([job])
