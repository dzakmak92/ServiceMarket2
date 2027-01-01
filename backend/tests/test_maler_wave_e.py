"""Catalogue Wave E P06, Maler & Gerüst: the scaffold in the façade price,
paint systems, counts on the whole flat, Holzschutz versions and four new
jobs. Each test names the finding it holds in place. Shipped JSON, no DB.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator as E  # noqa: E402

SCAFFOLD = {"Gerüst An- und Abtransport", "Fassadengerüst aufbauen",
            "Gerüstmiete 4 Wochen", "Fassadengerüst abbauen"}


def _lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def _notes(r):
    return {n["key"] for n in r["notes"]}


def _net(key, answers, country):
    return E.estimate(key, answers, country=country)["lines_net_before_minimum"]


# ── maler-01, dach_fassade-02: the scaffold is priced ───────────────────

@pytest.mark.parametrize("country", ["AT", "DE"])
def test_facade_prices_the_scaffold_it_needs(country):
    qty = 190
    with_ = _net("maler.fassade", {"qty": qty, "geruest": "noetig"}, country)
    without = _net("maler.fassade", {"qty": qty, "geruest": "bauseits"}, country)
    per_m2 = (with_ - without) / qty
    # meister-job.de: Fassadengerüst 5-9 EUR/m² incl. four weeks; the
    # acceptance window of the package is 6-11.
    assert 6 <= per_m2 <= 11, per_m2
    r = E.estimate("maler.fassade", {"qty": qty, "geruest": "noetig"}, country=country)
    assert SCAFFOLD <= set(_lines(r))
    assert _lines(r)["Fassadengerüst aufbauen"]["rate_key"].startswith("maler.fassade.")
    assert "geruest_enthalten" in _notes(r)


def test_bauseits_keeps_todays_price():
    # The price the façade had before Wave E P06, per m² at 190 m² (the
    # before/after band check of the package).
    for country, before in (("AT", 25.96), ("DE", 24.15)):
        for answer in ("bauseits", "nicht_noetig"):
            r = E.estimate("maler.fassade", {"qty": 190, "geruest": answer}, country=country)
            assert not SCAFFOLD & set(_lines(r))
            assert round(r["lines_net_before_minimum"] / 190, 2) == before, (country, answer)


def test_facade_band_follows_the_scaffold_answer():
    j = E.get_job("maler.fassade")
    assert j["band_by_answer"]["geruest"]["bauseits"]["DE"] == [13, 50]
    for country in ("AT", "DE"):
        assert E.band_check("maler.fassade", country)["ok"]


def test_scaffold_extras_scale_the_rent_only():
    base = E.estimate("maler.fassade", {"qty": 190}, country="DE")
    netz = E.estimate("maler.fassade", {"qty": 190, "gr_netz": True}, country="DE")
    assert _lines(netz)["Gerüstmiete 4 Wochen"]["unit_price"] > \
        _lines(base)["Gerüstmiete 4 Wochen"]["unit_price"]
    assert _lines(netz)["Fassadenfarbe"]["unit_price"] == _lines(base)["Fassadenfarbe"]["unit_price"]


def test_wdvs_carries_the_scaffold_and_cleaning_offers_it():
    w = E.estimate("maler.wdvs", {"qty": 150}, country="AT")
    assert SCAFFOLD <= set(_lines(w))
    assert not SCAFFOLD & set(_lines(E.estimate("maler.wdvs", {"qty": 150, "geruest": "bauseits"})))
    c = E.estimate("maler.fassade_reinigen", {"qty": 150}, country="AT")
    assert not SCAFFOLD & set(_lines(c))
    assert SCAFFOLD <= {ln["description"] for ln in c["optional_lines"]}


# ── maler-05/-06/-07/-08: paint, colour, façade damage ──────────────────

def test_paint_system_and_colour_price_the_paint():
    base = _lines(E.estimate("maler.innenanstrich", {"qty": 40}, country="AT"))
    latex = _lines(E.estimate("maler.innenanstrich", {"qty": 40, "farbsystem": "latex"},
                              country="AT"))
    # Maler audit: the line names the paint that is priced.
    assert "Dispersionsfarbe" not in latex
    assert latex["Latexfarbe, abwaschbar"]["unit_price"] > base["Dispersionsfarbe"]["unit_price"]
    for name, ln in base.items():
        if name != "Dispersionsfarbe":
            assert latex[name]["unit_price"] == ln["unit_price"], name
    assert (_net("maler.innenanstrich", {"qty": 40, "farbton": "intensiv"}, "DE")
            > _net("maler.innenanstrich", {"qty": 40}, "DE"))


def test_facade_damage_answers():
    r = E.estimate("maler.fassade", {"qty": 150, "schaeden_aussen": "haarrisse"})
    assert "Haarrisse füllen und überarbeiten" in _lines(r)
    assert "fassade_risse_enthalten" in _notes(r) and "fassade_ausbessern" not in _notes(r)
    r = E.estimate("maler.fassade", {"qty": 150, "schaeden_aussen": "abplatzungen",
                                     "schadflaeche": 8})
    assert _lines(r)["Putzabplatzungen ausbessern"]["qty"] == 8
    r = E.estimate("maler.fassade", {"qty": 150, "schaeden_aussen": "grossflaechig"})
    assert "fassade_putz_besichtigung" in _notes(r)
    assert "fassade_ausbessern" in _notes(E.estimate("maler.fassade", {"qty": 150}))


# ── maler-09, -16, -21 ──────────────────────────────────────────────────

def test_whole_flat_counts_doors_radiators_and_frames():
    r = E.estimate("maler.wohnung_komplett",
                   {"wohnflaeche": 70, "tueren_anzahl": 5, "heizkoerper_anzahl": 4,
                    "fenster_anzahl": 6}, country="DE")
    lines = _lines(r)
    assert lines["Innentüren mit Zarge lackieren"]["qty"] == 5
    assert "Heizkörper lackieren" in lines and "Fensterrahmen innen streichen" in lines
    assert _net("maler.wohnung_komplett", {"wohnflaeche": 70}, "DE") == \
        _net("maler.wohnung_komplett", {"wohnflaeche": 70, "tueren_anzahl": 0}, "DE")


def test_raw_plasterboard_adds_the_q2_joints_and_stuck_is_a_note():
    r = E.estimate("maler.innenanstrich", {"qty": 40, "untergrund": "gipskarton_roh"})
    assert "Plattenstöße bandagieren und spachteln (Q2)" in _lines(r)
    s = E.estimate("maler.decke", {"qty": 30, "stuck": True})
    assert "stuck_besichtigung" in _notes(s)
    assert s["lines_net_before_minimum"] == _net("maler.decke", {"qty": 30}, "AT")


# ── maler-12, -13, garten-14: Holzschutz ────────────────────────────────

def test_decking_is_sanded_and_oiled_and_comes_back_yearly():
    r = E.estimate("maler.holzschutz", {"qty": 30, "bauteil": "terrassendielen"})
    lines = set(_lines(r))
    assert {"Terrassendielen maschinell schleifen", "Zweimal Hartöl auftragen"} <= lines
    assert not any("Lasur" in d for d in lines)
    rec = E.get_job("maler.holzschutz")["recurrence"]
    assert rec["cadence"] == "every_n_months" and rec["interval_months"] == 36
    assert rec["cadence_from"]["bauteil"]["terrassendielen"] == "yearly"


# ── maler-03, -04, -11 and Mikrozement: the new jobs ────────────────────

@pytest.mark.parametrize("key,countries", [
    ("maler.treppenhaus", ("AT", "DE")), ("maler.metall_lackieren", ("AT",)),
    ("maler.dachuntersicht", ("AT",)), ("maler.mikrozement", ("DE",))])
def test_new_jobs_open_inside_their_bands_where_sourced(key, countries):
    for country in ("AT", "DE"):
        b = E.band_check(key, country)
        if country in countries:
            assert b and b["ok"], b
        else:
            assert b is None
    assert E.get_job(key)["buyer_questions"] and E.get_job(key)["photo_requests"]


def test_stairwell_is_the_stiegenhaus_in_austria():
    j = E.get_job("maler.treppenhaus")
    assert j["label_de_country"]["AT"] == "Stiegenhaus streichen"
    assert "Stiegenhaus streichen" in j["aliases_de_at"]
    r = E.estimate("maler.treppenhaus", {"th_flaeche": 150, "th_handlauf": 15}, country="DE")
    assert _lines(r)["Handlauf schleifen und lackieren"]["qty"] == 15


def test_soffit_prices_a_scaffold_only_when_asked():
    plain = E.estimate("maler.dachuntersicht", {"du_flaeche": 30})
    assert not SCAFFOLD & set(_lines(plain))
    g = E.estimate("maler.dachuntersicht", {"du_flaeche": 30, "geruest": "noetig",
                                           "geruest_flaeche": 80})
    assert _lines(g)["Fassadengerüst aufbauen"]["qty"] == 80
