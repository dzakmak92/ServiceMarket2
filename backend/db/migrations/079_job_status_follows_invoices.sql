-- 079 · Finished jobs whose invoice was issued or paid, still shown as unbilled
--
-- A job billed without a quote stayed `completed` after its invoice was
-- issued and even paid. `/complete` moves a job to `invoiced` only when the
-- draft it draws up already has positions, and a phone job's draft is empty
-- until the pro fills it in; nothing on issue or payment touched the job
-- again. So paid work sat under "Fertig – Rechnung erstellen" on the job
-- list and the home screen, counted in "awaiting invoice", with a button
-- inviting a second invoice for the same work. Jobs that did reach
-- `invoiced` were never closed when the money came in, either.
--
-- The API now moves the job on every invoice event
-- (repositories/jobs.py BILLING_STATUS_SQL). This brings the rows already
-- stored up to the same rule, forward only:
--
--   a standard or Schlussrechnung is issued and not cancelled, and
--     nothing on the job is still owed or pending → closed
--     money is still owed, or a Nachtrag is sent
--     or approved and not yet billed              → invoiced
--
-- (A closed job's customer portal takes no decisions, so a job with a
-- Nachtrag still waiting on the customer is not closed.)
--
-- "Owed" is invoices.RECEIVABLE_SQL: issued, unpaid / partial / overdue with
-- an amount outstanding, not cancelled, not a Storno. An Abschlag alone does
-- not bill the job; a Storno cancels.
--
-- Only `completed` and `invoiced` jobs are moved, and only forwards. A job a
-- pro closed by hand stays closed, and nothing is reopened here.
--
-- Set-based, one statement. It reads the jobs table (thousands of rows, not
-- the prospects table) through the invoices.job_id foreign key and locks
-- only the jobs it moves; it should take well under a second. Idempotent: a
-- job already at its target is not matched again.

with s as (
  select j.id, j.status::text as status,
         exists (select 1 from invoices i
                  where i.job_id = j.id and i.type in ('standard', 'schluss')
                    and i.status <> 'draft' and i.cancelled_at is null) as billed,
         exists (select 1 from invoices i
                  where i.job_id = j.id
                    and i.status <> 'draft'
                    and i.payment_state in ('unpaid', 'partial', 'overdue')
                    and i.outstanding > 0 and i.cancelled_at is null
                    and i.type <> 'storno') as owed,
         exists (select 1 from change_orders c
                  where c.job_id = j.id
                    and c.status in ('sent', 'approved')) as pending
    from jobs j
   where j.deleted_at is null
     and j.status in ('completed', 'invoiced')
), t as (
  select id, status,
         case when billed and not owed and not pending then 'closed'
              when billed then 'invoiced' end as target
    from s
)
update jobs j
   set status = t.target::job_status
  from t
 where j.id = t.id
   and t.target is not null
   and t.status <> t.target;
