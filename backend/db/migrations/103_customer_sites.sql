-- 103 · Customer sites registry and minutes log (go-live Wave 2, package W2-SITES)
--
-- The owner's own records about the websites ServiceMarket runs for its
-- customers. Admin only: no tenant route reads these tables, and RLS is on
-- with anon / authenticated revoked, so only the backend sees them.
--
-- 1. customer_sites: one website. The business it belongs to (pro_profiles),
--    the Prospector business it was sold to and the demo it was built from
--    (both optional), status (geplant, in_arbeit, live, pausiert, beendet),
--    host / provider, domain, who holds the domain and who controls its DNS
--    (kunde, servicemarket, dritte), the DNS records as they were before any
--    change (free text: MX, SPF, DKIM, DMARC, as the go-live runbook asks),
--    the published version, go-live and end dates, notes.
--    A site that names a prospect keeps that prospect's demos from the
--    nightly purge (services/prospect_sales.demo_kept_sql).
--    No database check requires a business or a prospect: removing a
--    prospect (an objection, Art. 17) must never be blocked by a site; the
--    API asks for one of them when a site is created. Erasing a Prospector
--    business or an account applies the same rule to its sites
--    (repositories/customer_sites.erase_sites): unbilled work goes, the log
--    of a billed month stays without who asked.
--
-- 2. customer_site_entries: the minutes log. Date, minutes (15-minute steps),
--    what was changed, who asked, and whether the customer approved paid
--    work. The monthly allowance and the hourly price are not stored here:
--    they come from the owner catalogue (services/site_minutes).
--
-- 3. customer_site_months: a month marked "abgerechnet" with the number of
--    the invoice the owner issued from their own business, and a snapshot of
--    what was billed (allowance, minutes, price, unit, term, amount) so a
--    later catalogue change does not rewrite a billed month. A billed month
--    is locked: its entries cannot be added, changed or removed (API, and
--    the trigger below for the fields the amount depends on). A site with a
--    billed month cannot be deleted (on delete restrict): the log is the
--    basis of an issued invoice.
--
-- 4. customer_site_dns_history: earlier DNS records of a site. The record
--    on the site is the one shown; when it is replaced, the text it held
--    (with the time it was noted down) moves here, so the state before the
--    first change is never lost by a later edit.
--
-- Additive and idempotent.

create table if not exists customer_sites (
  id                uuid primary key default gen_random_uuid(),
  pro_id            uuid references pro_profiles(id) on delete set null,
  prospect_id       uuid references prospects(id) on delete set null,
  source_demo_id    uuid references prospect_demos(id) on delete set null,
  status            text not null default 'geplant'
                    check (status in ('geplant', 'in_arbeit', 'live', 'pausiert', 'beendet')),
  host              text,
  domain            text,
  domain_owner      text check (domain_owner in ('kunde', 'servicemarket', 'dritte')),
  dns_owner         text check (dns_owner in ('kunde', 'servicemarket', 'dritte')),
  dns_snapshot      text,
  dns_snapshot_at   timestamptz,
  published_version text,
  live_on           date,
  ended_on          date,
  notes             text,
  created_by        uuid references users(id) on delete set null,
  created_at        timestamptz not null default now(),
  updated_by        uuid references users(id) on delete set null,
  updated_at        timestamptz not null default now()
);

create index if not exists customer_sites_pro_idx on customer_sites (pro_id);
create index if not exists customer_sites_prospect_idx on customer_sites (prospect_id);
create index if not exists customer_sites_status_idx on customer_sites (status);

create table if not exists customer_site_entries (
  id            uuid primary key default gen_random_uuid(),
  site_id       uuid not null references customer_sites(id) on delete cascade,
  work_date     date not null,
  minutes       integer not null check (minutes > 0 and minutes <= 1440 and minutes % 15 = 0),
  what          text not null,
  requested_by  text,
  approved      boolean not null default false,
  created_by    uuid references users(id) on delete set null,
  created_at    timestamptz not null default now(),
  updated_by    uuid references users(id) on delete set null,
  updated_at    timestamptz not null default now()
);

create index if not exists customer_site_entries_site_idx
  on customer_site_entries (site_id, work_date);

create table if not exists customer_site_months (
  site_id             uuid not null references customer_sites(id) on delete restrict,
  month               date not null check (extract(day from month) = 1),
  invoice_no          text not null,
  billed_at           timestamptz not null default now(),
  billed_by           uuid references users(id) on delete set null,
  allowance_minutes   integer not null,
  total_minutes       integer not null,
  included_minutes    integer not null,
  billable_minutes    integer not null,
  unapproved_minutes  integer not null,
  hourly_price        numeric(10,2),
  price_unit          text,
  price_term          text,
  amount_net          numeric(12,2),
  primary key (site_id, month)
);

create table if not exists customer_site_dns_history (
  id            uuid primary key default gen_random_uuid(),
  site_id       uuid not null references customer_sites(id) on delete cascade,
  snapshot      text not null,
  taken_at      timestamptz,
  replaced_at   timestamptz not null default now(),
  replaced_by   uuid references users(id) on delete set null
);

create index if not exists customer_site_dns_history_site_idx
  on customer_site_dns_history (site_id, replaced_at);

-- The lock of a billed month, as a backstop to the API's own check: no
-- entry is added to, moved into or out of, or removed from a billed month,
-- and its minutes and approval do not change. Free text may still be
-- cleared (the erasure removes "who asked" from kept entries).
create or replace function customer_site_entries_billed_lock() returns trigger
language plpgsql as $$
begin
  if tg_op in ('UPDATE', 'DELETE') and exists (
       select 1 from customer_site_months m
        where m.site_id = old.site_id
          and m.month = date_trunc('month', old.work_date)::date) then
    if tg_op = 'DELETE'
       or new.site_id is distinct from old.site_id
       or new.work_date is distinct from old.work_date
       or new.minutes is distinct from old.minutes
       or new.approved is distinct from old.approved then
      raise exception 'customer_site_month_billed' using errcode = 'P0001';
    end if;
  end if;
  if tg_op in ('INSERT', 'UPDATE') and exists (
       select 1 from customer_site_months m
        where m.site_id = new.site_id
          and m.month = date_trunc('month', new.work_date)::date) then
    if tg_op = 'INSERT'
       or new.site_id is distinct from old.site_id
       or new.work_date is distinct from old.work_date
       or new.minutes is distinct from old.minutes
       or new.approved is distinct from old.approved then
      raise exception 'customer_site_month_billed' using errcode = 'P0001';
    end if;
  end if;
  return coalesce(new, old);
end $$;

drop trigger if exists customer_site_entries_billed_lock on customer_site_entries;
create trigger customer_site_entries_billed_lock
  before insert or update or delete on customer_site_entries
  for each row execute function customer_site_entries_billed_lock();

drop trigger if exists customer_sites_updated on customer_sites;
create trigger customer_sites_updated before update on customer_sites
  for each row execute function set_updated_at();

drop trigger if exists customer_site_entries_updated on customer_site_entries;
create trigger customer_site_entries_updated before update on customer_site_entries
  for each row execute function set_updated_at();

alter table customer_sites enable row level security;
alter table customer_site_entries enable row level security;
alter table customer_site_months enable row level security;
alter table customer_site_dns_history enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on customer_sites from anon;
    revoke all on customer_site_entries from anon;
    revoke all on customer_site_months from anon;
    revoke all on customer_site_dns_history from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on customer_sites from authenticated;
    revoke all on customer_site_entries from authenticated;
    revoke all on customer_site_months from authenticated;
    revoke all on customer_site_dns_history from authenticated;
  end if;
end $$;
