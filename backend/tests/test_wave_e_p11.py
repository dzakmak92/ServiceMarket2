"""Wave E P11-data-fenster-montage: the new Fenster, Montage and barrier-free
jobs (tools/catalogue/fenster_gold.py, montage_gold.py), their words and
their prices at the default and at the answers the pages price."""
import re

import pytest

from services import estimator as E

NEW_JOBS = [
    "fenster.raffstore", "fenster.hebeschiebetuer", "fenster.wartung",
    "fenster.rollladen_motorisieren", "garagentor.service", "fenster.sicherheitstuer",
    "fenster.markise_bespannen", "barrierefrei.treppenlift", "barrierefrei.haltegriffe",
    "barrierefrei.rampe", "barrierefrei.tuerverbreiterung", "montage.einbruchschutz",
    "montage.arbeitsplatte_tauschen", "montage.kuechenfronten_tauschen",
    "montage.gardinen_sonnenschutz", "montage.katzennetz",
]


def net(key, answers=None, country="AT"):
    job = E.get_job(key)
    a = {"qty": E.app_open_qty(job), **(answers or {})}
    return E.estimate(key, a, country=country)["lines_net_before_minimum"]


def lines(key, answers=None, country="DE"):
    job = E.get_job(key)
    a = {"qty": E.app_open_qty(job), **(answers or {})}
    return {ln["description"]: ln for ln in E.estimate(key, a, country=country)["lines"]}


@pytest.mark.parametrize("key", NEW_JOBS)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_new_job_lands_in_its_band_at_the_default(key, country):
    assert E.band_check(key, country)["ok"], (key, country)


@pytest.mark.parametrize("key", NEW_JOBS)
def test_new_job_is_offered_with_its_words_and_sources(key):
    job = E.get_job(key)
    assert job and not job.get("hidden")
    assert job["trade"] in E.OFFERED_TRADES
    assert job["aliases_de_de"] and job["aliases_de_at"]
    assert 2 <= len(job["buyer_questions"]) <= 4 and job["photo_requests"]
    assert job["sources"] and all(s["url"].startswith("https://") for s in job["sources"])
    assert not job["key"].startswith("kueche.")


def test_fenster_tausch_default_price_is_unchanged():
    assert net("fenster.tausch", country="AT") == 896.02
    assert net("fenster.tausch", country="DE") == 903.03


def test_hebeschiebetuer_two_leaves_three_metres_in_the_aroundhome_band():
    """aroundhome: 2-flügelig 3,000 × 2,400 mm inkl. Einbau 4,100–10,500 €."""
    value = net("fenster.hebeschiebetuer", {"hs_breite": "bis_3m"}, country="DE")
    assert 4100 <= value <= 10500
    # Holz-Alu "ab 10.500" stays near the top of the page's range.
    assert 9500 <= net("fenster.hebeschiebetuer", {"hs_material": "holz_alu"}, "DE") <= 11500


def test_treppenlift_is_a_site_visit_lead_with_low_confidence_in_austria():
    job = E.get_job("barrierefrei.treppenlift")
    assert job["site_visit_required"]
    assert job["confidence_by_country"]["AT"] == "low"
    assert "foerderung_barrierefrei" in job["note_keys"]


def test_haustuer_and_garagentor_need_a_site_visit():
    for key in ("haustuer.tausch", "garagentor.tausch"):
        assert E.get_job(key)["site_visit_required"], key


def test_raffstore_sensor_makes_only_the_blind_dearer():
    base = lines("fenster.raffstore")
    sensor = lines("fenster.raffstore", {"rs_antrieb": "sensor"})
    element = "Raffstore mit Kasten, Führungsschienen und Motor"
    assert sensor[element]["unit_price"] > base[element]["unit_price"]
    for desc, ln in base.items():
        if desc != element and ln.get("kind") == "material":
            assert sensor[desc]["unit_price"] == ln["unit_price"], desc


def test_raffstore_hand_crank_drops_the_motor_connection():
    kurbel = lines("fenster.raffstore", {"rs_antrieb": "kurbel"})
    assert "Motor anschließen und Endlagen einstellen" not in kurbel
    assert net("fenster.raffstore", {"rs_antrieb": "kurbel"}, "DE") < net("fenster.raffstore",
                                                                           country="DE")


def test_rollladen_words_follow_the_country():
    job = E.get_job("fenster.rollladen_motorisieren")
    assert any("Rolladen" in w for w in job["aliases_de_de"])
    assert not any("Rollbalken" in w for w in job["aliases_de_de"])
    assert any("Rollbalken" in w for w in job["aliases_de_at"])
    assert job["label_de_country"]["AT"] == "Rollbalken auf Motor umrüsten"


def test_sicherheitstuer_grant_note_names_no_amount():
    note = E.catalogue()["notes"]["foerderung_sicherheitstuer"]
    at = E.note_text(note, "AT")
    assert "MA 50" in at and "bitte prüfen" in at
    assert not re.search(r"\d+\s*(€|Euro|%)", at)
    assert "MA 50" not in E.note_text(note, "DE")


def test_katzennetz_on_insulated_facade_uses_clamping_poles():
    base = net("montage.katzennetz", country="DE")
    wdvs = E.estimate("montage.katzennetz", {"qty": 1, "kn_klemm": True}, country="DE")
    assert wdvs["lines_net_before_minimum"] > base
    assert "katzennetz_klemmstangen" in {n["key"] for n in wdvs["notes"]}


def test_einbruchschutz_panzerriegel_in_clean_invoice_range():
    """clean-invoice: Panzerriegel 300–700 € inkl. Einbau."""
    per = net("montage.einbruchschutz", {"eb_massnahme": "panzerriegel"}, "DE") / 5
    assert 300 <= per <= 700


# ── scopes and new answers on the existing Fenster and door jobs ─────────

def test_an_aluminium_haustuer_makes_only_the_door_dearer():
    base = lines("haustuer.tausch")
    alu = lines("haustuer.tausch", {"ht_material": "aluminium"})
    for desc, ln in base.items():
        if ln.get("kind") == "disposal" or desc.startswith("Entsorgung"):
            assert alu[desc]["unit_price"] == ln["unit_price"], desc


def test_innentuer_takes_massivholz_glass_and_soundproof_from_the_material_column():
    """clean-invoice: CPL 120–250, Massiv 350–800, Glas 300–700, Schall
    350–900 € Material; the door price follows that order."""
    cpl = net("tischler.innentuer", country="DE")
    glas = net("tischler.innentuer", {"ti_ausfuehrung": "glas"}, "DE")
    massiv = net("tischler.innentuer", {"ti_ausfuehrung": "massiv"}, "DE")
    schall = net("tischler.innentuer", {"ti_ausfuehrung": "schall"}, "DE")
    assert cpl < glas < massiv < schall


def test_glaser_offers_vsg_dearer_than_plain_insulating_glass():
    assert net("glaser.scheibe", {"glasart": "vsg_isolier"}, "DE") > net("glaser.scheibe",
                                                                         country="DE")
