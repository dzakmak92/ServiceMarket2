"""Where the routes meet services/plans.py: the business's stored plan, its
document counts, the central read-only gate and the 402 answer.

Routes never decide what a plan allows; they wrap the write in `creating`
(or `enquiry_slot` for a website enquiry), or call `require_feature`, which
load the facts and ask services/plans.py. `creating` counts and writes in
one transaction under a lock per business and section, so parallel
requests cannot pass a limit together. `gate` is the one dependency every mounted router runs
(api/index.py): it refuses every mutating tenant call of a business whose
trial or plan ended without a plan, except the routes plans.NEVER_LIMITED
names, and edits of a project on a plan without Projekte.

The 402 body is `{code, section?, feature?, limit?, used?, detail,
plan_page}` at the top level (api/index.py's handler for PlanRefused).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

from fastapi import Request

from auth import get_current_user_optional, id_or_legacy, is_admin
from db import pg
from services import plans

# Existing documents per section, as the business sees them in the app.
#   kalkulationen  open calculations (calc drafts the list still shows)
#   angebote       quotes, a quote with all its versions and tiers once
#   auftraege      jobs that are neither incoming enquiries nor projects
#                  nor Wartung visits (also the job an estimator quote makes)
#   projekte       jobs in project mode (also one captured as a project)
#   rechnungen     invoices, never the Storno documents
#   wartung        maintenance contracts
#   ausgaben       expenses (receipts)
#   anfragen       incoming enquiries: website calculator, contact form,
#                  captured by hand (lead_captured_at), unless it became a
#                  project; held ones are not here, and neither is spam
#                  (lead_spam_at, migration 099)
# A job is in exactly one of auftraege, projekte, anfragen, or in none (a
# Wartung visit): services/plans.job_section says which, and these match it.
SECTION_SQL = {
    "kalkulationen": "select count(*) from calc_drafts where pro_id = $1 "
                     "and updated_at > now() - interval '30 days'",
    "angebote": "select count(distinct group_id) from quotes where pro_id = $1",
    "auftraege": "select count(*) from jobs where pro_id = $1 and deleted_at is null "
                 "and mode <> 'project' and lead_captured_at is null "
                 "and recurring_contract_id is null",
    "projekte": "select count(*) from jobs where pro_id = $1 and deleted_at is null "
                "and mode = 'project'",
    "rechnungen": "select count(*) from invoices where pro_id = $1 and type <> 'storno'",
    "wartung": "select count(*) from recurring_contracts where pro_id = $1",
    "ausgaben": "select count(*) from expenses where pro_id = $1",
    "anfragen": "select count(*) from jobs where pro_id = $1 and deleted_at is null "
                "and mode <> 'project' and lead_captured_at is not null "
                "and recurring_contract_id is null and lead_spam_at is null",
}
COUNTS_SQL = "select " + ", ".join(
    f"({sql}) as {name}" for name, sql in SECTION_SQL.items())
# Before migration 099 there is no spam column.
SECTION_SQL_PRE_099 = {**SECTION_SQL, "anfragen": SECTION_SQL["anfragen"].replace(
    " and lead_spam_at is null", "")}
COUNTS_SQL_PRE_099 = "select " + ", ".join(
    f"({sql}) as {name}" for name, sql in SECTION_SQL_PRE_099.items())


async def section_sql() -> tuple[dict, str]:
    from repositories.jobs import chain_ready
    if await chain_ready():
        return SECTION_SQL, COUNTS_SQL
    return SECTION_SQL_PRE_099, COUNTS_SQL_PRE_099

STATE_COLUMNS = ("p.id::text as pro_id, p.plan, p.plan_status, p.trial_ends_at, "
                 "p.plan_ended_at, p.plan_activated_at")


_ready = False


async def ready() -> bool:
    """Whether migration 098 is applied. Code deployed before the migration
    must not turn every save into a 500: until the plan tables exist,
    nothing is limited (DEPLOY.md: apply 098 with the deploy)."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval("select to_regclass('held_enquiries') is not null"))
        except Exception:  # noqa: BLE001 — no database: the route's own query answers
            return False
    return _ready


class PlanRefused(Exception):
    """Answered 402 with refusal.body() (api/index.py)."""

    def __init__(self, refusal: plans.Refusal):
        super().__init__(refusal.code)
        self.refusal = refusal


def now() -> datetime:
    return datetime.now(timezone.utc)


def state_of(row: dict, admin: bool = False) -> plans.State:
    return plans.State(plan=row.get("plan") or plans.TRIAL_PLAN,
                       status=row.get("plan_status") or "trial",
                       trial_ends_at=row.get("trial_ends_at"),
                       ended_at=row.get("plan_ended_at"), admin=admin)


async def row_for(pro_id: str) -> Optional[dict]:
    return await pg.fetchrow(f"select {STATE_COLUMNS} from pro_profiles p where p.id = $1", pro_id)


async def effective_for(pro_id: str, admin: bool = False) -> plans.Effective:
    row = await row_for(pro_id) or {}
    return plans.effective(state_of(row, admin), now())


async def owner_is_admin(pro_id: str) -> bool:
    """The business belongs to an admin (the owner works in the app as a pro)."""
    u = await pg.fetchrow(
        "select u.role, u.email::text as email, u.is_email_verified from pro_profiles p "
        "join users u on u.id = p.user_id where p.id = $1", pro_id)
    return is_admin(dict(u)) if u else False


async def _unlimited(user: dict, pro_id: str) -> bool:
    """Whether the plan limits nothing for this caller: an admin's business,
    also when an employee of it is the one working in it."""
    return await owner_is_admin(pro_id) if user.get("staff") else is_admin(user)


async def count(pro_id: str, section: str) -> int:
    sql, _ = await section_sql()
    return int(await pg.fetchval(sql[section], pro_id) or 0)


async def counts(pro_id: str) -> dict:
    row = await pg.fetchrow((await section_sql())[1], pro_id) or {}
    return {s: int(row.get(s) or 0) for s in plans.SECTIONS}


# ── what routes call ───────────────────────────────────────────────────

async def _lock(pro_id: str, section: str) -> None:
    """Serialise counting and creating one section of one business. Held
    until the enclosing pg.bound_transaction() commits."""
    await pg.execute("select pg_advisory_xact_lock(hashtext($1))", f"plan:{pro_id}:{section}")


@asynccontextmanager
async def creating(user: dict, pro_id: str, *sections: str) -> AsyncIterator[None]:
    """Check, then create, as one step:

        async with plan_guard.creating(user, pro_id, "ausgaben"):
            return await repo.create(...)

    Raises PlanRefused unless the next document of every named section may
    be made. Where a section is counted (the trial), the count and the
    writes inside the block run in one transaction under a lock per
    business and section, so parallel requests cannot all count 9 and all
    create the 10th. Sections that are None or empty are skipped."""
    wanted = tuple(dict.fromkeys(s for s in sections if s))
    if not wanted or not await ready():
        yield
        return
    eff = await effective_for(pro_id, await _unlimited(user, pro_id))
    counted = sorted(s for s in wanted if eff.limit(s) is not None)
    if eff.unlimited or not counted:
        for section in wanted:
            refusal = plans.can_create(eff, section, 0)
            if refusal:
                raise PlanRefused(refusal)
        yield
        return
    async with pg.bound_transaction():
        for section in counted:           # sorted: two sections never deadlock
            await _lock(pro_id, section)
        for section in wanted:
            used = await count(pro_id, section) if section in counted else 0
            refusal = plans.can_create(eff, section, used)
            if refusal:
                raise PlanRefused(refusal)
        yield


async def require_create(user: dict, pro_id: str, section: str) -> None:
    """Raise PlanRefused unless the next document of `section` may be made.
    A check only: where the document is then written, use `creating`."""
    async with creating(user, pro_id, section):
        pass


async def job_section(pro_id: str, job_id: str, new_mode: Optional[str]) -> Optional[str]:
    """The section a job joins when its mode becomes `new_mode`, or None when
    it stays in the one it is counted in (services/plans.job_section)."""
    if not new_mode:
        return None
    row = await pg.fetchrow(
        "select mode::text as mode, lead_captured_at is not null as enquiry, "
        "recurring_contract_id is not null as visit from jobs "
        "where id::text = $1 and pro_id = $2 and deleted_at is null", str(job_id), pro_id)
    if not row:
        return None
    before = plans.job_section(row["mode"], row["enquiry"], row["visit"])
    after = plans.job_section(new_mode, row["enquiry"], row["visit"])
    return after if after != before else None


async def require_feature(user: dict, pro_id: str, feature: str) -> None:
    if not await ready():
        return
    eff = await effective_for(pro_id, await _unlimited(user, pro_id))
    refusal = plans.can_use(eff, feature)
    if refusal:
        raise PlanRefused(refusal)


@asynccontextmanager
async def enquiry_slot(pro_id: str) -> AsyncIterator[tuple[str, Optional[str]]]:
    """`enquiry_route` and the writing of the enquiry (lead or held) as one
    step, under the same lock per business as the Anfragen of `creating`:

        async with plan_guard.enquiry_slot(pro_id) as (route, reason):
            ... web_leads.hold(...) or web_leads.create(...)
    """
    if not await ready():
        yield "accept", None
        return
    async with pg.bound_transaction():
        await _lock(pro_id, "anfragen")
        yield await enquiry_route(pro_id)


async def enquiry_route(pro_id: str) -> tuple[str, Optional[str]]:
    """('accept', None) or ('hold', reason) for a website enquiry to this
    business. reason: trial_limit | no_plan | no_widget."""
    if not await ready():
        return "accept", None
    eff = await effective_for(pro_id, await owner_is_admin(pro_id))
    used = await count(pro_id, "anfragen") if eff.limit("anfragen") is not None else 0
    route = plans.enquiry_route(eff, used)
    if route == "accept":
        return route, None
    if eff.read_only:
        return route, "no_plan"
    if not eff.feature("widget"):
        return route, "no_widget"
    return route, "trial_limit"


# ── the central gate ───────────────────────────────────────────────────

async def _caller(request: Request) -> Optional[tuple[dict, str, dict]]:
    """(user, pro_id, plan row) of a signed-in tradesperson, or of an
    employee with the business they work for, else None."""
    user = await get_current_user_optional(request)
    if user and user.get("staff"):
        row = await row_for(user["staff"]["pro_id"])
        return (user, row["pro_id"], row) if row else None
    if not user or user.get("role") != "tradesperson":
        return None
    row = await pg.fetchrow(
        f"select {STATE_COLUMNS} from pro_profiles p join users u on u.id = p.user_id "
        "where u.id = $1 or u.legacy_id = $2 limit 1", *id_or_legacy(user["_id"]))
    if not row:
        return None
    return user, row["pro_id"], row


async def gate(request: Request) -> None:
    """Router dependency (api/index.py): one check for every mounted route."""
    method = request.method.upper()
    if method in plans.SAFE_METHODS:
        return
    route = request.scope.get("route")
    path = getattr(route, "path", None) or request.url.path
    if path.startswith(plans.NOT_TENANT_PREFIXES):
        return
    if not await ready():
        return
    caller = await _caller(request)
    if not caller:
        return          # not a business session: the route's own guard answers
    user, pro_id, row = caller
    eff = plans.effective(state_of(row, await _unlimited(user, pro_id)), now())
    refusal = plans.can_mutate(eff, method, path)
    if refusal:
        raise PlanRefused(refusal)
    if eff.feature("projects") or not plans.project_scoped(method, path):
        return
    if path.startswith("/api/pm/templates"):
        raise PlanRefused(plans.Refusal("plan_feature", feature="projects"))
    job_id = request.path_params.get("job_id")
    if job_id and await pg.fetchval(
            "select 1 from jobs where id::text = $1 and pro_id = $2 and mode = 'project'",
            str(job_id), pro_id):
        raise PlanRefused(plans.Refusal("plan_feature", section="projekte", feature="projects"))


# ── held enquiries: the nightly purge ──────────────────────────────────

async def purge_held() -> int:
    """Delete the held enquiries plans.held_purge_due says are due. For the
    nightly held_enquiries job (services/cron_jobs, /api/cron/held_enquiries)."""
    rows = await pg.fetch(
        f"select {STATE_COLUMNS}, h.id::text as held_id, h.received_at "
        "from held_enquiries h join pro_profiles p on p.id = h.pro_id")
    if not rows:
        return 0
    t = now()
    admins: dict[str, bool] = {}
    due = []
    for r in rows:
        if r["pro_id"] not in admins:
            admins[r["pro_id"]] = await owner_is_admin(r["pro_id"])
        eff = plans.effective(state_of(r, admins[r["pro_id"]]), t)
        if plans.held_purge_due(eff, r["received_at"], t):
            due.append(r["held_id"])
    if not due:
        return 0
    return int(await pg.fetchval(
        "with d as (delete from held_enquiries where id::text = any($1::text[]) returning 1) "
        "select count(*) from d", due) or 0)
