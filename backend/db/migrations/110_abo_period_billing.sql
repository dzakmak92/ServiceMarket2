-- 110 · The Abo record and billing by period (go-live batch 4, package B4-ABO)
--
-- 1. abo_subscriptions: what an admin agreed with a business about its plan:
--    start, minimum term, notice, cancellation and end. It is a record, not
--    a contract document. min_term_months null = no minimum term;
--    notice_months null = still open, so no earliest end is computed.
--    billing_from null = no invoices for this Abo are drafted in the app.
--    pro_profiles.plan / plan_status (098) stay the one thing that decides
--    what a business may use; services/abo.py writes the Abo's plan and an
--    agreed end into them. Nothing here reacts to an unpaid invoice.
--    ends_on may be the day before starts_on: an Abo that never began.
--
-- 2. billing_terms: the history of rhythm and price, for a Wartungsvertrag
--    (recurring_contracts) and for an Abo alike. A row counts from its
--    valid_from until the next row. price_month is a net price per month,
--    also with quarterly billing (one invoice for three months). `paused`:
--    nothing is billed from that day on.
--
-- 3. billing_periods: one row per contract and billed period, with the draft
--    invoice made for it. The two unique constraints are the guarantee that
--    a period is drafted once, also when two runs overlap. When the draft is
--    deleted invoice_id becomes null and the row stays, so the period does
--    not come back by itself; only "Neu erstellen" fills it again.
--    pro_id is the business that issues the invoice.
--
-- 4. plan_events knows the Abo's actions.
--
-- Contracts saved as monthly or quarterly before this migration have no
-- billing_terms: nothing is billed for them until the business enters a
-- monthly price. No existing row is changed.
--
-- Additive and idempotent.

create table if not exists abo_subscriptions (
  id               uuid primary key default gen_random_uuid(),
  pro_id           uuid not null references pro_profiles(id) on delete cascade,
  starts_on        date not null,
  billing_from     date,
  min_term_months  int check (min_term_months between 1 and 120),
  notice_months    int check (notice_months between 0 and 24),
  cancelled_on     date,
  ends_on          date,
  -- When the agreed end was written into pro_profiles.plan_status.
  end_applied_at   timestamptz,
  -- The business as a customer of the issuing business (ServiceMarket's own
  -- account), made with the first draft.
  customer_id      uuid references customers(id) on delete set null,
  created_by       uuid references users(id) on delete set null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  constraint abo_subscriptions_end_ck check (ends_on is null or ends_on >= starts_on - 1),
  constraint abo_subscriptions_cancel_ck check (cancelled_on is null or ends_on is not null)
);
create unique index if not exists abo_subscriptions_open_key on abo_subscriptions (pro_id)
  where ends_on is null;
create index if not exists abo_subscriptions_pro_idx on abo_subscriptions (pro_id, starts_on desc);

create table if not exists billing_terms (
  id                     uuid primary key default gen_random_uuid(),
  recurring_contract_id  uuid references recurring_contracts(id) on delete cascade,
  abo_id                 uuid references abo_subscriptions(id) on delete cascade,
  valid_from             date not null,
  billing                text not null check (billing in ('per_visit', 'monthly', 'quarterly')),
  price_month            numeric(12,2) check (price_month >= 0),
  paused                 boolean not null default false,
  plan                   text check (plan in ('solo', 'team', 'solo_plus', 'team_plus')),
  created_by             uuid references users(id) on delete set null,
  created_at             timestamptz not null default now(),
  constraint billing_terms_one_source_ck check (num_nonnulls(recurring_contract_id, abo_id) = 1),
  constraint billing_terms_price_ck check (billing = 'per_visit' or paused or price_month is not null),
  constraint billing_terms_abo_ck check (abo_id is null or (plan is not null and billing <> 'per_visit')),
  constraint billing_terms_contract_day_key unique (recurring_contract_id, valid_from),
  constraint billing_terms_abo_day_key unique (abo_id, valid_from)
);

create table if not exists billing_periods (
  id                     uuid primary key default gen_random_uuid(),
  pro_id                 uuid not null references pro_profiles(id) on delete cascade,
  recurring_contract_id  uuid references recurring_contracts(id) on delete cascade,
  abo_id                 uuid references abo_subscriptions(id) on delete cascade,
  -- Whole calendar months: the first day of the first, the last of the last.
  period_start           date not null,
  period_end             date not null,
  -- The days really billed inside them.
  service_start          date not null,
  service_end            date not null,
  amount_net             numeric(12,2) not null,
  invoice_id             uuid references invoices(id) on delete set null,
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now(),
  constraint billing_periods_one_source_ck check (num_nonnulls(recurring_contract_id, abo_id) = 1),
  constraint billing_periods_dates_ck check (
    extract(day from period_start) = 1 and period_start <= service_start
    and service_start <= service_end and service_end <= period_end),
  constraint billing_periods_contract_key unique (recurring_contract_id, period_start),
  constraint billing_periods_abo_key unique (abo_id, period_start)
);
create unique index if not exists billing_periods_invoice_key on billing_periods (invoice_id)
  where invoice_id is not null;
create index if not exists billing_periods_pro_idx on billing_periods (pro_id, period_start desc);

do $$
begin
  if not exists (select 1 from pg_trigger where tgname = 'abo_subscriptions_updated') then
    create trigger abo_subscriptions_updated before update on abo_subscriptions
      for each row execute function set_updated_at();
  end if;
  if not exists (select 1 from pg_trigger where tgname = 'billing_periods_updated') then
    create trigger billing_periods_updated before update on billing_periods
      for each row execute function set_updated_at();
  end if;
  -- plan_events: the inline check of 098 is replaced by a named, wider one.
  alter table plan_events drop constraint if exists plan_events_action_check;
  if not exists (select 1 from pg_constraint where conname = 'plan_events_action_ck') then
    alter table plan_events add constraint plan_events_action_ck check (action in (
      'activate', 'extend', 'end', 'request', 'request_done', 'release',
      'abo_create', 'abo_change', 'abo_term', 'abo_term_removed', 'abo_cancel', 'abo_uncancel'));
  end if;
end $$;

comment on table abo_subscriptions is
  'What was agreed with a business about its plan (start, minimum term, notice, end). Access is still decided by pro_profiles.plan_status (migration 110).';
comment on table billing_terms is
  'History of billing rhythm and net monthly price for a Wartungsvertrag or an Abo; a row counts from valid_from until the next one (migration 110).';
comment on table billing_periods is
  'One row per contract and billed period, with its draft invoice; invoice_id null = the draft was deleted and is not made again by itself (migration 110).';

alter table abo_subscriptions enable row level security;
alter table billing_terms enable row level security;
alter table billing_periods enable row level security;
revoke all on abo_subscriptions from anon, authenticated;
revoke all on billing_terms from anon, authenticated;
revoke all on billing_periods from anon, authenticated;
