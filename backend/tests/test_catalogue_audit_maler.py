"""Maler audit (1 January 2027): the findings fixed on the existing jobs and
the ten new ones (tools/catalogue/audit_maler.py). On the catalogue before the
audit all but two fail; the line-text translations and the sections are rules
that held before and have to go on holding."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import catalogue_i18n as I18N  # noqa: E402
from services import catalogue_ui as UI  # noqa: E402
from services import estimator as E  # noqa: E402

NEW = {
    # job: countries whose band a page backs
    "maler.regie": ("AT", "DE"), "maler.kleinreparatur": (),
    "maler.fliesen_lackieren": ("DE",), "maler.kuechenfronten": ("DE",),
    "maler.holzdecke": ("AT", "DE"), "maler.haustuer_lackieren": ("DE",),
    "maler.treppe_lackieren": ("DE",), "maler.stuckleisten": ("DE",),
    "maler.klimaplatten": ("DE",), "maler.fensterlaeden": (),
}


def est(job, country="AT", **answers):
    answers.setdefault("qty", E.app_open_qty(E.get_job(job)))
    return E.estimate(job, answers, country=country)


def texts(r):
    return [ln["description"] for ln in r["lines"]]


def notes(r):
    return {n["key"] for n in r["notes"]}


def net(r):
    return r["lines_net_before_minimum"]


def has(r, text):
    return any(text in t for t in texts(r))


# ── The line says what is priced ─────────────────────────────────────────
@pytest.mark.parametrize("job,answers,new,old", [
    ("maler.innenanstrich", {"farbsystem": "latex"}, "Latexfarbe, abwaschbar", "Dispersionsfarbe"),
    ("maler.decke", {"farbsystem": "silikat"}, "Silikatfarbe, mineralisch", "Deckenfarbe"),
    ("maler.wdvs", {"geruest": "noetig", "gr_standzeit": "w8"}, "Gerüstmiete 8 Wochen",
     "Gerüstmiete 4 Wochen"),
    ("maler.fassade", {"gr_standzeit": "w12"}, "Gerüstmiete 12 Wochen", "Gerüstmiete 4 Wochen"),
    ("maler.holzschutz", {"anstriche": "einmal"}, "Einmal streichen", "Zweimal"),
    ("maler.fassade_reinigen", {"verfahren": "hochdruck"}, "Reinigen, Hochdruck",
     "Niederdruck"),
    ("maler.tapezieren", {"tapete_typ": "glasfaser"}, "Glasfasertapete", "Raufaser"),
    ("maler.tuer_lackieren", {"altlack": "abblaetternd"}, "Grundierung, Lack", "zzz"),
])
def test_the_line_names_the_answer(job, answers, new, old):
    r = est(job, **answers)
    assert has(r, new), texts(r)
    assert not has(r, old), texts(r)
    # Words only: the operation and its learned rate stay the same.
    assert {ln["rate_key"] for ln in r["lines"] if ln.get("rate_key")} <= {
        *(E.rate_key(E.get_job(job), o) for o in E.get_job(job)["operations"]),
        *(E.rate_key(E.get_job(job), o) + ".material" for o in E.get_job(job)["operations"]),
        "maler.stundensatz"}


def test_every_line_text_is_translated():
    for j in E.catalogue()["jobs"]:
        for q in j["guided_form"]:
            for row in (q.get("op_labels") or {}).values():
                for text in row.values():
                    for lang in ("en", "tr", "es"):
                        assert I18N.translate(text, lang), text
                    assert any(text in t for t in I18N.TABLES), text


def test_primer_is_only_named_where_it_is_priced():
    assert not has(est("maler.tuer_lackieren"), "Grundierung")
    assert not has(est("maler.heizkoerper_lackieren"), "Grundierung")


def test_a_few_bags_are_not_a_container():
    small = E.estimate("maler.tapete_entfernen", {"qty": 20})
    assert small["container"] is None
    assert "Entsorgung" in texts(small) and E.DISPOSAL_LABEL not in texts(small)
    big = E.estimate("maler.tapete_entfernen", {"qty": 600})
    assert big["container"] and E.DISPOSAL_LABEL in texts(big)


# ── Notes that contradicted the price ────────────────────────────────────
@pytest.mark.parametrize("job", ["maler.innenanstrich", "maler.decke", "maler.tapezieren",
                                 "maler.wohnung_komplett"])
def test_moved_furniture_is_not_asked_of_the_customer_too(job):
    full = est(job, moebel="voll", condition="renovierung_leer")
    assert "moebel_verruecken" in notes(full) and "moebel_bauseits" not in notes(full)
    empty = est(job, moebel="leer")
    assert "moebel_bauseits" in notes(empty) and "moebel_verruecken" not in notes(empty)


def test_filling_notes():
    for job in ("maler.spachteln_q3", "maler.spachteln_q4"):
        assert "anstrich_nach_spachteln" in notes(est(job))
        assert "untergrund_tragfaehig" not in notes(est(job, untergrund="schadhaft"))
        assert "untergrund_tragfaehig" in notes(est(job, untergrund="gipskarton_neu"))


def test_cracks_wood_and_windows():
    assert "setzriss_ursache" in notes(est("maler.risse_sanieren", art="setzriss"))
    assert "statik_nicht_tragend" not in notes(est("maler.risse_sanieren"))
    grey = notes(est("maler.holzschutz", zustand_holz="vergraut"))
    assert "holz_vorbereitung" in grey and "untergrund_tragfaehig" not in grey
    assert "oel_intervall" in notes(est("maler.holzschutz", bauteil="terrassendielen"))
    assert "lasur_intervall" in notes(est("maler.holzschutz", bauteil="zaun"))
    win = notes(est("maler.holzfenster_streichen"))
    assert "fenster_abkleben" in win and "lack_demontage" not in win


@pytest.mark.parametrize("job", ["maler.fassade", "maler.wdvs", "maler.fassade_reinigen",
                                 "maler.dachuntersicht"])
def test_no_scaffold_says_where_the_ladder_ends(job):
    r = est(job, geruest="nicht_noetig")
    assert "leiter_grenze" in notes(r) and not has(r, "Gerüst")


# ── Priced once, and on its own line ─────────────────────────────────────
def test_the_scaffold_is_not_charged_as_access_again():
    for job in ("maler.wdvs", "maler.dachuntersicht"):
        assert E.get_job(job)["access_axis"] == "none"
        assert net(est(job, access="enge_treppe")) == net(est(job))
    assert (net(est("maler.wdvs")) < net(est("maler.wdvs", hoehe="bis_4"))
            < net(est("maler.wdvs", hoehe="ueber_4")))


def test_impregnation_damp_barrier_and_old_lacquer_are_lines():
    r = est("maler.fassade_reinigen", impraegnierung=True)
    assert has(r, "Imprägnierung auftragen")
    per_m2 = (net(r) - net(est("maler.fassade_reinigen"))) / r["qty"]
    assert 5 <= per_m2 <= 20          # aroundhome, 04.08.2026
    r = est("maler.bodenbeschichtung", feuchte=True)
    assert has(r, "Feuchtigkeitssperre") and "boden_feuchte" in notes(r)
    assert not {"folgeschaeden", "untergrund_tragfaehig"} & notes(r)
    r = est("maler.metall_lackieren", ml_zustand="stark")
    assert has(r, "Losen Altlack")
    assert 1.9 <= (net(r) - net(est("maler.metall_lackieren"))) / r["qty"] <= 5   # daibau


@pytest.mark.parametrize("job", ["maler.tapezieren", "maler.designtapete", "maler.strukturputz"])
def test_high_rooms_cost_more(job):
    assert net(est(job, raumhoehe="ueber_3_20")) > net(est(job))


@pytest.mark.parametrize("job,key,size", [
    ("maler.decke", "deckenflaeche", 26), ("maler.spachteln_q3", "wandflaeche", 57.5),
    ("maler.spachteln_q4", "wandflaeche", 45), ("maler.tapete_entfernen", "wandflaeche", 45),
    ("maler.tapezieren", "wandflaeche", 57.5), ("maler.designtapete", "wandflaeche", 22.5),
    ("maler.strukturputz", "wandflaeche", 28.5)])
def test_the_form_says_which_area(job, key, size):
    q = E.qty_question(E.get_job(job))
    assert q["key"] == key and q["default"] == size


def test_sources_are_pages_not_forums():
    for j in E.catalogue()["jobs"]:
        if j["trade"] == "maler":
            for s in j["sources"]:
                assert "/forum" not in s["url"], (j["key"], s["url"])
    for job in ("maler.schimmelsanierung", "maler.schimmel_putz"):
        assert E.get_job(job)["confidence"] == "low"


# ── The new jobs ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("job", sorted(NEW))
def test_new_job_is_offered_and_honest_about_its_band(job, country):
    assert job in {j["key"] for j in E.jobs(trade="maler", country=country)}
    check = E.band_check(job, country)
    if country in NEW[job]:
        assert check["ok"], check
        assert any(s["country"] == country and s["figure"] for s in E.get_job(job)["sources"])
    else:
        assert check is None and country in E.get_job(job)["offer_without_band"]
        assert E.confidence_for(E.get_job(job), country) == "low"


def test_a_job_without_a_band_stays_off_unless_it_says_so():
    job = E.get_job("maler.mikrozement")
    assert job["market_band_at"] is None and not E.priced_in(job, "AT")
    assert E.priced_in(job, "DE")


@pytest.mark.parametrize("job", sorted(NEW))
def test_new_job_every_answer_prices(job):
    j = E.get_job(job)
    base = net(est(job))
    for q in j["guided_form"]:
        values = ([o["value"] if isinstance(o, dict) else o[0] for o in q["options"]]
                  or ([True, False] if q["type"] == "bool" else [0, 5]))
        for v in values:
            if q["affects"] == "qty":
                continue
            r = est(job, **{q["key"]: v})
            assert net(r) > 0
            if not q.get("uplift") and q["affects"] == "note":
                assert net(r) == base, (q["key"], v)
    assert len(j["buyer_questions"]) >= 2 and j["photo_requests"] and j["aliases_de_de"]


def test_regie_bills_the_hours_ordered():
    for c in ("AT", "DE"):
        r = E.estimate("maler.regie", {"qty": 4}, country=c)
        line = next(ln for ln in r["lines"] if "Facharbeiter" in ln["description"])
        lo, hi = E.catalogue()["hourly_rates"][c]["maler"]
        assert line["qty"] == 4 and line["unit_price"] == pytest.approx((lo + hi) / 2, abs=0.01)
    r = est("maler.regie", rg_personen="mit_helfer")
    helper = next(ln for ln in r["lines"] if "Helfer" in ln["description"])
    # AK Wien 2026: (143.62 - 81.70) / 1.2 = 51.60 net.
    assert helper["unit_price"] == pytest.approx(51.60, abs=0.5)
    assert "regie_material" in notes(r)


def test_small_repair():
    r = est("maler.kleinreparatur")
    assert has(r, "Isoliergrund") and not has(r, "Ganze Fläche")
    assert not has(est("maler.kleinreparatur", kr_art="loch"), "Isoliergrund")
    assert "wasser_ursache_offen" in notes(est("maler.kleinreparatur", kr_ursache=False))
    assert has(est("maler.kleinreparatur", kr_ganze_flaeche=15), "Ganze Fläche")


def test_old_paint_before_1960_warns_on_the_new_sanding_jobs():
    for job in ("maler.holzdecke", "maler.haustuer_lackieren", "maler.fensterlaeden"):
        assert "bleifarbe_vor_1960" in notes(est(job, baujahr=1950))
        assert "bleifarbe_vor_1960" not in notes(est(job, baujahr=1990))


def test_sections_hold_every_maler_job_once():
    listed = [k for _s, _t, keys in UI.SECTIONS["maler"] for k in keys]
    assert len(listed) == len(set(listed))
    assert set(listed) == {j["key"] for j in E.jobs(trade="maler")}
    assert max(len(keys) for _s, _t, keys in UI.SECTIONS["maler"]) <= 7


@pytest.mark.parametrize("job", sorted(NEW))
def test_new_job_speaks_four_languages(job):
    j = E.get_job(job)
    strings = [j["label_de"], *(o["label_de"] for o in j["operations"]),
               *(q["label_de"] for q in j["guided_form"])]
    for text in strings:
        assert any(text in t for t in I18N.TABLES), text
