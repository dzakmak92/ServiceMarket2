-- 086 · Pooled, anonymised price index from accepted quotes (opt-in)
--
-- Catalogue finding cov-11 / roadmap step 9. Every business learns its own
-- rates from its accepted quotes (migrations 014, 082, 083), and nothing
-- pools them: the catalogue's market bands stay a median 3x wide and no
-- regional price is ever measured. This adds the two pieces a pooled index
-- needs, and nothing that could identify who contributed.
--
-- 1. `pro_profiles.price_index_opt_in` — off by default. Only quotes of
--    businesses that switched it on in Settings are read, and switching it
--    off removes them at the next recompute (the whole table is rebuilt).
--    `price_index_opt_in_at` records when it was last switched on.
--
-- 2. `price_index_cells` — the aggregate. One row per
--    (job_key, rate_key, unit, country, region, period):
--      job_key  catalogue job, or '*' for the trade-wide keys
--               (`{trade}.stundensatz`, `{trade}.entsorgung`), which are the
--               same thing on every job of a trade
--      region   the first two digits of the site's postcode (PLZ-2), or '*'
--               for the whole country
--      period   the quarter the quote was accepted in ('2026Q4'), or '12m'
--               for the twelve months before the recompute
--    with the count of accepted quotes (n), the number of distinct
--    businesses behind them, and P25 / median / P75 of the accepted net unit
--    price with the estimator's condition/access/Notdienst uplift divided
--    out (the same base the business's own rate card learns).
--
--    No business id, no customer, no quote or job id, no address beyond the
--    two-digit region: the table cannot be joined back to anyone. Cells
--    with fewer than 5 quotes (or fewer than 3 businesses) are never written
--    — the check constraint makes that a property of the table rather than
--    of the code that reads it.
--
-- The recompute lives in services/price_index.py and runs with the daily
-- /api/me/purge-due job (and on demand from the admin route).
--
-- Idempotent (`if not exists` throughout). Size and locks: one column with a
-- constant default on pro_profiles (catalogue-only change in PostgreSQL 11+,
-- no table rewrite), one new empty table. Instant; prospects untouched.

alter table pro_profiles
  add column if not exists price_index_opt_in boolean not null default false;
alter table pro_profiles
  add column if not exists price_index_opt_in_at timestamptz;

comment on column pro_profiles.price_index_opt_in is
  'Business agreed to contribute its accepted quote prices, anonymised, to the pooled price index (migration 086). Default off.';

create table if not exists price_index_cells (
  job_key     text not null,
  rate_key    text not null,
  unit        text not null,
  country     text not null,
  region      text not null,
  period      text not null,
  n           int  not null,
  businesses  int  not null,
  p25         numeric(12,2) not null,
  median      numeric(12,2) not null,
  p75         numeric(12,2) not null,
  computed_at timestamptz not null default now(),
  primary key (job_key, rate_key, unit, country, region, period),
  constraint price_index_cells_min_n check (n >= 5),
  constraint price_index_cells_min_businesses check (businesses >= 3),
  constraint price_index_cells_order check (p25 <= median and median <= p75)
);

create index if not exists price_index_cells_lookup
  on price_index_cells (country, period, rate_key);

comment on table price_index_cells is
  'Anonymised accepted-quote price index (migration 086): no business, customer or quote ids; cells with n < 5 or fewer than 3 businesses are never stored.';

alter table price_index_cells enable row level security;
