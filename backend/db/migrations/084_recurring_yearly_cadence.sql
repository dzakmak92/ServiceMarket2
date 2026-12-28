-- ═══════════════════════════════════════════════════════════════════════
-- 084 · Recurring contracts: yearly and every-n-months cadence (E25, cov-09)
--
-- The jobs a Wartungsvertrag exists for come back once a year — the
-- Thermenwartung, the Rauchfangkehrer, the Rauchmelder check — and the
-- cadence check from 002 only knew weekly … quarterly, seasonal and on
-- demand. So "Wartungsvertrag anlegen" after an accepted Thermenwartung had
-- nothing to pick.
--
--   cadence 'yearly'          one visit a year, same day (29 Feb -> 28 Feb)
--   cadence 'every_n_months'  one visit every `interval_months` months
--
-- `interval_months` is set only for 'every_n_months' (1..60), enforced by a
-- check so a contract can never be every-n with no n.
--
-- Safe on live data: recurring_contracts is small (one row per contract);
-- the new column is nullable with no default, so adding it rewrites nothing,
-- and both checks are added NOT VALID and validated afterwards, which takes
-- only a SHARE UPDATE EXCLUSIVE lock. No backfill: every existing row keeps
-- its cadence and gets interval_months NULL. Expected run time: well under a
-- second. Idempotent: safe to run more than once.
-- ═══════════════════════════════════════════════════════════════════════

alter table recurring_contracts add column if not exists interval_months int;

comment on column recurring_contracts.interval_months is
  'Months between visits for cadence every_n_months (1-60); NULL for every other cadence.';

do $$
declare
  c text;
begin
  -- The cadence check from 002 was unnamed, so Postgres called it
  -- recurring_contracts_cadence_check; find it by what it checks rather than
  -- trusting the name, and replace it unless this migration already did.
  for c in
    select conname from pg_constraint
     where conrelid = 'recurring_contracts'::regclass and contype = 'c'
       and pg_get_constraintdef(oid) like '%cadence%'
       and pg_get_constraintdef(oid) not like '%interval_months%'
       and conname <> 'recurring_contracts_cadence_ck'
  loop
    execute format('alter table recurring_contracts drop constraint %I', c);
  end loop;

  if not exists (select 1 from pg_constraint
                  where conname = 'recurring_contracts_cadence_ck') then
    alter table recurring_contracts add constraint recurring_contracts_cadence_ck
      check (cadence in ('weekly','fortnightly','monthly','quarterly','seasonal',
                         'on_demand','yearly','every_n_months')) not valid;
  end if;

  if not exists (select 1 from pg_constraint
                  where conname = 'recurring_contracts_interval_ck') then
    alter table recurring_contracts add constraint recurring_contracts_interval_ck
      -- A CASE, not "(a and b) or (c and d)": with interval_months NULL
      -- that form evaluates to NULL, and a CHECK lets NULL through.
      check (case when cadence = 'every_n_months'
                  then interval_months is not null and interval_months between 1 and 60
                  else interval_months is null end) not valid;
  end if;
end $$;

alter table recurring_contracts validate constraint recurring_contracts_cadence_ck;
alter table recurring_contracts validate constraint recurring_contracts_interval_ck;
