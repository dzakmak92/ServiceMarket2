-- "Build website" jobs: one row per attempt to build a demo website for a
-- prospect with a Claude Managed Agent (backend/services/site_builder.py).
--
-- researching → building → finishing → done, or failed at any step. The POST
-- researches and starts the session; every GET poll moves a running job on.
-- At most one job per prospect may be running at a time (partial unique
-- index), which is what turns a double click into a 409 instead of two bills.
--
-- `research` keeps what the agent was given (website text, Google opening
-- hours, review texts without reviewer names, search results) so a build can
-- be explained afterwards. The daily purge deletes finished jobs after 60
-- days, the same period as the demos themselves.

create table if not exists prospect_builds (
  id               uuid primary key default gen_random_uuid(),
  prospect_id      uuid not null references prospects(id) on delete cascade,
  status           text not null default 'researching'
                   check (status in ('researching', 'building', 'finishing', 'done', 'failed')),
  stage            text,
  error            text,
  research         jsonb,
  research_summary jsonb,
  session_id       text,
  agent_id         text,
  agent_version    integer,
  demo_id          uuid references prospect_demos(id) on delete set null,
  budget_usd       numeric(10, 2),
  cost_usd         numeric(10, 2),
  repair_attempts  smallint not null default 0,
  finish_attempts  smallint not null default 0,
  qa               jsonb,
  summary          text,
  created_by       uuid references users(id) on delete set null,
  started_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  polled_at        timestamptz,
  finished_at      timestamptz
);

create index if not exists prospect_builds_prospect_idx on prospect_builds (prospect_id, started_at desc);
create unique index if not exists prospect_builds_one_active on prospect_builds (prospect_id)
  where status in ('researching', 'building', 'finishing');

alter table prospect_builds enable row level security;
-- Only the backend (service role) touches this table.
revoke all on prospect_builds from anon, authenticated;
