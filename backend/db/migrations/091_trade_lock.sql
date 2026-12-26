-- 091 · A business sees only the catalogue of its own trade
--
-- Rule (owner, Dec 2026): a painter calculates with the painting catalogue
-- only, never with the electrician's. The trade is chosen when the profile is
-- created. Changing or adding one afterwards is a request: the business
-- uploads its Gewerbeschein and an admin approves or declines it.
--
-- Before this migration the lock existed (`pro_profiles.enabled_trades`,
-- enforced by services/trades.py on every estimate route) but nothing set
-- it: onboarding wrote the chosen trades to `service_categories` only, and a
-- NULL `enabled_trades` meant "every offered trade". So every business that
-- signed up saw every catalogue.
--
-- 1. Backfill. A NULL `enabled_trades` becomes the catalogue trades the
--    profile names in `service_categories` (the same mapping as
--    services/trades.py CATEGORY_TO_TRADE; tests/test_trade_lock.py checks
--    the two agree). A profile that names none stays NULL, which now means
--    "not chosen yet": no catalogue until the business picks its trade once
--    (POST /api/profile/trades/initial). Profiles an admin already set are
--    not touched. Folierung is never derived; only an admin switches it on.
--
-- 2. `trade_change_requests`: one row per request, at most one pending per
--    business. `requested_trades` is the complete list the business wants
--    (not a delta), `current_trades` what it had when it asked, so a decision
--    can be read later without the profile's history. `licence_ref` is the
--    storage ref of the uploaded Gewerbeschein (the same refs
--    `pro_profiles.licence_file_id` holds).
--
-- Idempotent: the backfill only touches NULL rows, the table and indexes use
-- `if not exists`. Size: pro_profiles is small (one row per business).

with mapping(cat, trade) as (
  values
    ('painting', 'maler'), ('tiling', 'fliesen'), ('electrical', 'elektrik'),
    ('plumbing', 'sanitaer'), ('gardening', 'garten'), ('home_cleaning', 'reinigung'),
    ('handyman', 'montage'), ('flooring', 'boden'), ('windows', 'fenster'),
    ('roofing', 'dach'), ('hvac', 'heizung'),
    ('drywall', 'trockenbau'), ('masonry', 'maurer'), ('demolition', 'abriss'),
    ('carpentry', 'tischler'), ('moving', 'umzug'),
    ('scaffolding', 'geruest'), ('solar', 'solar'), ('surveying', 'gutachter'),
    ('cleaning', 'reinigung'), ('locksmith', 'montage'), ('appliance_repair', 'montage'),
    -- Catalogue keys are accepted as they are (trades.chosen does the same).
    ('maler', 'maler'), ('fliesen', 'fliesen'), ('elektrik', 'elektrik'),
    ('sanitaer', 'sanitaer'), ('garten', 'garten'), ('reinigung', 'reinigung'),
    ('montage', 'montage'), ('boden', 'boden'), ('fenster', 'fenster'),
    ('dach', 'dach'), ('heizung', 'heizung'), ('trockenbau', 'trockenbau'),
    ('maurer', 'maurer'), ('abriss', 'abriss'), ('tischler', 'tischler'),
    ('umzug', 'umzug'), ('geruest', 'geruest'), ('solar', 'solar'),
    ('gutachter', 'gutachter')
),
derived as (
  select p.id, array_agg(distinct m.trade order by m.trade) as trades
    from pro_profiles p
    cross join lateral unnest(coalesce(p.service_categories, '{}'::text[])) as c(cat)
    join mapping m on m.cat = c.cat
   where p.enabled_trades is null
   group by p.id
)
update pro_profiles p
   set enabled_trades = d.trades
  from derived d
 where p.id = d.id
   and p.enabled_trades is null;

comment on column pro_profiles.enabled_trades is
  'The catalogue trades (and folierung) this business may calculate with. NULL = not chosen yet: no catalogue until chosen once. Changed afterwards only by an admin, normally by approving a trade_change_requests row (migration 091).';

create table if not exists trade_change_requests (
  id               uuid primary key default gen_random_uuid(),
  pro_id           uuid not null references pro_profiles(id) on delete cascade,
  current_trades   text[] not null default '{}',
  requested_trades text[] not null check (cardinality(requested_trades) between 1 and 25),
  licence_ref      text not null check (char_length(licence_ref) between 1 and 500),
  note             text check (note is null or char_length(note) <= 1000),
  status           text not null default 'pending'
                   check (status in ('pending', 'approved', 'declined', 'withdrawn')),
  decided_by       uuid references users(id) on delete set null,
  decision_note    text check (decision_note is null or char_length(decision_note) <= 1000),
  decided_at       timestamptz,
  created_at       timestamptz not null default now()
);
create unique index if not exists trade_change_requests_one_pending
  on trade_change_requests (pro_id) where status = 'pending';
create index if not exists trade_change_requests_status_idx
  on trade_change_requests (status, created_at);
create index if not exists trade_change_requests_pro_idx
  on trade_change_requests (pro_id, created_at desc);

comment on table trade_change_requests is
  'A business asking to change or add a trade, with its Gewerbeschein; an admin approves or declines (migration 091).';

alter table trade_change_requests enable row level security;
