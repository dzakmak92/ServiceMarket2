-- 116 · Artikelkataloge of wholesalers (batch 5, package B5-DATANORM)
--
-- A business imports the article catalogue its wholesaler sends it (DATANORM
-- 4/5 or CSV) and picks articles from it in the calculation, the quote and
-- the material list of a job. The files are read in the browser
-- (frontend/src/datanorm); the rows arrive in batches.
--
--   article_catalogs   one catalogue per supplier, with the business's own
--                      Aufschlag. active_gen names the generation of
--                      catalog_articles that is in use.
--   catalog_articles   the articles. A REPLACE import writes a new generation
--                      next to the one in use; finishing it switches
--                      active_gen and deletes the old rows in the same
--                      transaction, so a half-finished import is never
--                      searched. An UPDATE writes into the active generation.
--   catalog_discounts  discount groups: file_factor is what the supplier's
--                      file said (0.65 = 35 % off), own_pct what the business
--                      entered itself; own_pct wins.
--   catalog_imports    every import, with next_seq: batches are accepted in
--                      order, a repeated one changes nothing, and an
--                      interrupted import goes on where it stopped.
--
-- Prices are per price_unit pieces (1, 10, 100, 1000, ...), as in the file.
-- A quote line or a job material copies the price when the article is picked;
-- nothing refers back to these tables, so a later import changes no quote.
--
-- Search: `search` holds the lower-case words of an article (number, EAN,
-- names, maker's number) under a trigram index (pg_trgm, already in use since
-- 002/107). The index spans all businesses; the queries filter by pro_id.
--
-- RLS is on and anon / authenticated are revoked: only the backend reads it.
-- Additive and idempotent.

create table if not exists article_catalogs (
  id             uuid primary key default gen_random_uuid(),
  pro_id         uuid not null references pro_profiles(id) on delete cascade,
  supplier       text not null check (length(supplier) between 1 and 120),
  markup_pct     numeric(6, 2) check (markup_pct between 0 and 500),
  price_date     date,
  article_count  integer not null default 0 check (article_count >= 0),
  active_gen     integer not null default 0,
  last_gen       integer not null default 0,
  imported_at    timestamptz,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index if not exists article_catalogs_pro_idx on article_catalogs (pro_id, supplier);

create table if not exists catalog_articles (
  id              bigint generated always as identity primary key,
  catalog_id      uuid not null references article_catalogs(id) on delete cascade,
  pro_id          uuid not null,
  gen             integer not null,
  article_no      text not null check (length(article_no) between 1 and 40),
  name            text not null check (length(name) between 1 and 300),
  long_text       text check (length(long_text) <= 2000),
  ean             text check (length(ean) <= 20),
  match_code      text check (length(match_code) <= 40),
  maker_no        text check (length(maker_no) <= 60),
  group_name      text check (length(group_name) <= 120),
  unit            text not null default 'Stk' check (length(unit) between 1 and 12),
  price_unit      integer not null default 1 check (price_unit between 1 and 1000000),
  list_price      numeric(14, 4) check (list_price >= 0),
  net_price       numeric(14, 4) check (net_price >= 0),
  factor          numeric(9, 6) check (factor > 0 and factor <= 10),
  discount_group  text check (length(discount_group) <= 20),
  on_request      boolean not null default false,
  search          text not null
);
create unique index if not exists catalog_articles_no_key
  on catalog_articles (catalog_id, gen, article_no);
create index if not exists catalog_articles_no_idx
  on catalog_articles (pro_id, lower(article_no) text_pattern_ops);
create index if not exists catalog_articles_ean_idx
  on catalog_articles (pro_id, ean) where ean is not null;
create index if not exists catalog_articles_search_idx
  on catalog_articles using gin (search extensions.gin_trgm_ops);

create table if not exists catalog_discounts (
  catalog_id   uuid not null references article_catalogs(id) on delete cascade,
  pro_id       uuid not null,
  code         text not null check (length(code) between 1 and 20),
  label        text check (length(label) <= 120),
  file_factor  numeric(9, 6) check (file_factor > 0 and file_factor <= 10),
  own_pct      numeric(5, 2) check (own_pct >= 0 and own_pct < 100),
  updated_at   timestamptz not null default now(),
  primary key (catalog_id, code)
);
create index if not exists catalog_discounts_pro_idx on catalog_discounts (pro_id);

create table if not exists catalog_imports (
  id             uuid primary key default gen_random_uuid(),
  catalog_id     uuid not null references article_catalogs(id) on delete cascade,
  pro_id         uuid not null,
  mode           text not null check (mode in ('replace', 'update')),
  status         text not null default 'running' check (status in ('running', 'done', 'aborted')),
  gen            integer not null,
  fingerprint    text not null check (length(fingerprint) between 8 and 100),
  files          jsonb not null default '[]'::jsonb,
  price_date     date,
  total_batches  integer not null check (total_batches between 0 and 5000),
  next_seq       integer not null default 0,
  row_count      integer not null default 0,
  added          integer not null default 0,
  changed        integer not null default 0,
  removed        integer not null default 0,
  not_found      integer not null default 0,
  report         jsonb not null default '{}'::jsonb,
  started_at     timestamptz not null default now(),
  finished_at    timestamptz
);
create unique index if not exists catalog_imports_running_key
  on catalog_imports (catalog_id) where status = 'running';
create index if not exists catalog_imports_pro_idx on catalog_imports (pro_id, started_at desc);
create index if not exists catalog_imports_catalog_idx on catalog_imports (catalog_id, started_at desc);

comment on table article_catalogs is
  'Article catalogues of wholesalers a business imported (DATANORM or CSV); one row per catalogue (migration 116).';
comment on column catalog_articles.price_unit is
  'list_price and net_price are for this many units (100 = price per 100).';
comment on column catalog_articles.factor is
  'Article discount from a DATPREIS file: list_price * factor = purchase price.';
comment on column catalog_discounts.own_pct is
  'Discount in percent the business entered; wins over file_factor.';

alter table article_catalogs enable row level security;
alter table catalog_articles enable row level security;
alter table catalog_discounts enable row level security;
alter table catalog_imports enable row level security;

do $$
declare t text;
begin
  foreach t in array array['article_catalogs', 'catalog_articles', 'catalog_discounts', 'catalog_imports'] loop
    if exists (select 1 from pg_roles where rolname = 'anon') then
      execute format('revoke all on %I from anon', t);
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
      execute format('revoke all on %I from authenticated', t);
    end if;
  end loop;
end $$;
