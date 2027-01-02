"""Country-scoped VAT rules and invoice mandatory-field logic.

The migration plan calls for picking one launch country and configuring the
other rather than hardcoding it. The Mongo build hardcoded AT's 20% in
`pro_invoicing.VAT_RATE_DEFAULT`, which would have invoiced German customers
at the wrong rate.

Nothing here is a substitute for a Steuerberater review before launch. It
encodes the rules; a professional confirms them.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

# ── VAT rates by country ───────────────────────────────────────────────
# AT: 20 standard · 13 (Beherbergung, some cultural) · 10 (food, books, rent)
# DE: 19 standard · 7 reduced
RATES: dict[str, dict[str, float]] = {
    "AT": {"standard": 20.0, "reduced": 10.0, "reduced_alt": 13.0, "zero": 0.0},
    "DE": {"standard": 19.0, "reduced": 7.0, "reduced_alt": 7.0, "zero": 0.0},
}
DEFAULT_COUNTRY = "AT"

# Treatments that carry no VAT regardless of country.
ZERO_RATED = {"kleinunternehmer", "reverse_charge_13b", "intra_eu", "export", "zero"}


@dataclass(frozen=True)
class TaxContext:
    """Everything needed to decide how a line is taxed."""
    supplier_country: str = DEFAULT_COUNTRY
    customer_country: str = DEFAULT_COUNTRY
    customer_is_business: bool = False
    customer_has_valid_vat_id: bool = False
    customer_is_bauleister: bool = False
    supplier_is_kleinunternehmer: bool = False
    is_bauleistung: bool = False


def vat_rate(treatment: str, country: str = DEFAULT_COUNTRY) -> float:
    if treatment in ZERO_RATED:
        return 0.0
    table = RATES.get((country or DEFAULT_COUNTRY).upper(), RATES[DEFAULT_COUNTRY])
    return table.get(treatment, table["standard"])


def line_rate(treatment: str, given: Any, country: str = DEFAULT_COUNTRY) -> Any:
    """The VAT rate of a new line in `country`.

    `given` is kept, except when it belongs to the other country: after a
    business changed its country, the lines of a quote accepted before still
    say 20 %, and a German invoice took that over. Such a rate becomes the
    one of the same kind here (20 and 19, 10/13 and 7).
    """
    if treatment in ZERO_RATED or given is None:
        return vat_rate(treatment, country)
    c = (country or DEFAULT_COUNTRY).upper()
    rate = float(given)
    if c not in RATES or rate in RATES[c].values():
        return given
    for other, table in RATES.items():
        kind = next((k for k, r in table.items() if r == rate), None)
        if other != c and kind:
            return RATES[c][kind]
    return given


def valid_rates(country: str = DEFAULT_COUNTRY) -> set[float]:
    """The VAT rates that exist in a country, 0 included."""
    return set((RATES.get((country or DEFAULT_COUNTRY).upper()) or RATES[DEFAULT_COUNTRY]).values())


def receipt_rates(country: str = DEFAULT_COUNTRY) -> list[float]:
    """The rates a receipt (Eingangsrechnung) can carry, highest first.

    The same table the invoices use, keyed by the pro's own country
    (`pro_profiles.invoice_country`). The receipt form offered AT's 20/13/10/0
    to everyone and the API defaulted to 20 %, so a German pro's 119 € receipt
    was booked as 99,17 + 19,83 and Kz 66 overstated the Vorsteuer. A receipt
    at a foreign rate is not domestic Vorsteuer either way; it is entered at
    0 % (gross = cost).
    """
    return sorted(valid_rates(country), reverse=True)


def standard_rate(country: str = DEFAULT_COUNTRY) -> float:
    return vat_rate("standard", country)


def change_order_rate(ctx: "TaxContext", requested: Optional[float] = None) -> float:
    """The VAT rate a Nachtrag is agreed at, from the pro's own rules.

    The screens sent a hard-coded 20, so a German pro billed Nachträge at
    20 % instead of 19 %, and a Kleinunternehmer's customer approved one in
    the portal "plus 20 % VAT" that was never charged. The context decides
    first (Kleinunternehmer, export, intra-EU); a requested rate is kept only
    on a standard-rated job and only if the pro's country has it.
    """
    treatment = resolve_treatment(ctx)
    rate = vat_rate(treatment, ctx.supplier_country)
    if treatment == "standard" and requested is not None \
            and float(requested) in valid_rates(ctx.supplier_country):
        return float(requested)
    return rate


class TreatmentRefused(ValueError):
    """A requested tax treatment the context does not permit.

    Raised rather than quietly downgraded. A line sent as
    `reverse_charge_13b` used to come back `standard` at 20 %: the pro
    charged VAT they should not have collected, the §13b note never printed,
    and the invoice was defective under §11 UStG — refusable by the
    recipient. Whatever the right answer is, it is not "bill 20 % and say
    nothing".
    """


def _by_context(ctx: TaxContext, *, bauleistung: bool) -> str:
    """The treatment the context alone dictates, ignoring any request."""
    if ctx.supplier_is_kleinunternehmer:
        return "kleinunternehmer"

    # §13b UStG — Bauleistung supplied to another Bauleister. The liability
    # shifts to the recipient; the invoice shows no VAT and must say why.
    if bauleistung and ctx.customer_is_bauleister \
            and ctx.customer_country == ctx.supplier_country:
        return "reverse_charge_13b"

    if ctx.customer_country != ctx.supplier_country:
        eu = {"AT","DE","BE","BG","HR","CY","CZ","DK","EE","FI","FR","GR","HU","IE",
              "IT","LV","LT","LU","MT","NL","PL","PT","RO","SK","SI","ES","SE"}
        if ctx.customer_country not in eu:
            return "export"
        if ctx.customer_is_business and ctx.customer_has_valid_vat_id:
            return "intra_eu"
        # EU private customer: taxed where the service is supplied. For work on
        # immovable property that is the property's location — which for these
        # five trades is effectively always the site.

    return "standard"


def resolve_treatment(ctx: TaxContext, *, requested: Optional[str] = None) -> str:
    """Pick the tax treatment for a line.

    Order matters: Kleinunternehmer status overrides everything (they may not
    show VAT at all), then §13b, then cross-border rules. An explicitly
    requested reduced rate is honoured only once none of those apply.

    `requested="reverse_charge_13b"` is how a caller declares the line *is* a
    Bauleistung. That is a fact about the work rather than about the customer,
    so only the tradesperson issuing the invoice can know it — and nothing in
    the product ever set `is_bauleistung`, which left §13b unreachable.

    A request the context cannot grant raises. It used to resolve silently to
    `standard`: the pro charged 20 % VAT they should not have collected, the
    §13b note never printed, and the invoice was defective under §11 UStG and
    refusable by the recipient. Whatever the right answer is, it is not "bill
    twenty per cent and say nothing".
    """
    bauleistung = ctx.is_bauleistung or requested == "reverse_charge_13b"
    resolved = _by_context(ctx, bauleistung=bauleistung)

    if requested is None or requested == resolved:
        return resolved

    # The caller may choose a lower rate, but only where the context has not
    # already decided something stronger.
    if resolved == "standard" and requested in ("reduced", "reduced_alt", "zero"):
        return requested

    if requested == "reverse_charge_13b":
        raise TreatmentRefused(
            "Reverse Charge für Bauleistungen (AT § 19 Abs. 1a, DE § 13b UStG) "
            "setzt einen Kunden im selben Land voraus, der als Bauleister "
            "markiert ist. (Reverse charge for construction work needs a "
            "customer in the same country who is marked as a Bauleister.)")
    if requested in ("kleinunternehmer", "intra_eu", "export"):
        raise TreatmentRefused(
            f"'{requested}' follows from the customer's country and status and "
            f"cannot be set per line. This invoice resolves to '{resolved}'.")
    # A reduced rate asked for on a line the context has already zero-rated:
    # the context wins, and it is not an error to have asked.
    return resolved


def carried_line(line: dict) -> dict:
    """A stored line, ready to be resolved again under a different customer.

    A draft follows its job's customer, and the customer is what decides the
    treatment: a line resolved as `standard` for "no customer yet" may be
    intra-EU or §13b for the business actually chosen. So the context-driven
    treatments are dropped and resolved afresh; only what the pro asked for
    explicitly (a reduced rate, a Bauleistung) is asked for again. A forced
    0 % from a zero-rated treatment must not survive as an explicit rate, or
    the line would stay at 0 % after becoming taxable.
    """
    out = dict(line)
    old = out.get("tax_treatment")
    if old in ZERO_RATED:
        out.pop("vat_rate", None)
    if old not in ("reduced", "reduced_alt", "zero", "reverse_charge_13b"):
        out.pop("tax_treatment", None)
    return out


def resolve_carried(ctx: TaxContext, line: dict) -> dict:
    """resolve_treatment for a carried line, never refusing.

    A draft whose new customer cannot take the Bauleistung reverse charge is
    re-resolved by its context instead of blocking the change: the pro sees
    the draft before anything is sent and can correct it there.
    """
    out = dict(line)
    try:
        resolve_treatment(ctx, requested=out.get("tax_treatment"))
    except TreatmentRefused:
        out.pop("tax_treatment", None)
        out.pop("vat_rate", None)
    return out


def legal_note(treatment: str, country: str = DEFAULT_COUNTRY) -> Optional[str]:
    """The sentence the invoice must carry for a non-standard treatment.

    Omitting these is not cosmetic: a §13b invoice without the note is
    defective, and the recipient can refuse it.
    """
    c = (country or DEFAULT_COUNTRY).upper()
    if treatment == "kleinunternehmer":
        return ("Gemäß § 6 Abs. 1 Z 27 UStG wird keine Umsatzsteuer ausgewiesen "
                "(Kleinunternehmerregelung)." if c == "AT" else
                "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet "
                "(Kleinunternehmerregelung).")
    if treatment == "reverse_charge_13b":
        # The enum keeps its German name, but the citation follows the
        # invoice's country: an Austrian invoice citing § 13b cites a law that
        # does not apply to it. AT: § 19 Abs. 1a UStG 1994. DE: § 13b UStG,
        # whose § 14a Abs. 5 asks for the words "Steuerschuldnerschaft des
        # Leistungsempfängers".
        if c == "AT":
            return ("Übergang der Steuerschuld auf den Leistungsempfänger gemäß "
                    "§ 19 Abs. 1a UStG 1994 (Bauleistungen). Die Umsatzsteuer ist "
                    "vom Leistungsempfänger abzuführen.")
        return ("Steuerschuldnerschaft des Leistungsempfängers gemäß § 13b UStG "
                "(Bauleistung). Die Umsatzsteuer ist vom Leistungsempfänger abzuführen.")
    if treatment == "intra_eu":
        return ("Steuerfreie innergemeinschaftliche Leistung — "
                "Reverse Charge gemäß Art. 196 MwStSystRL.")
    if treatment == "export":
        return "Steuerfreie Ausfuhrlieferung / Drittlandsleistung."
    return None


def mandatory_fields(country: str = DEFAULT_COUNTRY) -> list[str]:
    """Fields an invoice must carry. Used to block issuing an incomplete one.

    AT: § 11 UStG · DE: § 14 UStG. The two lists agree in substance; the
    labels differ (UID vs USt-IdNr), which the UI layer localises.
    """
    return [
        "supplier_name", "supplier_address",
        "supplier_vat_id_or_tax_number",
        "customer_name", "customer_address",
        "invoice_number", "issue_date",
        "service_date",             # Leistungszeitpunkt / -zeitraum
        "line_descriptions", "net_amount", "vat_rate", "vat_amount", "gross_amount",
    ]


# What issue() refuses over, with the label each code is reported under.
# German first (the invoice's language), English after it.
MISSING_LABELS: dict[str, tuple[str, str]] = {
    "supplier_name": ("Dein Firmenname", "your business name"),
    "supplier_address": ("Deine Geschäftsadresse (Straße, PLZ, Ort)",
                         "your business address (street, postcode, city)"),
    # Asked only of an Austrian business that is not a Kleinunternehmer, so
    # the label says the way out for one who is.
    "supplier_vat_id": ("Ihre UID-Nummer (als Kleinunternehmer ohne UID: "
                        "„Kleinunternehmer“ ankreuzen und die Steuernummer eintragen)",
                        "your VAT ID (UID); as a Kleinunternehmer without one: tick "
                        "Kleinunternehmer and enter your tax number"),
    "supplier_tax_id": ("Deine USt-IdNr. oder Steuernummer",
                        "your VAT ID or tax number"),
    "customer": ("ein Kunde (Rechnungsempfänger)", "a customer (the recipient)"),
    "customer_name": ("der Name des Kunden", "the customer's name"),
    "customer_address": ("die Adresse des Kunden (Straße, PLZ, Ort)",
                         "the customer's address (street, postcode, city)"),
    "customer_vat_id": ("die UID-Nummer des Kunden", "the customer's VAT ID"),
    "service_date": ("das Leistungsdatum", "the service date"),
    "lines": ("mindestens eine Position", "at least one line item"),
}

# § 11 Abs. 1 Z 2 UStG (AT): above this gross amount an invoice to a
# business must also carry the recipient's UID.
AT_RECIPIENT_UID_ABOVE = 10_000


def missing_for_issue(*, country: str, is_kleinunternehmer: bool,
                      pro: Optional[dict], customer: Optional[dict],
                      service_date_start: Any, line_count: int,
                      gross: float = 0, reverse_charge: bool = False) -> list[str]:
    """The mandatory invoice fields this draft still lacks, as codes.

    § 11 Abs. 1 UStG (AT) and § 14 Abs. 4 UStG (DE). Checked before a
    number is allocated, because an issued invoice cannot be edited: what is
    missing at issue is missing for good, and the only repair is a Storno.

    Deliberately stricter than the law in one place: the Kleinbetrags-
    rechnung (AT up to 400 €, DE up to 250 €) may omit the recipient, but a
    tradesperson's invoice nearly always has one, and one rule is easier to
    get right than two.
    """
    c = (country or DEFAULT_COUNTRY).upper()
    p = pro or {}
    out: list[str] = []

    if not ((p.get("business_name") or p.get("name") or "").strip()):
        out.append("supplier_name")
    if not all((p.get(k) or "").strip() for k in
               ("business_address", "business_postal_code", "business_city")):
        out.append("supplier_address")
    vat_id = (p.get("vat_id") or "").strip()
    tax_no = (p.get("tax_number") or "").strip()
    if c == "AT" and not is_kleinunternehmer:
        # AT names the UID; a Steuernummer does not stand in for it.
        if not vat_id:
            out.append("supplier_vat_id")
    elif not (vat_id or tax_no):
        # DE: either one (§ 14 Abs. 4 Nr. 2). An Austrian Kleinunternehmer
        # usually has no UID, but always has a Steuernummer.
        out.append("supplier_tax_id")

    if not customer:
        out.append("customer")
    else:
        name = (customer.get("company_name") or customer.get("name") or "").strip()
        if not name:
            out.append("customer_name")
        if not all((customer.get(k) or "").strip() for k in
                   ("address", "postal_code", "city")):
            out.append("customer_address")
        # AT only: § 11 Abs. 1a needs the recipient's UID on a reverse-charge
        # invoice, and § 11 Abs. 1 Z 2 above 10.000 € to a business. § 13b
        # in DE asks for neither.
        needs_uid = c == "AT" and (
            reverse_charge
            or (customer.get("type") == "business" and gross > AT_RECIPIENT_UID_ABOVE))
        if needs_uid and not (customer.get("vat_id") or "").strip():
            out.append("customer_vat_id")

    if not service_date_start:
        out.append("service_date")
    if line_count <= 0:
        out.append("lines")
    return out


def site_country_of(job: Optional[dict]) -> Optional[str]:
    """The country the work is done in, when the job actually says.

    `jobs.site_country` defaults to 'AT' whether or not a site was entered,
    so a German pro's job with no address reads as Austrian. Only a site
    with an address, postcode or city counts as a stated place.
    """
    if not job:
        return None
    if not any((job.get(k) or "").strip() for k in
               ("site_address", "site_postal_code", "site_city")):
        return None
    c = (job.get("site_country") or "").strip().upper()
    return c or None


def foreign_site_refusal(supplier_country: str, site_country: Optional[str]) -> Optional[str]:
    """Refuse an invoice for work on a property in another country.

    Work on a building or plot is taxed where the property is (§ 3a Abs. 9
    UStG AT, § 3a Abs. 3 Nr. 1 UStG DE). An Austrian pro tiling a bathroom
    in Freilassing owes German VAT, not Austrian: to a household that means
    registering in Germany and charging 19 %, to a German business it means
    the German reverse charge. Neither is something this product can issue
    correctly yet, and billing home-country VAT is simply wrong — so it
    refuses rather than guesses.
    """
    sup = (supplier_country or DEFAULT_COUNTRY).upper()
    if site_country and site_country != sup:
        return (f"Der Leistungsort liegt in {site_country}, Dein Unternehmen in {sup}. "
                f"Arbeiten an einem Grundstück sind dort steuerbar, wo es liegt; "
                f"diese Rechnung kann hier noch nicht korrekt ausgestellt werden. "
                f"Bitte mit Deiner Steuerberatung klären. "
                f"(The work site is in {site_country}, your business in {sup}. Work on "
                f"a property is taxed where it lies, so this invoice cannot be issued "
                f"correctly here yet.)")
    return None


def missing_message(codes: list[str]) -> str:
    """One sentence a pro can act on, German then English."""
    de = ", ".join(MISSING_LABELS[c][0] for c in codes)
    en = ", ".join(MISSING_LABELS[c][1] for c in codes)
    return (f"Die Rechnung kann noch nicht ausgestellt werden. Es fehlt: {de}. "
            f"(The invoice cannot be issued yet. Missing: {en}.)")


def is_35a_eligible(ctx: TaxContext) -> bool:
    """§35a EStG applies to German private customers.

    They may deduct 20% of the LABOUR portion (capped) from their income tax,
    provided the invoice separates labour from material and the bill is paid
    by bank transfer rather than cash. Austria has no direct equivalent, but
    splitting the invoice costs nothing and helps the customer either way —
    so the split is always produced and only the on-invoice hint is gated.
    """
    return ctx.customer_country == "DE" and not ctx.customer_is_business


def retention_notice(country: str, customer_is_business: bool) -> Optional[str]:
    """§ 14 Abs. 4 Nr. 9 UStG (DE): the household's duty to keep the invoice.

    Mandatory on a German invoice for work in connection with a property
    (§ 14 Abs. 2 Satz 1 Nr. 1) to a recipient who is not a business. Every
    trade this product serves works on buildings or grounds, so the property
    condition is taken as met. Leaving the notice out does not void the
    invoice, but the invoice is incomplete without it. Austria has no
    equivalent.
    """
    if (country or "").upper() == "DE" and not customer_is_business:
        return ("Hinweis: Sie sind gesetzlich verpflichtet, diese Rechnung, einen "
                "Zahlungsbeleg oder eine andere beweiskräftige Unterlage zwei Jahre "
                "lang aufzubewahren (§ 14b Abs. 1 Satz 5 UStG).")
    return None


# § 35a EStG covers Arbeits-, Maschinen- und Fahrtkosten; material does not
# count. "other" lines are not known to be any of the three, so they are kept
# out of the deductible figure rather than claimed on the customer's behalf.
KINDS_35A = ("labor", "travel")


def is_offsite(job_key, rate_key) -> bool:
    """Whether a catalogue line is workshop labour. § 35a covers only work done
    in the household: "Soweit Arbeiten in der Werkstatt eines Handwerkers
    erbracht werden, sind die darauf entfallenden Lohnkosten nicht nach § 35a
    Abs. 3 EStG begünstigt" (BFH 13.05.2020, VI R 4/18). A line holds its job
    and its rate key (`{job}.{operation}`), so nothing new is stored."""
    if not job_key or not str(rate_key or "").startswith(f"{job_key}."):
        return False
    from services import estimator  # lazy: estimator imports this module
    op = str(rate_key)[len(job_key) + 1:]
    return any(o["key"] == op and o.get("offsite")
               for o in (estimator.get_job(job_key) or {}).get("operations") or [])


def split_35a(lines: list, discount_pct=0) -> dict:
    """The § 35a figures for a German household, from the invoice's lines.

    Gross: the deduction is 20 % of the labour cost *including* VAT, so a net
    figure cost the household the VAT part of its claim. Each line is reduced
    by the document discount and rounded per line, as issue() does.

    A line whose job has the class "none" (a grave, the demolition of a house,
    a rental) never counts, and neither does workshop labour (`is_offsite`):
    it stands with the material.
    """
    from decimal import Decimal, ROUND_HALF_UP
    cent = Decimal("0.01")
    keep = Decimal(1) - Decimal(str(discount_pct or 0)) / Decimal(100)
    out = {"deductible_gross": Decimal(0), "deductible_vat": Decimal(0),
           "other_gross": Decimal(0)}
    for l in lines or []:
        net = (Decimal(str(l.get("net_amount") or 0)) * keep).quantize(cent, ROUND_HALF_UP)
        vat = (Decimal(str(l.get("vat_amount") or 0)) * keep).quantize(cent, ROUND_HALF_UP)
        if l.get("kind") in KINDS_35A and l.get("tax_35a_class") != "none":
            out["deductible_gross"] += net + vat
            out["deductible_vat"] += vat
        else:
            out["other_gross"] += net + vat
    return out


# § 35a EStG as in force (gesetze-im-internet.de/estg/__35a.html, opened
# 24.12.2026): Abs. 3 Handwerkerleistungen "um 20 Prozent der Aufwendungen
# …, höchstens jedoch um 1 200 Euro", not for "öffentlich geförderte
# Maßnahmen"; Abs. 2 haushaltsnahe Dienstleistungen 20 %, höchstens 4 000
# Euro; Abs. 5: only Arbeitskosten, a Rechnung, and payment to the
# provider's account. Wave E P04 (buyer_vu-04): which jobs are haushaltsnahe
# Dienstleistungen is now read from the catalogue (`tax_35a_class`, set in
# tools/catalogue/links_gold.py from BMF-Schreiben 9.11.2016, Anlage 1); a
# job it does not name keeps the Handwerker cap, which can only understate.
RATE_35A = Decimal("0.20")
CAP_35A_HANDWERKER = Decimal("1200")
CAP_35A_HAUSHALTSNAH = Decimal("4000")


def quote_credit_35a(lines: list, discount_pct=0, classes: Optional[dict] = None) -> dict:
    """The § 35a figure a quote can promise a German household (E26).

    `lines` are quote lines (`net_amount`, `vat_rate`, `kind`, `job_key` and
    the optional flags); an optional position the customer has not picked is
    not part of the price, so not of the claim either. Reuses `split_35a`, so
    the quote and the invoice count the same lines.

    Wave E P04 (buyer_vu-04): each line counts under its job's class —
    "haushaltsnah" (Abs. 2, at most 4,000 EUR) or "handwerker" (Abs. 3, at
    most 1,200 EUR); a job of class "none" does not count. The two caps are
    separate amounts in the law, so a quote with both gets both. `classes`
    maps job_key -> class; without it the catalogue's `tax_35a_class` is
    read, and a line without a job counts as Handwerkerleistung (the lower
    cap, which can only understate). Returns `labour_gross`, `credit`, `cap`
    (of the classes present) and `parts` per class.
    """
    from decimal import ROUND_HALF_UP

    from services.quote_model import counts
    if classes is None:
        from services import estimator  # lazy: estimator imports this module
        classes = {}
        for l in lines or []:
            k = l.get("job_key")
            if k and k not in classes:
                classes[k] = (estimator.get_job(k) or {}).get("tax_35a_class") or "handwerker"
    picked: dict[str, list] = {"haushaltsnah": [], "handwerker": []}
    for l in lines or []:
        # Not chosen, not part of the price: an optional add-on, an
        # alternative that was not picked, a Bedarfsposition (Wave E P02).
        if not counts(l):
            continue
        cls = classes.get(l.get("job_key")) or "handwerker"
        if cls not in picked:
            continue
        net = Decimal(str(l.get("net_amount") or 0))
        vat = (net * Decimal(str(l.get("vat_rate") or 0)) / Decimal(100)).quantize(
            Decimal("0.01"), ROUND_HALF_UP)
        none = l.get("offsite") or is_offsite(l.get("job_key"), l.get("rate_key"))
        picked[cls].append({"kind": l.get("kind"), "net_amount": net, "vat_amount": vat,
                            "tax_35a_class": "none" if none else cls})
    parts = []
    for cls, cap in (("haushaltsnah", CAP_35A_HAUSHALTSNAH), ("handwerker", CAP_35A_HANDWERKER)):
        labour = split_35a(picked[cls], discount_pct)["deductible_gross"]
        if labour <= 0:
            continue
        credit = min((labour * RATE_35A).quantize(Decimal("0.01"), ROUND_HALF_UP), cap)
        parts.append({"class": cls, "labour_gross": labour, "credit": credit, "cap": cap})
    if not parts:
        return {"labour_gross": Decimal(0), "credit": Decimal(0), "cap": CAP_35A_HANDWERKER,
                "parts": []}
    return {"labour_gross": sum((p["labour_gross"] for p in parts), Decimal(0)),
            "credit": sum((p["credit"] for p in parts), Decimal(0)),
            "cap": sum((p["cap"] for p in parts), Decimal(0)), "parts": parts}


def show_35a_on_quote(supplier_country: str, customer: Optional[dict]) -> bool:
    """Only a German business's quote to a German private customer (E26).

    A quote to nobody is not shown it: whether the reader is a household is
    exactly what is unknown. Never for Austria, never business to business.
    """
    cust = customer or {}
    if not (cust.get("name") or cust.get("company_name")):
        return False
    if (supplier_country or "").upper() != "DE":
        return False
    ctx = TaxContext(supplier_country="DE",
                     customer_country=(cust.get("country") or "DE").upper(),
                     customer_is_business=(cust.get("type") == "business"))
    return is_35a_eligible(ctx)


_CLASS_35A_DE = {"haushaltsnah": "haushaltsnahe Dienstleistungen",
                 "handwerker": "Handwerkerleistungen"}


def line_35a(credit: dict) -> str:
    """The sentence under the quote total, with the cap of each class the
    quote's labour falls under (Wave E P04, buyer_vu-04)."""
    def eur(v):
        return f"{Decimal(v):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    parts = credit.get("parts") or [{"class": "handwerker", **credit}]
    tail = ("Voraussetzung: Rechnung und Zahlung auf unser Konto; nicht bei öffentlich "
            "geförderten Maßnahmen.")
    if len(parts) == 1:
        p = parts[0]
        return (f"Steuerermäßigung nach § 35a EStG: ca. {eur(p['credit'])} "
                f"(20 % der Arbeits- und Fahrtkosten inkl. USt von {eur(p['labour_gross'])}, "
                f"höchstens {eur(p['cap'])} im Jahr für {_CLASS_35A_DE[p['class']]}). {tail}")
    each = "; ".join(
        f"{_CLASS_35A_DE[p['class']]} ca. {eur(p['credit'])} (20 % von "
        f"{eur(p['labour_gross'])}, höchstens {eur(p['cap'])} im Jahr)" for p in parts)
    return (f"Steuerermäßigung nach § 35a EStG: ca. {eur(credit['credit'])} — {each}. "
            f"Gerechnet aus den Arbeits- und Fahrtkosten inkl. USt. {tail}")


def note_35a() -> str:
    return ("Hinweis: Die ausgewiesenen Arbeits-, Maschinen- und Fahrtkosten "
            "(inkl. USt) sind nach § 35a EStG steuerlich begünstigt. Voraussetzung "
            "ist die Zahlung per Überweisung (keine Barzahlung).")
