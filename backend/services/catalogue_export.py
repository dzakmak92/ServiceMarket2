"""Gross price bands for VortexUnit's "Sofort-Preis" widget (E18, Wave D).

VortexUnit shows a private customer a price before anybody has quoted, and a
private customer reads prices inkl. USt. The catalogue is net throughout, so
this turns each job's market band into the band the customer pays, per
country, with the facts a buyer-facing number needs beside it: which VAT
rate, how old the evidence is, and how sure the catalogue is.

The decision record (VortexUnit STRATEGY.md §1, §5) is that the estimator
JSON stays the one source of prices and VortexUnit receives bands exported
from it, by a script, in CI — nobody ports the engine. So this is a pure
function of the shipped catalogue; `tools/catalogue/gross_export.py` writes
it to a file on demand. Nothing is stored in backend/data: the repo has no
export directory, and a second copy of the bands would be one more thing
that can drift from the catalogue.

- VAT: the country's standard rate from `services/tax_rules.py` (AT 20 %,
  DE 19 %). A DE job marked `vat_treatment_de = "pv_zero"` is 0 % (§ 12
  Abs. 3 UStG, presumed up to 30 kWp, `estimator.PV_ZERO_MAX_KWP`); the band
  says up to which size that holds.
- Confidence per country: the job's own, except that a country none of the
  job's sources is from is "low" (int-08: the DE bands were AT bands plus
  about 6.5 %; a DE figure without a DE source must not be sold as "high").
- as_of: the newest date the job's sources for that country state, or None.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from services import estimator, tax_rules

_DATE_PATTERNS = (
    (re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(20\d\d)\b"),
     lambda m: f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"),
    (re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b"), lambda m: f"{m[1]}-{m[2]}-{m[3]}"),
    (re.compile(r"(?<![\d.])(\d{1,2})/(20\d\d)\b"), lambda m: f"{m[2]}-{int(m[1]):02d}"),
    (re.compile(r"\((?:[^)]*\b)?(20\d\d)\b"), lambda m: m[1]),
)
_CONF_ORDER = {"low": 0, "medium": 1, "high": 2}
# German sites whose address does not end in .de.
_DE_DOMAINS = ("clean-invoice.com", "www.clean-invoice.com", "gesetze-im-internet")
# German publishers the legacy source strings name without a .de address.
_DE_NAMES = re.compile(r"\b(meister-job|toom|ADAC|hausjournal|aroundhome|trustlocal|Brötje|BKI"
                       r"|Leipzig\w*|Verbraucherzentrale|check24|my-?hammer|profirechner"
                       r"|auftragsglueck|angebots-meister|alboush|42watt|bike-magazin|biallo"
                       r"|enbw)\b", re.I)


def _source_country(src: Any) -> Optional[str]:
    """AT, DE, AT+DE or None for one source, dict or legacy string."""
    if isinstance(src, dict):
        return src.get("country") or None
    text = str(src)
    head = text.split(" ", 1)[0].split("/", 1)[0].lower()
    if re.search(r"\b(AT\+DE|DE\+AT)\b", text):
        return "AT+DE"
    if (re.search(r"\bDE\b", text) or head.endswith(".de")
            or head.startswith(_DE_DOMAINS) or _DE_NAMES.search(text)):
        return "DE"
    if re.search(r"\bAT\b|Wien|Österreich", text) or head.endswith(".at"):
        return "AT"
    return None


def _source_as_of(src: Any) -> Optional[str]:
    if isinstance(src, dict):
        return src.get("as_of") or None
    found = []
    for rx, fmt in _DATE_PATTERNS:
        found += [fmt(m) for m in rx.finditer(str(src))]
    return max(found) if found else None


def country_evidence(job: dict, country: str) -> dict:
    """Whether any source of `job` is from `country`, and the newest date."""
    own = [s for s in job.get("sources") or []
           if country in (_source_country(s) or "")]
    dates = [d for d in (_source_as_of(s) for s in own) if d]
    return {"sourced": bool(own), "as_of": max(dates) if dates else None}


def _vat(job: dict, country: str) -> dict:
    if country == "DE" and job.get("vat_treatment_de") == "pv_zero":
        # The 30 kWp are the PV system's: the job's quantity only where that
        # is counted in kWp, never a battery's kWh.
        per_kwp = str(job["unit"]).lower() == "kwp"
        return {"rate": 0.0, "basis": "§ 12 Abs. 3 UStG",
                **({"up_to_qty": estimator.PV_ZERO_MAX_KWP, "unit": job["unit"]}
                   if per_kwp else {"system_up_to_kwp": estimator.PV_ZERO_MAX_KWP})}
    if country == "AT" and job.get("vat_treatment_at") == "bike_repair":
        return {"rate": tax_rules.vat_rate("reduced", "AT"), "basis": "§ 10 Abs. 2 Z 10 UStG"}
    return {"rate": tax_rules.vat_rate("standard", country), "basis": "standard"}


def gross(net: float, rate: float) -> float:
    return round(net * (1 + rate / 100.0), 2)


# Wave E P04 (buyer_vu-07, buyer_vu-15) ────────────────────────────────────
#
# What VortexUnit needs beside a band to sell the job without a pro on the
# phone: the lead form, what the job typically costs as a whole inkl. USt
# (the estimate at the size the app opens on, default answers, Mindesteinsatz
# included), the labour share of it (what § 35a counts), the region factors,
# the recurrence, the subsidies and what is in and out of the price in the
# buyer's words (notes with `buyer_de`). The figures are the estimator's own;
# nothing is re-derived.

_LABOUR_KINDS = {"labor", "travel"}


def _line_net(ln: dict) -> float:
    from services.estimate_merge import line_net
    return line_net(ln)


def typical(job: dict, country: str, application_date=None) -> Optional[dict]:
    """The job at default answers in `country`: total net and inkl. USt,
    labour share, scope notes in buyer words and subsidies. None where the
    job is not priced in that country."""
    from services import catalogue_ui, estimate_links
    try:
        r = estimator.estimate(job["key"], {}, country=country)
    except (LookupError, ValueError):
        return None
    vat = _vat(job, country)
    net = float(r["lines_net"])
    work = [ln for ln in r["lines"] if not ln.get("is_optional")]
    lab = sum(_line_net(ln) for ln in work if ln.get("kind") in _LABOUR_KINDS)
    base = sum(_line_net(ln) for ln in work)
    table = estimator.catalogue().get("notes") or {}
    keys = [*(job.get("note_keys") or []), *(n.get("key") for n in r.get("notes") or [])]
    scope, seen = [], set()
    for k in keys:
        n = table.get(k) or {}
        if k in seen or not n.get("buyer_de"):
            continue
        seen.add(k)
        scope.append({"note": k, "kind": n["buyer_kind"], "text_de": n["buyer_de"],
                      **({"target_job_key": n["target_job_key"]}
                         if n.get("target_job_key") else {})})
    return {
        "qty": r["qty"], "total_net": round(net, 2),
        "total_gross": gross(net, vat["rate"]),
        "labour_share": round(lab / base, 3) if base else None,
        "includes": [x for x in scope if x["kind"] == "inkl"],
        "excludes": [x for x in scope if x["kind"] != "inkl"],
        "subsidies": [{k: v for k, v in s.items() if k not in ("flow_de", "requirements_de")}
                      for s in estimator.subsidy(job["key"], estimate_links.gross_of(r),
                                                 country=country,
                                                 application_date=application_date)],
        "lead_form": catalogue_ui.lead_form(job, "de", country)
        if job.get("buyer_questions") else None,
    }


def gross_bands(*, include_hidden: bool = True, with_buyer: bool = True,
                application_date=None) -> dict:
    """Per job and country: the market band net and inkl. USt, the VAT rate,
    as_of and confidence. Hidden trades are included and flagged (`offered`),
    so an export never shrinks because a trade left the picker.

    Wave E P04 (buyer_vu-07): with `with_buyer`, each country also carries
    `typical` (see `typical`: total inkl. USt, labour share, includes /
    excludes, subsidies for `application_date`, the lead form) and
    `region_factors`, and the job its `recurrence`."""
    cat = estimator.catalogue()
    regions = (cat.get("region_factors") or {}).get("factors") or {}
    out = []
    for job in estimator.jobs(include_hidden=include_hidden):
        countries = {}
        for c in cat["countries"]:
            band = job["market_band_at"] if c == "AT" else job["market_band_de"]
            if not band:
                continue
            vat = _vat(job, c)
            ev = country_evidence(job, c)
            conf = job["confidence"]
            if not ev["sourced"] and _CONF_ORDER.get(conf, 0) > 0:
                conf = "low"
            # Wave D merge: the catalogue now carries the structured-source
            # verdicts itself (tools/catalogue/sources.py: band_source_country,
            # band_as_of, confidence_by_country), so the export reads those
            # rather than re-deriving them from source strings; the parsing
            # above remains for a catalogue written before them.
            if c in (job.get("band_source_country") or {}):
                ev = {"sourced": job["band_source_country"][c] == c,
                      "as_of": (job.get("band_as_of") or {}).get(c) or None}
                conf = estimator.confidence_for(job, c)
            countries[c] = {
                "band_net": [float(band[0]), float(band[1])],
                "band_gross": [gross(band[0], vat["rate"]), gross(band[1], vat["rate"])],
                "vat": vat,
                "as_of": ev["as_of"],
                "country_sourced": ev["sourced"],
                "confidence": conf,
            }
            if with_buyer:
                countries[c]["typical"] = typical(job, c, application_date)
                countries[c]["region_factors"] = {
                    k: v["factor"] for k, v in (regions.get(c) or {}).items()}
        out.append({
            "key": job["key"], "trade": job["trade"], "label_de": job["label_de"],
            "unit": job["unit"],
            # "per_unit": the band is per `unit`; "total": per job as a whole.
            "band_basis": job["band_basis"],
            "typical_size": job["typical_size"],
            "site_visit_required": job["site_visit_required"],
            # Wave E P14-data-service: a hidden job is not sold either, so it
            # is listed (the export never shrinks) but not offered.
            "offered": job["trade"] in estimator.OFFERED_TRADES and not job.get("hidden"),
            "countries": countries,
            **({"recurrence": job.get("recurrence") or None} if with_buyer else {}),
        })
    return {"catalogue_version": cat["version"], "vat_included": True,
            "jobs": out}
