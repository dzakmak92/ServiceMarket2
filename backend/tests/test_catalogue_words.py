"""Wave D words: the catalogue in each country's own words (E16, cov-12, cov-17).

* A label can differ by country (`label_de_country`): the estimate lines, the
  job title and the survey use the quote's country, `label_de` stays the text
  for a caller that names none.
* Notes that cite a rule cite the country's own rule: no TRGS on an Austrian
  quote, no ÖNORM on a German one, where the note names one at all.
* The customer's words find the job (`aliases_de_at` / `aliases_de_de`),
  folded the same way here as in the picker.
* The buyer questions of the most-requested jobs post straight to the
  estimate: every one names a real form key and only offered answers.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import catalogue_i18n as I  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = E.catalogue()
JOBS = {j["key"]: j for j in CAT["jobs"]}


def lines(job, country, answers=None):
    return [ln["description"] for ln in E.estimate(job, answers or {}, country=country)["lines"]]


def notes(job, country, answers=None):
    return [n["text_de"] for n in E.estimate(job, answers or {}, country=country)["notes"]]


# ── per-country labels ──────────────────────────────────────────────────

def test_skirting_is_sesselleiste_in_austria_and_sockelleiste_in_germany():
    at, de = lines("boden.laminat", "AT"), lines("boden.laminat", "DE")
    assert "Sesselleisten montieren" in at and "Sockelleisten montieren" not in at
    assert "Sockelleisten montieren" in de and "Sesselleisten montieren" not in de
    # the material line keeps its suffix on the country's word
    assert "Sesselleisten montieren — Material" in at


def test_e_check_in_germany_e_befund_in_austria():
    at = E.estimate("elektrik.e_befund", {}, country="AT")
    de = E.estimate("elektrik.e_befund", {}, country="DE")
    assert de["job"]["label_de"].startswith("E-Check")
    assert not at["job"]["label_de"].startswith("E-Check")
    assert "Messungen nach OVE E 8101" in [l["description"] for l in at["lines"]]
    assert "Messungen nach DIN VDE 0105-100" in [l["description"] for l in de["lines"]]


def test_survey_speaks_the_country():
    at, de = E.survey("fenster.rolladen", "AT"), E.survey("fenster.rolladen", "DE")
    assert "Rollbalken" in at["job"]["label_de"] and "Rollbalken" not in de["job"]["label_de"]
    assert any("Rollbalken" in o["label_de"] for o in at["operations"])
    # the per-country map is resolved, not sent on
    assert all("label_de_country" not in q for q in at["form"])
    q = next(q for q in E.survey("montage.rollladen", "AT")["form"] if q["key"] == "zugang_kasten")
    assert q["label_de"] == "Rollbalkenkasten"


def test_no_country_keeps_the_default_label():
    assert E.survey("boden.laminat")["job"]["label_de"] == JOBS["boden.laminat"]["label_de"]
    assert E.label_for(JOBS["fenster.rolladen"], None) == JOBS["fenster.rolladen"]["label_de"]


def test_every_country_label_is_translated():
    for j in CAT["jobs"]:
        items = [j, *j["guided_form"], *j["operations"]]
        for it in items:
            for text in (it.get("label_de_country") or {}).values():
                for lang in ("en", "tr", "es"):
                    assert I.translate(text, lang) != text, (j["key"], text, lang)


# ── per-country notes ───────────────────────────────────────────────────

@pytest.mark.parametrize("key", sorted(CAT["notes"]))
def test_no_german_rule_on_an_austrian_note_and_no_austrian_rule_on_a_german_one(key):
    n = CAT["notes"][key]
    at, de = E.note_text(n, "AT"), E.note_text(n, "DE")
    if n.get("de_country"):
        assert "TRGS" not in at, (key, at)
        assert "ÖNORM" not in de and "allfällig" not in de, (key, de)


def test_asbestos_in_austria_names_no_trgs():
    n = CAT["notes"]["asbest_bauteile_vor_1990"]
    assert "TRGS 519" in E.note_text(n, "DE") and "TRGS" not in E.note_text(n, "AT")


def test_standards_split_by_country():
    for key, at_rule, de_rule in (("heizlastberechnung", "ÖNORM H 7500", "DIN EN 12831"),
                                  ("absturzsicherung_norm", "ÖNORM B 5371", "DIN 18065"),
                                  ("abdichtung_nicht_enthalten", "ÖNORM B 3407", "DIN 18534"),
                                  ("rueckfluss_en1717", "ÖNORM EN 1717", "DIN EN 1717")):
        n = CAT["notes"][key]
        assert at_rule in E.note_text(n, "AT") and de_rule not in E.note_text(n, "AT"), key
        assert de_rule in E.note_text(n, "DE") and at_rule not in E.note_text(n, "DE"), key


def test_silicone_note_cites_no_norm():
    assert "ÖNORM" not in CAT["notes"]["silikon_wartungsfuge"]["de"]


# ── search ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("query,job", [
    # Wave E P08-data-sanitaer: a dripping tap is repaired, not swapped.
    ("wasserhahn tropft", "sanitaer.armatur_reparatur"),
    ("E-Check", "elektrik.e_befund"),
    ("e befund", "elektrik.e_befund"),
    ("sicherungskasten", "elektrik.verteiler"),
    ("boiler", "sanitaer.boiler"),
    ("abfluss verstopft", "sanitaer.rohrreinigung_waschbecken"),
    ("Kueche", None),
])
def test_customer_words_find_the_job(query, job):
    hits = [k for k, j in JOBS.items() if U.search_match(query, U.search_words(j))]
    assert hits, query
    if job:
        assert job in hits, (query, hits)


def test_fold_reads_umlauts_three_ways():
    assert U.fold("Küche") == U.fold("Kueche") == U.fold("kuche")
    assert U.fold("Fußbodenheizung") == U.fold("fussbodenheizung")
    assert U.fold("Café") == "cafe"


def test_own_country_aliases_come_first():
    j = JOBS["elektrik.e_befund"]
    assert U.job_aliases(j, "DE")[0] in j["aliases_de_de"]
    assert U.job_aliases(j, "AT")[0] in j["aliases_de_at"]


# ── buyer questions and photo requests ──────────────────────────────────

LEAD_JOBS = [k for k, j in JOBS.items() if j.get("buyer_questions")]


def test_thirty_jobs_have_a_lead_form():
    # Wave E P06: every Maler job (20 more) has its lead form now.
    # Wave E P07: plus the seven new floor jobs.
    # Wave E P08-data-sanitaer: sixteen new Sanitär jobs with a lead form.
    # Wave E P09a: six new heat jobs and the stove.
    # Wave E P09b: + the two Klima jobs and four Solar/Solarthermie jobs.
    # Wave E P10: 13 new Elektrik jobs and the Rauchmelder bring their own.
    # Wave E P11: the 16 new jobs of fenster_gold.py and montage_gold.py.
    # Wave E P12-data-dach-bau: plus the lead forms of its 31 new jobs.
    import bau_gold
    import dach_gold
    p12 = {j.key for j in dach_gold.NEW_JOBS + bau_gold.NEW_JOBS}
    # Wave E P13-data-garten: sixteen new garden jobs with their lead form.
    # Wave E P14-data-service: Entrümpelung, Umzug and the seven offered
    # service templates of tools/catalogue/service_gold.py.
    # Wave E merge: the Gerüst, the PV roof and the Bauschadengutachten,
    # on the picker with their trades.
    # Maler audit: ten new jobs (tools/catalogue/audit_maler.py).
    # Elektrik audit: twelve (tools/catalogue/audit_elektrik.py).
    # Garten audit: 18 new ones (tools/catalogue/audit_garten.py) and the 17
    # older garden jobs that had none.
    assert (len([k for k in LEAD_JOBS if k not in p12])
            == 30 + 20 + 7 + 16 + 7 + 6 + 14 + 16 + 16 + 2 + 7 + 3 + 10 + 12 + 18 + 17
            # Sanitär audit: 17 new ones (audit_sanitaer.py) and nine older.
            + 17 + 9
            # Heizung audit: 30 new ones (audit_heizung.py), six older heat
            # jobs and the yearly sweep.
            + 30 + 7
            # Dach audit: 28 new ones (audit_dach.py), the tiled and the flat
            # roof and the railing.
            + 28 + 3
            # Bau audit: 23 new ones (audit_bau.py).
            + 23
            # Holz audit: 33 new ones (audit_holz.py) and eight older.
            + 33 + 8
            # Montage audit: 17 new ones (audit_montage.py) and eleven older.
            + 17 + 11
            # Fliesen/Boden audit: twelve new ones (audit_fliesenboden.py) and
            # fourteen older.
            + 12 + 14
            # Service audit: 35 new ones (audit_service.py) and 13 older.
            + 35 + 13)
    assert p12 <= set(LEAD_JOBS)
    assert all(JOBS[k].get("photo_requests") for k in LEAD_JOBS)


@pytest.mark.parametrize("key", LEAD_JOBS)
def test_buyer_answers_post_straight_to_the_estimate(key):
    job = JOBS[key]
    qs = job["buyer_questions"]
    assert 2 <= len(qs) <= 4
    form = {q["key"]: q for q in E.survey(key)["form"]}
    answers = {}
    for q in qs:
        target = q["maps_to"]
        assert target == "qty" or target in form, (key, target)
        if q.get("options"):
            # Options are [value, label] pairs; a condition or access question
            # offers the axis's values.
            offered = {str(o[0]) if isinstance(o, (list, tuple)) else str(o)
                       for o in (form[target].get("options") or [])} if target in form else set()
            for value, _label in q["options"]:
                if offered:
                    assert str(value) in offered, (key, target, value)
            answers[target] = q["options"][-1][0]
        else:
            answers[target] = 12
    # the last option of every question, all at once: still an estimate
    r = E.estimate(key, answers, country="AT")
    assert r["lines"], key


def test_lead_form_is_translated():
    f = U.lead_form(JOBS["sanitaer.armatur"], "en", "AT")
    assert f["label"] != f["label_de"]
    assert all(q["label"] != q["label_de"] for q in f["buyer_questions"])
    assert all(p["label"] != p["label_de"] for p in f["photo_requests"])
