"""Catalogue schema — DE/AT trade estimation coefficients.

Design rules, learned from v0 and v1:

 1. TIME is the primitive, not price. Every operation carries hours per unit.
    Price falls out of the pro's own hourly rate. A catalogue of €/m² ages
    badly and cannot be validated; a catalogue of h/m² is a physical claim.

 2. Setup is separate from work. Fixed hours per job that do not scale with
    area — arrive, protect, carry, mask, clean. This is what makes small jobs
    expensive per m² and it is the thing pros most often under-quote.

 3. Uplifts are ADDITIVE, never multiplicative. Stacking multipliers produced
    a 5.7x worst case that no customer would sign.

 4. Every job type declares a MARKET BAND (€/m² or € total, DE and AT) that
    the computed result must land inside. A coefficient that produces a price
    outside the band is wrong, and the harness fails it. This is the only
    defence against a plausible-looking catalogue that quietly loses money.

 5. Debris is kg, not m3. For Bauschutt weight binds before volume — 60 m2 of
    Dickbett is 4,500 kg in 4.1 m3, so the container is chosen by weight and
    disposal is billed per tonne.
"""
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Optional

# The operation-quantity arithmetic is shared with the app's estimator, so the
# generator loads it from `backend/services/` rather than keeping a copy.
_BACKEND = str(pathlib.Path(__file__).resolve().parents[2])
if _BACKEND not in sys.path:
    sys.path.append(_BACKEND)
from services import op_quantity as _opq  # noqa: E402
from services import tax_rules as _tax  # noqa: E402

# The standard VAT factor per country, from the app's own tax table (AT 20 %,
# DE 19 %), for the one place the catalogue needs it: turning a band recorded
# gross into the net figure every estimate is compared with (E18).
VAT_STANDARD = {c: 1 + _tax.RATES[c]["standard"] / 100 for c in ("AT", "DE")}

Range = tuple[float, float]


@dataclass
class Operation:
    """One line of work within a job. Produces a quote position."""
    key: str
    label_de: str
    unit: str                       # m2 | lfm | Stk | psch | h
    hours_per_unit: Range           # the physical claim
    kind: str = "labor"             # labor | material | travel | disposal
    material_per_unit: Range = (0.0, 0.0)   # EUR of material per unit
    waste_factor: float = 0.0       # Verschnitt on material only
    debris_kg_per_unit: Range = (0.0, 0.0)
    # Not all debris costs the same to get rid of. Charging Bauschutt rates for
    # clean excavated soil overstated paving by nearly 100 EUR/m2; charging them
    # for Sperrmüll understates a clearance badly in the other direction.
    debris_type: str = "bauschutt"
    optional: bool = False
    tier_min: str = "basic"         # basic | standard | premium
    note_keys: list[str] = field(default_factory=list)
    # Travel and work done away from the site — Anfahrt, workshop fabrication,
    # writing a report, scaffold rent — take no longer in an occupied Altbau
    # up a narrow stair, and are no dearer at night. The engine leaves the
    # condition, access and Notdienst uplifts off an operation that sets this
    # (Wave B contract §4; svc-04, mon-14).
    uplift_exempt: bool = False
    # A fixed fee per call-out rather than hours or material: EUR net per
    # country, priced once per quote. Only `notdienst_anfahrt` uses it, with
    # `only_if="notdienst"` (contract §6). A country without a figure gets no
    # line, and an engine that does not read these prices nothing for it.
    fee_net: dict = field(default_factory=dict)
    only_if: str = ""
    # The skip this operation's debris goes into, a key of CONTAINER_FEE; the
    # engine prices the container once per quote (contract §3).
    container: str = ""
    # Wave C: where this operation's quantity comes from, when it is not the
    # job's own. One field for what elektrik (`per_job`, `qty_from` per
    # socket), Fliesen/Boden (`qty_rule`) and Sanitär (`qty_from`) each named
    # on their own branch; `services/op_quantity.py` is the one place that
    # reads it, and documents the values:
    #   ""             the job's quantity
    #   "once"         once per job — the FI in front of three outdoor
    #                  sockets, a pressure test on a riser priced per lfm
    #   "sqrt:<k>"     k x the square root of the job's quantity, a room's
    #                  edge from its floor area (k = 4 for a square room)
    #   "<key>"        the answer to that number question (its default while
    #                  unanswered): the lfm of Kantenprofil, the floors crossed
    #   "each:<key>"   the job's quantity times that answer: metres of cable
    #                  per socket on a job priced per socket
    qty_from: str = ""
    # Wave C (Sanitär, san-05/07/10/11). `rate_trade` on an OPERATION prices
    # that one line at another `hourly_rates` row — the tiler and the
    # electrician inside a full bathroom. Not `JobType.rate_trade` (Wave B),
    # which sets the rate class of the whole job. The pro's own hourly does
    # not reach such a line; a learned rate for the line still does.
    rate_trade: str = ""
    # No Notdienst factor on this line: the repair after a night's
    # make-safe is done on the next working day.
    weekday_rate: bool = False
    # Garten audit: this line's hours come from their own sourced price, so the
    # job's per-country `hours_factor` does not touch them (the stump beside a
    # felled tree: daibau prices it apart from the felling).
    sourced_hours: bool = False
    # Holz audit. Labour done in the workshop: § 35a EStG covers only work in
    # the household (BFH 13.05.2020, VI R 4/18), so these hours are left out
    # of the figure on the quote and the invoice. No effect on the price.
    offsite: bool = False
    # An `uplift_exempt` line that an answer scoped to it (`uplift_ops`) still
    # moves: a lacquered cabinet takes the workshop longer, a narrow stair
    # does not. Opt-in, so every other exempt line keeps its price.
    answers_apply: bool = False
    # Fliesen/Boden audit: the material where the two countries' pages give
    # another price for the same thing (an accelerator for a quick screed:
    # 10-22 EUR/m² in Austria, 3-5 in Germany). {"AT": Range}; a country that
    # is not named keeps `material_per_unit`.
    material_by_country: dict = field(default_factory=dict)


def material(op, country: str) -> Range:
    """The operation's material per unit in `country`."""
    return op.material_by_country.get(country) or op.material_per_unit


def op_qty(job, op, qty: float, answers: Optional[dict] = None) -> float:
    """The quantity `op` is priced at on `job` — `services.op_quantity.op_qty`
    with the answer and default looked up on the generator's dataclasses.
    The harness (`engine.py`), the disposal economics, `note_claims` and the
    export all call this, and the estimator calls the same core."""
    key = _opq.source_question(op.qty_from)
    if key is None:
        return _opq.op_qty(op.qty_from, qty)
    q = next((x for x in job.guided_form if x.key == key), None)
    return _opq.op_qty(op.qty_from, qty, (answers or {}).get(key),
                       q.default if q is not None else None)


@dataclass
class Question:
    """One tap in the guided survey.

    `affects` says what the answer changes: the quantity, a coefficient
    variant, or only which notes are attached. Keeping that explicit is what
    stops the form asking things that do not change the number — the fastest
    way to make a tradesperson stop using it.

    For a long time `affects="variant"` was a promise the arithmetic did not
    keep. The estimator read quantity, condition, access and the Notdienst flag
    and nothing else, so all five Untergrund options on an Innenanstrich moved
    the price by exactly €0 while Zustand moved it by €307 — and the pro had no
    way to tell which was which. Tile format, laying pattern, tree size, wall
    build-up, how filthy the carpet was: recorded, printed on the quote as an
    assumption, and absent from the number underneath it.

    The three fields below are how a question says what its answers cost.

    `uplift` and `material_uplift` are ADDITIVE, in the same pool as condition
    and access, never multiplicative — stacking multipliers produced a 5.7x
    worst case in v0 that no customer would have signed. `{"diagonal": (0.10,
    0.18)}` means diagonal laying costs 10–18 % more labour than the default
    answer does, on top of whatever else is true of the job.

    `drops` removes operations outright, and `drops_disposal` removes only
    what an operation costs to get rid of while keeping its hours. Those are
    not surcharges in reverse — the work genuinely is not happening — and
    expressing them as a negative uplift would spread the saving across
    positions that never had the cost in them.

    The second one exists because "Grünschnitt verbleibt vor Ort" already
    printed *"der Entsorgungsanteil entfällt"* on the quote while the total
    went on containing the tip fee, and dropping the whole operation would
    have been just as wrong in the other direction: somebody still rakes the
    clippings up, they just do not drive them anywhere.

    **The default answer always costs nothing.** Every market band in the
    catalogue was validated with no answers given, so an option that moved the
    price from the default would silently invalidate the band it was checked
    against. `validate_questions` fails the build on it.
    """
    key: str
    label_de: str
    type: str                      # number | choice | bool
    unit: str = ""
    options: list = field(default_factory=list)   # [(value, label_de)]
    affects: str = "note"          # qty | variant | condition | access | note
    default: object = None
    note_if: dict = field(default_factory=dict)   # {answer: note_key}
    help_de: str = ""
    uplift: dict = field(default_factory=dict)          # {answer: Range} labour
    material_uplift: dict = field(default_factory=dict)  # {answer: Range}
    drops: dict = field(default_factory=dict)            # {answer: [op key]}
    drops_disposal: dict = field(default_factory=dict)   # {answer: [op key]}
    # {"condition": [uplift key, ...]}: this question's uplift does not apply
    # when the shared condition (or access) answer is one of these. For a cost
    # that axis already prices — "Voll möbliert" in a flat answered "bewohnt"
    # is the same furniture the occupancy uplift already pays to cover and
    # move, and counting it twice put up to +28 % on top of +75 %.
    uplift_void_if: dict = field(default_factory=dict)
    # {answer: [op key]}: operations that exist only when this answer is
    # given — the reverse of `drops`. A gate, an old surface to break out, a
    # 24-hour standby, the removal firm packing the boxes, a Halteverbotszone:
    # work that is not there by default and has its own price when it is.
    # One rule for every family (Wave C: garten gar-08/09, service svc-06,
    # fenster, elektrik, Fliesen/Boden): an operation named in any question's
    # `adds` is off unless that answer was given; it may also be declared
    # `optional=True` (it is then on exactly when added); the default answer
    # may not add anything, so a form left at its defaults prices exactly what
    # the market band was checked at; and the operation must exist.
    adds: dict = field(default_factory=dict)
    # {"qty_at_least": x}: the answer is not asked but derived from the
    # quantity — True when it is at least x (Wave C, mal-07: "mehr als 0,5 m²
    # befallen" was a separate tap that disagreed with the area typed above
    # it). The estimator sets it; the survey leaves it off the form.
    # Wave E P14-data-service: {"qty_from_area": {condition answer: factor}}
    # runs the other way: a number (the Wohnfläche) that sets the job's
    # quantity, times the factor for the condition answer ("*" where the job
    # has no condition axis), when no quantity was given. Asked on the lead
    # form; the pro's card keeps the quantity field.
    # {"pv_over_limit": True}: a yes/no about the PV system's size, asked on a
    # DE 0 % job whose own quantity is not that size (a battery in kWh). Yes
    # leaves the business's standard rate (`estimator.pv_zero_applies`).
    derive: dict = field(default_factory=dict)
    # Wave D (gar-12): {answer: Range}, an ADDITIVE share on the debris of
    # every operation of the job, in its own pool (the labour `uplift` never
    # reached the tonnage). "Nur eine Seite" of a hedge is half the clippings,
    # a pool over 8 x 4 m nearly twice the spoil. Floor at -1.0 (no debris);
    # the default answer carries none, like every other answer table.
    debris_uplift: dict = field(default_factory=dict)
    # Wave E P03 (fenster_tueren-01, elektrik-16): {answer: [op key]}, the
    # operations an answer's `material_uplift` / `uplift` applies to. Unset,
    # the answer's range goes into the job-wide pool as before and reaches
    # every material (or labour) line: "Aluminium" made the Entsorgung and
    # the Fensterbank of a window 2.23x dearer, "Beton" would make the
    # Verteiler dearer as well as the chase. Set, the range is added to the
    # named operations only, on top of the shared pool, and is clamped at
    # MAX_UPLIFT per operation. Mechanism only: the data packages set it.
    material_uplift_ops: dict = field(default_factory=dict)
    uplift_ops: dict = field(default_factory=dict)
    # {answer: {op key: German line text}}: how the quote line of an operation
    # reads under this answer, where the answer changes what the line is
    # ("Latexfarbe" instead of "Dispersionsfarbe", "6 Wochen" instead of "4").
    # Words only; the default answer uses the operation's own label.
    op_labels: dict = field(default_factory=dict)
    # Sanitär audit: {other question: [answers]}. While the other question
    # has one of these answers this one means nothing (the cistern of a WC
    # being rebuilt as a wall-hung one, the apron of a freestanding bath):
    # its answer is neither priced nor noted and the card does not show it.
    # Read by `services/answer_match.ignored_questions`.
    ignored_if: dict = field(default_factory=dict)


def validate_questions(jobs) -> None:
    """The guardrails on what a question is allowed to do to a price.

    Four of them, each because the alternative is a wrong quote rather than an
    untidy file:

     1. The default answer costs nothing, or the job's market band — checked
        with no answers given — stops describing what the app quotes.
     2. An uplift names an answer the question actually offers, so a typo
        cannot become an option that is silently free.
     3. A dropped operation exists on the job, so `belag_bauseits` cannot go on
        quietly failing to remove the material it promises to remove.
     4. Ranges run low-to-high and never below -1.0, which would price labour
        as a credit.
     5. A choice question opens on one of its own options and a yes/no
        question on True or False. A default of None renders as a blank
        select (the form seeds only non-null defaults), and a default that is
        not offered can never be the answer the band was validated at.

    Bool answers are stored under the string keys "True"/"False" (JSON has no
    other kind of key) while `default` is a real bool. Rule 1 used to look the
    default up only as given, so `table.get(True)` missed the "True" entry and
    a default that carried a 20-45 % uplift passed — `elektrik.aussensteckdose`
    opened 15 % above the price its band had been checked at. Every lookup of
    an answer below therefore tries the value and then its string form, the
    same two spellings the estimator accepts.
    """
    def _get(table, answer):
        hit = table.get(answer)
        return hit if hit is not None else table.get(str(answer))

    problems: list[str] = []
    for j in jobs:
        ops = {o.key for o in j.operations}
        # Wave C: an operation's own rate names a row that exists in both
        # countries (its own quantity is checked below, `rule_problem`).
        for o in j.operations:
            if o.rate_trade and not all(o.rate_trade in HOURLY[c] for c in HOURLY):
                problems.append(f"{j.key}/{o.key}: no hourly rate {o.rate_trade!r}")
        for q in j.guided_form:
            offered = {v for v, _ in q.options} or {True, False}
            if q.type == "choice" and q.default not in offered:
                problems.append(
                    f"{j.key}/{q.key}: default {q.default!r} is not one of its options")
            if q.type == "bool" and not isinstance(q.default, bool):
                problems.append(f"{j.key}/{q.key}: a yes/no question needs a True/False default, "
                                f"not {q.default!r}")
            for name, table in (("uplift", q.uplift),
                                ("material_uplift", q.material_uplift),
                                ("debris_uplift", q.debris_uplift)):
                for answer, rng in table.items():
                    if answer not in offered and str(answer) not in {str(o) for o in offered}:
                        problems.append(f"{j.key}/{q.key}: {name} for unoffered {answer!r}")
                    if not (isinstance(rng, tuple) and len(rng) == 2):
                        problems.append(f"{j.key}/{q.key}: {name}[{answer!r}] is not a range")
                        continue
                    if rng[0] > rng[1]:
                        problems.append(f"{j.key}/{q.key}: {name}[{answer!r}] runs backwards")
                    if rng[0] < -1.0 or (rng[0] == -1.0 and name != "debris_uplift"):
                        problems.append(f"{j.key}/{q.key}: {name}[{answer!r}] would invert the price")
                if q.default is not None and (_get(table, q.default) or (0.0, 0.0)) != (0.0, 0.0):
                    problems.append(
                        f"{j.key}/{q.key}: the default answer {q.default!r} carries a "
                        f"{name} — the market band was validated without it")
            for name, table in (("drops", q.drops),
                                ("drops_disposal", q.drops_disposal),
                                ("adds", q.adds)):
                for answer, keys in table.items():
                    if answer not in offered and str(answer) not in {str(o) for o in offered}:
                        problems.append(f"{j.key}/{q.key}: {name} for unoffered {answer!r}")
                    for k in keys:
                        if k not in ops:
                            problems.append(
                                f"{j.key}/{q.key}: {name} names {k!r}, which the job has not got")
                if q.default is not None and _get(table, q.default):
                    problems.append(f"{j.key}/{q.key}: the default answer {name}")
            # Wave E P03: an ops scope names an answer that carries the range
            # it scopes, and operations of this job that have what it scales
            # (material for `material_uplift_ops`, hours for `uplift_ops`).
            for name, table, ranges, attr in (
                    ("material_uplift_ops", q.material_uplift_ops, q.material_uplift,
                     "material_per_unit"),
                    ("uplift_ops", q.uplift_ops, q.uplift, "hours_per_unit")):
                for answer, keys in table.items():
                    if _get(ranges, answer) is None:
                        problems.append(f"{j.key}/{q.key}: {name}[{answer!r}] scopes an answer "
                                        f"with no {name[:-4]}")
                    if not keys:
                        problems.append(f"{j.key}/{q.key}: {name}[{answer!r}] names no operation")
                    for k in keys:
                        op = next((o for o in j.operations if o.key == k), None)
                        if op is None:
                            problems.append(f"{j.key}/{q.key}: {name} names {k!r}, "
                                            "which the job has not got")
                        elif not any(getattr(op, attr)):
                            problems.append(f"{j.key}/{q.key}: {name} names {k!r}, "
                                            f"which has no {attr}")
            # `ignored_if` names another question of this job and answers it
            # offers, never on a quantity, and at most two deep.
            for other, values in q.ignored_if.items():
                ctrl = next((x for x in j.guided_form if x.key == other), None)
                deep = ctrl is not None and any(
                    x.ignored_if for x in j.guided_form if x.key in ctrl.ignored_if)
                if ctrl is None or ctrl is q or deep or q.affects == "qty":
                    problems.append(f"{j.key}/{q.key}: ignored_if cannot use {other!r}")
                    continue
                known = {str(v) for v, _ in ctrl.options} or {"True", "False"}
                if not values or not {str(v) for v in values} <= known:
                    problems.append(f"{j.key}/{q.key}: ignored_if {other} {values!r} unoffered")
            # A line text names an offered answer, an operation of this job
            # and something other than the default; two questions may not
            # rename the same line (the form's order would decide).
            for answer, labels in q.op_labels.items():
                if str(answer) not in {str(o) for o in offered}:
                    problems.append(f"{j.key}/{q.key}: op_labels for unoffered {answer!r}")
                if str(answer) == str(q.default):
                    problems.append(f"{j.key}/{q.key}: op_labels on the default {answer!r}")
                for k, text in labels.items():
                    if k not in ops or not str(text).strip():
                        problems.append(f"{j.key}/{q.key}: op_labels[{answer!r}] {k!r}: {text!r}")
                    if any(k in row for qq in j.guided_form if qq is not q
                           for row in qq.op_labels.values()):
                        problems.append(f"{j.key}/{q.key}: {k!r} is renamed by two questions")
            # `adds` (one rule for every family, see Question.adds): the
            # loop above checks the answer is offered, the operation exists
            # and the default adds nothing. An added operation need not be
            # `optional` — garten's are not — because an operation any answer
            # can add is off until that answer is given, so it cannot be
            # priced twice.
            # A void rule must name a shared axis and keys that axis prices,
            # or it silently never fires.
            for axis, keys in q.uplift_void_if.items():
                table = {"condition": COND_UPLIFT, "access": ACCESS_UPLIFT}.get(axis)
                if table is None:
                    problems.append(f"{j.key}/{q.key}: uplift_void_if names {axis!r}")
                    continue
                for k in keys:
                    if k not in table:
                        problems.append(f"{j.key}/{q.key}: uplift_void_if {axis} {k!r} unknown")
            # An operation one answer adds and another drops would be priced
            # by whichever question the form happens to list first.
            for answer, keys in q.adds.items():
                for k in keys:
                    if any(k in v for qq in j.guided_form for v in qq.drops.values()):
                        problems.append(f"{j.key}/{q.key}: adds {k!r}, which a question drops")
            # Removing a disposal cost that is not there reads as a saving on
            # the quote and is not one.
            for answer, keys in q.drops_disposal.items():
                for k in keys:
                    op = next((o for o in j.operations if o.key == k), None)
                    if op is not None and not any(op.debris_kg_per_unit):
                        problems.append(
                            f"{j.key}/{q.key}: drops_disposal names {k!r}, which produces no debris")
        # Wave E P03: a band per answer names a question this job asks, an
        # answer it offers other than the default (the default's band is the
        # job's own), and countries with a low-to-high range or None.
        for qk, table in (j.band_by_answer or {}).items():
            q = next((x for x in j.guided_form if x.key == qk), None)
            if q is None:
                problems.append(f"{j.key}: band_by_answer names {qk!r}, which it does not ask")
                continue
            offered = {str(v) for v, _ in q.options} or {"True", "False"}
            for answer, bands in table.items():
                if str(answer) not in offered:
                    problems.append(f"{j.key}/{qk}: band_by_answer for unoffered {answer!r}")
                if str(answer) == str(q.default):
                    problems.append(f"{j.key}/{qk}: band_by_answer for the default {answer!r}")
                for c, rng in (bands or {}).items():
                    if c not in ("AT", "DE"):
                        problems.append(f"{j.key}/{qk}: band_by_answer country {c!r}")
                    elif rng is not None and not (len(rng) == 2 and 0 <= rng[0] <= rng[1]):
                        problems.append(f"{j.key}/{qk}: band_by_answer[{answer!r}][{c}] "
                                        f"is not a low-to-high range")
        for rule in j.note_rules:
            for qk, answers in rule["if"].items():
                q = next((x for x in j.guided_form if x.key == qk), None)
                offered = ({str(v) for v, _ in q.options} if q and q.type == "choice"
                           else {"True", "False"} if q and q.type == "bool" else None)
                if q is None or not answers or (
                        offered is not None and not {str(a) for a in answers} <= offered):
                    problems.append(f"{j.key}: note_rules {rule['note']!r} cannot use {qk!r}")
        for o in j.operations:
            if o.material_by_country and not (
                    set(o.material_by_country) <= {"AT", "DE"} and any(o.material_per_unit)):
                problems.append(f"{j.key}/{o.key}: material_by_country")
        # A second quantity (`Operation.qty_from`) has to come from a number
        # question the job asks, with a default of 0 or more — one rule for
        # every family, see `services/op_quantity.rule_problem`.
        by_key = {q.key: q for q in j.guided_form}
        for o in j.operations:
            src = _opq.source_question(o.qty_from)
            problem = _opq.rule_problem(o.qty_from, by_key.get(src) if src else None)
            if problem:
                problems.append(f"{j.key}/{o.key}: {problem}")
    assert not problems, "question guardrails:\n  " + "\n  ".join(problems)


@dataclass
class Axis:
    """One domain's wording for a shared uplift.

    Condition and access are the only two questions the estimator applies to
    every job, and for a long time every job was therefore asked them in the
    same words: whether the *building* was "Neubau, besenrein" and whether it
    had a lift. On a lawn, a roof and a tyre change that is not a hard
    question — it is a question about something that is not there, and the pro
    still has to answer it, because the answer moves the price by up to 75 %.

    An axis keeps the arithmetic and replaces the words. `options` maps the
    same uplift keys the estimator already knows onto labels that describe the
    thing actually being worked on. Nothing about the calculation changes when
    a job switches axis: same keys, same uplifts, same default. Only the
    sentence the tradesperson reads changes, from one that is about a building
    to one that is about their job.
    """
    label_de: str
    options: dict           # uplift key -> German label, cheapest first
    default: str
    help_de: str = ""


@dataclass
class JobType:
    key: str
    trade: str
    label_de: str
    unit: str                       # the unit the customer thinks in
    operations: list[Operation]
    setup_hours: Range              # per job, independent of size
    typical_size: Range             # for sanity output
    market_band_at: Optional[Range] = None   # EUR per unit, all-in
    market_band_de: Optional[Range] = None
    band_basis: str = "per_unit"    # per_unit | total
    # Structured since catalogue Wave D (E17): each source is a dict with
    # exactly {url, figure, unit, as_of, vat, country} — see `sources.py`,
    # which also derives what confidence they earn.
    sources: list[dict] = field(default_factory=list)
    note_keys: list[str] = field(default_factory=list)
    # How much to trust the band. Since Wave D (E17) it is earned per country
    # by the sources: "high" = two or more pages with a figure for this work,
    # "medium" = one, "low" = none — a placeholder to check with a practising
    # pro before it prices anything real. A job may declare less than its
    # sources earn, never more (export.py fails); the app shows the declared
    # value capped per country (`confidence_by_country`).
    confidence: str = "medium"
    group: str = ""          # matches business_directory."group"
    segment: str = ""        # matches business_directory.segment
    guided_form: list = field(default_factory=list)   # list[Question]
    # Does the job make mess? Dusty work in an occupied flat needs protection,
    # daily cleanup and furniture moving — the COND_SETUP_ADD hours. A service
    # call does not: nobody masks a bathroom to unclog a sink, and charging
    # that setup pushed a 30-minute Rohrreinigung to 202 EUR against an 80-180
    # band. Repairs, inspections and maintenance set this False.
    messy: bool = True
    emergency_capable: bool = False   # can be sold as a Notdienst call-out
    # Which wording the two shared questions use for this job, or "none" where
    # the axis genuinely does not apply. Assigned in `axes.py`, not here, so
    # the whole mapping can be read on one screen instead of being scattered
    # across seven files. See `Axis` above for why this is wording only.
    condition_axis: str = "gebaeude"
    access_axis: str = "gebaeude"
    # How a German quote for this job is taxed, when it is not the standard
    # rate. "pv_zero": § 12 Abs. 3 UStG, 0 % on the supply and installation of
    # a PV system (modules, essential components, storage) to its operator on
    # or near a dwelling, presumed met up to 30 kW(peak) gross per the MaStR.
    # The estimator applies it to DE estimates up to 30 kWp and says so in a
    # note; above that it keeps the standard rate and says why. Empty means
    # the business's own standard treatment.
    vat_de: str = ""
    # The same for Austria. "bike_repair": § 10 Abs. 2 Z 10 UStG, 10 % on the
    # repair of bicycles (E-bikes included) while the material stays under half
    # of the price (BMF FAQ, 1.1.2026). The estimator checks the share.
    vat_at: str = ""
    # Service audit: answers whose price stands only after a visit, {question:
    # [answers]}. The firm sees what the visit costs, the website form shows
    # no price for them.
    no_public_price: dict = field(default_factory=dict)
    # Which `hourly_rates` row prices this job, when it is not the trade's.
    # A Glaser is not a window fitter and a gardener mowing a lawn is not a
    # GaLaBau crew laying paving, but both sit in one trade on the picker.
    # Empty means the trade's own rate.
    rate_trade: str = ""
    # The words on the setup line, where "Anfahrt, Einrichten und
    # Schutzmaßnahmen" describes something that does not happen: a workshop,
    # a desk, or a heating system that is drained and refilled once per job
    # (geb-18, geb-09). Empty means the estimator's default label.
    setup_label_de: str = ""
    # A per-country factor on every hour of the job (setup and operations),
    # for jobs whose scope differs by country while the operations are the
    # same: the German E-Check after DIN VDE 0105-100 is a shorter visit
    # than the Austrian E-Befund after OVE E 8101. Only set where a dated
    # source of that country shows the price; default 1.0.
    hours_factor: dict = field(default_factory=dict)
    # Montage audit: the factor leaves the setup alone. The drive to a grand
    # piano is as long in Austria as in Germany; only the carrying differs.
    setup_sourced: bool = False
    # E18: what the band numbers are, per country — "net", "gross" or
    # "unknown". Empty means: read it off the sources that back the band
    # (`sources.band_meta`). Declared where the band was converted from gross
    # figures to net when it was set, which the sources alone cannot show.
    band_vat: dict = field(default_factory=dict)
    # Wave D (mon-10, cov-01). Not on the picker although its trade is: a
    # job folded into another (`superseded_by` names the one that replaced
    # it) or one without a sourced band yet. It stays in the file and
    # `estimator.get_job` still resolves it, so a saved quote that cites the
    # old key goes on pricing and reprinting; only `estimator.jobs()` skips it.
    hidden: bool = False
    superseded_by: str = ""
    # Roof audit: the trade's minimum per call-out does not apply. A mobile
    # scaffold for a week or four more weeks of a standing one is rent, not
    # a crew's day, and would otherwise cost the German minimum of 1,200 EUR.
    no_min_callout: bool = False
    # Countries this job is offered in although no page prices it there: the
    # calculation is useful, the band stays None and nothing is shown in its
    # place. Without it a job with no band is not on that country's picker.
    offer_without_band: list[str] = field(default_factory=list)
    # Fliesen/Boden audit: notes that need two answers together, or a number
    # left at 0: [{"if": {question: [answers]}, "note": key}]. Each listed
    # question has to have one of its answers; an unanswered one counts at its
    # default, one that is off (`ignored_if`) does not match.
    note_rules: list[dict] = field(default_factory=list)
    # Elektrik audit: the § 35a class where an answer decides it, {question:
    # {answer: class}}; written by links_gold.py, exported only where set.
    tax_35a_by_answer: dict = field(default_factory=dict)
    # Wave D (E25, cov-09/gar-21): how this job recurs, for the
    # "Wartungsvertrag anlegen" offer after a quote is accepted. Assigned in
    # `recur.py`, not here; empty means the job is a one-off. Keys: cadence
    # (a `recurring_contracts.cadence`), interval_months (every_n_months
    # only), price_from_quote, follow_ups, basis_de, season (gar-21).
    recurrence: dict = field(default_factory=dict)
    # Wave E P03 (maler-18, sanitaer-19 use it): {question key: {answer:
    # {"AT": Range | None, "DE": Range | None}}}, the market band that holds
    # when that answer is given, in the same basis and VAT as the job's own
    # band. A Strukturputz in Kratzputz and a Bad of 10 m² are other prices
    # than the default, and one band cannot check both. The first question
    # (in this order) whose answer is given picks the band; otherwise the
    # job's own band. Checked by the harness at the app-open size with that
    # one answer given. Empty: the job's own band only, as before.
    band_by_answer: dict = field(default_factory=dict)
    # Wave E P04 — assigned in `links_gold.py`, written only where set.
    # tax_35a_class: "haushaltsnah" (§ 35a Abs. 2, cap 4,000 EUR),
    # "handwerker" (Abs. 3, cap 1,200 EUR; also the meaning of empty) or
    # "none" (not a household service). cross_sell: [{job_key, reason_de,
    # answers_preset}], "Passt dazu" at estimate time. version_axis:
    # {question, versions: [{value, name_de, spec_de}]}, Gut/Besser/Best
    # from one real answer instead of the inert tier switch.
    tax_35a_class: str = ""
    cross_sell: list = field(default_factory=list)
    version_axis: dict = field(default_factory=dict)


# Condition and access are shared across trades: a painter and a tiler are
# both slowed by the same occupied Altbau.
COND_UPLIFT = {
    "neubau":              (0.00, 0.00),
    "renovierung_leer":    (0.12, 0.25),
    "renovierung_bewohnt": (0.30, 0.50),
    "altbau_bewohnt":      (0.45, 0.75),
}
COND_SETUP_ADD = {           # extra fixed hours, protection and daily cleanup
    "neubau":              (0.0, 0.0),
    "renovierung_leer":    (0.4, 0.8),
    "renovierung_bewohnt": (1.2, 2.0),
    "altbau_bewohnt":      (1.5, 2.5),
}
ACCESS_UPLIFT = {
    "eg_oder_lift": (0.00, 0.00),
    "og_ohne_lift": (0.08, 0.18),
    "enge_treppe":  (0.15, 0.30),
}

# Hourly rates, EUR net per hour.
#
# Until Wave B this block said "grounded: AT Malerstunde 35-55" with no year,
# no source and no VAT basis, and the bands were reached with under-market
# rates and inflated hours (rates-03, rates-07). The rows below that carry a
# source comment were re-set from the catalogue review (catalogue/cat-b
# REPORT 4.1); every other row is the old model value, unsourced, and should
# be read as confidence "low". Gross sources are converted at 20 % (AT) and
# 19 % (DE) USt.
#
#  · maler AT 52-72: AK Wien Handwerkerkosten 2026 (gross, Wien, 15 firms)
#    Facharbeiter 64.80-120.00, Ø 81.70 → net 54-100, Ø 68.08. Wien-weighted;
#    no rural AT source. Shipped together with the per-piece hour cuts of
#    mal-04/05/06, or Holzfenster and Heizkörper jump out of market.
#  · maler DE 45-68: aroundhome Tapezieren (09.11.2026) Geselle 45-70 net;
#    Berlin Maler Ecklohn 19.40 EUR/h from 01.01.2026.
#  · elektrik AT 68-115: werkflow.at/elektriker-kosten 2026 (net, AT-wide);
#    AK Wien 2026 Elektriker Ø 101.47 net.
#  · sanitaer/heizung AT 77-125: AK Wien 2026 Installateur Monteur min 78.00,
#    Ø 102.97 net; WKO Musterstundensatz 2026 OÖ Monteur 87.56, Kärnten 102.78
#    net. Heizung has no source of its own; the AK "Installateur" is HKLS.
#  · glaser AT 60-90: AK Wien 2026 Glaser 70.00-119.50 net, Ø 88.41. Its own
#    rate class, read through the job field `rate_trade` (glaser.scheibe);
#    `fenster` stays the fallback. DE glaser has no source and is set equal
#    to DE fenster, so no DE price moves.
#  · umzug AT 30-48 / DE 30-50 unchanged (Wave C, svc-06): within the sourced
#    per-person rates — meister-job.de (2.9.2026, DE) 25-45 EUR/h per person,
#    3 men + 7.5 t 90-180 EUR/h; regionalsuche.at (22.07.2025, AT) 2-Mann-Team
#    80-120 EUR/h; herold.at (20.10.2025) Monteur about 40 EUR/h. VAT not
#    stated by any of them.
#  · gutachter DE 114-170: JVEG Anlage 1 Nr. 4.3 = 114 EUR/h (court floor);
#    AT 90-150: meister-job Bausachverständiger 90-180 (gross, 02.09.2026).
#  · kfz AT 95-170, DE 100-185: AK OÖ 23.09.2026 Mechaniker Ø 139 (50-225.90),
#    VAT not stated.
#  · metallbau 55-85: clean-invoice Metallbau 11.02.2026, net.
#  · garten split (gar-10): garten_pflege AT/DE 30-45 (lokali.at 7.12.2026,
#    Wien Pflege 30-35 EUR/h); galabau AT 45-62 (angebots-meister 21.12.2026
#    Geselle 45-62 net), DE 48-68 (same, plus garten-kalb 68 + 36 overhead,
#    net). Every garden job names one of the two in `rate_trade`; `garten`
#    stays as the fallback for an engine that does not read it.
#  · Wave C, Dach/Heizung/Solar & more:
#    - fahrrad DE 71.43: bike-magazin.de "Leitfaden zur Fahrrad-Reparatur"
#      (31.10.2025, opened 24.12.2026): "85 Euro kostet eine Arbeitsstunde in
#      der Fahrradwerkstatt im Schnitt, maximal ca. 120 Euro". VAT not stated;
#      read as a consumer (gross) price, 85 / 1.19 = 71.43 net. Only the
#      average is sourced, so the row is that one figure. AT has no source and
#      keeps the old 35-58.
#    - rauchfangkehrer AT 43.03-54.97: Kehrtarif Wien 2026 (LGBl. für Wien
#      Nr. 66/2025, Höchsttarif, incl. USt), Tarifpost 12: je begonnene
#      Viertelstunde Geselle 12.91, Meister 16.49 EUR → 51.64 / 65.96 EUR/h
#      gross → 43.03 / 54.97 net at 20 %. DE has no hourly source (the KÜO
#      Arbeitswert does not translate into an hourly rate without the AW
#      catalogue); it keeps the 45-75 the job was priced at under `dach`.
HOURLY = {
    "AT": {"maler": (52, 72), "fliesen": (42, 62), "boden": (38, 58), "sanitaer": (77, 125),
           "elektrik": (68, 115), "trockenbau": (40, 60), "abriss": (35, 55),
           "maurer": (42, 65), "tischler": (45, 70), "garten": (35, 55),
           "fenster": (45, 70), "dach": (45, 70), "heizung": (77, 125),
           "umzug": (30, 48), "kueche": (45, 70), "montage": (35, 58),
           "reinigung": (25, 42), "polster": (40, 62), "solar": (55, 85),
           "metallbau": (55, 85), "geruest": (38, 58),
           # Split out of `montage` once they got their own guided forms: a
           # workshop's labour rate is not an allrounder's, and lumping them
           # together meant a trade could never be repriced on its own.
           "kfz": (95, 170), "fahrrad": (35, 58), "gutachter": (90, 150),
           # Rate classes, not trades: read through a job's `rate_trade`.
           "glaser": (60, 90), "garten_pflege": (30, 45), "galabau": (45, 62),
           # svc-11: the montage figures, unsourced; a rate class of its own
           # so the Schlüsseldienst learns apart from the allrounder.
           "schluessel": (35, 58),
           "rauchfangkehrer": (43.03, 54.97)},
    "DE": {"maler": (45, 68), "fliesen": (40, 65), "boden": (36, 60), "sanitaer": (68, 115),
           "elektrik": (62, 112), "trockenbau": (38, 62), "abriss": (35, 58),
           "maurer": (40, 68), "tischler": (45, 75), "garten": (35, 58),
           "fenster": (45, 72), "dach": (45, 75), "heizung": (68, 112),
           "umzug": (30, 50), "kueche": (45, 72), "montage": (35, 60),
           "reinigung": (25, 45), "polster": (40, 65), "solar": (55, 90),
           "metallbau": (55, 85), "geruest": (38, 60),
           "kfz": (100, 185), "fahrrad": (71.43, 71.43), "gutachter": (114, 170),
           "glaser": (45, 72), "garten_pflege": (30, 45), "galabau": (48, 68),
           "schluessel": (35, 60), "rauchfangkehrer": (45, 75)},
}

# The flat Notdienst rate. Since Wave B it is only the fallback for an engine
# that does not read `NOTDIENST_FACTORS`. AT 150-230 (rates-04, san-03): the
# top is anchored on AK Wien 2026 Installateur Monteur at 20:00, Ø 243.89 gross
# = 203 net (range 147-289 net), Sunday 275.59 gross = 230 net; werkflow.at's
# 125-160 net is the low AT end. DE has no survey; unchanged.
HOURLY_NOTDIENST = {"AT": (150, 230), "DE": (120, 170)}

# Out-of-hours as a factor on the trade's weekday rate, per `zeit` answer. The
# keys are the answer values the forms use ("regulaer" is 1.0 and has no row).
#  · AT: AK Wien Handwerkerkosten 2026, Installateur Monteur (gross, the ratio
#    is VAT-neutral): weekday Ø 123.56, 20:00 Ø 243.89 (x1.97), Sunday Ø 275.59
#    (x2.23). Plausible spread per rates-01/04: abend/Sa x1.5-1.9, nacht/So/Fei
#    x1.9-2.3.
#  · DE: no chamber survey. clean-invoice.com (Stand 23.12.2026, method not
#    stated): Sa +25-50 %, So +50-100 %, Nacht 22-6 Uhr +50-100 %; ADAC (10/2026,
#    via san-03): Abend up to +50 %, Nacht/Sonntag up to +100 %. Weak source.
NOTDIENST_FACTORS = {
    "AT": {"abend": (1.5, 1.9), "nacht_sonntag": (1.9, 2.3)},
    "DE": {"abend": (1.25, 1.5), "nacht_sonntag": (1.5, 2.0)},
}

# Wave E P03 (elektrik-05): the same factors for one trade, where a source
# prices that trade's out-of-hours work apart from the SHK survey above. The
# estimator reads [country][rate trade][slot] first, then the table above.
#  · AT elektrik: elektroklar.at/kosten (2026, gross incl. 20 % USt; the
#    ratio is VAT-neutral; opened by the elektrik-05 verifier). Grundpreis
#    inkl. Anfahrt, Fehlersuche, erste 30 Min Mo-Fr 7-17 149, Mo-Fr 17-22 and
#    Sa 199, So/Feiertag 239, Nacht 22-7 279; je weitere halbe Stunde 45 /
#    55 / 55 / 65 / 75. abend 1.22-1.34 = 55/45 and 199/149; nacht_sonntag
#    1.44-1.87 = 65/45 (Sunday half hour) to 279/149 (night base). One Wien
#    firm: the AK Wien Handwerkerkosten 2026 survey prices Elektriker only
#    "an Werktagen (zu Betriebszeiten)" (Stand 10/2026), so it cannot be
#    cross-checked there — bitte prüfen when a second source is found.
#  · DE: no Elektriker out-of-hours tariff opened; the shared row applies.
NOTDIENST_FACTORS_BY_TRADE = {
    "AT": {"elektrik": {"abend": (1.22, 1.34), "nacht_sonntag": (1.44, 1.87)}},
    "DE": {},
}

# Wave E P03 (calc_tool-08): the hourly price of a Facharbeiter and of a
# Helfer in one trade, EUR net, read only as their RATIO: a labour line the
# pro gives to a Helfer is priced at its own rate x helfer / facharbeiter, so
# the pro's own Stundensatz and the region factor carry through. No line is a
# Helfer line unless the pro says so; the catalogue prices exactly as before.
#  · AT elektrik, sanitaer, maler: AK Wien Handwerkerkosten 2026 (pdf opened
#    24.12.2026; "Alle Preise sind Bruttopreise (inklusive Mehrwertsteuer)",
#    here / 1.2). Weekday Ø "Stundensatz Facharbeiter" and "Facharbeiter und
#    Helfer" (Installateure: "Monteur", "Monteur und Helfer"); the Helfer is
#    the difference of the two. Elektriker 121.76 / 185.11 (Stand 10/2026):
#    101.47 / 52.79. Installateure Gas-Wasser 123.56 / 181.15 (8/2026):
#    102.97 / 47.99. Maler 81.70 / 143.62 (11/2026): 68.08 / 51.60.
#  · AT heizung: WKO OÖ Musterstundensatzkalkulation 2026 Sanitär-, Heizungs-
#    und Lüftungstechniker (März 2026, pdf opened 24.12.2026), "Verkaufspreis
#    netto" Monteur 87.56, Helfer 76.55 (Partie 164.11). A full-cost model,
#    not a market survey, so its Helfer is dearer relative to the Monteur
#    than AK Wien's; heizung has no AK row of its own.
#  · DE: no chamber or Innung figure for a Helfer opened. None.
CREW_RATES = {
    "AT": {"elektrik": {"facharbeiter": 101.47, "helfer": 52.79},
           "sanitaer": {"facharbeiter": 102.97, "helfer": 47.99},
           "maler": {"facharbeiter": 68.08, "helfer": 51.60},
           "heizung": {"facharbeiter": 87.56, "helfer": 76.55}},
    "DE": {},
}

# Wave E P03 (calc_tool-04): the Aufschlag a business puts on its own
# Einkaufspreis, in %, as the card's suggestion when the pro types an EK.
# Never printed; the pro changes it per line.
#  · AT: WKO OÖ Musterstundensatzkalkulation 2026 (above): "Es gibt einen
#    Materialaufschlag (25 %) und einen Aufschlag bei Fremdleistungen (15 %)."
#  · DE: no source opened. No suggestion; the pro types the Aufschlag.
MARKUP_PCT = {
    "AT": {"material": 25, "fremdleistung": 15},
    "DE": {},
}

# Mindesteinsatz per visit, EUR net, by trade (rates-12, eng-09). Only where a
# source gives a figure; a trade that is not listed has no minimum.
#  · AT elektrik 150-170: AK Wien 2026 Elektriker Anfahrt Ø 65.31 net + 1 h
#    Facharbeiter Ø 101.47 net = 166.78 net.
#  · AT sanitaer 138-140: AK Wien 2026 Installateur Anfahrt Ø 35.12 net + 1 h
#    Monteur Ø 102.97 net = 138.09 net ("about 140" in the review).
#  · DE, clean-invoice.com (Stand 23.12.2026), stated GROSS and converted at
#    19 % here: Elektriker Mindesteinsatz 80-120 → 67.23-100.84 net; Klempner
#    70-100 → 58.82-84.03 net; Maler Mindestauftrag 150-200 → 126.05-168.07 net.
#  · AT garten_pflege 50 (gar-05): lokali.at 07.12.2026, Steiermark firm
#    "Rasenmähen ab 50 €" per Einsatz, VAT not stated. DE has no source.
#  · Wave C, Dach/Heizung/Solar & more:
#    - AT rauchfangkehrer 66.48: Kehrtarif Wien 2026 (LGBl. für Wien
#      Nr. 66/2025) Tarifpost 1, Mindestjahrestarif 79.77 EUR incl. USt
#      = 66.48 net. Wien only; the other Länder set their own tariffs.
#    - DE geruest 1,200: meister-job.de "Was kostet ein Baugerüst" (02.09.2026)
#      "Mindestpreis ca. 1.200 €" (worked example net) (geb-14).
#  · Wave E P03 (handwerker_klein-01), rate trade montage only (not
#    schluessel: AK Wien anchors the Türöffnung; not tischler):
#    - AT montage 85-95: hilfy.at (Wien, page undated, opened 24.12.2026 by
#      the finding's verifier) "Allrounder erste Stunde 49 €", "Anfahrt 39 €
#      innerhalb Wien", "Alle Preise sind Nettopreise plus 20% USt." = 88 net
#      per visit, Wien.
#    - DE montage 80-95: clean-invoice.com Fensterbau (Stand 14.07.2026,
#      "Alle Preise netto") "Bei Service-Einsätzen meist Anfahrtspauschale
#      30-60 €" plus one hour at the DE montage rate 35-60 = 65-120 net; the
#      mid of that span, as the verifier corrected it (not the MyHammer
#      profile, whose VAT is not stated).
MIN_CALLOUT_NET = {
    "AT": {"elektrik": (150, 170), "sanitaer": (138, 140), "garten_pflege": (50, 50),
           "rauchfangkehrer": (66.48, 66.48),
           # Wave E P03
           "montage": (85, 95),
           # Service audit: ganz-wien.at prints 60 EUR as the least a visit
           # costs (two hours in an office, VAT not stated, so 50 net at the
           # low end). One page: low confidence.
           "reinigung": (50, 60)},
    "DE": {"elektrik": (67.23, 100.84), "sanitaer": (58.82, 84.03),
           "maler": (126.05, 168.07), "geruest": (1200, 1200),
           # Wave E P03
           "montage": (80, 95),
           # Service audit: meister-job Fensterreinigung (2.9.2026),
           # Mindestauftragswert 40-80 EUR, VAT not stated (low end ÷ 1.19).
           "reinigung": (33.61, 80)},
}

# EUR per tonne, by material. Bauschutt is the reference; the others differ by
# up to an order of magnitude and the difference lands directly in the quote.
#  · AT bauschutt 40-130 (rates-09): Wopfinger 2025 Bauschutt 25 (Großwilfersdorf)
#    and 40 (Kendl) EUR/t net; the old top is kept.
#  · AT sperrmuell 200-400 and baumischabfall 200-400: IKB Innsbruck
#    Recyclinghof 2026 Baustellenabfall/Sperrmüll 0.44 EUR/kg incl. 10 % USt =
#    400 net/t, a small-quantity retail price, so an upper bound. No AT
#    commercial list was found.
#  · AT altholz_a4 / altholz_a2_a3 154.5: IKB Innsbruck 2026 Altholz 0.17 EUR/kg
#    incl. 10 % USt = 154.5 net/t; one retail figure, not split by class.
#  · DE baumischabfall 268: KAEV Entgeltordnung 2026, gemischte Bau- und
#    Abbruchabfälle 17 09 04, net. altholz_a4 100-204: LK Wolfenbüttel 2025 /
#    KAEV 2026. altholz_a2_a3 75-102: LK Wolfenbüttel 2025 / KAEV 2026 (A I-III).
#    gruenschnitt 39-75: LK Wolfenbüttel 2025 Baum-/Strauchschnitt 39.
DISPOSAL_PER_T = {
    "AT": {"bauschutt": (40, 130), "aushub": (8, 26), "gruenschnitt": (30, 70),
           "sperrmuell": (200, 400), "altholz": (60, 120), "metall": (0, 0),
           "baumischabfall": (200, 400), "altholz_a4": (154.5, 154.5),
           "altholz_a2_a3": (154.5, 154.5)},
    "DE": {"bauschutt": (70, 140), "aushub": (8, 30), "gruenschnitt": (39, 75),
           "sperrmuell": (140, 280), "altholz": (60, 130), "metall": (0, 0),
           "baumischabfall": (268, 268), "altholz_a4": (100, 204),
           "altholz_a2_a3": (75, 102)},
}
# Wave E P12-data-dach-bau (dach_fassade-01): Asbestzement to the Deponie.
# rechner-portal.de Asbest-entsorgen-Rechner (23.11.2026, opened by the
# finding's verifier): Deponie 180 €/t inkl. MwSt. = 151.26 net (DE). No
# Austrian page was opened that states a tip price, so AT carries the German
# figure (bitte prüfen) rather than falling back to the Bauschutt rate.
DISPOSAL_PER_T["DE"]["asbestzement"] = (151.26, 151.26)
DISPOSAL_PER_T["AT"]["asbestzement"] = (151.26, 151.26)

# What a skip costs on top of the tonnage, per quote (rates-10). DE: KAEV
# Entgeltordnung 2026, Absetzcontainer 7-10 m³ 148.36 EUR per container (net,
# express 163.20) plus 2.21 EUR per day of rent. AT: no source verified (the
# ganz-wien.at "Mulde ab 200/250 EUR" figure was not re-opened), so none.
# `capacity_m3` (svc-13): goods measured in m³ fill one skip per 10 m³, the
# top of the KAEV size class, so a 30 m³ clearance is priced three skips.
# `payload_kg`: what one skip may weigh. A 7 m³ Absetzmulde (DIN 30720) is
# listed with "Gesamtgewicht 10.000 kg", "Leergewicht 790 kg", "maximales
# Ladegewicht 9.210 kg" (truckscout24.de/tsp/ts-232-27-594, listing of
# 28.10.2026, opened 1.1.2027). Rubble reaches it long before 10 m³.
CONTAINER_FEE = {
    "DE": {"skip_7_10m3": {"per_container": 148.36, "per_day": 2.21, "capacity_m3": 10,
                           "payload_kg": 9210}},
}

# Notdienst-Anfahrt, EUR net, one per call-out (rates-04): AK Wien 2026
# Installateur Anfahrt at 20:00 101.60 gross = 84.67 net, Sunday 113.40 gross
# = 94.50 net. DE has no source, so no line there.
NOTDIENST_ANFAHRT_NET = {"AT": (70, 100)}

BAUSCHUTT_KG_PER_M3 = (1100, 1500)
