"""The business's calendar as an ICS feed (RFC 5545), and its secret token.

One feed per business (calendar_feeds, migration 107). The address carries
a random token; only its SHA-256 is stored, so the address is shown once
when it is made and a lost one is replaced, not looked up. Regenerating
makes a new token (the old address stops at once); revoking removes it.

What the feed holds:
* every appointment of the business (jobs with a scheduled_start, the
  Wartung visits included) that has not ended more than 60 days ago and
  starts less than 400 days ahead, apart from cancelled and deleted ones;
  the job's own title and number as summary;
* customer names and addresses (the job's site address, else the
  customer's) only when the business switched `include_details` on.
  Without them a title that came from a website enquiry ("{job} – {name}",
  services/web_leads) loses the name, and a title that holds the
  customer's name or company in any other way is replaced by "Termin":
  only the job number stays to find it in the app;
* public holidays (services/holidays) as all-day events when it switched
  `include_holidays` on.

`build_ics` is pure and takes everything it prints as arguments.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Optional

from services import holidays as hol

PAST_DAYS = 60
AHEAD_DAYS = 400
PRODID = "-//ServiceMarket//Kalender//DE"
TENTATIVE = ("lead", "quoted")


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def looks_like_token(token: str) -> bool:
    return 30 <= len(token or "") <= 64 and all(c.isalnum() or c in "-_" for c in token)


# ── RFC 5545 text ──────────────────────────────────────────────────────

def escape_text(v: str) -> str:
    """TEXT value escaping (3.3.11): backslash, semicolon, comma, newline."""
    s = str(v or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
    # Other control characters are not allowed in a content line.
    return "".join(c for c in s if c >= " " or c == "\t")


def fold(line: str) -> str:
    """Fold a content line at 75 octets (3.1), never inside a UTF-8 character."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        limit = 75 if not out else 74          # continuation lines start with a space
        if size + n > limit:
            out.append(cur)
            cur, size = ch, n
        else:
            cur += ch
            size += n
    out.append(cur)
    return "\r\n ".join(out)


def _utc(t: datetime) -> str:
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _address(*parts: Optional[str]) -> str:
    street, postal, city = (p or "" for p in parts)
    place = " ".join(x for x in (postal, city) if x)
    return ", ".join(x for x in (street, place) if x)


NEUTRAL_TITLE = "Termin"
_DASHES = (" – ", " - ", " — ")


def _names(job: dict) -> list[str]:
    """The customer's name and company as they could appear in a title."""
    out = []
    for k in ("customer_name", "customer_company"):
        v = " ".join(str(job.get(k) or "").split())
        if len(v) >= 2:
            out.append(v.casefold())
    return out


def public_title(job: dict) -> str:
    """The job's title as the feed may show it without customer details.

    A website enquiry is titled "{job label} – {customer name}"
    (services/web_leads._write): the name is cut off and the label kept.
    Any title that still holds the customer's name or company (typed by
    the pro, or an enquiry whose customer was renamed since) becomes the
    neutral "Termin"; so does every enquiry title that does not have the
    expected shape, because its tail may be a name the customer record no
    longer carries."""
    title = " ".join(str(job.get("title") or "").split())
    if not title:
        return NEUTRAL_TITLE
    names = _names(job)
    if job.get("lead_captured_at"):
        for dash in _DASHES:
            head, sep, tail = title.rpartition(dash)
            if sep and head.strip():
                title = head.strip()
                break
        else:
            return NEUTRAL_TITLE
    low = title.casefold()
    if any(n in low for n in names):
        return NEUTRAL_TITLE
    return title


def event_lines(job: dict, *, include_details: bool, stamp: datetime) -> list[str]:
    start = job["scheduled_start"]
    end = job.get("scheduled_end") or (start + timedelta(hours=1))
    if end <= start:
        end = start + timedelta(hours=1)
    title = (job.get("title") or NEUTRAL_TITLE) if include_details else public_title(job)
    if job.get("recurring_contract_id"):
        title = f"Wartung: {title}"
    if job.get("job_number"):
        title = f"{title} ({job['job_number']})"
    lines = [
        "BEGIN:VEVENT",
        f"UID:job-{job['id']}@servicemarket",
        f"DTSTAMP:{_utc(stamp)}",
        f"DTSTART:{_utc(start)}",
        f"DTEND:{_utc(end)}",
        f"SUMMARY:{escape_text(title)}",
        f"STATUS:{'TENTATIVE' if str(job.get('status')) in TENTATIVE else 'CONFIRMED'}",
    ]
    if include_details:
        where = (_address(job.get("site_address"), job.get("site_postal_code"), job.get("site_city"))
                 or _address(job.get("customer_address"), job.get("customer_postal_code"),
                             job.get("customer_city")))
        if where:
            lines.append(f"LOCATION:{escape_text(where)}")
        who = job.get("customer_company") or job.get("customer_name")
        desc = [f"Kunde: {who}"] if who else []
        if who and job.get("customer_company") and job.get("customer_name") \
                and job["customer_name"] != job["customer_company"]:
            desc.append(f"Kontakt: {job['customer_name']}")
        if where:
            desc.append(f"Adresse: {where}")
        if desc:
            lines.append(f"DESCRIPTION:{escape_text(chr(10).join(desc))}")
    lines.append("END:VEVENT")
    return lines


def holiday_lines(h: hol.Holiday, *, stamp: datetime) -> list[str]:
    name = h.name if h.statutory else f"{h.name} (kein gesetzlicher Feiertag)"
    return [
        "BEGIN:VEVENT",
        f"UID:holiday-{h.day.strftime('%Y%m%d')}-{(h.region or 'national').lower()}@servicemarket",
        f"DTSTAMP:{_utc(stamp)}",
        f"DTSTART;VALUE=DATE:{h.day.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{(h.day + timedelta(days=1)).strftime('%Y%m%d')}",
        f"SUMMARY:{escape_text(name)}",
        "TRANSP:TRANSPARENT",
        "CATEGORIES:Feiertag",
        "END:VEVENT",
    ]


def build_ics(*, calendar_name: str, jobs: Iterable[dict], include_details: bool,
              holidays: Iterable[hol.Holiday] = (), stamp: Optional[datetime] = None) -> str:
    stamp = stamp or datetime.now(timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_text(calendar_name)}",
        "X-PUBLISHED-TTL:PT1H",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
    ]
    for j in jobs:
        lines.extend(event_lines(j, include_details=include_details, stamp=stamp))
    for h in holidays:
        lines.extend(holiday_lines(h, stamp=stamp))
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(ln) for ln in lines) + "\r\n"


def window(today: date) -> tuple[date, date]:
    return today - timedelta(days=PAST_DAYS), today + timedelta(days=AHEAD_DAYS)
