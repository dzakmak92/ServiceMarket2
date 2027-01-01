"""Wave E P04: what an estimate links to, added at the edge of the API.

`estimator.estimate` prices; this says what goes with the price, and never
changes it:

  · `tax_35a_class` (buyer_vu-04): which § 35a cap the job's labour falls
    under in Germany (haushaltsnah 4,000 EUR, handwerker 1,200 EUR, none).
  · `cross_sell` (market_at-11): "Passt dazu" — other jobs a pro offers on
    the same visit, with the reason, in `lang`.
  · `target_job_key` on each note that names the job offering what the note
    leaves out ("wird gesondert angeboten").
  · `subsidies` (heizung-06): programmes for this job in this country with
    an indicative range for the estimate's gross price, for the expected
    application date. Beside the total, never in it.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from services import catalogue_i18n, estimator, tax_rules


def tax_class(job: Optional[dict], answers: Optional[dict] = None) -> str:
    """The job's § 35a class; "handwerker" when the catalogue names none
    (the lower cap, which can only understate). Where an answer decides it
    (`tax_35a_by_answer`: a lightning conductor on a new house, the check of a
    business), the given answer's class wins."""
    for q, table in ((job or {}).get("tax_35a_by_answer") or {}).items():
        given = (answers or {}).get(q)
        if given is not None and str(given) in table:
            return table[str(given)]
    return (job or {}).get("tax_35a_class") or "handwerker"


def _offered(job: Optional[dict]) -> bool:
    """A job the picker offers: an offered trade, not hidden. A note may name
    the Gerüst or the Rauchfangkehrer; the link shows once that trade is on
    offer."""
    return bool(job) and job["trade"] in estimator.OFFERED_TRADES and not job.get("hidden")


def cross_sell(job: dict, country: str, lang: str = "de") -> list[dict]:
    t = catalogue_i18n.translate
    out = []
    for row in job.get("cross_sell") or []:
        other = estimator.get_job(row["job_key"])
        if not _offered(other):
            continue
        # Wave E P13-data-garten: a job priced for one country only (the
        # Austrian tree planting, the German pavement cleaning) is not
        # offered in the other, so it is not suggested there either.
        if not estimator.priced_in(other, country):
            continue
        label = estimator.label_for(other, country)
        out.append({"job_key": row["job_key"], "label_de": label, "label": t(label, lang),
                    "reason_de": row["reason_de"], "reason": t(row["reason_de"], lang),
                    "answers_preset": dict(row.get("answers_preset") or {})})
    return out


def note_targets(notes: list[dict], country: str, lang: str = "de") -> list[dict]:
    """The notes with the job that offers what they exclude, where there is
    one (catalogue `notes[*].target_job_key`)."""
    table = estimator.catalogue().get("notes") or {}
    out = []
    for n in notes or []:
        target = (table.get(n.get("key")) or {}).get("target_job_key")
        job = estimator.get_job(target) if target else None
        if _offered(job):
            label = estimator.label_for(job, country)
            n = {**n, "target_job_key": target, "target_label_de": label,
                 "target_label": catalogue_i18n.translate(label, lang)}
        out.append(n)
    return out


def gross_of(result: dict) -> float:
    """The estimate's printed net with the VAT the job carries in its
    country (0 % for a German PV system up to 30 kWp, 10 % for an Austrian
    bicycle repair). Where the caller resolved the business's own VAT
    (`result["vat"]`), that rate stands: a Kleinunternehmer's customer pays
    the net, so a subsidy counts the net."""
    own = (result.get("vat") or {}).get("rate")
    if own is not None:
        return round(float(result.get("lines_net") or 0) * (1 + float(own) / 100.0), 2)
    country = result.get("country") or "AT"
    special = result.get("vat_treatment")
    rate = (0.0 if special == "zero" else
            tax_rules.vat_rate("reduced" if special == "reduced" else "standard", country))
    return round(float(result.get("lines_net") or 0) * (1 + rate / 100.0), 2)


def decorate(result: dict, *, lang: str = "de", application_date: Optional[date] = None,
             applicant: Optional[dict] = None) -> dict:
    """A copy of `result` with the links above."""
    job = estimator.get_job((result.get("job") or {}).get("key") or "")
    if not job:
        return result
    country = result.get("country") or "AT"
    out = dict(result)
    out["tax_35a_class"] = tax_class(job, result.get("answers_echo"))
    out["cross_sell"] = cross_sell(job, country, lang)
    out["notes"] = note_targets(result.get("notes") or [], country, lang)
    out["subsidies"] = [
        {**s, "label": catalogue_i18n.translate(s["label_de"], lang)}
        for s in estimator.subsidy(job["key"], gross_of(result), country=country,
                                   application_date=application_date,
                                   applicant=applicant,
                                   answers=result.get("answers_echo"))]
    return out
