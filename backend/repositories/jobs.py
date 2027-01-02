"""The Job spine.

Replaces both the marketplace `jobs` collection and `pm_projects`. `mode`
decides how much surface a job shows:

  simple     customer + quote + invoice. The Montage/emergency loop.
  project    the full PM toolkit — tasks, materials, diary, milestones.
  recurring  a visit generated from a service contract.

Like customers, every accessor is pro-scoped by construction.
"""
from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Any, Optional

from db import pg
from repositories import customers as customers_repo
from repositories import ownership
from repositories.invoices import RECEIVABLE_SQL

# What an agreed Nachtrag adds to a job, gross, each to the cent. `invoiced`
# ones stay in: they are part of what the customer pays for the job.
CHANGES_GROSS = ("(select coalesce(sum(round(co.net_amount * (1 + co.vat_rate / 100), 2)), 0) "
                 "from change_orders co where co.job_id = j.id "
                 "and co.status in ('approved', 'invoiced'))")


def with_order_value(job):
    """`order_value`: the agreed amount plus the approved Nachträge (gross).
    None while nothing is agreed, like contract_amount."""
    if job is None:
        return None
    job = dict(job)
    total = Decimal(job.get("contract_amount") or 0) + Decimal(job.get("changes_gross") or 0)
    job["order_value"] = total if total else None
    return job


WRITABLE = {
    "customer_id", "mode", "status", "title", "description", "category",
    "site_address", "site_postal_code", "site_city", "site_country",
    "site_lat", "site_lng", "site_access_note",
    "source", "source_ref", "lead_captured_at", "urgency",
    "scheduled_start", "scheduled_end", "contract_amount", "notes",
    "recurring_contract_id", "visit_date",
    # Shown at the top of the customer's link (migration 065).
    "customer_status_note",
}

# Which statuses may follow which. Enforced here rather than in the DB so the
# API can return a useful message instead of a constraint violation.
TRANSITIONS: dict[str, set[str]] = {
    "lead":        {"quoted", "accepted", "cancelled"},
    "quoted":      {"accepted", "cancelled", "lead"},
    "accepted":    {"scheduled", "in_progress", "cancelled"},
    "scheduled":   {"in_progress", "cancelled", "accepted"},
    "in_progress": {"completed", "cancelled"},
    "completed":   {"invoiced", "in_progress"},
    "invoiced":    {"closed"},
    "closed":      set(),
    "cancelled":   set(),
}


# Where a job stands once its paperwork has moved. Run on every event that
# can change the answer — invoice issued, Storno, payment recorded or
# removed, Nachtrag sent or decided — inside that event's transaction.
#
# A job billed without a quote stayed `completed` for ever: `/complete` only
# moves it to `invoiced` when the draft it draws up already has positions,
# and a phone job's draft is empty until the pro fills it in. Nothing on
# issue or payment touched the job again, so a paid job sat under "Fertig –
# Rechnung erstellen" inviting a second invoice for the same work.
#
#   billed  a standard or Schlussrechnung is issued and not cancelled. An
#           Abschlag bills part of the job and leaves the rest open, so it
#           does not count; a Storno cancels, so it does not either.
#   owed    any invoice on the job still has money outstanding
#           (invoices.RECEIVABLE_SQL — the definition every "offen" uses).
#   pending a Nachtrag is with the customer (sent) or agreed and not yet
#           billed (approved). The job is not finished with: a closed job's
#           portal takes no decisions (decisions.CLOSED_JOB), so closing it
#           would leave the customer unable to approve the extra.
#
#   billed, nothing owed or pending → closed
#   billed, money owed or pending   → invoiced
#   not billed because a Storno cancelled the final invoice, and no draft
#   with positions waiting           → completed again, so the corrected
#                                      invoice is offered (a draft with
#                                      positions is what `invoiced` meant
#                                      before issue, quote_routes.complete_job)
#   not billed, closed, but a draft or a Nachtrag is waiting → invoiced
#   anything else                    → left as it is. A job the pro marked
#                                      invoiced by hand (billed outside the
#                                      app) is not second-guessed.
#
# Only jobs already past the work are touched: a job still in progress keeps
# its status whatever has been invoiced on it.
BILLING_STATUS_SQL = """
with s as (
  select j.id, j.status::text as status,
         exists (select 1 from invoices i
                  where i.job_id = j.id and i.type in ('standard', 'schluss')
                    and i.status <> 'draft' and i.cancelled_at is null) as billed,
         exists (select 1 from invoices i
                  where i.job_id = j.id and i.type in ('standard', 'schluss')
                    and i.status = 'draft'
                    and exists (select 1 from invoice_lines l
                                 where l.invoice_id = i.id)) as drafted,
         exists (select 1 from invoices i
                  where i.job_id = j.id and {receivable}) as owed,
         exists (select 1 from change_orders c
                  where c.job_id = j.id and c.status in ('sent', 'approved')) as pending,
         exists (select 1 from invoices i
                  where i.job_id = j.id and i.type in ('standard', 'schluss')
                    and i.cancelled_at is not null) as stornoed
    from jobs j
   where j.id = $1 and j.deleted_at is null
     and j.status in ('completed', 'invoiced', 'closed')
), t as (
  select id, status,
         case when billed and not owed and not pending then 'closed'
              when billed then 'invoiced'
              when stornoed and not drafted then 'completed'
              when status = 'closed' and (drafted or pending) then 'invoiced'
              else status end as target
    from s
)
update jobs j set status = t.target::job_status
  from t
 where j.id = t.id and t.status <> t.target
returning j.status::text as status
""".format(receivable=RECEIVABLE_SQL)


async def sync_billing_status(con, job_id) -> Optional[str]:
    """Bring a finished job's status in line with its invoices.

    `con` is the invoice event's transaction, so the job never disagrees
    with the invoice that moved it. Returns the new status, or None when
    nothing changed (or there is no job)."""
    if not job_id:
        return None
    return await con.fetchval(BILLING_STATUS_SQL, job_id)


def _clean(data: dict) -> dict:
    out = {k: v for k, v in data.items() if k in WRITABLE and v is not None}
    if "title" in out:
        out["title"] = out["title"].strip()
    return out


def new_token() -> str:
    return secrets.token_urlsafe(24)


async def _check_links(pro_id: str, payload: dict, current: Optional[dict] = None) -> None:
    await ownership.require(pro_id, **ownership.changed(
        current, customer_id=payload.get("customer_id"),
        recurring_contract_id=payload.get("recurring_contract_id")))


async def create(pro_id: str, data: dict) -> dict:
    payload = _clean(data)
    if not payload.get("title"):
        raise ValueError("Job title is required")
    await _check_links(pro_id, payload)
    payload["pro_id"] = pro_id
    payload.setdefault("share_token", new_token())

    sql, args = pg.build_insert("jobs", payload)
    job = await pg.fetchrow(sql, *args)
    if job.get("customer_id"):
        await customers_repo.refresh_rollups(str(job["customer_id"]))
    return job


async def create_from_lead(pro_id: str, lead: dict) -> dict:
    """Capture a lead in one step: resolve or create the customer, then the job.

    This is the operational meaning of riding the marketplace rather than
    competing with it. There is no MyHammer API and scraping is off the table
    (GDPR, §7 UWG, Austrian TKG), so the pro forwards, pastes or types what
    they already received and the app takes it from there.
    """
    customer_data = lead.get("customer") or {}
    customer = None
    created = False
    near = None
    if customer_data.get("name"):
        customer, created, near = await customers_repo.get_or_create(pro_id, customer_data)

    job_data = {k: v for k, v in lead.items() if k != "customer"}
    if customer:
        job_data["customer_id"] = customer["id"]
    job_data.setdefault("status", "lead")

    job = await create(pro_id, job_data)
    job = await pg.fetchrow(
        "update jobs set lead_captured_at = now() where id = $1 returning *", job["id"])
    return {"job": job, "customer": customer, "customer_created": created,
            "possible_duplicate": near}


async def get(pro_id: str, job_id: str) -> Optional[dict]:
    return await pg.fetchrow(
        "select * from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id,
    )


async def get_by_share_token(token: str) -> Optional[dict]:
    """Customer portal lookup. Deliberately NOT pro-scoped: the token is the
    credential. Callers must never expose margin, P&L or other customers."""
    return await pg.fetchrow(
        "select * from jobs where share_token = $1 and deleted_at is null", token)


async def update(pro_id: str, job_id: str, data: dict) -> Optional[dict]:
    payload = _clean(data)
    payload.pop("status", None)          # status moves through set_status()
    if not payload:
        return await get(pro_id, job_id)
    cur = await pg.fetchrow(
        "select customer_id, recurring_contract_id, scheduled_start from jobs "
        "where id = $1 and pro_id = $2 and deleted_at is null", job_id, pro_id)
    if not cur:
        return None
    await _check_links(pro_id, payload, cur)
    old_customer = str(cur["customer_id"]) if cur["customer_id"] else None
    new_customer = str(payload["customer_id"]) if payload.get("customer_id") else None
    moving = new_customer is not None and new_customer != old_customer
    if moving and old_customer:
        await _refuse_if_addressed(pro_id, job_id, old_customer)
    sql, args = pg.build_update(
        "jobs", payload, "id = $1 and pro_id = $2 and deleted_at is null", [job_id, pro_id])
    job = await pg.fetchrow(sql, *args)
    if job and cur["recurring_contract_id"] and job["scheduled_start"] \
            and job["scheduled_start"] != cur["scheduled_start"]:
        # A maintenance visit moved by hand is scheduled, no longer the
        # contract's forecast (migration 114).
        from services import visit_reminders
        if await visit_reminders.ready():
            job = await pg.fetchrow(
                "update jobs set visit_confirmed_at = now() where id = $1 and pro_id = $2 "
                "returning *", job_id, pro_id)
    if job and "mode" in payload and await chain_ready():
        # A job made a project belongs to no project itself; a project made
        # a plain job again has no Aufträge under it (migration 099).
        if payload["mode"] == "project" and job.get("project_id"):
            job = await pg.fetchrow(
                "update jobs set project_id = null where id = $1 and pro_id = $2 returning *",
                job_id, pro_id)
        elif payload["mode"] != "project":
            await pg.execute(
                "update jobs set project_id = null where project_id = $1 and pro_id = $2",
                job_id, pro_id)
    if job and moving:
        # Choosing the customer on the job card has to reach the documents
        # already drafted on it, or the quote stays "Guten Tag," with no
        # address and the invoice drafted from it cannot be issued.
        from repositories import invoices as invoices_repo
        from repositories import quotes as quotes_repo
        await quotes_repo.readdress_for_job(pro_id, job_id, new_customer)
        await invoices_repo.readdress_drafts_for_job(pro_id, job_id, new_customer)
        if old_customer:
            await customers_repo.refresh_rollups(old_customer)
    if job and job.get("customer_id"):
        await customers_repo.refresh_rollups(str(job["customer_id"]))
    return job


class CustomerLocked(PermissionError):
    """The job's customer already holds a document from it."""


async def _refuse_if_addressed(pro_id: str, job_id: str, customer_id: str) -> None:
    """A customer who was sent a quote or an invoice on this job stays its
    customer. Swapping them would leave that document addressed to one
    person on a job that now belongs to another, and an issued invoice
    cannot be readdressed at all (it is corrected by a Storno)."""
    sent = await pg.fetchval(
        "select (select count(*) from quotes where job_id = $1 and pro_id = $2 "
        "        and customer_id = $3 and status <> 'draft') "
        "     + (select count(*) from invoices where job_id = $1 and pro_id = $2 "
        "        and customer_id = $3 and status <> 'draft')",
        job_id, pro_id, customer_id)
    if int(sent or 0):
        raise CustomerLocked(
            "Dieser Kunde hat zu diesem Auftrag bereits ein Angebot oder eine "
            "Rechnung erhalten. Der Kunde kann daher nicht mehr gewechselt "
            "werden; lege für den anderen Kunden einen neuen Auftrag an.")


def allowed_transitions(job: dict) -> set[str]:
    """TRANSITIONS, plus one way out of a lost or expired job: a job that
    is cancelled only because its offers were lost or ran out (quote_outcome,
    migration 099) can still be given the order (→ accepted), as from
    'quoted'. Cancelled by hand, declined or spam it stays final."""
    out = set(TRANSITIONS.get(job["status"], set()))
    if job["status"] == "cancelled" and job.get("quote_outcome"):
        out.add("accepted")
    return out


async def set_status(pro_id: str, job_id: str, status: str) -> dict:
    job = await get(pro_id, job_id)
    if not job:
        raise LookupError("Job not found")

    current = job["status"]
    if status == current:
        return job
    allowed_next = allowed_transitions(job)
    if status not in allowed_next:
        allowed = ", ".join(sorted(allowed_next)) or "nothing"
        raise ValueError(f"Cannot move a job from '{current}' to '{status}'. Allowed: {allowed}.")

    # Stamp the milestone timestamps the first time each is reached.
    sets = "status = $3::job_status"
    if job.get("quote_outcome"):
        # Leaving a lost or expired state by hand (the order came by
        # phone): the outcome goes with it (jobs_quote_outcome_chk).
        sets += ", quote_outcome = null, quote_outcome_at = null"
    if status == "in_progress" and not job.get("started_at"):
        sets += ", started_at = now()"
    if status == "completed" and not job.get("completed_at"):
        sets += ", completed_at = now()"

    updated = await pg.fetchrow(
        f"update jobs set {sets} where id = $1 and pro_id = $2 and deleted_at is null returning *",
        job_id, pro_id, status,
    )
    if updated and updated.get("customer_id"):
        await customers_repo.refresh_rollups(str(updated["customer_id"]))
    return updated


async def lead_quoted(con, job_id) -> bool:
    """A sent quote moves its job from `lead` to `quoted` (TRANSITIONS):
    the enquiry has had its answer, so it leaves the Anfragen inbox's open
    list. Only from `lead`: a job further along keeps its status. Runs on
    the caller's connection, inside the send's transaction. True if moved."""
    assert "quoted" in TRANSITIONS["lead"]
    return bool(await con.fetchval(
        "update jobs set status = 'quoted'::job_status "
        "where id = $1 and status = 'lead' and deleted_at is null returning true",
        job_id))


# A quoted job whose offers are all over (migration 099).
#
#   live     a quote sent, seen or under negotiation, still inside its
#            validity date (or without one). A draft is not live: nobody
#            outside the business holds it; sending it makes it live.
#   won      an accepted quote.
#   lost     a quote decided against: marked "verloren" by the business or
#            declined by the customer (status 'rejected').
#   expired  a sent quote past its date (flipped to 'expired' or not yet).
#
#   dated    the job has an appointment still ahead (scheduled_end, or
#            scheduled_start, in the future): a site visit or a pencilled
#            start the business put in the calendar without confirming the
#            order (PATCH /schedule). It stays 'quoted' and in the calendar
#            until that date has passed; the business decides on it.
#
#   quoted, nothing live, won or dated, something lost → cancelled, lost
#   quoted, nothing live or won, something expired → cancelled, outcome expired
#   cancelled with an outcome, something live, won or dated again → quoted
#   cancelled with an outcome that changed (expired, then lost) → the new one
#
# Only jobs in 'quoted', or cancelled BY this rule (quote_outcome set), are
# touched: a job cancelled by hand, declined as an enquiry or marked as spam
# keeps its status. A job with no quote that ever went out stays as it is.
# A still-valid quote keeps its job 'quoted', so the customer's link can
# accept it (the portal refuses a cancelled job).
# One pass over each candidate job's quotes (a lateral aggregate) instead of
# four EXISTS probes, and the candidate set materialised once (W3
# performance). The EXISTS form had its probes copied into both the CTE and
# the UPDATE; for a business with 10 000 jobs the planner's estimate passed
# jit_above_cost, and as every call is planned afresh behind the
# transaction pooler (no statement cache, db/pg.py) the statement spent
# ~80 of its ~90 ms compiling, every time (PERFORMANCE.md). It runs
# before every Aufträge list, tile count and quote list. Same rule, same
# result: bool_or over no quotes is null, which coalesce reads as false, as
# EXISTS did (tests/test_w3_perf_db.py compares the two).
QUOTE_OUTCOME_SQL = """
with s as materialized (
  select j.id, j.status::text as status, j.quote_outcome,
         coalesce(q.won, false) as won,
         coalesce(q.live, false) as live,
         coalesce(q.lost, false) as lost,
         coalesce(q.expired, false) as expired,
         coalesce(j.scheduled_end, j.scheduled_start) > now() as dated
    from jobs j
    left join lateral (
      select bool_or(q.status = 'accepted') as won,
             bool_or(q.status in ('sent', 'viewed', 'negotiating')
                     and (q.valid_until is null or q.valid_until >= current_date)) as live,
             bool_or(q.status = 'rejected') as lost,
             bool_or(q.status = 'expired'
                     or (q.status in ('sent', 'viewed', 'negotiating')
                         and q.valid_until < current_date)) as expired
        from quotes q where q.job_id = j.id
    ) q on true
   where {scope} and j.deleted_at is null
     and (j.status = 'quoted' or (j.status = 'cancelled' and j.quote_outcome is not null))
), t as (
  select id, status, quote_outcome,
         case when won or live or coalesce(dated, false) then null
              when lost then 'lost'
              when expired then 'expired' end as outcome
    from s
)
update jobs j
   set status = case when t.outcome is null then 'quoted'::job_status
                     else 'cancelled'::job_status end,
       quote_outcome = t.outcome,
       quote_outcome_at = case when t.outcome is null then null else now() end
  from t
 where j.id = t.id
   and ((t.status = 'quoted' and t.outcome is not null)
        or (t.status = 'cancelled' and t.outcome is distinct from t.quote_outcome))
returning j.id::text as id, j.status::text as status, j.quote_outcome
"""


_chain_ready = False


async def chain_ready() -> bool:
    """Whether migration 099 is applied. Code deployed before it must not
    turn sending, accepting or a website enquiry into a 500: until the
    columns exist, quotes leave their job alone and there is no spam."""
    global _chain_ready
    if not _chain_ready:
        try:
            _chain_ready = bool(await pg.fetchval(
                "select to_regclass('lead_events') is not null"))
        except Exception:  # noqa: BLE001 — no database: the caller's own query answers
            return False
    return _chain_ready


async def sync_quote_outcome(con, job_id) -> Optional[dict]:
    """Bring one job's status in line with its quotes (QUOTE_OUTCOME_SQL).
    `con` is the quote event's transaction, or None for the pool. Returns
    {id, status, quote_outcome} when the job moved, else None."""
    if not job_id or not await chain_ready():
        return None
    sql = QUOTE_OUTCOME_SQL.format(scope="j.id = $1")
    run = con.fetchrow if con is not None else pg.fetchrow
    return await run(sql, job_id)


async def sync_quote_outcomes(pro_id: Optional[str] = None) -> int:
    """The same for every quoted (or quote-cancelled) job of one business,
    or of all businesses for the nightly run. Returns how many moved."""
    if not await chain_ready():
        return 0
    if pro_id:
        rows = await pg.fetch(QUOTE_OUTCOME_SQL.format(scope="j.pro_id = $1"), pro_id)
    else:
        rows = await pg.fetch(QUOTE_OUTCOME_SQL.format(scope="true"))
    return len(rows)


async def soft_delete(pro_id: str, job_id: str) -> bool:
    row = await pg.fetchrow(
        "update jobs set deleted_at = now() "
        "where id = $1 and pro_id = $2 and deleted_at is null returning customer_id",
        job_id, pro_id,
    )
    if row and await chain_ready():
        # A deleted project lets go of its Aufträge, as a hard delete does
        # (jobs_project_same_pro_fkey): they are no longer listed under it.
        await pg.execute(
            "update jobs set project_id = null where project_id = $1 and pro_id = $2",
            job_id, pro_id)
    if row and row.get("customer_id"):
        await customers_repo.refresh_rollups(str(row["customer_id"]))
    return row is not None


async def rotate_share_token(pro_id: str, job_id: str) -> Optional[str]:
    return await pg.fetchval(
        "update jobs set share_token = $3 where id = $1 and pro_id = $2 "
        "and deleted_at is null returning share_token",
        job_id, pro_id, new_token(),
    )


async def list_for_pro(pro_id: str, *, status: Optional[str] = None,
                       mode: Optional[str] = None, customer_id: Optional[str] = None,
                       q: str = "", limit: int = 50, offset: int = 0,
                       project_id: Optional[str] = None) -> dict:
    where = ["j.pro_id = $1", "j.deleted_at is null"]
    args: list[Any] = [pro_id]
    if await chain_ready():
        # An enquiry filed as spam is in no list but the inbox's Spam tab.
        where.append("j.lead_spam_at is null")
    if project_id:
        args.append(project_id)
        where.append(f"j.project_id::text = ${len(args)}")

    if status:
        # 'open' is a UI convenience meaning "not finished".
        if status == "open":
            where.append("j.status not in ('closed','cancelled')")
        else:
            args.append(status)
            where.append(f"j.status = ${len(args)}::job_status")
    if mode:
        args.append(mode)
        where.append(f"j.mode = ${len(args)}::job_mode")
    if customer_id:
        args.append(customer_id)
        where.append(f"j.customer_id = ${len(args)}")
    if q:
        args.append(f"%{q.strip()}%")
        i = len(args)
        where.append(f"(j.title ilike ${i} or j.job_number ilike ${i} or c.name ilike ${i})")

    clause = " and ".join(where)
    order = ("case j.urgency when 'emergency' then 0 when 'urgent' then 1 else 2 end, "
             "coalesce(j.scheduled_start, j.created_at) desc")
    # The customer is joined only where the search needs it (W3
    # performance): without a search the count needs no join at all, and
    # the page is cut from the jobs first and only its rows are joined, by
    # primary key. Joining every job of the business before sorting made the
    # planner hash the whole customers table (a sequential scan across all
    # businesses) for a page of 200. A left join on a unique key changes
    # neither the count nor the rows.
    if q:
        total = await pg.fetchval(
            f"select count(*) from jobs j left join customers c on c.id = j.customer_id "
            f"and c.pro_id = j.pro_id where {clause}", *args)
        args.extend([limit, offset])
        page = (f"select j.* from jobs j left join customers c on c.id = j.customer_id "
                f"and c.pro_id = j.pro_id where {clause} order by {order} "
                f"limit ${len(args)-1} offset ${len(args)}")
    else:
        total = await pg.fetchval(f"select count(*) from jobs j where {clause}", *args)
        args.extend([limit, offset])
        page = (f"select j.* from jobs j where {clause} order by {order} "
                f"limit ${len(args)-1} offset ${len(args)}")
    rows = await pg.fetch(
        f"""
        select j.*, {CHANGES_GROSS} as changes_gross,
               c.name  as customer_name,
               c.phone as customer_phone,
               c.address as customer_address,
               c.postal_code as customer_postal_code,
               c.city  as customer_city
          from ({page}) j
          left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
         order by {order}
        """,
        *args,
    )
    return {"jobs": [with_order_value(r) for r in rows], "total": total}


async def detail(pro_id: str, job_id: str) -> Optional[dict]:
    """Job plus its children, in one round trip."""
    job = await pg.fetchrow(
        f"""
        select j.*, {CHANGES_GROSS} as changes_gross, row_to_json(c.*) as customer
          from jobs j
          left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
         where j.id = $1 and j.pro_id = $2 and j.deleted_at is null
        """,
        job_id, pro_id,
    )
    if not job:
        return None
    job = with_order_value(job)

    job["quotes"] = await pg.fetch(
        "select id, quote_number, tier, version, status, net_total, gross_total, "
        "valid_until, sent_at, decided_at from quotes where job_id = $1 "
        "order by created_at desc", job_id)
    job["change_orders"] = await pg.fetch(
        "select * from change_orders where job_id = $1 order by created_at", job_id)
    job["invoices"] = await pg.fetch(
        "select id, invoice_number, type, status, issue_date, gross_total, "
        "paid_total, outstanding, payment_state from invoices where job_id = $1 "
        "order by issue_date desc nulls last, created_at desc", job_id)
    job["documents"] = await pg.fetch(
        "select * from job_documents where job_id = $1 order by created_at", job_id)

    # Auftrag → Projekt (migration 099): the project this job belongs to,
    # and on a project the Aufträge that belong to it.
    job["project"] = None
    job["project_jobs"] = []
    if await chain_ready():
        if job.get("project_id"):
            job["project"] = await pg.fetchrow(
                "select id::text as id, job_number, title, status::text as status from jobs "
                "where id = $1 and pro_id = $2 and deleted_at is null",
                job["project_id"], pro_id)
        if job["mode"] == "project":
            job["project_jobs"] = await pg.fetch(
                "select id::text as id, job_number, title, status::text as status, "
                "       scheduled_start, quote_outcome, lead_declined_at, lead_spam_at from jobs "
                "where project_id = $1 and pro_id = $2 and deleted_at is null "
                "order by coalesce(scheduled_start, created_at) desc", job_id, pro_id)

    # The status dropdown is built from this, not from a copy of TRANSITIONS
    # in JavaScript. Two copies of a state machine drift, and the one that
    # drifts is the one the user is looking at.
    job["allowed_transitions"] = sorted(allowed_transitions(job))

    if job["mode"] == "project":
        job["tasks"] = await pg.fetch(
            "select * from job_tasks where job_id = $1 order by column_key, sort_order", job_id)
        job["materials"] = await pg.fetch(
            "select * from job_materials where job_id = $1 order by created_at", job_id)
        job["diary"] = await pg.fetch(
            "select * from job_diary where job_id = $1 order by entry_date desc", job_id)

    return job


class NotAnAuftrag(ValueError):
    """Only a plain job (Auftrag) can belong to a project."""


async def set_project(pro_id: str, job_id: str, project_id: Optional[str]) -> Optional[dict]:
    """Auftrag einem Projekt zuordnen (migration 099): link a plain job to a
    project of the same business, or unlink it (None). Returns the job, None
    when the job is not this business's. Raises LookupError when the
    project is not one of this business's projects, NotAnAuftrag when the
    job is itself a project or a Wartung visit."""
    job = await pg.fetchrow(
        "select id, mode::text as mode from jobs where id::text = $1 and pro_id = $2 "
        "and deleted_at is null", str(job_id), pro_id)
    if not job:
        return None
    if project_id is not None:
        if job["mode"] != "simple":
            raise NotAnAuftrag("Nur ein Auftrag kann einem Projekt zugeordnet werden.")
        ok = await pg.fetchval(
            "select 1 from jobs where id::text = $1 and pro_id = $2 and deleted_at is null "
            "and mode = 'project' and id::text <> $3", str(project_id), pro_id, str(job_id))
        if not ok:
            raise LookupError("Project not found")
    return await pg.fetchrow(
        "update jobs set project_id = $3::uuid where id = $1 and pro_id = $2 "
        "and deleted_at is null returning *", job["id"], pro_id, project_id)


async def dashboard_counts(pro_id: str) -> dict:
    """Every figure the home screen puts on a tile, in one round trip.

    The six tiles are Kalkulation, Angebot, Auftrag, Projekt, Wartung and
    Garantie. Counting them from the client would be five or six requests on
    a phone that is often on one bar of signal at the side of a road, so they
    are counted here instead. The original six keys are kept because the
    dashboard reads them.

    `garantie` is absent on purpose rather than returned as 0: there is no
    warranty feature, and a zero would read as "nothing under warranty"
    rather than "not built". The screen shows the tile as unavailable.
    """
    from repositories import period_billing
    mode = period_billing.visit_billing_sql("jobs", await period_billing.ready())
    row = await pg.fetchrow(
        f"""
        select
          count(*) filter (where status = 'lead')        as leads,
          count(*) filter (where status = 'quoted')      as quoted,
          count(*) filter (where status in ('accepted','scheduled')) as booked,
          count(*) filter (where status = 'in_progress') as active,
          -- A visit billed with its month or quarter waits for no invoice of
          -- its own (migration 110).
          count(*) filter (where status = 'completed'
                             and coalesce({mode}, 'per_visit') = 'per_visit')
                                                         as awaiting_invoice,
          count(*) filter (where urgency = 'emergency'
                             and status not in ('closed','cancelled')) as emergencies,

          -- Kalkulation: work that has arrived and has no price on it yet.
          count(*) filter (where status = 'lead')        as kalkulation,
          -- Auftrag: won and not yet finished. `completed` is excluded — that
          -- job's next step is an invoice, not the job list.
          --
          -- `mode = 'simple'` matters: without it a project in progress was
          -- counted as an Auftrag *and* as a Projekt, so the two tiles
          -- overlapped and their figures could not be added up. A project is
          -- the bigger thing, not a kind of Auftrag, and each tile now counts
          -- only what its own list shows.
          count(*) filter (where status in ('accepted','scheduled','in_progress')
                             and mode = 'simple')         as auftrag,
          -- Projekt: only the ones carrying the full PM toolkit.
          count(*) filter (where mode = 'project'
                             and status not in ('closed','cancelled'))
                                                         as projekt,
          -- Wartung: visits still to come, not contracts. A pro wants to know
          -- how many appointments are ahead of them, not how many pieces of
          -- paper they have signed.
          count(*) filter (where mode = 'recurring'
                             and visit_date >= current_date
                             and status not in ('closed','cancelled'))
                                                         as wartung
          from jobs where pro_id = $1 and deleted_at is null
        """,
        pro_id,
    )
    out = {k: int(v or 0) for k, v in row.items()}

    # Angebot lives in its own table: everything still open, which is the same
    # four statuses the quotes list rolls up as "Offen".
    #
    # This counted only sent/viewed/negotiating, on the reasoning that a draft
    # is the pro's own homework. That reasoning came from a time when drafts
    # were rare. Every quote the app now creates — from the calculation screen,
    # from a template, from the new-quote form — starts as a draft and stays
    # one until it is shared, so the tile read 0 next to a list of four quotes
    # and would have gone on doing so for ever.
    #
    # A draft is also the one that most needs the reminder: nobody is waiting
    # on the customer, they are waiting on the pro.
    out["angebot"] = int(await pg.fetchval(
        "select count(*) from quotes where pro_id = $1 "
        "and status in ('draft','sent','viewed','negotiating')", pro_id) or 0)

    # Rechnung: money issued and not yet in the bank. Drafts are excluded —
    # an unissued invoice is not owed to anyone — and so are paid and
    # written-off ones. A storno carries a negative total and nets its
    # original out, so counting documents here would double-count a
    # correction; this counts what is still outstanding.
    #
    # The definition is invoices.RECEIVABLE_SQL, shared with the "Offen" tile
    # on Meine Rechnungen, so the two can no longer disagree. Cancelled
    # invoices and the Stornos that cancel them are out, as there.
    from repositories import invoices as invoices_repo
    out["rechnung"] = (await invoices_repo.receivables(pro_id))["count"]
    return out
