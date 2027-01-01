-- 115: BMD and RZL exports for Austrian tax advisers (B5-BMD).
--
-- fibu_settings          the choices only the adviser can make: which system,
--                        the revenue and expense accounts, the customers'
--                        number range, the tax codes per tax treatment. One
--                        JSON document per business, checked and completed by
--                        backend/services/fibu_at.py.
-- fibu_customer_accounts the person account (Debitorenkonto) a customer was
--                        given. It has to stay the same in every file, or the
--                        adviser's books would hold one customer under two
--                        numbers, so it is stored the first time a customer
--                        appears in an export.
--
-- The composite foreign key keeps a customer's account inside the business
-- the customer belongs to. Deleting a customer deletes its account number.
--
-- Additive and idempotent.

create table if not exists fibu_settings (
  pro_id      uuid primary key references pro_profiles(id) on delete cascade,
  settings    jsonb not null default '{}'::jsonb,
  updated_at  timestamptz not null default now()
);

create table if not exists fibu_customer_accounts (
  pro_id       uuid not null references pro_profiles(id) on delete cascade,
  customer_id  uuid not null,
  account      bigint not null check (account between 1 and 999999999),
  created_at   timestamptz not null default now(),
  primary key (pro_id, customer_id),
  unique (pro_id, account),
  foreign key (customer_id, pro_id) references customers (id, pro_id) on delete cascade
);

create index if not exists fibu_customer_accounts_customer
  on fibu_customer_accounts (customer_id, pro_id);

comment on table fibu_settings is
  'Account numbers and tax codes for the BMD and RZL exports (migration 115).';
comment on table fibu_customer_accounts is
  'The person account a customer has in the BMD and RZL exports (migration 115).';

alter table fibu_settings enable row level security;
alter table fibu_customer_accounts enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on fibu_settings, fibu_customer_accounts from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on fibu_settings, fibu_customer_accounts from authenticated;
  end if;
end $$;
