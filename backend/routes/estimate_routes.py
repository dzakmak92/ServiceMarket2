"""Smart estimation endpoints.

The catalogue (526 job types in 21 groups, DE and AT) becomes usable here:
browse it, fetch a job's guided form, answer four or five questions, get hours,
material, debris, disposal and a set of quote positions back — and, once the
business has finished a few of them, an estimate corrected by its own measured
speed rather than the trade average.

Two things this deliberately is not.

It is **not a price oracle.** Every estimate carries its market band, its
confidence, and whether the job needs a site visit before anyone quotes it
fixed. 153 of the 526 job types are marked `regie` precisely because a remote
estimate on them is a guess; the endpoint returns a number for those too, but
it says so, and the UI is expected to.

It is **not a model call.** No LLM, no photos, no network. The same answers
give the same estimate on every request, which is what makes it safe to put in
front of a customer and what makes a wrong number diagnosable.

The feedback endpoints — /save, /accuracy, /calibrate — are what stop the
catalogue being a permanent cold start. A generic model of the trade is
copyable in a week; a year of one business's own hours is not.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import estimates as estimates_repo
from repositories import jobs as jobs_repo
from repositories import quotes as quotes_repo
from repositories import rates as rates_repo
from services import plan_guard
from routes._pro import require_pro_id
from services import calibration as calib
from services import catalogue_ui
from services import trades
from services import catalogue_i18n
from services import estimate_breakdown
from services import estimate_merge
from services import estimator
from services import estimate_links, estimate_package  # Wave E P04
from services import materials
from services import price_index
from services import region as region_mod
from services import tax_rules
from services.numbers_de import de_num

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/estimate", tags=["estimate"])

TIER_PATTERN = "^(basic|standard|premium)$"
COUNTRY_PATTERN = "^(AT|DE)$"

# quotes.ai_confidence is numeric(4,3); the catalogue grades confidence in
# words. These are the words' intended weight, not a measurement: "low" means
# a placeholder nobody has checked with a practising pro yet.
CONFIDENCE_SCORE = {"high": 0.850, "medium": 0.600, "low": 0.350}


# ── Wave E P03: rate class, Einkaufspreis, Ausführungszeit ──────────────
CrewClass = Literal["facharbeiter", "helfer"]


class EkPrice(BaseModel):
    """The business's net Einkaufspreis per unit and its Aufschlag in %.
    No Aufschlag: the country's suggestion (`estimator.markup_pct`), else 0."""
    ek: float = Field(ge=0, le=1_000_000)
    markup_pct: Optional[float] = Field(default=None, ge=0, le=500)


class WorkTimeIn(BaseModel):
    """When planned work happens, and the surcharge on its labour in %
    (estimate_merge, rule 4). The pro sets the %; the card suggests one."""
    slot: Literal["samstag", "abend", "sonntag", "eil"]
    pct: float = Field(gt=0, le=200)


def _crew_ek_kw(body) -> dict:
    """The estimator keywords for a position's rate classes and EKs."""
    kw: dict = {}
    if body.crew:
        kw["crew"] = dict(body.crew)
    if body.ek_prices:
        kw["ek_prices"] = {k: v.model_dump() for k, v in body.ek_prices.items()}
    return kw


class EstimateIn(BaseModel):
    job_key: str
    answers: dict[str, Any] = Field(default_factory=dict)
    tier: str = Field(default="standard", pattern=TIER_PATTERN)
    country: Optional[str] = Field(default=None, pattern=COUNTRY_PATTERN)
    # When false the business's learned rates are ignored — useful for showing
    # a pro what the catalogue alone says versus what their own pricing does.
    use_own_rates: bool = True
    # Same, for the speed correction learned from finished jobs.
    use_calibration: bool = True
    # The pro's own hourly rate for this estimate. One figure, not a range:
    # a business that knows its rate knows one number, and the spread that
    # remains comes from the hours, which is where the real uncertainty is.
    # Bounded rather than trusted — a stray keystroke should not produce a
    # five-figure quote — and rejected as a range error rather than clamped
    # silently.
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=1000)
    # The region the work is in (rates-06): AT-1 … AT-9 (Bundesland, ISO
    # 3166-2) or DE-0 … DE-9 (first postcode digit). Absent: the business's
    # own postcode decides. Scales the catalogue hourly rate only.
    region: Optional[str] = Field(default=None, pattern=region_mod.REGION_PATTERN)
    # Per-position quantity corrections, keyed by rate key. See
    # `estimator.estimate`.
    qty_overrides: dict[str, float] = Field(default_factory=dict)
    # Per-position unit prices, keyed by rate key. Distinct from the rate card
    # on purpose: this is what a position costs on this job, not what the
    # business charges from now on.
    rate_overrides: dict[str, float] = Field(default_factory=dict)
    # Wave E P03 (calc_tool-08, -04): the rate class of a labour line and the
    # Einkaufspreis of a material line, by rate key (`estimator.estimate`).
    crew: dict[str, CrewClass] = Field(default_factory=dict, max_length=60)
    ek_prices: dict[str, EkPrice] = Field(default_factory=dict, max_length=60)
    # Wave E P04 (heizung-06): when the customer expects to apply for a
    # subsidy. KfW steps its rates down every half-year, so the range is
    # computed for this date; absent, today.
    application_date: Optional[date] = None
    # Wave E P04: what the customer told the lead form (`auftraggeber`,
    # `baujahr_gebaeude`) and, where known, the KfW facts (selbstnutzer, zve,
    # kind, tauscht_fossil, isfp, wohneinheiten). Narrows the subsidy range;
    # never changes the price.
    applicant: dict[str, Any] = Field(default_factory=dict)


class SaveEstimateIn(EstimateIn):
    # Optional: the guided form is often filled in before the job exists, and
    # an estimate with no job is still evidence about how this business prices.
    job_id: Optional[str] = None


class EstimateToQuoteIn(EstimateIn):
    # Optional. A quote is what you send *before* there is work — the job is
    # what acceptance creates, not what quoting requires. Making the pro pick
    # an existing job first put the sequence backwards and, on a new enquiry,
    # made quoting impossible until they had invented a job to attach it to.
    #
    # `quotes.job_id` stays `not null`: the job is the spine every quote,
    # invoice and appointment hangs from, and making it nullable would put a
    # branch in every one of those queries. Instead the job is created here,
    # as a `lead`, from what the estimate already knows. That is the state the
    # ladder starts at, and `lead -> quoted -> accepted` then runs as it
    # always has.
    job_id: Optional[str] = None
    # Optional customer for the job created above. Without one the quote
    # carries no tax context beyond the business's own, which is the same
    # position a quote written for an unknown enquirer has always been in.
    customer_id: Optional[str] = None
    title: Optional[str] = None
    # Three tiers in one call. The doc's escape from pure price comparison:
    # a customer choosing between options is not a customer choosing the
    # cheapest of eight quotes.
    all_tiers: bool = False
    # The language of the *document*, which is a different question from the
    # language of the screen. On /estimate, `lang` is a query parameter and
    # means "render this for me"; here it is a field on the body, because what
    # is written into `quotes` and `quote_lines` is what the customer will
    # receive and what both sides are held to. It defaults to German, so a pro
    # who never touches it produces exactly the document they produced before.
    lang: str = Field(default="de", pattern="^(de|en|tr|es)$")
    # Verbindlicher Kostenvoranschlag? Unverbindlich unless the pro says so:
    # see `_validity` and services/kva_terms.py.
    kva_binding: bool = False
    # Wave D (E24): the optional positions (`optional_lines`, by rate key)
    # the pro ticked. They go on the quote as "Auf Wunsch" positions, outside
    # the total until the customer picks them; the rest are left off.
    optional_on: list[str] = Field(default_factory=list, max_length=20)


# Wave E P01 (calc_tool-03): das Aufmaß einer Position, Raum für Raum. Die
# Menge rechnet der Rechner daraus selbst (estimateCardLogic.aufmassTotals);
# hier wird es nur geprüft, mit dem Schnappschuss der Position gespeichert und
# als Aufmaßblatt an das Angebot gehängt (services/aufmass.py).
class AufmassOpeningIn(BaseModel):
    kind: str = Field(default="fenster", pattern="^(tuer|fenster|sonstige)$")
    b: Optional[float] = Field(default=None, ge=0, le=100)
    h: Optional[float] = Field(default=None, ge=0, le=100)
    n: int = Field(default=1, ge=1, le=99)


class AufmassRowIn(BaseModel):
    name: str = Field(default="", max_length=60)
    l: Optional[float] = Field(default=None, ge=0, le=1000)
    b: Optional[float] = Field(default=None, ge=0, le=1000)
    h: Optional[float] = Field(default=None, ge=0, le=100)
    area: Optional[float] = Field(default=None, ge=0, le=100_000)
    openings: list[AufmassOpeningIn] = Field(default_factory=list, max_length=30)


class AufmassIn(BaseModel):
    basis: str = Field(default="boden", pattern="^(boden|decke|wand|umfang)$")
    threshold: Optional[float] = Field(default=None, ge=0, le=100)
    rows: list[AufmassRowIn] = Field(default_factory=list, max_length=60)


def _clean_label(v: Optional[str]) -> Optional[str]:
    """One line, single spaces, at most 60 characters; empty is none."""
    if v is None:
        return None
    s = " ".join(str(v).split())[:60]
    return s or None


class PositionIn(BaseModel):
    """One line of a multi-position quote: a job type and its answers.

    Deliberately not the whole of `EstimateIn`. Country, own-rates, calibration
    and language are properties of the *quote*, not of a position within it — a
    quote cannot be half in Austria, and a pro cannot want their learned rates
    applied to the painting and not to the tiling. Those stay on the parent so
    they cannot disagree between lines.
    """
    job_key: str
    answers: dict[str, Any] = Field(default_factory=dict)
    tier: str = Field(default="standard", pattern=TIER_PATTERN)
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=1000)
    qty_overrides: dict[str, float] = Field(default_factory=dict)
    rate_overrides: dict[str, float] = Field(default_factory=dict)
    # Wave E P03: as on EstimateIn.
    crew: dict[str, CrewClass] = Field(default_factory=dict, max_length=60)
    ek_prices: dict[str, EkPrice] = Field(default_factory=dict, max_length=60)
    # Positions the pro unticked. They are dropped from the quote rather than
    # written as unselected lines: "leave the paste washing out" means the
    # customer should not be reading about paste washing, and a line stored
    # `is_optional, not is_selected` would still print as an option they can
    # ask for.
    excluded: list[str] = Field(default_factory=list, max_length=40)
    # A Nachlass on this position, not on the document. `quote_lines` has
    # carried a `discount_pct` since the schema was written and the invoice
    # already honours it; nothing had ever set it. Per position rather than
    # per quote because that is where a tradesperson gives ground — the
    # painting is keen and the scaffolding is not — and a document-level
    # figure cannot say that.
    discount_pct: float = Field(default=0, ge=0, le=100)
    # And an amount in EUR off what the percentage left. It stays that amount
    # on the document (estimate_merge.apply_nachlass).
    discount_eur: float = Field(default=0, ge=0, le=100_000_000)
    # Wave D (E24): optional positions ticked on the card, by rate key.
    optional_on: list[str] = Field(default_factory=list, max_length=20)
    # Wave E P01 (calc_tool-01): which room or part this position is, when
    # the same template is on the quote twice ("Bad", "Kinderzimmer"). Put
    # in front of every line the position writes.
    label: Optional[str] = Field(default=None, max_length=60)
    # Wave E P01 (calc_tool-15): the pro's remark on this position. Printed
    # under its first work line (`quote_lines.detail`).
    note: Optional[str] = Field(default=None, max_length=500)
    # Wave E P01 (calc_tool-03): the rooms the quantity was measured from.
    aufmass: Optional[AufmassIn] = None
    # A position the AI quote draft proposed and nobody confirmed yet
    # (services/ai_quote.py). `_price_positions` refuses it.
    ai_unconfirmed: bool = False


def apply_position_text(lines: list[dict], label: Optional[str],
                        note: Optional[str]) -> None:
    """The position's label before every line description, and its note as
    the detail of its first work line (the setup line is shared out across
    positions by the merge, so a remark there would read as the drive's)."""
    label = _clean_label(label)
    if label:
        for ln in lines:
            ln["description"] = f"{label}: {ln['description']}"
    note = (note or "").strip()
    if note and lines:
        work = [ln for ln in lines if ln.get("line_role") not in
                (estimator.ROLE_SETUP, estimator.ROLE_MIN_CALLOUT)]
        target = (work or lines)[0]
        target["detail"] = f"{target['detail']}\n{note}" if target.get("detail") else note


def _picked_optional(result: dict, keys: list[str], discount_pct: float = 0) -> list[dict]:
    """The estimate's optional positions the pro ticked, as quote lines:
    `is_optional`, not selected, so the quote shows them under "Auf Wunsch
    zusätzlich beauftragbar" and leaves them out of the total until the
    customer picks them (quote_pdf, PMPublicStatusPage)."""
    want = set(keys or ())
    out = []
    for ln in result.get("optional_lines") or []:
        if ln.get("rate_key") in want:
            row = {**ln, "is_optional": True, "is_selected": False}
            if discount_pct:
                row["discount_pct"] = discount_pct
            out.append(row)
    return out


class MultiQuoteIn(BaseModel):
    """Several priced positions, one quote.

    The single-position endpoint stays: it is what the estimate screen calls
    while a pro works through one job type, and every existing caller uses it.
    This is the shape the new picker needs, where several templates are ticked
    on one screen and become several lines of the same document — a bathroom is
    tiling *and* plumbing *and* painting, and quoting it as three separate
    documents is something no tradesperson would do by hand.
    """
    positions: list[PositionIn] = Field(min_length=1, max_length=40)
    country: Optional[str] = Field(default=None, pattern=COUNTRY_PATTERN)
    region: Optional[str] = Field(default=None, pattern=region_mod.REGION_PATTERN)
    use_own_rates: bool = True
    use_calibration: bool = True
    job_id: Optional[str] = None
    customer_id: Optional[str] = None
    title: Optional[str] = None
    lang: str = Field(default="de", pattern="^(de|en|tr|es)$")
    kva_binding: bool = False
    # The net the calculator showed for these positions, before Nachlass
    # (what `lines_net` below reports). When given, the quote is written only
    # if the positions still come to it — see `price_mismatch`.
    expected_lines_net: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    # The same after the positions' Nachlass: the figure above the button.
    expected_net: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    # Wave E P03 (handwerker_klein-03): "Ein Termin, ein Betrieb" — one setup
    # and one Mindesteinsatz for the whole quote, across trades. Opt-in, off
    # by default (services/estimate_merge.py says why).
    one_visit: bool = False
    # Wave E P03 (calc_tool-10, maler-20): planned work outside normal hours,
    # a surcharge on the labour the pro sets (estimate_merge, rule 4).
    work_time: Optional[WorkTimeIn] = None
    # Wave E P02 (calc_tool-11): a document discount (Rabatt auf das ganze
    # Angebot), as QuoteIn has always had. Not part of expected_lines_net,
    # which is the net before any Nachlass.
    discount_pct: float = Field(default=0, ge=0, le=100)


# Whole cents on both sides (each line to the cent, as the document prints
# it), so anything beyond float noise is a different price.
PRICE_TOLERANCE = 0.005


def _nachlass(body) -> list[tuple]:
    return [(p.discount_pct, p.discount_eur) for p in body.positions]


def check_total(body, lines: list[dict]) -> None:
    """After the Nachlass: the figure the screen showed, and a document that
    asks for money. Raises before anything is written."""
    refused = price_mismatch(body.expected_net, lines, net=estimate_merge.net_after)
    if refused:
        raise HTTPException(409, refused)
    from services.quote_model import counts
    if estimate_merge.net_after([ln for ln in lines if counts(ln)]) <= 0:
        raise HTTPException(422, "Der Betrag ist 0 €. Bitte prüfen Sie den Nachlass.")


def price_mismatch(expected: Optional[float], lines: list[dict], *,
                   net=estimator.printed_net) -> Optional[dict]:
    """Why the quote must not be written, or None.

    The calculator prices on screen with `/api/estimate` and this endpoint
    prices the same positions again. They agree when the screen is current —
    but a figure left over from a failed request (offline) or an older answer
    that landed last showed one amount while the quote was created at another,
    +30 % and ×4 in the field study (ph-01, acc-01). The calculator now sends
    the figure it showed; a different one is refused with both amounts, and
    nothing is created, so the pro sees the new price before any document
    carries it.
    """
    if expected is None:
        return None
    # Optional positions (Wave D recur, "Auf Wunsch zusätzlich
    # beauftragbar") are outside the total the screen shows and the quote
    # sums (`is_selected or not is_optional`), so outside this check too —
    # else every quote with a ticked Wurzelstock was refused as changed.
    from services.quote_model import counts
    actual = round(net([ln for ln in lines if counts(ln)]), 2)
    if abs(actual - float(expected)) <= PRICE_TOLERANCE:
        return None
    return {
        "code": "price_changed",
        "message": ("Der Preis hat sich seit der Anzeige geändert "
                    f"({actual:.2f} statt {float(expected):.2f} EUR netto). "
                    "Es wurde kein Angebot erstellt."),
        "expected": round(float(expected), 2),
        "actual": actual,
    }


async def _country_for(pro_id: str) -> str:
    """The country whose rates and disposal prices apply.

    The invoicing country, not a guess from a locale: it is the field the
    business already had to get right for VAT, so it is the one that is
    actually maintained.
    """
    c = await pg.fetchval("select invoice_country from pro_profiles where id = $1", pro_id)
    return c if c in ("AT", "DE") else "AT"


async def _region_for(pro_id: str, country: str, asked: Optional[str] = None) -> Optional[str]:
    """The region an estimate is priced in (rates-06).

    The one the request names, if it belongs to the estimate's country; else
    the business's own postcode from the profile, read for that country; else
    none (factor 1.0, the national catalogue rate)."""
    if region_mod.valid(asked, country):
        return asked
    plz = await pg.fetchval(
        "select business_postal_code from pro_profiles where id = $1", pro_id)
    return region_mod.region_for(country, plz)


async def _own_vat(pro_id: str) -> dict[str, Any]:
    """The rate this pro charges on their own account.

    Only the supplier half of the tax context is known here. The estimator runs
    before a customer is chosen, so reverse charge, intra-EU and export cannot
    be decided yet — those are resolved when the quote is created, against the
    customer. What *is* decidable is the part that matters for the number on
    the card: a Kleinunternehmer charges nothing, and everybody else charges
    their country's standard rate.

    It is returned rather than assumed because assuming 20 % is wrong for a
    large share of exactly this app's users. `final` says whether the customer
    could still change it, so the screen can be honest about that.
    """
    row = await pg.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    country = (row or {}).get("invoice_country")
    country = country if country in ("AT", "DE") else "AT"
    klein = bool((row or {}).get("is_kleinunternehmer"))
    treatment = "kleinunternehmer" if klein else "standard"
    return {
        "rate": tax_rules.vat_rate(treatment, country),
        "treatment": treatment,
        "country": country,
        # A Kleinunternehmer charges nothing to anybody; for everyone else the
        # customer can still move the line to reverse charge or intra-EU.
        "final": klein,
    }


def _job_vat(own: dict[str, Any], result: dict) -> dict[str, Any]:
    """The business's VAT, corrected for a job that is taxed differently.

    Two cases: a German PV installation at 0 % (§ 12 Abs. 3 UStG), which the
    estimator marks as `vat_treatment = "zero"`, and an Austrian bicycle
    repair at 10 % ("reduced"). A Kleinunternehmer
    charges nothing anyway and keeps its own label. The catalogue-wide figure
    in `/catalogue` stays the business's standard rate; this one is per
    estimate, so the card can show the price the customer will pay.
    """
    if (result.get("vat_treatment") == "zero" and own.get("treatment") == "standard"
            and own.get("country") == "DE"):
        return {**own, "rate": 0.0, "treatment": "zero", "basis": "§ 12 Abs. 3 UStG"}
    # Service audit: an Austrian bicycle repair at 10 %.
    if (result.get("vat_treatment") == "reduced" and own.get("treatment") == "standard"
            and own.get("country") == "AT"):
        return {**own, "rate": tax_rules.vat_rate("reduced", "AT"), "treatment": "reduced",
                "basis": "§ 10 Abs. 2 Z 10 UStG"}
    return own


async def _rates_for(pro_id: str) -> dict[str, dict]:
    """The rate card with each rate's unit, so the estimator can refuse one
    that does not match the line it would price."""
    return await rates_repo.for_pro(pro_id)


async def _calibration_for(pro_id: str, job_key: str, use: bool) -> Optional[dict]:
    """The speed correction this business's own finished jobs have earned.

    Absent until there are enough of them, which is deliberate: a factor built
    from two jobs would move prices on the strength of an anecdote, and the
    pro would have no way to tell it had happened.
    """
    if not use:
        return None
    job = estimator.get_job(job_key)
    if not job:
        return None
    return calib.pick(await estimates_repo.calibrations(pro_id),
                      job_key=job_key, trade=job["trade"])


async def _estimate(pro_id: str, body: "EstimateIn", *, tier: Optional[str] = None) -> dict:
    await trades.require_job(pro_id, body.job_key)
    country = body.country or await _country_for(pro_id)
    rates = await _rates_for(pro_id) if body.use_own_rates else {}
    cal = await _calibration_for(pro_id, body.job_key, body.use_calibration)
    kw = {"country": country, "tier": tier or body.tier, "rates": rates,
          "calibration": cal,
          "region": await _region_for(pro_id, country, body.region)}
    if body.hourly_rate:
        kw["hourly"] = (body.hourly_rate, body.hourly_rate)
    # In `kw`, not passed separately, so the breakdown below runs with the same
    # corrections. It reruns the estimator to build the tally, and a tally that
    # did not carry the pro's own quantities would stop adding up to the figure
    # in the header — the one property that makes a breakdown worth printing.
    if body.qty_overrides:
        kw["qty_overrides"] = body.qty_overrides
    if body.rate_overrides:
        kw["rate_overrides"] = body.rate_overrides
    kw.update(_crew_ek_kw(body))
    result = estimator.estimate(body.job_key, body.answers, **kw)
    if cal:
        result["calibration_note"] = calib.explain(cal)
    own = await _own_vat(pro_id)
    result["vat"] = _job_vat(own, result)
    special = result.get("vat_treatment")
    if special and own.get("country") != {"zero": "DE", "reduced": "AT"}.get(special):
        # The German zero rate is for a German invoice. A business invoicing
        # from Austria that prices a job at German rates keeps its own
        # treatment; the quote resolves it against the customer.
        result["vat_treatment"] = None
        for ln in result.get("lines") or []:
            if ln.get("tax_treatment") == special:
                ln.pop("tax_treatment")

    # How it adds up, and what the other options would cost. Computed by
    # running the estimator again rather than by re-deriving its arithmetic —
    # a breakdown that models the pricing separately drifts from it. Eight
    # extra runs at 0.044 ms each.
    try:
        # In the country's words, like the estimate it explains (Wave D).
        survey = estimator.survey(body.job_key, country)
        result["breakdown"] = estimate_breakdown.build(
            body.job_key, body.answers, result.get("answers_applied") or [],
            survey.get("form") or [], **kw)
    except Exception:
        # A missing breakdown must never cost the pro their estimate.
        logger.exception("breakdown failed for %s", body.job_key)
        result["breakdown"] = None
    return result


def _stamp_job(result: dict) -> dict:
    """Every line of `result` learns the catalogue job and trade it came from
    (migration 085): the quote PDF prints a multi-trade quote by Titel from
    them (E23), and the price index reads the job from them (migration 086)."""
    job = result.get("job") or {}
    for ln in result.get("lines") or []:
        ln.setdefault("job_key", job.get("key"))
        ln.setdefault("trade", job.get("trade"))
    return result


# How long an estimator-made quote stays acceptable unless the pro changes
# it. A quote with no date stayed acceptable for ever; 30 days is the usual
# term for trade quotes here, and it is editable on the draft.
QUOTE_VALID_DAYS = 30


def _validity(site_visit: bool, binding: bool = False) -> dict:
    """A validity date for every estimator quote, the "unverbindlich,
    vorbehaltlich Besichtigung" flag where the catalogue says the price cannot
    be known before seeing the site (migration 051), and whether the
    Kostenvoranschlag is binding (migration 080).

    Always stated on an estimator quote. In Austria a Kostenvoranschlag the
    contract rests on is binding unless the opposite is stated expressly
    (§ 5 Abs. 2 KSchG), and these prices come from a few answers given at a
    distance — so the default is unverbindlich, and a site-visit template is
    never binding."""
    return {"valid_until": date.today() + timedelta(days=QUOTE_VALID_DAYS),
            "subject_to_site_visit": bool(site_visit),
            "kva_binding": bool(binding) and not site_visit}


async def _new_job(pro_id: str, data: dict) -> dict:
    try:
        return await jobs_repo.create(pro_id, data)
    except LookupError as exc:          # a customer id that is not this pro's
        raise HTTPException(404, str(exc)) from exc


async def _attach_customer(pro_id: str, job_id: str, customer_id: Optional[str]) -> None:
    """The customer picked in the estimator, for a job that already exists.

    The estimator sent `customer_id` only when it created the job, so a quote
    written onto an existing job with no customer stayed addressed to nobody
    — and so did the invoice drawn from it. A job that already has someone
    else is not silently reassigned.
    """
    if not customer_id:
        return
    job = await jobs_repo.get(pro_id, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.get("customer_id"):
        if str(job["customer_id"]) != str(customer_id):
            raise HTTPException(409, "Dieser Auftrag gehört bereits zu einem anderen "
                                     "Kunden. Wähle den Auftrag dieses Kunden oder "
                                     "lege einen neuen an.")
        return
    try:
        await jobs_repo.update(pro_id, job_id, {"customer_id": customer_id})
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/catalogue")
async def get_catalogue(lang: str = Query(default="de", pattern="^(de|en|tr|es)$"),
                        user: dict = Depends(get_current_user)):
    """Shape of the catalogue — groups, trades, the shared answer vocabularies.

    Enough to build a picker without shipping 94 job types and 119 notes to a
    phone that only needs one of them.

    `lang` is not optional in practice. Without it this route answered in German
    whatever the interface was set to, and the trade grid — the estimator's
    first screen — read *Maler · Fliesen · Sanitär* under an English heading.
    """
    pro_id = await require_pro_id(user)
    # Counted for the pro's invoicing country, like `/jobs` lists them: a job
    # priced for one country only is not on offer in the other (Wave D).
    out = estimator.meta(lang, country=await _country_for(pro_id))
    # Only the calculators the admin switched on for this pro. `enabled_trades`
    # also carries `folierung`, which is not a catalogue trade.
    enabled = await trades.enabled_for(pro_id)
    out["trades"] = [t for t in out["trades"] if t["key"] in enabled]
    out["enabled_trades"] = enabled
    # The trades chosen at onboarding (or later in Settings), in the order
    # they were chosen (E22, eng-12): the card lists these first and opens on
    # the first; the rest sit behind "Weitere Gewerke". Empty when the profile
    # names none, and then the list is shown as before.
    cats = await pg.fetchval("select service_categories from pro_profiles where id = $1", pro_id)
    shown = {t["key"] for t in out["trades"]}
    out["chosen_trades"] = [t for t in trades.chosen(cats) if t in shown]
    out["vat"] = await _own_vat(pro_id)
    # "Mein Stundensatz" on the card is prefilled from Settings (E12, eng-07):
    # the hourly rate the pro typed there never reached an estimate before.
    hourly = await pg.fetchval("select hourly_rate from pro_profiles where id = $1", pro_id)
    out["hourly_rate"] = float(hourly) if hourly and float(hourly) > 0 else None
    # "Ihr Satz vs. Markt" (rates-15): the catalogue's hourly band per rate
    # class for this business's country and region, with source and date.
    country = out["vat"]["country"]
    out["market_rates"] = estimator.market_rates(country, await _region_for(pro_id, country))
    # Wave D (cov-17): what a lead form can ask a customer and what to have
    # them photograph, per job, for the jobs this pro can price. Each
    # question names the form key its answer goes to (`maps_to`), so the
    # answers post straight to /api/estimate as `answers`.
    out["lead_forms"] = {
        j["key"]: catalogue_ui.lead_form(j, lang, country)
        for j in estimator.jobs()
        if j.get("buyer_questions")
        and (j["trade"] not in trades.ALL_TRADES or j["trade"] in enabled)}
    return out


@router.get("/jobs")
async def list_jobs(trade: Optional[str] = None, group: Optional[str] = None,
                    q: Optional[str] = Query(default=None, description="Search label or key"),
                    lang: str = Query(default="de", pattern="^(de|en|tr|es)$"),
                    user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    # The band is a price and prices differ by country, so it cannot be added
    # to this list without knowing which one — the same invoicing country the
    # estimate itself is computed against, not a guess from a locale.
    country = await _country_for(pro_id)
    enabled = await trades.enabled_for(pro_id)
    if trade and trade not in enabled:
        raise HTTPException(403, "Diese Kalkulation ist für Ihr Konto nicht freigeschaltet.")
    # `country` also drops a job priced for one country only (Wave D).
    found = [j for j in estimator.jobs(trade=trade, group=group, country=country)
             if j["trade"] not in trades.ALL_TRADES or j["trade"] in enabled]
    if q:
        # Searched against both languages: a Turkish-speaking pro types what
        # the screen showed them, and the screen showed them the translation.
        # And against the customer's words (Wave D, cov-12): "Wasserhahn
        # tropft", "E-Check", "Sicherungskasten" — umlauts and accents folded,
        # every word of the query somewhere in the job's words.
        # Wave E P04 (innenausbau-11): best match first, a whole phrase in
        # an alias ahead of the words scattered over another job.
        ranked = [(r, i, j) for i, j in enumerate(found)
                  if (r := catalogue_ui.search_rank(q, j, lang)) is not None]
        found = [j for _r, _i, j in sorted(ranked, key=lambda t: (t[0], t[1]))]
    rows = [{
        "key": j["key"], "trade": j["trade"],
        # In the country's own word (Wave D): "Rollbalken" in Austria,
        # "Rollladen" in Germany.
        "label_de": estimator.label_for(j, country),
        "label": catalogue_i18n.translate(estimator.label_for(j, country), lang),
        # What else the job is called, for the picker's search: the
        # customer's words for this country first, then the other country's
        # words and label. Search words only, never printed.
        "aliases": catalogue_ui.job_aliases(j, country),
        "unit": j["unit"], "group": j["group"], "segment": j["segment"],
        "typical_size": j["typical_size"],
        # In the pro's country: a DE band without a German source is "low"
        # there whatever the job declares (int-08). The card shows
        # "Richtwert – bitte prüfen" on low and lists the sources (eng-16).
        "confidence": estimator.confidence_for(j, country),
        "sources": catalogue_ui.card_sources(j, country),
        "site_visit_required": j["site_visit_required"],
        "emergency_capable": j["emergency_capable"],
        "question_count": len(j["guided_form"]),
        # What the trade charges for this, per unit or as a total. The list
        # showed `typical_size` and nothing else, so a row read "25–90 m2" —
        # a size where a pro scanning for work worth doing expects a price.
        "market_band": estimator.net_band(j, country),
        "band_basis": j["band_basis"],
        # Whose hourly rate prices it, so the card can show that rate's
        # market band beside "Mein Stundensatz" (rates-15).
        "rate_trade": estimator.rate_trade(j),
    } for j in found]
    # A country's own word can move a row ("Boiler tauschen" in Austria sits
    # under B, not under W): re-sorted the way `estimator.jobs` sorts, on the
    # label the pro reads. A search keeps its own order, best match first.
    if not q:
        rows.sort(key=lambda r: r["label_de"].translate(estimator._FOLD).lower())

    # How to chunk the list, when there is enough of it to be worth chunking.
    # `group` cannot do this — every Maler template carries the same group,
    # "Maler & Tapezierer", so grouping by it yields one heading over all 19.
    # Absent for a search (the result set is already the answer) and for the
    # seventeen trades with fewer than ten templates.
    sections = None
    if trade and not q:
        sections = catalogue_ui.sections_for(trade, [r["key"] for r in rows])
    return {"jobs": rows, "total": len(rows), "sections": sections}


@router.get("/jobs/{job_key}")
async def job_survey(job_key: str, lang: str = Query(default="de", pattern="^(de|en|tr|es)$"),
                     user: dict = Depends(get_current_user)):
    """The guided form for one job, ready to render.

    Each question gains a help line and a `price_effect`. There was a time when
    five questions looked like five levers and two of them were; most of the
    form now reaches the total, and `price_effect` is derived from what each
    question actually does to it rather than from how it is declared, so the
    label cannot go stale the next time a question is priced or unpriced.
    """
    pro_id = await require_pro_id(user)
    await trades.require_job(pro_id, job_key)
    try:
        # The country decides which wording a note that cites a rule uses
        # (`de_country` in the catalogue) — the same invoicing country the
        # estimate itself is computed against.
        out = dict(estimator.survey(job_key, await _country_for(pro_id)))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    out["form"] = [catalogue_ui.decorate_question(q, lang) for q in out.get("form") or []]
    # The questions were translated and the heading above them was not: the
    # form asked "Alanın durumu" under the title "Rasen mähen (pro Einsatz)".
    # Same for the notes the job always carries, which are the first thing a
    # pro reads on an unfamiliar template.
    out["job"] = {**out["job"],
                  "label": catalogue_i18n.translate(out["job"]["label_de"], lang)}
    out["always_notes"] = [{**n, "text": catalogue_i18n.translate(n["de"], lang)}
                           for n in out.get("always_notes") or []]
    return out


LANG_QUERY = Query(default="de", pattern="^(de|en|tr|es)$")


@router.post("")
async def compute(body: EstimateIn, lang: str = LANG_QUERY,
                  user: dict = Depends(get_current_user)):
    """Answers in, estimate out. Creates nothing.

    Deliberately does not store the estimate: the screen recalculates on every
    keystroke, and saving here would write a row per digit typed. Storing is an
    explicit act — /save, or creating a quote.

    `lang` renders the text and nothing else. The arithmetic never sees it: the
    same answers give the same total in all four languages, which is the whole
    reason translation happens here and not in the estimator.
    """
    pro_id = await require_pro_id(user)
    try:
        out = catalogue_ui.localise_estimate(await _estimate(pro_id, body), lang)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    out = dict(out)
    out["market"] = await _market_for(pro_id, body.country, out.get("lines") or [])
    # Wave E P04: § 35a class, "Passt dazu", note targets and subsidies —
    # beside the price, never in it (services/estimate_links.py).
    applicant = {**body.applicant, **catalogue_ui.customer_from_answers(body.applicant)}
    out = estimate_links.decorate(out, lang=lang, application_date=body.application_date,
                                  applicant=applicant)
    return _own_trades_only(out, await trades.enabled_for(pro_id))


def _own_trades_only(out: dict, enabled: list[str]) -> dict:
    """"Passt dazu" and a note's "Dafür gibt es …" link point only at jobs of
    the business's own trades (migration 091): a painter is not offered the
    electrician's Steckdosen job, because it could not calculate it."""
    out["cross_sell"] = [c for c in out.get("cross_sell") or []
                         if trades.job_allowed(c.get("job_key"), enabled)]
    notes = []
    for n in out.get("notes") or []:
        if n.get("target_job_key") and not trades.job_allowed(n["target_job_key"], enabled):
            n = {k: v for k, v in n.items()
                 if k not in ("target_job_key", "target_label_de", "target_label")}
        notes.append(n)
    out["notes"] = notes
    return out


class PackageIn(BaseModel):
    key: str
    inputs: dict[str, Any] = Field(default_factory=dict)
    country: Optional[str] = Field(default=None, pattern=COUNTRY_PATTERN)
    include_optional: list[str] = Field(default_factory=list)


@router.get("/packages")
async def list_packages(lang: str = Query(default="de", pattern="^(de|en|tr|es)$"),
                        user: dict = Depends(get_current_user)):
    """Wave E P04 (bundles_upsell-03): the packages of existing jobs, with
    their inputs and positions, for a picker or a lead form."""
    pro_id = await require_pro_id(user)
    enabled = await trades.enabled_for(pro_id)
    t = catalogue_i18n.translate
    # Only packages whose every position is of the business's own trades: a
    # package with one foreign position would 403 when priced (migration 091).
    return {"packages": [{
        "key": k, "label_de": b["label_de"], "label": t(b["label_de"], lang),
        "aliases_de": b.get("aliases_de") or [], "unit": b.get("unit"),
        "inputs": [{**i, "label": t(i["label_de"], lang)} for i in b.get("inputs") or []],
        "positions": [{"job_key": p["job_key"], "optional": p["optional"]}
                      for p in b["positions"]],
    } for k, b in estimate_package.bundles().items()
        if all(trades.job_allowed(p["job_key"], enabled) for p in b["positions"])]}


@router.post("/package")
async def price_package(body: PackageIn, user: dict = Depends(get_current_user)):
    """One package priced as a multi-position quote would price it: each
    position estimated, then merged (setup per trade, one container, one
    Mindesteinsatz per trade). Creates nothing."""
    pro_id = await require_pro_id(user)
    b = estimate_package.bundles().get(body.key)
    if not b:
        raise HTTPException(404, "Unknown package")
    for pos in b["positions"]:
        await trades.require_job(pro_id, pos["job_key"])
    country = body.country or await _country_for(pro_id)
    # The business's own rates, speed and VAT, as on a single estimate: a
    # package otherwise cost more or less than its positions do one by one.
    learned = await estimates_repo.calibrations(pro_id)

    def _speed(job_key: str) -> Optional[dict]:
        job = estimator.get_job(job_key)
        return calib.pick(learned, job_key=job_key, trade=job["trade"]) if job else None

    own = await _own_vat(pro_id)
    if own["treatment"] == "standard":
        # The rate of the country priced in, which a request may name.
        own = {**own, "rate": tax_rules.vat_rate("standard", country)}
    return estimate_package.estimate_package(
        body.key, body.inputs, country=country, include_optional=body.include_optional,
        vat=own, calibration_for=_speed, rates=await _rates_for(pro_id),
        region=await _region_for(pro_id, country, None))


@router.post("/versions")
async def compare_versions(body: EstimateIn, lang: str = LANG_QUERY,
                           user: dict = Depends(get_current_user)):
    """Wave E P04 (bundles_upsell-08): Gut / Besser / Best from the job's
    `version_axis` — the same answers three times, with only the version
    answer changed. 404 for a job without one."""
    pro_id = await require_pro_id(user)
    job = estimator.get_job(body.job_key)
    axis = (job or {}).get("version_axis")
    if not axis:
        raise HTTPException(404, "This job has no versions")
    out = []
    for v in axis["versions"]:
        one = body.model_copy(update={"answers": {**body.answers, axis["question"]: v["value"]}})
        est = catalogue_ui.localise_estimate(await _estimate(pro_id, one), lang)
        out.append({**v, "name": catalogue_i18n.translate(v["name_de"], lang),
                    "spec": catalogue_i18n.translate(v["spec_de"], lang),
                    "lines_net": est["lines_net"], "total_net": est["total_net"],
                    "estimate": est})
    return {"job_key": body.job_key, "question": axis["question"], "versions": out}


async def _market_for(pro_id: str, country: Optional[str], lines: list[dict]) -> dict:
    """The pooled price index for these lines (migration 086, cov-11).

    Rolling twelve months, the business's own PLZ-2 region first, then the
    country. Only cells with n >= 5 from at least three businesses exist at
    all, so whatever comes back may be shown. Never fails the estimate: the
    index is a hint beside the price, not part of it.
    """
    try:
        row = await pg.fetchrow(
            "select invoice_country, business_postal_code from pro_profiles where id = $1",
            pro_id)
        row = row or {}
        own = row.get("invoice_country")
        return await price_index.lookup(country or (own if own in ("AT", "DE") else "AT"),
                                        row.get("business_postal_code"),
                                        [ln.get("rate_key") for ln in lines])
    except Exception:  # noqa: BLE001 — a hint must not cost the estimate
        logger.exception("price index lookup failed")
        return {}


@router.post("/compare")
async def compare_tiers(body: EstimateIn, lang: str = LANG_QUERY,
                        user: dict = Depends(get_current_user)):
    """The same job at all three tiers, from one set of answers."""
    pro_id = await require_pro_id(user)
    try:
        return {"tiers": {
            t: catalogue_ui.localise_estimate(await _estimate(pro_id, body, tier=t), lang)
            for t in ("basic", "standard", "premium")}}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/save", status_code=201)
async def save_estimate(body: SaveEstimateIn, lang: str = LANG_QUERY,
                        user: dict = Depends(get_current_user)):
    """Keep an estimate without turning it into a quote.

    Worth its own endpoint because a job that was calculated and not quoted is
    real evidence. Learning only from work that was won would bias the model
    toward the jobs that were cheap enough to win.

    What is stored is the German estimate, whatever `lang` says. The stored row
    is evidence about how this business prices — it is read back by the
    calibration, compared against other rows and exported — and a table whose
    rows are in whichever language the pro happened to have selected that
    afternoon is a table you cannot group by. The response is localised; the
    record is not.
    """
    pro_id = await require_pro_id(user)
    try:
        result = await _estimate(pro_id, body)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    row = await estimates_repo.save(
        pro_id, result, job_id=body.job_id,
        calibration_applied=(result.get("calibration") or {}).get("hours_factor"))
    return {"estimate_id": str(row["id"]),
            "estimate": catalogue_ui.localise_estimate(result, lang)}


@router.get("/accuracy")
async def accuracy(user: dict = Depends(get_current_user)):
    """Predicted against measured, per job, plus what an hour actually earned.

    The last number is the one almost no small business computes for itself:
    quoted labour divided by the hours the work really took. It is usually
    well below the rate they believe they charge, and the gap is the argument
    for the whole product.
    """
    pro_id = await require_pro_id(user)
    data = await estimates_repo.accuracy(pro_id)
    data["calibrations"] = list((await estimates_repo.calibrations(pro_id)).values())
    data["min_samples"] = calib.MIN_SAMPLES
    return data


@router.post("/calibrate")
async def calibrate(user: dict = Depends(get_current_user)):
    """Rebuild every calibration for this business from its finished jobs.

    Rebuilt from scratch rather than updated incrementally, so correcting one
    bad timer entry actually fixes the number instead of leaving it baked in.
    """
    pro_id = await require_pro_id(user)
    return await estimates_repo.recompute(pro_id)


@router.post("/quote", status_code=201)
async def estimate_to_quote(body: EstimateToQuoteIn,
                            user: dict = Depends(get_current_user)):
    """See _estimate_to_quote. A quote is a new Angebot; without a job named, the job
    made for it is a new Auftrag too (services/plans.job_section)."""
    pro_id = await require_pro_id(user)
    async with plan_guard.creating(user, pro_id, "angebote",
                                   None if body.job_id else "auftraege"):
        return await _estimate_to_quote(body, pro_id)


async def _estimate_to_quote(body: EstimateToQuoteIn, pro_id: str):
    """Turn an estimate into a real quote on a job.

    The estimate's notes become the quote's assumptions, in full. They are the
    difference between an estimate and a fixed-price trap when the substrate
    turns out to be rotten, and a quote that dropped them would be worse than
    one built by hand.

    They are also the reason `body.lang` reaches the stored rows rather than
    only the response. An assumption the customer cannot read is not an
    assumption they agreed to: "Gerüst ist bauseits beizustellen" in front of a
    customer who reads only English says nothing about who pays for the
    scaffolding. So when a language is asked for, the positions and the
    assumptions are written in it — the quote is the document, and the document
    has one language.
    """
    tiers = ("basic", "standard", "premium") if body.all_tiers else (body.tier,)
    try:
        results = {t: _stamp_job(catalogue_ui.localise_estimate(
            await _estimate(pro_id, body, tier=t), body.lang)) for t in tiers}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc

    # cov-08: three tiers only where they differ. For 145 of the jobs the
    # three are the same positions at the same price, and three identical
    # options are not a choice.
    if body.all_tiers and not estimator.survey(body.job_key).get("tiers_differ"):
        raise HTTPException(400, "Für diese Leistung unterscheiden sich Basis, Standard "
                                 "und Premium nicht; bitte ein Angebot ohne Varianten anlegen.")
    # Wave D (E24): ticked optional positions, after the priced ones.
    if body.optional_on:
        for r in results.values():
            r["lines"] = list(r["lines"]) + _picked_optional(r, body.optional_on)

    ref = results[tiers[-1]]
    # The job title too. `label_de` is still on the payload, so falling back to
    # it keeps a German quote byte-identical to what this endpoint built before.
    job_title = ref["job"].get("label") or ref["job"]["label_de"]

    # No job named? Make one, from what the calculation already knows. It is a
    # lead until the quote is sent, which is exactly what it is.
    job_id = body.job_id
    created_job = None
    if job_id:
        await _attach_customer(pro_id, job_id, body.customer_id)
    else:
        created_job = await _new_job(pro_id, {
            "title": body.title or job_title,
            "category": ref["job"]["trade"],
            "customer_id": body.customer_id,
            "mode": "simple",
            "source": "manual",
        })
        job_id = str(created_job["id"])
    fields = {
        "title": body.title or job_title,
        "assumptions": ref["assumptions"] or None,
        **_validity(any(r["job"].get("site_visit_required") for r in results.values()),
                    body.kva_binding),
        # Confidence travels with the document. A quote built from a `low`
        # entry should not look identical to one built from a corroborated
        # band once it is sitting in a list a week later. The column is
        # numeric, so the catalogue's three words map onto it.
        "ai_confidence": CONFIDENCE_SCORE.get(ref["job"]["confidence"]),
        # str(): the catalogue stamps its version as an integer, and
        # concatenating it raised TypeError on every single call — this
        # endpoint had never once succeeded.
        "ai_sources": [f"estimation_catalogue/{estimator.catalogue()['version']}",
                       ref["job"]["key"]],
    }

    try:
        if body.all_tiers:
            created = await quotes_repo.create_tiers(
                pro_id, job_id,
                {t: results[t]["lines"] for t in tiers}, **fields)
        else:
            created = [await quotes_repo.create(
                pro_id, job_id, lines=ref["lines"], tier=body.tier, **fields)]
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    # Freeze what was predicted, against the tier that was actually quoted.
    # Without this there is nothing to compare the measured hours against
    # later: the catalogue moves, the pro's rates move, and "what did we say
    # in March" stops being answerable. Storing it is the entire point of the
    # loop, so a failure here must not lose the quote the pro just created —
    # they can recalculate an estimate, they cannot recover a lost document.
    quoted = results[body.tier] if body.tier in results else ref
    estimate_id = None
    try:
        row = await estimates_repo.save(
            pro_id, quoted, job_id=job_id, quote_id=str(created[0]["id"]),
            calibration_applied=(quoted.get("calibration") or {}).get("hours_factor"))
        estimate_id = str(row["id"])
    except Exception as exc:  # noqa: BLE001 — the quote is the deliverable
        logger.error("estimate snapshot not stored for quote %s: %s",
                     created[0]["id"], exc)

    return {"quotes": created, "estimate": ref, "estimate_id": estimate_id,
            "job_id": job_id, "job_created": created_job is not None}


async def _price_positions(pro_id: str, body) -> tuple[list, list, list]:
    """Each position of `body` (MultiQuoteIn or a subclass) estimated on its
    own, localised, with the pro's unticked lines and position discounts
    applied: (results, localised, parts). `parts` is what estimate_merge
    takes. Shared by the multi quote, "Aus Kalkulation hinzufügen" and the
    priced Nachtrag (Wave E P02), so all three price exactly alike."""
    if any(p.ai_unconfirmed for p in body.positions):
        # Before anything is written, on every way into a document.
        raise HTTPException(409, {"code": "ai_unconfirmed", "message":
                                  "Bitte prüfen und bestätigen Sie zuerst die Vorschläge der KI."})
    country = body.country or await _country_for(pro_id)
    rates = await _rates_for(pro_id) if body.use_own_rates else {}
    region = await _region_for(pro_id, country, body.region)

    results = []
    for pos in body.positions:
        await trades.require_job(pro_id, pos.job_key)
        cal = await _calibration_for(pro_id, pos.job_key, body.use_calibration)
        kw = {"country": country, "tier": pos.tier, "rates": rates, "calibration": cal,
              "region": region}
        if pos.hourly_rate:
            kw["hourly"] = (pos.hourly_rate, pos.hourly_rate)
        if pos.qty_overrides:
            kw["qty_overrides"] = pos.qty_overrides
        if pos.rate_overrides:
            kw["rate_overrides"] = pos.rate_overrides
        kw.update(_crew_ek_kw(pos))
        try:
            results.append(estimator.estimate(pos.job_key, pos.answers, **kw))
        except LookupError as exc:
            raise HTTPException(404, f"{pos.job_key}: {exc}") from exc

    localised = [_stamp_job(catalogue_ui.localise_estimate(r, body.lang)) for r in results]

    parts = []
    for pos, r in zip(body.positions, localised):
        if pos.excluded:
            drop = set(pos.excluded)
            r["lines"] = [ln for ln in r["lines"] if ln.get("rate_key") not in drop]
        # Copies: the merge edits quantities and descriptions, and in German
        # `r` is the estimate itself, whose snapshot is stored below as the
        # prediction for this position on its own.
        # `_pos`: the Nachlass goes on after the merge (apply_nachlass).
        copies = [{**ln, "_pos": len(parts)} for ln in r["lines"]]
        # Wave E P01: "Bad: Wandfliesen verlegen", and the pro's remark.
        apply_position_text(copies, pos.label, pos.note)
        parts.append({"result": r, "lines": copies, "excluded": pos.excluded})
    return results, localised, parts


class MaterialsIn(BaseModel):
    """The calculator's positions as /quote/multi takes them, for the material
    list. Prices play no part in it, so neither do the own rates."""
    positions: list[PositionIn] = Field(min_length=1, max_length=40)
    country: Optional[str] = Field(default=None, pattern=COUNTRY_PATTERN)
    region: Optional[str] = Field(default=None, pattern=region_mod.REGION_PATTERN)
    use_own_rates: Literal[False] = False
    use_calibration: Literal[False] = False
    lang: Literal["de"] = "de"


@router.post("/materials")
async def estimate_materials(body: MaterialsIn, user: dict = Depends(get_current_user)):
    """What to buy for the positions on the screen (services/materials.py).
    For the business only: no quote, portal or website calculator shows it."""
    pro_id = await require_pro_id(user)
    _, localised, _ = await _price_positions(pro_id, body)
    for pos, r in zip(body.positions, localised):
        r["lines"] = r["lines"] + _picked_optional(r, pos.optional_on)
    return materials.material_list(localised)


@router.post("/quote/multi", status_code=201)
async def multi_position_quote(body: MultiQuoteIn,
                               user: dict = Depends(get_current_user)):
    """See _multi_position_quote. A quote is a new Angebot; without a job named, the job
    made for it is a new Auftrag too (services/plans.job_section)."""
    pro_id = await require_pro_id(user)
    async with plan_guard.creating(user, pro_id, "angebote",
                                   None if body.job_id else "auftraege"):
        return await _multi_position_quote(body, pro_id)


async def _multi_position_quote(body: MultiQuoteIn, pro_id: str):
    """Several priced positions, one quote.

    Each position is estimated on its own — same arithmetic, same catalogue,
    same guardrails as the single-position endpoint, because it is literally
    the same `estimator.estimate` call. Nothing here reprices anything: this
    concatenates lines and joins assumptions.

    Two decisions worth stating, because both could reasonably have gone the
    other way:

    **The assumptions are merged and deduplicated.** Six positions on one
    bathroom carry the same "Möbel werden bauseits ausgeräumt" six times, and
    a quote that says it six times reads as a document nobody proofread. First
    occurrence wins so the order still follows the positions.

    **Confidence is the lowest of the positions, not the average.** A quote
    that is 90 % solid and 10 % guesswork is a quote with guesswork in it, and
    averaging would hide exactly the position that needs the site visit.
    """
    if not body.positions:
        raise HTTPException(400, "at least one position is required")

    results, localised, parts = await _price_positions(pro_id, body)
    # One visit, charged once: the setup merged per trade (E7), one
    # Mindesteinsatz per trade (E6), one container and one Notdienst-Anfahrt
    # per quote (E11, E2). See services/estimate_merge.py; the card applies
    # the same rules to the total it shows above this button.
    lines, merged = estimate_merge.quote_lines(
        parts,
        suffix=catalogue_i18n.translate(estimator.SETUP_MERGE_SUFFIX, body.lang),
        min_label=catalogue_i18n.translate(estimator.MIN_CALLOUT_LABEL, body.lang),
        one_visit=body.one_visit,
        work_time=(body.work_time.model_dump() if body.work_time else None),
        lang=body.lang)
    estimate_merge.apply_nachlass(lines, _nachlass(body))
    # Wave D (E24): the optional positions the pro ticked, after everything
    # priced — after the merge, which must not count them (they are not in
    # the price until the customer picks one).
    for pos, r in zip(body.positions, localised):
        extra = _picked_optional(r, pos.optional_on, pos.discount_pct)
        apply_position_text(extra, pos.label, None)
        lines += extra
    # `position` is 1..n within each estimate, so concatenating produces six
    # lines numbered 1 and the quote renders them in whatever order the
    # database returns. Renumbered across the whole document.
    for i, ln in enumerate(lines, start=1):
        ln["position"] = i

    # Before anything is written — not even the lead job.
    refused = price_mismatch(body.expected_lines_net, lines)
    if refused:
        raise HTTPException(409, refused)
    check_total(body, lines)

    seen: set[str] = set()
    assumptions = []
    for r in localised:
        for note in (r["assumptions"] or "").split("\n"):
            if note and note not in seen:
                seen.add(note)
                assumptions.append(note)

    ref = localised[0]
    title = body.title or (ref["job"].get("label") or ref["job"]["label_de"])
    if len(localised) > 1:
        title = body.title or f"{title} + {len(localised) - 1}"

    job_id = body.job_id
    created_job = None
    if job_id:
        await _attach_customer(pro_id, job_id, body.customer_id)
    else:
        created_job = await _new_job(pro_id, {
            "title": title,
            "category": ref["job"]["trade"],
            "customer_id": body.customer_id,
            "mode": "simple",
            "source": "manual",
        })
        job_id = str(created_job["id"])

    worst = min((CONFIDENCE_SCORE.get(r["job"]["confidence"], 0.35) for r in localised),
                default=0.35)
    try:
        created = [await quotes_repo.create(
            pro_id, job_id, lines=lines, tier=body.positions[0].tier,
            title=title, discount_pct=body.discount_pct,
            assumptions="\n".join(assumptions) or None,
            **_validity(any(r["job"].get("site_visit_required") for r in localised),
                        body.kva_binding),
            ai_confidence=worst,
            ai_sources=[f"estimation_catalogue/{estimator.catalogue()['version']}"]
                       + [r["job"]["key"] for r in localised])]
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    # One snapshot per position, all pointing at the same quote. The accuracy
    # loop compares predicted against measured *per job type*; storing the
    # merged document would make six job types indistinguishable and teach the
    # calibration nothing.
    estimate_ids = []
    for pos, r in zip(body.positions, results):
        # Wave E P01: the position's label and Aufmaß travel with its
        # snapshot; the quote PDF prints the Aufmaßblatt from there.
        if pos.label:
            r["position_label"] = _clean_label(pos.label)
        if pos.aufmass and pos.aufmass.rows:
            r["aufmass"] = pos.aufmass.model_dump()
        try:
            row = await estimates_repo.save(
                pro_id, r, job_id=job_id, quote_id=str(created[0]["id"]),
                calibration_applied=(r.get("calibration") or {}).get("hours_factor"))
            estimate_ids.append(str(row["id"]))
        except Exception as exc:  # noqa: BLE001 — the quote is the deliverable
            logger.error("estimate snapshot not stored for quote %s (%s): %s",
                         created[0]["id"], r["job"]["key"], exc)

    total = [round(sum(r["total_net"][0] for r in localised), 2),
             round(sum(r["total_net"][1] for r in localised), 2)]
    return {"quotes": created, "positions": localised, "total_net": total,
            # As the document totals it (each line to the cent), before Nachlass.
            "lines_net": estimator.printed_net(lines),
            "merged": {k: merged[k] for k in ("setup_cut", "dropped", "min_callout",
                                              "work_time")},
            "estimate_ids": estimate_ids, "job_id": job_id,
            "job_created": created_job is not None}


# ── Wave E P02: append to a draft, price a Nachtrag ──────────────────────

class AppendIn(BaseModel):
    """"Aus Kalkulation hinzufügen" (calc_tool-17): positions priced on the
    estimate screen, appended to a draft quote. Pricing as MultiQuoteIn."""
    positions: list[PositionIn] = Field(min_length=1, max_length=40)
    country: Optional[str] = Field(default=None, pattern=COUNTRY_PATTERN)
    region: Optional[str] = Field(default=None, pattern=region_mod.REGION_PATTERN)
    use_own_rates: bool = True
    use_calibration: bool = True
    lang: str = Field(default="de", pattern="^(de|en|tr|es)$")
    # The net the calculator showed for the new positions (before Nachlass,
    # before the merge with the draft's lines), as on MultiQuoteIn.
    expected_lines_net: Optional[float] = Field(default=None, ge=0, le=100_000_000)
    # The same after the positions' Nachlass: the figure above the button.
    expected_net: Optional[float] = Field(default=None, ge=0, le=100_000_000)


def _merge_kw(lang: str) -> dict:
    return {"suffix": catalogue_i18n.translate(estimator.SETUP_MERGE_SUFFIX, lang),
            "min_label": catalogue_i18n.translate(estimator.MIN_CALLOUT_LABEL, lang)}


def _new_assumptions(localised: list[dict], have: Optional[str]) -> Optional[str]:
    """The draft's assumptions with the new positions' ones added, each once."""
    out = [a for a in (have or "").split("\n") if a]
    seen = set(out)
    for r in localised:
        for note in (r["assumptions"] or "").split("\n"):
            if note and note not in seen:
                seen.add(note)
                out.append(note)
    return "\n".join(out) or None


@router.post("/quote/{quote_id}/append")
async def append_to_quote(quote_id: str, body: AppendIn,
                          user: dict = Depends(get_current_user)):
    """Price positions and append them to a draft (calc_tool-17).

    The draft's own lines and the new ones go through the same three merge
    rules as a multi quote (services/estimate_merge.append_lines): one
    container and one Notdienst-Anfahrt per quote, the setup charged once per
    trade (the dearest whole, every further one at 25 %), one Mindesteinsatz
    per trade. A draft only; a sent quote is changed by a new version."""
    from services import quote_model
    pro_id = await require_pro_id(user)
    q = await quotes_repo.get(pro_id, quote_id)
    if not q:
        raise HTTPException(404, "Quote not found")
    if q["status"] != "draft":
        raise HTTPException(409, "Nur ein Entwurf kann ergänzt werden. Änderungen an einem "
                                 "versendeten Angebot bitte als neue Version speichern.")
    results, localised, parts = await _price_positions(pro_id, body)
    # What the card showed: the new positions merged among themselves.
    probe, _ = estimate_merge.quote_lines(
        [{**p, "lines": [dict(ln) for ln in p["lines"]]} for p in parts], **_merge_kw(body.lang))
    refused = price_mismatch(body.expected_lines_net, probe)
    if refused:
        raise HTTPException(409, refused)
    estimate_merge.apply_nachlass(probe, _nachlass(body))
    check_total(body, probe)

    existing = [tax_rules.carried_line(dict(ln)) for ln in q["lines"]]
    before = estimate_merge.net_after([ln for ln in existing if quote_model.counts(ln)])
    lines, merged = estimate_merge.append_lines(
        existing, parts, counts=quote_model.counts, **_merge_kw(body.lang))
    estimate_merge.apply_nachlass(lines, _nachlass(body))
    for pos, r in zip(body.positions, localised):
        extra = _picked_optional(r, pos.optional_on, pos.discount_pct)
        apply_position_text(extra, pos.label, None)  # Wave E P01, as the multi quote
        lines += extra
    for i, ln in enumerate(lines, start=1):
        ln["position"] = i
    try:
        await quotes_repo.replace_lines(pro_id, quote_id, lines)
        out = await quotes_repo.update_draft(pro_id, quote_id, {
            "assumptions": _new_assumptions(localised, q.get("assumptions"))})
    except PermissionError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    for pos, r in zip(body.positions, results):
        # Wave E P01: label and Aufmaß ride on the snapshot, so the quote PDF
        # prints the Aufmaßblatt of an appended position too.
        if pos.label:
            r["position_label"] = _clean_label(pos.label)
        if pos.aufmass and pos.aufmass.rows:
            r["aufmass"] = pos.aufmass.model_dump()
        try:
            await estimates_repo.save(
                pro_id, r, job_id=str(q["job_id"]), quote_id=quote_id,
                calibration_applied=(r.get("calibration") or {}).get("hours_factor"))
        except Exception as exc:  # noqa: BLE001 — the quote is the deliverable
            logger.error("estimate snapshot not stored for quote %s (%s): %s",
                         quote_id, r["job"]["key"], exc)
    after = estimate_merge.net_after([ln for ln in lines if quote_model.counts(ln)])
    return {"quote": out, "added_net": round(after - before, 2),
            "lines_net": estimator.printed_net(probe),
            "merged": {k: merged[k] for k in ("setup_cut", "dropped", "min_callout")}}


class ChangeOrderEstimateIn(AppendIn):
    """"Nachtrag kalkulieren" (calc_tool-13): positions priced like a multi
    quote, written as a Nachtrag on a job with its positions (migration
    089). `same_site`: the crew is already on this Baustelle, so the setup,
    the Mindesteinsatz and the Notdienst-Anfahrt are not charged again."""
    job_id: str
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    same_site: bool = True
    # Wave E P03, as on MultiQuoteIn: the bar applies them to the Nachtrag's
    # total, so the price check has to as well.
    one_visit: bool = False
    work_time: Optional[WorkTimeIn] = None


@router.post("/change-order", status_code=201)
async def change_order_from_estimate(body: ChangeOrderEstimateIn,
                                     user: dict = Depends(get_current_user)):
    from repositories import pm as pm_repo
    from services import quote_model
    pro_id = await require_pro_id(user)
    results, localised, parts = await _price_positions(pro_id, body)
    kw = {**_merge_kw(body.lang), "one_visit": body.one_visit,
          "work_time": body.work_time.model_dump() if body.work_time else None,
          "lang": body.lang}
    # Untouched copies: the merge edits lines in place.
    fresh = [{**p, "lines": [dict(ln) for ln in p["lines"]]} for p in parts]
    lines, merged = estimate_merge.quote_lines(parts, **kw)
    cut = 0.0
    if body.same_site:
        lines, cut = estimate_merge.same_site_lines(fresh, **kw)
    # Against the lines that are written: on the same site the setup, the
    # Mindesteinsatz and the Notdienst-Anfahrt are not in the price shown.
    refused = price_mismatch(body.expected_lines_net, lines)
    if refused:
        raise HTTPException(409, refused)
    estimate_merge.apply_nachlass(lines, _nachlass(body))
    if not lines or estimator.printed_net(lines) <= 0:
        raise HTTPException(422, "Ein Nachtrag braucht einen Betrag über 0 €.")
    check_total(body, lines)
    ref = localised[0]
    title = body.title or (ref["job"].get("label") or ref["job"]["label_de"])
    if len(localised) > 1 and not body.title:
        title = f"{title} + {len(localised) - 1}"
    by_kind: dict[str, float] = {}
    for ln in lines:
        by_kind[ln["kind"]] = by_kind.get(ln["kind"], 0.0) + estimate_merge.line_net(ln)
    # The portal shows the description, and the decision hash covers it: the
    # customer approves the positions, not only a total.
    # Its Nachlass is one line at the end, as on the quote.
    bottom = quote_model.bottom_discounts(lines)

    def cut_text(ln: dict) -> str:
        if not ln.get("discount_pct") or id(ln) in bottom["full"]:
            return ""
        eur = quote_model.discount_eur(ln, lines)
        return (f" abzüglich {de_num(ln['discount_pct'])} %" if eur is None
                else f" abzüglich € {de_num(eur, 2)}")

    breakdown = "\n".join(
        f"{de_num(ln['qty'])} {ln['unit']} {ln['description']} à € {de_num(ln['unit_price'], 2)}"
        + cut_text(ln)
        for ln in lines)
    if bottom["off"]:
        share = f" {de_num(bottom['pct'])} %" if bottom["pct"] else ""
        breakdown += f"\nRabatt{share}: −€ {de_num(bottom['off'], 2)}"
    try:
        co = await pm_repo.create_priced_change_order(pro_id, body.job_id, {
            "title": title,
            "description": "\n".join(filter(None, [body.description, breakdown])),
            "kind": max(by_kind, key=by_kind.get),
        }, lines)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"change_order": co, "same_site_cut": cut,
            "merged": {k: merged[k] for k in ("setup_cut", "dropped", "min_callout")}}
