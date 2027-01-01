"""Estimation from the DE/AT coefficient catalogue.

Turns a handful of survey answers into hours, material, debris, disposal and a
set of quote lines — deterministically, offline, with no model involved.

The catalogue (`backend/data/estimation_catalogue.json`) is the data; this is
the arithmetic. Both were validated together: 187 of 188 job/country pairs land
inside a published DE/AT market band, and the harness that proves it lives in
`backend/tools/catalogue/`. The hours, material and disposal maths here is
deliberately identical to `backend/tools/catalogue/engine.py` — if the two
drift, the validation stops saying anything about what the app actually
quotes. Since Wave B (E10) the range is one rate times the hours spread and
the band is checked on what the positions come to (`band_check`), not on the
range midpoint; the harness has to follow that to keep agreeing.

Four properties are deliberate.

**Output is a range, never a point.** The low and high are both real, and the
caller decides where in it to price. A single number would be a false
precision the underlying coefficients cannot support.

**The pro's own rate wins, and the two figures stay apart.** Hourly rates from
the catalogue are a cold start for someone who has never quoted the work. Once
`pro_rates` holds a real figure it prices the positions instead — which is the
whole reason the catalogue is built on hours rather than prices.

That makes `total_net` and `lines_net` disagree, and they should. `total_net`
is what the model says the work costs; `lines_net` is what this business's own
prices come to. Collapsing them would throw away the comparison a pro most
wants: the catalogue says 334-807, your own rates put it at 612. `rates_applied`
counts how many positions came from the business rather than the catalogue, so
a caller can tell which case it is instead of guessing from a discrepancy.

**Notes are attached, not merged.** Each triggered note comes back separately
with its severity, so the UI can show a critical asbestos warning differently
from a note about who moves the furniture, and the pro can remove any of them
before sending.

**The lines add up.** An estimate whose positions sum to less than its own
total is worse than no estimate: the pro sends the positions, not the summary.
So setup hours and disposal get their own lines, uplifts are carried in the
labour unit prices, and `lines_net` reports what the positions actually come
to.

**Answers that did not move the number say so.** Most of the form now does
move it: the catalogue states what each answer costs, additively, and this
reads it. What remains recorded-only is the set of questions that genuinely
change nothing about the hours — which trade a note is for, whether a permit
has been applied for. `answers_applied` and `answers_recorded` come back
separately, built from the arithmetic that actually ran rather than from the
question's declared `affects`, because the alternative is a quote whose
assumptions promise work the total does not contain.
"""
from __future__ import annotations

import math
import re

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from services import answer_match, catalogue_i18n, op_quantity, tax_rules
from services import region as region_mod

logger = logging.getLogger(__name__)

CATALOGUE_PATH = Path(__file__).resolve().parent.parent / "data" / "estimation_catalogue.json"

TIER_ORDER = {"basic": 0, "standard": 1, "premium": 2}

SETUP_LABEL = "Anfahrt, Einrichten und Schutzmaßnahmen"
DISPOSAL_LABEL = "Entsorgung inkl. Container"
# A few bags of wallpaper do not fill a skip: where the card names no
# container either (`_container`), the line does not. Same price.
DISPOSAL_SMALL_LABEL = "Entsorgung"
# When the container is its own position (E11), the tonnage line no longer
# includes it and must not say so: the customer would read the skip twice.
DISPOSAL_WEIGHT_LABEL = "Entsorgung nach Gewicht"
CONTAINER_LABEL = "Container (Stellung, Miete und Abholung)"
MIN_CALLOUT_LABEL = "Mindesteinsatz"
NOTDIENST_FEE_LABEL = "Notdienst-Anfahrt"

# What a quote line is, beyond its rate key. The multi-position quote and the
# card total read it to merge setup per trade (E7), to top up to the
# Mindesteinsatz once per trade (E6) and to price the container and the
# Notdienst-Anfahrt once per quote (E11, E2). Dropped by quotes._insert_lines,
# which stores only the columns `quote_lines` has.
ROLE_SETUP = "setup"
ROLE_MIN_CALLOUT = "min_callout"
ROLE_CONTAINER = "container"
ROLE_NOTDIENST_FEE = "notdienst_anfahrt"
ROLE_FEE = "fee"

# Which asbestos note a pre-1990 build year attaches, by job. A job that is not
# in here gets none: swapping a tap or lacquering a door in a 1975 flat
# disturbs no building fabric, and the jobs that do take up an old floor or
# tile bed carry `asbest_vor_1990` in their own `note_keys` already, on every
# estimate, because for those the risk does not depend on the answer.
ASBEST_BY_JOB: dict[str, str] = {
    # Taking up a single old tile means taking up the bed it sits in, which is
    # exactly what the adhesive note is about.
    "fliesen.einzelne_ersetzen": "asbest_vor_1990",
    # These open a wall, a floor or a duct to reach something behind it. What
    # they can meet is lagging, panelling and fire-stopping, not floor glue.
    "elektrik.steckdose": "asbest_bauteile_vor_1990",
    "elektrik.wohnung_neuinstallation": "asbest_bauteile_vor_1990",
    "sanitaer.rohrbruch": "asbest_bauteile_vor_1990",
    "sanitaer.steigleitung": "asbest_bauteile_vor_1990",
    "sanitaer.wanne_zu_dusche": "asbest_bauteile_vor_1990",
    "sanitaer.bad_basis": "asbest_bauteile_vor_1990",
    "sanitaer.wc_tauschen": "asbest_bauteile_vor_1990",
    "sanitaer.waschtisch": "asbest_bauteile_vor_1990",
}
# Wave E P12-data-dach-bau: stripping out a flat or knocking down a garage
# meets the same panels, lagging and roof sheets.
ASBEST_BY_JOB.update({
    "abriss.entkernung": "asbest_bauteile_vor_1990",
    "abriss.gebaeude": "asbest_bauteile_vor_1990",
})
# end Wave E P12-data-dach-bau

# Wave C (fl-08, inn-04): the jobs that take up an old tile bed or a glued
# floor carried `asbest_vor_1990` on every estimate, so the year they ask
# changed nothing. The note now stays unless the year given is 1990 or later
# — an unanswered year still prints it — and on `boden.belag_entfernen` only
# for the glued coverings (a click laminate has no adhesive to test).
ASBEST_UNLESS_NEWER: dict[str, Optional[tuple]] = {
    "fliesen.entfernen_duennbett": None,
    "fliesen.entfernen_dickbett": None,
    "boden.belag_entfernen": ("belagsart", {"teppich_geklebt", "pvc_geklebt",
                                            "parkett_geklebt"}),
    # Sanitär audit: the full bathroom asks the year too.
    "sanitaer.bad_komplett": None,
}

# Fliesen/Boden audit: Germany banned asbestos on 31.10.1993, and a house of
# 1993 to 1996 may have been begun before that day (§ 5a Abs. 2 and § 11
# GefStoffV). The German quote of these jobs therefore prints its own note, and
# only a year after 1996 takes it off. Austria keeps 1990.
ASBEST_JAHR_DE = {k: 1997 for k in (
    "fliesen.entfernen_duennbett", "fliesen.entfernen_dickbett", "boden.belag_entfernen",
    "fliesen.einzelne_ersetzen")}
ASBEST_NOTE_DE = "asbest_vor_1993"

# Sanitär audit: the general lead note says that replacing a lead pipe is not
# in the quote. On the job that replaces the pipe it excluded the work quoted.
LEAD_NOTE_BY_JOB = {"sanitaer.steigleitung": "blei_strang"}

# Sanding or burning back old paint. `bleifarbe_vor_1960` was written for this
# and then never attached to anything — the only note in the catalogue that no
# answer could reach.
BLEIFARBE_JOBS = {
    "maler.tuer_lackieren", "maler.holzfenster_streichen",
    "maler.holzdecke", "maler.haustuer_lackieren", "maler.fensterlaeden",
    "boden.parkett_schleifen",
}

# Answers that mean the work is not happening on an ordinary weekday. The
# catalogue states the Notdienst hourly rate per country; the estimator turns
# it into a factor on the trade's own rate (`notdienst_factor`) and carries
# that factor in each labour line's `uplift`, like the condition and access
# answers. Two things depend on it being a factor rather than a second rate:
#
#   * learning divides it out. Priced as a different rate with an uplift of
#     1.0, one accepted night call-out taught 142.50 EUR/h as the business's
#     weekday Sanitär rate (+58 % on every later quote) and 142.50 as the
#     Türöffnung rate (x3.06);
#   * it applies on top of the business's own rates. Priced as a rate, it was
#     skipped whenever the pro's own hourly or a learned rate priced the line,
#     so a Sunday Rohrbruch cost exactly the weekday price while the quote
#     still announced surcharges.
OUT_OF_HOURS = {"nacht_sonntag"}

# The slots `notdienst_factors` can price (E2 part 2). Their keys are the
# `zeit` answer values themselves; "regulaer" has no entry and no factor. The
# bare Notdienst checkbox (`emergency`) has no slot of its own and prices as
# "nacht_sonntag", which is what it has always meant: the Notdienst rate.
NOTDIENST_SLOTS = ("abend", "nacht_sonntag")
NOTDIENST_DEFAULT_SLOT = "nacht_sonntag"

# The note that says the Notdienst rate is in the positions. Attached only
# when the factor was actually applied.
NOTDIENST_NOTE = "nacht_zuschlag"
# Its evening sibling. The night note names "Nacht, Sonn- und Feiertag", which
# is wrong on an evening quote. The catalogue may carry its own wording under
# this key; until it does, the estimator's fallback below is used.
ABEND_NOTE = "abend_zuschlag"
ENGINE_NOTES = {
    ABEND_NOTE: {"severity": "low",
                 "de": "Abend- und Samstagszuschlag ist in den Positionen enthalten."},
}

# What the other setup lines of the same trade keep when several positions
# share one visit (E7, eng-08 / calc-03): the dearest setup line stays whole,
# every further one is billed at a quarter. A second template in the same flat
# still has its own masking and clean-up, but not a second drive and unload.
SETUP_MERGE_SHARE = 0.25
SETUP_MERGE_SUFFIX = " (weitere Position, 25 %)"

# What an unanswered form is priced at, and — deliberately the same thing —
# what the market bands were validated at. Anything absent falls back to the
# middle of the road rather than the cheapest case: defaulting to a clean empty
# new-build would produce an estimate that is only right for the job nobody
# rings about. Every axis in the catalogue keeps these as its own default, so
# switching a job's wording cannot move its price.
DEFAULT_ANSWER = {"condition": "renovierung_leer", "access": "eg_oder_lift"}

# The ceiling on everything additive put together. The honest worst case is an
# occupied Altbau reached up a narrow stair with the worst substrate the
# question offers, which comes to roughly 3x — and v0's lesson was that a
# number above that is not a hard job, it is a modelling error that nobody
# would have signed. Reported through `uplift_clamped` rather than applied
# silently, because a quote that hit the ceiling is one to look at by hand.
MAX_UPLIFT = 3.0

# § 12 Abs. 3 Nr. 1 Satz 2 UStG (gesetze-im-internet.de, read 23.12.2026):
# "Die Voraussetzungen des Satzes 1 gelten als erfüllt, wenn die installierte
# Bruttoleistung der Photovoltaikanlage laut Marktstammdatenregister nicht mehr
# als 30 Kilowatt (peak) beträgt oder betragen wird". Nr. 4 extends the 0 % to
# "die Installation von Photovoltaikanlagen sowie der Speicher". Also restated
# in the BMF-Schreiben of 27.02.2023, III C 2 - S 7220/22/10002 :010.
PV_ZERO_MAX_KWP = 30.0


def _by_answer(q: dict, table: Optional[dict], given: Any):
    """The row of an answer-keyed table for `given`. A yes/no question reads
    "ja", "false", 1 and True alike (`services.answer_match`, Wave C merge);
    every other answer is its own string, as it always was."""
    return answer_match.by_answer(q.get("type"), table, given)


def _variant_effects(job: dict, answers: dict,
                     shared: Optional[dict] = None) -> tuple:
    """What the answered form does to hours, material and scope.

    Returns the additive labour uplift, the additive material uplift, the
    operations the answers removed, the operations that keep their hours but
    lose their tip fee, and the questions that carried any of it — the last so
    that `answers_applied` can name them instead of the pro having to guess
    which of five taps was the one that mattered.

    `shared` is the condition and access the estimate actually uses (after
    defaults). A question carrying `uplift_void_if` adds nothing when that
    answer already prices the same cost — "Voll möbliert" in a flat answered
    "bewohnt" is the furniture the occupancy uplift already pays for.
    """
    up = [0.0, 0.0]
    mat = [0.0, 0.0]
    dropped: set[str] = set()
    no_disposal: set[str] = set()
    priced: list[str] = []
    # Wave E P03 (fenster_tueren-01, elektrik-16): ranges an answer scopes to
    # named operations (`material_uplift_ops`, `uplift_ops`), per op key. They
    # stay out of the job-wide pool; `_scoped` adds them to their own lines.
    scoped: dict[str, dict[str, list]] = {"uplift": {}, "material_uplift": {}}

    for q in job.get("guided_form") or []:
        if q["key"] not in answers:
            continue
        given = answers[q["key"]]
        # JSON keys are strings, and a bool answer arrives as True/False (or,
        # from a stored or hand-built request, "ja"/"false"/1): `_by_answer`
        # reads every spelling, so a checkbox can carry an uplift.
        moved = False
        void = any((shared or {}).get(ax) in keys
                   for ax, keys in (q.get("uplift_void_if") or {}).items())
        for field, sink in (() if void else (("uplift", up), ("material_uplift", mat))):
            rng = _by_answer(q, q.get(field), given)
            if rng:
                ops = _by_answer(q, q.get(f"{field}_ops"), given)
                for target in ([scoped[field].setdefault(k, [0.0, 0.0]) for k in ops]
                               if ops else [sink]):
                    target[0] += float(rng[0])
                    target[1] += float(rng[1])
                moved = True
        for field, sink in (("drops", dropped), ("drops_disposal", no_disposal)):
            keys = _by_answer(q, q.get(field), given)
            if keys:
                sink.update(keys)
                moved = True
        if moved:
            priced.append(q["key"])

    return tuple(up), tuple(mat), dropped, no_disposal, priced, scoped


def _scoped(raw: tuple, extra: Optional[list], floor: Optional[float],
            cap: Optional[float]) -> tuple:
    """An operation's own uplift range: `raw` (1 + the job-wide pool, not yet
    clamped) plus what an answer scoped to this operation (Wave E P03), then
    clamped as the pool is — labour at MAX_UPLIFT, material at no less than
    0. Without a scoped range it is exactly the pool's own clamp, so a
    catalogue that scopes nothing prices to the cent what it priced before."""
    lo, hi = raw
    if extra:
        lo, hi = lo + extra[0], hi + extra[1]
    if cap is not None:
        lo, hi = min(lo, cap), min(hi, cap)
    if floor is not None:
        lo, hi = max(lo, floor), max(hi, floor)
    return lo, hi


def exempt_up(op: dict, extra: Optional[list]) -> tuple:
    """The uplift range of an `uplift_exempt` operation: 1, whatever the site
    is like. An operation that sets `answers_apply` still takes what an answer
    scoped to it says — workshop hours follow what is built, not the stairs."""
    return _scoped((1.0, 1.0), extra if op.get("answers_apply") else None, 0.0, MAX_UPLIFT)


def _debris_effects(job: dict, answers: dict) -> tuple[tuple[float, float], list[str]]:
    """The factor the answers put on the job's debris, and which questions did.

    Wave D (gar-12): a hedge cut on one side, a fruit tree, a small pool and a
    footpath went on carrying the default tonnage while their labour moved.
    `debris_uplift` is additive like every other answer table, in a pool of
    its own (labour uplift never reached the tip), floored at no debris.
    Mirrors `tools/catalogue/engine.py`.
    """
    lo = hi = 0.0
    priced: list[str] = []
    for q in job.get("guided_form") or []:
        if q["key"] not in answers or not q.get("debris_uplift"):
            continue
        rng = _by_answer(q, q["debris_uplift"], answers[q["key"]])
        if rng and any(rng):
            lo += float(rng[0])
            hi += float(rng[1])
            priced.append(q["key"])
    return (max(1 + lo, 0.0), max(1 + hi, 0.0)), priced


def _op_labels(job: dict, answers: dict) -> dict[str, str]:
    """{op key: German line text} for the operations an answer renames.

    "Latexfarbe" moved the price of the paint line while the line went on
    reading "Dispersionsfarbe": the customer paid for one product and read
    another. `Question.op_labels` names the line after the answer. Words
    only: the key, the learned rate and the price stay the operation's.
    """
    out: dict[str, str] = {}
    for q in job.get("guided_form") or []:
        if q.get("op_labels") and q["key"] in answers:
            out.update(_by_answer(q, q["op_labels"], answers[q["key"]]) or {})
    return out


def op_qty(job: dict, op: dict, qty: float, answers: Optional[dict]) -> float:
    """The quantity one operation is priced at (`qty_from`, catalogue Wave C).

    The job's quantity unless the operation says otherwise: once per job, k x
    the square root of the job's quantity, or a second number on the form —
    at the question's default while it is unanswered, which is what the band
    was checked at. The arithmetic is `services.op_quantity.op_qty`, the one
    implementation the generator, its harness and its checks use too.
    """
    rule = op.get("qty_from") or ""
    key = op_quantity.source_question(rule)
    if key is None:
        return op_quantity.op_qty(rule, qty)
    q = next((x for x in job.get("guided_form") or [] if x["key"] == key), {})
    return op_quantity.op_qty(rule, qty, (answers or {}).get(key), q.get("default"),
                              parse=parse_number)


def _added_operations(job: dict, answers: dict) -> tuple[set, set, list]:
    """Operations that exist only for an answer (`adds`), and which are in.

    The reverse of `drops`: a gate on a fence, an old surface to break out
    under new paving, a 24-hour standby on a winter service. Such an
    operation is skipped unless the answer that adds it was given — the
    default answer may not add anything (`schema.validate_questions`), so a
    form left at its defaults prices exactly what the market band was
    checked at. Returns the gated keys, the added keys and the questions
    that added something (for `answers_applied`).
    """
    gated: set[str] = set()
    added: set[str] = set()
    priced: list[str] = []
    for q in job.get("guided_form") or []:
        table = q.get("adds") or {}
        for keys in table.values():
            gated.update(keys)
        if not table or q["key"] not in answers:
            continue
        keys = _by_answer(q, table, answers[q["key"]])
        if keys:
            added.update(keys)
            priced.append(q["key"])
    return gated, added, priced


@lru_cache(maxsize=1)
def catalogue() -> dict:
    """Loaded once per process. It is a static asset, not per-request data."""
    with CATALOGUE_PATH.open(encoding="utf-8") as fh:
        return json.load(fh)


# German collation for sorting: without this, Ä/Ö/Ü sort after Z and
# "Möbel montieren" lands below "TV-Wandhalterung".
_FOLD = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "s",
                       "Ä": "A", "Ö": "O", "Ü": "U"})

# The trades the picker offers, and the order it offers them in.
#
# The catalogue holds 25 trades and 526 job types. A trade that is not in
# this list is hidden rather than removed: their jobs stay in the file, keep their prices,
# and `get_job` still resolves them, so an estimate or quote that already cites
# one goes on working and reprints correctly. Only the picker is narrowed.
#
# Widening this list is the whole change needed to offer a trade again.
# Reinigung last, deliberately. The picker draws these four-then-three, and
# cleaning is the one a tradesperson reaches for least often — it belongs at the
# end of the second row rather than in the middle of it.
OFFERED_TRADES = (
    "maler", "fliesen", "elektrik", "sanitaer", "garten", "montage", "reinigung",
    # Each has its own hourly rates in the catalogue, and since catalogue
    # Wave C every Dach and Heizung template asks its own price drivers and
    # names its market sources in `sources` (geb-17). Not every band is
    # sourced in both countries — `confidence` says where it is not. The
    # trades below these (one to three jobs each) stay hidden: a trade card
    # that opens onto one template promises a calculator that is not there.
    "boden", "fenster", "dach", "heizung",
    # Catalogue Wave D (inn-01, svc-17, mon-10): the size rule above gives way
    # to the forms. Every job these offer asks at least two price drivers and
    # names a dated source (`sources`); `confidence` says where a band rests
    # on one page or one country. Polster stays hidden: one template is still
    # a card onto a single calculator. Küche too: its two jobs were folded
    # into `montage.kueche` (`superseded_by`).
    "trockenbau", "maurer", "abriss", "tischler", "umzug",
    # Catalogue Wave E merge: three trades whose jobs now carry sourced bands.
    # Gerüst: the Fassadengerüst (meister-job DE, expert-zoom AT), which the
    # Maler façade quotes price at its rate (P06). Solar: the PV roof (42watt,
    # infina) and, Germany only, the battery retrofit (ADAC) and PV cleaning
    # (42watt) (P09b). Gutachter: the Bauschadengutachten (meister-job) and,
    # Germany only, the iSFP (42watt) (P12); the asbestos sampling has no band
    # and stays off the picker, but the asbestos notes now link to it.
    # Steinmetz is not a trade of its own: its Grabmal jobs price under Maurer.
    "geruest", "solar", "gutachter",
)

# What to call them. The catalogue keys are terse and `elektrik` is the trade
# where `Elektriker` is the person, so the label is not just the key title-cased.
#
# `montage` was "Montage / Allround" — the range rather than the word, because
# it covers four groups. On the picker that was a card 77.5 px wide holding a
# 17-character name with a slash in it: it wrapped to three lines and the slash
# orphaned. "Montage" is what the card can hold and what the trade is called.
TRADE_LABELS = {
    "maler": "Maler", "fliesen": "Fliesen", "elektrik": "Elektrik",
    "sanitaer": "Sanitär", "garten": "Garten", "montage": "Montage",
    "reinigung": "Reinigung",
    "boden": "Boden", "fenster": "Fenster", "dach": "Dach", "heizung": "Heizung",
    "trockenbau": "Trockenbau", "maurer": "Maurer", "abriss": "Abriss",
    "tischler": "Tischler", "umzug": "Umzug",
    "geruest": "Gerüst", "solar": "Photovoltaik", "gutachter": "Gutachter",
}


def jobs(*, trade: Optional[str] = None, group: Optional[str] = None,
         include_hidden: bool = False, country: Optional[str] = None) -> list[dict]:
    """Job types, narrowed to the trades on offer unless asked otherwise.

    `include_hidden` exists for the tools that must see everything — export,
    calibration, anything auditing the catalogue — so hiding a trade from the
    picker never quietly shrinks a report.
    """
    out = catalogue()["jobs"]
    if not include_hidden:
        # A job folded into another, or one without a sourced band yet
        # (`hidden`, Wave D), is off the picker even in an offered trade.
        out = [j for j in out if j["trade"] in OFFERED_TRADES and not j.get("hidden")]
    if country:
        # Wave D: a job priced for one country only (the German Zählerschrank
        # has no Austrian band) is not offered in the other.
        out = [j for j in out if priced_in(j, country)]
    if trade:
        out = [j for j in out if j["trade"] == trade]
    if group:
        out = [j for j in out if j["group"] == group]
    # Alphabetical by the label the pro reads, with umlauts folded so Ä sorts
    # with A rather than after Z. The file is stored in this order too, but
    # sorting here as well means a hand-edit to the JSON cannot quietly
    # reorder somebody's list.
    return sorted(out, key=lambda j: j["label_de"].translate(_FOLD).lower())


def priced_in(job: dict, country: str) -> bool:
    """Is this job offered in `country`: it has a band there, or the
    catalogue says it is offered without one (`offer_without_band`, a job no
    page of that country prices; the card then shows no market range)."""
    return bool(job.get("market_band_at" if country == "AT" else "market_band_de")
                or country in (job.get("offer_without_band") or ()))


def get_job(job_key: str) -> Optional[dict]:
    return next((j for j in catalogue()["jobs"] if j["key"] == job_key), None)


def rate_key(job: dict, op: dict) -> str:
    """The `pro_rates.key` this operation learns from: `{job_key}.{op_key}`.

    The catalogue does not carry rate keys — it is a physical model of hours
    and material, deliberately free of anyone's prices. The join to a
    business's own pricing is made here, by convention.

    Scoped to the job, not the trade. It used to be `{trade}.{op_key}`, and 69
    of those keys were shared by 104 of the 149 jobs with different units and
    a different amount of work behind one unit: `sanitaer.montage` is 0.5-1 h
    per tap (79.99 EUR) and 10-18 h per bathroom (1,493.10 EUR), `garten.aushub`
    is per m² on a patio and per pool on a pool. One accepted bathroom then priced the next WC swap
    at 3,791 instead of 426 EUR, and one pool made a patio eleven times dearer.
    A business's price for "Montage" only means something for the job it was
    charged on.

    Two keys stay trade-wide on purpose, because they are the same thing on
    every job of the trade: the setup line at the hourly rate
    (`setup_rate_key`) and the disposal lump sum (`disposal_rate_key`).
    """
    return f"{job['key']}.{op['key']}"


def rate_trade(job: dict) -> str:
    """The trade whose hourly rate prices this job.

    Usually the job's own trade. A job may name another (`rate_trade`, e.g.
    "glaser" inside Fenster, "garten_pflege" / "galabau" inside Garten) when
    the catalogue carries a rate under that key; a key the catalogue has no
    rate for falls back to the trade, so a half-exported catalogue cannot
    leave a job without a rate. The same key scopes the trade-wide learned
    rates, so a Glaser Stundensatz never learns into `fenster.stundensatz`.
    """
    rt = job.get("rate_trade")
    if rt:
        rates = catalogue().get("hourly_rates") or {}
        if any(rt in (rates.get(c) or {}) for c in ("AT", "DE")):
            return rt
    return job["trade"]


def _hourly_band(cat: dict, country: str, job: dict) -> tuple[float, float]:
    table = cat["hourly_rates"][country]
    pair = table.get(rate_trade(job)) or table[job["trade"]]
    return _rng(pair)


def setup_rate_key(job: dict) -> str:
    """The hourly rate of the trade, shared by every job's setup line."""
    return f"{rate_trade(job)}.stundensatz"


def disposal_rate_key(job: dict) -> str:
    """The disposal lump sum, priced from the tonnage on every job."""
    return f"{rate_trade(job)}.entsorgung"


def min_callout_rate_key(job: dict) -> str:
    """The Mindesteinsatz line's key. Deliberately not in `rate_key_index`:
    a top-up to a minimum is not a price for any work, so it never teaches."""
    return f"{rate_trade(job)}.mindesteinsatz"


def container_rate_key(size: str) -> str:
    """The container line's key, by size. Never learned (not in the index)."""
    return f"container.{size}"


def never_learned(key: Optional[str]) -> bool:
    """Keys of lines that are not a price for work and must never teach a
    rate, whatever else claims them (a quote template line, say): the
    Mindesteinsatz top-up, the container, fixed fees."""
    if not key:
        return False
    if key.endswith(".mindesteinsatz") or key.startswith("container."):
        return True
    job_key, _, op_key = key.rpartition(".")
    job = get_job(job_key) if job_key else None
    if job:
        op = next((o for o in job["operations"] if o["key"] == op_key), None)
        if op is not None and op.get("fee_net") is not None:
            return True
    return False


def printed_cents(ln: dict) -> int:
    """A line's total in whole cents as the document prints it:
    qty x (1 + waste) x unit price, rounded half up — what the `quote_lines`
    trigger stores (numeric `round(..., 2)`).

    Integer arithmetic (qty in thousandths, price in cents, waste in
    ten-thousandths) so the card (estimateCardLogic.printedCents) gets the
    same cent on every input; float rounding put the two a cent apart.
    """
    q = int(round(float(ln["qty"]) * 1000))
    w = int(round((1 + float(ln.get("waste_factor") or 0)) * 10000))
    c = int(round(float(ln["unit_price"]) * 100))
    p = q * w * c                      # in units of 1e-7 cents
    sign = -1 if p < 0 else 1
    return sign * ((abs(p) + 5_000_000) // 10_000_000)


def printed_net(lines) -> float:
    """What these lines come to on the document, to the cent."""
    return sum(printed_cents(ln) for ln in lines) / 100


def hours_factor(job: dict, country: str) -> float:
    """The job's per-country factor on all its hours (JobType.hours_factor)."""
    return float((job.get("hours_factor") or {}).get(country, 1.0))


def material_for(op: dict, country: str):
    """An operation's material per unit in `country` (`material_by_country`)."""
    return (op.get("material_by_country") or {}).get(country) or op["material_per_unit"]


def norm_unit(unit) -> str:
    """A unit in one spelling, so `m²` and `m2`, `Stk` and `pcs` compare equal."""
    u = str(unit or "").strip().lower().replace("²", "2").replace("³", "3")
    return {"pcs": "stk", "stück": "stk", "st": "stk", "st.": "stk",
            "pauschal": "psch", "pausch": "psch", "pauschale": "psch"}.get(u, u)


def _qty_places(unit) -> int:
    """Decimals a line's quantity keeps: 35 m² are 0.35 x 100 m², 12.5 m²
    0.125, so that unit takes the three places `quote_lines.qty` stores."""
    return 3 if norm_unit(unit) == "100 m2" else 2


@lru_cache(maxsize=1)
def rate_key_index() -> dict:
    """Every rate key the estimator can write, with its unit, job and trade.

    What learning checks a quote line against: a key the catalogue does not
    produce (a pre-083 `{trade}.{op}` key, a hand-typed one) or a line whose
    unit was edited away from the catalogue's is not evidence about this rate.
    Hidden trades included — a quote that cites one still teaches.
    """
    out: dict[str, dict] = {}
    for job in catalogue()["jobs"]:
        rt = rate_trade(job)
        out[setup_rate_key(job)] = {"unit": "h", "job": None, "trade": rt}
        out[disposal_rate_key(job)] = {"unit": "psch", "job": None, "trade": rt}
        for op in job["operations"]:
            rk = rate_key(job, op)
            has_labour = any(op["hours_per_unit"])
            entry = {"unit": op["unit"], "job": job["key"], "trade": job["trade"]}
            if has_labour:
                out[rk] = entry
            if any(op["material_per_unit"]):
                out[rk if not has_labour else f"{rk}.material"] = entry
    return out


def _optional_lines(job: dict, country: str, want_tier: int, added: set,
                    inactive: set, qty: float, answers: dict, rates: dict, cat: dict,
                    h_mid: float, notdienst: float, up: tuple, mat: tuple,
                    cal: float, scoped: Optional[dict] = None,
                    raw: Optional[tuple] = None,
                    labels: Optional[dict] = None,
                    region: Optional[str] = None) -> list[dict]:
    """The optional operations no answer added, as unticked positions (E24).

    The same arithmetic as a priced line in `estimate` — the catalogue mid
    rate (or the operation's own trade rate, or the business's own rate for
    the key), the answers' uplift unless `uplift_exempt`, the Notdienst
    factor, the business's speed — and nothing that is per quote: the
    catalogue gives an optional operation no debris, fee or container
    (tools/catalogue/recur.py checks it). Labour and material are separate
    lines, as everywhere else.
    """
    out: list[dict] = []
    for op in job["operations"]:
        if not op.get("optional") or op["key"] in added or op["key"] in inactive:
            continue
        if TIER_ORDER.get(op.get("tier_min", "basic"), 0) > want_tier:
            continue
        oq = op_qty(job, op, qty, answers)
        if oq <= 0:
            continue
        hf = 1.0 if op.get("sourced_hours") else hours_factor(job, country)
        hpu = tuple(h * hf for h in _rng(op["hours_per_unit"]))
        mpu = _rng(material_for(op, country))
        exempt = bool(op.get("uplift_exempt"))
        op_rate = _op_trade_rate(cat, country, op, region)
        nd = 1.0 if (exempt or op.get("weekday_rate")) else notdienst
        # Wave E P03: an answer's range scoped to this operation (`_scoped`).
        s_up = ((scoped or {}).get("uplift") or {}).get(op["key"])
        s_mat = ((scoped or {}).get("material_uplift") or {}).get(op["key"])
        o_up = _scoped(raw[0], s_up, None, MAX_UPLIFT) if s_up else up
        o_mat = _scoped(raw[1], s_mat, 0.0, None) if s_mat else mat
        rk = rate_key(job, op)
        label = (labels or {}).get(op["key"]) or op["label_de"]
        base = {"is_optional": True, "is_selected": False, "qty": round(float(oq), _qty_places(op["unit"])),
                "unit": op["unit"], "rate_source": "catalogue", "optional_op": op["key"]}
        if any(hpu):
            lab_up = _mid(exempt_up(op, s_up)) if exempt else (o_up[0] + o_up[1]) / 2 * nd
            own = _own_rate(rates, rk, op["unit"], [])
            price = (own * lab_up if own is not None
                     else _mid(hpu) * lab_up * (op_rate if op_rate is not None else h_mid))
            out.append({**base, "kind": op["kind"] if op["kind"] in ("labor", "travel") else "labor",
                        "description": label, "waste_factor": 0.0,
                        "unit_price": round(price * cal, 2), "uplift": round(lab_up * cal, 4),
                        "rate_key": rk, "rate_source": "pro" if own is not None else "catalogue"})
        if any(mpu):
            mk = rk if not any(hpu) else f"{rk}.material"
            mat_up = (o_mat[0] + o_mat[1]) / 2
            own = _own_rate(rates, mk, op["unit"], [])
            out.append({**base, "kind": "material",
                        "description": label if not any(hpu)
                        else f"{label} — Material",
                        "waste_factor": float(op.get("waste_factor") or 0),
                        "unit_price": round((own if own is not None else _mid(mpu)) * mat_up, 2),
                        "uplift": round(mat_up, 4), "rate_key": mk,
                        "rate_source": "pro" if own is not None else "catalogue"})
    for i, ln in enumerate(out, start=1):
        ln["position"] = i
    return out


def _own_rate(rates: dict, key: str, unit: str, refused: list) -> Optional[float]:
    """The business's own base rate for `key`, if it may price a line in `unit`.

    `rates` values are either a bare amount (unit unknown, trusted) or a
    mapping with `amount` and `unit` as `pro_rates` stores them. A rate whose
    unit differs from the line's is refused and reported, never applied: a
    price per m² on a line counted per piece is not a price, it is a typo
    waiting to be sent.
    """
    val = rates.get(key)
    if val is None:
        return None
    if isinstance(val, dict):
        amount = parse_number(val.get("amount"))
        have = val.get("unit")
        if have and norm_unit(have) != norm_unit(unit):
            refused.append(key)
            return None
    else:
        amount = parse_number(val)
    if amount is None or amount < 0:
        return None
    return amount


def qty_question(job: dict) -> Optional[dict]:
    """The guided-form question that sets the quantity, if there is one.

    Only a question measured in the job's own unit can be the quantity. Several
    jobs ask for something else that scales the work — cable run in lfm for a
    socket priced per Stk, bathroom area for a full refit priced per job — and
    treating those as the quantity would quote six outdoor sockets when the
    customer asked for one six metres away. Those answers are recorded and
    shown, but they do not multiply anything: the catalogue has a single
    quantity axis per job and pretending otherwise would be arithmetic the
    coefficients cannot support.
    """
    for q in job.get("guided_form") or []:
        if q.get("affects") == "qty" and (q.get("unit") or "") == job["unit"]:
            return q
    return None


def _rng(pair) -> tuple[float, float]:
    return float(pair[0]), float(pair[1])


def _mid(pair) -> float:
    return (float(pair[0]) + float(pair[1])) / 2


# A quantity may arrive as a number or as whatever the pro typed. Both are
# normal: the guided form posts JSON, but the field is free text and this is
# a German-language product.
_THOUSANDS = re.compile(r"^\d{1,3}(\.\d{3})+$")


def parse_number(val) -> Optional[float]:
    """A number from a person, or None.

    German writes 12,5 where English writes 12.5, and the pro typing into a
    German form types the comma. `float("12,5")` raises, the old code caught
    the exception and moved on, and the estimate quietly fell back to the
    job's typical size — 57.5 m² for a 12.5 m² room, a quote three times the
    work described, with `qty_source` still reporting "answer". A wrong
    number that announces itself is a nuisance; a wrong number wearing the
    right label is how a pro loses money on a job.

    The rules, in order, because "1.234" is genuinely ambiguous:
      · both separators present → the last one is the decimal point
      · only dots, in groups of three → thousands ("1.234" is 1234)
      · a lone comma → decimal ("12,5" is 12.5)

    Booleans are rejected outright. `float(True)` is 1.0, so a checkbox
    posted into a quantity field used to quote a one-square-metre job.
    """
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        return v if math.isfinite(v) else None
    if not isinstance(val, str):
        return None
    t = val.strip().replace("\u00a0", "").replace(" ", "")
    if not t:
        return None
    if "," in t and "." in t:
        dec = max(t.rfind(","), t.rfind("."))
        t = t[:dec].replace(",", "").replace(".", "") + "." + t[dec + 1:]
    elif _THOUSANDS.match(t):
        t = t.replace(".", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        v = float(t)
    except (TypeError, ValueError):
        return None
    # Rejected rather than passed on: `resolve_qty`'s `v > 0` lets +inf
    # through, and an infinite quantity produced either a crash in the debris
    # rounding or a JSON body containing the literal `Infinity`, which most
    # parsers refuse.
    return v if math.isfinite(v) else None


# The same range services/calibration.py enforces; imported by value rather
# than from that module to avoid a cycle, and asserted equal by the tests.
HOURS_FACTOR_CLAMP = (0.5, 2.0)


def _clamp_factor(val) -> float:
    """A usable hours factor, whatever arrived."""
    v = parse_number(val)
    if v is None:
        return 1.0
    return min(max(v, HOURS_FACTOR_CLAMP[0]), HOURS_FACTOR_CLAMP[1])


def _clamp_hourly(pair):
    """A caller's (low, high) rate pair, ordered and finite, or None.

    An inverted pair produced an estimate whose low exceeded its high, which
    every downstream consumer reads as a range.
    """
    if pair is None:
        return None
    try:
        lo, hi = parse_number(pair[0]), parse_number(pair[1])
    except (TypeError, IndexError, KeyError):
        return None
    if lo is None or hi is None or lo < 0 or hi < 0:
        return None
    return (min(lo, hi), max(lo, hi))


def as_bool(val) -> bool:
    """A yes/no from an answer that may be a string.

    `survey()` declares this question as `type: bool` and its own note rule
    keys off the *string* "True", so string booleans are expected here — and
    `notes_for` handles them. `estimate` did not: it tested truthiness, and
    every non-empty string is truthy, so an answer of "false" or "nein"
    switched the Notdienst rate on. Ninety per cent added to the low end of a
    quote because the customer said no.
    """
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.strip().lower() in {"true", "yes", "y", "ja", "1", "on"}
    return bool(val)


def _norm_choice(val) -> str:
    """A catalogue choice key from an answer, forgiving of case and padding.

    A value round-tripped through a store that trims or upper-cases used to
    stop matching and silently priced as an ordinary weekday.
    """
    return str(val or "").strip().lower()


def notdienst_slot(job: dict, answers: Optional[dict]) -> Optional[str]:
    """Which Notdienst slot the answers ask for, or None on a weekday.

    Only on a job the catalogue marks `emergency_capable`. "abend" is a slot
    only when the catalogue prices it (`notdienst_factors`); without that
    table an evening costs what it always has, i.e. nothing extra here.
    """
    if not job.get("emergency_capable"):
        return None
    answers = answers or {}
    zeit = _norm_choice(answers.get("zeit"))
    if zeit in NOTDIENST_SLOTS:
        return zeit
    if as_bool(answers.get("emergency")):
        return NOTDIENST_DEFAULT_SLOT
    return None


def notdienst_factor(cat: dict, country: str, job: dict,
                     slot: Optional[str]) -> tuple[float, Optional[tuple[float, float]]]:
    """The Notdienst factor for `slot`, as (mid, (lo, hi) or None).

    From `notdienst_factors[country][slot]` when the catalogue has it (AK
    Wien 2026 Installateur: 20:00 x1.97, Sunday x2.23 the weekday rate; see
    rates-01/rates-04). Without the table the factor is today's: the flat
    `hourly_notdienst` over the trade's weekday rate, mid to mid, and only for
    "nacht_sonntag" — an evening was never a Notdienst before the table
    existed, and a catalogue without it must price exactly as before.
    Never below 1: a call-out out of hours is not cheaper.
    """
    if not slot:
        return 1.0, None
    table = (cat.get("notdienst_factors") or {}).get(country) or {}
    # Wave E P03 (elektrik-05): the trade's own row first, where a source
    # prices that trade apart (`notdienst_factors_by_trade[country][rate
    # trade][slot]`, AT elektrik from elektroklar.at), else the shared one.
    by_trade = ((cat.get("notdienst_factors_by_trade") or {}).get(country) or {})
    pair = (by_trade.get(rate_trade(job)) or {}).get(slot) or table.get(slot)
    if pair:
        lo, hi = _rng(pair)
        lo, hi = max(min(lo, hi), 1.0), max(lo, hi, 1.0)
        return (lo + hi) / 2, (lo, hi)
    if slot != NOTDIENST_DEFAULT_SLOT:
        return 1.0, None
    nd = cat.get("hourly_notdienst", {}).get(country)
    if not nd:
        return 1.0, None
    f = max(_mid(nd) / _mid(_hourly_band(cat, country, job)), 1.0)
    return f, None


def min_callout(cat: dict, country: str, job: dict) -> Optional[float]:
    """The trade's minimum per call-out, net (mid of the catalogue's range).

    `min_callout_net[country][rate trade]`. None when the catalogue has no
    figure: then no Mindesteinsatz line is written, exactly as before the
    field existed.

    By the rate trade only (Wave E P03). It used to fall back to the job's
    trade, which no job needed until the montage floor arrived — and then
    `schluessel.tueroeffnung` (trade montage, rate trade schluessel) would
    have taken a handyman's minimum that AK Wien's Aufsperrdienst survey
    does not support. The merge counts the floor per rate trade too.
    """
    if job.get("no_min_callout"):
        return None  # rent, not a crew's day (roof audit: geruest.fahrgeruest)
    table = (cat.get("min_callout_net") or {}).get(country) or {}
    pair = table.get(rate_trade(job))
    if not pair:
        return None
    try:
        v = _mid(pair) if isinstance(pair, (list, tuple)) else float(pair)
    except (TypeError, ValueError, IndexError):
        return None
    return v if v > 0 else None


def container_price(cat: dict, country: str, size: str,
                    days=None) -> Optional[tuple[float, float, str]]:
    """One container: `per_container + days x per_day`, as (price, days, label).

    From `container_fee[country][size]` (KAEV Entgeltordnung 2026 for DE:
    7-10 m³ skip 148.36 per container plus 2.21 per day, tonnage on top). The
    days come from the operation (`disposal.days`), else from the fee entry
    (`days` / `default_days`), else 0 — the catalogue states no hire period
    and the estimator does not invent one. Values may be numbers or [lo, hi]
    ranges (mid used). None when the country has no entry for the size.
    """
    entry = ((cat.get("container_fee") or {}).get(country) or {}).get(size)
    if not isinstance(entry, dict):
        return None

    def _val(v) -> float:
        if isinstance(v, (list, tuple)):
            return _mid(v)
        n = parse_number(v)
        return n if n is not None else 0.0

    per = _val(entry.get("per_container"))
    per_day = _val(entry.get("per_day"))
    d = parse_number(days)
    if d is None:
        d = parse_number(entry.get("days", entry.get("default_days")))
    d = max(d or 0.0, 0.0)
    price = per + d * per_day
    if price <= 0:
        return None
    return price, d, entry.get("label_de") or CONTAINER_LABEL


def _notdienst_fee_priced(job: dict, country: str, want_tier: int,
                          dropped: set) -> bool:
    """Whether this job prices a Notdienst-Anfahrt fee in `country` once the
    Notdienst factor applies — an operation `estimate()` will price as a fee
    line with `only_if: "notdienst"`."""
    for op in job["operations"]:
        if (op.get("fee_net") is not None and op.get("only_if") == "notdienst"
                and TIER_ORDER.get(op.get("tier_min", "basic"), 0) <= want_tier
                and not op.get("optional") and op["key"] not in dropped
                and _fee_for(op, country)):
            return True
    return False


def _fee_for(op: dict, country: str) -> Optional[tuple[float, float]]:
    """An operation's fixed fee in `country`, net, or None (`fee_net`)."""
    fee = (op.get("fee_net") or {}).get(country)
    if not fee:
        return None
    try:
        if isinstance(fee, (list, tuple)):
            lo, hi = _rng(fee)
        else:
            lo = hi = float(fee)
    except (TypeError, ValueError, IndexError):
        return None
    return (lo, hi) if hi > 0 else None


def resolve_qty_detail(job: dict, answers: Optional[dict]) -> tuple[float, str]:
    """The quantity, and where it actually came from.

    The second half is the point. `qty_source` used to be derived from the
    shape of the job rather than from what happened — for any job with a
    quantity question it named that question whether it had been answered,
    left blank, or answered with something unusable.
    """
    answers = answers or {}
    q = qty_question(job)
    for key in ([q["key"]] if q else []) + ["qty"]:
        if key not in answers:
            continue
        v = parse_number(answers.get(key))
        if v is not None and v > 0:
            return v, key
    # Wave E P14-data-service: a quantity read off another answer when none
    # was given (`derive: {"qty_from_area": {condition answer: factor}}`).
    # A customer clearing a flat knows its m² of floor, not the m³ inside;
    # the factor per Füllgrad turns one into the other. Only when no quantity
    # was posted, so a typed m³ prices exactly as before.
    for q in job.get("guided_form") or []:
        per = (q.get("derive") or {}).get("qty_from_area")
        v = parse_number(answers.get(q["key"])) if per else None
        if v is None or v <= 0:
            continue
        cond = answers.get("condition")
        f = per.get(cond if cond in per else DEFAULT_ANSWER["condition"], per.get("*"))
        if f:
            return round(v * float(f), 2), q["key"]
    if job["band_basis"] == "total":
        return 1.0, "unit_job"
    return _mid(job["typical_size"]), "typical_size"


def _op_trade_rate(cat: dict, country: str, op: dict,
                   region: Optional[str] = None) -> Optional[float]:
    """The catalogue mid rate of the trade an OPERATION names (its own
    `rate_trade`, Wave C), or None for the job's rate.

    Not the job-level `rate_trade` (Wave B, `rate_trade(job)`), which picks
    the rate class of the whole job — glaser, garten_pflege, galabau — and
    which the setup merge and the Mindesteinsatz are counted per. This one
    prices a single line inside the job at another trade's rate: the tiler
    in a full bathroom is not priced at the plumber's rate, nor at the pro's
    own hourly; a learned rate for the line still prices it."""
    rt = op.get("rate_trade")
    pair = (cat["hourly_rates"].get(country) or {}).get(rt) if rt else None
    # The region factor (rates-06) applies to every catalogue rate, the other
    # trade's included; 1.0 without a region.
    return _mid(pair) * region_mod.factor(cat, country, region, rt) if pair else None
def derive_answers(job: dict, answers: dict, qty: float) -> dict:
    """The answers the catalogue derives from the quantity (`derive`).

    Wave C (mal-07): "Mehr als 0,5 m² befallen" was a separate tap that could
    disagree with the area typed above it, so a 0.4 m² job carried the
    critical containment note whenever the form posted its default. A
    question with `derive: {"qty_at_least": x}` is never asked; its answer is
    `qty >= x`, whatever was posted.
    """
    out = None
    for q in job.get("guided_form") or []:
        rule = q.get("derive") or {}
        if "qty_at_least" in rule:
            out = dict(answers) if out is None else out
            out[q["key"]] = qty >= float(rule["qty_at_least"])
    return answers if out is None else out


def resolve_qty(job: dict, answers: Optional[dict] = None) -> float:
    """Quantity from the answers, or the middle of the job's typical size.

    The fallback is the midpoint rather than the small end on purpose: an
    estimate that assumes the smallest plausible job flatters itself.
    """
    return resolve_qty_detail(job, answers)[0]


def _answer_or_default(job: dict, key: str, answers: Optional[dict]):
    if answers and key in answers and answers[key] is not None:
        return answers[key]
    q = next((q for q in job.get("guided_form") or [] if q["key"] == key), None)
    return q.get("default") if q else None


def estimate(job_key: str, answers: Optional[dict] = None, *, country: str = "AT",
             tier: str = "standard", hourly: Optional[tuple[float, float]] = None,
             rates: Optional[dict] = None,
             rate_overrides: Optional[dict] = None,
             calibration: Optional[dict] = None,
             qty_overrides: Optional[dict] = None,
             region: Optional[str] = None,
             crew: Optional[dict] = None,
             ek_prices: Optional[dict] = None) -> dict:
    """Estimate one job.

    `answers` are the guided-form values. `rates` maps a rate key (see
    `rate_key`) to the business's own EUR amount per unit — a bare number, or
    `{"amount", "unit"}` as `pro_rates` stores it — and overrides the
    catalogue default wherever it applies. A rate whose unit is not the
    line's is refused (`rates_refused`). It is a *base* rate — the price on
    an ordinary weekday job — and the condition, access, substrate and
    Notdienst uplift is applied on top of it exactly as on the catalogue
    figure. Each line reports that factor as `uplift`, which is what lets
    learning divide it back out.
    `calibration` is what this business's own finished jobs have shown about
    its speed — see
    `services.calibration` — and scales the hours, setup included, because a
    business that is a fifth slower is a fifth slower at unloading the van too.

    `qty_overrides` maps a rate key to the quantity the pro says that position
    actually is. The catalogue derives every position from one quantity axis —
    62 m² of wall means 62 m² of masking — and on a real job that is often
    wrong in one place: the floor is covered already, the ceiling is not being
    painted. Rather than force the pro to abandon the estimate, a position can
    be corrected in place.

    The correction is exact for the position and additive to the total: the
    line's own contribution is recomputed at its unit price and the difference
    applied to both ends of the range. It cannot be more precise than that —
    the range's ends come from a spread of hours, not from a spread of
    quantities — and pretending otherwise would invent a precision the
    coefficients do not have. `qty_adjusted` reports which keys moved so the
    screen can say so rather than quietly showing a different number.

    Keyed by rate key rather than by position index: checked across all 149
    job types, no estimate contains the same rate key twice, and an index
    shifts the moment an answer adds or drops an operation.

    `region` (rates-06, catalogue Wave D) is a key from `services/region.py`
    (AT-1 … AT-9, DE-0 … DE-9). It scales the catalogue hourly rate by the
    catalogue's `region_factors` and nothing else: the pro's own `hourly`
    and learned rates are their region already, and fees, material and
    disposal are not hourly. None (the default) is factor 1.0.

    `crew` (Wave E P03, calc_tool-08) maps a labour line's rate key to the
    rate class the pro gives it, "facharbeiter" or "helfer"; see
    `_apply_crew`. `ek_prices` (calc_tool-04) maps a material line's rate key
    to the business's Einkaufspreis, `{"ek": net per unit, "markup_pct": %}`;
    see `_apply_ek`. Both empty, the estimate is exactly what it was.
    """
    cat = catalogue()
    job = get_job(job_key)
    if not job:
        raise LookupError(f"Unknown job type: {job_key}")

    answers = answers or {}
    rates = rates or {}
    country = country if country in ("AT", "DE") else "AT"
    tier = tier if tier in TIER_ORDER else "standard"
    want_tier = TIER_ORDER[tier]

    mods = cat["modifiers"]
    # A job whose axis is "none" is never asked the question, so an answer for
    # it can only have come from a stale form or a hand-built request. It is
    # discarded rather than applied: a caller must not be able to add 75 % to a
    # job by posting a field the screen does not show.
    #
    # And no default stands in for it either (Wave C merge). The default used
    # to: a lock-out, a camera survey or a move was priced +12-25 % for
    # "renovierung_leer" (and +0.4-0.8 h setup where messy), a condition
    # nobody asked and nobody could answer. Without an axis the uplift is 0;
    # the catalogue folded the old default into those jobs' own hours
    # (tools/catalogue/axes.py `fold_none_axis_uplift`), so their prices
    # stand. `condition`/`access` come back None for such a job.
    has_cond = axis_for(job, "condition") is not None
    has_acc = axis_for(job, "access") is not None
    condition = answers.get("condition") if has_cond else None
    if has_cond and condition not in mods["condition_uplift"]:
        condition = DEFAULT_ANSWER["condition"]
    access = answers.get("access") if has_acc else None
    if has_acc and access not in mods["access_uplift"]:
        access = DEFAULT_ANSWER["access"]
    qty, qty_source = resolve_qty_detail(job, answers)
    posted = answers
    answers = derive_answers(job, answers, qty)
    # Sanitär audit: an answer another answer makes meaningless is not priced.
    answers = answer_match.without_ignored(job.get("guided_form"), answers)

    cond_up = _rng(mods["condition_uplift"][condition]) if has_cond else (0.0, 0.0)
    acc_up = _rng(mods["access_uplift"][access]) if has_acc else (0.0, 0.0)
    # Dusty work in an occupied flat needs protection and daily cleanup; a
    # service call does not. `messy` is the catalogue's declaration of which
    # this is, and 25 of the job types set it False.
    setup_add = (_rng(mods["condition_setup_add"][condition])
                 if has_cond and job.get("messy", True) else (0.0, 0.0))

    # What the rest of the form costs. Until now the answer was "nothing": the
    # estimator read quantity, condition, access and the Notdienst flag, so a
    # pro picking "Altbau, Leim- oder Kalkfarbe" as the substrate — which means
    # washing the whole wall down before a brush is lifted — was quoted the
    # price for an intact one. The catalogue now says what each answer costs
    # and this reads it. `variant_up` is the sum of what was answered.
    (variant_up, variant_mat, dropped, no_disposal,
     priced_answers, scoped) = _variant_effects(job, answers,
                                        {"condition": condition, "access": access})
    gated, added, adds_priced = _added_operations(job, answers)
    relabel = _op_labels(job, answers)
    debris_factor, debris_priced = _debris_effects(job, answers)
    adds_priced = adds_priced + [k for k in debris_priced if k not in adds_priced]
    # Not priced: what an answer removed, and what only another answer adds.
    # `dropped` stays the answers' removals, which is what the result reports.
    inactive = dropped | (gated - added)
    priced_answers = priced_answers + [k for k in adds_priced if k not in priced_answers]
    # A number that sets an operation's quantity (`qty_from`, Wave C) moved
    # the money when it was answered, so it is reported as applied rather
    # than recorded.
    priced_answers += sorted({k for op in job["operations"]
                              if (k := op_quantity.source_question(op.get("qty_from")))
                              and k in answers and op["key"] not in inactive
                              and k not in priced_answers})

    # Additive, never multiplicative. Stacking multipliers produced a 5.7x
    # worst case in v0 that no customer would have signed. The variant uplifts
    # join the same pool for the same reason, and the sum is clamped: the
    # honest worst case is an occupied Altbau up a narrow stair with the worst
    # substrate, and that is roughly 3x, not 6x.
    up_lo = min(1 + cond_up[0] + acc_up[0] + variant_up[0], MAX_UPLIFT)
    up_hi = min(1 + cond_up[1] + acc_up[1] + variant_up[1], MAX_UPLIFT)
    mat_lo = max(1 + variant_mat[0], 0.0)
    mat_hi = max(1 + variant_mat[1], 0.0)
    # Wave E P03: the pools before their clamp, for the operations an answer
    # scoped a range to (`_scoped`); every other operation uses the above.
    raw_up = (1 + cond_up[0] + acc_up[0] + variant_up[0],
              1 + cond_up[1] + acc_up[1] + variant_up[1])
    raw_mat = (1 + variant_mat[0], 1 + variant_mat[1])

    # The weekday base rate first, whoever sets it; Notdienst goes on top.
    # The catalogue's rate is the national one; the region factor (rates-06)
    # moves it to the region the work is in, before anything else uses it.
    region = region_mod.valid(region, country)
    region_factor = region_mod.factor(cat, country, region, rate_trade(job))
    trade_rate = tuple(r * region_factor for r in _hourly_band(cat, country, job))
    safe_hourly = _clamp_hourly(hourly)
    if safe_hourly:
        h_lo, h_hi = safe_hourly
        rate_basis = "pro"
    else:
        h_lo, h_hi = trade_rate
        rate_basis = "catalogue"
    # The Notdienst factor for the slot asked for (E2): per slot from
    # `notdienst_factors` where the catalogue has them, else the old ratio of
    # the flat Notdienst rate to the trade's weekday rate. It lands on the
    # catalogue's rate, the pro's own hourly and learned rates alike, and
    # every line carries it in `uplift` so that learning divides it out.
    slot = notdienst_slot(job, answers)
    notdienst, notdienst_band = notdienst_factor(cat, country, job, slot)
    emergency = notdienst > 1.0
    if emergency:
        h_lo, h_hi = h_lo * notdienst, h_hi * notdienst
        if rate_basis == "catalogue":
            rate_basis = "notdienst"
    # The base rate the lines are priced at; the factor rides in `uplift`.
    h_mid = ((safe_hourly[0] + safe_hourly[1]) / 2 if safe_hourly
             else _mid(trade_rate))

    work = [0.0, 0.0]
    # The part of `work` on operations exempt from every uplift (E8): travel,
    # workshop fabrication, report writing, scaffold rent. Kept apart so the
    # range applies the Notdienst factor to the rest only.
    work_exempt = [0.0, 0.0]
    # Wave C: hours priced at a rate other than the job's own Notdienst-
    # factored rate — another trade's (`rate_trade` on the operation) or the
    # weekday rate on a night call-out (`weekday_rate`) — and their money.
    work_alt = [0.0, 0.0]
    alt_eur = [0.0, 0.0]
    material = [0.0, 0.0]
    debris_kg = [0.0, 0.0]
    debris_types: set[str] = set()
    disposal = [0.0, 0.0]
    lines: list[dict] = []
    op_notes: list[str] = []
    # Fixed fees (`fee_net`) and containers, priced after the calibration:
    # neither is hours, so a slow business's speed factor must not touch them.
    fee_ops: list[tuple[dict, tuple[float, float]]] = []
    containers: dict[str, Any] = {}
    # What goes into the skips of each size: m³ for goods measured in m³, and
    # the mid weight of everything the container operations remove.
    skip_m3: dict[str, float] = {}
    skip_kg: dict[str, float] = {}
    # Loaded volume of goods measured in m³ that leave the site (svc-13).
    volume_m3 = 0.0

    def _line(**kw) -> None:
        kw.setdefault("waste_factor", 0.0)
        kw.setdefault("is_optional", False)
        kw.setdefault("is_selected", not kw["is_optional"])
        # The factor this line's unit price carries on top of its base rate:
        # condition, access and substrate answers (and, further down, the
        # business's measured speed). Stored on the quote line so that
        # learning can take it back out — see repositories/rates.py. Without
        # it an accepted Altbau price became the standard rate and the next
        # Altbau answer had nothing left to add.
        kw.setdefault("uplift", 1.0)
        kw["position"] = len(lines) + 1
        kw["unit_price"] = round(float(kw["unit_price"]), 2)
        kw["qty"] = round(float(kw["qty"]), _qty_places(kw.get("unit")))
        lines.append(kw)

    # Setup first: it is the position pros most often forget, and putting it at
    # the top of the quote is the point of separating it out at all.
    hf = hours_factor(job, country)
    setup_hf = 1.0 if job.get("setup_sourced") else hf
    setup = (float(job["setup_hours"][0]) * setup_hf + setup_add[0],
             float(job["setup_hours"][1]) * setup_hf + setup_add[1])
    refused: list[str] = []
    # The pro's own hourly for this estimate ("Mein Stundensatz", E12) is the
    # Stundensatz, so it prices the setup line ahead of a learned one: the
    # card shows the figure it is priced at and the two must not disagree.
    setup_rate = (None if safe_hourly
                  else _own_rate(rates, setup_rate_key(job), "h", refused))
    # The setup line is billed in hours, so the Notdienst factor is the whole
    # of its uplift: 142.50 on a night call-out is 90.00 x 1.583, and learning
    # takes the 90.00.
    # Except where a Notdienst-Anfahrt fee is priced for this job: the setup
    # line includes the drive, and that fee is the night premium on the
    # call-out. Both would charge the night twice for one journey, so with
    # the fee the setup stays at the weekday rate and the factor applies to
    # the labour lines only. Without one (DE) the setup carries the factor.
    setup_factor = (1.0 if emergency and _notdienst_fee_priced(
        job, country, want_tier, inactive) else notdienst)
    # A job may name its own setup wording (geb-18): a workshop, a desk or a
    # drained heating system is not "Schutzmaßnahmen".
    # Sanitär audit: a job whose visit is a line of its own (a flat fee for
    # the drive) has no setup hours, and "0 h" is not a position on a quote.
    if _mid(setup) > 0:
        _line(
            kind="labor", description=job.get("setup_label_de") or SETUP_LABEL,
            qty=_mid(setup), unit="h",
            unit_price=(setup_rate if setup_rate is not None else h_mid) * setup_factor,
            uplift=setup_factor, rate_key=setup_rate_key(job),
            rate_source="pro" if setup_rate is not None else rate_basis,
            line_role=ROLE_SETUP)

    for op in job["operations"]:
        if TIER_ORDER.get(op.get("tier_min", "basic"), 0) > want_tier:
            continue
        # `optional` is skipped by backend/tools/catalogue/engine.py, which is
        # the harness this module's docstring says it must stay identical to.
        # This filter was missing, so an optional operation would have been
        # priced into the total here and excluded there — the validation would
        # have gone on passing while the app quoted something else. The
        # shipped catalogue has no optional operations today, which is exactly
        # why the drift was invisible.
        # Unless an answer adds it (`adds`, Wave C): then it is priced like
        # any other operation, as in the service variant of `adds`.
        if op.get("optional") and op["key"] not in added:
            continue
        # An answer can remove an operation outright. "Belag wird beigestellt"
        # means the customer is buying the tiles, "Grünschnitt verbleibt vor
        # Ort" means nobody is paying a tip fee. Both were already printed on
        # the quote as assumptions while the total went on containing the cost
        # they said was not there.
        if op["key"] in inactive:
            continue
        oq = op_qty(job, op, qty, answers)
        if oq <= 0 and op.get("fee_net") is None:
            continue

        # A fixed fee per quote (`fee_net`, e.g. the Notdienst-Anfahrt): one
        # line at qty 1, never x the job's quantity, and only when its
        # condition holds. An `only_if: "notdienst"` fee is a night/evening
        # fee, so a weekday quote carries no line, and a country without a
        # fee (DE has none) carries none either.
        if op.get("fee_net") is not None:
            if op.get("only_if") == "notdienst" and not emergency:
                continue
            fee = _fee_for(op, country)
            if fee:
                fee_ops.append((op, fee))
                op_notes += op.get("note_keys") or []
            if not any(op["hours_per_unit"]) and not any(op["material_per_unit"]):
                continue
        elif op.get("only_if") == "notdienst" and not emergency:
            continue

        op_hf = 1.0 if op.get("sourced_hours") else hf
        hpu = tuple(h * op_hf for h in _rng(op["hours_per_unit"]))
        mpu = _rng(material_for(op, country))
        dpu = _rng(op["debris_kg_per_unit"])
        waste = float(op.get("waste_factor") or 0)
        # A fee operation that also carries hours, at a quantity of 0.
        if oq <= 0:
            continue
        # Wave C (Sanitär): the operation's own rate — another trade's
        # catalogue rate (the operation's `rate_trade`, not the job's) — and
        # no Notdienst factor on work done the next working day.
        op_rate = _op_trade_rate(cat, country, op, region)
        op_nd = 1.0 if op.get("weekday_rate") else notdienst
        # E8: travel and off-site work (workshop, office, scaffold rent) is not
        # harder in an occupied Altbau up a narrow stair, and the drive is not
        # longer at night. `uplift_exempt` takes such an operation out of the
        # condition, access, answer and Notdienst uplifts alike.
        exempt = bool(op.get("uplift_exempt"))
        # Wave E P03: plus what an answer scoped to this operation alone.
        s_up = scoped["uplift"].get(op["key"])
        s_mat = scoped["material_uplift"].get(op["key"])
        o_up = _scoped(raw_up, s_up, None, MAX_UPLIFT) if s_up else (up_lo, up_hi)
        o_mat = _scoped(raw_mat, s_mat, 0.0, None) if s_mat else (mat_lo, mat_hi)
        op_lo, op_hi = exempt_up(op, s_up) if exempt else o_up

        w_lo, w_hi = oq * hpu[0] * op_lo, oq * hpu[1] * op_hi
        work[0] += w_lo
        work[1] += w_hi
        if op_rate is not None or op.get("weekday_rate"):
            f = 1.0 if exempt else op_nd
            r = op_rate if op_rate is not None else h_mid
            work_alt[0] += w_lo
            work_alt[1] += w_hi
            alt_eur[0] += w_lo * r * f
            alt_eur[1] += w_hi * r * f
        elif exempt:
            work_exempt[0] += w_lo
            work_exempt[1] += w_hi
        # Waste applies to material only. Nobody buys 8% more labour.
        material[0] += oq * mpu[0] * (1 + waste) * o_mat[0]
        material[1] += oq * mpu[1] * (1 + waste) * o_mat[1]

        # Green waste that stays on site, spoil that stays on the plot: the
        # work of gathering it still happens, the tip fee does not. The note
        # attached to these answers has always said "der Entsorgungsanteil
        # entfällt"; until now only the note said it.
        d_lo, d_hi = ((0.0, 0.0) if op["key"] in no_disposal
                      else (oq * dpu[0] * debris_factor[0],
                            oq * dpu[1] * debris_factor[1]))
        debris_kg[0] += d_lo
        debris_kg[1] += d_hi
        if d_hi:
            debris_types.add(op.get("debris_type", "bauschutt"))
        # Not all debris costs the same to be rid of: excavated soil is a
        # fraction of Bauschutt, Sperrmüll is a multiple of it.
        # `disposal.type` names the waste stream where the catalogue states
        # one (E11: baumischabfall, altholz_a4, ...); `debris_type` otherwise.
        disp_spec = op.get("disposal") if isinstance(op.get("disposal"), dict) else {}
        dtype = disp_spec.get("type") or op.get("debris_type", "bauschutt")
        rate = _rng(cat["disposal_per_tonne"][country].get(
            dtype, cat["disposal_per_tonne"][country]["bauschutt"]))
        disposal[0] += d_lo / 1000 * rate[0]
        disposal[1] += d_hi / 1000 * rate[1]
        # A container, once per quote whatever number of positions fill it.
        # Only for debris that actually leaves the site.
        if disp_spec.get("container") and d_hi > 0:
            size = str(disp_spec["container"])
            priced = container_price(cat, country, size, disp_spec.get("days"))
            if priced:
                if size not in containers or priced[0] > containers[size][0]:
                    containers[size] = priced
                skip_kg[size] = skip_kg.get(size, 0.0) + (d_lo + d_hi) / 2
                if norm_unit(op["unit"]) == "m3":
                    skip_m3[size] = skip_m3.get(size, 0.0) + qty
        if d_hi > 0 and norm_unit(op["unit"]) == "m3":
            volume_m3 += qty

        op_notes += op.get("note_keys") or []

        # An operation can carry both hours and material — laying turf is
        # labour at 0.03 h/m² and turf at 6-11 EUR/m² in the same line of the
        # catalogue. Those become two positions, because Verschnitt applies to
        # the turf and not to the labour, and because a customer reading
        # "Rollrasen verlegen 2,27 EUR/m²" would rightly ask where the grass
        # is. Folding them into one price hid 1,800 EUR on a 300 m² lawn.
        rk = rate_key(job, op)
        label = relabel.get(op["key"]) or label_for(op, country)
        kind = op["kind"] if op["kind"] in ("labor", "material", "travel") else "other"
        has_labour = any(hpu)
        has_material = any(mpu)

        if has_labour:
            own = _own_rate(rates, rk, op["unit"], refused)
            # The uplift is carried in the unit price, not applied later. A
            # position that reads 0.07 h/m² on a job quoted at 0.10 h/m² is a
            # position the customer can argue down to the wrong number.
            #
            # And it is applied to the business's own rate exactly as to the
            # catalogue's. An own rate is a base price — what this business
            # charges per m² on an ordinary job — so an occupied Altbau up a
            # narrow stair costs that business more too. Using the own rate
            # as-is meant that from the first accepted quote on, the answers
            # the form presents as the biggest price levers moved nothing but
            # the setup hours.
            #
            # The Notdienst factor joins it for the same reason: it is a price
            # on top of the base, on the catalogue's rate and the pro's alike.
            lab_up = (op_lo + op_hi) / 2 if exempt else (o_up[0] + o_up[1]) / 2 * op_nd
            _line(kind=kind if kind != "material" else "labor",
                  description=label, qty=oq, unit=op["unit"],
                  unit_price=(own * lab_up if own is not None
                              else _mid(hpu) * lab_up
                              * (op_rate if op_rate is not None else h_mid)),
                  uplift=lab_up, rate_key=rk,
                  rate_source="pro" if own is not None else "catalogue",
                  # Workshop labour is no § 35a work (tax_rules.is_offsite).
                  **({"offsite": True} if op.get("offsite") else {}))

        if has_material:
            mat_rk = rk if not has_labour else f"{rk}.material"
            own = _own_rate(rates, mat_rk, op["unit"], refused)
            mat_up = (o_mat[0] + o_mat[1]) / 2
            _line(kind="material",
                  description=label if not has_labour
                  else f"{label} — Material",
                  qty=oq, unit=op["unit"],
                  # Same rule as labour: the uplift rides in the unit price, so
                  # the positions the pro sends add up to the total the app
                  # showed them — on an own rate as on the catalogue's.
                  unit_price=(own * mat_up if own is not None
                              else _mid(mpu) * mat_up),
                  uplift=mat_up, waste_factor=waste, rate_key=mat_rk,
                  rate_source="pro" if own is not None else "catalogue")

    # The business's own measured speed, applied last and to everything. It
    # multiplies hours, never the rate: a business that runs long has a time
    # problem, and inflating its hourly rate to compensate would hide that
    # behind a number the customer compares against competitors.
    # Clamped here as well as in services/calibration.py. That module
    # documents CLAMP = (0.5, 2.0) as the range beyond which a factor is a
    # data problem rather than a slow tradesperson — but this line re-derived
    # the number from a plain dict, so any caller building that dict itself
    # bypassed the guard entirely. -1.0 produced a negative total with the
    # low above the high; NaN produced a quote of NaN; 100.0 produced 68,460.
    # The `or 1.0` also silently promoted a legitimate 0.0 to 1.0 while
    # reporting the estimate as uncalibrated.
    cal = _clamp_factor((calibration or {}).get("hours_factor"))
    if cal != 1.0:
        setup = (setup[0] * cal, setup[1] * cal)
        work = [work[0] * cal, work[1] * cal]
        work_exempt = [work_exempt[0] * cal, work_exempt[1] * cal]
        work_alt = [work_alt[0] * cal, work_alt[1] * cal]
        alt_eur = [alt_eur[0] * cal, alt_eur[1] * cal]
        for ln in lines:
            if ln["kind"] not in ("labor", "travel"):
                continue
            # The setup line is billed in hours, so the correction belongs in
            # its quantity. Scaling its rate instead would print an unchanged
            # 2.85 h beside an inflated hourly figure — the one place in the
            # quote where the customer can see the two and compare them.
            if ln.get("rate_key", "").endswith(".stundensatz") and ln["unit"] == "h":
                ln["qty"] = round(ln["qty"] * cal, 2)
            else:
                ln["unit_price"] = round(ln["unit_price"] * cal, 2)
                # Part of what the price carries on top of the base rate. A
                # slow business's accepted price learned as its base would
                # have the slowness applied a second time on the next quote.
                ln["uplift"] = ln["uplift"] * cal

    hours = (work[0] + setup[0], work[1] + setup[1])
    # E10: the range comes from one dimension, the hours, at one rate — the
    # pro's own or the regional mid, with the Notdienst factor on top. It used
    # to multiply the cheapest rate by the fastest hours and the dearest by the
    # slowest, which made it about 3x wide (median hi/lo 3.05 over 128 jobs)
    # and put its midpoint about 7 % above the positions the pro sends. A
    # business has one rate; the rate band is regional uncertainty, reported
    # apart in `hourly_used`.
    h_eff = h_mid * notdienst
    labour = tuple((work[i] - work_exempt[i] - work_alt[i]) * h_eff
                   + work_exempt[i] * h_mid + alt_eur[i]
                   + setup[i] * h_mid * setup_factor for i in (0, 1))
    total = (labour[0] + material[0] + disposal[0],
             labour[1] + material[1] + disposal[1])

    container = (None if debris_types == {"sperrmuell"} and volume_m3 <= 3
                 and debris_kg[1] <= BULKY_BY_VAN_KG
                 else _container(debris_kg[1], volume_m3))
    if disposal[1] > 0:
        _line(kind="other",
              description=(DISPOSAL_WEIGHT_LABEL if containers
                           else DISPOSAL_SMALL_LABEL
                           if container is None
                           else DISPOSAL_LABEL),
              qty=1, unit="psch",
              unit_price=_mid(disposal), rate_key=disposal_rate_key(job),
              rate_source="catalogue")

    # E11: one container per quote, priced per container plus hire days. The
    # dearest if the job names several sizes: one skip goes to the site.
    container_line = None
    if containers:
        loads = {s: skip_load(cat, country, s, skip_m3.get(s, 0.0), skip_kg.get(s, 0.0))
                 for s in containers}
        size, (price, days, label) = max(
            containers.items(), key=lambda kv: kv[1][0] * skips_for(loads[kv[0]]))
        n = skips_for(loads[size])
        _line(kind="other", description=label, qty=n, unit="psch" if n == 1 else "Stk",
              unit_price=price, rate_key=container_rate_key(size),
              rate_source="catalogue", line_role=ROLE_CONTAINER,
              container_load=loads[size])
        # The text says what is priced: this many skips of 7-10 m³.
        container = "7 m³ Mulde" if n == 1 else "Mehrere Mulden oder Abrollcontainer"
        container_line = {"size": size, "days": days, "price": round(price, 2),
                          **({"count": n} if n > 1 else {})}
        total = (total[0] + price * n, total[1] + price * n)

    # Fixed fees, once each, at the middle of their range (one dimension:
    # the range's spread is the hours, not the fee).
    for op, fee in fee_ops:
        price = (fee[0] + fee[1]) / 2
        _line(kind="other", description=(label_for(op, country) if op.get("label_de")
                                         else NOTDIENST_FEE_LABEL),
              qty=1, unit=op.get("unit") or "psch", unit_price=price,
              rate_key=rate_key(job, op), rate_source="catalogue",
              line_role=(ROLE_NOTDIENST_FEE if op["key"] == "notdienst_anfahrt"
                         else ROLE_FEE))
        total = (total[0] + price, total[1] + price)

    # ── the pro's own unit prices, for this calculation only ──
    #
    # Applied here rather than through `rates` because `rates` is the business's
    # rate card — a standing figure, learned from accepted quotes or typed in
    # settings — and this is a price for one position on one job. Applied after
    # the lines exist, like the quantity corrections below, so it reaches every
    # line including the disposal one, which is priced from the tonne rate and
    # never consulted the rate card at all.
    repriced: list[str] = []
    # Wave E P03: the rate class and the Einkaufspreis first, so a unit price
    # the pro typed over either still wins below.
    total = _apply_crew(lines, crew, crew_ratio(cat, country, job), total)
    total = _apply_ek(lines, ek_prices, markup_pct(cat, country), total, repriced)
    for ln in lines:
        own = parse_number((rate_overrides or {}).get(ln["rate_key"]))
        if own is None or own < 0 or abs(own - ln["unit_price"]) < 1e-9:
            continue
        moved = ln["qty"] * (1 + ln["waste_factor"]) * (own - ln["unit_price"])
        ln["unit_price"] = round(own, 2)
        # `uplift` stays: the typed price is a price for this job, Altbau and
        # all, so learning from it must take the same factor out.
        ln["rate_source"] = "pro"
        total = (total[0] + moved, total[1] + moved)
        repriced.append(ln["rate_key"])

    # ── the pro's own quantities, where they disagree with the catalogue ──
    adjusted: list[str] = []
    for ln in lines:
        want = parse_number((qty_overrides or {}).get(ln["rate_key"]))
        if want is None or want < 0 or abs(want - ln["qty"]) < 1e-9:
            continue
        moved = (want - ln["qty"]) * (1 + ln["waste_factor"]) * ln["unit_price"]
        ln["qty"] = round(want, 3)
        ln["qty_source"] = "pro"
        total = (total[0] + moved, total[1] + moved)
        adjusted.append(ln["rate_key"])
    # A corrected position must never drag the total below nothing.
    total = (max(total[0], 0.0), max(total[1], 0.0))

    # What the positions actually come to. It sits inside `total_net` but is
    # not its exact midpoint — a midpoint of products is not the product of
    # midpoints — and the caller is entitled to see both rather than be told
    # they are the same number.
    lines_net = sum(
        ln["qty"] * (1 + ln["waste_factor"]) * ln["unit_price"] for ln in lines)

    # ── E6: the minimum per call-out ──
    #
    # A single small job used to quote below what one visit costs (one
    # Rauchmelder 78 EUR net against about 167 for Anfahrt plus an hour, AK
    # Wien 2026). Where the catalogue states `min_callout_net` for the trade,
    # a visible "Mindesteinsatz" line tops the positions up to it. It is a
    # line, not a hidden floor, so the pro can see it and take it out; and it
    # is never learned (its key is not in `rate_key_index`). Several positions
    # of one trade on one quote get one top-up between them, not one each:
    # see `merge_quote_lines`.
    # The job without the top-up: what the market bands measure. The
    # Mindesteinsatz is a per-visit floor, not a price for the work, so a
    # single switch below the minimum still reads "im Band" (E6/E10).
    lines_net_work = lines_net
    total_work = total
    floor = min_callout(cat, country, job)
    printed = printed_net(lines)
    if floor is not None and printed < floor - 0.005:
        # Computed, not typed: the top-up is the gap to the minimum, so a
        # price override on it would be a second, disagreeing minimum. To do
        # without it the pro unticks it.
        _line(kind="other", description=MIN_CALLOUT_LABEL, qty=1, unit="psch",
              # To the cent from the positions as printed, so the document
              # adds up to the minimum exactly rather than a cent either way.
              unit_price=round(floor - printed, 2),
              rate_key=min_callout_rate_key(job),
              rate_source="catalogue", line_role=ROLE_MIN_CALLOUT)
        lines_net = floor     # what the printed lines now come to
        total = (max(total[0], lines_net), max(total[1], lines_net))

    # Four places is what numeric(8,4) on quote_lines.uplift holds, and more
    # than enough: learning divides a two-decimal price by it.
    for ln in lines:
        ln["uplift"] = round(ln["uplift"], 4)

    # ── Wave D (E24): optional positions, outside the price ──
    #
    # An `optional` operation no answer added is not in the price (above) but
    # is a position the pro can offer: "wird gesondert angeboten" with a
    # number on it. Priced like any line — same rate, own rate, uplift and
    # speed — and returned apart, unticked (`is_selected` False), so nothing
    # that sums `lines` (the total, the band, the card, the merge) sees it.
    # The card ticks it into the quote as an "Auf Wunsch" position.
    optional_lines = _optional_lines(job, country, want_tier, added, inactive, qty,
                                     answers, rates, cat, h_mid, notdienst,
                                     (up_lo, up_hi), (mat_lo, mat_hi), cal,
                                     scoped=scoped, raw=(raw_up, raw_mat), region=region)

    # ── VAT that follows from the job, not from the business ──
    #
    # A German PV installation for the operator of a system on or near a
    # dwelling is taxed at 0 % (§ 12 Abs. 3 UStG; the BMF-Schreiben of
    # 27.02.2023 presumes the conditions met up to 30 kW(peak) gross in the
    # Marktstammdatenregister and extends the rate to the installation). The
    # estimate used to carry the business's 19 %, so the customer's price was
    # shown 19 % too high. The lines carry the treatment so the quote created
    # from them is taxed the same way; the customer on the quote can still
    # override it (a Kleinunternehmer, a cross-border customer).
    vat_treatment = None
    vat_note = None
    if country == "DE" and job.get("vat_treatment_de") == "pv_zero":
        if pv_zero_applies(job, qty, answers):
            vat_treatment = "zero"
            vat_note = "nullsteuersatz_pv"
            for ln in lines + optional_lines:
                ln["tax_treatment"] = "zero"
        else:
            vat_note = "pv_ust_pruefen"
    # Service audit: Austria taxes the repair of a bicycle at 10 % (§ 10 Abs.
    # 2 Z 10 UStG). The BMF's FAQ sets the limit: the material has to stay
    # under half of what the repair costs; above it the sale of the parts
    # leads and the standard rate stands.
    if country == "AT" and job.get("vat_treatment_at") == "bike_repair":
        parts = sum(printed_cents(ln) for ln in lines if ln.get("kind") == "material")
        if parts * 2 < sum(printed_cents(ln) for ln in lines):
            vat_treatment = "reduced"
            vat_note = "fahrrad_ust"
            for ln in lines + optional_lines:
                ln["tax_treatment"] = "reduced"
        else:
            vat_note = "fahrrad_ust_pruefen"

    notes = notes_for(job, answers,
                      extra_keys=op_notes + ([vat_note] if vat_note else []),
                      emergency=emergency, country=country, slot=slot)

    return {
        "job": {
            "key": job["key"], "label_de": label_for(job, country), "unit": job["unit"],
            "trade": job["trade"], "group": job["group"], "segment": job["segment"],
            "confidence": confidence_for(job, country),
            "site_visit_required": job["site_visit_required"],
            # `quote_mode` is gone (geb-24): it was `site_visit_required`
            # spelled a second way, and nothing priced or printed by it.
            # `small_job_premium` is no longer echoed (mal-13): it is a
            # generator statistic that no arithmetic applies, and sent beside
            # the price it read as a factor on it. Since Wave D the catalogue
            # no longer carries it either.
            # Whose hourly rate this is and which trade a Mindesteinsatz and a
            # setup merge are counted per (E6, E7).
            "rate_trade": rate_trade(job),
        },
        "qty": round(qty, 2),
        # Where the number actually came from, not what shape the job is.
        # This used to name the quantity question for any job that had one —
        # answered, blank or answered with something unusable, all reported
        # the same — so a fallback to the typical size was indistinguishable
        # from the pro's own figure.
        "qty_source": qty_source,
        **_answer_provenance(job, answers, emergency, priced_answers),
        # A quote that hit the ceiling is one for a human to look at.
        "uplift_clamped": (raw_up[1] > MAX_UPLIFT
                           or any(raw_up[1] + e[1] > MAX_UPLIFT
                                  for e in scoped["uplift"].values())),
        "dropped_operations": sorted(dropped),
        # Echoed so the stored estimate keeps the inputs that produced it.
        # When a coefficient turns out wrong, the answer that should have
        # caught it is almost always in here.
        "answers_echo": dict(posted),
        "catalogue_version": cat["version"],
        "calibration": ({"hours_factor": cal,
                         "scope": (calibration or {}).get("scope"),
                         "samples": (calibration or {}).get("samples"),
                         "realised_hourly": (calibration or {}).get("realised_hourly")}
                        if cal != 1.0 else None),
        "country": country, "tier": tier,
        "condition": condition, "access": access,
        "emergency": emergency, "rate_basis": rate_basis,
        # What the Notdienst answer multiplied every labour line by (1.0 on a
        # weekday). Already inside each line's `uplift`.
        "notdienst_factor": round(notdienst, 4),
        # Which slot priced it ("abend", "nacht_sonntag") and the catalogue's
        # factor range for it, when the catalogue states one.
        "notdienst_slot": slot if emergency else None,
        "notdienst_factor_range": ([round(notdienst_band[0], 4),
                                    round(notdienst_band[1], 4)]
                                   if emergency and notdienst_band else None),
        # The one rate the range is computed at (E10), Notdienst included.
        "hourly_mid": round(h_eff, 2),
        # rates-06: the region priced in and the factor it put on the
        # catalogue rate. 1.0 when the pro's own Stundensatz priced the job
        # (it is never scaled) or the region has no factor.
        "region": region,
        "region_factor": round(region_factor if rate_basis != "pro" else 1.0, 4),
        # Wave E P05 (buyer_vu-16): "regional nicht berücksichtigt" where the
        # country has no factors at all (DE); None elsewhere.
        "region_note": region_mod.note(cat, country),
        # E6: the trade's minimum per call-out, net, or None. Sent so the
        # card and the multi-position quote can apply it once per trade.
        "min_callout_net": round(floor, 2) if floor is not None else None,
        # E11: the one container this estimate prices, or None.
        "container_fee": container_line,
        "hours": [round(hours[0], 2), round(hours[1], 2)],
        "setup_hours": [round(setup[0], 2), round(setup[1], 2)],
        "hourly_used": [round(h_lo, 2), round(h_hi, 2)],
        "labour": [round(labour[0], 2), round(labour[1], 2)],
        "material": [round(material[0], 2), round(material[1], 2)],
        "debris_kg": [round(debris_kg[0]), round(debris_kg[1])],
        "container": container,
        "disposal": [round(disposal[0], 2), round(disposal[1], 2)],
        "total_net": [round(total[0], 2), round(total[1], 2)],
        "lines_net": round(lines_net, 2),
        # The positions without the Mindesteinsatz top-up. Equal to
        # `lines_net` when there is none. What band checks compare.
        "lines_net_before_minimum": round(lines_net_work, 2),
        # Which positions the pro corrected by hand. Empty on an untouched
        # estimate, which is the only state in which total_net is purely the
        # model's own arithmetic.
        "qty_adjusted": adjusted,
        # Which positions carry a price typed for this calculation rather than
        # one the catalogue or the rate card produced.
        "repriced": repriced,
        # Wave E P03: what the card offers for this trade — the Helfer price as
        # a share of the Facharbeiter's (None: no source, no Helfer option),
        # and the suggested Aufschlag on an Einkaufspreis, in %.
        "crew_ratio": crew_ratio(cat, country, job),
        "markup_pct": markup_pct(cat, country),
        # The card's suggestion for a planned evening or Sunday job
        # (Ausführungszeit, estimate_merge rule 4): the trade's out-of-hours
        # factors. Saturday and rush work have none; the pro sets those.
        "work_time_factors": work_time_factors(cat, country, job),
        # How many positions were priced by this business rather than by the
        # catalogue. Zero means lines_net should sit inside total_net; above
        # zero means the two are measuring different things on purpose.
        "rates_applied": sum(1 for ln in lines if ln["rate_source"] == "pro"),
        # Own rates that were not used because their unit is not the line's.
        "rates_refused": sorted(set(refused)),
        # Of the work, without the Mindesteinsatz top-up: the figure the
        # market band is quoted in.
        "per_unit": ([round(total_work[0] / qty, 2), round(total_work[1] / qty, 2)]
                     if qty else None),
        # Copied. `catalogue()` is lru_cached, so this handed the caller a
        # live reference into the process-wide catalogue: one `r["market_band"][0] = 999`
        # anywhere and every later estimate for that job carried it, for the
        # life of the process.
        "market_band": net_band(job, country, answers),
        "band_basis": job["band_basis"],
        "lines": lines,
        # Wave D (E24): positions the pro may offer on top, not in any total.
        "optional_lines": optional_lines,
        "notes": notes,
        "assumptions": assumptions_text(notes),
        # None: the business's own treatment applies. "zero": this job is
        # 0 % in this country whatever the business's standard rate is.
        "vat_treatment": vat_treatment,
    }


# ── Wave E P03: rate classes and Einkaufspreis (calc_tool-08, -04) ───────

CREW_CLASSES = ("facharbeiter", "helfer")
# Lines that are not work by the hour: the class of whoever does them means
# nothing, so a crew entry for one is ignored.
_FLAT_ROLES = (ROLE_MIN_CALLOUT, ROLE_CONTAINER, ROLE_NOTDIENST_FEE, ROLE_FEE)


def crew_ratio(cat: dict, country: str, job: dict) -> Optional[float]:
    """The Helfer's hourly price as a share of the Facharbeiter's in the
    job's rate trade (`crew_rates`, sourced in schema.CREW_RATES), or None
    where the catalogue has no figure — then there is no Helfer option."""
    row = ((cat.get("crew_rates") or {}).get(country) or {}).get(rate_trade(job))
    try:
        fa, h = float(row["facharbeiter"]), float(row["helfer"])
    except (TypeError, KeyError, ValueError):
        return None
    if fa <= 0 or h <= 0:
        return None
    return round(h / fa, 4)


def work_time_factors(cat: dict, country: str, job: dict) -> dict:
    """{"abend": [lo, hi], "sonntag": [lo, hi]}: the Notdienst factors of the
    job's rate trade (per-trade row first, as `notdienst_factor` reads them),
    offered as the suggested surcharge for planned work at those times."""
    shared = (cat.get("notdienst_factors") or {}).get(country) or {}
    own = (((cat.get("notdienst_factors_by_trade") or {}).get(country) or {})
           .get(rate_trade(job)) or {})
    out = {}
    for slot, src in (("abend", "abend"), ("sonntag", "nacht_sonntag")):
        pair = own.get(src) or shared.get(src)
        if pair:
            out[slot] = [float(pair[0]), float(pair[1])]
    return out


def markup_pct(cat: dict, country: str) -> dict:
    """The suggested Aufschlag on an Einkaufspreis by kind ("material",
    "fremdleistung"), in %; empty where no source gives one (DE)."""
    return dict((cat.get("markup_pct") or {}).get(country) or {})


def _apply_crew(lines: list, crew: Optional[dict], ratio: Optional[float],
                total: tuple) -> tuple:
    """Give labour lines to a rate class. "helfer" prices the line at its
    unit price x `ratio` and multiplies the line's `uplift` by the same
    factor, so learning and the price index — which divide the uplift out —
    still read a Facharbeiter base rate from it. "facharbeiter" only records
    the class. Without a ratio (no source for the trade) "helfer" is
    ignored, as is any class on a line that is not hourly work."""
    if not crew:
        return total
    for ln in lines:
        cls = crew.get(ln["rate_key"])
        if cls not in CREW_CLASSES or ln["kind"] not in ("labor", "travel"):
            continue
        if ln.get("line_role") in _FLAT_ROLES:
            continue
        if cls == "helfer":
            if ratio is None:
                continue
            new = round(ln["unit_price"] * ratio, 2)
            moved = ln["qty"] * (1 + ln["waste_factor"]) * (new - ln["unit_price"])
            ln["unit_price"] = new
            ln["uplift"] = round(ln["uplift"] * ratio, 4)
            total = (total[0] + moved, total[1] + moved)
        ln["crew_class"] = cls
    return total


def _apply_ek(lines: list, ek_prices: Optional[dict], defaults: dict,
              total: tuple, repriced: list) -> tuple:
    """Price material lines from the business's Einkaufspreis: unit price =
    EK x (1 + Aufschlag), to the cent; `ek_net` rides on the line for the
    margin view and is never printed (migration 090). The Aufschlag is the
    entry's `markup_pct`, else the country's material suggestion, else 0."""
    for ln in lines:
        entry = (ek_prices or {}).get(ln["rate_key"])
        if not isinstance(entry, dict) or ln["kind"] != "material":
            continue
        ek = parse_number(entry.get("ek"))
        if ek is None or ek < 0:
            continue
        pct = parse_number(entry.get("markup_pct"))
        if pct is None:
            pct = parse_number(defaults.get("material")) or 0.0
        pct = min(max(pct, 0.0), 500.0)
        new = round(ek * (1 + pct / 100), 2)
        moved = ln["qty"] * (1 + ln["waste_factor"]) * (new - ln["unit_price"])
        ln["unit_price"] = new
        ln["ek_net"] = round(ek, 2)
        ln["markup_pct"] = round(pct, 2)
        ln["rate_source"] = "pro"
        total = (total[0] + moved, total[1] + moved)
        repriced.append(ln["rate_key"])
    return total


def confidence_for(job: dict, country: Optional[str] = None) -> str:
    """How far this job's band can be trusted in `country` (E17, int-08):
    the declared confidence, capped by what that country's own sources earn
    (`confidence_by_country`, derived in tools/catalogue/sources.py). A DE
    band backed only by Austrian pages is "low" in Germany. Without a
    country, the declared one."""
    by = job.get("confidence_by_country") or {}
    return by.get(country) or job["confidence"]


def band_answer(job: dict, answers: Optional[dict]) -> Optional[tuple]:
    """Which `band_by_answer` entry the answers select (Wave E P03), as
    (question key, answer as stored), or None for the job's own band. The
    first question in the table whose answer is given and listed wins."""
    table = job.get("band_by_answer") or {}
    if not table or not answers:
        return None
    answers = answer_match.without_ignored(job.get("guided_form"), answers)
    form = {q["key"]: q for q in job.get("guided_form") or []}
    for qk, rows in table.items():
        if qk not in answers or qk not in form:
            continue
        given = answers[qk]
        for stored in rows:
            if answer_match.by_answer(form[qk].get("type"), {stored: True}, given):
                return qk, stored
    return None


def net_band(job: dict, country: str = "AT",
             answers: Optional[dict] = None) -> Optional[list]:
    """The job's market band in `country`, net (E18). Every figure it is held
    against is net, so a band recorded as gross (`band_vat`, written by
    export.py) is divided by the country's standard rate (tax_rules.RATES).
    The catalogue's bands are net or of unstated VAT today; this keeps the
    check honest for one that is not. A new list each call: the result is
    handed to callers who may change it.

    With `answers`, the band an answer selects (`band_by_answer`, Wave E
    P03) where the job declares one, in the same basis and VAT; a country
    the entry leaves None has no band for that answer."""
    band = job["market_band_at"] if country == "AT" else job["market_band_de"]
    picked = band_answer(job, answers)
    if picked:
        band = (job["band_by_answer"][picked[0]][picked[1]] or {}).get(country)
    if not band:
        return None
    if (job.get("band_vat") or {}).get(country) == "gross":
        f = 1 + tax_rules.RATES[country]["standard"] / 100
        return [round(band[0] / f, 2), round(band[1] / f, 2)]
    return list(band)


def market_rates(country: str, region: Optional[str] = None) -> dict:
    """The catalogue's hourly market band per rate class, for "Ihr Satz vs.
    Markt" on the card (rates-15, catalogue Wave D).

    Each band is the national catalogue rate times the region factor (the
    same arithmetic `estimate` prices with), with the constant's date and
    source from `rate_meta`. `sourced` False means a model value nobody has
    sourced: the card then says so rather than naming a source.
    """
    cat = catalogue()
    country = country if country in ("AT", "DE") else "AT"
    region = region_mod.valid(region, country)
    meta = ((cat.get("rate_meta") or {}).get("hourly_rates") or {}).get(country) or {}
    rates = {}
    for cls, pair in (cat["hourly_rates"].get(country) or {}).items():
        f = region_mod.factor(cat, country, region, cls)
        m = meta.get(cls) or {}
        rates[cls] = {"band": [round(pair[0] * f, 2), round(pair[1] * f, 2)],
                      "national": list(pair), "factor": f,
                      "as_of": m.get("as_of"), "source": m.get("source"),
                      "source_url": m.get("source_url"),
                      "sourced": bool(m.get("sourced")), "vat": "net"}
    src = ((cat.get("region_factors") or {}).get("source") or {}).get(country)
    return {"country": country, "region": region,
            "region_label": region_mod.label(cat, country, region),
            "region_source": src, "rates": rates,
            # Wave E P05 (buyer_vu-16).
            "region_note": region_mod.note(cat, country)}


def app_open_qty(job: dict) -> float:
    """The quantity the app opens a job with: 1 for a job priced per piece
    (`band_basis == "total"`), else the survey's default, the middle of the
    typical size."""
    if job["band_basis"] == "total":
        return 1.0
    return _mid(job["typical_size"])


def band_check(job_key: str, country: str = "AT",
               answers: Optional[dict] = None) -> Optional[dict]:
    """Does what the quote sends land in the job's market band? (E10, int-09)

    Measured on `lines_net_before_minimum` — the positions the pro sends,
    without the per-visit Mindesteinsatz top-up — per unit of the quantity
    axis, at the size the app opens with. The range midpoint used to be the
    figure checked, and it sat about 7 % above the positions (median
    1.070), so a job could pass the check and quote below its band.
    None when the job has no band in `country`.
    """
    job = get_job(job_key)
    if not job:
        raise LookupError(f"Unknown job type: {job_key}")
    band = net_band(job, country, answers)
    if not band:
        return None
    qty = app_open_qty(job)
    r = estimate(job_key, {**(answers or {}), "qty": qty}, country=country)
    value = r["lines_net_before_minimum"] / qty
    out = {"job": job_key, "country": country, "qty": qty,
           "value": round(value, 2), "band": list(band),
           "ok": band[0] <= value <= band[1]}
    if answers:
        out["answers"] = dict(answers)
    return out


def band_checks(job_key: str, country: str = "AT") -> list[dict]:
    """`band_check` at the default answers and once per `band_by_answer`
    entry with that one answer given (Wave E P03). Entries without a band in
    `country` are skipped."""
    job = get_job(job_key)
    if not job:
        raise LookupError(f"Unknown job type: {job_key}")
    out = [r for r in [band_check(job_key, country)] if r]
    form = {q["key"]: q for q in job.get("guided_form") or []}
    for qk, rows in (job.get("band_by_answer") or {}).items():
        for stored in rows:
            given = ({"True": True, "False": False}.get(stored, stored)
                     if (form.get(qk) or {}).get("type") == "bool" else stored)
            r = band_check(job_key, country, {qk: given})
            if r:
                out.append(r)
    return out


def _answer_provenance(job: dict, answers: dict, emergency: bool,
                       priced: Optional[list] = None) -> dict:
    """Which answers changed the total, and which were only recorded.

    Stated rather than implied. A pro reading an estimate is entitled to know
    that picking 120x240 tiles attached a note and did not add an hour — that
    is a limit of the model, and hiding it turns the guided form into theatre.

    `priced` is the list of questions whose answer carried an uplift or removed
    an operation. It is passed in rather than re-derived so that this cannot
    disagree with the arithmetic that actually ran: the whole value of the
    split is that a question in `answers_applied` really did move the money.
    """
    applied: list[str] = []
    recorded: list[str] = []
    q_key = (qty_question(job) or {}).get("key")
    priced_set = set(priced or ())

    for q in job.get("guided_form") or []:
        if q["key"] not in answers:
            continue
        if q["key"] == q_key or q["affects"] in ("condition", "access"):
            applied.append(q["key"])
        elif q["key"] in priced_set:
            applied.append(q["key"])
        elif q["key"] == "zeit" and emergency:
            applied.append(q["key"])
        else:
            recorded.append(q["key"])

    for k in ("qty", "condition", "access"):
        if k in answers and k not in applied and k != q_key:
            applied.append(k)
    if emergency and "emergency" in answers:
        applied.append("emergency")

    return {"answers_applied": applied, "answers_recorded": recorded}


def skip_load(cat: dict, country: str, size: str, m3: float, kg: float) -> float:
    """How many skips of `size` the goods fill: the larger of volume over
    `capacity_m3` (goods measured in m³, svc-13) and weight over `payload_kg`.
    0 where the fee entry states neither. Four decimals, so the card and the
    merge add the loads of several positions to the same figure."""
    entry = ((cat.get("container_fee") or {}).get(country) or {}).get(size) or {}
    if not isinstance(entry, dict):
        return 0.0
    load = 0.0
    for have, field in ((m3, "capacity_m3"), (kg, "payload_kg")):
        cap = parse_number(entry.get(field))
        if cap and have > 0:
            load = max(load, have / cap)
    return round(load, 4)


def skips_for(load: float) -> int:
    """Whole skips for a load; one at least."""
    return max(1, math.ceil(float(load or 0) - 1e-6))


def pv_zero_applies(job: dict, qty: float, answers: Optional[dict]) -> bool:
    """Whether the German 0 % rate is presumed (§ 12 Abs. 3 UStG, last
    sentence of Nr. 1): the PV SYSTEM has at most 30 kWp.

    Only a job priced per kWp has the system's size as its quantity. A
    battery's kWh or a number of plug-in units is not that size, so those
    jobs carry a question with `derive: {"pv_over_limit": true}`; unasked,
    its default (no) stands."""
    if str(job.get("unit") or "").lower() == "kwp" and qty > PV_ZERO_MAX_KWP:
        return False
    for q in job.get("guided_form") or []:
        if (q.get("derive") or {}).get("pv_over_limit"):
            return not as_bool(_answer_or_default(job, q["key"], answers))
    return True


# An old worktop or a few cabinet doors go to the tip in the firm's van
# (Montage audit). Wording only: the disposal is priced by weight either way.
BULKY_BY_VAN_KG = 150


def _container(kg_high: float, volume_m3: float = 0.0) -> Optional[str]:
    """Chosen by weight, not volume — unless the goods are measured in m³.

    Bauschutt runs 1,100-1,500 kg/m³, so a 7 m³ skip hits its weight limit at
    roughly a third full. Sizing by volume systematically under-orders.
    Sperrmüll is the other way round: 30 m³ of furniture weighs 3.6-6.6 t and
    was named a "7 m³ Mulde" by its weight (svc-13). Where the job's quantity
    is the loaded volume, that volume decides when it is the larger need.
    """
    if volume_m3 > 7:
        return "Mehrere Mulden oder Abrollcontainer"
    if kg_high < 50:
        return None
    if volume_m3 > 3 and kg_high <= 3500:
        return "7 m³ Mulde"
    if kg_high <= 1000:
        return "Big Bag (bis 1 t)"
    if kg_high <= 3500:
        return "3 m³ Mulde"
    if kg_high <= 7000:
        return "7 m³ Mulde"
    return "Mehrere Mulden oder Abrollcontainer"


def _rule_holds(job: dict, cond: dict, answers: dict, ignored) -> bool:
    """Does every question of a `note_rules` condition have one of its answers?"""
    for q in job.get("guided_form") or []:
        wanted = cond.get(q["key"])
        if wanted is None:
            continue
        given = answers.get(q["key"])
        if q["key"] in ignored:
            return False
        if given is None:
            given = q.get("default")
        if q["type"] == "number":
            if (parse_number(given) or 0.0) not in wanted:
                return False
        elif not _by_answer(q, {str(w): True for w in wanted}, given):
            return False
    return True


def notes_for(job: dict, answers: Optional[dict] = None, *,
              extra_keys: Optional[list[str]] = None,
              emergency: bool = False, country: str = "AT",
              slot: Optional[str] = None) -> list[dict]:
    """Notes the job always carries, plus those the answers triggered.

    Returned with severity so the UI can rank them: an asbestos warning and a
    note about who moves the furniture must not look alike.
    """
    cat = catalogue()
    answers = answers or {}
    keys: list[str] = list(job.get("note_keys") or []) + list(extra_keys or [])

    ignored = answer_match.ignored_questions(job.get("guided_form"), answers)
    for q in job.get("guided_form") or []:
        if q["key"] in ignored:      # no price, so no term about it either
            continue
        # An unanswered question is priced at its default — that is what the
        # market bands were validated at — so it is noted at its default too.
        # Otherwise the same request carried the default's price without the
        # default's terms: a façade posted without `geruest` was priced
        # "Gerüst wird benötigt" and said nothing about who supplies it.
        given = answers.get(q["key"])
        if given is None:
            given = q.get("default")
        if given is None:
            continue
        # note_if keys are strings in JSON, booleans included ("True"/"False");
        # a yes/no is read the same way as for the price (`_by_answer`).
        note_key = _by_answer(q, q.get("note_if"), given)
        if note_key:
            keys.append(note_key)

    # Fliesen/Boden audit: a note that needs two answers together.
    keys += [r["note"] for r in job.get("note_rules") or []
             if _rule_holds(job, r["if"], answers, ignored)]

    # Baujahr is a number, so it cannot be expressed as a note_if mapping.
    try:
        baujahr = int(answers["baujahr"])
    except (KeyError, TypeError, ValueError, OverflowError):
        baujahr = None
    asbest_year = ASBEST_JAHR_DE.get(job["key"], 1990) if country == "DE" else 1990
    if baujahr:
        # What a pre-1990 year means depends on what the job opens up. This
        # used to be one line — any job that asks the year, any year under
        # 1990, gets the floor-adhesive note — and the jobs that genuinely
        # take up a covering already carry that note unconditionally. So the
        # rule never fired anywhere it was right: it fired on thirteen job
        # types that never touch a floor, telling a customer having a tap
        # swapped that the adhesive under their floor covering may contain
        # asbestos. An assumption on a quote is a term the customer is held
        # to; a wrong one is worse than a missing one.
        if baujahr < asbest_year:
            note = ASBEST_BY_JOB.get(job["key"])
            if note and asbest_year != 1990:
                note = ASBEST_NOTE_DE
            if note:
                keys.append(note)
        if baujahr < 1960 and job["key"] in BLEIFARBE_JOBS:
            keys.append("bleifarbe_vor_1960")
        if baujahr < 1970 and job["trade"] == "sanitaer":
            keys.append(LEAD_NOTE_BY_JOB.get(job["key"], "bleirohre_vor_1970"))

    if job["key"] in ASBEST_UNLESS_NEWER and not (baujahr and baujahr >= asbest_year):
        only = ASBEST_UNLESS_NEWER[job["key"]]
        if only is None or str(_answer_or_default(job, only[0], answers)) in only[1]:
            keys.append("asbest_vor_1990" if asbest_year == 1990 else ASBEST_NOTE_DE)

    # The note says the Notdienst rate is in the positions, so it is attached
    # exactly when it is — whatever else asked for it (a job's standing
    # `note_keys`, a `note_if` on the `zeit` answer). `emergency` here means
    # "the factor was applied", which the estimator decides.
    # An evening factor gets the evening note: the night note names "Nacht,
    # Sonn- und Feiertag", which an evening quote is not.
    keys = [k for k in keys if k not in (NOTDIENST_NOTE, ABEND_NOTE)]
    if emergency:
        keys.append(ABEND_NOTE if slot == "abend" else NOTDIENST_NOTE)

    table = {**ENGINE_NOTES, **cat["notes"]}
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    seen: set[str] = set()
    out = []
    for k in keys:
        if k in seen or k not in table:
            continue
        # Elektrik audit: a note that states one country's rule (`countries`)
        # is not printed in the other.
        if country not in (table[k].get("countries") or (country,)):
            continue
        seen.add(k)
        out.append({"key": k, "severity": table[k]["severity"],
                    "text_de": note_text(table[k], country)})
    out.sort(key=lambda n: order.get(n["severity"], 9))
    return out


def label_for(item: dict, country: Optional[str] = None) -> str:
    """A job's, operation's or question's German label for the country the
    quote is written in (Wave D words, E16).

    The same rule as `note_text`: most labels say the same in both markets;
    where the word differs — "Sesselleisten" on an Austrian floor and
    "Sockelleisten" on a German one, "Rollbalken" and "Rollladen", "E-Befund"
    and "E-Check" — the catalogue carries `label_de_country`, and `label_de`
    stays the text for a caller that did not say which country.
    """
    return (item.get("label_de_country") or {}).get(country or "") or item["label_de"]


def note_text(note: dict, country: Optional[str] = None) -> str:
    """A note's German text for the country the quote is written in.

    Most notes say the same thing in both markets. The ones that cite a rule
    do not: the German grid code (§ 19 NAV) is not the Austrian one, and a
    German funding programme means nothing to an Austrian customer. Those
    carry `de_country`; `de` stays the text for anyone who did not say which
    country — the survey before a pro is known, an old caller.
    """
    return (note.get("de_country") or {}).get(country or "") or note["de"]


def assumptions_text(notes: list[dict]) -> str:
    """The notes as a block ready to drop into a quote's assumptions field."""
    return "\n".join(f"• {n['text_de']}" for n in notes)


def survey(job_key: str, country: Optional[str] = None) -> dict:
    """Everything the UI needs to render the guided form for one job.

    The shared condition and access questions are appended in the wording the
    job's trade uses — its *axis* — because they move the number on every job
    type and a form that omits them silently assumes the middle case.

    They used to be appended in one wording, the wording of an interior
    renovation, to all 89 job types that did not hand-write their own. So a
    lawn was asked whether the building was broom-clean and a tyre change was
    asked whether the flat had a lift, and because both answers are worth up to
    +75 % and +30 % the pro's guess at an unanswerable question set the price.
    `condition_axis` and `access_axis` name which vocabulary this job uses, or
    "none" where the question does not apply to it at all. The uplift keys
    behind the labels are the same in every axis, so this is wording, not
    arithmetic — see `tools/catalogue/axes.py`.

    Exactly one question is flagged `is_quantity`, wherever it comes from. The
    UI needs to know which field is the quantity and it cannot tell from the
    key: two thirds of the job types ask for it under their own name —
    `anzahl`, `flaeche`, `stufen`, `wohnflaeche` — and a screen matching on
    the literal key `qty` treated those as ordinary detail questions. The
    catalogue knows which one multiplies; saying so here is cheaper than
    every caller re-deriving `qty_question`'s unit rule.
    """
    job = get_job(job_key)
    if not job:
        raise LookupError(f"Unknown job type: {job_key}")
    cat = catalogue()
    # A derived answer (`derive`) is not a question: the estimator sets it
    # from the quantity, so a field for it could only disagree.
    # Wave E P14-data-service: `qty_from_area` is the exception, a question
    # that is asked and only stands in for a quantity nobody typed.
    form = [dict(q) for q in (job.get("guided_form") or [])
            if "qty_at_least" not in (q.get("derive") or {})]
    # The question in the country's own word (Wave D words); the per-country
    # map itself is not sent on, the label is the answer.
    for q in form:
        if q.get("label_de_country"):
            q["label_de"] = label_for(q, country)
            q.pop("label_de_country")
    asked = {q["key"] for q in form}

    own_qty = qty_question(job)
    if own_qty is not None:
        for q in form:
            if q["key"] == own_qty["key"]:
                q["is_quantity"] = True
    elif "qty" not in asked and job["unit"] != "psch":
        # Jobs priced as a whole get the question too. `band_basis == "total"`
        # only sets the fallback quantity to one instead of the typical
        # midpoint — `estimate()` multiplies by it either way — so leaving the
        # field off meant a pro fitting three outdoor sockets was quoted for
        # one with no field to say otherwise. The default stays at 1 for those
        # jobs, which is what the estimator already assumed: adding the
        # question must not move a single existing number.
        whole = job["band_basis"] == "total"
        lo, hi = job["typical_size"]
        form.insert(0, {
            "key": "qty", "label_de": "Anzahl" if whole else "Menge",
            "type": "number", "unit": job["unit"], "options": [],
            "affects": "qty", "is_quantity": True,
            "default": 1.0 if whole else _mid(job["typical_size"]),
            "note_if": {},
            # The sentence is assembled where the other three languages live
            # (`catalogue_ui`); what belongs here is the job's own numbers.
            # `help_de` stays filled for callers that never pass through the
            # decorator.
            "help_fmt": {
                "id": ("whole_range" if hi > lo else "whole") if whole else "typical",
                "args": {"unit": job["unit"], "lo": lo, "hi": hi},
            },
            "help_de": (
                f"Preis gilt je {job['unit']}"
                + (f", typisch {lo}–{hi}" if hi > lo else "")
                if whole else f"Typisch {lo}–{hi} {job['unit']}"),
        })
    for key in ("condition", "access"):
        if key in asked:
            continue
        axis = axis_for(job, key)
        if axis:
            form.append(_shared_choice(key, job.get(f"{key}_axis") or "gebaeude", axis))
    # Not when the job already asks `zeit`. That question already reaches the
    # Notdienst rate — `OUT_OF_HOURS` reads it — so appending the checkbox put
    # two controls for one fact on the same screen, and a pro could set them
    # against each other.
    if (job.get("messy", True) is False and job.get("emergency_capable")
            and "zeit" not in asked):
        form.append({
            "key": "emergency", "label_de": "Notdienst", "type": "bool",
            "unit": "", "options": [], "affects": "variant", "default": False,
            "note_if": {"True": "nacht_zuschlag"},
            "help_de": "Einsatz außerhalb der regulären Arbeitszeit",
        })
    # The time asked for reaches the price through the Notdienst factor
    # (`notdienst_slot`), not through an uplift on the question, so the
    # question itself carries none. Said here, or the card labels the one
    # answer that moves a night call-out most as "nur Hinweis".
    if job.get("emergency_capable"):
        for q in form:
            if q["key"] in ("zeit", "emergency"):
                q["notdienst"] = True

    # Which tiers actually produce a different estimate for this job type.
    # The tier machinery is real — an operation carrying `tier_min` is dropped
    # below that tier — but only 4 of the 136 job types use it and none gates
    # anything to `premium`. So for almost every job "basic", "standard" and
    # "premium" are the same number, and a UI offering three options would be
    # showing the customer three identical prices. Stated here so the screen
    # can offer the choice only where there is one.
    tiers_present = sorted(
        {o.get("tier_min") or "basic" for o in job["operations"]},
        key=lambda t: TIER_ORDER.get(t, 0))

    return {
        "job": {**{k: job[k] for k in (
            "key", "trade", "label_de", "unit", "group", "segment", "confidence",
            "typical_size", "band_basis", "site_visit_required",
            "messy", "emergency_capable")},
            "confidence": confidence_for(job, country),
            "label_de": label_for(job, country)},
        "tiers_differ": len(tiers_present) > 1,
        "tiers_present": tiers_present,
        "form": form,
        "always_notes": [{"key": k, **cat["notes"][k],
                          "de": note_text(cat["notes"][k], country)}
                         for k in (job.get("note_keys") or []) if k in cat["notes"]],
        "operations": [{"key": o["key"], "label_de": label_for(o, country), "unit": o["unit"],
                        "kind": o["kind"], "tier_min": o["tier_min"],
                        "rate_key": rate_key(job, o),
                        # Wave E P01: which positions the room Aufmaß sets
                        # ("sqrt:4", the edge of one square room).
                        "qty_from": o.get("qty_from") or ""} for o in job["operations"]],
    }


def axis_for(job: dict, key: str) -> Optional[dict]:
    """The condition or access axis this job is asked in, or None for "none".

    None is not a fallback. It is the catalogue saying the question does not
    apply — a sewer camera survey has no building condition to report, because
    establishing the condition is what the job produces. Where that is so the
    question is not asked and the uplift stays at `DEFAULT_ANSWER[key]`, the
    same value an unanswered form has always produced and the value each job's
    market band was calibrated against. Dropping an unanswerable question must
    not reprice the work.
    """
    axes = catalogue()["modifiers"].get(f"{key}_axes") or {}
    return axes.get(job.get(f"{key}_axis") or "gebaeude")


def _shared_choice(key: str, name: str, axis: dict) -> dict:
    # `axis` is carried on the question so the translation layer can localise
    # the help line for the vocabulary actually shown. Without it a Turkish pro
    # mowing a lawn read the German ground-conditions labels above an English
    # sentence about covering furniture in an occupied flat.
    return {
        "key": key, "label_de": axis["label_de"], "type": "choice", "unit": "",
        "options": [[v, label] for v, label in axis["options"].items()],
        "affects": key, "default": axis["default"], "note_if": {},
        "help_de": axis.get("help_de") or "", "axis": name,
    }


def meta(lang: str = "de", country: Optional[str] = None) -> dict:
    """The catalogue's shape, for building pickers without shipping all of it.

    Counts describe what is on offer, not what is in the file. A picker that
    announced "136 Auftragstypen" and then listed 100 would be lying about its
    own contents.

    `trades` carries a label and a count per trade because the picker leads
    with the trade now — a bare list of keys was enough for a filter chip and
    is not enough for a tile.
    """
    cat = catalogue()
    offered = jobs(country=country)

    groups: dict[str, dict[str, Any]] = {}
    for j in offered:
        g = groups.setdefault(j["group"], {"group": j["group"], "trades": set(), "count": 0})
        g["trades"].add(j["trade"])
        g["count"] += 1

    counts: dict[str, int] = {}
    for j in offered:
        counts[j["trade"]] = counts.get(j["trade"], 0) + 1

    return {
        "version": cat["version"],
        "countries": cat["countries"],
        "job_count": len(offered),
        "note_count": len(cat["notes"]),
        "groups": sorted(({"group": g["group"], "trades": sorted(g["trades"]),
                           "count": g["count"]} for g in groups.values()),
                         key=lambda g: g["group"]),
        # In OFFERED_TRADES order, not alphabetical: the order is a product
        # decision about which trades lead, and sorting would discard it.
        # Translated here rather than in the route: the label is a catalogue
        # string like every other one, and a caller that forgot to translate it
        # is exactly how the picker ended up German under an English heading.
        "trades": [{"key": k,
                    "label": catalogue_i18n.translate(TRADE_LABELS.get(k, k), lang),
                    "label_de": TRADE_LABELS.get(k, k),
                    "count": counts.get(k, 0)}
                   for k in OFFERED_TRADES if counts.get(k)],
        "conditions": list(cat["modifiers"]["condition_uplift"]),
        "access": list(cat["modifiers"]["access_uplift"]),
    }


# Wave E P04 (heizung-06) ─────────────────────────────────────────────────
#
# "Eigenanteil nach Förderung": an indicative subsidy range beside a price,
# never inside it. The programmes and their sources are in
# tools/catalogue/subsidies.py (catalogue key `subsidies`). Nothing here
# touches `estimate`.

def _half_years_passed(start: "date", on: "date") -> int:
    """How many 01.02./01.08. step dates from `start` (inclusive) lie on or
    before `on`; 0 before the first."""
    if on < start:
        return 0
    months = (on.year - start.year) * 12 + (on.month - start.month)
    return months // 6 + 1


def _next_step(start: "date", on: "date") -> "date":
    """The first step date after `on` (01.02. or 01.08.), from `start` on."""
    from datetime import date as _d
    n = _half_years_passed(start, on)
    months = start.month - 1 + 6 * n
    return _d(start.year + months // 12, months % 12 + 1, 1)


def _kfw_458(sub: dict, cost: float, on: "date", applicant: dict) -> dict:
    from datetime import date as _d, timedelta
    first = _d.fromisoformat(sub["kgb"]["first_step"])
    n = _half_years_passed(first, on)
    none_from = _d.fromisoformat(sub["kgb"]["none_from"])
    kgb = 0 if on >= none_from else max(0, sub["kgb"]["pct"] - sub["kgb"]["step_pct"] * n)
    cap1 = sub["cap_first_we"] - sub["cap_step"] * _half_years_passed(
        _d.fromisoformat(sub["cap_first_step"]), on)
    we = max(1, int(applicant.get("wohneinheiten") or 1))
    cap = (cap1 + sub["cap_we_2_6"] * min(max(we - 1, 0), 5)
           + sub["cap_we_7"] * max(we - 6, 0))
    eligible = min(cost, cap)
    eligible_own = min(eligible, cap1)
    base = sub["base_pct"]

    def bonus_pct(zve, child, owner, replaces_fossil):
        if not owner:
            return base, sub["max_pct"]
        extra = sub["child_extra_zve"] if child else 0
        inc = next((p for lim, p in sub["income_bonus"] if zve is not None and zve <= lim + extra), 0)
        cap_pct = (sub["max_pct_low_income"]
                   if zve is not None and zve <= sub["low_income_zve"] + extra else sub["max_pct"])
        return min(cap_pct, base + (kgb if replaces_fossil else 0) + inc), cap_pct

    known = all(k in applicant for k in ("selbstnutzer", "zve"))
    if applicant.get("selbstnutzer") is False:
        # A landlord or a tenant: the Grundförderung only (KfW: the boni
        # are for the owner's own home).
        lo = hi = base / 100 * eligible
        pct_range = [base, base]
    elif known:
        pct, _ = bonus_pct(applicant.get("zve"), bool(applicant.get("kind")),
                           bool(applicant.get("selbstnutzer")),
                           bool(applicant.get("tauscht_fossil")))
        lo = hi = base / 100 * eligible + (pct - base) / 100 * eligible_own
        pct_range = [pct, pct]
    else:
        best = min(sub["max_pct_low_income"], base + kgb + sub["income_bonus"][0][1])
        lo = base / 100 * eligible
        hi = lo + (best - base) / 100 * eligible_own
        pct_range = [base, best]
    until = _next_step(first, on) - timedelta(days=1)
    return {"range_eur": [round(lo, 2), round(hi, 2)], "pct_range": pct_range,
            "eligible_eur": round(eligible, 2), "cap_eur": cap,
            "kgb_pct": kgb, "valid_until": until.isoformat(),
            "valid_text_de": f"gültig für Antrag bis {until.strftime('%d.%m.%Y')}"}


def _beg_em_huelle(sub: dict, cost: float, on: "date", applicant: dict) -> dict:
    we = max(1, int(applicant.get("wohneinheiten") or 1))

    def cap_of(caps):
        return caps[0] + caps[1] * min(max(we - 1, 0), 5) + caps[2] * max(we - 6, 0)

    if cost < sub["min_gross"]:
        return {"range_eur": [0.0, 0.0], "pct_range": [0, 0], "eligible_eur": 0.0,
                "cap_eur": cap_of(sub["caps"]), "below_minimum": True}
    plain_cap, isfp_cap = cap_of(sub["caps"]), cap_of(sub["caps_isfp"])
    lo = sub["base_pct"] / 100 * min(cost, plain_cap)
    # The iSFP bonus only on what lies above the plain cap (BAFA: from
    # 30,000 EUR for one unit, on the amount above it), up to the iSFP cap.
    with_isfp = (sub["base_pct"] / 100 * min(cost, isfp_cap)
                 + sub["isfp_pct"] / 100 * max(0.0, min(cost, isfp_cap) - plain_cap))
    isfp = applicant.get("isfp")
    hi = lo if isfp is False else with_isfp
    lo = with_isfp if isfp is True else lo
    return {"range_eur": [round(lo, 2), round(hi, 2)],
            "pct_range": [sub["base_pct"], sub["base_pct"] + sub["isfp_pct"]],
            "eligible_eur": round(min(cost, plain_cap if isfp is False else isfp_cap), 2),
            "cap_eur": plain_cap if isfp is False else isfp_cap}


def _estg_35c(sub: dict, cost: float, on: "date", applicant: dict) -> dict:
    # The rates depend on the year the work is finished and paid: until the
    # end of 2026 7/7/6 %, from 2027 three times 5 %.
    for old in sub.get("until") or []:
        if on.isoformat() < old["before"]:
            sub = {**sub, **old}
            break
    years = [min(p / 100 * cost, c) for p, c in zip(sub["pct_years"], sub["year_caps"])]
    total = min(sum(years), sub["cap_total"])
    return {"range_eur": [round(total, 2), round(total, 2)],
            "pct_range": [sum(sub["pct_years"])] * 2, "eligible_eur": round(cost, 2),
            "per_year_eur": [round(y, 2) for y in years], "cap_eur": sub["cap_total"]}


_SUBSIDY_MODELS = {"kfw_458": _kfw_458, "beg_em_huelle": _beg_em_huelle,
                   "estg_35c": _estg_35c}


def _subsidy_answers_fit(job_key: str, need: dict, answers: dict) -> bool:
    form = {q["key"]: q for q in (get_job(job_key) or {}).get("guided_form") or []}
    return all(str(answers.get(k) or (form.get(k) or {}).get("default")) in allowed
               for k, allowed in need.items())


def subsidy(job_key: str, cost_gross: float, *, country: str = "AT",
            application_date: Optional["date"] = None,
            applicant: Optional[dict] = None,
            answers: Optional[dict] = None) -> list[dict]:
    """The subsidy programmes for `job_key` in `country`, each with an
    indicative range in EUR for a job costing `cost_gross` (inkl. USt, what
    the programmes count), for an application on `application_date` (the
    expected date, not today: KfW steps down every half-year). Without the
    `applicant`'s facts (selbstnutzer, zve, kind, tauscht_fossil, isfp,
    wohneinheiten) the range runs from what everyone gets to the most anyone
    can. A programme whose amounts are not confirmed (AT Kesseltausch)
    comes back with `range_eur` None and its flow only. Never part of a
    total. A programme that pays for a job only with certain answers
    (`only_if`: a new roof only when it is insulated) is left out unless
    `answers`, or the form's defaults, give one of them."""
    from datetime import date as _d
    on = application_date or _d.today()
    applicant = applicant or {}
    out = []
    for key, sub in (catalogue().get("subsidies") or {}).items():
        if sub["country"] != country or job_key not in sub["jobs"]:
            continue
        need = (sub.get("only_if") or {}).get(job_key)
        if need and not _subsidy_answers_fit(job_key, need, answers or {}):
            continue
        model = _SUBSIDY_MODELS.get(sub["model"])
        calc = (model(sub, float(cost_gross or 0), on, applicant) if model
                else {"range_eur": None})
        if (sub.get("next_round_from") and on < _d.fromisoformat(sub["next_round_from"])):
            calc["opens_on"] = sub["next_round_from"]
        out.append({
            "key": key, "label_de": sub["label_de"], "kind": sub["kind"],
            **calc,
            "apply_before_start": sub.get("apply_before_start"),
            "register_first": bool(sub.get("register_first")),
            "flow_de": sub["flow_de"], "requirements_de": sub["requirements_de"],
            "amount_note_de": sub.get("amount_note_de"),
            "alternative_to": sub.get("alternative_to") or [],
            "application_date": on.isoformat(),
            "source": sub["source"],
        })
    return out
