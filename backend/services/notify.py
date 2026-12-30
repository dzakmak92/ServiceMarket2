"""Telling the pro what their customer just decided.

Accepting a quote, approving a Nachtrag and signing the Abnahme all happen on
the customer's link, with nobody from the business watching. Without this the
decision only reached the database, and the pro learned about it whenever
they next happened to open the job.

Two channels: a row in `notifications`, which the header bell reads, and a
plain-text mail through the existing mailer when one is configured and the
pro has not switched job-status mail off. Never raises: the decision is
already recorded, and a failed notification must not undo it or turn it into
an error for the customer.

**Unconfirmed addresses (migration 100).** The title and body name customers
and enquirers, so they are mailed only to an address the account has
confirmed (services/email_verification). Until then the full notice stays
in the app, and the mail that goes out instead carries no personal data:
the caller's `mail_without_pii` (title, body), or else a general "there is
something new in the app" (`NEUTRAL_MAIL`). No kind is ever left without a
mail because the address is unconfirmed: by the migration's design most
existing accounts are unconfirmed, and an "Angebot angenommen" that never
arrives would be worse than a mail that says where to look. Admin accounts
are never held back.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from db import pg
from services import email_verification, mailer

logger = logging.getLogger(__name__)


def eur(v) -> str:
    """German money format, the way the pro reads it on every other screen."""
    try:
        n = float(v or 0)
    except (TypeError, ValueError):
        n = 0.0
    return f"{n:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


NEUTRAL_HINT = ("\n\nBestätigen Sie Ihre E-Mail-Adresse (Link in unserer Bestätigungs-Mail, neu "
                "anfordern in der App), dann senden wir Ihnen die Einzelheiten künftig auch per E-Mail.")
NEUTRAL_MAIL = ("Neue Mitteilung in ServiceMarket",
                "Es gibt eine neue Mitteilung zu Ihrem Betrieb. Die Einzelheiten sehen Sie in der App."
                + NEUTRAL_HINT)


async def notify_pro(pro_id: str, *, kind: str, title: str, body: str,
                     link_to: Optional[str] = None,
                     job_id: Optional[str] = None,
                     mail_without_pii: Optional[tuple[str, str]] = None,
                     personal_data: bool = True) -> dict:
    """`personal_data=False` for a notice about the business itself (its
    plan, its trade request): mailed whether or not the address is
    confirmed."""
    out = {"in_app": False, "mailed": False, "mail_withheld": False}
    try:
        owner = await pg.fetchrow(
            """
            select u.id, u.email::text as email, u.name, u.role::text as role,
                   coalesce(u.is_email_verified, false) as is_email_verified,
                   coalesce(u.notif_email, true) as notif_email,
                   coalesce(u.notif_job_status, true) as notif_job_status
              from pro_profiles p join users u on u.id = p.user_id
             where p.id = $1 and u.deleted_at is null
            """, pro_id)
    except Exception:  # noqa: BLE001
        logger.exception("notify_pro: owner lookup failed for pro %s", pro_id)
        return out
    if not owner:
        return out

    try:
        await pg.execute(
            "insert into notifications (user_id, kind, title, body, link_to, job_id) "
            "values ($1, $2, $3, $4, $5, $6)",
            owner["id"], kind, title[:200], body[:1000], link_to, job_id)
        out["in_app"] = True
    except Exception:  # noqa: BLE001
        logger.exception("notify_pro: in-app notification failed for pro %s", pro_id)

    # A new enquiry from the Betrieb's own website is not a job-status update:
    # it is mailed whenever e-mails are on at all, so no enquiry goes unseen.
    wants_mail = owner["notif_email"] and (kind == "web_inquiry" or owner["notif_job_status"])
    if mailer.configured() and wants_mail:
        if personal_data and email_verification.needs_verification(dict(owner)):
            # Personal data only to a confirmed address (see above).
            out["mail_withheld"] = True
            title, body = mail_without_pii or NEUTRAL_MAIL
        base = (os.environ.get("FRONTEND_URL") or "").rstrip("/")
        link = f"\n\nIm Betrieb öffnen: {base}{link_to}" if base and link_to else ""
        try:
            out["mailed"] = await mailer.send(
                to=owner["email"], subject=title,
                text=f"{mailer.greeting(owner['name'])}\n\n{body}{link}\n")
        except Exception:  # noqa: BLE001
            logger.exception("notify_pro: mail failed for pro %s", pro_id)
    return out
