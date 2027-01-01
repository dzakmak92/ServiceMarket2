-- 119 · Employees: corrections after the review of migration 113
--
-- 1. staff_link_log: every invitation link made and every invitation mailed.
--    The limits are counted here and not in staff_invitations, whose rows go
--    when an invitation is withdrawn: withdrawing and inviting again would
--    otherwise start the count anew. An address is kept only as a keyed hash
--    and every row goes after two days (nightly, staff.purge_invitations).
-- 2. staff_members.removed_at: the person was taken out of the business. The
--    login is anonymised and its e-mail address free again; the row stays
--    because hours refer to it.
-- 3. job_time_logs.end_set_by: who set the end, when it was not the person.
--    'auto': the clock was stopped for them (by the owner, by locking the
--    login, by the plan ending), at that moment. An earlier stop that their
--    phone sends later replaces it. 'owner': the owner entered the time.
--    Null: the person's own.
-- 4. fibu_receipt_numbers: the document number a receipt has in the BMD and
--    RZL files, one series per business and year. It has to stay the same in
--    every file, like the customers' accounts of migration 115.
--
-- Additive and idempotent.

create table if not exists staff_link_log (
  id            uuid primary key default gen_random_uuid(),
  pro_id        uuid not null references pro_profiles(id) on delete cascade,
  staff_id      uuid,          -- no foreign key: the row outlives a withdrawal
  address_hash  text,          -- set when the link was mailed
  created_at    timestamptz not null default now()
);
create index if not exists staff_link_log_pro_idx on staff_link_log (pro_id, created_at desc);
create index if not exists staff_link_log_address_idx on staff_link_log (address_hash, created_at desc)
  where address_hash is not null;

alter table staff_members add column if not exists removed_at timestamptz;

alter table job_time_logs add column if not exists end_set_by text
  check (end_set_by in ('auto', 'owner'));

create table if not exists fibu_receipt_numbers (
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  expense_id  uuid not null,   -- no foreign key: a deleted receipt's number is not given out again
  year        int not null,
  number      int not null check (number > 0),
  created_at  timestamptz not null default now(),
  primary key (pro_id, expense_id, year),
  unique (pro_id, year, number)
);

comment on table staff_link_log is
  'Counts invitation links and mails for the limits; rows live two days (migration 119).';
comment on table fibu_receipt_numbers is
  'The document number a receipt has in the BMD and RZL exports (migration 119).';

alter table staff_link_log       enable row level security;
alter table fibu_receipt_numbers enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on staff_link_log, fibu_receipt_numbers from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on staff_link_log, fibu_receipt_numbers from authenticated;
  end if;
end $$;
