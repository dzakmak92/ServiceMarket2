-- 107 · Invoice number format, calendar feed and holidays, Wartung notice
--       (go-live Wave 3, package W3-DATA)
--
-- 1. Invoice number format of NEW invoice numbers, per business, on
--    pro_profiles:
--      invoice_number_prefix  text, null = 'RG-' (the format until now);
--                             '' = no prefix. Letters, digits and - / _ .,
--                             at most 12, never ending in a digit (the
--                             number that follows would run into it).
--      invoice_number_yearly  true (default): prefix || YYYY || '-' || n,
--                             the counter starts again each year, as before.
--                             false: prefix || n, one counter that never
--                             restarts (number_counters.year = 0).
--      invoice_number_digits  3..8, default 4: n is padded to this width
--                             and never cut (the old lpad cut a 5-digit n).
--    The number is still drawn by the trigger when an invoice leaves draft,
--    from the counter row in the same transaction (gap-free: a rolled-back
--    issue gives its number back). Issued invoices keep theirs: the trigger
--    only numbers a row whose invoice_number is null, and issued rows are
--    immutable (004). With the defaults the output is exactly the old one.
--    format_invoice_number() is the one formatter; the settings preview
--    calls it too, so the preview cannot differ from what is issued.
--
-- 2. calendar_feeds: one secret ICS address per business. Only the SHA-256
--    of the token is stored; null token_hash = no feed (revoked). Whether
--    customer names and addresses go into the feed (default off) and
--    whether public holidays do (default off). RLS on, anon/authenticated
--    revoked: only the backend reads it. Deleted with the business.
--
-- 3. pro_profiles.holiday_region: the Bundesland whose public holidays the
--    calendar shows besides the national ones (AT-1..AT-9, DE-BW..DE-TH,
--    ISO 3166-2). Null = national holidays only.
--
-- 4. recurring_contracts.notice_terms: the notice / termination terms as the
--    business typed them (free text, at most 1000 characters). Shown in the
--    contract overview PDF as entered; nothing is filled in for them.
--
-- Safe on live data: new nullable columns or columns with constant defaults
-- (no rewrite), a new empty table, and functions replaced in place. Runs in
-- well under a second. Idempotent: safe to run more than once.

-- ── 1. invoice number format ───────────────────────────────────────────
alter table pro_profiles add column if not exists invoice_number_prefix text;
alter table pro_profiles add column if not exists invoice_number_yearly boolean not null default true;
alter table pro_profiles add column if not exists invoice_number_digits smallint not null default 4;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_invoice_number_prefix_ck') then
    alter table pro_profiles add constraint pro_profiles_invoice_number_prefix_ck
      check (invoice_number_prefix is null
             or (invoice_number_prefix ~ '^[A-Za-z0-9/_.-]{0,12}$'
                 and invoice_number_prefix !~ '[0-9]$'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_invoice_number_digits_ck') then
    alter table pro_profiles add constraint pro_profiles_invoice_number_digits_ck
      check (invoice_number_digits between 3 and 8);
  end if;
end $$;

comment on column pro_profiles.invoice_number_prefix is
  'Prefix of new invoice numbers; null = RG- (the original format), empty = none (W3-DATA, 107).';
comment on column pro_profiles.invoice_number_yearly is
  'true: prefix || year || - || n, counter per year; false: prefix || n, one running counter (107).';
comment on column pro_profiles.invoice_number_digits is
  'Width n is zero-padded to (3..8); a longer n is never cut (107).';

create or replace function format_invoice_number(p_prefix text, p_yearly boolean, p_digits int,
                                                 p_year int, p_n bigint)
returns text language sql immutable as $$
  select coalesce(p_prefix, 'RG-')
         || case when coalesce(p_yearly, true) then p_year::text || '-' else '' end
         || lpad(p_n::text, greatest(coalesce(p_digits, 4), length(p_n::text)), '0')
$$;

-- Same signature as 004, so the trigger function keeps calling it.
create or replace function next_invoice_number(p_pro uuid, p_year int)
returns text language plpgsql as $$
declare
  s     record;
  yr    int;
  n     bigint;
  cand  text;
begin
  select invoice_number_prefix as prefix, invoice_number_yearly as yearly,
         invoice_number_digits as digits
    into s from pro_profiles where id = p_pro;
  yr := case when coalesce(s.yearly, true) then p_year else 0 end;
  -- The counter row is locked by the upsert until the issuing transaction
  -- ends, so two invoices issued at once are serialised here. The loop only
  -- turns when a changed format meets a number the business already has
  -- (e.g. a running counter with the prefix 'RG-2026-'): never a duplicate,
  -- never a failed issue. The settings route refuses a format whose very
  -- next number is taken, so in practice it does not turn.
  loop
    insert into number_counters (pro_id, kind, year, value)
    values (p_pro, 'invoice', yr, 1)
    on conflict (pro_id, kind, year)
      do update set value = number_counters.value + 1
    returning value into n;
    cand := format_invoice_number(s.prefix, coalesce(s.yearly, true), coalesce(s.digits, 4), p_year, n);
    exit when not exists (select 1 from invoices where pro_id = p_pro and invoice_number = cand);
  end loop;
  return cand;
end $$;

alter function format_invoice_number(text, boolean, int, int, bigint) set search_path = public, pg_temp;
alter function next_invoice_number(uuid, int) set search_path = public, pg_temp;

-- ── 2. calendar feed ───────────────────────────────────────────────────
create table if not exists calendar_feeds (
  pro_id           uuid primary key references pro_profiles(id) on delete cascade,
  token_hash       text unique,
  include_details  boolean not null default false,
  include_holidays boolean not null default false,
  created_at       timestamptz not null default now(),
  rotated_at       timestamptz,
  last_fetched_at  timestamptz,
  constraint calendar_feeds_token_hash_ck check (token_hash is null or token_hash ~ '^[0-9a-f]{64}$')
);

comment on table calendar_feeds is
  'Secret ICS feed per business: SHA-256 of the token only; null = revoked. Names and addresses only when include_details (W3-DATA, 107).';

alter table calendar_feeds enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on calendar_feeds from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on calendar_feeds from authenticated;
  end if;
end $$;

-- ── 3. holiday region ──────────────────────────────────────────────────
alter table pro_profiles add column if not exists holiday_region text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_holiday_region_ck') then
    alter table pro_profiles add constraint pro_profiles_holiday_region_ck
      check (holiday_region is null or holiday_region ~
             '^(AT-[1-9]|DE-(BW|BY|BE|BB|HB|HH|HE|MV|NI|NW|RP|SL|SN|ST|SH|TH))$');
  end if;
end $$;

comment on column pro_profiles.holiday_region is
  'Bundesland (ISO 3166-2) whose holidays the calendar adds to the national ones; null = national only (107).';

-- ── 4. Wartung notice terms ────────────────────────────────────────────
alter table recurring_contracts add column if not exists notice_terms text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'recurring_contracts_notice_terms_ck') then
    alter table recurring_contracts add constraint recurring_contracts_notice_terms_ck
      check (notice_terms is null or length(notice_terms) <= 1000);
  end if;
end $$;

comment on column recurring_contracts.notice_terms is
  'Notice / termination terms as the business entered them; printed as entered in the overview PDF (107).';
