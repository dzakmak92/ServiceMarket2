"""Wave C, Sanitär: the positions the market figures include, and the three
operation fields the family needed (`qty_from`, `rate_trade`, `weekday_rate`).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator as E  # noqa: E402

SAN = [j["key"] for j in E.catalogue()["jobs"] if j["key"].startswith("sanitaer.")]


def keys(est):
    return [ln["rate_key"].rsplit(".", 1)[-1] for ln in est["lines"]]


def line(est, suffix):
    return next(ln for ln in est["lines"] if ln["rate_key"].endswith("." + suffix))


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("job", SAN)
def test_every_sanitaer_job_lands_in_its_sourced_band(job, country):
    bc = E.band_check(job, country)
    # Wave E P08-data-sanitaer: a job only one country's pages price has no
    # band (and is not offered) in the other.
    if bc is None and job not in {j["key"] for j in E.jobs(country=country)}:
        pytest.skip(f"{job} has no {country} band")
    # Sanitär audit: offered without a range where no page prices it.
    if bc is None and country in (E.get_job(job).get("offer_without_band") or []):
        pytest.skip(f"{job} is offered without a {country} band")
    assert bc and bc["ok"], bc


# ── qty_from: an operation's own quantity ───────────────────────────────

def test_camera_survey_is_priced_per_metre_and_the_default_does_not_move():
    job = "sanitaer.kamerabefahrung"
    base = E.estimate(job, {}, country="AT")
    assert line(base, "befahrung")["qty"] == 15
    longer = E.estimate(job, {"laenge": 40}, country="AT")
    assert line(longer, "befahrung")["qty"] == 40
    assert longer["lines_net"] > base["lines_net"] + 100
    # 197.68 before Wave C: the old hours spread over the default 15 m.
    assert abs(base["lines_net"] - 197.68) < 0.5
    assert "laenge" in longer["answers_applied"]


def test_bathroom_refit_scales_with_the_room_and_plumbs_once():
    job = "sanitaer.bad_komplett"
    small = E.estimate(job, {"groesse": 4}, country="AT")
    big = E.estimate(job, {"groesse": 10}, country="AT")
    assert big["lines_net"] > small["lines_net"] * 1.4
    for est in (small, big):
        assert line(est, "rohinstallation")["qty"] == 1
        assert line(est, "montage")["qty"] == 1
    assert line(big, "fliesen")["qty"] == 10


def test_riser_counts_its_slab_crossings_and_tests_once():
    job = "sanitaer.steigleitung"
    a = E.estimate(job, {"qty": 20}, country="AT")
    b = E.estimate(job, {"qty": 20, "deckendurchfuehrungen": 5}, country="AT")
    assert line(a, "druckprobe")["qty"] == 1 and line(a, "abschottung")["qty"] == 2
    assert line(b, "abschottung")["qty"] == 5 and b["lines_net"] > a["lines_net"]


def test_a_quantity_question_reads_as_priced_on_the_card():
    """One card marker for every family (Wave C merge): the export writes
    `scales` on a number that sizes a line, and the card reads it as a
    priced question ("scope"), as for elektrik and Fliesen/Boden."""
    from services import catalogue_ui as U
    s = E.survey("sanitaer.waschmaschinenanschluss", country="AT")
    q = next(q for q in s["form"] if q["key"] == "entfernung")
    assert q["scales"] and "prices_qty" not in q
    assert U.decorate_question(q)["price_effect"] == "scope"


# ── rate_trade: tiling in a plumbing job at the tiler's rate ────────────

def test_tiling_lines_use_the_tilers_rate():
    rates = E.catalogue()["hourly_rates"]["AT"]
    fl = sum(rates["fliesen"]) / 2
    for job, op in (("sanitaer.badewanne_tausch", "beiarbeiten"),
                    ("sanitaer.wanne_zu_dusche", "fliesen"),
                    ("sanitaer.bad_komplett", "fliesen")):
        ln = line(E.estimate(job, {}, country="AT"), op)
        hours = next(o for o in E.get_job(job)["operations"] if o["key"] == op)["hours_per_unit"]
        expect = sum(hours) / 2 * ln["uplift"] * fl
        assert abs(ln["unit_price"] - expect) < 0.05 * expect + 0.05, (job, ln, expect)


def test_saying_no_to_the_tiles_removes_the_line_and_says_so():
    a = E.estimate("sanitaer.badewanne_tausch", {"fliesen": False}, country="AT")
    assert "beiarbeiten" not in keys(a)
    assert "fliesen_anschluss" in [n["key"] for n in a["notes"]]
    b = E.estimate("sanitaer.wanne_zu_dusche", {"fliesen_folgegewerk": True}, country="AT")
    assert "fliesen" not in keys(b)
    assert "fliesen_folgt" in [n["key"] for n in b["notes"]]


# ── weekday_rate: the Rohrbruch at night ────────────────────────────────

def test_rohrbruch_at_night_makes_safe_and_repairs_at_the_weekday_rate():
    job = "sanitaer.rohrbruch"
    day = E.estimate(job, {"zeit": "regulaer"}, country="AT")
    night = E.estimate(job, {"zeit": "nacht_sonntag"}, country="AT")
    assert night["notdienst_factor"] == 2.1
    assert "absichern" not in keys(day) and "absichern" in keys(night)
    assert line(night, "absichern")["uplift"] >= 2.1
    for op in ("ortung", "oeffnen", "reparatur"):
        assert line(night, op)["unit_price"] == line(day, op)["unit_price"]
    # Wave B, kept: setup at the weekday rate, one Notdienst-Anfahrt line.
    assert night["lines"][0]["line_role"] == E.ROLE_SETUP
    assert night["lines"][0]["uplift"] == 1.0
    assert [ln["unit_price"] for ln in night["lines"]
            if ln.get("line_role") == E.ROLE_NOTDIENST_FEE] == [85.0]
    assert "reparatur_werktag" in [n["key"] for n in night["notes"]]
    assert night["total_net"][0] <= night["lines_net"] <= night["total_net"][1]


def test_a_visible_leak_is_not_located_or_opened():
    est = E.estimate("sanitaer.rohrbruch", {"ort": "sichtbar"}, country="AT")
    assert "ortung" not in keys(est) and "oeffnen" not in keys(est)
    assert "oeffnung_ohne_schliessen" not in [n["key"] for n in est["notes"]]
    wall = E.estimate("sanitaer.rohrbruch", {"ort": "wand"}, country="AT")
    # Sanitär audit: the opening is priced, closing the wall is not.
    assert "oeffnung_ohne_schliessen" in [n["key"] for n in wall["notes"]]


def test_water_still_on_prints_its_own_note():
    est = E.estimate("sanitaer.rohrbruch", {"wasser_ab": False}, country="AT")
    notes = [n["key"] for n in est["notes"]]
    assert "wasser_nicht_abgestellt" in notes and "kein_absperrventil" not in notes


# ── the product line and who supplies it ────────────────────────────────

@pytest.mark.parametrize("job,op", [("sanitaer.wc_tauschen", "keramik"),
                                    ("sanitaer.waschtisch", "waschtisch"),
                                    ("sanitaer.armatur", "armatur"),
                                    ("sanitaer.duschkabine", "kabine")])
def test_the_customer_can_supply_the_product(job, op):
    ours = E.estimate(job, {}, country="AT")
    theirs = E.estimate(job, {"liefert": "kunde"}, country="AT")
    assert op in keys(ours) and op not in keys(theirs)
    assert theirs["lines_net"] < ours["lines_net"]
    assert "produkt_bauseits" in [n["key"] for n in theirs["notes"]]


def test_boiler_size_is_a_device_class():
    job = "sanitaer.boiler"
    small, mid, big = (E.estimate(job, {"liter": v}, country="AT")["lines_net"]
                       for v in ("bis_30", "80_120", "150_200"))
    assert small < mid < big
