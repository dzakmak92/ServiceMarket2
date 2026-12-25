-- 087 · Rechner: Entwürfe auf dem Server, gespeicherte Pakete, Aufmaß
--
-- Catalogue Wave E, package P01 (calc_tool-18, calc_tool-16, calc_tool-01,
-- calc_tool-03).
--
-- 1. `calc_drafts` — the calculations a business has started and not yet
--    turned into a quote. They lived only in the browser (localStorage,
--    frontend/src/utils/calcDrafts.js), so a calculation begun on the phone
--    on site could not be finished on the office PC. One row per draft, the
--    payload as the calculator wrote it (positions, answers, customer
--    reference), keyed by the client's own draft id so the browser cache and
--    the server agree on identity. `updated_at` decides which copy wins; a
--    draft untouched for 30 days is dropped by the calculator, as before.
--
-- 2. `calc_packages` — "Als Paket speichern": a set of positions with their
--    answers and labels that a business quotes again and again (Bad
--    komplett, Mieterwechsel), reopened from "Meine Pakete". Positions only,
--    no customer and no prices: a package is priced afresh every time it is
--    opened, from the rates of that day.
--
-- 3. `job_estimates.position_label` and `job_estimates.aufmass` — the room a
--    position is for ("Bad", "Kinderzimmer") and the Aufmaß its quantity was
--    measured from, stored with the position's snapshot. The quote PDF
--    prints the Aufmaßblatt annex from them (services/aufmass.py).
--
-- Idempotent (`if not exists` throughout). Size and locks: two new empty
-- tables and two nullable columns without a default on job_estimates
-- (catalogue-only change, no table rewrite, no backfill). Instant; the
-- prospects table is not touched.

create table if not exists calc_drafts (
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  -- The client's id (`d_<time>_<rand>`), not a uuid: the browser creates
  -- a draft offline and the server must accept that identity later.
  id          text not null check (char_length(id) between 1 and 64),
  kind        text not null default 'estimate'
              check (kind in ('estimate', 'folierung')),
  title       text not null default '' check (char_length(title) <= 200),
  payload     jsonb not null default '{}',
  -- Bounded so a broken client cannot fill the table: a 40-position
  -- calculation with its forms is well under 1 MB.
  constraint calc_drafts_payload_size check (pg_column_size(payload) <= 2000000),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  primary key (pro_id, id)
);
create index if not exists calc_drafts_pro_updated_idx
  on calc_drafts (pro_id, updated_at desc);

comment on table calc_drafts is
  'Calculator drafts per business, synced from the browser (migration 087). The browser keeps a local copy as a write-ahead cache.';

create table if not exists calc_packages (
  id          uuid primary key default gen_random_uuid(),
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  name        text not null check (char_length(name) between 1 and 80),
  -- [{job_key, label, answers, qty_overrides, excluded, optional_on, note}]
  positions   jsonb not null default '[]',
  constraint calc_packages_positions_size check (pg_column_size(positions) <= 500000),
  use_count   int not null default 0,
  last_used_at timestamptz,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists calc_packages_pro_idx
  on calc_packages (pro_id, last_used_at desc nulls last, created_at desc);

comment on table calc_packages is
  'Saved calculator position sets ("Meine Pakete", migration 087). No prices are stored; a package is priced again when opened.';

alter table job_estimates add column if not exists position_label text;
alter table job_estimates add column if not exists aufmass jsonb;

comment on column job_estimates.aufmass is
  'Rooms (L, B, H, openings) the position quantity was measured from, as the calculator sent it (migration 087). Printed as the Aufmaßblatt annex of the quote.';

-- Reached only through the API (service role), like every table of a
-- business; RLS on with no policy keeps PostgREST clients out.
alter table calc_drafts enable row level security;
alter table calc_packages enable row level security;
