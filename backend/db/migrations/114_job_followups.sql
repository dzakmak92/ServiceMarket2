-- 114 · Review requests and maintenance reminders (package B5-JOBS)
--
-- pro_profiles.review_url           the business's own review link (https,
--                                   checked by the API, never fetched)
-- review_requests                   one row per "Um Bewertung bitten": who
--                                   asked, over which channel, and, for an
--                                   e-mail, when and by whom it was ticked
--                                   that the customer agreed. At most one per
--                                   job; asking again on purpose is a row
--                                   with is_repeat. A mail that was certainly
--                                   not sent is `failed` and does not count.
--
-- recurring_contracts.remind_days            a notice in the app this many
--                                   days before a visit whose date is not
--                                   confirmed yet (0: none)
-- recurring_contracts.remind_customer        e-mail the customer about a
--                                   confirmed visit; off unless switched on
-- recurring_contracts.remind_customer_days   how many days before
-- jobs.visit_confirmed_at           the business confirmed the date of a
--                                   maintenance visit, or set it by hand.
--                                   Visits are laid out 90 days ahead from
--                                   the contract; until this is set the date
--                                   is a forecast.
-- jobs.visit_notice_at              the notice for this visit was written
--                                   (once per visit)
--
-- document_deliveries gets job_id and two more kinds of mail, 'visit' and
-- 'review'. They have no PDF.
--
-- Additive and idempotent. The new table is tenant data: RLS on, anon and
-- authenticated revoked; it is in the data export and the erasure
-- (repositories/privacy.py).

alter table pro_profiles add column if not exists review_url text;

alter table recurring_contracts
  add column if not exists remind_days          int     not null default 14,
  add column if not exists remind_customer      boolean not null default false,
  add column if not exists remind_customer_days int     not null default 3;

alter table recurring_contracts drop constraint if exists recurring_contracts_remind_days_ck;
alter table recurring_contracts add constraint recurring_contracts_remind_days_ck
  check (remind_days between 0 and 60 and remind_customer_days between 1 and 30);

alter table jobs
  add column if not exists visit_confirmed_at timestamptz,
  add column if not exists visit_notice_at    timestamptz;

-- What the nightly job reads: planned maintenance visits by date.
create index if not exists jobs_planned_visits_idx
  on jobs (scheduled_start)
  where recurring_contract_id is not null and deleted_at is null and status = 'scheduled';

alter table document_deliveries
  add column if not exists job_id uuid references jobs(id) on delete cascade;

alter table document_deliveries drop constraint if exists document_deliveries_doc_type_check;
alter table document_deliveries add constraint document_deliveries_doc_type_check
  check (doc_type in ('quote', 'invoice', 'reminder', 'visit', 'review'));

alter table document_deliveries drop constraint if exists document_deliveries_one_doc;
alter table document_deliveries add constraint document_deliveries_one_doc check (
    (doc_type = 'quote' and quote_id is not null and invoice_id is null and job_id is null
       and reminder_level is null)
    or (doc_type = 'invoice' and invoice_id is not null and quote_id is null and job_id is null
       and reminder_level is null)
    or (doc_type = 'reminder' and invoice_id is not null and quote_id is null and job_id is null
       and reminder_level is not null)
    or (doc_type in ('visit', 'review') and job_id is not null and quote_id is null
       and invoice_id is null and reminder_level is null));

create index if not exists document_deliveries_job_idx
  on document_deliveries (job_id, created_at desc) where job_id is not null;

create table if not exists review_requests (
  id               uuid primary key default gen_random_uuid(),
  pro_id           uuid not null references pro_profiles(id) on delete cascade,
  job_id           uuid not null references jobs(id) on delete cascade,
  channel          text not null check (channel in ('copy', 'whatsapp', 'email')),
  is_repeat        boolean not null default false,
  -- E-mail only: the business ticked that the customer agreed.
  consent_at       timestamptz,
  consent_by       uuid references users(id) on delete set null,
  requested_by     uuid references users(id) on delete set null,
  delivery_id      uuid references document_deliveries(id) on delete set null,
  failed           boolean not null default false,
  idempotency_key  text not null check (length(idempotency_key) between 8 and 100),
  created_at       timestamptz not null default now(),
  constraint review_requests_mail_consent_ck check (channel <> 'email' or consent_at is not null)
);

create unique index if not exists review_requests_idem
  on review_requests (pro_id, idempotency_key);
create unique index if not exists review_requests_one_per_job
  on review_requests (job_id) where not is_repeat and not failed;
create index if not exists review_requests_job_idx
  on review_requests (job_id, created_at desc);

comment on table review_requests is
  'Requests for a review a business made by hand: channel, consent for e-mail, who and when (B5-JOBS). Exported with the business, deleted with the account.';

alter table review_requests enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on review_requests from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on review_requests from authenticated;
  end if;
end $$;
