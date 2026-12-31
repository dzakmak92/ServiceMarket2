"""Outreach hardening: the rules, without the database (migration 105).

  · Double opt-in. An e-mail consent (the call-back form of the preview
    page, or recorded by the owner in the Prospector) counts for campaign
    e-mail only once the business clicked the link that went to exactly the
    consented address. The token is 32 random bytes, only its SHA-256 is
    stored, it is single use and expires after OPTIN_TTL.
  · The campaign sender. Campaign mail (the steps, the opt-in mail, the
    invite from a campaign file) goes out from CAMPAIGN_MAIL_FROM, its own
    sending subdomain. Unset: campaign e-mail cannot be switched on, and
    nothing falls back to the platform's sender.
  · Periods the owner has not decided yet are environment variables that are
    off when unset (DEPLOY.md, "Owner decisions pending"):
      OBJECTION_GRACE_DAYS     unset: a business that objects through its
                               campaign link is erased at once, as before;
                               set: blocked at once, erased after N days.
      PROSPECT_RETENTION_DAYS  unset: the retention job deletes nothing;
                               set: prospects who never answered and gave no
                               consent are deleted N days after the last
                               contact.
    No default period is invented for either.
  · Bulk preview builds: what queueing would cost, only from figures the
    code already has (the per-build budget, the monthly budget, the cost of
    builds that finished). Without them, counts only.

Routes do the SQL (routes/outreach_routes.py, routes/campaign_routes.py);
tests/test_outreach.py tests these functions on their own.
"""
from __future__ import annotations

import hashlib
import os
import secrets
from datetime import date, timedelta
from typing import Iterable, Optional

from services import mailer

# How long a confirmation link works. Not a legal period: a link in a mail
# that was not clicked in two days is asked for again (the same lifetime as
# the account e-mail confirmation, services/email_verification.TOKEN_TTL).
OPTIN_TTL = timedelta(hours=48)
# A second confirmation mail to the same address for the same pending
# consent: not within this window (a reload of the form, a second click).
OPTIN_RESEND_MINUTES = 10

# The words next to the e-mail tick of the call-back form, by version. The
# version shown is stored with every consent. v1 is what the form showed
# before migration 105 (an old page still open in a browser sends no
# version); the current version names the confirmation mail.
CONSENT_WORDING = {
    "v1": "Sie dürfen mir dazu E-Mails schicken.",
    "v2": ("Sie dürfen mir zu diesem Angebot E-Mails schicken. Ich bekomme dazu eine E-Mail mit einem "
           "Bestätigungslink; erst mit meinem Klick darauf gilt diese Einwilligung. "
           "Ich kann sie jederzeit widerrufen."),
}
CURRENT_WORDING = "v2"
# A consent the owner records in the Prospector (by phone, in person): the
# words the business heard are not known here, so none is stored; the
# confirmation mail states what it confirms (OPTIN_MAIL_VERSION).
OWNER_WORDING = "owner_record"
# A consent recorded before migration 105 whose way in the log does not
# show: neither the form's words nor the owner's record are claimed for it.
LEGACY_WORDING = "legacy"
OPTIN_MAIL_VERSION = "optin-mail-v1"


def wording(version: Optional[str]) -> tuple[str, Optional[str]]:
    """(version, text) to store for a consent given on the form. A page that
    sent no version (or an unknown one) is recorded as such, never as the
    current text it may not have shown."""
    v = (version or "").strip()
    if not v:
        return "v1", CONSENT_WORDING["v1"]
    if v in CONSENT_WORDING:
        return v, CONSENT_WORDING[v]
    return f"unknown:{v[:20]}", None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def valid_token(token: str) -> bool:
    return bool(token) and 20 <= len(token) <= 100 and all(
        c.isalnum() or c in "-_" for c in token)


def optin_url(site: str, token: str) -> str:
    return f"{site.rstrip('/')}/einwilligung/{token}"


def optin_mail(*, business: str, address: str, url: str, until_text: str, settings: dict,
               objection_url: Optional[str] = None) -> dict:
    """The confirmation mail. Plain text, no offer and no price: it only asks
    whether the consent given for this address is meant."""
    sender = "\n".join(x for x in (settings.get("sender_name"), settings.get("sender_company")) if x) \
        or "ServiceMarket"
    lines = [
        "Guten Tag,",
        "",
        f"für {business} wurde die Einwilligung gegeben, dass wir an diese Adresse ({address}) "
        "E-Mails zu unserem Angebot (Website und Büro-Software für Ihren Betrieb) schicken dürfen.",
        "",
        "Bitte bestätigen Sie das mit einem Klick:",
        url,
        "",
        f"Der Link gilt bis {until_text} und kann einmal verwendet werden. Ohne Ihre Bestätigung "
        "schicken wir an diese Adresse keine solchen E-Mails. Wenn Sie das nicht angefordert haben, "
        "müssen Sie nichts tun.",
    ]
    if objection_url:
        lines += ["", f"Sie möchten gar nicht mehr kontaktiert werden? {objection_url}"]
    lines += ["", "Mit freundlichen Grüßen", sender]
    return {"subject": f"Bitte bestätigen: E-Mails an {business}", "text": "\n".join(lines)}


# ── The campaign sender ────────────────────────────────────────────────

NO_SENDER_REASON = ("Kampagnen-E-Mails brauchen eine eigene Absenderadresse auf einer eigenen Subdomain "
                    "(Umgebungsvariable CAMPAIGN_MAIL_FROM). Sie ist auf diesem Server nicht gesetzt – "
                    "deshalb lässt sich der E-Mail-Versand nicht einschalten.")
NO_MAILER_REASON = ("Auf diesem Server ist kein Mail-Versand eingerichtet (RESEND_API_KEY oder SMTP_HOST) – "
                    "E-Mails würden nicht zugestellt.")


BAD_SENDER_REASON = ("Die Absenderadresse für Kampagnen-E-Mails (Umgebungsvariable CAMPAIGN_MAIL_FROM) ist keine "
                     "gültige E-Mail-Adresse – deshalb lässt sich der E-Mail-Versand nicht einschalten.")
SAME_DOMAIN_REASON = ("Die Absenderadresse für Kampagnen-E-Mails (CAMPAIGN_MAIL_FROM) liegt auf derselben Domain "
                      "wie der System-Absender (MAIL_FROM). Kampagnen-E-Mails brauchen eine eigene Subdomain, "
                      "damit Beschwerden darüber nicht die Zustellung von Passwort- und Rechnungs-E-Mails "
                      "gefährden – deshalb lässt sich der E-Mail-Versand nicht einschalten.")


def email_block_reason() -> Optional[str]:
    """Why campaign e-mail cannot be switched on here, in German, or None."""
    return {"unset": NO_SENDER_REASON, "invalid": BAD_SENDER_REASON,
            "same_domain": SAME_DOMAIN_REASON}.get(mailer.campaign_sender_problem() or "")


def email_on(settings: dict) -> bool:
    """Campaign e-mail actually goes out: the owner's switch is on AND the
    campaign sender is set. A switch left on from before CAMPAIGN_MAIL_FROM
    existed (or with it removed later) sends nothing."""
    return bool(settings.get("email_enabled")) and bool(mailer.campaign_sender())


# ── Periods the owner decides (off when unset) ─────────────────────────

def env_days(name: str) -> Optional[int]:
    """A whole number of days from the environment, or None (off): unset,
    empty, zero, negative or not a number all mean off. Never a default."""
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return None
    try:
        n = int(raw)
    except ValueError:
        return None
    return n if 0 < n <= 3650 else None


def objection_grace_days() -> Optional[int]:
    return env_days("OBJECTION_GRACE_DAYS")


def retention_days() -> Optional[int]:
    return env_days("PROSPECT_RETENTION_DAYS")


def keep_reason(*, user_id: Optional[str], status: Optional[str], has_site: bool,
                recipient_states: Iterable[str] = ()) -> Optional[str]:
    """Why a business that objected is not erased automatically: it has an
    account, or it is a customer. The German note the owner sees in the
    campaign file and the Prospector, or None (erase as the rules say)."""
    why = []
    if user_id:
        why.append("ist mit einem Kundenkonto verknüpft")
    if status == "customer" or "customer" in set(recipient_states or ()):
        why.append("ist als Kunde eingetragen")
    if has_site:
        why.append("hat eine Website im Kunden-Register")
    if not why:
        return None
    return ("Widerspruch über den Kampagnen-Link: Werbung an diesen Betrieb ist ab sofort gesperrt. "
            "Nicht automatisch gelöscht, weil der Betrieb " + " und ".join(why) + ". "
            "Bitte prüfen: Kundendaten behalten (Vertrag, Rechnungen) oder den Betrieb im Prospector löschen.")


def erase_on(objected: date, grace: Optional[int]) -> Optional[date]:
    return objected + timedelta(days=grace) if grace else None


# ── Bulk preview builds ────────────────────────────────────────────────

def build_cost(*, n: int, paid: bool, per_build_usd: Optional[float], monthly_usd: Optional[float],
               month_used_usd: Optional[float], avg_cost_usd: Optional[float], finished: int) -> dict:
    """What queueing `n` builds means for the money, from figures the code
    has: the per-build budget (a build may spend up to it), the monthly
    budget and what this month used or reserved, and the average cost of
    builds that finished (`finished` of them). No price of its own.

    `paid` false (builds run in the chat, which reports no cost here):
    counts only."""
    out: dict = {"n": n, "paid": paid, "per_build_usd": None, "max_usd": None, "avg_usd": None,
                 "expected_usd": None, "finished": finished, "monthly_usd": None, "month_used_usd": None,
                 "left_usd": None, "fit": None}
    if not paid:
        return out
    if per_build_usd:
        out["per_build_usd"] = round(per_build_usd, 2)
        out["max_usd"] = round(n * per_build_usd, 2)
    if avg_cost_usd is not None and finished > 0:
        out["avg_usd"] = round(avg_cost_usd, 2)
        out["expected_usd"] = round(n * avg_cost_usd, 2)
    if monthly_usd is not None:
        used = month_used_usd or 0.0
        out["monthly_usd"] = round(monthly_usd, 2)
        out["month_used_usd"] = round(used, 2)
        out["left_usd"] = round(max(0.0, monthly_usd - used), 2)
        if per_build_usd:
            out["fit"] = min(n, int(max(0.0, monthly_usd - used) // per_build_usd))
    return out
