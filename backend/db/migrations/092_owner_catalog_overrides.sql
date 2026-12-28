-- 092 · Mein Katalog: the owner's own price list, with their edits
--
-- What the platform sells to trade businesses (Website, Solo, Team, Solo Plus,
-- Team Plus, add-ons) lives in backend/data/owner_catalog.json. That file is
-- the proposal; this table holds what the owner changed on the page
-- /owner/katalog: price, term, the "Stand heute" status line and the offer
-- text used in letters, e-mails and offers. One row per catalogue item,
-- keyed by the item's `key` in the JSON. A NULL column means "no change,
-- use the file". A row whose columns are all NULL is deleted by the route.
--
-- Owner/admin only: read and written by backend/routes/owner_catalog_routes.py
-- behind require_admin. No business or customer data.
--
-- Additive and idempotent (`if not exists`). Size: a dozen rows at most.

create table if not exists owner_catalog_overrides (
  item_key    text primary key
              check (item_key ~ '^[a-z0-9_]{1,60}$'),
  price       numeric(10,2)
              check (price is null or (price >= 0 and price <= 100000)),
  term        text check (term is null or char_length(term) between 1 and 200),
  offer_text  text check (offer_text is null or char_length(offer_text) between 1 and 4000),
  status      text check (status is null or char_length(status) between 1 and 500),
  updated_by  uuid references users(id) on delete set null,
  updated_at  timestamptz not null default now()
);

comment on table owner_catalog_overrides is
  'The platform owner''s edits to backend/data/owner_catalog.json (price, term, offer text, status), one row per item key; NULL = use the file (migration 092).';

alter table owner_catalog_overrides enable row level security;
-- Only the backend (service role) touches this table.
revoke all on owner_catalog_overrides from anon, authenticated;
