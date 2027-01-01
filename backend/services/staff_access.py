"""What an employee's login may reach: the ONE place that decides it.

A business owner can give employees their own login (migration 113). Such an
account has users.role 'staff', belongs to exactly one business
(staff_members) and has one of two roles there:

  office   the daily office work: enquiries, calculations, quotes, jobs,
           projects, invoices, customers, calendar, maintenance
  worker   only the own work: /api/my-work/*

**Deny by default.** auth.get_current_user, which every route with a session
goes through, hands every account that is not a business owner or an admin
to `admit`. That lets the request pass only when the matched route
("METHOD /api/path" as the route declares it) is written below for the role.
A route that is not listed is refused, so a new route is closed to
employees until somebody puts it here on purpose
(tests/test_staff_access.py walks every mounted route).

**Live, not from the token.** The row, the role, the owner's account and the
plan are read on every request. Deactivating somebody or losing the plan's
team feature therefore ends the access with the next request; the token
version is raised as well, so the old session cannot come back.

Not for employees, on purpose: the plan and Abo, company settings and bank
data, invoice numbering, everything under /api/tax, exports, the staff
list, data export and erasure, admin and owner tools, account deletion.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, Request

STAFF_ROLE = "staff"
OFFICE = "office"
WORKER = "worker"
ROLES = (OFFICE, WORKER)

# The own account: every employee.
OWN_ACCOUNT: frozenset[str] = frozenset({
    "GET /api/auth/me",
    "POST /api/auth/change-password",
    "POST /api/auth/logout-all",
    "PATCH /api/auth/language",
})

# The own work (routes/my_work_routes.py): only jobs assigned to the caller,
# never a price, quote or invoice. Office staff can be assigned too.
MY_WORK: frozenset[str] = frozenset({
    "GET /api/my-work",
    "GET /api/my-work/jobs/{job_id}",
    "PATCH /api/my-work/jobs/{job_id}/tasks/{task_id}",
    "POST /api/my-work/jobs/{job_id}/diary",
    "GET /api/my-work/jobs/{job_id}/photos",
    "POST /api/my-work/jobs/{job_id}/photos",
    "POST /api/my-work/jobs/{job_id}/timer/start",
    "POST /api/my-work/timer/stop",
    "GET /api/my-work/time",
    "POST /api/my-work/jobs/{job_id}/time",
    "PATCH /api/my-work/time/{log_id}",
    "DELETE /api/my-work/time/{log_id}",
})

WORKER_ROUTES: frozenset[str] = OWN_ACCOUNT | MY_WORK

OFFICE_ROUTES: frozenset[str] = WORKER_ROUTES | frozenset({
    # Customers (not the CSV import and export)
    "GET /api/customers",
    "POST /api/customers",
    "GET /api/customers/figures",
    "GET /api/customers/{customer_id}",
    "PATCH /api/customers/{customer_id}",
    "DELETE /api/customers/{customer_id}",
    "GET /api/customers/{customer_id}/activity",
    "POST /api/customers/{customer_id}/check-vat",
    # Enquiries
    "GET /api/jobs/leads",
    "GET /api/jobs/leads/counts",
    "GET /api/jobs/{job_id}/inquiry",
    "POST /api/jobs/{job_id}/seen",
    "POST /api/jobs/{job_id}/decline",
    "POST /api/jobs/{job_id}/reopen",
    "POST /api/jobs/{job_id}/spam",
    "POST /api/jobs/{job_id}/unspam",
    "POST /api/jobs/{job_id}/merge-customer",
    # Jobs, projects and the calendar
    "GET /api/jobs",
    "GET /api/jobs/counts",
    "GET /api/jobs/schedule",
    "GET /api/jobs/appointments",
    "PATCH /api/jobs/{job_id}/schedule",
    "POST /api/jobs",
    "POST /api/jobs/from-lead",
    "GET /api/jobs/{job_id}",
    "PATCH /api/jobs/{job_id}",
    "PUT /api/jobs/{job_id}/project",
    "PATCH /api/jobs/{job_id}/status",
    "DELETE /api/jobs/{job_id}",
    "POST /api/jobs/{job_id}/rotate-share-token",
    "GET /api/jobs/{job_id}/tasks",
    "POST /api/jobs/{job_id}/tasks",
    "PATCH /api/jobs/{job_id}/tasks/{task_id}",
    "DELETE /api/jobs/{job_id}/tasks/{task_id}",
    "GET /api/jobs/{job_id}/materials",
    "GET /api/jobs/{job_id}/materials/calculated",
    "POST /api/jobs/{job_id}/materials/calculated",
    "POST /api/jobs/{job_id}/materials",
    "PATCH /api/jobs/{job_id}/materials/{material_id}",
    "DELETE /api/jobs/{job_id}/materials/{material_id}",
    "GET /api/jobs/{job_id}/diary",
    "POST /api/jobs/{job_id}/diary",
    "PATCH /api/jobs/{job_id}/diary/{entry_id}",
    "DELETE /api/jobs/{job_id}/diary/{entry_id}",
    "POST /api/jobs/{job_id}/timer/start",
    "POST /api/jobs/{job_id}/timer/stop",
    "POST /api/jobs/{job_id}/time-logs",
    "GET /api/jobs/{job_id}/time-logs",
    "GET /api/jobs/{job_id}/documents",
    "POST /api/jobs/{job_id}/documents",
    "PATCH /api/jobs/{job_id}/documents/{doc_id}",
    "DELETE /api/jobs/{job_id}/documents/{doc_id}",
    "GET /api/jobs/{job_id}/change-orders",
    "POST /api/jobs/{job_id}/change-orders",
    "PATCH /api/jobs/{job_id}/change-orders/{co_id}",
    "POST /api/jobs/{job_id}/change-orders/{co_id}/send",
    "DELETE /api/jobs/{job_id}/change-orders/{co_id}",
    "POST /api/jobs/{job_id}/abnahme",
    "GET /api/jobs/{job_id}/overview",
    "POST /api/jobs/{job_id}/sub-invite",
    "POST /api/jobs/{job_id}/sub-revoke",
    "GET /api/jobs/{job_id}/export-pdf",
    "GET /api/timer",
    "GET /api/pm/templates",
    "POST /api/pm/templates",
    "POST /api/pm/templates/from-project/{job_id}",
    "DELETE /api/pm/templates/{template_id}",
    "POST /api/pm/templates/{template_id}/apply/{job_id}",
    "GET /api/pm/barcode-lookup",
    "GET /api/calendar/holidays",
    "GET /api/calendar/settings",
    "GET /api/weather",
    # Who is on which job (not the staff list itself)
    "GET /api/assignments",
    "GET /api/assignments/people",
    "POST /api/assignments",
    "DELETE /api/assignments/{assignment_id}",
    # Files of jobs (routes/upload_routes: only what office staff may open)
    "POST /api/uploads",
    "POST /api/uploads/file",
    "GET /api/uploads/signed",
    "DELETE /api/uploads",
    # Calculations
    "GET /api/estimate/catalogue",
    "GET /api/estimate/jobs",
    "GET /api/estimate/jobs/{job_key}",
    "POST /api/estimate",
    "GET /api/estimate/packages",
    "POST /api/estimate/package",
    "POST /api/estimate/materials",
    "POST /api/estimate/versions",
    "POST /api/estimate/compare",
    "POST /api/estimate/save",
    "GET /api/estimate/accuracy",
    "POST /api/estimate/quote",
    "POST /api/estimate/quote/multi",
    "POST /api/estimate/quote/{quote_id}/append",
    "POST /api/estimate/change-order",
    "GET /api/calc/drafts",
    "PUT /api/calc/drafts/{draft_id}",
    "DELETE /api/calc/drafts/{draft_id}",
    "GET /api/calc/packages",
    "POST /api/calc/packages",
    "POST /api/calc/packages/{package_id}/used",
    "DELETE /api/calc/packages/{package_id}",
    "GET /api/templates",
    "GET /api/templates/{template_id}",
    "GET /api/templates/{template_id}/preview",
    "POST /api/templates/{template_id}/apply",
    # What the calculation and the documents read of the business: name,
    # address, tax status, trades, prices. Read only, and without the bank
    # data and proofs (routes/profile_routes.OFFICE_FIELDS).
    "GET /api/profile",
    "GET /api/profile/pro",
    "GET /api/profile/pro/skonto",
    "GET /api/profile/pro/rates",
    "GET /api/profile/trades",
    # Quotes
    "GET /api/quotes",
    "POST /api/quotes",
    "POST /api/quotes/tiered",
    "GET /api/quotes/{quote_id}",
    "PUT /api/quotes/{quote_id}/lines",
    "PATCH /api/quotes/{quote_id}",
    "POST /api/quotes/{quote_id}/duplicate",
    "POST /api/quotes/{quote_id}/revise",
    "GET /api/quotes/{quote_id}/pdf",
    "POST /api/quotes/{quote_id}/send",
    "POST /api/quotes/{quote_id}/accept",
    "POST /api/quotes/{quote_id}/convert",
    "POST /api/quotes/{quote_id}/reject",
    "POST /api/quotes/{quote_id}/reopen",
    "DELETE /api/quotes/{quote_id}",
    "POST /api/quotes/expire-stale",
    # Opening the customer's page of an own job is a preview, not the
    # customer reading it (quote_routes._is_own_preview).
    "GET /api/portal/{share_token}",
    # Invoices (not the archive export)
    "GET /api/jobs/{job_id}/invoice-preview",
    "POST /api/jobs/{job_id}/complete",
    "POST /api/jobs/{job_id}/draft-invoice",
    "GET /api/jobs/{job_id}/payment-plan",
    "POST /api/jobs/{job_id}/abschlag-invoice",
    "GET /api/invoices",
    "GET /api/invoices/overdue",
    "GET /api/invoices/stats",
    "GET /api/invoices/cashflow",
    "GET /api/invoices/{invoice_id}/reminders",
    "POST /api/invoices/{invoice_id}/reminders",
    "DELETE /api/invoices/{invoice_id}/reminders/{reminder_id}",
    "POST /api/invoices",
    "POST /api/invoices/{invoice_id}/mark-paid",
    "GET /api/invoices/{invoice_id}",
    "PATCH /api/invoices/{invoice_id}",
    "DELETE /api/invoices/{invoice_id}",
    "GET /api/invoices/{invoice_id}/readiness",
    "PUT /api/invoices/{invoice_id}/lines",
    "POST /api/invoices/{invoice_id}/issue",
    "POST /api/invoices/{invoice_id}/storno",
    "POST /api/invoices/{invoice_id}/payments",
    "POST /api/invoices/{invoice_id}/refunds",
    "DELETE /api/invoices/{invoice_id}/payments/{payment_id}",
    "GET /api/invoices/{invoice_id}/pdf",
    "GET /api/invoices/{invoice_id}/einvoice/{fmt}.xml",
    # Mailing a document
    "GET /api/documents/{kind}/{doc_id}/email",
    "POST /api/documents/{kind}/{doc_id}/email/preview",
    "POST /api/documents/{kind}/{doc_id}/email",
    "GET /api/documents/{kind}/{doc_id}/deliveries",
    # Maintenance contracts
    "GET /api/recurring",
    "POST /api/recurring",
    "GET /api/recurring/suggest",
    "GET /api/recurring/{contract_id}",
    "PATCH /api/recurring/{contract_id}",
    "GET /api/recurring/{contract_id}/billing",
    "POST /api/recurring/{contract_id}/billing/drafts",
    "POST /api/recurring/{contract_id}/billing/periods/{period_id}/redraft",
    "DELETE /api/recurring/{contract_id}/billing/terms/{term_id}",
    "GET /api/recurring/{contract_id}/overview.pdf",
    "GET /api/recurring/{contract_id}/visits",
    "POST /api/recurring/{contract_id}/generate",
    # Following up: visits to agree on, review requests (migration 114)
    "POST /api/recurring/{contract_id}/visits/{job_id}/confirm",
    "GET /api/followups",
    "GET /api/jobs/{job_id}/review-request",
    "POST /api/jobs/{job_id}/review-request",
    # Wholesalers' article catalogues: looking an article up for a quote or a
    # job. Importing, discounts and deleting are the owner's.
    "GET /api/catalogs",
    "GET /api/catalogs/search",
    # The AI quote draft, once the owner has agreed to it for the business.
    "GET /api/ai-quote",
    "POST /api/ai-quote/draft",
    # The own bell
    "GET /api/notifications",
    "PATCH /api/notifications/read-all",
    "PATCH /api/notifications/{notification_id}/read",
    "DELETE /api/notifications",
})

ROUTES: dict[str, frozenset[str]] = {OFFICE: OFFICE_ROUTES, WORKER: WORKER_ROUTES}

NOT_ALLOWED = "Dafür hat Ihr Zugang keine Berechtigung. Bitte wenden Sie sich an Ihren Betrieb."
ENDED = "Ihr Zugang ist nicht mehr aktiv. Bitte wenden Sie sich an Ihren Betrieb."

OTHER_ACCOUNT = "Diese Einträge gehören zu einem anderen Zugang."


def allowed(role: Optional[str], method: str, path: Optional[str]) -> bool:
    """The decision. An unknown role or an unmatched route: no."""
    return bool(path) and f"{method.upper()} {path}" in ROUTES.get(role or "", frozenset())


async def member_of(user_id: str) -> Optional[dict]:
    """The caller's place in the business, or None when the access has ended:
    no such row, not active, the owner's account deleted or suspended, or a
    plan without the team feature."""
    from db import pg
    from services import plan_guard
    row = await pg.fetchrow(
        "select s.id::text as id, s.pro_id::text as pro_id, s.role, s.display_name as name, "
        "       s.color, coalesce(nullif(p.business_name, ''), 'Betrieb') as business_name "
        "  from staff_members s join pro_profiles p on p.id = s.pro_id "
        "  join users o on o.id = p.user_id "
        " where s.user_id = $1::uuid and s.active and s.accepted_at is not null "
        "   and o.deleted_at is null and not coalesce(o.banned, false)", str(user_id))
    if not row or row["role"] not in ROLES:
        return None
    eff = await plan_guard.effective_for(
        row["pro_id"], await plan_guard.owner_is_admin(row["pro_id"]))
    return dict(row) if eff.feature("team") else None


async def admit(request: Request, user: dict) -> None:
    """Let the request pass, or refuse it: 401 when the access has ended (so
    the app signs out), 403 for a route that is not theirs. Sets
    user["staff"], which routes/_pro.require_pro_id and /api/my-work read."""
    if user.get("role") != STAFF_ROLE:
        raise HTTPException(403, NOT_ALLOWED)
    member = await member_of(user["id"])
    if not member:
        raise HTTPException(401, ENDED)
    path = getattr(request.scope.get("route"), "path", None)
    if not allowed(member["role"], request.method, path):
        raise HTTPException(403, NOT_ALLOWED)
    user["staff"] = member


# ── files office staff may open (routes/upload_routes) ─────────────────

def office_may_open(bucket: str, key: str, *, delete: bool = False) -> bool:
    """A file of a job, and the logo that is on every document. Not what lies
    in the business's folder without a job: the trade licence and other
    proofs, receipts of expenses, export files. `key` is normalised and
    already known to belong to the business (pro_id/...)."""
    if bucket in ("job-photos", "signatures"):
        return True
    if bucket == "logos":
        return not delete
    return bucket in ("documents", "receipts") and key.count("/") >= 2
