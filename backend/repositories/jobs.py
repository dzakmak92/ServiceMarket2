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
from typing import Any, Optional

from db import pg
from repositories import customers as customers_repo
from repositories import ownership
from repositories.invoices import RECEIVABLE_SQL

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
        "select customer_id, recurring_contract_id from jobs "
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


async def set_status(pro_id: str, job_id: str, status: str) -> dict:
    job = await get(pro_id, job_id)
    if not job:
        raise LookupError("Job not found")

    current = job["status"]
    if status == current:
        return job
    if status not in TRANSITIONS.get(current, set()):
        allowed = ", ".join(sorted(TRANSITIONS.get(current, set()))) or "nothing"
        raise ValueError(f"Cannot move a job from '{current}' to '{status}'. Allowed: {allowed}.")

    # Stamp the milestone timestamps the first time each is reached.
    sets = "status = $3::job_status"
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


async def soft_delete(pro_id: str, job_id: str) -> bool:
    row = await pg.fetchrow(
        "update jobs set deleted_at = now() "
        "where id = $1 and pro_id = $2 and deleted_at is null returning customer_id",
        job_id, pro_id,
    )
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
                       q: str = "", limit: int = 50, offset: int = 0) -> dict:
    where = ["j.pro_id = $1", "j.deleted_at is null"]
    args: list[Any] = [pro_id]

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
    total = await pg.fetchval(
        f"select count(*) from jobs j left join customers c on c.id = j.customer_id "
        f"and c.pro_id = j.pro_id where {clause}", *args)

    args.extend([limit, offset])
    rows = await pg.fetch(
        f"""
        select j.*,
               c.name  as customer_name,
               c.phone as customer_phone,
               c.city  as customer_city
          from jobs j
          left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
         where {clause}
         order by
           case j.urgency when 'emergency' then 0 when 'urgent' then 1 else 2 end,
           coalesce(j.scheduled_start, j.created_at) desc
         limit ${len(args)-1} offset ${len(args)}
        """,
        *args,
    )
    return {"jobs": rows, "total": total}


async def detail(pro_id: str, job_id: str) -> Optional[dict]:
    """Job plus its children, in one round trip."""
    job = await pg.fetchrow(
        """
        select j.*, row_to_json(c.*) as customer
          from jobs j
          left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
         where j.id = $1 and j.pro_id = $2 and j.deleted_at is null
        """,
        job_id, pro_id,
    )
    if not job:
        return None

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

    # The status dropdown is built from this, not from a copy of TRANSITIONS
    # in JavaScript. Two copies of a state machine drift, and the one that
    # drifts is the one the user is looking at.
    job["allowed_transitions"] = sorted(TRANSITIONS.get(job["status"], set()))

    if job["mode"] == "project":
        job["tasks"] = await pg.fetch(
            "select * from job_tasks where job_id = $1 order by column_key, sort_order", job_id)
        job["materials"] = await pg.fetch(
            "select * from job_materials where job_id = $1 order by created_at", job_id)
        job["diary"] = await pg.fetch(
            "select * from job_diary where job_id = $1 order by entry_date desc", job_id)

    return job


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
    row = await pg.fetchrow(
        """
        select
          count(*) filter (where status = 'lead')        as leads,
          count(*) filter (where status = 'quoted')      as quoted,
          count(*) filter (where status in ('accepted','scheduled')) as booked,
          count(*) filter (where status = 'in_progress') as active,
          count(*) filter (where status = 'completed')   as awaiting_invoice,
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
