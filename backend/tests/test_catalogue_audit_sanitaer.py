"""Sanitär audit (1 January 2027): the findings fixed on the existing jobs, the
17 new ones (tools/catalogue/audit_sanitaer.py) and the rule that an answer can
make another question void. On the catalogue before the audit these fail; the
translation and section checks are rules that held before and have to go on
holding."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "catalogue"))

from services import answer_match as M  # noqa: E402
from services import catalogue_i18n as I18N  # noqa: E402
from services import catalogue_ui as UI  # noqa: E402
from services import estimate_links as LINKS  # noqa: E402
from services import estimator as E  # noqa: E402

NEW = {
    # job: countries whose band a page backs
    "regie": ("AT", "DE"), "druckminderer": (), "aussenhahn": ("DE",),
    "gaspruefung": ("AT", "DE"), "kanalreinigung": ("AT", "DE"),
    "aufputz_spuelkasten": ("AT",), "geraet_anschliessen": ("AT", "DE"),
    "rohinstallation": ("AT", "DE"), "anschluss_versetzen": ("AT", "DE"), "fallstrang": (),
    "trocknung": ("AT",), "gas_durchlauferhitzer": ("AT",), "gasherd": (),
    "wasserzaehler": (), "dusch_wc": ("AT",), "wandpaneele": (), "wasserfilter_wartung": (),
}


def est(job, country="AT", **answers):
    job = f"sanitaer.{job}"
    answers.setdefault("qty", E.app_open_qty(E.get_job(job)))
    return E.estimate(job, answers, country=country)


def lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def text(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return {n["key"]: n for n in r["notes"]}


def net(r):
    return r["lines_net_before_minimum"]


def total(ln):
    return ln["qty"] * ln["unit_price"]


def close(a, b, tol=0.02):
    return abs(a - b) <= tol


# ── an answer can make another question void ─────────────────────────────
FORM = [
    {"key": "a", "default": "x"},
    {"key": "b", "default": "x", "ignored_if": {"a": ["y"]}},
    {"key": "c", "default": "x", "ignored_if": {"b": ["y"]}},
]


def test_a_void_answer_is_skipped_and_voids_nothing():
    assert M.ignored_questions(FORM, {}) == set()
    assert M.ignored_questions(FORM, {"a": "y", "b": "x"}) == {"b"}
    # b is void, so its stale "y" does not void c.
    assert M.ignored_questions(FORM, {"a": "y", "b": "y"}) == {"b"}
    assert M.without_ignored(FORM, {"a": "y", "b": "y", "c": "z"}) == {"a": "y", "c": "z"}


@pytest.mark.parametrize("job,void,stale", [
    ("badewanne_tausch", {"wanne_typ": "freistehend"}, {"verkleidung": "gemauert"}),
    ("wc_tauschen", {"montageart": "umbau_wandhaengend"}, {"spuelkasten": "unterputz_neu"}),
    ("boiler", {"energie": "wp_300"}, {"liter": "bis_30", "montage": "stand"}),
    ("boiler", {"energie": "waermepumpe"}, {"liter": "250_300", "montage": "stand"}),
    ("durchlauferhitzer", {"dh_leistung": "klein"}, {"dh_neu": True}),
    ("gasherd", {"gh_leitung": "vorhanden"}, {"gh_meter": 20}),
])
def test_an_ignored_answer_moves_nothing(job, void, stale):
    a, b = est(job, **void), est(job, **void, **stale)
    assert net(a) == net(b) and set(notes(a)) == set(notes(b))
    assert a["total_net"] == b["total_net"]


# ── lines instead of percentages on everything ───────────────────────────
def test_a_surface_riser_chases_and_carts_nothing():
    chased, surface = est("steigleitung", qty=24), est("steigleitung", qty=24,
                                                       verlegung="aufputz")
    assert "stemmen" in text(chased) and "verschließen" in text(chased)
    assert "stemmen" not in text(surface) and "verschließen" not in text(surface)
    assert "Entsorgung" not in text(surface)
    # It was 3,968 with the chases still in it.
    assert net(surface) < 0.7 * net(chased)
    assert {"staub", "oeffnung_wand"} <= set(notes(chased))
    assert not {"staub", "oeffnung_wand"} & set(notes(surface))


def test_a_riser_counts_its_pipes():
    one, three = (lines(est("steigleitung", qty=10, rohre=n)) for n in (1, 3))
    k = "Rohr verlegen und pressen"
    assert three[k]["qty"] == 3 * one[k]["qty"] == 30
    assert three["Schlitze stemmen"]["qty"] == one["Schlitze stemmen"]["qty"] == 10


@pytest.mark.parametrize("alt", ["blei", "unbekannt"])
def test_the_lead_note_does_not_exclude_the_pipe_quoted(alt):
    for c in ("AT", "DE"):
        n = notes(est("steigleitung", c, material_alt=alt, baujahr=1950))
        assert "bleirohre_vor_1970" not in n
        assert "Ersatz des angebotenen Strangs ist enthalten" in n["blei_strang"]["text_de"]
    assert ("12. Januar 2026" in n["blei_strang"]["text_de"])


def test_a_new_concealed_cistern_is_priced_by_its_parts():
    old, new = est("wc_tauschen"), est("wc_tauschen", spuelkasten="unterputz_neu")
    assert {"Vorwandelement mit Unterputz-Spülkasten", "Betätigungsplatte"} <= set(lines(new))
    assert lines(new)["WC-Keramik inkl. WC-Sitz"] == lines(old)["WC-Keramik inkl. WC-Sitz"]
    # daibau: cistern with plate 360-900 EUR. It added 312.
    assert 360 <= net(new) - net(old) <= 900
    assert "vorwand_tausch" in notes(new)
    assert net(est("wc_tauschen", spuelkasten="aufputz")) == net(old)


def test_the_stop_valve_note_says_what_was_answered():
    for job in ("wc_tauschen", "armatur", "waschtisch"):
        yes, no = (notes(est(job, absperrventil=v)) for v in (True, False))
        assert "kein_absperrventil" in no and "absperrventil" not in no
        assert "kein_absperrventil" not in yes


def test_new_pipes_in_the_bathroom_are_their_own_line():
    off, on = est("bad_basis"), est("bad_basis", leitungen=True)
    k = "Wasser- und Abwasserleitungen im Bad erneuern"
    assert k in lines(on) and k not in lines(off)
    shared = [d for d in lines(off) if "Entsorgung" not in d]
    assert all(lines(on)[d] == lines(off)[d] for d in shared)
    assert "groesse" not in {q["key"] for q in E.get_job("sanitaer.bad_basis")["guided_form"]}


def test_a_new_flue_does_not_make_the_boiler_dearer():
    a, b = est("therme_tausch"), est("therme_tausch", abgas="neu_erforderlich")
    assert lines(a)["Gastherme inkl. Montagezubehör"] == lines(b)["Gastherme inkl. Montagezubehör"]
    assert close(net(b) - net(a), 1550)  # 600-2,500, the middle
    assert "gasleitung_normgerecht" in notes(a) and "gasleitung_normgerecht" not in notes(b)
    c = est("therme_tausch", abgas="ungeklaert")
    assert "abgas_ungeklaert" in notes(c)
    assert lines(a)["Gastherme inkl. Montagezubehör"] == lines(c)["Gastherme inkl. Montagezubehör"]
    keys = {q["key"] for q in E.get_job("sanitaer.therme_tausch")["guided_form"]}
    assert not keys & {"umstellung", "baujahr_anlage"}


def test_the_german_gas_rule_stays_in_germany():
    assert "gas_gmodg_de" in notes(est("therme_tausch", "DE"))
    assert "gas_gmodg_de" not in notes(est("therme_tausch", "AT"))


def test_the_bath_apron_follows_the_answer():
    base = est("badewanne_tausch")
    assert "Wannenschürze (Fertigelement) montieren" in lines(base)
    for a in ({"verkleidung": "bestand"}, {"verkleidung": "gemauert"},
              {"wanne_typ": "freistehend"}):
        assert "schürze" not in text(est("badewanne_tausch", **a))
    brick = est("badewanne_tausch", verkleidung="gemauert")
    # daibau: 350-800 EUR per m² with waterproofing.
    assert 350 <= lines(brick)[
        "Wanne einmauern und verfliesen (Front, etwa 1 m²)"]["unit_price"] <= 800
    assert "wannenarmatur_bestand" in notes(base)
    tap = est("badewanne_tausch", wannenarmatur=True)
    assert "wannenarmatur_bestand" not in notes(tap) and net(tap) > net(base) + 150


def test_shower_answers_scale_the_part_they_name():
    flat = est("wanne_zu_dusche")
    gutter = est("wanne_zu_dusche", ablauf_art="rinne")
    assert "Duschrinne setzen und Gefälle herstellen" in text(gutter)
    assert 250 <= net(gutter) - net(flat) <= 600
    high = est("wanne_zu_dusche", aufbauhoehe="ja")
    glass = [d for d in lines(flat) if "Armatur" in d or "trennung" in d]
    assert glass and all(lines(high)[d] == lines(flat)[d] for d in glass)
    grips = est("wanne_zu_dusche", barrierefrei=True)
    assert "Zwei Haltegriffe montieren" in text(grips) and "Duschklappsitz" in text(grips)


def test_a_heat_pump_has_its_own_tank_and_price():
    # daibau, delivery: 110 l 750-1,500 to 300 l 1,900-4,000; installed 2,000-6,500.
    nets = [net(est("boiler", energie=k)) for k in ("wp_110", "wp_150", "waermepumpe", "wp_300")]
    assert nets == sorted(nets) and 2000 <= nets[0] and nets[-1] <= 6500
    r = est("boiler", energie="wp_300")
    assert "Warmwasser-Wärmepumpe 300 l" in text(r) and "Boiler (Warm" not in text(r)
    assert r["market_band"] == [2000, 6500]


def test_moving_a_connection_is_a_line():
    a = est("waschtisch")
    for v in ("versetzen", "neu"):
        b = est("waschtisch", anschluesse=v)
        assert lines(b)["Waschtischarmatur"] == lines(a)["Waschtischarmatur"]
        assert 600 <= net(b) - net(a) <= 1200  # daibau and listando
    vanity = est("waschtisch", typ="moebel")
    assert lines(vanity)["Waschtischarmatur"] == lines(a)["Waschtischarmatur"]


def test_a_dickbett_is_charged_where_the_tiles_come_off():
    thin, thick = (est("bad_komplett", fliesen_alt=v) for v in ("duennbett", "dickbett"))
    a, b = lines(thin), lines(thick)
    moved = {d for d in a if d in b and total(a[d]) != total(b[d])}
    assert all("emontage" in d or "ntsorgung" in d for d in moved) and moved, moved


def test_an_old_bathroom_is_warned_by_its_year():
    for year, warned in ((1975, True), (2005, False)):
        assert ("asbest_vor_1990" in notes(est("bad_komplett", baujahr=year))) is warned


# ── what the night, the visit and the measurement cost ───────────────────
def test_the_night_leak_has_two_trips():
    day, night = est("rohrbruch"), est("rohrbruch", zeit="nacht_sonntag")
    k = "Zweite Anfahrt zur Reparatur (Werktag)"
    assert k not in lines(day)
    assert lines(night)[k]["unit_price"] == pytest.approx(0.65 * 101, abs=0.02)
    assert "oeffnung_ohne_schliessen" in notes(day) and "oeffnung_wand" not in notes(day)


def test_a_blocked_basin_at_night_is_an_emergency():
    assert "zeit" in {q["key"] for q in E.get_job(
        "sanitaer.rohrreinigung_waschbecken")["guided_form"]}
    day = est("rohrreinigung_waschbecken")
    night = est("rohrreinigung_waschbecken", zeit="nacht_sonntag")
    assert night["notdienst_factor"] > 1.9 and net(night) > 1.8 * net(day)


def test_the_flue_gas_measurement_can_be_left_out():
    a, b = (est("therme_wartung", "DE", abgasmessung=v) for v in (True, False))
    k = "Abgasmessung mit Protokoll"
    assert k in lines(a) and k not in lines(b)
    assert net(a) == pytest.approx(224.25, abs=0.6)
    assert lines(a)["Wartung und Reinigung"] == lines(b)["Wartung und Reinigung"]


def test_a_flush_plate_is_a_part_not_a_discount():
    r = est("spuelkasten", defekt="druckerplatte")
    assert "Drückerplatte bzw. Gestänge tauschen" in text(r) and "ventil tauschen" not in text(r)


def test_no_line_with_zero_hours():
    for c in ("AT", "DE"):
        for j in E.jobs(country=c):
            r = E.estimate(j["key"], {}, country=c)
            assert all(ln["qty"] > 0 for ln in r["lines"]), j["key"]


# ── German law, and liability nobody can sign away ───────────────────────
def test_legionella_rules_are_german_and_current():
    job = E.get_job("sanitaer.legionellenpruefung")
    de = notes(est("legionellenpruefung", "DE"))
    assert "mehr als 400 Liter" in de["legionellen_pflicht"]["text_de"]
    assert "Ein- und Zweifamilienhäuser" in de["legionellen_pflicht"]["text_de"]
    assert "legionellen_stelle" in de
    assert not {"legionellen_pflicht", "legionellen_stelle"} & set(
        notes(est("legionellenpruefung", "AT")))
    assert not job.get("aliases_de_at") and job["aliases_de_de"]


def test_the_electric_heater_matches_its_page():
    # clean-invoice 25.12.2026: 400-1,010 in all, small 110-210 + 200-500.
    job = E.get_job("sanitaer.durchlauferhitzer")
    assert job["market_band_de"] == [400, 1010]
    for v, band in (("klein", (310, 710)), ("kompakt", (350, 800)), ("komfort", (400, 1010))):
        assert band[0] <= net(est("durchlauferhitzer", "DE", dh_leistung=v)) <= band[1]
    assert "dh_netzbetreiber" in notes(est("durchlauferhitzer", "DE", dh_neu=True))


def test_no_note_signs_liability_away():
    table = E.catalogue()["notes"]
    used = {n for j in E.catalogue()["jobs"] if j["trade"] == "sanitaer"
            for n in [*j["note_keys"],
                      *(v for q in j["guided_form"] for v in (q.get("note_if") or {}).values()),
                      *(k for o in j["operations"] for k in o.get("note_keys") or [])]}
    for k in used:
        words = " ".join([table[k]["de"], *(table[k].get("de_country") or {}).values(),
                          table[k].get("buyer_de") or ""])
        assert "keine Haftung" not in words and "haftet" not in words.lower(), k
        assert "nicht gehaftet" not in words, k


# ── the new jobs ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", sorted(NEW))
def test_a_new_job_is_complete(key):
    full = f"sanitaer.{key}"
    job = E.get_job(full)
    assert job and job["guided_form"] and job["operations"] and job["note_keys"]
    for c in ("AT", "DE"):
        band = job["market_band_at" if c == "AT" else "market_band_de"]
        assert bool(band) is (c in NEW[key]), (key, c)
        if not band:
            continue
        assert any(s["country"] == c for s in job["sources"]), (key, c)
        assert E.band_check(full, c)["ok"], (key, c)
    offered = {c for c in ("AT", "DE") if full in {j["key"] for j in E.jobs(country=c)}}
    assert offered == ({"AT"} if key == "gas_durchlauferhitzer" else {"AT", "DE"})
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert len(job["buyer_questions"]) >= 2 and job["photo_requests"]
    assert LINKS.tax_class(job, {}) == "handwerker"


@pytest.mark.parametrize("key", sorted(NEW))
def test_every_answer_of_a_new_job_does_something(key):
    job = E.get_job(f"sanitaer.{key}")
    for q in job["guided_form"]:
        if q["affects"] in ("note", "condition", "access") or q["key"] == "zeit":
            continue
        ctrl = {k: next(o[0] for o in next(
            x for x in job["guided_form"] if x["key"] == k)["options"] if o[0] not in v)
            for k, v in (q.get("ignored_if") or {}).items()}
        vals = ([o[0] for o in q["options"]] if q["type"] == "choice"
                else [True, False] if q["type"] == "bool" else [1, 9])
        nets = [net(est(key, **ctrl, **{q["key"]: v})) for v in vals]
        assert len(set(nets)) > 1, (key, q["key"], nets)


def test_the_hourly_rate_is_the_one_ordered():
    for n in (1, 2, 5):
        ln = lines(est("regie", rg_stunden=n))["Installateur, Arbeitszeit"]
        assert ln["qty"] == n and 78 <= ln["unit_price"] <= 145
    assert net(est("regie", rg_wer="spezial")) > net(est("regie"))
    pair = lines(est("regie", rg_wer="partie"))
    per_hour = sum(pair[k]["unit_price"] for k in ("Installateur, Arbeitszeit",
                                                   "Helfer, Arbeitszeit"))
    assert 125 <= per_hour <= 183  # AK Wien 150-219 gross
    assert est("regie", zeit="nacht_sonntag")["notdienst_factor"] > 1.9


def test_dryers_are_counted_by_day_and_room():
    k = "Kondenstrockner, je Tag"
    assert lines(est("trocknung", tt_tage=14))[k]["qty"] == 14
    assert lines(est("trocknung", tt_tage=14, tt_raeume=2))[k]["qty"] == 28
    wet = est("trocknung", tt_art="daemmschicht", tt_tage=20)
    assert 1200 <= net(wet) <= 4500 and "Kernbohrung" in text(wet)


def test_a_smell_of_gas_names_the_number_to_call():
    at, de = (notes(est("gaspruefung", c, gp_anlass="geruch"))["gasgeruch"] for c in ("AT", "DE"))
    assert at["severity"] == "critical" and "128" in at["text_de"] and "128" not in de["text_de"]


def test_asbestos_pipes_are_not_priced_away():
    assert "fallstrang_faserzement" in notes(est("fallstrang", fs_alt="faserzement"))
    assert "fallstrang_faserzement" not in notes(est("fallstrang", fs_alt="guss"))


def test_every_new_string_is_translated():
    job_keys = [f"sanitaer.{k}" for k in NEW]
    for k in job_keys:
        j = E.get_job(k)
        strings = [j["label_de"], *(o["label_de"] for o in j["operations"]),
                   *(q["label_de"] for q in j["guided_form"]),
                   *(o[1] for q in j["guided_form"] for o in q["options"]),
                   *(E.catalogue()["notes"][n]["de"] for n in j["note_keys"])]
        missing = [s for s in strings if s not in I18N.translated_keys()]
        assert not missing, (k, missing)


def test_every_new_job_has_one_section():
    placed = [k for _s, _t, keys in UI.SECTIONS["sanitaer"] for k in keys]
    assert all(placed.count(f"sanitaer.{k}") == 1 for k in NEW)
    zoned = {s for _z, _t, secs in UI.ZONES["sanitaer"] for s in secs}
    assert {s for s, _t, _k in UI.SECTIONS["sanitaer"]} <= zoned
