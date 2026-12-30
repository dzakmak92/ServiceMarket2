"""Kampagnen: the rules, without the database.

A campaign is a list of steps (day offset, channel, template) sent to a list
of businesses from the Prospector. Every step is decided per business, every
time, by `decide()`:

  · the owner's switch for campaign e-mail (campaign settings, off by
    default): with it off, no e-mail step goes out at all;
  · the business's contact rules (routes/prospector_routes.channels): a
    letter or postcard is allowed until the business objects; an e-mail only
    with recorded consent, only to the address that consent was given for,
    and only once the business confirmed it through the link sent to that
    address (double opt-in, migration 105); a call only with recorded consent, in Austria and in Germany alike,
    unless the owner switched on presumed consent for German businesses
    (then with care, and each such call is logged with its reason);
  · whether the business has what the channel needs (postal address, phone,
    e-mail) and, for printed steps, a preview page the letter points to;
  · for printed steps, whether a letter to this business came back: then no
    letter or postcard goes out, in any campaign, until the address is
    corrected (migration 102);
  · the step's audience (everyone, no visit yet, no answer yet);
  · whether the campaign already ended for this business (an outcome it
    ends on, removed, objected).

Routes do the SQL; everything here is a pure function so the rules can be
tested on their own (tests/test_campaigns.py).
"""
from __future__ import annotations

import re
import secrets
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

from services import local_time

CHANNELS = ("letter", "postcard", "email", "call")
PRINTED = ("letter", "postcard")
# Outcomes a campaign can end on (per business); 'objected' always ends it.
END_OPTIONS = ("termin", "customer", "no_interest")
ALWAYS_ENDED = ("removed", "ended")
STATES = ("active", "callback", "termin", "customer", "no_interest", "unreachable", "removed", "ended")
VARIABLES = ("anrede", "firma", "ort", "gewerk", "demo_url", "gueltig_bis",
             "preis_website", "preis_solo_plus", "absender")
VARIABLE_HELP = {
    "anrede": "„Guten Tag <Inhaber>“, ohne Inhaber „Sehr geehrte Damen und Herren“",
    "firma": "Pflicht – Name des Betriebs",
    "ort": "Pflicht – Ort des Betriebs",
    "gewerk": "Gewerk aus dem Prospector",
    "demo_url": "Pflicht – Link zur Vorschau-Seite mit Rückruf-Formular",
    "gueltig_bis": "Datum, bis zu dem die Vorschau online ist",
    "preis_website": "aus Mein Katalog (Website)",
    "preis_solo_plus": "aus Mein Katalog (Solo Plus)",
    "absender": "Absender aus den Kampagnen-Einstellungen",
}
_VAR_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
# 10 characters of an alphabet without look-alikes: about 50 bits, typed
# from a letter without confusing 0/O or 1/l.
_CODE_ALPHABET = "23456789abcdefghjkmnpqrstuvwxyz"


def new_code(n: int = 10) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(n))


def valid_code(code: str) -> bool:
    return bool(code) and len(code) <= 20 and all(c in _CODE_ALPHABET for c in code)


# ── Dates ──────────────────────────────────────────────────────────────

def local_day(ts: Optional[datetime], country: Optional[str] = "AT") -> Optional[date]:
    if ts is None:
        return None
    return ts.astimezone(local_time.zone(country)).date()


def step_day(start_at: Optional[datetime], day_offset: int, country: Optional[str] = "AT") -> Optional[date]:
    start = local_day(start_at, country)
    return start + timedelta(days=int(day_offset)) if start else None


def campaign_day(start_at: Optional[datetime], today: date, country: Optional[str] = "AT") -> Optional[int]:
    """Day of the campaign (0 on the start day), None before the start."""
    start = local_day(start_at, country)
    if not start or today < start:
        return None
    return (today - start).days


def display_status(status: str, start_at: Optional[datetime], now: datetime) -> str:
    """The list shows a started campaign whose start lies ahead as planned."""
    if status == "running" and start_at and start_at > now:
        return "scheduled"
    return status


# ── Contact rules per step ─────────────────────────────────────────────

def has_postal(p: dict) -> bool:
    return bool((p.get("street") or p.get("address")) and p.get("postal_code") and p.get("city"))


def ended_for(rec: dict, end_on: Iterable[str]) -> Optional[str]:
    """Why the campaign is over for this business, or None."""
    st = rec.get("state")
    if st in ALWAYS_ENDED:
        return st
    if st in set(end_on or ()):
        return st
    return None


def consent_address(prospect: dict) -> Optional[str]:
    """The address an e-mail consent was given for (confirmed or not)."""
    if not prospect.get("consent_email_at"):
        return None
    return (str(prospect.get("email_consent_address") or "").strip()) or None


def email_to(prospect: dict) -> Optional[str]:
    """The one address campaign e-mail may go to: the address the business
    gave its consent for, and only once the business confirmed that consent
    with the link that went to that address (double opt-in, migration 105).
    Another stored address (found on its website, typed in later) never gets
    campaign e-mail, and neither does a consent that is not confirmed."""
    if not prospect.get("email_optin_confirmed_at"):
        return None
    return consent_address(prospect)


def decide(*, step: dict, rec: dict, prospect: dict, rules: dict, end_on: Iterable[str],
           today: date, start_at: Optional[datetime], done_steps: Iterable[int],
           has_demo: bool, country: Optional[str] = "AT", email_enabled: bool = False) -> dict:
    """What happens with this step for this business.

    Returns {"state": ..., "reason": ...} with state one of
      done     – already printed / sent / called for this step
      blocked  – the business objected: never
      ended    – the campaign is over for this business
      skip     – this step does not apply (rule, missing data, audience)
      wait     – applies, but cannot go yet (no preview page for a letter)
      later    – the step's day has not come yet (or the campaign has not started)
      due      – goes now
    `reason` is a stable code the app words in German or English. A due call
    that rests on presumed consent (German business, owner's setting on)
    carries `basis: "presumed"`: it must be logged with its reason.

    `email_enabled` is the owner's switch for campaign e-mail; off (the
    default) every e-mail step is skipped with reason `email_off`."""
    n = step["n"]
    if n in set(done_steps):
        return {"state": "done", "reason": "done"}
    if prospect.get("do_not_contact") or prospect.get("status") == "do_not_contact":
        return {"state": "blocked", "reason": "objected"}
    why = ended_for(rec, end_on)
    if why:
        return {"state": "ended", "reason": why}
    if not step.get("enabled", True):
        return {"state": "skip", "reason": "step_off"}
    ch = step["channel"]
    if ch in PRINTED:
        if not rules["letter"]["allowed"]:
            return {"state": "blocked", "reason": rules["letter"]["code"]}
        if not has_postal(prospect):
            return {"state": "skip", "reason": "no_address"}
        # A letter came back (migration 102): no more post to this address,
        # in any campaign, until it is corrected in the Prospector.
        if prospect.get("letter_returned_at"):
            return {"state": "skip", "reason": "letter_returned"}
    elif ch == "email":
        if not email_enabled:
            return {"state": "skip", "reason": "email_off"}
        if not rules["email"]["allowed"]:
            return {"state": "skip", "reason": rules["email"]["code"]}
        if not consent_address(prospect):
            return {"state": "skip", "reason": "no_consent_address"}
        if not email_to(prospect):
            return {"state": "skip", "reason": "optin_pending"}
    elif ch == "call":
        # A business that asked for a call-back gets the call whatever the
        # cold-call rule says: it asked.
        asked = rec.get("state") == "callback"
        if not asked and not rules["phone"]["allowed"]:
            return {"state": "skip", "reason": rules["phone"]["code"]}
        if not prospect.get("phone"):
            return {"state": "skip", "reason": "no_phone"}
    aud = step.get("audience") or "all"
    if aud == "no_visit" and (rec.get("visits") or 0) > 0:
        return {"state": "skip", "reason": "visited"}
    if aud == "no_reply" and (rec.get("replied_at") or rec.get("callback_at") or rec.get("state") != "active"):
        return {"state": "skip", "reason": "answered"}
    day = step_day(start_at, step.get("day_offset") or 0, country)
    if day is None or today < day:
        return {"state": "later", "reason": "not_yet", "day": day}
    if ch in PRINTED and not has_demo:
        return {"state": "wait", "reason": "no_demo"}
    if ch == "call" and rec.get("state") != "callback" and rules["phone"].get("presumed"):
        return {"state": "due", "reason": "due", "basis": "presumed"}
    return {"state": "due", "reason": "due"}


def readiness(prospect: dict, rules: dict, has_demo: bool) -> dict:
    """Draft check for one business: blocked, or ready with hints."""
    if not rules["letter"]["allowed"]:
        return {"state": "blocked", "hints": ["objected"]}
    hints = []
    if not has_postal(prospect):
        hints.append("no_address")
    elif prospect.get("letter_returned_at"):
        hints.append("letter_returned")
    if not has_demo:
        hints.append("no_demo")
    if not prospect.get("owner_name"):
        hints.append("no_owner")
    return {"state": "hint" if hints else "ready", "hints": hints}


# ── Texts ──────────────────────────────────────────────────────────────

def salutation(owner_name: Optional[str]) -> str:
    n = (owner_name or "").strip()
    return f"Guten Tag {n}" if n else "Sehr geehrte Damen und Herren"


def eur(v: Any) -> str:
    if v is None:
        return "–"
    f = float(v)
    return f"{f:.0f}" if f.is_integer() else f"{f:.2f}".replace(".", ",")


def sender_line(settings: dict) -> str:
    parts = [settings.get("sender_name"), settings.get("sender_company")]
    return "\n".join(p for p in parts if p)


def variables(*, prospect: dict, rec: dict, settings: dict, prices: dict, site: str,
              demo_until: Optional[date], trade_label: Optional[str]) -> dict:
    return {
        "anrede": salutation(prospect.get("owner_name")),
        "firma": prospect.get("name") or "",
        "ort": prospect.get("city") or "",
        "gewerk": trade_label or "",
        "demo_url": preview_url(site, rec["code"]),
        "gueltig_bis": demo_until.strftime("%d.%m.%Y") if demo_until else "",
        "preis_website": eur(prices.get("website")),
        "preis_solo_plus": eur(prices.get("solo_plus")),
        "absender": sender_line(settings),
    }


def render(text: Optional[str], values: dict) -> str:
    """Fill {{variables}}. An unknown name stays visible as it was written,
    so a typo shows in the preview instead of vanishing from the letter."""
    if not text:
        return ""
    return _VAR_RE.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), text)


def missing(text: Optional[str], values: dict) -> list[str]:
    """Variables used in the text that are unknown or empty for this business."""
    out = []
    for name in _VAR_RE.findall(text or ""):
        if name not in values or values[name] in ("", None, "–"):
            if name not in out:
                out.append(name)
    return out


def used_variables(*texts: Optional[str]) -> list[str]:
    out: list[str] = []
    for t in texts:
        for name in _VAR_RE.findall(t or ""):
            if name not in out:
                out.append(name)
    return out


def preview_url(site: str, code: str) -> str:
    return f"{site.rstrip('/')}/v/{code}"


def objection_url(site: str, code: str) -> str:
    return f"{site.rstrip('/')}/v/{code}/stop"


def invite_mail(*, name: str, owner_name: Optional[str], url: str, until: date, settings: dict,
                footer: Optional[str] = None) -> dict:
    """The e-mail that carries an invite link (Einladung senden). Plain text,
    no price: what the business signs up for is on the page it opens."""
    lines = [
        f"{salutation(owner_name)},",
        "",
        f"hier finden Sie Ihren persönlichen Link zur Registrierung von {name} bei ServiceMarket:",
        url,
        "",
        "Die Angaben, die wir zu Ihrem Betrieb haben, sind im Formular vorausgefüllt. "
        "Bitte prüfen Sie jedes Feld und ändern Sie, was nicht stimmt.",
        f"Der Link gilt bis {until:%d.%m.%Y} und kann einmal verwendet werden.",
        "",
        "Mit freundlichen Grüßen",
        sender_line(settings) or "ServiceMarket",
    ]
    if footer:
        lines += ["", "--", footer]
    return {"subject": f"Ihr Zugang zu ServiceMarket – {name}", "text": "\n".join(lines)}


def privacy_note(block: Optional[str], site: str, code: str) -> str:
    """The Art. 14 / Art. 21 note every letter, postcard and e-mail carries."""
    base = block or (
        "Woher wir Ihre Daten haben: öffentlich zugängliche Angaben (Unternehmensverzeichnisse, "
        "Google-Unternehmensprofil, Ihre Website). Zweck: einmalige Vorstellung unseres Angebots. "
        "Rechtsgrundlage: berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO). Sie können jederzeit "
        "widersprechen (Art. 21 DSGVO) – unter {{widerspruch_url}} oder per Brief; wir löschen Ihre "
        "Daten dann und kontaktieren Sie nicht mehr.")
    return render(base, {"widerspruch_url": objection_url(site, code)})


# ── Numbers ────────────────────────────────────────────────────────────

def funnel(recipients: Iterable[dict], contacted_ids: set) -> dict:
    """Each business counted once, from what is stored. A removed business
    is not counted. One that visited or answered counts as reached even if
    nobody confirmed its letter as sent: it plainly got it."""
    rs = [r for r in recipients if r.get("state") != "removed"]
    contacted = [r for r in rs if r["id"] in contacted_ids or (r.get("visits") or 0) > 0
                 or r.get("replied_at") or r.get("callback_at")]
    return {
        "recipients": len(rs),
        "contacted": len(contacted),
        "visited": sum(1 for r in contacted if (r.get("visits") or 0) > 0),
        "answered": sum(1 for r in contacted if r.get("replied_at") or r.get("callback_at")),
        "termin": sum(1 for r in contacted if r.get("termin_at") or r.get("state") in ("termin",)),
        "customer": sum(1 for r in contacted if r.get("state") == "customer"),
        "no_interest": sum(1 for r in contacted if r.get("state") == "no_interest"),
        "unreachable": sum(1 for r in contacted if r.get("state") == "unreachable"),
        "callbacks_open": sum(1 for r in rs if r.get("state") == "callback"),
    }


def pct(a: int, b: int) -> Optional[float]:
    return round(100.0 * a / b, 1) if b else None
