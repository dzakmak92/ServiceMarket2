"""Plans, the trial and what each one allows: the one source of truth.

Pure: no database, no FastAPI, no clock of its own (every decision takes
`now`). The routes and services/plan_guard.py only ask it; nothing else
decides what a plan permits.

The plans are the software items of the owner catalogue
(backend/data/owner_catalog.json, group "software" and "pakete"); their
names, prices, terms and includes/excludes are read from the catalogue by
services/plan_catalog.py, never written here. What is fixed here is the
behaviour the owner decided for go-live package P5:

* explorer (the trial): 30 days from setting up the business (onboarding
  makes its profile), everything in Team plus the
  website widget, at most 10 existing documents per section.
* solo: no Projekte, no team features, no widget.
* team: solo plus Projekte and team features, no widget.
* solo_plus / team_plus: solo / team plus the widget.
* trial ended (or a plan ended) without a plan: read-only, apart from the
  never-limited list below.
* admin users (auth.is_admin) are never limited in anything.

Statuses as stored on pro_profiles (migration 098): 'trial' (plan
explorer, until trial_ends_at), 'active' (a paid plan, activated by an
admin), 'ended' (ended by an admin). A trial past trial_ends_at is
effectively 'ended' without anything writing it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

TRIAL_PLAN = "explorer"
PAID_PLANS = ("solo", "team", "solo_plus", "team_plus")
PLANS = (TRIAL_PLAN, *PAID_PLANS)
STATUSES = ("trial", "active", "ended")

TRIAL_DAYS = 30
TRIAL_LIMIT = 10
# Held enquiries of a business without a plan are deleted this long after
# its trial (or plan) ended.
HELD_PURGE_DAYS = 30
# Most days an admin may extend a trial by in one step.
MAX_EXTEND_DAYS = 365

# The sections counted in the trial, in the order the app shows them.
SECTIONS = ("kalkulationen", "angebote", "auftraege", "projekte",
            "rechnungen", "wartung", "ausgaben", "anfragen")
SECTION_LABELS_DE = {
    "kalkulationen": "Kalkulationen", "angebote": "Angebote", "auftraege": "Aufträge",
    "projekte": "Projekte", "rechnungen": "Rechnungen", "wartung": "Wartungsverträge",
    "ausgaben": "Ausgaben", "anfragen": "Anfragen",
}

FEATURES = ("projects", "team", "widget")
FEATURE_LABELS_DE = {
    "projects": "Projekte", "team": "Team-Funktionen (Mitarbeiter)",
    "widget": "Der Anfragen-Rechner auf der Website",
}

# The plan matrix. `limits` None: no count limit.
MATRIX: dict[str, dict] = {
    "explorer":  {"projects": True,  "team": True,  "widget": True,
                  "limits": {s: TRIAL_LIMIT for s in SECTIONS}},
    "solo":      {"projects": False, "team": False, "widget": False, "limits": None},
    "team":      {"projects": True,  "team": True,  "widget": False, "limits": None},
    "solo_plus": {"projects": False, "team": False, "widget": True,  "limits": None},
    "team_plus": {"projects": True,  "team": True,  "widget": True,  "limits": None},
}

# Which section needs which feature to be created at all.
SECTION_FEATURE = {"projekte": "projects"}


def job_section(mode: Optional[str], enquiry: bool, visit: bool) -> Optional[str]:
    """The one section a job is counted in. A Wartung visit (made by its
    contract) in none; a project in Projekte, however it was made; an
    incoming or captured enquiry in Anfragen; every other job, whatever its
    mode says, in Aufträge."""
    if visit:
        return None
    if mode == "project":
        return "projekte"
    return "anfragen" if enquiry else "auftraege"


def plans_with(feature: str) -> list[str]:
    """The paid plans that include a feature, in catalogue order."""
    return [p for p in PAID_PLANS if MATRIX[p][feature]]


# ── state ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class State:
    """A business's plan as stored, plus whether the caller is an admin."""
    plan: str = TRIAL_PLAN
    status: str = "trial"
    trial_ends_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    admin: bool = False


@dataclass(frozen=True)
class Effective:
    plan: str
    status: str                       # trial | active | ended, as it is now
    read_only: bool
    unlimited: bool                   # an admin
    days_left: Optional[int]          # trial only
    ended_since: Optional[datetime]   # when the trial or plan ended
    # "trial" when what ended was the trial, "plan" when it was a paid plan
    # (an admin ended it); None while nothing has ended.
    ended_kind: Optional[str] = None

    def feature(self, name: str) -> bool:
        if self.unlimited:
            return True
        if self.status == "ended":
            return False
        return bool(MATRIX.get(self.plan, {}).get(name))

    def limit(self, section: str) -> Optional[int]:
        if self.unlimited or self.status != "trial":
            return None
        limits = MATRIX.get(self.plan, {}).get("limits")
        return None if not limits else limits.get(section)


def trial_end(signed_up_at: datetime) -> datetime:
    return signed_up_at + timedelta(days=TRIAL_DAYS)


def effective(state: State, now: datetime) -> Effective:
    plan = state.plan if state.plan in PLANS else TRIAL_PLAN
    status = state.status if state.status in STATUSES else "trial"
    ended_since: Optional[datetime] = None
    days_left: Optional[int] = None
    if status == "active" and plan not in PAID_PLANS:
        # Not a state the database allows; read it as the trial it must be.
        status = "trial"
    if status == "trial":
        end = state.trial_ends_at
        if end is not None and now >= end:
            status, ended_since = "ended", end
        else:
            days_left = (max(0, math.ceil((end - now).total_seconds() / 86400))
                         if end is not None else TRIAL_DAYS)
    elif status == "ended":
        ended_since = state.ended_at or state.trial_ends_at
    ended_kind = None
    if status == "ended":
        ended_kind = "plan" if plan in PAID_PLANS else "trial"
    return Effective(plan=plan, status=status,
                     read_only=(status == "ended" and not state.admin),
                     unlimited=bool(state.admin), days_left=days_left,
                     ended_since=ended_since, ended_kind=ended_kind)


# ── decisions ──────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Refusal:
    """Why something is refused: the 402 body (`body()`)."""
    code: str                     # plan_limit | plan_feature | plan_required
    section: Optional[str] = None
    feature: Optional[str] = None
    limit: Optional[int] = None
    used: Optional[int] = None
    ended: Optional[str] = None   # plan_required: "trial" or "plan" (Effective.ended_kind)

    def body(self) -> dict:
        out: dict = {"code": self.code, "detail": message_de(self), "plan_page": "/billing"}
        if self.section is not None:
            out["section"] = self.section
        if self.feature is not None:
            out["feature"] = self.feature
            out["plans"] = plans_with(self.feature)
        if self.limit is not None:
            out["limit"] = self.limit
        if self.used is not None:
            out["used"] = self.used
        if self.ended is not None:
            out["ended"] = self.ended
        return out


def message_de(r: Refusal) -> str:
    if r.code == "plan_limit":
        label = SECTION_LABELS_DE.get(r.section or "", r.section or "")
        return (f"In der Testphase sind bis zu {r.limit} {label} möglich; {r.used} sind angelegt. "
                "Wählen Sie einen Plan, um weitere anzulegen.")
    if r.code == "plan_feature":
        label = FEATURE_LABELS_DE.get(r.feature or "", r.feature or "")
        verb = "ist" if r.feature == "widget" else "sind"
        return f"{label} {verb} in Ihrem Plan nicht enthalten."
    what = "Ihr Plan ist beendet" if r.ended == "plan" else "Ihre Testphase ist beendet"
    return (f"{what}. Sie können alles ansehen und exportieren; "
            "zum Anlegen und Bearbeiten wählen Sie einen Plan.")


def can_create(eff: Effective, section: str, used: int) -> Optional[Refusal]:
    """None when the next document of `section` may be created."""
    if section not in SECTIONS:
        raise ValueError(f"unknown section {section!r}")
    if eff.unlimited:
        return None
    if eff.read_only:
        return Refusal("plan_required", section=section, ended=eff.ended_kind)
    feat = SECTION_FEATURE.get(section)
    if feat and not eff.feature(feat):
        return Refusal("plan_feature", section=section, feature=feat)
    limit = eff.limit(section)
    if limit is not None and used >= limit:
        return Refusal("plan_limit", section=section, limit=limit, used=used)
    return None


def can_use(eff: Effective, feature: str) -> Optional[Refusal]:
    """None when the feature may be used (written to); reading never asks."""
    if feature not in FEATURES:
        raise ValueError(f"unknown feature {feature!r}")
    if eff.unlimited:
        return None
    if eff.read_only:
        return Refusal("plan_required", feature=feature, ended=eff.ended_kind)
    return None if eff.feature(feature) else Refusal("plan_feature", feature=feature)


def enquiry_route(eff: Effective, used: int) -> str:
    """A website enquiry (calculator or contact form): 'accept' or 'hold'.

    Held: past the trial's limit, after the trial ended without a plan, or
    on a plan without the widget. The visitor is told the same either way;
    that is the caller's business, not this module's."""
    if eff.unlimited:
        return "accept"
    if eff.read_only or not eff.feature("widget"):
        return "hold"
    limit = eff.limit("anfragen")
    if limit is not None and used >= limit:
        return "hold"
    return "accept"


def releases_on(old: Effective, new: Effective) -> bool:
    """Activating a plan releases every held enquiry at once."""
    return new.status == "active"


def held_purge_due(eff: Effective, held_at: datetime, now: datetime) -> bool:
    """A held enquiry is deleted when its business has had no plan for
    HELD_PURGE_DAYS since its trial (or plan) ended: the owner's rule, and
    the only one. Never on an active plan (one without the widget keeps them
    until a plan with it releases them, or until that plan ends and the
    rule above applies), never during the trial, never for an admin."""
    if eff.unlimited or eff.status != "ended":
        return False
    since = eff.ended_since or held_at
    return now - since >= timedelta(days=HELD_PURGE_DAYS)


def usage(eff: Effective, counts: dict) -> dict:
    """{section: {used, limit}} for every section; limit None = unlimited."""
    return {s: {"used": int(counts.get(s) or 0), "limit": eff.limit(s)} for s in SECTIONS}


# ── the read-only gate ─────────────────────────────────────────────────
# A business whose trial (or plan) ended without a plan may still do these.
# Keys are "METHOD /api/path" with the path as the route declares it. A new
# mutating route is refused until it is added here on purpose; the route
# walk in tests/test_plans_db.py fails for a route in neither state.

NEVER_LIMITED: frozenset[str] = frozenset({
    # Customers
    "POST /api/customers",
    "PATCH /api/customers/{customer_id}",
    "DELETE /api/customers/{customer_id}",
    "POST /api/customers/{customer_id}/check-vat",
    # Storno (cancellation documents are never blocked)
    "POST /api/invoices/{invoice_id}/storno",
    # Recording payments
    "POST /api/invoices/{invoice_id}/payments",
    "DELETE /api/invoices/{invoice_id}/payments/{payment_id}",
    "POST /api/invoices/{invoice_id}/refunds",
    "POST /api/invoices/{invoice_id}/mark-paid",
    # Reminders on existing invoices
    "POST /api/invoices/{invoice_id}/reminders",
    "DELETE /api/invoices/{invoice_id}/reminders/{reminder_id}",
    # Sending existing documents (downloads are GETs)
    "POST /api/quotes/{quote_id}/send",
    "POST /api/jobs/{job_id}/change-orders/{co_id}/send",
    # Mailing an existing quote, invoice or reminder through the platform
    # (W2-DOCS), and its preview, which stores nothing.
    "POST /api/documents/{kind}/{doc_id}/email",
    "POST /api/documents/{kind}/{doc_id}/email/preview",
    # Looking, not writing: an opened enquiry is marked seen, stale quotes
    # read as expired, and a price is computed without storing anything.
    "POST /api/jobs/{job_id}/seen",
    "POST /api/quotes/expire-stale",
    "POST /api/estimate",
    "POST /api/estimate/compare",
    "POST /api/estimate/versions",
    "POST /api/estimate/package",
    # Settings
    "PATCH /api/profile",
    "PATCH /api/profile/pro",
    "PUT /api/profile/pro/documents/{kind}",
    "PATCH /api/profile/pro/invoice-template",
    "POST /api/profile/pro/logo",
    "DELETE /api/profile/pro/logo",
    "PUT /api/profile/pro/skonto",
    "PUT /api/profile/pro/price-index",
    "PUT /api/profile/pro/rates",
    "DELETE /api/profile/pro/rates/{key:path}",
    "POST /api/profile/trades/initial",
    "POST /api/profile/trade-requests",
    "DELETE /api/profile/trade-requests/{request_id}",
    "PUT /api/tax/datev-settings",
    "PUT /api/tax/fibu-settings",
    "PUT /api/profile/pro/invoice-number",
    # Ending an employee's access, and taking back an invitation, must always
    # work (migration 113).
    "POST /api/staff/{staff_id}/deactivate",
    "POST /api/staff/{staff_id}/remove",
    "DELETE /api/staff/{staff_id}",
    # A forgotten clock would run on until the plan is renewed; and hours
    # that are wrong may be put right.
    "POST /api/jobs/{job_id}/time-logs/{log_id}/stop",
    "PATCH /api/jobs/{job_id}/time-logs/{log_id}",
    "DELETE /api/jobs/{job_id}/time-logs/{log_id}",
    # The calendar: holiday region and feed switches, making the secret feed
    # address (the feed only reads) and revoking it, which must always work.
    "PUT /api/calendar/settings",
    "POST /api/calendar/feed",
    "DELETE /api/calendar/feed",
    "PUT /api/calculator",
    "POST /api/calculator/rotate-key",
    "POST /api/calculator/confirm-rates",
    "POST /api/uploads",
    "POST /api/uploads/file",
    "DELETE /api/uploads",
    # Hiding a photo from the customer, its caption, and removing a file.
    "PATCH /api/jobs/{job_id}/documents/{doc_id}",
    "DELETE /api/jobs/{job_id}/documents/{doc_id}",
    "PATCH /api/notifications/read-all",
    "PATCH /api/notifications/{notification_id}/read",
    "DELETE /api/notifications",
    # Data export and the GDPR routes
    "POST /api/tax/accountant-share",
    "DELETE /api/tax/accountant-share",
    # Closing a bookkeeping period only protects what exists (W3-BOOKS).
    # Opening one again stays refused: it serves an edit, and a business
    # without a plan cannot edit.
    "POST /api/tax/period-locks",
    "POST /api/privacy/data-rights-request",
    "POST /api/privacy/removal-request",
    "POST /api/privacy/removal-confirm/{token}",
    "POST /api/me/consent",
    # Withdrawing the consent to the AI quote draft always works; giving it
    # and asking for a draft need a plan (they are refused by the gate).
    "DELETE /api/ai-quote/consent",
    "PUT /api/me/marketing-prefs",
    "DELETE /api/me",
    "POST /api/me/cancel-deletion",
    "POST /api/me/purge-due",
    # Article catalogues of wholesalers: importing needs a plan, taking the
    # data out of the platform again never does.
    "DELETE /api/catalogs/{catalog_id}",
    "DELETE /api/catalogs/{catalog_id}/imports/{import_id}",
    # The plan page, and telling the platform something is wrong
    "POST /api/plan/request",
    "POST /api/feedback",
})

# Not tenant routes at all: sign-in and logout, the customer portal and the
# other public links (no business session), and the admin/owner screens
# (require_admin; an admin is never limited anyway), the scheduled jobs
# (/api/cron/, shared secret, no session), and the app's error reports
# (/api/client-errors, public: a business whose plan ended still reports a
# crash).
NOT_TENANT_PREFIXES: tuple[str, ...] = (
    "/api/auth/",
    "/api/portal/", "/api/pm/public/", "/api/site-open/", "/api/campaign-open/",
    "/api/prospector-open/", "/api/webhook/",
    "/api/admin/", "/api/owner/", "/api/privacy/admin/", "/api/cron/",
    "/api/client-errors",
    "/api/prospector", "/api/campaigns", "/api/outreach/",
)

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def route_key(method: str, path: str) -> str:
    return f"{method.upper()} {path}"


def route_allowed_when_read_only(method: str, path: str) -> bool:
    """True when the route may run for a read-only business."""
    if method.upper() in SAFE_METHODS:
        return True
    if path.startswith(NOT_TENANT_PREFIXES):
        return True
    return route_key(method, path) in NEVER_LIMITED


def can_mutate(eff: Effective, method: str, path: str) -> Optional[Refusal]:
    """The central check every mounted route passes through."""
    if eff.unlimited or not eff.read_only:
        return None
    if route_allowed_when_read_only(method, path):
        return None
    return Refusal("plan_required", ended=eff.ended_kind)


# Job-scoped routes that write to the job itself: on a project they need the
# projects feature. Drawing an invoice from a job is not editing the
# project (a downgrade must not stop billing finished work), and the
# enquiry-only routes never concern a project.
PROJECT_EXEMPT: frozenset[str] = frozenset({
    "POST /api/jobs/{job_id}/complete",
    "POST /api/jobs/{job_id}/draft-invoice",
    "POST /api/jobs/{job_id}/abschlag-invoice",
    "POST /api/jobs/{job_id}/seen",
    "POST /api/jobs/{job_id}/decline",
    "POST /api/jobs/{job_id}/reopen",
    "POST /api/jobs/{job_id}/spam",
    "POST /api/jobs/{job_id}/unspam",
    "POST /api/jobs/{job_id}/merge-customer",
    "POST /api/jobs/{job_id}/change-orders/{co_id}/send",
})


def project_scoped(method: str, path: str) -> bool:
    """A mutating route that edits a job named in its path (or a project
    template): refused on a project when the plan has no Projekte."""
    if method.upper() in SAFE_METHODS:
        return False
    if path.startswith("/api/pm/templates"):
        return True
    return "{job_id}" in path and route_key(method, path) not in PROJECT_EXEMPT
