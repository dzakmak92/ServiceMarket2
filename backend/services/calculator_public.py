"""Anfragen-Rechner: the pure logic behind the public website widget.

No database and no request objects here, so every rule can be tested on its
own (tests/test_calculator_routes.py):

* which questions a visitor is asked for a job, in a public-safe shape;
* reading the visitor's answers strictly (a value that is not one of the
  options is refused, never silently replaced by the default);
* the gross range shown to the visitor, from the estimator's own net range;
* the signed `estimate_ref` that records which range the visitor saw;
* origins as the settings page stores them and as browsers send them;
* the salted hash that stands in for the client address in the rate limit;
* the plain contact form (migration 095): which mode a widget is in, and
  reading a contact-only enquiry (no job, no price).

Nothing returned from here to the public carries a unit price, a rate key,
a margin or an id of the business: the visitor sees a job list, questions, a
rounded gross range and the names of the positions it includes.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import math
import re
import time
from datetime import date
from typing import Any, Optional
from urllib.parse import urlsplit

from services import answer_match, catalogue_i18n, catalogue_ui, estimator, trades

# ── Limits ─────────────────────────────────────────────────────────────
MAX_ORIGINS = 10
MAX_BODY_BYTES = 16 * 1024
NUMBER_MAX = 100_000
REF_TTL_S = 24 * 3600
# Above this gross figure the widget shows no range ("Preis nach
# Besichtigung"): a five-figure-plus amount from a few website answers is a
# typo or a project, not an estimate.
PRICE_CAP_GROSS = 50_000
SUBMISSION_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
PUBLIC_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{24}$")
LANGS = ("de", "en", "tr", "es")

CONSENT_VERSION = "rechner-consent-2026-12-v1"
VALIDITY = {
    "de": "Unverbindliche Schätzung – der genaue Preis folgt nach Besichtigung bzw. im Angebot.",
    "en": "Non-binding estimate – the exact price follows after a site visit or in the quote.",
}


def lang_of(lang: Optional[str]) -> str:
    return lang if lang in LANGS else "de"


def _de_or_en(table: dict, lang: str) -> str:
    return table["de"] if lang == "de" else table["en"]


def validity_note(lang: str) -> str:
    return _de_or_en(VALIDITY, lang)


def consent_text(business: str, lang: str) -> str:
    """What the visitor agrees to (R6): the Betrieb receives the data and
    ServiceMarket processes it on the Betrieb's behalf. The link to the
    privacy page is rendered by the widget from `privacy_url`."""
    name = business or ("dem Betrieb" if lang == "de" else "the business")
    if lang == "de":
        return (f"Ich bin einverstanden, dass {name} meine Angaben und Kontaktdaten erhält, "
                f"um meine Anfrage zu beantworten. ServiceMarket verarbeitet die Daten dabei "
                f"im Auftrag von {sentence_end(name)} Mehr dazu in der Datenschutzerklärung.")
    return (f"I agree that {name} receives my details and contact data to answer my "
            f"enquiry. ServiceMarket processes the data on behalf of {sentence_end(name)} "
            f"More in the privacy policy.")


def sentence_end(name: str) -> str:
    """A name closing a sentence: one full stop, also for "Strom e.U."."""
    return name if name.endswith(".") else name + "."


# ── Which jobs a calculator offers ─────────────────────────────────────
def offered_jobs(enabled: list[str], job_keys: list[str], country: str) -> list[dict]:
    """The catalogue jobs a calculator may show: of the business's CURRENT
    enabled trades only (a job filed under a trade that is not on offer at
    all is not shown either: the public widget is stricter than the app),
    for its country, and within the calculator's own selection when it has
    one. A key in the selection whose trade was switched off since is simply
    not offered."""
    allowed = set(enabled) & set(estimator.OFFERED_TRADES)
    chosen = set(job_keys or [])
    return [j for j in estimator.jobs(country=country)
            if j["trade"] in allowed and (not chosen or j["key"] in chosen)]


def job_offered(job_key: str, enabled: list[str], job_keys: list[str], country: str) -> Optional[dict]:
    """The catalogue job, if this calculator offers it right now; else None."""
    if not isinstance(job_key, str) or not job_key:
        return None
    for j in offered_jobs(enabled, job_keys, country):
        if j["key"] == job_key:
            return j
    return None


def selectable_jobs(enabled: list[str], country: str) -> list[dict]:
    """Every job the settings page may tick: the enabled trades' jobs."""
    return offered_jobs(enabled, [], country)


def job_label(job: dict, country: str, lang: str) -> str:
    return catalogue_i18n.translate(estimator.label_for(job, country), lang)


def public_job_row(job: dict, country: str, lang: str) -> dict:
    return {"key": job["key"], "label": job_label(job, country, lang), "trade": job["trade"],
            "group": catalogue_i18n.translate(job.get("group") or "", lang)}


# ── Questions ──────────────────────────────────────────────────────────
def _year_bounds() -> tuple[int, int]:
    return 1800, date.today().year + 2


def _opts(pairs) -> list[dict]:
    return [{"value": str(v), "label": str(lbl)} for v, lbl in pairs]


def questions(job: dict, country: str, lang: str) -> list[dict]:
    """The questions for one job, in the shape the widget renders.

    Each: key, label, type (number | choice | bool), unit, scope (customer |
    job), required, default, help, options [{value, label}], min, max, and
    the internal `_maps_to` (the estimator answer key, or None for a
    customer-only answer), which the routes strip before answering.

    Where the catalogue has a customer-worded lead form for the job
    (catalogue_ui.lead_form, the same one GET /api/estimate/catalogue
    exposes as `lead_forms`), that is asked; otherwise the job's own guided
    form (GET /api/estimate/jobs/{key}), translated and with its help line.
    """
    survey = estimator.survey(job["key"], country)
    form = survey.get("form") or []
    by_key = {q["key"]: q for q in form}
    qty_q = next((q for q in form if q.get("is_quantity")), None)
    qty_key = qty_q["key"] if qty_q else None
    lo_year, hi_year = _year_bounds()
    out: list[dict] = []

    def number_bounds(key: str, unit: str) -> tuple[Optional[float], Optional[float]]:
        if unit == "Jahr" or key in ("baujahr", "baujahr_gebaeude"):
            return lo_year, hi_year
        return 0, NUMBER_MAX

    def from_survey(q: dict) -> dict:
        d = catalogue_ui.decorate_question(q, lang)
        qtype = q.get("type")
        lo, hi = number_bounds(q["key"], q.get("unit") or "") if qtype == "number" else (None, None)
        return {"key": q["key"], "label": d.get("label") or q.get("label_de") or q["key"],
                "type": qtype, "unit": q.get("unit") or "", "scope": "job",
                "required": q["key"] == qty_key and _qty_matters(job),
                "default": q.get("default"), "help": d.get("help") or "",
                "options": _opts(d.get("options") or []) if qtype == "choice" else [],
                "min": lo, "max": hi, "_maps_to": q["key"]}

    if job.get("buyer_questions"):
        lead = catalogue_ui.lead_form(job, lang, country)
        for bq in lead["buyer_questions"]:
            maps_to = bq.get("maps_to") or bq["key"]
            feeds = None if maps_to.startswith("customer.") else maps_to
            base = by_key.get(feeds or "") or {}
            qtype = bq.get("type")
            lo, hi = number_bounds(bq["key"], bq.get("unit") or "") if qtype == "number" else (None, None)
            out.append({
                "key": bq["key"], "label": bq.get("label") or bq.get("label_de") or bq["key"],
                "type": qtype, "unit": bq.get("unit") or "",
                "scope": "customer" if bq.get("scope") == "customer" else "job",
                "required": bool(feeds) and feeds == qty_key and _qty_matters(job),
                "default": base.get("default") if feeds else None, "help": "",
                "options": ([{"value": str(o["value"]), "label": o.get("label") or o.get("label_de")}
                             for o in bq.get("options") or []] if qtype == "choice" else []),
                "min": lo, "max": hi, "_maps_to": feeds})
        asked = {q["_maps_to"] for q in out}
        # A lead form that leaves the quantity out on a job whose quantity
        # really varies would price the catalogue's typical size silently.
        if qty_q and qty_key not in asked and _qty_matters(job):
            out.append(from_survey(qty_q))
    else:
        out = [from_survey(q) for q in form]
    return out


def _qty_matters(job: dict) -> bool:
    """A job sold as one whole unit (typical size 1–1) needs no quantity."""
    ts = list(job.get("typical_size") or [])
    return ts != [1, 1]


def public_questions(qs: list[dict]) -> list[dict]:
    return [{k: v for k, v in q.items() if not k.startswith("_")} for q in qs]


def photo_hints(job: dict, lang: str) -> list[str]:
    return [catalogue_i18n.translate(p, lang) for p in job.get("photo_requests") or []]


# ── Answers ────────────────────────────────────────────────────────────
class AnswerError(ValueError):
    def __init__(self, code: str, field: str, message: str):
        super().__init__(message)
        self.code = code
        self.field = field


_TRUE = {"true", "ja", "yes", "1"}
_FALSE = {"false", "nein", "no", "0"}


def _number(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
    elif isinstance(v, str):
        # The app's one reading of a written number: "1.250" is 1250.
        return estimator.parse_number(v)
    else:
        return None
    return f if math.isfinite(f) else None


def read_answers(qs: list[dict], raw: Any) -> tuple[dict, dict, dict]:
    """(clean, for_estimator, customer) from the visitor's answers.

    `clean` is keyed by question key and is what the estimate_ref hash and
    the lead record use; `for_estimator` is keyed by the estimator's own
    answer keys; `customer` holds the answers about the customer. Unknown
    keys are dropped; a wrong type, a value outside the bounds or a choice
    that is not offered raises AnswerError (422): the estimator would
    otherwise quietly price its default instead.
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise AnswerError("invalid_answers", "answers", "Die Antworten sind nicht lesbar.")
    clean: dict = {}
    est: dict = {}
    cust: dict = {}
    for q in qs:
        key = q["key"]
        v = raw.get(key)
        if v is None or (isinstance(v, str) and not v.strip()):
            if q.get("required"):
                raise AnswerError("missing_answers", key, f"Bitte „{q['label']}“ angeben.")
            continue
        t = q.get("type")
        if t == "number":
            f = _number(v)
            lo, hi = q.get("min"), q.get("max")
            if f is None or (lo is not None and f < lo) or (hi is not None and f > hi) \
                    or (q.get("required") and f <= 0):
                raise AnswerError("invalid_answers", key, f"„{q['label']}“: bitte eine gültige Zahl angeben.")
            val: Any = int(f) if f.is_integer() else round(f, 3)
        elif t == "bool":
            if isinstance(v, bool):
                val = v
            elif isinstance(v, str) and v.strip().lower() in _TRUE | _FALSE:
                val = v.strip().lower() in _TRUE
            else:
                raise AnswerError("invalid_answers", key, f"„{q['label']}“: bitte Ja oder Nein wählen.")
        elif t == "choice":
            values = {o["value"] for o in q.get("options") or []}
            if not isinstance(v, (str, int, float)) or isinstance(v, bool) or str(v) not in values:
                raise AnswerError("invalid_answers", key, f"„{q['label']}“: bitte eine der Möglichkeiten wählen.")
            val = str(v)
        else:
            continue
        clean[key] = val
        if q.get("scope") == "customer":
            cust[key] = val
        if q.get("_maps_to"):
            est[q["_maps_to"]] = val
    return clean, est, cust


def readable_answers(qs: list[dict], clean: dict) -> list[dict]:
    """The answers in plain words (German questions as the Betrieb reads
    them): [{key, label, value, value_label, scope}]."""
    out = []
    for q in qs:
        if q["key"] not in clean:
            continue
        v = clean[q["key"]]
        if q["type"] == "choice":
            vl = next((o["label"] for o in q.get("options") or [] if o["value"] == v), str(v))
        elif q["type"] == "bool":
            vl = "Ja" if v else "Nein"
        else:
            unit = q.get("unit") or ""
            if unit == "Jahr" and isinstance(v, (int, float)):
                num = str(int(v))              # a year is not an amount: 1975, not 1.975
            else:
                num = (f"{v:,}".replace(",", "X").replace(".", ",").replace("X", ".")
                       if isinstance(v, (int, float)) else str(v))
            vl = f"{num} {unit}".strip() if unit and unit != "Jahr" else num
        out.append({"key": q["key"], "label": q["label"], "value": v, "value_label": vl,
                    "scope": q.get("scope") or "job"})
    return out


def answers_hash(clean: dict) -> str:
    raw = json.dumps(clean, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ── The range ──────────────────────────────────────────────────────────
# The estimator's own uncertainty is the range: `total_net` is [low, high]
# from the spread of hours (and of the hourly rate when the Betrieb has not
# set its own). Only where it has none for a job and these answers (low ==
# high, 9 of 552 job/rate combinations at the time of writing) is a band
# of ±15 % put around the single figure, so the visitor never reads a
# point price for work nobody has seen.
FALLBACK_BAND = 0.15


def gross_range(total_net, vat_rate_pct: float) -> Optional[tuple[int, int]]:
    """(low, high) gross, low rounded down and high rounded up to 10 €;
    None when there is no positive price."""
    try:
        lo, hi = float(total_net[0]), float(total_net[1])
    except (TypeError, ValueError, IndexError):
        return None
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= 0:
        return None
    lo, hi = min(lo, hi), max(lo, hi)
    if hi - lo < 1:
        mid = (lo + hi) / 2
        lo, hi = mid * (1 - FALLBACK_BAND), mid * (1 + FALLBACK_BAND)
    f = 1 + (float(vat_rate_pct or 0) / 100.0)
    low = int(math.floor(max(lo, 0) * f / 10.0) * 10)
    high = int(math.ceil(hi * f / 10.0) * 10)
    return low, max(high, low + 10)


def after_visit(job: dict, answers: Optional[dict]) -> bool:
    """Whether an answer makes this a job that is priced only after a visit
    (`no_public_price`: a marten, heat against bed bugs, a wasp nest behind a
    scaffold). The estimate then holds the visit alone, and as the price of
    the job that would mislead a visitor."""
    form = {q["key"]: q for q in job.get("guided_form") or []}
    return any(
        answer_match.by_answer(form[k].get("type"), {str(v): True for v in vals},
                               (answers or {}).get(k, form[k].get("default")))
        for k, vals in (job.get("no_public_price") or {}).items() if k in form)


def plausible(rng: Optional[tuple[int, int]]) -> bool:
    """Whether a gross range may be shown to a visitor: present, and its
    upper end within PRICE_CAP_GROSS."""
    return rng is not None and rng[1] <= PRICE_CAP_GROSS


def vat_note(vat: dict, lang: str) -> str:
    rate = float(vat.get("rate") or 0)
    shown = f"{rate:g}".replace(".", ",") if lang == "de" else f"{rate:g}"
    if vat.get("treatment") == "kleinunternehmer":
        return ("Kleinunternehmer: es wird keine Umsatzsteuer verrechnet."
                if lang == "de" else "Small business: no VAT is charged.")
    if vat.get("treatment") == "zero":
        return ("0 % USt (§ 12 Abs. 3 UStG)" if lang == "de"
                else "0% VAT (§ 12 (3) UStG)")
    return f"inkl. {shown} % USt" if lang == "de" else f"incl. {shown}% VAT"


def includes(lines: list[dict], limit: int = 12) -> list[str]:
    """What the price covers, as position names only (no quantities from
    the rate card, no prices, no rate keys)."""
    out: list[str] = []
    seen: set[str] = set()
    for ln in lines or []:
        if ln.get("is_optional") or ln.get("is_selected") is False:
            continue
        d = " ".join(str(ln.get("description") or "").split())
        # "X — Material" is the material of position X: one entry for both.
        base = re.split(r"\s+[—–-]\s+", d, maxsplit=1)[0].casefold()
        if d and base not in seen:
            seen.add(base)
            out.append(d[:160])
        if len(out) >= limit:
            break
    return out


# ── estimate_ref ───────────────────────────────────────────────────────
def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _ref_key(secret: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), b"rechner-estimate-ref-v1", hashlib.sha256).digest()


def sign_ref(secret: str, *, calculator_id: str, job_key: str, ahash: str,
             low: int, high: int, now: Optional[float] = None) -> str:
    """An opaque token binding calculator, job, answers and the range shown,
    valid for 24 h. Signed with a key derived from the server's JWT secret."""
    iat = int(now if now is not None else time.time())
    body = _b64(json.dumps({"v": 1, "c": str(calculator_id), "j": job_key, "h": ahash,
                            "lo": int(low), "hi": int(high), "iat": iat, "exp": iat + REF_TTL_S},
                           separators=(",", ":")).encode("utf-8"))
    sig = _b64(hmac.new(_ref_key(secret), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def read_ref(secret: str, token: Any, *, calculator_id: str, job_key: str, ahash: str,
             now: Optional[float] = None) -> Optional[dict]:
    """The range the visitor saw, if the token is genuine, unexpired and
    for exactly this calculator, job and answers; else None."""
    if not isinstance(token, str) or len(token) > 1000 or token.count(".") != 1:
        return None
    body, sig = token.split(".")
    try:
        want = hmac.new(_ref_key(secret), body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(want, _unb64(sig)):
            return None
        p = json.loads(_unb64(body))
    except Exception:  # noqa: BLE001 — any malformed token is simply not a ref
        return None
    t = now if now is not None else time.time()
    if (not isinstance(p, dict) or p.get("v") != 1 or p.get("c") != str(calculator_id)
            or p.get("j") != job_key or p.get("h") != ahash
            or not isinstance(p.get("exp"), int) or p["exp"] < t):
        return None
    return {"low_gross": p["lo"], "high_gross": p["hi"], "iat": p["iat"]}


# ── Client address ─────────────────────────────────────────────────────
def rate_subject(ip: Optional[str]) -> str:
    """What the rate limit counts for an address: an IPv4 address itself;
    for IPv6 its /64 network, because one connection usually holds a whole
    /64 and could otherwise take a fresh address for every request. An
    IPv4-mapped IPv6 address counts as the IPv4 address."""
    if not ip:
        return "unknown"
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "unknown"
    if addr.version == 6:
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


def ip_hash(secret: str, ip: Optional[str]) -> str:
    """Salted SHA-256 of the client address — of its /64 for IPv6 (HMAC with
    a key derived from the server secret). The address itself is never
    stored."""
    key = hmac.new(secret.encode("utf-8"), b"rechner-ip-v1", hashlib.sha256).digest()
    return hmac.new(key, rate_subject(ip).encode("utf-8"), hashlib.sha256).hexdigest()


def client_ip(headers, fallback: Optional[str]) -> Optional[str]:
    """The first X-Forwarded-For entry (Vercel sets it), validated."""
    fwd = (headers.get("x-forwarded-for") or "").split(",")[0].strip()
    cand = fwd or fallback
    if not cand:
        return None
    try:
        return str(ipaddress.ip_address(cand))
    except ValueError:
        return None


# ── Origins ────────────────────────────────────────────────────────────
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def normalise_origin(raw: Any) -> str:
    """`https://host[:port]` from what a Betrieb types (a domain, a URL with
    a path) or what a browser sends. An explicit http:// is kept; no scheme
    means https. Raises ValueError for anything that is not a host."""
    if not isinstance(raw, str):
        raise ValueError("not a string")
    s = raw.strip()
    if not s or len(s) > 300 or any(c.isspace() for c in s):
        raise ValueError("empty")
    if "://" not in s:
        s = "https://" + s
    u = urlsplit(s)
    if u.scheme.lower() not in ("http", "https") or u.username or u.password:
        raise ValueError("scheme")
    host = (u.hostname or "").rstrip(".")
    try:
        port = u.port
    except ValueError as exc:
        raise ValueError("port") from exc
    if not host:
        raise ValueError("host")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("host") from exc
    is_ip = False
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        pass
    if not is_ip:
        labels = host.split(".")
        if host != "localhost" and (len(labels) < 2 or not all(_LABEL.match(x) for x in labels)
                                    or labels[-1].isdigit()):
            raise ValueError("host")
    scheme = u.scheme.lower()
    if port and not ((scheme == "https" and port == 443) or (scheme == "http" and port == 80)):
        return f"{scheme}://{host}:{port}"
    return f"{scheme}://{host}"


def _is_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def with_www_twin(origins: list[str]) -> list[str]:
    """Each origin and its www / non-www twin (R5), de-duplicated, in order:
    any host name without "www." also gets "www." in front (meinbetrieb.co.at
    → www.meinbetrieb.co.at, shop.example.at → www.shop.example.at), a
    "www." host also gets the name without it. Not for addresses and not
    for localhost."""
    out: list[str] = []
    for o in origins:
        u = urlsplit(o)
        host = u.hostname or ""
        port = f":{u.port}" if u.port else ""
        twins = [o]
        if host and host != "localhost" and not host.endswith(".localhost") and not _is_address(host):
            if host.startswith("www."):
                if host.count(".") >= 2:            # "www.at" alone is not a www twin
                    twins.append(f"{u.scheme}://{host[4:]}{port}")
            else:
                twins.append(f"{u.scheme}://www.{host}{port}")
        for t in twins:
            if t not in out:
                out.append(t)
    return out


def request_origin(headers) -> Optional[str]:
    """The page origin of a request: the Origin header, or the Referer's
    origin when the browser sent none (a same-origin GET). None if neither
    is readable."""
    for raw in (headers.get("origin"), headers.get("referer")):
        if not raw or raw == "null":
            continue
        try:
            u = urlsplit(raw)
            if not u.scheme or not u.netloc:
                continue
            return normalise_origin(f"{u.scheme}://{u.netloc}")
        except ValueError:
            continue
    return None


def opaque_origin(headers) -> bool:
    """True when the browser says the page has no origin of its own
    (`Origin: null`): a sandboxed iframe, a srcdoc or data: frame, a file
    opened from disk. Such a page can never be allowed (allowing "null"
    would allow every sandboxed page on the web), and the Referer it may
    still send is not its origin, so it must not be used instead."""
    return (headers.get("origin") or "").strip().lower() == "null"


def app_origin(frontend_url: Optional[str]) -> Optional[str]:
    if not frontend_url:
        return None
    try:
        return normalise_origin(frontend_url)
    except ValueError:
        return None


# ── Contact fields of an enquiry ───────────────────────────────────────
_EMAIL = re.compile(r"^[^@\s<>\"',;]+@[^@\s<>\"',;]+\.[^@\s<>\"',;]{2,}$")
_PHONE = re.compile(r"^[0-9+()\-/. ]{5,40}$")
CONTACT_LIMITS = {"name": 120, "email": 200, "phone": 40, "street": 200, "zip": 12,
                  "city": 100, "message": 3000}


def is_email(v: str) -> bool:
    return bool(v) and len(v) <= CONTACT_LIMITS["email"] and bool(_EMAIL.match(v))


def is_phone(v: str) -> bool:
    return (bool(v) and len(v) <= CONTACT_LIMITS["phone"] and bool(_PHONE.match(v))
            and sum(c.isdigit() for c in v) >= 5)


# Control characters other than tab and line breaks (Postgres refuses NUL in
# text), and lone surrogates (not valid UTF-8): refused as a bad field, never
# a 500.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def is_clean_text(v: str) -> bool:
    if _CONTROL.search(v):
        return False
    try:
        v.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def read_contact(body: dict) -> dict:
    """The contact fields, trimmed and checked. Raises AnswerError with the
    field at fault: contact_required, invalid_contact or consent_required."""
    out: dict = {}
    for k, limit in CONTACT_LIMITS.items():
        v = body.get(k)
        if v is None:
            continue
        if not isinstance(v, str) or not is_clean_text(v):
            raise AnswerError("invalid_contact", k, "Bitte die Kontaktangaben prüfen.")
        v = v.strip() if k == "message" else " ".join(v.split())
        if len(v) > limit:
            raise AnswerError("invalid_contact", k, "Eine Angabe ist zu lang.")
        if v:
            out[k] = v
    if not out.get("name"):
        raise AnswerError("contact_required", "name", "Bitte Ihren Namen angeben.")
    if not (out.get("email") or out.get("phone")):
        raise AnswerError("contact_required", "contact",
                          "Bitte eine E-Mail-Adresse oder Telefonnummer angeben.")
    if out.get("email"):
        if not _EMAIL.match(out["email"]):
            raise AnswerError("invalid_contact", "email", "Die E-Mail-Adresse ist nicht gültig.")
        out["email"] = out["email"].lower()
    if out.get("phone") and (not _PHONE.match(out["phone"])
                             or sum(c.isdigit() for c in out["phone"]) < 5):
        raise AnswerError("invalid_contact", "phone", "Die Telefonnummer ist nicht gültig.")
    if body.get("consent") is not True:
        raise AnswerError("consent_required", "consent",
                          "Bitte der Verarbeitung Ihrer Angaben zustimmen.")
    return out


# ── Contact-only enquiry (migration 095) ──────────────────────────────
# What the widget shows: the calculator, a plain contact form, or both. An
# unknown or missing value is read as the calculator. The repository selects
# the `mode` column, so migration 095 must be applied before this code runs.
MODES = ("calculator", "contact", "both")
CONTACT_MESSAGE_MAX = 2000
CONTACT_FIELDS = ("name", "email", "phone", "zip", "message")
CONTACT_LABEL_DE = "Kontaktanfrage"
_ZIP = re.compile(r"^[0-9A-Za-z][0-9A-Za-z -]{2,11}$")


def mode_of(calc: Optional[dict]) -> str:
    m = (calc or {}).get("mode")
    return m if m in MODES else "calculator"


def offers_calculator(mode: str) -> bool:
    return mode in ("calculator", "both")


def offers_contact(mode: str) -> bool:
    return mode in ("contact", "both")


def read_contact_message(body: dict) -> dict:
    """The fields of the plain contact form, trimmed and checked: name,
    e-mail and/or phone, message (required, at most CONTACT_MESSAGE_MAX
    characters), postcode (optional), consent. Anything else the body
    carries (street, answers, a job key) is ignored. Raises AnswerError like
    read_contact: contact_required, invalid_contact, message_required or
    consent_required, with the field at fault."""
    msg = body.get("message")
    if msg is not None and (not isinstance(msg, str) or not is_clean_text(msg)):
        raise AnswerError("invalid_contact", "message", "Bitte die Nachricht prüfen.")
    if isinstance(msg, str) and len(msg.strip()) > CONTACT_MESSAGE_MAX:
        raise AnswerError("invalid_contact", "message",
                          f"Die Nachricht ist zu lang (höchstens {CONTACT_MESSAGE_MAX} Zeichen).")
    out = read_contact({k: body.get(k) for k in CONTACT_FIELDS} | {"consent": body.get("consent")})
    if not out.get("message"):
        raise AnswerError("message_required", "message", "Bitte schreiben Sie kurz, worum es geht.")
    if out.get("zip") and not _ZIP.match(out["zip"]):
        raise AnswerError("invalid_contact", "zip", "Die Postleitzahl ist nicht gültig.")
    return out


def contact_title(name: str) -> str:
    """The job title of a contact enquiry: "Kontaktanfrage – Anna Muster"."""
    return f"{CONTACT_LABEL_DE} – {name}"[:200]


def customer_type(customer_answers: dict) -> str:
    """private / business from the "Für wen ist der Auftrag?" answer."""
    info = catalogue_ui.customer_from_answers(customer_answers or {})
    return info.get("type") if info.get("type") in ("private", "business") else "private"


def trade_label(trade: str, lang: str) -> str:
    return catalogue_i18n.translate(trades.LABELS.get(trade, trade), lang)
