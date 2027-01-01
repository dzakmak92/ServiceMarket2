"""Wave E P10-data-elektrik: the new Elektrik jobs and the answers added to
the existing ones (tools/catalogue/elektrik_gold.py, elektrik_deep.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator as E  # noqa: E402

NEW = ["elektrik.geraete_zuleitung", "elektrik.raum_neu_verkabeln", "elektrik.blitzschutz",
       "elektrik.blitzschutz_pruefung", "elektrik.videoueberwachung", "elektrik.alarmanlage",
       "elektrik.sat_anlage", "elektrik.neubau_haus", "elektrik.nachtspeicher_demontage",
       "elektrik.infrarotheizung", "elektrik.ueberspannungsschutz",
       "elektrik.rauchmelder_wartung", "elektrik.balkonkraftwerk"]
# Elektrik audit: the Neubau has an Austrian page now and left this set.
DE_ONLY = {"elektrik.blitzschutz_pruefung", "elektrik.sat_anlage",
           "elektrik.nachtspeicher_demontage"}
# No page prices these two as a whole, so they have no band and stay off the
# country picker; the notes and the installation that need them link to them.
# Offered in both countries without a market range (catalogue audit).
UNBANDED = {"elektrik.geraete_zuleitung", "elektrik.rauchmelder_wartung"}


def net(key, answers=None, country="AT", qty=None):
    a = dict(answers or {})
    if qty is not None:
        a["qty"] = qty
    return E.estimate(key, a, country=country)["lines_net"]


def lines(key, answers=None, country="AT"):
    return {ln["description"]: ln for ln in E.estimate(key, answers or {}, country=country)["lines"]}


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_the_new_jobs_are_offered_where_they_are_priced(country):
    offered = {j["key"] for j in E.jobs(country=country)}
    for key in NEW:
        want = country == "DE" or key in UNBANDED or key not in DE_ONLY
        assert (key in offered) == want, (key, country)


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_has_words_a_form_and_sources(key):
    j = E.get_job(key)
    assert j["sources"] and j["guided_form"]
    assert j["aliases_de_at"] or j["aliases_de_de"]
    assert 2 <= len(j["buyer_questions"]) <= 4 and j["photo_requests"]


@pytest.mark.parametrize("key", NEW)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_every_band_holds_at_the_size_the_app_opens_on(key, country):
    for r in E.band_checks(key, country):
        assert r["ok"], r


def test_answers_move_the_price_the_way_they_say():
    assert net("elektrik.blitzschutz", {"bs_anlass": "neubau"}, "DE") < net("elektrik.blitzschutz", {}, "DE")
    assert net("elektrik.blitzschutz", {"bs_innen": "vorhanden"}) < net("elektrik.blitzschutz")
    assert net("elektrik.alarmanlage", {"al_system": "kabel"}) > net("elektrik.alarmanlage")
    assert net("elektrik.sat_anlage", {"sat_teilnehmer": "mehr"}, "DE") > net("elektrik.sat_anlage", {}, "DE")
    assert net("elektrik.nachtspeicher_demontage", {"ns_asbest": "ja"}, "DE") > \
        net("elektrik.nachtspeicher_demontage", {}, "DE")
    assert net("elektrik.infrarotheizung", {"ir_geraet": "bauseits"}) < net("elektrik.infrarotheizung")
    assert net("elektrik.videoueberwachung", {"vu_wlan": True}) < net("elektrik.videoueberwachung")
    assert net("elektrik.geraete_zuleitung", {"gz_laenge": 20}) > net("elektrik.geraete_zuleitung")
    assert net("elektrik.balkonkraftwerk", {"bk_module": 2}) > net("elektrik.balkonkraftwerk")
    # Existing jobs, new answers.
    assert net("elektrik.wallbox", {"wb_montage": "stele"}) > net("elektrik.wallbox")
    assert net("elektrik.herdanschluss", {"geraet": "spueler"}) < net("elektrik.herdanschluss")
    assert net("elektrik.verteiler_klein", {"vk_arbeit": "nur_fi"}) < net("elektrik.verteiler_klein")
    assert net("elektrik.gegensprechanlage", {"gs_umfang": "reparatur"}) < \
        net("elektrik.gegensprechanlage")
    base = net("elektrik.wohnung_neuinstallation")
    assert net("elektrik.wohnung_neuinstallation", {"wn_untergrund": "beton"}) > base
    assert net("elektrik.wohnung_neuinstallation", {"wn_untergrund": "gipskarton"}) < base
    assert net("elektrik.wohnung_neuinstallation", {"wn_verlegung": "kanal"}) < base
    assert net("elektrik.leuchte_montieren", {"lm_bewegungsmelder": True}) > \
        net("elektrik.leuchte_montieren")


def test_the_battery_detector_is_fitted_at_the_montage_rate_and_230v_by_an_electrician():
    j = E.get_job("elektrik.rauchmelder")
    assert j["rate_trade"] == "montage"
    r = E.estimate("elektrik.rauchmelder", {"qty": 1})
    assert r["min_callout_net"] == 90.0        # the Montage floor, not 160
    assert lines("elektrik.rauchmelder")["Anfahrt, Einrichten und Schutzmaßnahmen"]["rate_key"] \
        == "montage.stundensatz"
    fest = lines("elektrik.rauchmelder", {"rm_versorgung": "230v"})
    anschluss = fest["230-V-Anschluss des Melders (Elektrofachkraft)"]
    hourly = E.catalogue()["hourly_rates"]["AT"]
    # The connection is priced at the Elektrik rate, the fitting at Montage's.
    assert hourly["elektrik"][0] > hourly["montage"][1]
    assert "230-V-Anschluss des Melders (Elektrofachkraft)" not in lines("elektrik.rauchmelder")
    assert anschluss["unit_price"] > 0


def test_the_zaehlerschrank_can_be_upgraded_rather_than_replaced():
    neu = lines("elektrik.zaehlerschrank", {}, "DE")
    alt = lines("elektrik.zaehlerschrank", {"zs_umfang": "ertuechtigung"}, "DE")
    assert "Zählerplatz umbauen und Bestand ertüchtigen" in alt
    assert net("elektrik.zaehlerschrank", {"zs_umfang": "ertuechtigung"}, "DE") < \
        net("elektrik.zaehlerschrank", {}, "DE")
    assert len(alt) < len(neu)
    notes = E.estimate("elektrik.zaehlerschrank", {"zs_anlass": "waermepumpe"}, country="DE")
    assert any("§ 14a EnWG" in n["text_de"] for n in notes["notes"])
    plain = E.estimate("elektrik.zaehlerschrank", {}, country="DE")
    assert not any("§ 14a EnWG" in n["text_de"] for n in plain["notes"])


def test_a_detector_installation_starts_the_priced_yearly_check():
    inst = E.get_job("elektrik.rauchmelder")["recurrence"]
    assert inst["service_job"] == "elektrik.rauchmelder_wartung"
    assert inst["first_after_months"] == 12
    rec = E.get_job("elektrik.rauchmelder_wartung")["recurrence"]
    assert rec["cadence"] == "yearly" and rec["price_from_quote"] is True
    assert rec["follow_ups"] == ["elektrik.rauchmelder"]
    bs = E.get_job("elektrik.blitzschutz")["recurrence"]
    assert bs["service_job"] == "elektrik.blitzschutz_pruefung"
    assert E.get_job("elektrik.blitzschutz_pruefung")["recurrence"]["interval_months"] == 48


def test_the_critical_notes_name_the_job_that_fixes_them():
    notes = E.catalogue()["notes"]
    assert notes["klassische_nullung"]["target_job_key"] == "elektrik.raum_neu_verkabeln"
    assert notes["klima_elektro_bauseits"]["target_job_key"] == "elektrik.geraete_zuleitung"
    assert notes["nachtspeicher_asbest"]["severity"] == "critical"


def test_the_balkonkraftwerk_cites_the_rule_in_germany_only():
    de = E.catalogue()["notes"]["bkw_anmeldung"]["de_country"]["DE"]
    assert "Marktstammdatenregister" in de and "Stand 24.08.2026" in de
    assert "Marktstammdatenregister" not in E.catalogue()["notes"]["bkw_anmeldung"]["de"]
