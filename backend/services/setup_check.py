"""Which settings this server has, and what does not work without them.

Production once ran for weeks with six environment variables: every nightly
job was refused, no mail went out and no file could be stored, and nothing in
the app said so. Admin → Einrichtung (routes/setup_routes.py) now does.

The rule for everything here: **only whether a variable is set**, as a
boolean. Never its value, its length or a part of it, not in an answer, a log
line or an audit row. The one comparison (CRON_SECRET against PURGE_SECRET)
answers with a boolean too. redact() takes the known secret values out of any
text that comes from somewhere else (a job's error, a provider's code).

ITEMS lists the variables of DEPLOY.md that matter; NOT_CHECKED names the
rest with the reason (tests/test_setup_check.py fails when DEPLOY.md lists a
variable that is in neither). The words for each item and group are in the
frontend's translations (b4s_i_<item>, b4s_g_<group>, b4s_f_<group>; which
key is used: `wordKey` in frontend/src/pages/admin/setupView.js).

Levels: `required` (something customers or the law rely on does not work),
`recommended`, and `owner` (a decision nobody else can take; unset is a
choice, shown as open and never as an error).
"""
from __future__ import annotations

import asyncio
import hmac
import os
import re
import uuid
from dataclasses import dataclass
from typing import Optional
from urllib.parse import unquote, urlsplit

REQUIRED, RECOMMENDED, OWNER = "required", "recommended", "owner"


@dataclass(frozen=True)
class Item:
    key: str
    group: str
    level: str
    names: tuple[str, ...]
    # one:   the variable is set
    # any:   at least one of them is set
    # pair:  both are set; only one of them is a fault (level required)
    # equal: both are set and the same (says nothing while one is missing)
    kind: str = "one"


GROUPS: tuple[str, ...] = ("jobs", "mail", "storage", "links", "base", "access", "spam",
                           "campaign", "alerts", "retention", "prospector", "ai_quote")

ITEMS: tuple[Item, ...] = (
    Item("purge_secret", "jobs", REQUIRED, ("PURGE_SECRET",)),
    Item("cron_secret", "jobs", REQUIRED, ("CRON_SECRET",)),
    Item("secrets_equal", "jobs", REQUIRED, ("PURGE_SECRET", "CRON_SECRET"), "equal"),
    Item("mail_provider", "mail", REQUIRED, ("RESEND_API_KEY", "SMTP_HOST"), "any"),
    Item("smtp_login", "mail", RECOMMENDED, ("SMTP_USER", "SMTP_PASS"), "pair"),
    Item("mail_from", "mail", RECOMMENDED, ("MAIL_FROM",)),
    Item("mail_events", "mail", RECOMMENDED, ("RESEND_WEBHOOK_SECRET",)),
    Item("privacy_notify", "mail", RECOMMENDED, ("PRIVACY_NOTIFY_EMAIL",)),
    Item("storage_url", "storage", REQUIRED, ("SUPABASE_URL",)),
    Item("storage_key", "storage", REQUIRED, ("SUPABASE_SERVICE_KEY",)),
    Item("frontend_url", "links", REQUIRED, ("FRONTEND_URL",)),
    Item("database", "base", REQUIRED, ("DATABASE_URL",)),
    Item("sessions", "base", REQUIRED, ("JWT_SECRET",)),
    Item("production", "base", RECOMMENDED, ("ENVIRONMENT", "VERCEL_ENV"), "any"),
    Item("mfa_self", "access", RECOMMENDED, (), "mfa"),
    Item("mfa_required", "access", OWNER, ("ADMIN_MFA_REQUIRED",)),
    Item("admin_emails", "access", OWNER, ("ADMIN_EMAILS",)),
    Item("registration", "access", OWNER, ("REGISTRATION_MODE",)),
    Item("turnstile", "spam", RECOMMENDED, ("TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY"), "pair"),
    Item("campaign_from", "campaign", OWNER, ("CAMPAIGN_MAIL_FROM",)),
    Item("objection_grace", "campaign", OWNER, ("OBJECTION_GRACE_DAYS",)),
    Item("error_alerts", "alerts", OWNER, ("ERROR_ALERT_EMAIL",)),
    Item("prospect_retention", "retention", OWNER, ("PROSPECT_RETENTION_DAYS",)),
    Item("declined_retention", "retention", OWNER, ("DECLINED_ENQUIRY_RETENTION_DAYS",)),
    Item("audit_retention", "retention", OWNER, ("AUDIT_RETENTION_DAYS",)),
    Item("site_builder", "prospector", OWNER, ("ANTHROPIC_API_KEY",)),
    Item("sourcing", "prospector", OWNER, ("TREG_TOKEN",)),
    Item("site_chat", "prospector", OWNER, ("CLAUDE_ROUTINE_URL", "CLAUDE_ROUTINE_TOKEN"), "pair"),
    Item("ai_quote", "ai_quote", OWNER, ("AI_QUOTE_ENABLED", "ANTHROPIC_API_KEY")),
    Item("ai_quote_model", "ai_quote", OWNER, ("AI_QUOTE_MODEL", "AI_QUOTE_TOKEN_PRICES")),
)

_TUNING = "a limit with a working default"
NOT_CHECKED: dict[str, str] = {
    "SMTP_PORT": _TUNING, "SMTP_STARTTLS": _TUNING, "DOC_MAIL_MAX_PER_HOUR": _TUNING,
    "DB_POOL_MIN": _TUNING, "DB_POOL_MAX": _TUNING, "DB_ACQUIRE_TIMEOUT": _TUNING,
    "DB_COMMAND_TIMEOUT": _TUNING, "DB_CONNECT_TIMEOUT": _TUNING, "DB_MAX_IDLE": _TUNING,
    "SITE_BUILDER_BUDGET_USD": _TUNING, "SITE_BUILDER_MAX_MINUTES": _TUNING,
    "VERCEL_REGION": "set by Vercel", "VERCEL_GIT_COMMIT_SHA": "set by Vercel",
}

# The misspelling routes/services accept too (services/site_builder_chat.py).
_ALSO = {"CLAUDE_ROUTINE_URL": "CLOUDE_ROUTINE_URL", "CLAUDE_ROUTINE_TOKEN": "CLOUDE_ROUTINE_TOKEN"}

# Whose values redact() removes. Everything that lets someone in.
SECRETS: tuple[str, ...] = (
    "DATABASE_URL", "JWT_SECRET", "SUPABASE_SERVICE_KEY", "PURGE_SECRET", "CRON_SECRET",
    "RESEND_API_KEY", "RESEND_WEBHOOK_SECRET", "SMTP_USER", "SMTP_PASS", "ANTHROPIC_API_KEY",
    "TREG_TOKEN", "CLAUDE_ROUTINE_URL", "CLAUDE_ROUTINE_TOKEN", "CLOUDE_ROUTINE_URL",
    "CLOUDE_ROUTINE_TOKEN", "TURNSTILE_SECRET_KEY",
)
# Set to an ordinary word ("open"), which redact() must not cut out of a text.
_WORDS = frozenset({"REGISTRATION_MODE", "ENVIRONMENT", "VERCEL_ENV"})


def is_set(name: str) -> bool:
    """Whether the variable holds anything but white space."""
    return bool((os.environ.get(name) or "").strip()
                or (name in _ALSO and (os.environ.get(_ALSO[name]) or "").strip()))


def secrets_equal() -> bool:
    """Whether the call Vercel makes with CRON_SECRET passes
    cron_jobs.check_secret: compared the way it compares, so a line break at
    the end of PURGE_SECRET (which never matches) shows as not equal."""
    ours = os.environ.get("PURGE_SECRET") or ""
    sent = (os.environ.get("CRON_SECRET") or "").strip()
    return bool(ours and sent) and hmac.compare_digest(
        sent.encode("utf-8", "surrogatepass"), ours.encode("utf-8", "surrogatepass"))


def redact(text: str) -> str:
    """The text without the value of any secret this server knows, nor of the
    other settings listed here (addresses, hosts), as far as they are long
    enough to be told from ordinary text."""
    values = {(os.environ.get(n) or "").strip() for i in ITEMS for n in i.names if n not in _WORDS}
    values = {v for v in values if len(v) >= 6}
    for name in SECRETS:
        raw = os.environ.get(name) or ""
        values.update((raw, raw.strip()))
        if name == "DATABASE_URL":
            try:
                pw = urlsplit(raw).password or ""
            except ValueError:
                pw = ""
            values.update((pw, unquote(pw)))
    out = str(text)
    for v in sorted((v for v in values if len(v) >= 4), key=len, reverse=True):
        out = out.replace(v, "***")
    return out


def _evaluate(item: Item, mfa_on: bool) -> Optional[dict]:
    """One item as the screen shows it: {key, level, state, either, vars}
    (`either`: one of the vars is enough). States:
    ok, missing, open (an owner decision not taken), half (one of a pair),
    different (the two secrets), unknown (cannot be compared yet)."""
    have = [is_set(n) for n in item.names]
    level = item.level
    if item.key == "smtp_login" and (is_set("RESEND_API_KEY") or not is_set("SMTP_HOST")):
        return None                         # only SMTP needs a login
    if item.key == "ai_quote_model" and not any(have):
        return None                         # the site builder's model, whose prices are known
    if item.kind == "mfa":
        state = "ok" if mfa_on else "missing"
    elif item.key == "mfa_required":
        from services import admin_mfa
        state = "ok" if admin_mfa.required() else "open"
    elif item.key == "ai_quote":
        # The key alone is the site builder's business. Switched on without
        # it (or with anything but "1") the button stays hidden: a fault.
        from services import ai_quote
        state = "open" if not have[0] else ("ok" if ai_quote.switched_on() and have[1] else "half")
        level = REQUIRED if state == "half" else level
        have[0] = ai_quote.switched_on()
    elif item.key == "ai_quote_model":
        from services import ai_quote
        have[1] = ai_quote.token_prices() is not None and have[1]
        state = "ok" if have[1] else "half"
        level = REQUIRED if state == "half" else level
    elif item.key == "production":
        state = "ok" if (os.environ.get("VERCEL_ENV") == "production" or
                         (os.environ.get("ENVIRONMENT") or "").lower() in ("production", "prod")) else "missing"
    elif item.kind == "equal":
        state = "unknown" if not all(have) else ("ok" if secrets_equal() else "different")
    elif item.kind == "any":
        state = "ok" if any(have) else "missing"
    elif item.kind == "pair" and any(have) and not all(have):
        state, level = "half", REQUIRED     # one without the other is a fault
    else:
        state = "ok" if all(have) else "missing"
    if state == "missing" and level == OWNER:
        state = "open"
    return {"key": item.key, "level": level, "state": state, "either": item.kind == "any",
            "vars": [{"name": n, "set": s} for n, s in zip(item.names, have)]}


FAULTS = frozenset({"missing", "half", "different"})


def settings(mfa_on: bool) -> dict:
    """{groups: [{key, items}], missing_required, missing_recommended, open_owner}."""
    groups = []
    count = {REQUIRED: 0, RECOMMENDED: 0}
    open_owner = 0
    for g in GROUPS:
        items = [e for e in (_evaluate(i, mfa_on) for i in ITEMS if i.group == g) if e]
        for e in items:
            if e["state"] in FAULTS and e["level"] in count:
                count[e["level"]] += 1
            open_owner += e["state"] == "open"
        groups.append({"key": g, "items": items})
    return {"groups": groups, "missing_required": count[REQUIRED],
            "missing_recommended": count[RECOMMENDED], "open_owner": open_owner}


# ── active checks, started by the admin ────────────────────────────────

MAIL_SUBJECT = "Test-Mail von ServiceMarket"
MAIL_TEXT = (
    "Guten Tag,\n\n"
    "diese Test-Mail wurde im Admin-Bereich unter \"Einrichtung\" angefordert. "
    "Wenn Sie sie lesen, funktioniert der E-Mail-Versand.\n\n"
    "Liegt sie im Spam-Ordner, prüfen Sie bitte die Domain-Einträge (SPF, DKIM) "
    "beim E-Mail-Anbieter.\n\nServiceMarket\n")


def _code(text: Optional[str]) -> Optional[str]:
    """A provider's error as a short code: known characters only."""
    out = " ".join(re.sub(r"[^A-Za-z0-9_ .-]", " ", redact(text or "")).split())[:80]
    return out or None


async def send_test_mail(to: str) -> dict:
    """{ok, status, provider, detail}. `sent` means the provider took it,
    not that it arrived; the screen says so."""
    from services import mailer
    r = await mailer.deliver(to=to, subject=MAIL_SUBJECT, text=MAIL_TEXT,
                             headers={"Auto-Submitted": "auto-generated"})
    return {"ok": r.status == mailer.SENT, "status": r.status, "provider": r.provider,
            "detail": _code(r.error)}


STORAGE_STEP_S = 10.0
# A 1 x 1 PNG: a type every bucket takes, and nobody's data.
TEST_OBJECT = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")


async def check_storage() -> dict:
    """Write, read back and delete one small object in the documents bucket.

    {ok, step, detail, cleaned}: `step` is the one that failed ('config',
    'write', 'read', 'compare', 'delete'), `detail` its HTTP status or the
    kind of error, never the store's text. The object goes under its own
    prefix (no account's), and whatever fails after the write, the delete is
    still tried; `cleaned` false means it may have been left behind."""
    from services import storage
    if not storage.is_configured():
        return {"ok": False, "step": "config", "detail": None, "cleaned": True}
    bucket, key = storage.BUCKET_DOCUMENTS, f"setup-check/{uuid.uuid4().hex}.png"
    step, detail = "write", None
    try:
        await asyncio.wait_for(
            storage.upload(bucket, key, TEST_OBJECT, content_type="image/png"), STORAGE_STEP_S)
        step = "read"
        back = await asyncio.wait_for(storage.download(bucket, key), STORAGE_STEP_S)
        step = None if back == TEST_OBJECT else "compare"
    except Exception as exc:  # noqa: BLE001 — the failure is the answer
        m = re.search(r"\((\d{3})\)", str(exc))
        detail = f"HTTP {m.group(1)}" if m else type(exc).__name__
    # A refused write left nothing; one that timed out may have.
    if step == "write" and detail and detail.startswith("HTTP "):
        return {"ok": False, "step": step, "detail": detail, "cleaned": True}
    try:
        cleaned = bool(await asyncio.wait_for(storage.delete(bucket, key), STORAGE_STEP_S))
    except Exception as exc:  # noqa: BLE001
        cleaned = False
        detail = detail or type(exc).__name__
    if step is None and not cleaned:
        step = "delete"
    return {"ok": step is None, "step": step, "detail": detail, "cleaned": cleaned}
