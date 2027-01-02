"""Double opt-in for campaign e-mail consent (migration 105), with the database.

Where a consent is recorded (the call-back form of the preview page,
routes/campaign_routes.open_callback; the owner's tick in the Prospector,
routes/prospector_routes.patch_prospect), `record` adds a pending row to
prospect_email_optins in the same transaction. `send` then mails the
confirmation link to exactly that address, from the campaign sender, when
campaign e-mail may go out at all (the owner's switch, CAMPAIGN_MAIL_FROM,
a mail provider) and the address is still sendable (no objection, not on
the block list, still the consented address). `confirm` redeems the link:
single use (the hash is cleared), not after expires_at, and only for the
address the business's consent is for now. Only then is
prospects.email_optin_confirmed_at set, which services/campaigns.email_to
requires.

A consent recorded while no confirmation mail could go out (campaign e-mail
off, CAMPAIGN_MAIL_FROM unset, no provider) waits, pending. `send_pending`
(called by the hourly campaign tick once mail can go out) sends those links,
a few per run, each once; consents recorded before migration 105 get their
opt-in row first (`origin` says from the log which way they came in).

The rules without the database are in services/outreach.py.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from db import pg
from services import mailer
from services import outreach as out

logger = logging.getLogger(__name__)

_ready = False


async def ready(con=None) -> bool:
    """Whether migration 105 is applied (checked until it is)."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await (con or pg).fetchval("select to_regclass('prospect_email_optins') is not null"))
        except Exception:  # noqa: BLE001 — no database: the caller's own query answers
            return False
    return _ready


async def record(con, *, prospect_id: str, address: str, source: str, wording_version: Optional[str],
                 wording: Optional[str], ip_hash: Optional[str] = None, by: Optional[str] = None,
                 recipient_id: Optional[str] = None) -> Optional[str]:
    """A consent for `address` was just recorded on the prospect (inside the
    caller's transaction `con`, after the prospect's consent columns were
    written). Adds the pending opt-in and returns its id, or None when
    nothing needs confirming: the consent for this address is confirmed
    already, or a confirmation mail for it went out moments ago.

    Every other open opt-in of this business is superseded: its link stops
    working, so an older link can never confirm a newer consent."""
    if not await ready(con):
        return None
    addr = (address or "").strip().lower()
    if not addr:
        return None
    confirmed = await con.fetchval(
        "select email_optin_confirmed_at is not null and lower(email_consent_address::text) = $2 "
        "from prospects where id = $1::uuid", prospect_id, addr)
    if confirmed:
        return None
    recent = await con.fetchval(
        "select 1 from prospect_email_optins where prospect_id = $1::uuid and lower(address::text) = $2 "
        "and confirmed_at is null and superseded_at is null "
        "and mail_sent_at > now() - make_interval(mins => $3) limit 1",
        prospect_id, addr, out.OPTIN_RESEND_MINUTES)
    if recent:
        return None
    await con.execute(
        "update prospect_email_optins set superseded_at = now(), token_hash = null "
        "where prospect_id = $1::uuid and confirmed_at is null and superseded_at is null", prospect_id)
    return await con.fetchval(
        "insert into prospect_email_optins (prospect_id, address, source, recipient_id, wording_version, wording, "
        "requested_ip_hash, requested_by) values ($1::uuid, $2::text, $3, $4::uuid, $5, $6, $7, $8::uuid) "
        "returning id::text", prospect_id, addr, source, recipient_id, wording_version, wording, ip_hash, by)


async def withdraw(con, prospect_id: str) -> None:
    """The consent was withdrawn or replaced: no open link confirms it."""
    if not await ready(con):
        return
    await con.execute(
        "update prospect_email_optins set superseded_at = now(), token_hash = null "
        "where prospect_id = $1::uuid and confirmed_at is null and superseded_at is null", prospect_id)


async def origin(con, prospect_id: str) -> tuple[str, str, Optional[str]]:
    """(source, wording_version, wording) for a consent recorded before
    migration 105, which has no opt-in row, from its newest consent log
    entry: the call-back form logged 'campaign_form' and showed the v1 words;
    the owner's tick in the Prospector logged 'granted'. Anything else is
    not known from the log and is stored as 'legacy', never as something it
    was not."""
    way = await con.fetchval(
        "select outcome from prospect_activities where prospect_id = $1::uuid and kind = 'consent' "
        "and (outcome = 'campaign_form' or (outcome = 'granted' and (body ilike 'Consent for e-mail%' "
        "or body ilike 'Einwilligung für E-Mail%'))) "
        "order by created_at desc limit 1", prospect_id)
    if way == "campaign_form":
        return "campaign_form", "v1", out.CONSENT_WORDING["v1"]
    if way == "granted":
        return "owner", out.OWNER_WORDING, None
    return "legacy", out.LEGACY_WORDING, None


# How many confirmation links the hourly tick sends in one run at most: a
# backlog (e-mail switched on after many consents) goes out over a few runs.
AUTO_SEND_CAP = 25


async def send_pending(site: str, *, cap: int = AUTO_SEND_CAP, deadline=None) -> dict:
    """Send the confirmation links that never went out: consents recorded
    while campaign e-mail could not go out, and consents from before
    migration 105 (they get their opt-in row here). Each link once: a row
    whose mail was tried (sent, unclear, refused) is not picked again; the
    owner can still send a new link from the Prospector. Only when mail can
    go out at all (blocked_reason) and only to a sendable address.
    `deadline` is a callable that says the caller's time is up."""
    res = {"optin_links_sent": 0, "optin_links_tried": 0}
    if not site or not await ready() or blocked_reason(await _settings()):
        return res
    # Consents from before migration 105: an opt-in row, from the log.
    legacy = await pg.fetch(
        "select p.id::text as id, p.email_consent_address::text as address from prospects p "
        "where p.consent_email_at is not null and p.email_consent_address is not null "
        "and p.email_optin_confirmed_at is null and not p.do_not_contact and p.status <> 'do_not_contact' "
        "and not exists (select 1 from prospect_email_optins o where o.prospect_id = p.id) "
        "order by p.consent_email_at limit $1", cap)
    for x in legacy:
        async with pg.transaction() as con:
            src, version, words = await origin(con, x["id"])
            await record(con, prospect_id=x["id"], address=x["address"], source=src,
                         wording_version=version, wording=words)
    rows = await pg.fetch(
        "select o.id::text as id from prospect_email_optins o join prospects p on p.id = o.prospect_id "
        "where o.confirmed_at is null and o.superseded_at is null and o.mail_sent_at is null "
        "and o.mail_status is null and p.consent_email_at is not null and not p.do_not_contact "
        "and p.status <> 'do_not_contact' and p.email_optin_confirmed_at is null "
        "and lower(p.email_consent_address::text) = lower(o.address::text) "
        "order by o.requested_at limit $1", cap)
    for x in rows:
        if deadline is not None and deadline():
            res["optin_links_left"] = True
            break
        # Claimed first: two runs at once send each link once.
        if not await pg.fetchval(
                "update prospect_email_optins set mail_status = 'sending' where id = $1::uuid "
                "and mail_status is null and mail_sent_at is null returning 1", x["id"]):
            continue
        try:
            st = await send(x["id"], site)
        except Exception:  # noqa: BLE001 — not picked again: the owner can resend
            logger.exception("opt-in link: automatic send failed")
            st = "error"
        res["optin_links_tried"] += 1
        if st == mailer.SENT:
            res["optin_links_sent"] += 1
        # send() wrote what came of a send it tried. Anything else: a
        # reason that will pass (mail off again) frees the row for a later
        # run; one that will not (blocked, gone) keeps it from being picked.
        await pg.execute(
            "update prospect_email_optins set mail_status = case when $2 = any($3::text[]) then null else $2 end "
            "where id = $1::uuid and mail_status = 'sending'",
            x["id"], st, ["email_off", "no_sender", "no_mailer", "no_site"])
    return res


async def _settings() -> dict:
    return await pg.fetchrow("select * from campaign_settings where id = 1") or {}


async def sendable(prospect_id: str, address: str) -> bool:
    """The confirmation mail may go to `address`: it is the address the
    business's consent is for now, the business has not objected, and the
    address (or its domain) is not on the block list."""
    return bool(await pg.fetchval(
        "select p.consent_email_at is not null and not p.do_not_contact and p.status <> 'do_not_contact' "
        "and lower(p.email_consent_address::text) = lower($2::text) "
        "and not exists (select 1 from prospect_suppressions s "
        "  join prospect_suppression_keys(null::text, null::text, null::text, $2::text, null::text[], p.country) k "
        "    on k.kind = s.kind and k.value = s.value) "
        "from prospects p where p.id = $1::uuid", prospect_id, address))


def blocked_reason(settings: dict) -> Optional[str]:
    """Why no confirmation mail can go out now (a stable code), or None."""
    if not settings.get("email_enabled"):
        return "email_off"
    if not mailer.campaign_sender():
        return "no_sender"
    if not mailer.configured():
        return "no_mailer"
    return None


async def send(optin_id: str, site: str) -> str:
    """Mail the confirmation link of this pending opt-in. Returns what came of
    it: sent, unclear, refused, or why nothing was tried (email_off,
    no_sender, no_mailer, not_sendable, not_pending, no_site). Never raises
    for the mail itself."""
    settings = await _settings()
    why = blocked_reason(settings)
    if why:
        return why
    if not site:
        return "no_site"
    row = await pg.fetchrow(
        "select o.id::text as id, o.prospect_id::text as prospect_id, o.address::text as address, "
        "o.recipient_id::text as recipient_id, p.name, r.code "
        "from prospect_email_optins o join prospects p on p.id = o.prospect_id "
        "left join campaign_recipients r on r.id = o.recipient_id "
        "where o.id = $1::uuid and o.confirmed_at is null and o.superseded_at is null", optin_id)
    if not row:
        return "not_pending"
    if not await sendable(row["prospect_id"], row["address"]):
        return "not_sendable"
    code = row["code"] or await pg.fetchval(
        "select code from campaign_recipients where prospect_id = $1::uuid order by added_at desc limit 1",
        row["prospect_id"])
    token = out.new_token()
    until = await pg.fetchval(
        "update prospect_email_optins set token_hash = $2, expires_at = now() + $3::interval, "
        "mail_version = $4 where id = $1::uuid and confirmed_at is null and superseded_at is null "
        "returning expires_at", optin_id, out.token_hash(token), out.OPTIN_TTL, out.OPTIN_MAIL_VERSION)
    if until is None:
        return "not_pending"
    from services import campaigns as cmp
    from services import local_time
    objection = cmp.objection_url(site, code) if code else None
    local_until = until.astimezone(local_time.zone("AT"))
    mail = out.optin_mail(business=row["name"] or "Ihr Betrieb", address=row["address"],
                          url=out.optin_url(site, token), until_text=f"{local_until:%d.%m.%Y %H:%M} Uhr",
                          settings=settings, objection_url=objection)
    try:
        status = await mailer.send_status(
            to=row["address"], subject=mail["subject"], text=mail["text"],
            reply_to=mailer.clean_reply_to(settings.get("sender_email")),
            idempotency_key=f"optin-{optin_id}", sender=mailer.campaign_sender(),
            from_name=mailer.campaign_sender_name(),
            headers={"List-Unsubscribe": f"<{objection}>"} if objection else None)
    except Exception:  # noqa: BLE001 — it may have gone out
        logger.exception("opt-in mail failed")
        status = mailer.UNCLEAR
    if status in (mailer.SENT, mailer.UNCLEAR):
        await pg.execute("update prospect_email_optins set mail_sent_at = now(), mail_status = $2 "
                         "where id = $1::uuid", optin_id, status)
    else:
        # Certainly not delivered: the link must not live on unseen.
        await pg.execute("update prospect_email_optins set token_hash = null, mail_status = $2 "
                         "where id = $1::uuid", optin_id, status)
    await pg.execute(
        "insert into prospect_activities (prospect_id, kind, outcome, body) values ($1::uuid, 'consent', $2, $3)",
        row["prospect_id"], "optin_mail_sent" if status == mailer.SENT else "optin_mail_" + status,
        (f"Bestätigungs-Mail für die E-Mail-Einwilligung an {row['address']} gesendet (gültig bis "
         f"{local_until:%d.%m.%Y %H:%M})" if status == mailer.SENT else
         f"Bestätigungs-Mail an {row['address']}: Versand {'unklar' if status == mailer.UNCLEAR else 'fehlgeschlagen'}"))
    if row["recipient_id"]:
        cid = await pg.fetchval("select campaign_id::text from campaign_recipients where id = $1::uuid",
                                row["recipient_id"])
        if cid:
            await pg.execute(
                "insert into campaign_events (campaign_id, recipient_id, kind, channel, outcome, body) "
                "values ($1::uuid, $2::uuid, 'note', 'email', $3, $4)", cid, row["recipient_id"],
                "optin_sent" if status == mailer.SENT else "optin_unsent",
                f"Bestätigungs-Mail für die E-Mail-Einwilligung an {row['address']}"
                + (" gesendet" if status == mailer.SENT else " ging nicht sicher raus"))
    return status


async def lookup(token: str) -> dict:
    """What the confirmation page shows, without redeeming the link."""
    if not out.valid_token(token) or not await ready():
        return {"state": "invalid"}
    row = await pg.fetchrow(
        "select o.address::text as address, o.expires_at, o.confirmed_at, o.superseded_at, p.name "
        "from prospect_email_optins o join prospects p on p.id = o.prospect_id where o.token_hash = $1",
        out.token_hash(token))
    if not row or row["confirmed_at"] or row["superseded_at"]:
        return {"state": "invalid"}
    if row["expires_at"] is None or row["expires_at"] <= datetime.now(timezone.utc):
        return {"state": "expired", "business": row["name"]}
    return {"state": "pending", "business": row["name"], "address": row["address"],
            "expires_at": row["expires_at"].isoformat()}


async def confirm(token: str, ip_hash: Optional[str]) -> dict:
    """Redeem a confirmation link. Single use: the hash is cleared in the
    statement that finds it, whatever the outcome. Returns {state}:
    confirmed, expired, wrong_address (the business's consent is for another
    address now, or was withdrawn, or it objected), or invalid."""
    if not out.valid_token(token) or not await ready():
        return {"state": "invalid"}
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "update prospect_email_optins set token_hash = null where token_hash = $1 "
            "and confirmed_at is null and superseded_at is null "
            "returning id::text as id, prospect_id::text as prospect_id, address::text as address, "
            "expires_at, recipient_id::text as recipient_id", out.token_hash(token))
        if not row:
            return {"state": "invalid"}
        if row["expires_at"] is None or row["expires_at"] <= datetime.now(timezone.utc):
            await con.execute("update prospect_email_optins set superseded_at = now() where id = $1::uuid", row["id"])
            return {"state": "expired"}
        p = await con.fetchrow(
            "select name, consent_email_at, email_consent_address::text as ca, do_not_contact, status "
            "from prospects where id = $1::uuid for update", row["prospect_id"])
        if (not p or not p["consent_email_at"] or p["do_not_contact"] or p["status"] == "do_not_contact"
                or (p["ca"] or "").lower() != row["address"].lower()):
            await con.execute("update prospect_email_optins set superseded_at = now() where id = $1::uuid", row["id"])
            return {"state": "wrong_address"}
        await con.execute(
            "update prospect_email_optins set confirmed_at = now(), confirmed_ip_hash = $2 where id = $1::uuid",
            row["id"], ip_hash)
        await con.execute("update prospects set email_optin_confirmed_at = now(), last_activity_at = now() "
                          "where id = $1::uuid", row["prospect_id"])
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body) values ($1::uuid, 'consent', "
            "'optin_confirmed', $2)", row["prospect_id"],
            f"E-Mail-Einwilligung für {row['address']} über den Bestätigungslink bestätigt "
            f"({datetime.now(timezone.utc):%d.%m.%Y %H:%M} UTC)")
        if row["recipient_id"]:
            cid = await con.fetchval("select campaign_id::text from campaign_recipients where id = $1::uuid",
                                     row["recipient_id"])
            if cid:
                await con.execute(
                    "insert into campaign_events (campaign_id, recipient_id, kind, channel, outcome, body) "
                    "values ($1::uuid, $2::uuid, 'note', 'email', 'optin_confirmed', $3)", cid, row["recipient_id"],
                    f"E-Mail-Einwilligung für {row['address']} bestätigt (Double-Opt-in)")
    return {"state": "confirmed", "business": p["name"]}


async def latest(prospect_ids: list[str]) -> dict[str, dict]:
    """The newest opt-in per business, for the campaign file and the
    Prospector: when asked, by which way, wording version, whether and when
    the mail went and when it was confirmed."""
    if not prospect_ids or not await ready():
        return {}
    rows = await pg.fetch(
        "select distinct on (prospect_id) prospect_id::text as pid, address::text as address, source, "
        "wording_version, requested_at, mail_sent_at, mail_status, expires_at, confirmed_at, superseded_at "
        "from prospect_email_optins where prospect_id = any($1::uuid[]) "
        "order by prospect_id, requested_at desc", prospect_ids)
    return {r.pop("pid"): r for r in rows}
