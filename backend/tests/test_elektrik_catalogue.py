"""Elektrik, catalogue Wave C: sourced bands, per-job and per-circuit
positions (`qty_from`: "once", "each:<key>"), answers that add a position (`adds`).

Run with pytest. Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

ELEKTRIK = [j["key"] for j in E.catalogue()["jobs"] if j["key"].startswith("elektrik.")]


def _lines(r):
    return [ln["description"] for ln in r["lines"]]


def _line(r, label):
    return next(ln for ln in r["lines"] if ln["description"] == label)


def _defaults(job_key):
    job = E.get_job(job_key)
    return {q["key"]: q["default"] for q in job["guided_form"]
            if q.get("default") is not None}


UNBANDED = {("elektrik.zaehlerschrank", "AT"),
            *((k, "AT") for k in ("elektrik.blitzschutz_pruefung", "elektrik.sat_anlage",
                                  "elektrik.nachtspeicher_demontage")),
            # Elektrik audit: new jobs no page prices in that country; they say
            # so themselves (offer_without_band) and are offered without a range.
            *((j["key"], c) for j in E.catalogue()["jobs"] if j["trade"] == "elektrik"
              for c in j.get("offer_without_band") or []),
            *((k, c) for k in ("elektrik.geraete_zuleitung", "elektrik.rauchmelder_wartung")
              for c in ("AT", "DE"))}


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("job", ELEKTRIK)
def test_default_lands_in_its_band(job, country):
    r = E.band_check(job, country)
    if r is None:
        # Wave D: the Zählerschrank is priced for Germany only (no Austrian
        # source); its AT band is empty on purpose, not by omission. Wave E
        # P09b: the same for the PV-Anlagencheck. Wave E P10: so are the jobs
        # below, and two have no band at all (no page prices them; their lines
        # are other jobs' coefficients).
        assert (job, country) in UNBANDED | {("elektrik.pv_check", "AT")}, (job, country)
        return
    assert r["ok"], r


@pytest.mark.parametrize("job", ["elektrik.rauchmelder", "elektrik.schalter_tauschen",
                                 "elektrik.steckdose"])
def test_small_jobs_stay_in_band_on_the_work_without_the_minimum(job):
    # The brief: a single Rauchmelder, Schalter or Steckdose is topped up by
    # the Mindesteinsatz, and the band is read on the work before it.
    for c in ("AT", "DE"):
        r = E.estimate(job, {"qty": 1}, country=c)
        lo, hi = r["market_band"]
        assert lo <= r["lines_net_before_minimum"] <= hi, (job, c, r["lines_net_before_minimum"])


# ── elek-07: the circuits price the board ───────────────────────────────

def test_verteiler_circuits_scale_one_position_only():
    six = E.estimate("elektrik.verteiler", {"stromkreise": 6})
    twelve = E.estimate("elektrik.verteiler", {})
    big = E.estimate("elektrik.verteiler", {"stromkreise": 36})
    assert six["lines_net"] < twelve["lines_net"] < big["lines_net"]
    ls = "Leitungsschutzschalter je Stromkreis, verdrahten"
    assert _line(six, ls)["qty"] == 6 and _line(big, ls)["qty"] == 36
    assert _line(twelve, ls)["qty"] == 12          # the default, unanswered
    assert _line(big, "Verteiler setzen, FI-Schutzschalter und Klemmen")["qty"] == 1
    assert "stromkreise" in six["answers_applied"]
    # No "FI wird gesondert angeboten" over a total that contains the FI.
    assert "fi_nachruesten" not in {n["key"] for n in twelve["notes"]}


def test_verteiler_uess_is_an_answer():
    base = E.estimate("elektrik.verteiler", {})
    uess = E.estimate("elektrik.verteiler", {"uess": True})
    assert "Überspannungsschutz Typ 1+2" not in _lines(base)
    assert "Überspannungsschutz Typ 1+2" in _lines(uess)
    assert uess["lines_net"] > base["lines_net"]


# ── elek-06: the FI once per job, the circuits per circuit ──────────────

def test_verteiler_klein_fi_once_and_market_level():
    one = E.estimate("elektrik.verteiler_klein", {"stromkreise": 1}, country="AT")
    four = E.estimate("elektrik.verteiler_klein",
                      {"stromkreise": 4, "fi": "nachruesten"}, country="AT")
    have = E.estimate("elektrik.verteiler_klein",
                      {"stromkreise": 1, "fi": "vorhanden"}, country="AT")
    assert _line(four, "FI-Schutzschalter nachrüsten")["qty"] == 1
    assert _line(four, "Leitungsschutzschalter setzen und verdrahten")["qty"] == 4
    assert "FI-Schutzschalter nachrüsten" not in _lines(have)
    # Was 1,770 EUR net. elektroklar.at 2026: Verteiler teilweise erneuern
    # (≤12 TE) 490-890 gross = 408-742 net.
    assert four["lines_net_before_minimum"] < 750
    assert have["lines_net_before_minimum"] < one["lines_net_before_minimum"]


# ── elek-08: no chase on the surface ────────────────────────────────────

def test_aufputz_drops_the_chase_and_prices_the_kanal():
    up = E.estimate("elektrik.leitung_verlegen", {"laenge": 25})
    ap = E.estimate("elektrik.leitung_verlegen", {"laenge": 25, "verlegung": "aufputz"})
    assert "Schlitz fräsen" in " ".join(_lines(up))
    assert not any("Schlitz" in d for d in _lines(ap)), _lines(ap)
    assert "Kabelkanal bzw. Leerrohr" in _lines(ap)
    assert "Kabelkanal bzw. Leerrohr" not in _lines(up)
    # The chase's rubble goes with it, and so does its dust note.
    assert not any(ap["debris_kg"] if isinstance(ap["debris_kg"], (list, tuple))
                   else [ap["debris_kg"]])
    assert "staub" not in {n["key"] for n in ap["notes"]}
    assert ap["lines_net"] < up["lines_net"]


def test_datendose_kanal_and_cable_length():
    up = E.estimate("elektrik.datendose", {"anzahl": 2})
    kanal = E.estimate("elektrik.datendose", {"anzahl": 2, "verlegung": "kanal"})
    # Elektrik audit: the chase is two lines at its own metres per Dose.
    assert {"Schlitz fräsen", "Schlitz verschließen"} <= set(_lines(up))
    assert not {"Schlitz fräsen", "Schlitz verschließen"} & set(_lines(kanal))
    assert "Kabelkanal bzw. Leerrohr" in _lines(kanal)
    short = E.estimate("elektrik.datendose", {"anzahl": 2, "laenge": 5})
    long_ = E.estimate("elektrik.datendose", {"anzahl": 2, "laenge": 40})
    assert short["lines_net"] < up["lines_net"] < long_["lines_net"]
    # metres per Dose times Dosen
    assert _line(long_, "Datenleitung verlegen")["qty"] == 80


# ── elek-09: per device ─────────────────────────────────────────────────

@pytest.mark.parametrize("n", [10, 35, 60])
def test_geraetepruefung_per_device(n):
    for c in ("AT", "DE"):
        r = E.estimate("elektrik.geraetepruefung", {"anzahl": n}, country=c)
        per = r["lines_net_before_minimum"] / n
        # clean-invoice.com 11.02.2026: 6-8 EUR at 10 devices, 3-5 at 100.
        assert 4 <= per <= 12, (n, c, per)


# ── elek-10: one outdoor station, one indoor station per party ──────────

def test_gegensprechanlage_parties_scale_indoor_stations_only():
    efh = E.estimate("elektrik.gegensprechanlage", {})
    six = E.estimate("elektrik.gegensprechanlage", {"parteien": 6})
    assert efh["qty"] == 1 and six["qty"] == 1
    assert _line(six, "Innenstation je Partei")["qty"] == 6
    assert _line(six, "Außenstation setzen und anschließen")["qty"] == 1
    assert _line(six, "Altanlage demontieren")["qty"] == 1
    # Was 7,799 EUR net for six video parties (six Außenstationen).
    video6 = E.estimate("elektrik.gegensprechanlage", {"parteien": 6, "video": "video"})
    assert video6["lines_net"] < 4000


# ── elek-16: the answer prices the work it names ────────────────────────

def test_herd_without_a_box_adds_the_feed():
    base = E.estimate("elektrik.herdanschluss", {})
    new = E.estimate("elektrik.herdanschluss", {"vorhanden": False})
    feed = "Zuleitung 5×2,5 mm² verlegen"
    assert feed not in _lines(base) and feed in _lines(new)
    assert new["lines_net"] > base["lines_net"] + 150
    assert "vorhanden" in new["answers_applied"]


def test_smarthome_neutral_and_gateway():
    base = E.estimate("elektrik.smarthome", {"anzahl": 6})
    no_n = E.estimate("elektrik.smarthome", {"anzahl": 6, "neutral": "nein"})
    assert _line(base, "Zentrale bzw. Gateway einrichten")["qty"] == 1
    assert "Neutralleiter zur Schalterdose ergänzen" not in _lines(base)
    assert _line(no_n, "Neutralleiter zur Schalterdose ergänzen")["qty"] == 6
    assert no_n["lines_net"] > base["lines_net"]
    form = E.survey("elektrik.smarthome")["form"]
    system = next(q for q in form if q["key"] == "system")
    assert "bus" not in [o[0] for o in system["options"]]


def test_wallbox_length_board_and_device():
    short = E.estimate("elektrik.wallbox", {"entfernung": 3})
    base = E.estimate("elektrik.wallbox", {})
    far = E.estimate("elektrik.wallbox", {"entfernung": 40})
    assert short["lines_net"] < base["lines_net"] < far["lines_net"]
    assert _line(far, "Zuleitung 5×6 mm² verlegen")["qty"] == 40
    full = E.estimate("elektrik.wallbox", {"verteiler_platz": False})
    assert "Verteiler erweitern (Unterverteiler)" in _lines(full)
    assert "Verteiler erweitern (Unterverteiler)" not in _lines(base)
    dev = E.estimate("elektrik.wallbox", {"liefern": True})
    assert "Wallbox (Gerät) liefern" in _lines(dev)
    assert "Wallbox (Gerät) liefern" not in _lines(base)


def test_aussensteckdose_length_and_fi():
    base = E.estimate("elektrik.aussensteckdose", {})
    far = E.estimate("elektrik.aussensteckdose", {"entfernung": 30})
    no_fi = E.estimate("elektrik.aussensteckdose", {"fi_vorhanden": False})
    assert far["lines_net"] > base["lines_net"]
    assert "FI-Schutzschalter 30 mA ergänzen" in _lines(no_fi)
    assert "FI-Schutzschalter 30 mA ergänzen" not in _lines(base)
    two = E.estimate("elektrik.aussensteckdose", {"qty": 2, "fi_vorhanden": False})
    assert _line(two, "FI-Schutzschalter 30 mA ergänzen")["qty"] == 1   # per job


# ── elek-13 review / brief: the Einbauspots job ─────────────────────────

def test_einbauspots_drivers_and_market():
    form = E.survey("elektrik.einbauspots")["form"]
    assert 3 <= len(form) <= 6
    six = E.estimate("elektrik.einbauspots", {"anzahl": 6}, country="AT")
    # elektroklar.at 2026: LED-Spot 39 gross each + Anfahrt 69 = 252.50 net.
    assert 200 <= six["lines_net"] <= 320
    swap = E.estimate("elektrik.einbauspots", {"anzahl": 6, "ausschnitt": "vorhanden"})
    dim = E.estimate("elektrik.einbauspots", {"anzahl": 6, "dimmer": True})
    assert swap["lines_net"] < six["lines_net"] < dim["lines_net"]
    assert _line(dim, "Dimmer setzen")["qty"] == 1
    leuchte = E.survey("elektrik.leuchte_montieren")["form"]
    art = next(q for q in leuchte if q["key"] == "art")
    assert "spots" not in [o[0] for o in art["options"]]


# ── E15 and elek-18 ─────────────────────────────────────────────────────

@pytest.mark.parametrize("job", ELEKTRIK)
def test_every_question_moves_price_or_says_it_is_a_hinweis(job):
    j = E.get_job(job)
    qq = (E.qty_question(j) or {}).get("key")
    for q in E.survey(job)["form"]:
        effect = U.decorate_question(q)["price_effect"]
        if q["key"] in ("condition", "access", "qty") or q["key"] == qq or effect == "amount":
            continue
        moves = bool(q.get("uplift") or q.get("material_uplift") or q.get("drops")
                     or q.get("adds") or q.get("scales") or q.get("notdienst"))
        assert moves or effect == "note", (job, q["key"], effect)
        if effect == "note":
            assert q.get("note_if") or q["key"] in ("baujahr",), (job, q["key"])


DAIBAU_OPENED = {"https://www.daibau.at/baukostenrechner/alarmanlagen",
                 "https://www.daibau.at/baukostenrechner/infrarotheizung",
                 # Elektrik audit: opened on 1 January 2027.
                 "https://www.daibau.at/baukostenrechner/elektroinstallationen",
                 "https://www.daibau.at/baukostenrechner/beleuchtung"}
# Jobs built without any price page: labour and material are estimates, the
# confidence is "low" and no band is shown (audit_elektrik.py).
NO_PAGE = {"elektrik.wlan"}


def test_sources_are_opened_ones_and_confidence_is_earned():
    for key in ELEKTRIK:
        j = E.get_job(key)
        assert j["sources"] or (key in NO_PAGE and j["confidence"] == "low"
                                and not j.get("market_band_at")), key
        # Structured since Wave D (E17): the check reads the URL. Wave E P10:
        # two daibau calculators were opened by the package's verifier and
        # serve the figures cited (alarm systems, infrared heating); the
        # pages the guard was written against still may not come back.
        assert not any("fixbuddy" in s["url"] or ("daibau" in s["url"]
                       and s["url"] not in DAIBAU_OPENED) for s in j["sources"]), key
    assert E.get_job("elektrik.e_befund")["confidence"] != "high"
    assert E.get_job("elektrik.wallbox")["confidence"] != "high"


def test_neuinstallation_labels_follow_the_keys():
    form = E.survey("elektrik.wohnung_neuinstallation")["form"]
    aus = dict(next(q for q in form if q["key"] == "ausstattung")["options"])
    assert aus["basic"] == "Einfach" and aus["standard"] == "Standard"
    base = E.estimate("elektrik.wohnung_neuinstallation", {"wohnflaeche": 75})
    rb = E.estimate("elektrik.wohnung_neuinstallation", {"wohnflaeche": 75, "rueckbau": True})
    assert rb["lines_net"] > base["lines_net"]
    assert _line(base, "Überspannungsschutz Typ 1+2")["qty"] == 1


# ── The generator's guardrails on the new fields ────────────────────────

def test_qty_from_must_name_a_number_question_with_a_default():
    import copy
    import schema
    from elektrik_deep import ELEKTRIK_DEEP
    job = copy.deepcopy(next(j for j in ELEKTRIK_DEEP if j.key == "elektrik.wallbox"))
    schema.validate_questions([job])          # as shipped
    bad = copy.deepcopy(job)
    next(o for o in bad.operations if o.key == "zuleitung").qty_from = "verlegung"
    with pytest.raises(AssertionError, match="not a number question"):
        schema.validate_questions([bad])
    bad = copy.deepcopy(job)
    next(q for q in bad.guided_form if q.key == "entfernung").affects = "qty"
    with pytest.raises(AssertionError, match="is the job.s quantity"):
        schema.validate_questions([bad])
