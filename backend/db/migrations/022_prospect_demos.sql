-- Demo websites built for prospects (drafts to show the owner in a letter).
--
-- A demo carries a real business's name, so it is never public: the HTML lives
-- here and is served only through the admin-only Prospector route. Drafts are
-- kept 60 days (hosting-manager legal-at-de.md §5), after which the daily purge
-- deletes them and the route already refuses to serve them.

create table if not exists prospect_demos (
  id            uuid primary key default gen_random_uuid(),
  prospect_id   uuid not null references prospects(id) on delete cascade,
  kind          text not null default 'site' check (kind in ('site', 'compare')),
  title         text not null,
  html          text not null,
  created_at    timestamptz not null default now(),
  delete_after  date not null default (current_date + 60)
);

create index if not exists prospect_demos_prospect_idx on prospect_demos (prospect_id);

alter table prospect_demos enable row level security;
-- Only the backend (service role) touches this table.
revoke all on prospect_demos from anon, authenticated;
