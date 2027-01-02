"""The quote document model beyond plain unit-price positions (Wave E P02).

Pure functions, shared by the repository, the routes and the PDF, so the
rules below are written once and checked without a database.

  · Alternativposition ("statt"): lines sharing `alt_group` are alternatives
    to each other. Exactly one of them is selected and counts; the first by
    position is the Grundposition. The practice (an alternative is offered
    instead of a Grundposition and is not in the offer sum unless chosen) is
    as cited in Wave E finding calc_tool-05 (bauprofessor.de
    "Alternativposition", help.lexware.de article 547989).
  · Bedarfsposition (`contingent`): unit price binding, executed only if
    needed, never in the total (same source).
  · pricing_mode: 'einheitspreis' (every existing quote), 'pauschal' (scope
    list and one price) or 'regie' (Abrechnung nach Aufwand, quantities
    estimated).
  · Skonto: pro default or per-quote override, printed as a condition.
  · Zahlungsplan with the § 650m BGB checks, only for a German
    Verbraucherbauvertrag (§ 650i BGB):
      § 650m Abs. 1: Abschlagszahlungen together at most 90 % of the agreed
      total remuneration.
      § 650m Abs. 2: at the first Abschlag the consumer is owed a security
      of 5 % of the agreed total remuneration (may be given by withholding).
    Read on https://dejure.org/gesetze/BGB/650m.html (24.12.2026).
  · Förderklausel: KfW 458 requires "einen Lieferungs- oder Leistungsvertrag
    …, in dem eine aufschiebende oder auflösende Bedingung enthalten ist";
    without it "gilt der Vertragsabschluss als schädlicher Vorhabenbeginn".
    Read on https://www.kfw.de/inlandsfoerderung/Privatpersonen/
    Bestehende-Immobilie/Förderprodukte/Heizungsförderung-für-Privatpersonen-
    Wohngebäude-(458)/ (24.12.2026).
  · § 35a EStG Abs. 3 Satz 2: the Handwerker reduction does not apply to
    "öffentlich geförderte Maßnahmen" for which zinsverbilligte Darlehen or
    steuerfreie Zuschüsse are claimed — so a quote written subject to a
    Förderzusage does not promise it. Read on
    https://dejure.org/gesetze/EStG/35a.html (24.12.2026).
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

from services.numbers_de import de_num

PRICING_MODES = ("einheitspreis", "pauschal", "regie")
FUNDING_CONDITIONS = ("aufschiebend", "aufloesend")
# When an instalment falls due. Only 'acceptance' (nach Abnahme / Schluss-
# rechnung) is outside the § 650m Abs. 1 cap; everything else is an Abschlag.
PLAN_DUE = ("order", "start", "progress", "acceptance")
PLAN_DUE_LABEL = {
    "order": "bei Auftragserteilung",
    "start": "bei Arbeitsbeginn",
    "progress": "nach Baufortschritt",
    "acceptance": "nach Abnahme",
}
# The presets the editor offers. Shares, not legal advice: the pro picks or
# edits one, and the checks below say when a German consumer contract would
# breach § 650m.
PLAN_PRESETS = {
    "abnahme": [{"label": "Schlussrechnung", "pct": 100, "due": "acceptance"}],
    "30_70": [{"label": "Anzahlung", "pct": 30, "due": "order"},
              {"label": "Schlussrechnung", "pct": 70, "due": "acceptance"}],
    "30_40_30": [{"label": "Anzahlung", "pct": 30, "due": "order"},
                 {"label": "Abschlag nach Baufortschritt", "pct": 40, "due": "progress"},
                 {"label": "Schlussrechnung", "pct": 30, "due": "acceptance"}],
    "40_50_10": [{"label": "Abschlag bei Arbeitsbeginn", "pct": 40, "due": "start"},
                 {"label": "Abschlag nach Baufortschritt", "pct": 50, "due": "progress"},
                 {"label": "Schlussrechnung", "pct": 10, "due": "acceptance"}],
}
CAP_650M = Decimal("90")
SECURITY_650M = Decimal("5")


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


def discount_eur(line: dict, lines: Iterable[dict] = ()) -> Optional[Decimal]:
    """The amount a line's Nachlass takes off, when it was given in EUR.

    `discount_pct` is the only place a line keeps a Nachlass, so an amount is
    stored as odd percentages that come to it to the cent
    (estimate_merge.nachlass_steps); a document says the amount, not "1,62 %".
    None: no Nachlass, or a percentage somebody typed (steps of 0,05, and no
    such line beside it)."""
    d = _d(line.get("discount_pct"))
    if d <= 0:
        return None

    def typed(p: Decimal) -> bool:
        return p * 20 == int(p * 20)

    if typed(d) and not any(
            not typed(p) and abs(p - d) < Decimal("0.15")
            for p in (_d(x.get("discount_pct")) for x in lines)):
        return None
    full = (_d(line.get("qty")) * (1 + _d(line.get("waste_factor")))
            * _d(line.get("unit_price")))
    cent = Decimal("0.01")
    return abs(full.quantize(cent, ROUND_HALF_UP)
               - (full * (1 - d / 100)).quantize(cent, ROUND_HALF_UP))


def bottom_discounts(lines: Iterable[dict]) -> dict:
    """Which line discounts a document prints as one "Rabatt" row under the
    positions, instead of a note on each line.

    The calculator's Nachlass is one discount, but it is stored per line, so
    the paper said "abzgl. 30,34 €" here and "abzgl. 19,66 €" there and the
    customer had to add up the 50 €. Moved to the bottom: an amount given in
    EUR (discount_eur), a percentage two or more lines share, and any
    discount when every line in the price has one. A single position reduced
    on its own keeps its note, because there the note says what was reduced.

    {"full": {id(line): amount before the discount}, "off": what they take
    off together, "pct": the percentage when it is the same on all lines}.
    Lines that are not in the price (options, alternatives not chosen) are
    left out. Nothing is recalculated: full less off is the stored net. A
    Storno's amounts are negative, and so is its `off`. Same rule as
    bottomDiscounts in angeboteLogic.js."""
    cent = Decimal("0.01")
    lines = list(lines)
    main = [l for l in lines if counts(l)]
    pcts = [_d(l.get("discount_pct")) for l in main]
    every = bool(main) and all(p > 0 for p in pcts)
    full: dict[int, Decimal] = {}
    off = Decimal("0")
    euros = False
    for l, p in zip(main, pcts):
        if p <= 0:
            continue
        eur = discount_eur(l, lines)
        if eur is None and not every and pcts.count(p) < 2:
            continue
        euros = euros or eur is not None
        raw = (_d(l.get("qty")) * (1 + _d(l.get("waste_factor")))
               * _d(l.get("unit_price")))
        amount = raw.quantize(cent, ROUND_HALF_UP)
        net = l.get("net_amount")
        net = (_d(net) if net is not None
               else (raw * (1 - p / 100)).quantize(cent, ROUND_HALF_UP))
        full[id(l)] = amount
        off += amount - net
    same = every and len(set(pcts)) == 1 and not euros
    return {"full": full, "off": off, "pct": pcts[0] if same else None}


def fold_document_discount(lines: Iterable[dict], pct: Any) -> list[dict]:
    """The quote's document discount, put onto the quote's own lines.

    An invoice has one document discount for all of it. A Nachtrag is agreed
    at its own price and the quote's discount does not apply to it, so an
    invoice with both carries the discount per line instead: each quote line
    comes to the cent it came to before, a Nachtrag line stays as it is.

    Two discounts on one line (7,5 % and 3 %) can need more places than the
    column has. Where the nearest one misses the cent, the line becomes a
    flat one at its amount, and its text says what it was."""
    cent = Decimal("0.01")
    keep = 1 - _d(pct) / 100
    out = []
    for raw in lines:
        l = dict(raw)
        out.append(l)
        if l.get("source_change_order_id") or keep == 1:
            continue
        qty = _d(l.get("qty")).quantize(Decimal("0.001"), ROUND_HALF_UP)
        price, own = _d(l.get("unit_price")), _d(l.get("discount_pct"))
        net = ((qty * price * (1 - own / 100)).quantize(cent, ROUND_HALF_UP)
               * keep).quantize(cent, ROUND_HALF_UP)
        both = (100 - (100 - own) * keep).quantize(cent, ROUND_HALF_UP)
        for d in (both, both - cent, both + cent):
            if 0 <= d <= 100 and (qty * price * (1 - d / 100)).quantize(cent, ROUND_HALF_UP) == net:
                l["discount_pct"] = d
                break
        else:
            l["description"] = (
                f"{l.get('description') or ''} ({de_num(qty)} {l.get('unit') or ''} "
                f"à € {de_num(price, 2)}, abzüglich {de_num(both)} % Rabatt)").strip()
            l.update(qty=1, unit="psch", unit_price=net, discount_pct=0)
    return out


def counts(line: dict) -> bool:
    """Whether a line is part of the quote total. Mirrors the SQL function
    quote_line_counts (migration 088): a Bedarfsposition never; an
    alternative only when it is the selected one of its group; any other line
    as before (`is_selected or not is_optional`)."""
    if line.get("contingent"):
        return False
    if line.get("alt_group"):
        return bool(line.get("is_selected"))
    return bool(line.get("is_selected", True) or not line.get("is_optional"))


def is_offered_option(line: dict) -> bool:
    """An optional add-on the customer has not chosen (the old rule)."""
    return bool(line.get("is_optional") and not line.get("is_selected")
                and not line.get("alt_group") and not line.get("contingent"))


def normalise_alternatives(lines: list[dict]) -> list[dict]:
    """Alternatives as the business writes them: the Grundposition of each
    group is selected, every alternative deselected, `alt_of` is the
    Grundposition's position. An alternative is not also optional or
    contingent (a "statt" line that is also "auf Wunsch zusätzlich" has no
    meaning). A group with a single line is no group. Mutates and returns.
    """
    groups: dict[str, list[dict]] = {}
    for ln in lines:
        g = (ln.get("alt_group") or "").strip() or None
        ln["alt_group"] = g
        if g:
            groups.setdefault(g, []).append(ln)
    for g, members in groups.items():
        if len(members) < 2:
            members[0]["alt_group"] = None
            members[0].pop("alt_of", None)
            continue
        members.sort(key=lambda m: int(m.get("position") or 0))
        base = members[0]
        for m in members:
            m["is_optional"] = False
            m["contingent"] = False
            m["is_selected"] = m is base
            m["alt_of"] = int(base.get("position") or 0)
    for ln in lines:
        if not ln.get("alt_group"):
            ln.pop("alt_of", None)
    return lines


def choose_alternatives(lines: list[dict], chosen: dict) -> dict[str, str]:
    """The customer's pick per group, validated: {alt_group: line_id}. A
    group not named keeps its Grundposition; an id that is not a member of
    the group it is named for is refused (ValueError)."""
    by_group: dict[str, set] = {}
    for ln in lines:
        if ln.get("alt_group"):
            by_group.setdefault(ln["alt_group"], set()).add(str(ln["id"]))
    out: dict[str, str] = {}
    for g, lid in (chosen or {}).items():
        if g not in by_group or str(lid) not in by_group[g]:
            raise ValueError("Diese Alternative gehört nicht zu diesem Angebot.")
        out[g] = str(lid)
    return out


# ── Skonto ──────────────────────────────────────────────────────────────

def skonto_of(quote: dict) -> Optional[tuple[Decimal, int]]:
    pct, days = quote.get("skonto_pct"), quote.get("skonto_days")
    if pct is None or days is None or _d(pct) <= 0 or int(days) <= 0:
        return None
    return _d(pct), int(days)


def _pct(v: Any) -> str:
    return f"{_d(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def payment_sentence(doc: dict, days: int, *, after: str = "nach Rechnungserhalt") -> str:
    """The payment condition. Without Skonto exactly the sentence every quote
    has always printed."""
    sk = skonto_of(doc)
    if not sk:
        return f"Zahlung innerhalb von {days} Tagen {after} ohne Abzug."
    pct, sdays = sk
    return (f"Zahlung innerhalb von {sdays} Tagen {after} abzüglich {_pct(pct)} % Skonto, "
            f"innerhalb von {days} Tagen ohne Abzug.")


def invoice_skonto(inv: dict) -> Optional[tuple[Decimal, Any]]:
    """(percentage, last day) of an issued invoice's Skonto, or None. The
    period runs from the invoice date, as the quote's "innerhalb von N Tagen
    nach Rechnungserhalt" promised (counted from the date, the reading a
    customer can check on the document)."""
    from datetime import timedelta
    sk = skonto_of(inv)
    if not sk or not inv.get("issue_date"):
        return None
    return sk[0], inv["issue_date"] + timedelta(days=sk[1])


def invoice_skonto_sentence(inv: dict) -> Optional[str]:
    sk = invoice_skonto(inv)
    if not sk:
        return None
    return f"Bei Zahlung bis {sk[1].strftime('%d.%m.%Y')} abzüglich {_pct(sk[0])} % Skonto."


# ── Zahlungsplan ────────────────────────────────────────────────────────

def clean_plan(plan: Optional[Iterable[dict]]) -> Optional[list[dict]]:
    """Validate a payment plan: 1–8 instalments, shares > 0 adding up to
    exactly 100 %, `due` from PLAN_DUE. Returns the stored form, or None for
    an empty plan. Raises ValueError with a German sentence otherwise."""
    if plan is None:
        return None
    items = list(plan)
    if not items:
        return None
    if len(items) > 8:
        raise ValueError("Ein Zahlungsplan hat höchstens 8 Raten.")
    out = []
    total = Decimal("0")
    for it in items:
        pct = _d(it.get("pct"))
        due = it.get("due") or "progress"
        if pct <= 0 or pct > 100:
            raise ValueError("Jede Rate braucht einen Anteil zwischen 0 und 100 %.")
        if due not in PLAN_DUE:
            raise ValueError("Unbekannter Fälligkeitszeitpunkt im Zahlungsplan.")
        label = str(it.get("label") or "").strip()[:80] or PLAN_DUE_LABEL[due].capitalize()
        total += pct
        out.append({"label": label, "pct": float(pct), "due": due})
    if total != Decimal("100"):
        raise ValueError(f"Die Raten ergeben {_pct(total)} % statt 100 %.")
    return out


def plan_warnings(quote: dict, supplier_country: str) -> list[dict]:
    """What a German Verbraucherbauvertrag's payment plan breaches. Only
    for that contract type, only for a German business: § 650m BGB is German
    law and binds only the Verbraucherbauvertrag."""
    if (supplier_country or "AT").upper() != "DE" or not quote.get("consumer_building_contract"):
        return []
    plan = quote.get("payment_plan") or []
    before = sum((_d(p.get("pct")) for p in plan if p.get("due") != "acceptance"), Decimal("0"))
    out = []
    if before > CAP_650M:
        out.append({
            "code": "650m_cap",
            "message": (f"Abschläge vor der Abnahme ergeben {_pct(before)} %. Bei einem "
                        "Verbraucherbauvertrag dürfen sie zusammen höchstens 90 % der "
                        "Gesamtvergütung betragen (§ 650m Abs. 1 BGB)."),
        })
    if before > 0:
        out.append({
            "code": "650m_security",
            "message": ("Mit der ersten Abschlagszahlung steht dem Verbraucher eine Sicherheit "
                        "von 5 % der Gesamtvergütung zu, auf Ihren Wunsch als Einbehalt "
                        "(§ 650m Abs. 2 BGB)."),
        })
    return out


def plan_rows(quote: dict) -> list[tuple[str, str, Decimal]]:
    """(label, when, gross amount) per instalment, from the quote's gross
    total. The last instalment takes the rounding remainder so the rows add
    up to the total to the cent."""
    plan = quote.get("payment_plan") or []
    gross = _d(quote.get("gross_total"))
    rows = []
    left = gross
    for i, p in enumerate(plan):
        if i == len(plan) - 1:
            amt = left
        else:
            amt = (gross * _d(p.get("pct")) / Decimal("100")).quantize(Decimal("0.01"))
            left -= amt
        rows.append((f"{p.get('label')} ({_pct(p.get('pct'))} %)",
                     PLAN_DUE_LABEL.get(p.get("due"), ""), amt))
    return rows


# ── Förderklausel ───────────────────────────────────────────────────────

def funding_clause(quote: dict, supplier_country: str) -> Optional[str]:
    """The condition the contract is made under when the customer applies
    for a grant. Wording is ours; what KfW asks for (an aufschiebende or
    auflösende Bedingung in the contract, set before signing) is from the
    KfW 458 page cited above."""
    if not quote.get("subject_to_funding"):
        return None
    body = "der zuständigen Förderstelle" + (" (z. B. KfW)" if (supplier_country or "").upper() == "DE" else "")
    if (quote.get("funding_condition") or "aufschiebend") == "aufloesend":
        return (f"Dieser Vertrag steht unter der auflösenden Bedingung, dass {body} die "
                "beantragte Förderung für dieses Vorhaben ablehnt. Mit Zugang der Ablehnung "
                "entfällt der Vertrag.")
    return (f"Dieser Vertrag steht unter der aufschiebenden Bedingung, dass der Auftraggeber "
            f"für dieses Vorhaben eine Förderzusage {body} erhält. Er tritt erst mit Zugang "
            "der Förderzusage in Kraft.")


# Heating jobs a German household typically finances with the KfW 458
# Heizungsförderung (heat pump, biomass, solar thermal). The editor suggests
# the Förderklausel for them; it is never switched on by itself, because a
# contract under a condition the customer did not ask for never takes effect.
FUNDING_HINT_JOBS = ("waermepumpe", "pellet", "biomasse", "solarthermie")


def funding_suggested(quote: dict, lines: list, supplier_country: str) -> bool:
    """Whether to suggest the Förderklausel (buyer_vu-01): a German business,
    clause not yet set, a heating line of a KfW-458-type system."""
    if (supplier_country or "").upper() != "DE" or quote.get("subject_to_funding"):
        return False
    for ln in lines or []:
        key = str(ln.get("job_key") or "")
        if (ln.get("trade") == "heizung" or key.startswith("heizung.")) and \
                any(w in key for w in FUNDING_HINT_JOBS):
            return True
    return False


# ── Pauschal / Regie ────────────────────────────────────────────────────

def mode_of(quote: dict) -> str:
    m = quote.get("pricing_mode") or "einheitspreis"
    return m if m in PRICING_MODES else "einheitspreis"


PAUSCHAL_CLAUSE = ("Pauschalpreis: Die beschriebenen Leistungen werden zum angegebenen "
                   "Pauschalpreis ausgeführt. Abweichungen der Mengen innerhalb des "
                   "beschriebenen Umfangs ändern den Preis nicht; zusätzliche oder geänderte "
                   "Leistungen werden gesondert vereinbart.")
REGIE_CLAUSE = ("Abrechnung nach Aufwand: Berechnet werden die tatsächlich geleisteten "
                "Stunden laut Stundennachweis zu den angegebenen Stundensätzen und das "
                "Material nach Verbrauch. Die Mengen in diesem Angebot sind geschätzt.")


def kind_split(lines: list[dict]) -> dict[str, Decimal]:
    """Net per kind over the lines that count (for the Pauschal split)."""
    out: dict[str, Decimal] = {}
    for ln in lines:
        if counts(ln):
            k = ln.get("kind") or "other"
            out[k] = out.get(k, Decimal("0")) + _d(ln.get("net_amount"))
    return out


# ── Regie: the invoice from the Stundennachweis (calc_tool-07) ───────────

REGIE_HOURS_LABEL = "Arbeitszeit laut Stundennachweis"
REGIE_SPLIT_SUFFIX = " (Stunden laut Stundennachweis, aufgeteilt wie im Angebot)"


def is_hour_line(ln: dict) -> bool:
    """A labour line billed by the hour (not a Nachtrag's agreed hours)."""
    unit = str(ln.get("unit") or "").strip().lower()
    return ((ln.get("kind") or "") == "labor" and unit in ("h", "std", "std.", "stunde", "stunden")
            and not ln.get("source_change_order_id"))


def regie_invoice_lines(lines: list[dict], billable_hours: float,
                        span: Optional[str] = None) -> list[dict]:
    """The invoice lines of a Regie job with the hours actually logged.

    The quote's hour lines were estimates ("Menge geschätzt, Abrechnung nach
    Stundennachweis"); the invoice bills the billable hours of the job's
    time log instead. With one hourly rate they become one line at that
    rate. With several rates (say Meister and Geselle) the log does not say
    who worked, so each line's estimate is scaled to the logged total and
    the description says so: a draft the pro checks before issuing.
    Material, Anfahrt and Nachträge stay as they are. No logged hours, no
    hour lines: the lines come back unchanged."""
    hours = [ln for ln in lines if is_hour_line(ln)]
    total = sum((_d(ln.get("qty")) for ln in hours), Decimal("0"))
    logged = _d(billable_hours).quantize(Decimal("0.01"))
    if not hours or logged <= 0 or total <= 0:
        return lines
    when = f" ({span})" if span else ""
    rates = {_d(ln.get("unit_price")) for ln in hours}
    hid = {id(ln) for ln in hours}
    out: list[dict] = []
    if len(rates) == 1:
        first = hours[0]
        for ln in lines:
            if ln is first:
                out.append({**ln, "description": REGIE_HOURS_LABEL + when,
                            "qty": float(logged), "unit": "h"})
            elif id(ln) not in hid:
                out.append(ln)
    else:
        # Scaled to the logged total; the last hour line takes the rounding
        # remainder so the lines add up to exactly the hours logged.
        left = logged
        for ln in lines:
            if id(ln) not in hid:
                out.append(ln)
                continue
            if ln is hours[-1]:
                q = left
            else:
                q = (_d(ln.get("qty")) * logged / total).quantize(Decimal("0.01"))
                left -= q
            out.append({**ln, "qty": float(q),
                        "description": f"{ln.get('description') or ''}{REGIE_SPLIT_SUFFIX}"})
    for i, ln in enumerate(out, start=1):
        ln["position"] = i
    return out
