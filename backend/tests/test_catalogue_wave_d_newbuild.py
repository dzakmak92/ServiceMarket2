"""Catalogue Wave D, new jobs: the six new templates, the forms that put
Trockenbau, Maurer, Abriss, Tischler and Umzug on the picker, the jobs folded
into others (mon-10), the tonnage that follows the answers (gar-12) and the
fields the export no longer writes (geb-24).

Run with pytest. Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

NEW = ["dachfenster.einbau", "haustuer.tausch", "garagentor.tausch",
       "trockenbau.decke_abhaengen", "trockenbau.vorsatzschale",
       "elektrik.zaehlerschrank"]
UNHIDDEN = ["trockenbau", "maurer", "abriss", "tischler", "umzug"]
UNHIDDEN_JOBS = [j["key"] for j in E.jobs(include_hidden=True)
                 if j["trade"] in UNHIDDEN and not j.get("hidden")]

# Wave E P12-data-dach-bau: a job priced for one country only has no band in
# the other and is not offered there (`estimator.jobs(country=...)`, as the
# Wave D Zählerschrank); the two asbestos jobs have no band at all.
import bau_gold as _p12_bau  # noqa: E402
import dach_gold as _p12_dach  # noqa: E402
P12_JOBS = {j.key for j in _p12_dach.NEW_JOBS + _p12_bau.NEW_JOBS}


def _p12_unpriced(key, country):
    job = E.get_job(key)
    return not job["market_band_" + country.lower()] and (
        key in P12_JOBS or country in (job.get("offer_without_band") or ()))

# Each job's band at the default answers, as the brief asks: AT and DE.
BANDS = {
    "dachfenster.einbau": ((900, 1500), (800, 1500)),
    "haustuer.tausch": ((1700, 4600), (1700, 4600)),
    "garagentor.tausch": ((1450, 2700), (1450, 2700)),
    "trockenbau.decke_abhaengen": ((42, 76), (50, 90)),
    "trockenbau.vorsatzschale": ((49.5, 71.5), (40, 70)),
    # Wave E P05: the DE top follows the VZ RLP median (solar.red, 2,966).
    "elektrik.zaehlerschrank": (None, (1500, 2966)),
}

# The price drivers each job asks (beyond condition and access), by key.
DRIVERS = {
    "dachfenster.einbau": ["df_art", "df_groesse", "df_innen", "df_antrieb"],
    "haustuer.tausch": ["ht_material", "ht_seitenteil", "ht_schloss"],
    "garagentor.tausch": ["gt_bauart", "gt_antrieb", "gt_alttor"],
    "trockenbau.decke_abhaengen": ["tbd_hoehe", "tbd_daemmung", "tbd_qstufe"],
    "trockenbau.vorsatzschale": ["tbv_daemmung", "tbv_lagen", "tbv_feuchtraum", "tbv_qstufe"],
    "elektrik.zaehlerschrank": ["zs_zusatz", "zs_uess"],
    # Wave E P11-data-fenster-montage (montage_gold.py), trade maurer.
    "barrierefrei.tuerverbreiterung": ["tv_schwelle", "tv_tuer"],
    "trockenbau.staenderwand": ["beplankung", "qstufe", "tueroeffnungen"],
    "abriss.estrich": ["estrichart", "ae_dicke", "ae_fbh"],
    "abriss.nichttragende_wand": ["wandart", "an_dicke"],
    "maurer.durchbruch": ["wand", "md_breite", "md_wandart", "md_dicke"],
    "maurer.wand_mauern": ["mw_dicke", "mw_putz"],
    "steinmetz.fensterbank": ["sf_alt", "sf_tiefe"],
    "tischler.innentuer": ["ti_ausfuehrung", "ti_mass"],
    "tischler.einbauschrank": ["te_ausfuehrung", "te_schraege"],
    "umzug.wohnung": ["einpacken", "stockwerk_auszug", "umzugstag", "halteverbot"],
    "umzug.entruempelung": ["ue_wert", "ue_besenrein"],
    "polster.sofa": ["stoff_bauseits", "ps_groesse"],
    # Wave E P12-data-dach-bau. Where a job asks one priced question of its
    # own, its quantity is the second driver.
    "daemmung.oberste_geschossdecke": ["og_ausfuehrung", "og_bodentreppe"],
    "daemmung.kellerdecke": ["kd_material", "kd_leitungen"],
    "daemmung.kerndaemmung": ["kdm_fassade", "kdm_flaeche"],
    "daemmung.zwischensparren": ["zs_verfahren", "zs_material", "zs_aufdopplung"],
    "putz.innenputz": ["ip_putzart", "ip_altputz"],
    "putz.fassade_verputzen": ["fp_umfang", "fp_sockel"],
    "maurer.horizontalsperre": ["hs_dicke", "hs_laenge"],
    "maurer.kellerabdichtung_innen": ["ki_altputz", "ki_flaeche"],
    "maurer.kellerabdichtung_aussen": ["ka_daemmung", "ka_drainage"],
    "beton.kernbohrung": ["kb_durchmesser", "kb_stahlbeton", "kb_ueberkopf"],
    "beton.bodenplatte": ["bp_daemmung", "bp_flaeche"],
    "abriss.entkernung": ["en_umfang", "en_flaeche"],
    # Bau audit: the sheets are asked only for a roof of them (test_catalogue_audit_bau).
    "abriss.gebaeude": ["ag_bauart", "ag_flaeche", "ag_dach", "ag_fundament"],
    "asbest.sanierung_boden": ["ab_kleber", "ab_flaeche"],
    "steinmetz.grabmal_neu": ["gm_art", "gm_buchstaben", "gm_einfassung"],
    "steinmetz.nachbeschriftung": ["nb_aufarbeitung", "nb_buchstaben"],
    "steinmetz.grabmal_abbau": ["ga_einfassung", "ga_entsorgen"],
}
# Wave E P14-data-service: the new Umzug answers and the piano job. Storage
# and the helper hour are one sourced unit rate each (m² a month, helper
# hour): the quantity is their driver, and DE is the only band they have.
DRIVERS["umzug.wohnung"] += ["wm_moebel_stk", "wm_klavier", "wm_versicherung"]
DRIVERS["umzug.entruempelung"] += ["ue_halteverbot"]
DRIVERS["umzug.klavier"] = ["kl_art", "kl_etagen", "kl_stimmen", "kl_versicherung"]
# Bau audit (audit_bau.py): what each new job asks beyond its size.
DRIVERS.update({
    "trockenbau.trockenestrich": ["te_flaeche", "te_aufbau", "te_schuettung", "te_untergrund", "te_altbelag"],
    "trockenbau.rohrverkleidung": ["rk_art", "rk_laenge", "rk_seiten", "rk_platte", "rk_revision", "rk_brandschutz", "rk_daemmung"],
    "trockenbau.reparatur": ["gr_art", "gr_anzahl", "gr_bauteil"],
    "trockenbau.brandschutzwand": ["bw_flaeche", "bw_klasse", "bw_hoehe", "bw_tueren", "bw_durchfuehrung"],
    "trockenbau.rasterdecke": ["rd_flaeche", "rd_art", "rd_hoehe", "rd_leuchten", "rd_daemmung"],
    "trockenbau.regie": ["tr_stunden", "tr_personen"],
    "maurer.regie": ["mr_stunden", "mr_personen"],
    "maurer.oeffnung_zumauern": ["oz_art", "oz_dicke", "oz_zarge", "oz_putz"],
    "maurer.putz_ausbessern": ["pa_flaeche", "pa_altputz", "pa_ort", "pa_feucht", "pa_oberflaeche", "pa_schlitz_lfm"],
    "maurer.streifenfundament": ["fu_laenge", "fu_tiefe", "fu_breite", "fu_zugang", "fu_bewehrung"],
    "maurer.punktfundament": ["pf_anzahl", "pf_groesse", "pf_zugang", "pf_anker"],
    "maurer.aussenwand_mauern": ["aw_flaeche", "aw_stein", "aw_dicke", "aw_sturz", "aw_ringanker", "aw_hoehe"],
    "maurer.gartenmauer": ["gm_laenge", "gm_hoehe", "gm_stein", "gm_fundament", "gm_abdeckung", "gm_putz"],
    "maurer.riss_sanieren": ["rs_laenge", "rs_verfahren", "rs_lage"],
    "maurer.fassade_verfugen": ["vf_flaeche", "vf_stein", "vf_umfang"],
    "maurer.beton_saegen": ["bs_groesse", "bs_dicke", "bs_tragend", "bs_laibung"],
    "abriss.haus": ["ha_flaeche", "ha_bauart", "ha_keller", "ha_zufahrt", "ha_nachbar", "ha_raeumen", "ha_dach"],
    "abriss.decke": ["da_flaeche", "da_art", "da_daemmung", "da_hoehe"],
    "abriss.putz": ["pu_flaeche", "pu_art", "pu_dicke", "pu_fugen"],
    "abriss.bad": ["br_flaeche", "br_wand", "br_bett", "br_objekte", "br_estrich", "br_decke", "br_tragen"],
    "abriss.betonplatte": ["fb_flaeche", "fb_dicke", "fb_bewehrt", "fb_zugang", "fb_verfuellen"],
    "abriss.gartenmauer": ["gw_flaeche", "gw_dicke", "gw_zugang", "gw_fundament"],
    "abriss.faserzement": ["fz_flaeche", "fz_ort", "fz_zustand", "fz_plane"],
})
# Holz audit (audit_holz.py): the same for the new Tischler jobs.
DRIVERS.update({
    "tischler.moebel_reparatur": ["mr_anzahl", "mr_art", "mr_macken"],
    "tischler.innentuer_richten": ["ir_anzahl", "ir_art", "ir_dichtung"],
    "tischler.tuerblatt_tauschen": ["tb_anzahl", "tb_ausfuehrung", "tb_sondermass", "tb_alt"],
    "tischler.schiebetuer_innen": ["si_anzahl", "si_art", "si_fluegel", "si_daempfung", "si_alttuer"],
    "tischler.moebel_nach_mass": ["mm_anzahl", "mm_art", "mm_holz", "mm_lieferung"],
    "tischler.kueche_nach_mass": ["kn_laenge", "kn_ausfuehrung", "kn_schraenke", "kn_platte", "kn_geraete", "kn_altkueche"],
    "tischler.massivholz_aufarbeiten": ["ma_flaeche", "ma_finish", "ma_lack", "ma_beizen", "ma_schaeden", "ma_ort"],
    "tischler.holztreppe_neu": ["hn_stufen", "hn_form", "hn_holz", "hn_setzstufen", "hn_gelaender", "hn_alttreppe"],
    "tischler.stufen_belegen": ["sb_stufen", "sb_art", "sb_form", "sb_altbelag", "sb_kantenprofil"],
    "tischler.fensterbank_holz": ["fb_laenge", "fb_holz", "fb_alt"],
})
# Montage audit (audit_montage.py): the new Umzug jobs, and the floor of a
# clearance and the distance of a move.
DRIVERS["umzug.wohnung"] += ["wm_km"]
DRIVERS["umzug.entruempelung"] += ["ue_stock"]
DRIVERS.update({
    "umzug.team_stunde": ["ts_stunden", "ts_team", "ts_fahrzeug", "ts_tag"],
    "umzug.einzeltransport": ["et_stueck", "et_art", "et_etagen", "et_km", "et_zerlegen", "et_alt"],
    "umzug.buero": ["bu_plaetze", "bu_umfang", "bu_stock", "bu_moebel", "bu_packen", "bu_tag", "bu_km"],
    "umzug.kueche": ["ku_laenge", "ku_transport", "ku_platte", "ku_geraete"],
    "umzug.einpackservice": ["ep_volumen", "ep_kartons", "ep_auspacken", "ep_empfindlich"],
    "umzug.moebellift": ["ml_stunden", "ml_zweite"],
    "umzug.halteverbot": ["hv_adressen"],
    "umzug.moebel_ab_aufbau": ["mu_anzahl", "mu_groesse", "mu_umfang", "mu_wand"],
})
ONE_RATE_DE_ONLY = {"umzug.einlagerung", "umzug.helfer_kleintransport"}
# Montage audit: every page prices a no-parking zone per address; the short
# notice is a note, because the authority decides.
ONE_RATE = ONE_RATE_DE_ONLY | {"umzug.halteverbot"}


def _defaults(job):
    return {q["key"]: q["default"] for q in job["guided_form"]
            if q.get("default") is not None}


def _other_answer(q):
    """An answer that is not the default."""
    if q["type"] == "bool":
        return not q["default"]
    if q["type"] == "number":
        return (q.get("default") or 0) + 2
    return next(v for v, _ in q["options"] if v != q["default"])


def _priced(job_key, answers, country="DE"):
    r = E.estimate(job_key, answers, country=country)
    return r["lines_net_before_minimum"], r["debris_kg"]


# ── the new jobs ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("job_key", NEW)
def test_new_job_is_offered_with_its_bands(job_key):
    assert job_key in {j["key"] for j in E.jobs()}
    job = E.get_job(job_key)
    at, de = BANDS[job_key]
    assert (list(at) if at else None) == job["market_band_at"]
    assert list(de) == job["market_band_de"]


@pytest.mark.parametrize("job_key", NEW + UNHIDDEN_JOBS)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_default_answers_land_in_the_band(job_key, country):
    r = E.band_check(job_key, country)
    if job_key in {"elektrik.zaehlerschrank"} | ONE_RATE_DE_ONLY and country == "AT":
        assert r is None   # priced for Germany only, on purpose
        return
    if r is None and _p12_unpriced(job_key, country):
        return
    assert r and r["ok"], r


@pytest.mark.parametrize("job_key", NEW)
def test_every_new_source_is_structured_and_dated(job_key):
    sources = E.get_job(job_key)["sources"]
    assert sources
    for s in sources:
        assert set(s) == {"url", "figure", "unit", "as_of", "vat", "country"}, s
        assert s["url"].startswith("https://")
        assert s["vat"] in ("net", "gross", "unknown")
        assert s["country"] in ("AT", "DE", "AT+DE")
        assert s["as_of"][:4].isdigit()


@pytest.mark.parametrize("job_key", sorted(DRIVERS))
def test_every_driver_moves_the_price(job_key):
    job = E.get_job(job_key)
    by_key = {q["key"]: q for q in job["guided_form"]}
    base = _defaults(job)
    lines0, debris0 = _priced(job_key, base)
    for key in DRIVERS[job_key]:
        moved = dict(base, **{key: _other_answer(by_key[key])})
        lines, debris = _priced(job_key, moved)
        assert (lines, debris) != (lines0, debris0), f"{job_key}/{key} moves nothing"


def test_every_offered_job_of_an_unhidden_trade_has_two_drivers_and_a_source():
    for key in UNHIDDEN_JOBS:
        assert len(DRIVERS.get(key, [])) >= 2 or key in ONE_RATE, key
        assert E.get_job(key)["sources"], key


def test_unhidden_trades_are_offered_and_polster_kueche_are_not():
    meta = {t["key"] for t in E.meta()["trades"]}
    assert set(UNHIDDEN) <= meta
    assert "polster" not in meta and "kueche" not in meta


def test_dachfenster_new_opening_replaces_the_removal():
    r = E.estimate("dachfenster.einbau", {"df_art": "neu"}, country="AT")
    lines = [ln["description"] for ln in r["lines"]]
    assert "Dachöffnung herstellen, Sparren auswechseln" in lines
    assert "Altes Dachfenster ausbauen" not in lines
    assert any(n["key"] == "statik_pflicht" for n in r["notes"])


def test_zaehlerschrank_prices_each_extra_meter_place():
    one, _ = _priced("elektrik.zaehlerschrank", {"zs_zusatz": 0})
    four, _ = _priced("elektrik.zaehlerschrank", {"zs_zusatz": 3})
    # clean-invoice: 4 meters 2,500-5,000 work and material against 1,200-2,300
    assert 1.6 < four / one < 2.6


def test_besenrein_adds_one_position_not_one_per_cubic_metre():
    a, _ = _priced("umzug.entruempelung", {"qty": 10, "ue_besenrein": True})
    b, _ = _priced("umzug.entruempelung", {"qty": 20, "ue_besenrein": True})
    a0, _ = _priced("umzug.entruempelung", {"qty": 10})
    b0, _ = _priced("umzug.entruempelung", {"qty": 20})
    assert a - a0 == pytest.approx(b - b0, rel=0.02)


# ── mon-10: one job per real service, the old keys still resolve ─────────

@pytest.mark.parametrize("old,new", [("tischler.moebelmontage", "montage.stunde"),
                                     ("kueche.montage", "montage.kueche"),
                                     ("kueche.demontage", "montage.kueche")])
def test_superseded_job_still_prices_but_is_off_the_picker(old, new):
    job = E.get_job(old)
    assert job and job["hidden"] and job["superseded_by"] == new
    assert E.get_job(new) and not E.get_job(new).get("hidden")
    assert old not in {j["key"] for j in E.jobs(include_hidden=False)}
    assert old in {j["key"] for j in E.jobs(include_hidden=True)}
    assert E.estimate(old, {}, country="AT")["total_net"][0] > 0
    assert E.survey(old)["form"]


# ── gar-12: the tonnage follows the answers ──────────────────────────────

@pytest.mark.parametrize("job_key,answer,factor", [
    ("garten.pool", {"groesse": "klein"}, (0.60, 0.60)),
    ("garten.pool", {"groesse": "gross"}, (1.80, 1.80)),
    ("garten.hecke_schnitt", {"seiten": "einseitig"}, (0.50, 0.50)),
    ("garten.baumschnitt", {"groesse": "obstbaum"}, (0.50, 0.60)),
    ("garten.baumschnitt", {"groesse": "gross"}, (2.20, 3.00)),
    ("garten.pflaster", {"belastung": "fussweg"}, (0.70, 0.70)),
    ("abriss.estrich", {"ae_dicke": "dick"}, (1.30, 1.50)),
])
def test_debris_scales_with_the_answer(job_key, answer, factor):
    _, d0 = _priced(job_key, {})
    _, d1 = _priced(job_key, answer)
    assert d0[0] > 0
    assert d1[0] == pytest.approx(d0[0] * factor[0], rel=0.01)
    assert d1[1] == pytest.approx(d0[1] * factor[1], rel=0.01)


def test_debris_answer_counts_as_priced():
    r = E.estimate("garten.pool", {"groesse": "klein"}, country="AT")
    assert "groesse" in r["answers_applied"]


def test_engine_and_estimator_agree_on_the_scaled_tonnage():
    import engine
    from alljobs import ALL_JOBS
    job = next(j for j in ALL_JOBS if j.key == "garten.pool")
    r = engine.estimate(job, 1, country="AT", answers={"groesse": "gross"})
    e = E.estimate("garten.pool", {"qty": 1, "groesse": "gross"}, country="AT")
    assert r["debris_kg"][0] == pytest.approx(e["debris_kg"][0], rel=0.01)


# ── geb-24: written and never read, so no longer written ─────────────────

def test_dead_fields_are_gone():
    import json
    cat = E.catalogue()
    text = json.dumps(cat)
    for k in ("quote_mode", "labour_variance", "small_job_premium"):
        assert f'"{k}' not in text, k
    for j in cat["jobs"]:
        for k in ("quote_mode", "labour_variance", "small_job_premium"):
            assert k not in j, (j["key"], k)
    assert "quote_mode" not in E.estimate("maurer.durchbruch", {}, country="AT")["job"]
    assert "quote_mode" not in E.survey("maurer.durchbruch")["job"]


def test_a_job_priced_for_one_country_is_offered_only_there():
    at = {j["key"] for j in E.jobs(country="AT")}
    de = {j["key"] for j in E.jobs(country="DE")}
    assert "elektrik.zaehlerschrank" in de and "elektrik.zaehlerschrank" not in at
    # Wave E: jobs with a band in one country only, one line per package.
    de_only = {"elektrik.zaehlerschrank"}
    at_only = set()
    # P06: Mikrozement has a German source and band only, and Metall
    # lackieren and the Dachuntersicht an Austrian one only.
    de_only |= {"maler.mikrozement"}
    at_only |= {"maler.metall_lackieren", "maler.dachuntersicht"}
    # P07: four floor jobs have German sources only (boden_gold.py).
    de_only |= {"boden.treppe_renovieren", "fliesen.balkon_sanierung",
                "boden.linoleum", "boden.parkett_auffrischen"}
    # P08-data-sanitaer: Sanitär jobs only a German page prices, and the
    # small Austrian jobs only daibau.at prices.
    de_only |= {"sanitaer.hebeanlage", "sanitaer.hebeanlage_wartung",
                "sanitaer.rueckstausicherung", "sanitaer.rueckstau_wartung",
                "sanitaer.enthaertung", "sanitaer.enthaertung_wartung",
                "sanitaer.legionellenpruefung", "sanitaer.durchlauferhitzer",
                "sanitaer.gaeste_wc"}
    at_only |= {"sanitaer.eckventil", "sanitaer.siphon", "sanitaer.armatur_reparatur",
                "sanitaer.bidet", "sanitaer.kuechenanschluss"}
    # Sanitär audit: gas water heaters in flats are an Austrian job.
    at_only |= {"sanitaer.gas_durchlauferhitzer"}
    # P09a: three heat jobs with a German page only.
    de_only |= {"heizung.pelletheizung", "heizung.fbh_fraesen", "heizung.heizungspruefung"}
    # P09b: the PV-Anlagencheck is priced for Germany only, and so are the
    # battery retrofit and the PV cleaning, on offer since the merge put the
    # solar trade on the picker.
    de_only |= {"elektrik.pv_check", "solar.speicher_nachruesten", "solar.pv_reinigung"}
    # Heizung audit: the solar twin of that check; the sweep's official
    # inspection and boiler cleaning are German, the yearly tariff Austrian.
    # The sweep's trade is not on the picker.
    de_only |= {"solar.anlagencheck"}
    # P10: four more Elektrik jobs have a German price and no Austrian one
    # (elektrik_gold.py), and are offered in Germany only.
    de_only |= {"elektrik.blitzschutz_pruefung", "elektrik.sat_anlage",
                "elektrik.nachtspeicher_demontage"}
    # Elektrik audit: the Neubau has an Austrian page now (werkflow.at), and
    # the twelve new jobs are offered in both countries, without a market
    # range where no page prices them.
    assert {"elektrik.neubau_haus", "elektrik.regie", "elektrik.erdung", "elektrik.pv_anschluss",
            "elektrik.wechselrichter"} <= at & de
    # P12: its jobs priced from German pages only (no Austrian figure).
    de_only |= {k for k in P12_JOBS if _p12_unpriced(k, "AT")
                and not _p12_unpriced(k, "DE")
                and "AT" not in (E.get_job(k).get("offer_without_band") or ())} & de
    # P13-data-garten: garden jobs priced from one country's pages.
    de_only |= {"garten.hecke_roden", "garten.maehroboter_installation",
                "garten.pflaster_reinigung", "garten.erdarbeiten_regie", "garten.garten_roden",
                "garten.kiesweg", "garten.gartenhaus", "garten.beetpflege"}
    at_only |= {"garten.stuetzmauer", "garten.teich", "garten.baum_pflanzen",
                "garten.strauchschnitt", "garten.kunstrasen"}
    # P14-data-service: four service templates with only a DE source.
    de_only |= {"hausmeister.pauschale_we", "reinigung.haushalt_regelmaessig",
                "umzug.einlagerung", "umzug.helfer_kleintransport"}
    # Montage audit: WKO (6.11.2025) holds plug-in solar units not permitted
    # in Austria.
    de_only |= {"montage.balkonkraftwerk"}
    assert de - at == de_only
    assert at - de - P12_JOBS == at_only
    count = {m: {t["key"]: t["count"] for t in E.meta(country=m)["trades"]} for m in ("AT", "DE")}
    assert count["DE"]["elektrik"] == count["AT"]["elektrik"] + len(
        {k for k in de_only if k.startswith("elektrik.")})
    assert count["DE"]["garten"] == count["AT"]["garten"] + len(
        {k for k in de_only if k.startswith("garten.")}) - len(
        {k for k in at_only if k.startswith("garten.")})
    assert E.meta(country="AT")["job_count"] == len(at)
    # An Austrian estimate of it still answers, with no band to compare.
    assert E.estimate("elektrik.zaehlerschrank", {}, country="AT")["market_band"] is None
